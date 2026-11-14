import os
import secrets
import warnings
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent

# Carrega o .env (se existir) nas variaveis de ambiente do processo. Nao
# sobrescreve variaveis ja definidas no ambiente (ex: systemd Environment=),
# entao e seguro chamar mesmo quando o deploy nao usa arquivo .env.
load_dotenv(BASE_DIR / ".env")


def build_config():
    """Le as variaveis de ambiente a cada chamada (nao no import do modulo),
    para que testes/processos distintos possam configurar o app via
    variaveis de ambiente sem ficar preso ao primeiro `import config`."""
    is_prod = os.environ.get("FLASK_ENV") == "production"
    # debug e uma variavel PROPRIA, com padrao seguro (desligado). Nunca
    # derivamos ela de FLASK_ENV -- se alguem esquecer de setar FLASK_ENV
    # num servidor real, o debug (que expoe o console interativo do Werkzeug
    # e permite execucao de codigo arbitrario) continua desligado.
    debug = os.environ.get("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes")
    # padrao SEGURO: nao deixar buscador indexar, a menos que alguem ligue
    # NOINDEX=false explicitamente quando o site for realmente ao ar para
    # o publico geral (ver app.py: header X-Robots-Tag + /robots.txt).
    noindex = os.environ.get("NOINDEX", "true").strip().lower() not in ("0", "false", "no")

    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        secret_key = secrets.token_hex(32)
        warnings.warn(
            "SECRET_KEY nao definida no ambiente -- usando uma chave aleatoria "
            "temporaria (as sessoes serao invalidadas a cada reinicio). Defina "
            "SECRET_KEY no seu .env antes de ir para producao.",
            stacklevel=2,
        )

    admin_password = os.environ.get("ADMIN_PASSWORD")
    if not admin_password:
        warnings.warn(
            "ADMIN_PASSWORD nao definida no ambiente -- o login do painel "
            "administrativo (/admin) ficara sempre bloqueado ate que ela seja "
            "definida no .env.",
            stacklevel=2,
        )

    return {
        "SECRET_KEY": secret_key,
        "ADMIN_PASSWORD": admin_password,
        "DATABASE_PATH": os.environ.get("DATABASE_PATH", str(BASE_DIR / "instance" / "crfmg.sqlite3")),
        "UPLOAD_DIR": os.environ.get("UPLOAD_DIR", str(BASE_DIR / "uploads")),
        "MAX_CONTENT_LENGTH": 80 * 1024 * 1024,  # ate ~6-8 arquivos de 10 MB enviados juntos na pagina de anexos
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": is_prod,
        "WTF_CSRF_ENABLED": True,
        "WTF_CSRF_TIME_LIMIT": None,
        "RATELIMIT_STORAGE_URI": os.environ.get("RATELIMIT_STORAGE_URI", "memory://"),
        "DEBUG": debug,
        "NOINDEX": noindex,
    }
