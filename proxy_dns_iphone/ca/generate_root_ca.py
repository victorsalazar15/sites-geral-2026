"""Gera a Autoridade Certificadora (CA) raiz propria, usada para assinar
certificados dinamicos dos dominios que o proxy TLS precisa inspecionar.

A CHAVE PRIVADA DESSA CA E O SEGREDO MAIS SENSIVEL DO SISTEMA: quem a tiver
pode assinar certificados para qualquer dominio, aceitos pelos dispositivos
que confiam nela. Deve ficar so na VPS, com permissao restrita, nunca versionada.

Uso:
    python -m ca.generate_root_ca
"""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

import config


def generate_root_ca(force: bool = False) -> tuple[Path, Path]:
    config.CA_DIR.mkdir(parents=True, exist_ok=True)

    if config.CA_KEY_PATH.exists() and config.CA_CERT_PATH.exists() and not force:
        print(f"CA ja existe em {config.CA_DIR} (use force=True para regerar).")
        return config.CA_KEY_PATH, config.CA_CERT_PATH

    # 2048 bits (nao 4096): tamanho padrao, testado exaustivamente em todo
    # tipo de cliente/biblioteca -- ja vimos na pratica um bug raro de
    # compatibilidade entre versoes da lib `cryptography`/OpenSSL especifico
    # de uma chave 4096 (mesma assinatura verificava OK numa maquina e
    # INVALIDA em outra, apesar dos bytes serem identicos). 2048 bits e mais
    # que suficiente pra esse uso e reduz a chance de esbarrar nesse tipo de
    # edge case de novo.
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, config.CA_ORG_NAME),
            x509.NameAttribute(NameOID.COMMON_NAME, config.CA_COMMON_NAME),
        ]
    )

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_cert_sign=True,
                crl_sign=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .sign(key, hashes.SHA256())
    )

    config.CA_KEY_PATH.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    config.CA_CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    # Tambem em DER, puro binario, sem PEM/base64 -- pro backend Django poder
    # ler o certificado pra montar o .mobileconfig sem precisar instalar a
    # biblioteca `cryptography` la (so um plistlib.dumps com bytes crus).
    config.CA_CERT_PATH.with_suffix(".der").write_bytes(cert.public_bytes(serialization.Encoding.DER))

    try:
        config.CA_KEY_PATH.chmod(0o600)
    except NotImplementedError:
        pass  # Windows nao suporta chmod POSIX; restringir via ACL manualmente se necessario.

    print(f"CA raiz gerada:\n  chave:      {config.CA_KEY_PATH}\n  certificado: {config.CA_CERT_PATH}")
    return config.CA_KEY_PATH, config.CA_CERT_PATH


if __name__ == "__main__":
    generate_root_ca(force="--force" in sys.argv)
