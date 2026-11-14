"""Proxy HTTP (porta 80). Enxerga Host + path em texto claro, entao consegue
redirecionar/bloquear por URL especifica sem precisar de nenhum certificado.

So recebe trafego dos dominios que o DNS decidiu mandar pra 'inspect' -- por
construcao, todo mundo que chega aqui e um dominio que a gente escolheu vigiar.
"""
import asyncio
import contextlib
import ipaddress
import logging
import time

import config
from db import database as db
from dns_engine import upstream
from dns_engine.resolver import rule_store
from proxy.capture import relay_and_capture, serve_mock_response
from proxy.relay import make_v6only_listen_socket, relay_bidirectional

logger = logging.getLogger("proxy.http_redirect")

_MAX_HEADER_BYTES = 16384

# Ver o mesmo comentario em proxy/tls_proxy.py -- asyncio.start_server() nao
# guarda referencia forte da Task de cada conexao, entao a propria funcao se
# auto-registra logo no inicio pra sobreviver ao coletor de lixo em conexoes
# mais longas.
_active_connections: set = set()


def _block_response() -> bytes:
    body = (
        f"<html><head><title>{config.BLOCK_PAGE_TITLE}</title></head>"
        f"<body style='font-family:sans-serif;text-align:center;margin-top:15%'>"
        f"<h1>{config.BLOCK_PAGE_TITLE}</h1><p>{config.BLOCK_PAGE_MESSAGE}</p></body></html>"
    ).encode("utf-8")
    headers = (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/html; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("latin-1")
    return headers + body


def _redirect_response(target: str) -> bytes:
    return (
        f"HTTP/1.1 302 Found\r\n"
        f"Location: {target}\r\n"
        f"Content-Length: 0\r\n"
        f"Connection: close\r\n\r\n"
    ).encode("latin-1")


def _bad_request_response() -> bytes:
    return b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"


def _parse_head(head: bytes):
    lines = head.split(b"\r\n")
    request_line = lines[0].decode("latin-1", errors="replace")
    parts = request_line.split(" ")
    if len(parts) != 3:
        raise ValueError("linha de requisicao invalida")
    method, target, _version = parts

    headers = {}
    for line in lines[1:]:
        if not line:
            continue
        key, sep, value = line.partition(b":")
        if not sep:
            continue
        headers[key.strip().lower().decode("latin-1")] = value.strip().decode("latin-1")

    host_header = headers.get("host", "")
    host = host_header.split(":")[0].lower().rstrip(".")
    # full_path guarda a URL completa como o app mandou (com "?query=..."),
    # usada pra log/captura -- path fica so com o segmento sem query, que e
    # o que faz sentido pra bater regra por prefixo (_path_matches).
    full_path = target if target.startswith("/") else "/"
    path = full_path.split("?", 1)[0] or "/"
    return method, host, path, full_path


def _sockname_ip(writer: asyncio.StreamWriter) -> str | None:
    """IP local que a conexao chegou (nao o IP do cliente) -- so pra log/diagnostico."""
    sockname = writer.get_extra_info("sockname")
    if not sockname:
        return None
    return str(sockname[0]).split("%")[0]


def _device_token_from_sockname(writer: asyncio.StreamWriter) -> str | None:
    """Descobre de qual dispositivo veio a conexao pelo IPv6 LOCAL que ela
    chegou (o endereco que o proxy esta escutando, dedicado por dispositivo
    -- ver dns_engine/device_addressing.py). Conexao via IPv4 (fallback
    generico, sem IPv6) nao tem como ser identificada assim."""
    local_ip = _sockname_ip(writer)
    if not local_ip or ":" not in local_ip:
        return None
    try:
        normalized = str(ipaddress.ip_address(local_ip))
    except ValueError:
        return None
    return rule_store.token_for_ip(normalized)


async def _handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    task = asyncio.current_task()
    if task is not None:
        _active_connections.add(task)
        task.add_done_callback(_active_connections.discard)
    start = time.monotonic()
    try:
        head = await asyncio.wait_for(
            reader.readuntil(b"\r\n\r\n"), timeout=10.0
        )
    except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionResetError):
        writer.close()
        return

    try:
        method, host, path, full_path = _parse_head(head)
    except ValueError:
        writer.write(_bad_request_response())
        await writer.drain()
        writer.close()
        return

    domain = db.normalize_domain(host) if host else ""
    local_ip = _sockname_ip(writer)
    device_token = _device_token_from_sockname(writer) or config.DEV_DEVICE_TOKEN
    decision = rule_store.decide_full(domain, path, device_token=device_token) if domain else None

    if decision is None:
        writer.write(_bad_request_response())
        await writer.drain()
        writer.close()
        return

    detail = None
    if decision.kind == "block":
        writer.write(_block_response())
        await writer.drain()
        writer.close()
    elif decision.kind == "redirect":
        detail = decision.redirect_target
        writer.write(_redirect_response(decision.redirect_target))
        await writer.drain()
        writer.close()
    elif decision.rule and getattr(decision.rule, "mock_response_enabled", False):
        await serve_mock_response(writer, domain, full_path, method, device_token, decision.rule)
    else:  # allow -> repassa de forma transparente pro backend real
        real_ip = await upstream.resolve_a(domain)
        if real_ip is None:
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await writer.drain()
            writer.close()
        else:
            try:
                up_reader, up_writer = await asyncio.wait_for(
                    asyncio.open_connection(real_ip, 80), timeout=5.0
                )
            except (OSError, asyncio.TimeoutError):
                writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await writer.drain()
                writer.close()
            else:
                up_writer.write(head)
                await up_writer.drain()
                if decision.rule and decision.rule.capture_body:
                    await relay_and_capture(
                        reader, writer, up_reader, up_writer, head, domain, full_path, method, device_token,
                        rule=decision.rule,
                    )
                else:
                    await relay_bidirectional(reader, writer, up_reader, up_writer)

    elapsed_ms = int((time.monotonic() - start) * 1000)
    db.fire_and_forget(
        db.log_query(
            domain=domain,
            decision=decision.kind,
            path=full_path,
            qtype="HTTP",
            detail=f"local_ip={local_ip} token={device_token} " + (detail or (f"rule_id={decision.rule.id}" if decision.rule else "")),
            response_ms=elapsed_ms,
        )
    )


