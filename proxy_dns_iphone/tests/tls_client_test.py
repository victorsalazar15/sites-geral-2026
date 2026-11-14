"""Cliente de teste TLS puro em Python (evita quirks do curl/schannel no Windows)."""
import socket
import ssl
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config


def test(domain: str, path: str, port: int = 8443):
    ctx = ssl.create_default_context(cafile=str(config.CA_CERT_PATH))
    raw = socket.create_connection(("127.0.0.1", port), timeout=8)
    tls_sock = ctx.wrap_socket(raw, server_hostname=domain)
    req = f"GET {path} HTTP/1.1\r\nHost: {domain}\r\nConnection: close\r\n\r\n"
    tls_sock.sendall(req.encode())
    chunks = []
    try:
        while True:
            chunk = tls_sock.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
    except (ssl.SSLError, ConnectionResetError, OSError) as e:
        print(f"  (leitura interrompida: {e})")
    data = b"".join(chunks)
    cert = tls_sock.getpeercert()
    print(f"--- {domain}{path} ---")
    print("cert subject:", cert.get("subject") if cert else None)
    print(data.decode(errors="replace")[:400])
    tls_sock.close()


if __name__ == "__main__":
    test("bet365.com", "/")
    test("pornhub.com", "/brasileiras")
