import pytest
from alembic import command
from sqlalchemy import inspect

from app import bootstrap, config
from app.db import engine


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("postgres://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql+psycopg://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("sqlite:///./x.db", "sqlite:///./x.db"),
    ],
)
def test_database_url_normalization(monkeypatch, raw, expected):
    monkeypatch.setenv("DATABASE_URL", raw)
    assert config._database_url() == expected


def test_ensure_admin_only_when_no_users(anon, monkeypatch):
    from tests.conftest import reset_database

    reset_database()
    bootstrap.upgrade_db()
    monkeypatch.setattr(config, "ADMIN_EMAIL", "Chefe@Empresa.com")
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "senha-inicial")
    bootstrap.ensure_admin()
    bootstrap.ensure_admin()  # idempotente

    r = anon.post("/auth/login", data={"username": "chefe@empresa.com", "password": "senha-inicial"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "admin"


def test_migration_downgrade_and_upgrade(anon):
    cfg = bootstrap.alembic_config()
    command.downgrade(cfg, "base")
    assert "clients" not in inspect(engine).get_table_names()
    command.upgrade(cfg, "head")
    assert {"clients", "plans", "contracts", "charges", "payments", "users"} <= set(inspect(engine).get_table_names())
