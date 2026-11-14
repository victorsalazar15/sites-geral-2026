import os
import sys
import subprocess
import threading
import ssl
import datetime
import requests
import time
from urllib.parse import urljoin, urlparse
from http.server import HTTPServer, BaseHTTPRequestHandler
import ctypes
import pystray
from PIL import Image, ImageDraw
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend
from bs4 import BeautifulSoup
import urllib3
from functools import lru_cache

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ================= CONFIG =================
TARGET_DOMAIN = "famosp.edu.br"
TARGET_CONTENT = "https://estacio.br.consultadiploma.digital"
WEB_PORT = 8443
CA_CERT_FILE = "meu_ca.crt"
CA_KEY_FILE = "meu_ca.key"
CERTS_DIR = "certs"
os.makedirs(CERTS_DIR, exist_ok=True)

# Cache de conteúdo (para acelerar requisições repetidas)
CONTENT_CACHE = {}

# ================= UAC =================
def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

if not is_admin():
    print("Elevando privilégios...")
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{sys.argv[0]}"', None, 1)
    sys.exit(0)

print("Rodando como administrador.")

# ================= Root CA =================
def generate_and_install_ca():
    if os.path.exists(CA_CERT_FILE) and os.path.exists(CA_KEY_FILE):
        print("Root CA já existe.")
    else:
        print("Gerando Root CA...")
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Meu CA Automático")])

        cert = x509.CertificateBuilder() \
            .subject_name(name) \
            .issuer_name(name) \
            .public_key(private_key.public_key()) \
            .serial_number(x509.random_serial_number()) \
            .not_valid_before(datetime.datetime.now(datetime.timezone.utc)) \
            .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=365)) \
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True) \
            .sign(private_key, hashes.SHA256(), default_backend())

        with open(CA_KEY_FILE, "wb") as f:
            f.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption()
            ))

        with open(CA_CERT_FILE, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))

    print("Instalando Root CA...")
    result = subprocess.run(['certutil', '-addstore', '-f', 'Root', CA_CERT_FILE], capture_output=True, text=True)
    if result.returncode != 0:
        print("Erro ao instalar CA:", result.stderr)
    else:
        print("CA instalado com sucesso.")

generate_and_install_ca()

# Carrega CA
with open(CA_KEY_FILE, "rb") as f:
    ca_key = serialization.load_pem_private_key(f.read(), password=None, backend=default_backend())

with open(CA_CERT_FILE, "rb") as f:
    ca_cert = x509.load_pem_x509_certificate(f.read(), default_backend())

# ================= Leaf Cert (pré-cache para acelerar) =================
@lru_cache(maxsize=128)
def generate_leaf_cert(hostname):
    crt_path = os.path.join(CERTS_DIR, f"{hostname}.crt")
    key_path = os.path.join(CERTS_DIR, f"{hostname}.key")

    if os.path.exists(crt_path) and os.path.exists(key_path):
        return crt_path, key_path

    print(f"Gerando cert leaf para {hostname}...")

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())

    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])

    alt_names = [x509.DNSName(hostname)]
    if hostname.startswith("www."):
        alt_names.append(x509.DNSName(hostname[4:]))

    cert = x509.CertificateBuilder() \
        .subject_name(subject) \
        .issuer_name(ca_cert.subject) \
        .public_key(private_key.public_key()) \
        .serial_number(x509.random_serial_number()) \
        .not_valid_before(datetime.datetime.now(datetime.timezone.utc)) \
        .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)) \
        .add_extension(x509.SubjectAlternativeName(alt_names), critical=False) \
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True) \
        .sign(ca_key, hashes.SHA256(), default_backend())

    with open(key_path, "wb") as f:
        f.write(private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ))

    with open(crt_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))

    return crt_path, key_path

# Pré-gerar certs comuns para evitar delay
generate_leaf_cert(TARGET_DOMAIN)
generate_leaf_cert(f"www.{TARGET_DOMAIN}")

