import os
from datetime import timedelta

# Carrega variáveis do .env (se python-dotenv estiver instalado)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "crbm-secret-2025-altere-em-producao!")
    BASE_DIR    = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(os.path.abspath(os.path.dirname(__file__)), 'crbm.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME     = timedelta(hours=8)
    SESSION_COOKIE_HTTPONLY        = True
    SESSION_COOKIE_SAMESITE        = "Lax"
    MAX_CONTENT_LENGTH             = 16 * 1024 * 1024
    SISTEMA_NOME                   = "CRBM — Serviços Online"

    # ── Credenciais do admin (lidas do .env) ──────────────────────────────────
    ADMIN_USUARIO = os.environ.get("ADMIN_USUARIO", "admin")
    ADMIN_SENHA   = os.environ.get("ADMIN_SENHA",   "crbm@2025")

    # ── E-mail / SMTP (cPanel, Hostinger ou similar) ───────────────────────────
    # Configure no arquivo .env:
    #   MAIL_SERVER=mail.seudominio.com.br
    #   MAIL_PORT=465
    #   MAIL_USE_SSL=true
    #   MAIL_USERNAME=notificacoes@seudominio.com.br
    #   MAIL_PASSWORD=sua_senha_aqui
    #   MAIL_DEFAULT_SENDER=CRBM Notificações <notificacoes@seudominio.com.br>
    #   MAIL_SISTEMA_URL=https://seudominio.com.br
    MAIL_SERVER          = os.environ.get("MAIL_SERVER",   "mail.seudominio.com.br")
    MAIL_PORT            = int(os.environ.get("MAIL_PORT", 465))
    MAIL_USE_SSL         = os.environ.get("MAIL_USE_SSL",  "true").lower()  == "true"
    MAIL_USE_TLS         = os.environ.get("MAIL_USE_TLS",  "false").lower() == "true"
    MAIL_USERNAME        = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD        = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER  = os.environ.get(
        "MAIL_DEFAULT_SENDER",
        "CRBM Notificações <notificacoes@seudominio.com.br>",
    )
    # URL pública do sistema — usada nos links dos e-mails
    MAIL_SISTEMA_URL     = os.environ.get("MAIL_SISTEMA_URL", "http://127.0.0.1:4100")
