"""Configuração lida de variáveis de ambiente (12-factor)."""

import os
import secrets
import warnings


def _bool(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "sim"}


def _database_url() -> str:
    url = os.getenv("DATABASE_URL") or "sqlite:///./NexusWorkspace.db"
    # Provedores como Render/Heroku entregam "postgres://"; o SQLAlchemy usa psycopg 3 explicitamente.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


DATABASE_URL = _database_url()

SECRET_KEY = os.getenv("SECRET_KEY") or ""
if not SECRET_KEY:
    SECRET_KEY = secrets.token_urlsafe(32)
    warnings.warn("SECRET_KEY não definida: usando chave aleatória (tokens expiram a cada reinício).", stacklevel=1)

TOKEN_TTL_MINUTES = int(os.getenv("TOKEN_TTL_MINUTES", "480"))

# Modo demonstração: popula o banco vazio na inicialização e exibe as credenciais de teste no login.
DEMO_MODE = _bool("DEMO_MODE")

# Cria um administrador na inicialização se ainda não houver usuários.
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