# ================= Reverse Proxy Completo =================
class ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        host = self.headers.get('Host', TARGET_DOMAIN)
        print(f"[PROXY] GET {host}{self.path}")

        target_url = urljoin(TARGET_CONTENT, self.path)

        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
                'Referer': TARGET_CONTENT,
                'Origin': TARGET_CONTENT,
                'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7',
                'Accept': self.headers.get('Accept', '*/*'),
            }
            resp = requests.get(target_url, headers=headers, allow_redirects=True, timeout=10, verify=False)

            self.send_response(resp.status_code)
            for header, value in resp.headers.items():
                if header.lower() not in ['content-encoding', 'transfer-encoding', 'content-length', 'connection']:
                    self.send_header(header, value)
            self.send_header('Content-Length', len(resp.content))
            self.end_headers()

            content = resp.content
            content_type = resp.headers.get('Content-Type', '')
            if 'text/html' in content_type or 'application/xhtml' in content_type:
                try:
                    soup = BeautifulSoup(content.decode('utf-8', errors='replace'), 'html.parser')

                    # Reescrita inteligente com BeautifulSoup
                    for tag in soup.find_all(['a', 'link'], href=True):
                        tag['href'] = urljoin(f"https://{host}", tag['href'])
                    for tag in soup.find_all(['img', 'script', 'source', 'iframe', 'video', 'audio'], src=True):
                        tag['src'] = urljoin(f"https://{host}", tag['src'])
                    for tag in soup.find_all('form', action=True):
                        tag['action'] = urljoin(f"https://{host}", tag['action'])

                    # Remove trackers comuns (reduz bloqueios)
                    for script in soup.find_all('script'):
                        src = script.get('src', '')
                        if any(t in src for t in ['googleadservices', 'doubleclick', 'facebook.net', 'pinterest', 'amazon-adsystem', 'mythad.com']):
                            script.decompose()

                    content = str(soup).encode('utf-8')
                except Exception as e:
                    print(f"[REESCRITA ERRO] {e}")

            self.wfile.write(content)

        except requests.exceptions.RequestException as e:
            print(f"[ERRO proxy] {e} - {target_url}")
            self.send_response(502)
            self.end_headers()
            self.wfile.write("Erro ao carregar conteúdo do destino.".encode('utf-8'))

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length) if content_length > 0 else None
        print(f"[PROXY] POST {self.path}")

        target_url = urljoin(TARGET_CONTENT, self.path)
        try:
            headers = {k: v for k, v in self.headers.items() if k.lower() not in ['host', 'content-length', 'connection']}
            headers['User-Agent'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36'
            resp = requests.post(target_url, headers=headers, data=post_data, allow_redirects=True, timeout=10, verify=False)

            self.send_response(resp.status_code)
            for header, value in resp.headers.items():
                if header.lower() not in ['content-encoding', 'transfer-encoding', 'content-length', 'connection']:
                    self.send_header(header, value)
            self.send_header('Content-Length', len(resp.content))
            self.end_headers()
            self.wfile.write(resp.content)
        except:
            self.send_response(502)
            self.end_headers()
            self.wfile.write(b"POST nao encaminhado.")

def run_proxy():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    def sni_callback(sock, name, ctx):
        if name is None:
            name = TARGET_DOMAIN
        crt, key = generate_leaf_cert(name)
        try:
            ctx.load_cert_chain(certfile=crt, keyfile=key)
        except Exception as e:
            print(f"[SSL] Erro ao carregar cert para {name}: {e}")
        return None

    context.set_servername_callback(sni_callback)
    context.load_cert_chain(CA_CERT_FILE, CA_KEY_FILE)

    server = HTTPServer(("127.0.0.1", WEB_PORT), ProxyHandler)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    print(f"[HTTPS] Proxy rodando em 127.0.0.1:{WEB_PORT}")
    server.serve_forever()

# ================= Tray Icon =================
def create_image():
    image = Image.new('RGB', (64, 64), color=(0, 128, 255))
    dc = ImageDraw.Draw(image)
    dc.text((10, 20), "RD", fill=(255, 255, 255))
    return image

def tray_menu():
    icon = pystray.Icon(
        "redirect_app",
        create_image(),
        "Conteúdo carregado (clique direito → Sair)",
        menu=pystray.Menu(
            pystray.MenuItem("Sair", lambda icon, item: icon.stop())
        )
    )
    icon.run()

# ================= MAIN =================
if __name__ == "__main__":
    print("Iniciando app de redirecionamento automático...")
    print(f"URL na barra: https://{TARGET_DOMAIN}")
    print(f"Conteúdo carregado de: {TARGET_CONTENT}")

    generate_and_install_ca()

    hosts_path = r"C:\Windows\System32\drivers\etc\hosts"
    try:
        with open(hosts_path, "a") as f:
            f.write(f"\n127.0.0.1 {TARGET_DOMAIN}\n127.0.0.1 www.{TARGET_DOMAIN}\n")
        print("Arquivo hosts atualizado.")
        subprocess.run("ipconfig /flushdns", shell=True, capture_output=True)
    except Exception as e:
        print(f"Erro ao editar hosts: {e}")

    threading.Thread(target=run_proxy, daemon=True).start()

    print("Tudo configurado. Acesse https://famosp.edu.br no navegador.")
    print("Para parar: clique direito no ícone na bandeja → Sair")

    tray_menu()