"""Cliente de teste manual para o servidor DNS local (nslookup do Windows nao
aceita porta customizada facilmente, entao fazemos a consulta crua em Python)."""
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dnslib import DNSRecord, QTYPE


def query(domain: str, host="127.0.0.1", port=15353, qtype="A", timeout=3.0):
    q = DNSRecord.question(domain, qtype)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)
    sock.sendto(q.pack(), (host, port))
    data, _ = sock.recvfrom(4096)
    sock.close()
    return DNSRecord.parse(data)


if __name__ == "__main__":
    domains = [
        ("bet365.com", "A"),
        ("pornhub.com", "A"),
        ("google.com", "A"),
        ("xvideos.com", "A"),
    ]
    for domain, qtype in domains:
        try:
            resp = query(domain, qtype=qtype)
            rcode = resp.header.get_rcode()
            answers = [str(rr.rdata) for rr in resp.rr]
            print(f"{domain:20} rcode={rcode:10} answers={answers}")
        except socket.timeout:
            print(f"{domain:20} TIMEOUT")
