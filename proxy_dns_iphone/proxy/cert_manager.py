"""Gera e cacheia certificados folha por dominio, assinados pela CA propria,
para o proxy TLS poder terminar HTTPS dos dominios que precisa inspecionar.

Cada dominio (SNI) recebe seu proprio certificado leaf, gerado sob demanda na
primeira conexao e depois cacheado em memoria e em disco (sobrevive a reinicios).
"""
import datetime
import ssl
import tempfile
from pathlib import Path
from threading import Lock

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

import config

_LEAF_VALIDITY_DAYS = 365


class CertManager:
    def __init__(self):
        config.LEAF_CERT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self._ca_key = serialization.load_pem_private_key(
            config.CA_KEY_PATH.read_bytes(), password=None
        )
        self._ca_cert = x509.load_pem_x509_certificate(config.CA_CERT_PATH.read_bytes())
        self._context_cache: dict[str, ssl.SSLContext] = {}
        self._lock = Lock()

    def _domain_dir(self, domain: str) -> Path:
        safe = domain.replace("*", "_wildcard_")
        d = config.LEAF_CERT_CACHE_DIR / safe
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _load_from_disk(self, domain: str) -> tuple[bytes, bytes] | None:
        d = self._domain_dir(domain)
        cert_path, key_path = d / "cert.pem", d / "key.pem"
        if not (cert_path.exists() and key_path.exists()):
            return None
        cert_bytes = cert_path.read_bytes()
        cert = x509.load_pem_x509_certificate(cert_bytes)
        if cert.not_valid_after_utc <= datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1):
            return None  # expirado ou expirando -> regera
        return cert_bytes, key_path.read_bytes()

    def _generate_leaf(self, domain: str) -> tuple[bytes, bytes]:
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = datetime.datetime.now(datetime.timezone.utc)

        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, domain)])
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(self._ca_cert.subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(hours=1))
            .not_valid_after(now + datetime.timedelta(days=_LEAF_VALIDITY_DAYS))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(domain)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    key_encipherment=True,
                    content_commitment=False,
                    key_cert_sign=False,
                    crl_sign=False,
                    data_encipherment=False,
                    key_agreement=False,
                    encipher_only=False,
                    decipher_only=False,
                ),
                critical=True,
            )
            .add_extension(
                x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
            )
            .sign(self._ca_key, hashes.SHA256())
        )

        cert_pem = cert.public_bytes(serialization.Encoding.PEM)
        key_pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )

        d = self._domain_dir(domain)
        (d / "cert.pem").write_bytes(cert_pem)
        (d / "key.pem").write_bytes(key_pem)
        return cert_pem, key_pem

    def get_context_for_domain(self, domain: str) -> ssl.SSLContext:
        """Devolve (gerando/cacheando se preciso) um SSLContext pronto para
        terminar TLS respondendo como se fosse `domain`."""
        with self._lock:
            ctx = self._context_cache.get(domain)
            if ctx is not None:
                return ctx

            pair = self._load_from_disk(domain) or self._generate_leaf(domain)
            cert_pem, key_pem = pair

            # ssl.SSLContext.load_cert_chain exige caminhos de arquivo (ou usa buffers via
            # load_cert_chain nao suporta bytes direto em todas versoes) -> gravamos em temp.
            with tempfile.NamedTemporaryFile(suffix=".pem", delete=False) as cert_f:
                cert_f.write(cert_pem)
                cert_file = cert_f.name
            with tempfile.NamedTemporaryFile(suffix=".pem", delete=False) as key_f:
                key_f.write(key_pem)
                key_file = key_f.name

            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(certfile=cert_file, keyfile=key_file)
            self._context_cache[domain] = ctx
            return ctx


_manager: CertManager | None = None


def get_cert_manager() -> CertManager:
    global _manager
    if _manager is None:
        _manager = CertManager()
    return _manager
