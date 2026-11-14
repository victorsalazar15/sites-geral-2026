import os
import sys
import subprocess
import threading
import ssl
import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
import ctypes
import pystray
from PIL import Image, ImageDraw
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.backends import default_backend

# ================= CONFIG =================
TARGET_DOMAIN = "estacio.br"
REDIRECT_TO = "https://estacio.br.consultadiploma.digital"
WEB_PORT = 8443
CA_CERT_FILE = "meu_ca.crt"
CA_KEY_FILE = "meu_ca.key"
CERTS_DIR = "certs"
os.makedirs(CERTS_DIR, exist_ok=True)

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

    # Instalar silenciosamente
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

# ================= Leaf Cert =================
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

# ================= Proxy =================
class RedirectHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        host = self.headers.get('Host', TARGET_DOMAIN)
        print(f"[PROXY] Requisição: {host}{self.path} → {REDIRECT_TO}")
        self.send_response(301)
        self.send_header("Location", REDIRECT_TO + self.path)
        self.end_headers()
        self.wfile.write(b"Redirecionando...")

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
        return None  # sucesso

    context.set_servername_callback(sni_callback)
    context.load_cert_chain(CA_CERT_FILE, CA_KEY_FILE)  # fallback

    server = HTTPServer(("127.0.0.1", WEB_PORT), RedirectHandler)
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
        "Redirect Ativo (clique direito → Sair)",
        menu=pystray.Menu(
            pystray.MenuItem("Sair", lambda icon, item: icon.stop())
        )
    )
    icon.run()

# ================= MAIN =================
if __name__ == "__main__":
    print("Iniciando app de redirecionamento automático...")
    print(f"Domínio alvo: {TARGET_DOMAIN}")
    print(f"Redirect para: {REDIRECT_TO}")

    # Configura tudo
    generate_and_install_ca()

    # Edita hosts automaticamente
    hosts_path = r"C:\Windows\System32\drivers\etc\hosts"
    try:
        with open(hosts_path, "a") as f:
            f.write(f"\n127.0.0.1 {TARGET_DOMAIN}\n127.0.0.1 www.{TARGET_DOMAIN}\n")
        print("Arquivo hosts atualizado.")
        subprocess.run("ipconfig /flushdns", shell=True, capture_output=True)
    except Exception as e:
        print(f"Erro ao editar hosts: {e}")

    # Inicia proxy no fundo
    threading.Thread(target=run_proxy, daemon=True).start()

    print("Tudo configurado. O redirect está ativo.")
    print("Para parar: clique direito no ícone na bandeja → Sair")

    # Ícone na bandeja
    tray_menu()