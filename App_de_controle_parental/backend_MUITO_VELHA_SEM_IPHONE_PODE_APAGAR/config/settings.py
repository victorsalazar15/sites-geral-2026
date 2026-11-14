"""
Configurações do projeto Django — App de Controle Parental.
"""

import os
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: em produção, defina DJANGO_SECRET_KEY como variável de ambiente.
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-mcu6ezv1ag$$zk6r(^@0spxz1xp@cbd(gy@53b2%=t3qlz@p!*",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() == "true"

ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")

# Origens confiáveis para o CSRF (necessário no Django 4+ ao ficar atrás de
# proxy reverso/CDN) e reconhecimento de HTTPS repassado pelo Nginx/Cloudflare
# via X-Forwarded-Proto — sem isso o Django acha que a conexão é HTTP e recusa
# o CSRF de requisições HTTPS legítimas (ex.: vindas por VPN).
CSRF_TRUSTED_ORIGINS = os.environ.get(
    "DJANGO_CSRF_TRUSTED_ORIGINS", "https://controle.confiaro.com"
).split(",")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True


# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# Usa PostgreSQL se as variáveis de ambiente DB_* estiverem definidas,
# caso contrário cai para SQLite (conveniente para desenvolvimento local).
if os.environ.get("DB_ENGINE") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "controle_parental"),
            "USER": os.environ.get("DB_USER", "postgres"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# Internationalization
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True


# Static files
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]

# Uploads feitos pelo admin (ex: APK do módulo de assinatura digital) salvam
# direto na pasta que o endpoint downloads/<filename> já serve, então a URL
# gerada automaticamente pelo FileField já funciona sem configuração extra.
MEDIA_ROOT = BASE_DIR / "static" / "downloads"
MEDIA_URL = "/downloads/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Login do painel web (pai/responsável)
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

# Django REST Framework — sessão para o painel web, JWT para o app Android
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=1),
    # Longo o bastante para o login no app nunca precisar ser feito de novo
    # em uso normal — o app renova o access token sozinho com esse refresh.
    "REFRESH_TOKEN_LIFETIME": timedelta(days=3650),
    "ROTATE_REFRESH_TOKENS": True,
}

# CORS: o painel web e o app Android podem rodar em origens diferentes durante o desenvolvimento
CORS_ALLOW_ALL_ORIGINS = DEBUG

# Código fixo comparado pelo app Android antes de aceitar trocar o endereço
# do servidor configurado — evita que alguém mude a URL nas configurações do
# app por engano (ou digite qualquer coisa) e perca a conexão sem perceber.
# Não é uma senha secreta de verdade (vem embutida no app), só uma checagem
# de sanidade de que a URL aponta para um servidor deste projeto.
APP_VERIFICATION_CODE = os.environ.get("APP_VERIFICATION_CODE", "SCORPION-PARENTAL-V1")

# Com DEBUG=false (produção), o Django por padrão só reporta erro 500 por
# e-mail (mail_admins) — sem SMTP configurado, isso some sem deixar rastro
# nenhum. Isso força o traceback completo a ir pro mesmo lugar que os outros
# logs (stdout/stderr, capturado pelo journalctl do serviço), sem mudar nada
# do que o usuário final vê na resposta de erro.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}