async def _reload_loop():
    while True:
        try:
            await rule_store.reload()
        except Exception:
            logger.exception("falha ao recarregar regras")
        await asyncio.sleep(config.RULES_RELOAD_INTERVAL)


async def run_http_proxy(host: str = None, port: int = None, manage_rule_reload: bool = True):
    host = host or config.HTTP_PROXY_HOST
    port = port or config.HTTP_PROXY_PORT

    if manage_rule_reload:
        await db.init_db()
        await rule_store.reload()
        asyncio.create_task(_reload_loop())

    # host vazio / "none" / "skip" = pula o bind IPv4 (usado em producao onde
    # nginx ja ocupa 0.0.0.0:80/443 pros sites normais e o proxy serve so via
    # IPv6 unico por dispositivo). Linux nao permite bind 127.0.0.1:port se
    # algum socket ja binda 0.0.0.0:port na mesma porta.
    servers = []
    if host and host.lower() not in ("none", "skip", "disable", "off"):
        servers.append(await asyncio.start_server(_handle_client, host=host, port=port, limit=_MAX_HEADER_BYTES))
        logger.info("Proxy HTTP ouvindo em %s:%d", host, port)
    else:
        logger.info("Proxy HTTP IPv4 bind desativado (host=%r)", host)

    if config.IPV6_PROXY_PREFIX:
        v6_sock = make_v6only_listen_socket("::", port)
        servers.append(await asyncio.start_server(_handle_client, sock=v6_sock, limit=_MAX_HEADER_BYTES))
        logger.info("Proxy HTTP tambem ouvindo em [::]:%d (identificacao por dispositivo via IPv6)", port)

    if not servers:
        raise RuntimeError("Nenhum servidor pra ouvir (host IPv4 desativado e IPV6_PROXY_PREFIX vazio).")

    async with contextlib.AsyncExitStack() as stack:
        for s in servers:
            await stack.enter_async_context(s)
        await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(run_http_proxy())
