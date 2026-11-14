"""Gera o perfil de configuracao (.mobileconfig) que o iPhone instala pra
passar a usar nosso DNS em qualquer rede (Wi-Fi ou dados moveis) e confiar no
certificado da nossa CA (necessario pro redirecionamento por URL em HTTPS).

Um perfil, dois payloads:
  1. com.apple.security.root  -- instala e confia o certificado raiz proprio.
  2. com.apple.dnsSettings.managed -- aponta o DNS do aparelho (DoH) pro
     token desse dispositivo especifico.

O perfil sai SEM ASSINATURA DIGITAL por enquanto -- o iPhone instala normal,
so mostra "Nao verificado" em vez do selo verde. Assinar de verdade (pra
tirar esse aviso) exige um certificado de assinatura proprio via OpenSSL
`smime -sign`, que ainda nao foi configurado (fica pra depois).
"""
import plistlib
import uuid
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding

import config


def _cert_der_bytes(ca_cert_path: str = None) -> bytes:
    pem = Path(ca_cert_path or config.CA_CERT_PATH).read_bytes()
    cert = x509.load_pem_x509_certificate(pem)
    return cert.public_bytes(Encoding.DER)


def build_mobileconfig(
    device_name: str,
    token: str,
    doh_domain: str,
    org_name: str = None,
    removal_disallowed: bool = False,
) -> bytes:
    """Monta o .mobileconfig (XML plist) pronto pra ser baixado e instalado.

    doh_domain: dominio publico onde o endpoint DoH esta exposto (ex:
    "controle.confiaro.com"), sem esquema nem barra final.
    """
    org_name = org_name or config.CA_ORG_NAME

    dns_payload = {
        "PayloadType": "com.apple.dnsSettings.managed",
        "PayloadIdentifier": f"com.confiaro.controleparental.dns.{token}",
        "PayloadUUID": str(uuid.uuid4()),
        "PayloadDisplayName": "Filtro de DNS - Controle Parental",
        "PayloadVersion": 1,
        "DNSSettings": {
            "DNSProtocol": "HTTPS",
            "ServerURL": f"https://{doh_domain}/dns-query/{token}",
        },
    }

    cert_payload = {
        "PayloadType": "com.apple.security.root",
        "PayloadIdentifier": f"com.confiaro.controleparental.ca.{token}",
        "PayloadUUID": str(uuid.uuid4()),
        "PayloadDisplayName": "Certificado - Controle Parental",
        "PayloadVersion": 1,
        "PayloadCertificateFileName": "controle-parental-ca.cer",
        "PayloadContent": _cert_der_bytes(),
    }

    profile = {
        "PayloadContent": [cert_payload, dns_payload],
        "PayloadDisplayName": f"Controle Parental - {device_name}",
        "PayloadIdentifier": f"com.confiaro.controleparental.{token}",
        "PayloadOrganization": org_name,
        "PayloadRemovalDisallowed": removal_disallowed,
        "PayloadType": "Configuration",
        "PayloadUUID": str(uuid.uuid4()),
        "PayloadVersion": 1,
        "PayloadDescription": (
            "Instala o filtro de DNS da familia e autoriza o certificado necessario "
            "para o redirecionamento de paginas especificas funcionar em sites HTTPS."
        ),
    }

    return plistlib.dumps(profile)
