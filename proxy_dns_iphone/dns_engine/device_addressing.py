"""Endereco IPv6 dedicado por dispositivo -- e assim que o proxy HTTP/TLS
(proxy/http_redirect.py, proxy/tls_proxy.py) consegue saber de qual iPhone
veio uma conexao, coisa que o DNS sozinho nao tem como sinalizar (so pode
variar o IP de resposta, nunca uma porta ou token).

Cada token de dispositivo vira um IPv6 unico e deterministico dentro do
bloco roteado pra VPS (normalmente um /48 ou maior, entregue de graca pela
maioria das provedoras). O DoH devolve esse IPv6 como resposta AAAA quando
a decisao e "inspect"; o proxy escuta em todos os enderecos desse bloco e
usa o IP local da conexao (nao o IP do cliente) pra saber qual token e.

So funciona se PDNS_IPV6_PROXY_PREFIX estiver configurado (com um bloco de
verdade roteado pra maquina) -- sem isso, cai de volta pro comportamento
antigo (device_token=None, sem diferenciar aparelho).
"""
import hashlib
import ipaddress
import logging
import shutil
import subprocess

import config

logger = logging.getLogger("dns_engine.device_addressing")

_assigned_addresses: set[str] = set()


def derive_ipv6_for_token(token: str) -> str | None:
    """Deriva um IPv6 estavel dentro do bloco configurado, a partir do hash
    do token. Mesma entrada sempre produz o mesmo endereco (nao precisa
    guardar mapeamento em lugar nenhum)."""
    if not config.IPV6_PROXY_PREFIX or not token:
        return None
    prefix = ipaddress.ip_network(config.IPV6_PROXY_PREFIX)
    if prefix.prefixlen % 8 != 0:
        raise ValueError("PDNS_IPV6_PROXY_PREFIX precisa ter tamanho multiplo de 8 bits (ex: /48, /56, /64)")
    host_bytes = 16 - (prefix.prefixlen // 8)
    prefix_bytes = prefix.network_address.packed[: 16 - host_bytes]
    digest = hashlib.sha256(token.encode("utf-8")).digest()
    addr_bytes = prefix_bytes + digest[:host_bytes]
    return str(ipaddress.IPv6Address(addr_bytes))


def ensure_address_assigned(ipv6: str) -> None:
    """Garante que este IPv6 esta atribuido na interface local (`ip -6 addr
    add`), pra o kernel aceitar conexoes destinadas a ele. Idempotente e
    silenciosa (cacheia o que ja tentou, ignora "ja existe"). So faz sentido
    rodar isso na maquina que efetivamente escuta as conexoes (VPS do
    proxy) -- em qualquer outro lugar (ex: Windows local) e um no-op seguro."""
    if not ipv6 or not config.IPV6_ASSIGN_LOCALLY or ipv6 in _assigned_addresses:
        return
    _assigned_addresses.add(ipv6)  # marca antes de tentar, nao adianta martelar se falhar sempre

    if shutil.which("ip") is None:
        return  # ambiente sem comando `ip` (ex: dev local no Windows) -- so ignora

    try:
        subprocess.run(
            ["ip", "-6", "addr", "add", f"{ipv6}/128", "dev", config.IPV6_PROXY_IFACE],
            capture_output=True,
            timeout=5,
        )
    except Exception:
        logger.exception("falha ao atribuir IPv6 %s na interface %s", ipv6, config.IPV6_PROXY_IFACE)
