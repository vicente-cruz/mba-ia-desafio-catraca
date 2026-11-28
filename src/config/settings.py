"""Configurações. Variáveis de ambiente com defaults locais seguros (sem segredos reais)."""
import os
from pathlib import Path
from urllib.parse import urlparse

from psycopg import IsolationLevel

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-catraca")
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = ["*"]

# Apps de feature são descobertas por diretório: cada feature adiciona o seu pacote em src/<app>/
# sem editar este arquivo (evita conflitos de merge entre branches paralelas). A ordem é fixa.
FEATURE_APPS = ["accounts", "events", "tickets", "storefront", "partner_api", "operations", "dashboard"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "common",
] + [app for app in FEATURE_APPS if (BASE_DIR / app / "apps.py").exists()]

if "accounts" in INSTALLED_APPS:
    AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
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
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"

_db = urlparse(os.environ.get("DATABASE_URL", "postgres://catraca:catraca@db:5432/catraca"))
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _db.path.lstrip("/"),
        "USER": _db.username,
        "PASSWORD": _db.password,
        "HOST": _db.hostname,
        "PORT": _db.port or 5432,
        # READ COMMITTED explícito; a consistência vem do lock de linha do evento (R07, ver README).
        "OPTIONS": {"isolation_level": IsolationLevel.READ_COMMITTED},
        "CONN_MAX_AGE": 60,
    }
}

AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"}]
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = False
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "/entrar/"
SESSION_COOKIE_HTTPONLY = True

# Gateway simulado: "default" segue o brief (2-5s / 30-40s); "fast" é só para testes automatizados.
GATEWAY_MODE = os.environ.get("GATEWAY_MODE", "default")
PARTNER_API_KEY = os.environ.get("PARTNER_API_KEY", "catraca-demo-partner-key")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
