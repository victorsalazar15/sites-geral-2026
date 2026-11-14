"""Servidor DNS assincrono (UDP + TCP). Nucleo do sistema de controle parental.

Fluxo por consulta:
  1. Parseia o pacote (dnslib).
  2. Normaliza o dominio.
  3. Pergunta ao RuleStore o que fazer (allow / block / inspect).
  4. allow    -> repassa a consulta crua ao upstream e devolve a resposta real.
  5. block    -> responde NXDOMAIN (ou sinkhole, conforme config.BLOCK_MODE).
  6. inspect  -> responde com o IP do proxy (que decide por URL/path depois).
"""
import asyncio
import logging
import time

from dnslib import AAAA, HTTPS, A, QTYPE, RCODE, RR, DNSRecord

import config
from db import database as db
from dns_engine import device_addressing, upstream
from dns_engine.resolver import rule_store

logger = logging.getLogger("dns_engine.server")


def _build_block_response(request: DNSRecord) -> bytes:
    reply = request.reply()
    if config.BLOCK_MODE == "sinkhole" and request.q.qtype == QTYPE.A:
        reply.add_answer(RR(request.q.qname, QTYPE.A, rdata=A(config.SINKHOLE_IP), ttl=60))
    elif config.BLOCK_MODE == "sinkhole" and request.q.qtype == QTYPE.AAAA:
        pass  # sem sinkhole IPv6 -> NOERROR sem respostas, forca fallback pra A
    else:
        reply.header.rcode = RCODE.NXDOMAIN
    return reply.pack()


_PROBE_INFRA_SUFFIX = "." + config.DOH_PUBLIC_DOMAIN


def _is_probe_infra_domain(domain: str) -> bool:
    """"probe.<dominio publico>" e suas subdominios aleatorios (ver migration
    0012_probe_cert_trust_rule no Django e templates/core/iphone_install_public.html)
    sao infraestrutura de teste de confianca de certificado -- nao trafego de
    familia nenhuma, nao precisam (nem se beneficiam) de endereco IPv6 por
    dispositivo. Preferir IPv6 aqui so adiciona um salto a mais que pode
    falhar (rede sem IPv6 de verdade/instavel -- ja documentado no projeto),
    fazendo a checagem de confianca parecer "sempre pendente" mesmo com o
    certificado ja confiavel no aparelho. Forcando resposta so-IPv4 pra esse
    dominio especifico, sem tocar no resto do endereçamento por dispositivo."""
    label = domain[: -len(_PROBE_INFRA_SUFFIX)] if domain.endswith(_PROBE_INFRA_SUFFIX) else domain
    return label == "probe" or label.endswith(".probe")


def _build_inspect_response(request: DNSRecord, device_token: str | None, domain: str = "") -> bytes:
    """Dominio que precisa de inspecao por URL (redirect ou regra por path):
    manda o cliente para o proxy, que decide com o path em maos.

    Prefere IPv6: cada dispositivo tem um endereco unico (ver
    dns_engine/device_addressing.py), e e assim que o proxy consegue saber
    de qual iPhone veio a conexao. O A record (IPv4) fica so como fallback
    generico -- sem esse endereco dedicado, o proxy nao identifica o
    dispositivo (mesmo efeito de nao ter token nenhum).

    Excecao: `*.probe.<dominio>`. Esses dominios sao infraestrutura de
    teste de confianca de certificado -- nao sao trafego de familia e nao
    precisam de endereco por device. Pior, redes brasileiras (CGNAT de
    Vivo/Claro/TIM) quase sempre nao tem IPv6 nativo roteado: iPhone
    recebe AAAA, tenta conectar, fica em SYN-SENT ate timeout de minutos
    enquanto o fetch do JS da UI ja desistiu. A UI nunca sai de "Pendente".
    Pra esses dominios respondemos so A (IPv4) e deixamos o nginx servir
    HTTPS com cert assinado pela CA mitmproxy -- se a CA ja esta confiada,
    o fetch passa; se nao, falha rapido e a UI continua "Pendente" com
    intencao certa."""
    is_probe = _is_probe_infra_domain(domain)
    reply = request.reply()
    if request.q.qtype == QTYPE.AAAA:
        ipv6 = (
            device_addressing.derive_ipv6_for_token(device_token)
            if device_token and not is_probe
            else None
        )
        if ipv6:
            device_addressing.ensure_address_assigned(ipv6)
            reply.add_answer(RR(request.q.qname, QTYPE.AAAA, rdata=AAAA(ipv6), ttl=30))
        # sem IPv6 configurado/derivavel: NOERROR sem resposta, cliente cai pro A.
    elif request.q.qtype == QTYPE.A:
        reply.add_answer(RR(request.q.qname, QTYPE.A, rdata=A(config.PROXY_PUBLIC_IP), ttl=30))
    elif request.q.qtype == QTYPE.HTTPS:
        # Responde explicitamente "so http/1.1, sem HTTP/3" pros dominios
        # monitorados -- sem isso, navegadores que ja negociaram QUIC/HTTP-3
        # com o site real antes de a regra existir podem continuar usando
        # essa conexao direta (cacheada por horas) e pular nosso proxy
        # inteiro, mesmo com o DNS certo. So o proxy TLS (porta 443/TCP)
        # sabe inspecionar por URL -- HTTP/3 roda por UDP e nao passa por ele.
        https_rdata = HTTPS.fromZone(["1", ".", "alpn=http/1.1", "no-default-alpn"])
        reply.add_answer(RR(request.q.qname, QTYPE.HTTPS, rdata=https_rdata, ttl=30))
    return reply.pack()


