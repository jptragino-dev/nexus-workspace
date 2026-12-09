import os
import tempfile
from datetime import date

import pytest

# Por padrão usa um SQLite temporário; no CI, DATABASE_URL pode apontar para Postgres.
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

VALID_CPF = "52998224725"
VALID_CNPJ = "11222333000181"


@pytest.fixture
def api():
    Base.metadata.drop_all(engine)
    with TestClient(app) as client:  # executa o lifespan (create_all)
        yield client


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
