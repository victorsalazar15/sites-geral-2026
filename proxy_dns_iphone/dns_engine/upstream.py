"""Encaminhamento de consultas para o resolvedor DNS upstream (ex.: 1.1.1.1)."""
import asyncio
import urllib.request

import config


class _UdpQueryProtocol(asyncio.DatagramProtocol):
    def __init__(self, query_bytes: bytes, on_response: asyncio.Future):
        self._query_bytes = query_bytes
        self._on_response = on_response

    def connection_made(self, transport):
        transport.sendto(self._query_bytes)

    def datagram_received(self, data, addr):
        if not self._on_response.done():
            self._on_response.set_result(data)

    def error_received(self, exc):
        if not self._on_response.done():
            self._on_response.set_exception(exc)


async def _udp_query(query_bytes: bytes, host: str, port: int, timeout: float) -> bytes:
    loop = asyncio.get_running_loop()
    on_response = loop.create_future()
    transport, _ = await loop.create_datagram_endpoint(
        lambda: _UdpQueryProtocol(query_bytes, on_response), remote_addr=(host, port)
    )
    try:
        return await asyncio.wait_for(on_response, timeout)
    finally:
        transport.close()


async def _tcp_query(query_bytes: bytes, host: str, port: int, timeout: float) -> bytes:
    reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
    try:
        writer.write(len(query_bytes).to_bytes(2, "big") + query_bytes)
        await writer.drain()
        length_bytes = await asyncio.wait_for(reader.readexactly(2), timeout)
        length = int.from_bytes(length_bytes, "big")
        return await asyncio.wait_for(reader.readexactly(length), timeout)
    finally:
        writer.close()


def _doh_post_sync(query_bytes: bytes, timeout: float) -> bytes:
    req = urllib.request.Request(
        config.DNS_UPSTREAM_DOH_URL,
        data=query_bytes,
        headers={"Content-Type": "application/dns-message", "Accept": "application/dns-message"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


async def _doh_query(query_bytes: bytes, timeout: float) -> bytes | None:
    """Fallback via DNS-over-HTTPS (RFC 8484), usado quando UDP/53 pro
    upstream nao responde -- algumas redes/firewalls bloqueiam UDP/53 de
    saida mas liberam HTTPS normal."""
    try:
        return await asyncio.to_thread(_doh_post_sync, query_bytes, timeout)
    except Exception:
        return None


async def resolve_a(domain: str) -> str | None:
    """Resolve o IP real (A record) de um dominio usando o upstream configurado.
    Usado pelos proxies para saber para onde encaminhar quando a decisao e 'allow'."""
    from dnslib import DNSRecord, QTYPE

    query = DNSRecord.question(domain, "A")
    response = await forward(query.pack())
    if response is None:
        return None
    try:
        reply = DNSRecord.parse(response)
    except Exception:
        return None
    for rr in reply.rr:
        if rr.rtype == QTYPE.A:
            return str(rr.rdata)
    return None


async def forward(query_bytes: bytes) -> bytes | None:
    """Encaminha a consulta crua (wire format) ao upstream e devolve a resposta crua.
    Tenta UDP primeiro; se vier truncada (TC=1), repete via TCP para obter a resposta completa.
    Devolve None se o upstream nao responder dentro do timeout."""
    try:
        response = await _udp_query(
            query_bytes, config.DNS_UPSTREAM, config.DNS_UPSTREAM_PORT, config.DNS_UPSTREAM_TIMEOUT
        )
    except (asyncio.TimeoutError, OSError):
        return await _doh_query(query_bytes, config.DNS_UPSTREAM_TIMEOUT)

    if len(response) > 2 and (response[2] & 0x02):  # bit TC no header
        try:
            response = await _tcp_query(
                query_bytes, config.DNS_UPSTREAM, config.DNS_UPSTREAM_PORT, config.DNS_UPSTREAM_TIMEOUT
            )
        except (asyncio.TimeoutError, OSError, asyncio.IncompleteReadError):
            pass
    return response
