"""Endpoint DoH (DNS-over-HTTPS, RFC 8484) com token por dispositivo:
https://<dominio-publico>/dns-query/<token>

Roda em HTTP puro (sem TLS) -- em producao fica atras de um reverse proxy
(Caddy/Nginx) que cuida do certificado publico (Let's Encrypt) de
`controle.confiaro.com` e repassa pra cá. O proxy TLS seletivo (proxy/tls_proxy.py)
continua sendo quem termina TLS pros dominios que estao sendo redirecionados/
bloqueados -- sao dois servicos diferentes, o Caddy na frente decide por SNI
qual dos dois recebe cada conexao (ver README, secao de deploy).

Cada consulta identifica o dispositivo pelo token na URL (o mesmo
device_identifier do ChildDevice), entao aqui SEMPRE sabemos de qual
dispositivo veio a consulta -- diferente do servidor DNS puro (porta 53) e
dos proxies HTTP/TLS, que ainda nao tem esse roteamento (ver README).

A cada consulta valida, atualiza o `last_seen` do dispositivo (throttled, ver
db/django_source.py) -- e isso que faz o painel mostrar "ativo" depois que o
perfil e instalado e comeca a ser usado de verdade.
"""
import asyncio
import base64
import logging
import urllib.parse

import config
from db import database as db
from db import django_source
from dns_engine.resolver import rule_store
from dns_engine.server import _handle_query

logger = logging.getLogger("doh.server")

_MAX_HEADER_BYTES = 16384


def _decode_get_query(query_string: str) -> bytes | None:
    params = urllib.parse.parse_qs(query_string)
    values = params.get("dns")
    if not values:
        return None
    raw = values[0]
    padded = raw + "=" * (-len(raw) % 4)
    try:
        return base64.urlsafe_b64decode(padded)
    except Exception:
        return None


def _parse_request(head: bytes):
    lines = head.split(b"\r\n")
    request_line = lines[0].decode("latin-1", errors="replace")
    method, target, _version = request_line.split(" ")
    headers = {}
    for line in lines[1:]:
        if not line:
            continue
        key, sep, value = line.partition(b":")
        if sep:
            headers[key.strip().lower().decode("latin-1")] = value.strip().decode("latin-1")
    path, _, query_string = target.partition("?")
    return method, path, query_string, headers


def _http_response(status: int, reason: str, content_type: str, body: bytes) -> bytes:
    head = (
        f"HTTP/1.1 {status} {reason}\r\n"
        f"Content-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("latin-1")
    return head + body


async def _handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10.0)
    except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionResetError):
        writer.close()
        return

    try:
        method, path, query_string, headers = _parse_request(head)
    except ValueError:
        writer.write(_http_response(400, "Bad Request", "text/plain", b"bad request"))
        await writer.drain()
        writer.close()
        return

    parts = [p for p in path.split("/") if p]
    if len(parts) != 2 or parts[0] != "dns-query":
        writer.write(_http_response(404, "Not Found", "text/plain", b"not found"))
        await writer.drain()
        writer.close()
        return
    token = parts[1]

    query_bytes = None
    if method == "GET":
        query_bytes = _decode_get_query(query_string)
    elif method == "POST":
        try:
            content_length = int(headers.get("content-length", "0") or "0")
        except ValueError:
            content_length = 0
        if content_length:
            try:
                query_bytes = await asyncio.wait_for(reader.readexactly(content_length), timeout=10.0)
            except (asyncio.TimeoutError, asyncio.IncompleteReadError):
                query_bytes = None

    if not query_bytes:
        writer.write(_http_response(400, "Bad Request", "text/plain", b"missing/invalid dns query"))
        await writer.drain()
        writer.close()
        return

    device = await django_source.fetch_device_by_token(token)
    if device is None:
        writer.write(_http_response(403, "Forbidden", "text/plain", b"unknown device token"))
        await writer.drain()
        writer.close()
        return

    response_bytes = await _handle_query(query_bytes, device_token=token)
    if response_bytes is None:
        writer.write(_http_response(502, "Bad Gateway", "text/plain", b"resolution failed"))
        await writer.drain()
        writer.close()
        return

    db.fire_and_forget(django_source.touch_device_last_seen(token))

    writer.write(_http_response(200, "OK", "application/dns-message", response_bytes))
    await writer.drain()
    writer.close()


async def _reload_loop():
    while True:
        try:
            await rule_store.reload()
        except Exception:
            logger.exception("falha ao recarregar regras")
        await asyncio.sleep(config.RULES_RELOAD_INTERVAL)


async def run_doh_server(host: str = None, port: int = None, manage_rule_reload: bool = True):
    host = host or config.DOH_BIND_HOST
    port = port or config.DOH_PORT

    if manage_rule_reload:
        await rule_store.reload()
        asyncio.create_task(_reload_loop())

    server = await asyncio.start_server(_handle_client, host=host, port=port, limit=_MAX_HEADER_BYTES)
    logger.info(
        "Servidor DoH (HTTP interno) ouvindo em %s:%d -- publico em https://%s/dns-query/<token>",
        host, port, config.DOH_PUBLIC_DOMAIN,
    )
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(run_doh_server())
