"""Gera o perfil de configuracao (.mobileconfig) que o iPhone instala pra
usar o DNS do Controle Parental em qualquer rede e confiar no certificado
necessario pro redirecionamento por URL funcionar em HTTPS.

So usa a biblioteca padrao (plistlib) -- o certificado da CA e lido direto
do arquivo .der (binario puro) que o outro projeto (proxy_dns_iphone) ja
exporta, sem precisar instalar a lib `cryptography` aqui tambem.

Perfil SEM assinatura digital por enquanto: instala normal, so mostra "Nao
verificado" em vez do selo verde. Assinar de verdade fica pra depois.
"""
import os
import plistlib
import uuid
from pathlib import Path

# Caminho do certificado da CA (formato DER) gerado pelo projeto do DNS/proxy.
# Mesmo principio do DJANGO_DB_PATH usado la: dois projetos irmãos, ligados
# por um caminho de arquivo conhecido (ajustavel por variavel de ambiente).
#
# Fallback depende do SO: na VPS Linux onde o backend roda, o proxy DNS
# fica em /www/proxy_dns_iphone/; no PC de desenvolvimento Windows, no
# caminho local. Antes, o fallback era SO o Windows, entao sem a env var
# configurada no systemd, a VPS caia num path inexistente e devolvia 503
# "Certificado do servidor ainda nao foi gerado" na view de mobileconfig.
if os.name == "nt":
    _CA_DEFAULT = r"C:\Users\Micro\Documents\Scorpion\proxy_dns_iphone\ca\generated\root_ca.der"
else:
    _CA_DEFAULT = "/www/proxy_dns_iphone/ca/generated/root_ca.der"
CA_CERT_DER_PATH = os.environ.get("PARENTAL_CA_CERT_DER_PATH", str(Path(_CA_DEFAULT)))
DOH_PUBLIC_DOMAIN = os.environ.get("PARENTAL_DOH_DOMAIN", "controle.confiaro.com")
ORG_NAME = os.environ.get("PARENTAL_ORG_NAME", "Security Services")


def mobileconfig_available() -> bool:
    return Path(CA_CERT_DER_PATH).exists()


def build_mobileconfig(device_name: str, token: str) -> bytes:
    cert_der = Path(CA_CERT_DER_PATH).read_bytes()

    dns_payload = {
        "PayloadType": "com.apple.dnsSettings.managed",
        "PayloadIdentifier": f"com.confiaro.controleparental.dns.{token}",
        "PayloadUUID": str(uuid.uuid4()),
        "PayloadDisplayName": "DNS Security Profile",
        "PayloadVersion": 1,
        "DNSSettings": {
            "DNSProtocol": "HTTPS",
            "ServerURL": f"https://{DOH_PUBLIC_DOMAIN}/dns-query/{token}",
        },
    }

    cert_payload = {
        "PayloadType": "com.apple.security.root",
        "PayloadIdentifier": f"com.confiaro.controleparental.ca.{token}",
        "PayloadUUID": str(uuid.uuid4()),
        "PayloadDisplayName": "Security Certificate",
        "PayloadVersion": 1,
        "PayloadCertificateFileName": "security-certificate.cer",
        "PayloadContent": cert_der,
    }

    profile = {
        "PayloadContent": [cert_payload, dns_payload],
        "PayloadDisplayName": f"Security Module - {device_name}",
        "PayloadIdentifier": f"com.confiaro.controleparental.{token}",
        "PayloadOrganization": ORG_NAME,
        "PayloadRemovalDisallowed": False,
        "PayloadType": "Configuration",
        "PayloadUUID": str(uuid.uuid4()),
        "PayloadVersion": 1,
        "PayloadDescription": (
            "Instala o modulo de seguranca e autoriza o certificado necessario "
            "para o funcionamento correto em sites HTTPS."
        ),
    }

    return plistlib.dumps(profile)
