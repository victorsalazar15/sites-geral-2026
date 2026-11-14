"""Proxy TLS seletivo (porta 443). So recebe conexoes de dominios que o DNS
mandou para 'inspect' -- por construcao, e MITM SO nesses dominios. Todo o
resto do trafego HTTPS do aparelho nunca passa por aqui.

Termina o TLS com um certificado assinado pela nossa CA propria (que o iPhone
passou a confiar via perfil), le a requisicao HTTP decifrada (Host + path),
decide block/redirect/allow, e no caso 'allow' reconecta de verdade ao backend
real (com verificacao normal de certificado) e repassa os bytes -- ou seja,
so este request especifico e desviado, nada mais fica pendurado no proxy.
"""
import asyncio
import contextlib
import logging
import ssl
import time

import config
from db import database as db
from dns_engine import upstream
from dns_engine.resolver import rule_store
from proxy.capture import maybe_log_pinning_suspected, relay_and_capture, serve_mock_response
from proxy.cert_manager import get_cert_manager
from proxy.http_redirect import (
    _bad_request_response,
    _block_response,
    _device_token_from_sockname,
    _parse_head,
    _redirect_response,
    _sockname_ip,
)
from proxy.relay import make_v6only_listen_socket, relay_bidirectional

logger = logging.getLogger("proxy.tls_proxy")

_PLACEHOLDER_DOMAIN = "default-placeholder.invalid"
_MAX_HEADER_BYTES = 16384

# asyncio.start_server() cria uma Task pra cada conexao aceita internamente,
# mas NAO guarda referencia forte nenhuma dela (comportamento documentado do
# asyncio, nao e bug nosso) -- sem isso, o coletor de lixo do Python pode
# destruir a task NO MEIO da conexao (mais provavel quanto mais tempo a
# conexao leva, ex: capture). "Task was destroyed but it is pending!" no log
# era esse sintoma. Como nao dá pra interceptar a criacao (e interna do
# asyncio), a propria funcao de conexao se auto-registra logo que comeca a
# rodar, usando asyncio.current_task() -- da pra fazer isso porque estamos
# DENTRO da task que queremos manter viva.
_active_connections: set = set()


def _sni_callback(ssl_socket: ssl.SSLObject, server_name: str | None, base_context: ssl.SSLContext):
    # server_hostname do SSLObject so e preenchido do lado cliente; do lado servidor,
    # o unico jeito de saber qual SNI o cliente pediu e este parametro server_name,
    # entao guardamos no proprio objeto para recuperar depois do handshake.
    if not server_name:
        ssl_socket.pdns_sni_domain = None
        return
    domain = server_name.lower().rstrip(".")
    ssl_socket.pdns_sni_domain = domain
    try:
        ssl_socket.context = get_cert_manager().get_context_for_domain(domain)
    except Exception:
        logger.exception("falha ao gerar certificado para %s", domain)


def _build_base_context() -> ssl.SSLContext:
    base = get_cert_manager().get_context_for_domain(_PLACEHOLDER_DOMAIN)
    base.sni_callback = _sni_callback
    return base


async def _handle_tls_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    task = asyncio.current_task()
    if task is not None:
        _active_connections.add(task)
        task.add_done_callback(_active_connections.discard)
    try:
        await _handle_tls_client_inner(reader, writer)
    except Exception:
        logger.exception("erro tratando cliente TLS")
        try:
            writer.close()
        except (OSError, RuntimeError):
            pass


async def _handle_tls_client_inner(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    start = time.monotonic()
    ssl_object = writer.get_extra_info("ssl_object")
    sni_domain = getattr(ssl_object, "pdns_sni_domain", None) if ssl_object else None
    domain = db.normalize_domain(sni_domain) if sni_domain else None
    logger.debug("conexao TLS aceita, sni domain=%r", domain)
    if not domain:
        writer.close()
        return

    local_ip = _sockname_ip(writer)
    device_token = _device_token_from_sockname(writer) or config.DEV_DEVICE_TOKEN

    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10.0)
        logger.debug("head recebido (%d bytes): %r", len(head), head[:200])
    except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionResetError) as e:
        logger.debug("falha lendo head: %r", e)
        # Conexao caiu logo apos o handshake TLS, sem nenhum request valido
        # chegar -- sinal tipico de o app ter recusado nosso certificado de
        # inspecao (certificate pinning). So vira alerta se o dominio tiver
        # captura ligada (ver proxy/capture.py).
        maybe_log_pinning_suspected(domain, device_token, str(e))
        writer.close()
        return

    try:
        method, host_from_header, path, full_path = _parse_head(head)
    except ValueError:
        writer.write(_bad_request_response())
        await writer.drain()
        writer.close()
        return

    decision = rule_store.decide_full(domain, path, device_token=device_token)
    logger.debug("decisao para %s%s: %s", domain, path, decision.kind)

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
    else:  # allow -> essa requisicao especifica passa de verdade, re-encriptada, pro backend real
        real_ip = await upstream.resolve_a(domain)
        if real_ip is None:
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await writer.drain()
            writer.close()
        else:
            upstream_ctx = ssl.create_default_context()
            try:
                up_reader, up_writer = await asyncio.wait_for(
                    asyncio.open_connection(real_ip, 443, ssl=upstream_ctx, server_hostname=domain),
                    timeout=8.0,
                )
            except (OSError, asyncio.TimeoutError, ssl.SSLError):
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
            qtype="HTTPS",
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


async def run_tls_proxy(host: str = None, port: int = None, manage_rule_reload: bool = True):
    host = host or config.TLS_PROXY_HOST
    port = port or config.TLS_PROXY_PORT

    if manage_rule_reload:
        await db.init_db()
        await rule_store.reload()
        asyncio.create_task(_reload_loop())

    base_context = _build_base_context()
    # host vazio / "none" / "skip" = pula o bind IPv4 (producao usa nginx em
    # 0.0.0.0:443 e o proxy serve so via IPv6 unico por dispositivo). Linux
    # nao permite bind 127.0.0.1:port se algum socket ja binda 0.0.0.0:port.
    servers = []
    if host and host.lower() not in ("none", "skip", "disable", "off"):
        servers.append(
            await asyncio.start_server(
                _handle_tls_client, host=host, port=port, ssl=base_context, limit=_MAX_HEADER_BYTES
            )
        )
        logger.info("Proxy TLS (MITM seletivo) ouvindo em %s:%d", host, port)
    else:
        logger.info("Proxy TLS IPv4 bind desativado (host=%r)", host)

    if config.IPV6_PROXY_PREFIX:
        # Porta IPv6 pode ser diferente da IPv4 -- em producao o IPv4 fica em
        # 127.0.0.1:8444 atras de um stream dispatcher nginx que ocupa 443,
        # mas o IPv6 continua em [::]:443 porque o DoH devolve endereco
        # IPv6 por device nessa porta.
        ipv6_port = config.TLS_PROXY_PORT_IPV6 or port
        v6_sock = make_v6only_listen_socket("::", ipv6_port)
        servers.append(
            await asyncio.start_server(
                _handle_tls_client, sock=v6_sock, ssl=base_context, limit=_MAX_HEADER_BYTES
            )
        )
        logger.info("Proxy TLS tambem ouvindo em [::]:%d (identificacao por dispositivo via IPv6)", ipv6_port)

    if not servers:
        raise RuntimeError("Nenhum servidor pra ouvir (host IPv4 desativado e IPV6_PROXY_PREFIX vazio).")

    async with contextlib.AsyncExitStack() as stack:
        for s in servers:
            await stack.enter_async_context(s)
        await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(run_tls_proxy())
