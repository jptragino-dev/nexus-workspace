"""Tarefas de inicialização: migrations, administrador inicial e dados de demonstração."""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from . import config
from .db import SessionLocal
from .models import User
from .security import hash_password

log = logging.getLogger("nexus")

MIGRATIONS = Path(__file__).parent / "migrations"


def alembic_config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    return cfg


def upgrade_db() -> None:
    """Aplica as migrations pendentes (idempotente)."""
    command.upgrade(alembic_config(), "head")


def ensure_admin() -> None:
    """Cria o administrador definido em ADMIN_EMAIL/ADMIN_PASSWORD se ainda não houver usuários."""
    if not (config.ADMIN_EMAIL and config.ADMIN_PASSWORD):
        return
    with SessionLocal() as db, db.begin():
        if db.scalar(select(User.id).limit(1)) is None:
            db.add(
                User(
                    email=config.ADMIN_EMAIL.lower(),
                    name="Administrador",
                    role="admin",
                    password_hash=hash_password(config.ADMIN_PASSWORD),
                )
            )
            log.info("Administrador inicial criado: %s", config.ADMIN_EMAIL)


def startup() -> None:
    upgrade_db()
    ensure_admin()
    if config.DEMO_MODE:
        from .seed import run as seed

        seed()
