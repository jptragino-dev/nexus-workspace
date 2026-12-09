import os
import tempfile
from datetime import date

import pytest

# Por padrão usa um SQLite temporário; no CI, DATABASE_URL pode apontar para Postgres.
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ.setdefault("SECRET_KEY", "test-secret-key-com-pelo-menos-32-bytes!")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402

VALID_CPF = "52998224725"
VALID_CNPJ = "11222333000181"
ADMIN = ("admin@teste.dev", "senha-admin")
OPERATOR = ("operador@teste.dev", "senha-operador")


def reset_database() -> None:
    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))


def login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def anon():
    """Cliente HTTP sem autenticação, com banco recém-migrado."""
    reset_database()
    with TestClient(app) as client:  # executa o lifespan (migrations)
        with SessionLocal() as db, db.begin():
            for (email, pwd), role in ((ADMIN, "admin"), (OPERATOR, "operator")):
                db.add(User(email=email, name=role.title(), role=role, password_hash=hash_password(pwd)))
        yield client


@pytest.fixture
def api(anon):
    """Cliente autenticado como administrador."""
    anon.headers.update(login(anon, *ADMIN))
    return anon


@pytest.fixture
def operator_headers(anon):
    return login(anon, *OPERATOR)


@pytest.fixture
def plan(api):
    return api.post("/plans", json={"name": "Flex", "price": 500}).json()


@pytest.fixture
def client_id(api):
    body = {"person_type": "PF", "name": "Ana Lima", "document": VALID_CPF}
    return api.post("/clients", json=body).json()["id"]


@pytest.fixture
def make_contract(api, plan, client_id):
    def _make(start: date, months: int = 3, due_day: int = 10):
        r = api.post(
            "/contracts",
            json={
                "client_id": client_id,
                "plan_id": plan["id"],
                "start_date": start.isoformat(),
                "due_day": due_day,
                "months": months,
            },
        )
        assert r.status_code == 201, r.text
        return r.json()

    return _make