async def _handle_query(data: bytes, device_token: str | None = None) -> bytes | None:
    start = time.monotonic()
    try:
        request = DNSRecord.parse(data)
    except Exception:
        logger.warning("pacote DNS invalido descartado")
        return None

    qname = str(request.q.qname).rstrip(".")
    qtype_name = QTYPE.get(request.q.qtype, str(request.q.qtype))
    domain = db.normalize_domain(qname)

    device_token = device_token or config.DEV_DEVICE_TOKEN
    decision = rule_store.decide_dns(domain, device_token=device_token)

    if decision.kind == "allow":
        response = await upstream.forward(data)
        if response is None:
            reply = request.reply()
            reply.header.rcode = RCODE.SERVFAIL
            response = reply.pack()
    elif decision.kind == "block":
        response = _build_block_response(request)
    else:  # inspect
        response = _build_inspect_response(request, device_token, domain)

    elapsed_ms = int((time.monotonic() - start) * 1000)
    detail_bits = []
    if device_token:
        detail_bits.append(f"device={device_token}")
    if decision.rule:
        detail_bits.append(f"rule_id={decision.rule.id}")
    db.fire_and_forget(
        db.log_query(
            domain=domain,
            decision=decision.kind,
            qtype=qtype_name,
            detail=" ".join(detail_bits) or None,
            response_ms=elapsed_ms,
        )
    )
    return response


class _UdpServerProtocol(asyncio.DatagramProtocol):
    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        logger.debug("UDP datagram recebido de %s (%d bytes)", addr, len(data))
        task = asyncio.create_task(self._respond(data, addr))
        task.add_done_callback(self._log_task_result)

    def _log_task_result(self, task: asyncio.Task):
        exc = task.exception() if not task.cancelled() else None
        if exc is not None:
            logger.exception("erro processando consulta UDP", exc_info=exc)

    async def _respond(self, data, addr):
        response = await _handle_query(data)
        if response is not None:
            self.transport.sendto(response, addr)
            logger.debug("UDP resposta enviada para %s (%d bytes)", addr, len(response))
        else:
            logger.debug("UDP: nenhuma resposta gerada para %s", addr)


async def _handle_tcp_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    try:
        length_bytes = await reader.readexactly(2)
        length = int.from_bytes(length_bytes, "big")
        data = await reader.readexactly(length)
        response = await _handle_query(data)
        if response is not None:
            writer.write(len(response).to_bytes(2, "big") + response)
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionResetError):
        pass
    finally:
        writer.close()


async def _rules_reload_loop():
    while True:
        try:
            await rule_store.reload()
        except Exception:
            logger.exception("falha ao recarregar regras")
        await asyncio.sleep(config.RULES_RELOAD_INTERVAL)


async def run_dns_server(host: str = None, port: int = None, manage_rule_reload: bool = True):
    host = host or config.DNS_BIND_HOST
    port = port or config.DNS_BIND_PORT

    reload_task = None
    if manage_rule_reload:
        await db.init_db()
        await rule_store.reload()
        reload_task = asyncio.create_task(_rules_reload_loop())

    loop = asyncio.get_running_loop()
    udp_transport, _ = await loop.create_datagram_endpoint(
        _UdpServerProtocol, local_addr=(host, port)
    )
    tcp_server = await asyncio.start_server(_handle_tcp_client, host=host, port=port)

    logger.info("Servidor DNS ouvindo em %s:%d (UDP+TCP)", host, port)
    try:
        async with tcp_server:
            await tcp_server.serve_forever()
    finally:
        if reload_task:
            reload_task.cancel()
        udp_transport.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(run_dns_server())
