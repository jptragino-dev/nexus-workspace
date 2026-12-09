from datetime import date, timedelta

import pytest

from app.billing import add_months
from app.validators import valid_cnpj, valid_cpf
from tests.conftest import VALID_CNPJ, VALID_CPF

PAY = {"transaction_id": "E2E-123", "method": "pix", "amount": 500}


# --- Regras puras -----------------------------------------------------------


@pytest.mark.parametrize(
    "doc, ok",
    [
        ("529.982.247-25", True),
        ("52998224725", True),
        ("111.111.111-11", False),
        ("529.982.247-26", False),
        ("123", False),
    ],
)
def test_valid_cpf(doc, ok):
    assert valid_cpf(doc) is ok


@pytest.mark.parametrize(
    "doc, ok",
    [
        ("11.222.333/0001-81", True),
        ("11.222.333/0001-82", False),
        ("00000000000000", False),
        ("", False),
    ],
)
def test_valid_cnpj(doc, ok):
    assert valid_cnpj(doc) is ok


@pytest.mark.parametrize(
    "start, n, day, expected",
    [
        (date(2026, 1, 31), 1, 31, date(2026, 2, 28)),  # fevereiro curto
        (date(2024, 1, 31), 1, 31, date(2024, 2, 29)),  # ano bissexto
        (date(2026, 11, 10), 3, 10, date(2027, 2, 10)),  # virada de ano
        (date(2026, 3, 1), -3, 5, date(2025, 12, 5)),  # meses negativos
    ],
)
def test_add_months(start, n, day, expected):
    assert add_months(start, n, day) == expected


# --- Planos e clientes ------------------------------------------------------


def test_plan_name_is_unique(api, plan):
    assert api.post("/plans", json={"name": "Flex", "price": 300}).status_code == 409


def test_plan_price_must_be_positive(api):
    assert api.post("/plans", json={"name": "Grátis", "price": 0}).status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        {"person_type": "PF", "name": "Ana", "document": "123"},
        {"person_type": "PJ", "name": "Empresa", "document": VALID_CPF},  # CPF em PJ
        {"person_type": "XX", "name": "Ana", "document": VALID_CPF},
    ],
)
def test_client_rejects_invalid_data(api, body):
    assert api.post("/clients", json=body).status_code == 422


def test_client_document_is_unique_regardless_of_mask(api, client_id):
    body = {"person_type": "PF", "name": "Outra Ana", "document": "529.982.247-25"}
    assert api.post("/clients", json=body).status_code == 409


def test_client_search_by_name_and_document(api, client_id):
    api.post("/clients", json={"person_type": "PJ", "name": "Atlas Ltda", "document": VALID_CNPJ})
    assert [c["name"] for c in api.get("/clients?q=ana").json()] == ["Ana Lima"]
    assert [c["name"] for c in api.get("/clients?q=11.222").json()] == ["Atlas Ltda"]


def test_deactivate_client_blocks_new_contract(api, plan, client_id):
    assert api.patch(f"/clients/{client_id}/active?active=false").json()["active"] is False
    r = api.post(
        "/contracts",
        json={"client_id": client_id, "plan_id": plan["id"], "start_date": date.today().isoformat(), "due_day": 5},
    )
    assert r.status_code == 400


def test_export_csv(api, client_id):
    r = api.get("/clients/export.csv")
    assert r.headers["content-type"].startswith("text/csv")
    assert "Ana Lima" in r.text


def test_export_csv_neutralizes_formulas(api):
    body = {"person_type": "PJ", "name": '=HYPERLINK("http://x","y")', "document": VALID_CNPJ, "phone": "+55 11"}
    assert api.post("/clients", json=body).status_code == 201
    text = api.get("/clients/export.csv").text
    assert "'=HYPERLINK" in text and "'+55 11" in text


# --- Contratos e cobranças --------------------------------------------------


def test_contract_generates_monthly_charges(api, make_contract):
    assert make_contract(date(2026, 1, 1), months=3)["charges_created"] == 3
    dues = [c["due_date"] for c in api.get("/charges").json()]
    assert dues == ["2026-01-10", "2026-02-10", "2026-03-10"]


def test_inactive_plan_cannot_be_contracted(api, plan, client_id):
    from app.db import SessionLocal
    from app.models import Plan

    with SessionLocal() as db:
        db.get(Plan, plan["id"]).active = False
        db.commit()
    r = api.post(
        "/contracts",
        json={"client_id": client_id, "plan_id": plan["id"], "start_date": date.today().isoformat(), "due_day": 5},
    )
    assert r.status_code == 400


def test_overdue_is_derived_and_filterable(api, make_contract):
    make_contract(date.today() - timedelta(days=40), months=3)
    all_charges = api.get("/charges").json()
    overdue = api.get("/charges?status=overdue").json()
    pending = api.get("/charges?status=pending").json()
    assert overdue and all(c["status"] == "overdue" for c in overdue)
    assert len(overdue) + len(pending) == len(all_charges)
    assert api.get("/clients").json()[0]["overdue_charges"] == len(overdue)


def test_payment_rules(api, make_contract):
    make_contract(date.today(), months=2)
    first, second = (c["id"] for c in api.get("/charges").json())

    assert api.post(f"/charges/{first}/payments", json={**PAY, "amount": 1}).status_code == 422
    assert api.post(f"/charges/{first}/payments", json=PAY).status_code == 201
    assert api.post(f"/charges/{first}/payments", json=PAY).status_code == 409  # já paga
    assert api.post(f"/charges/{second}/payments", json=PAY).status_code == 409  # transação repetida
    assert api.post("/charges/9999/payments", json=PAY).status_code == 404
    assert api.get("/charges?status=paid").json()[0]["id"] == first


def test_cancel_contract_keeps_overdue_debt(api, make_contract):
    k = make_contract(date.today() - timedelta(days=40), months=4)
    r = api.post(f"/contracts/{k['id']}/cancel").json()
    statuses = [c["status"] for c in api.get("/charges").json()]
    assert r["status"] == "cancelled"
    assert r["charges_cancelled"] == statuses.count("cancelled") > 0
    assert "overdue" in statuses  # dívida vencida permanece
    assert api.post(f"/contracts/{k['id']}/cancel").status_code == 409


# --- Dashboard --------------------------------------------------------------


def test_dashboard_indicators(api, make_contract):
    today = date.today()
    make_contract(today - timedelta(days=40), months=3)
    charges = api.get("/charges").json()
    api.post(f"/charges/{charges[-1]['id']}/payments", json=PAY)

    d = api.get("/dashboard").json()
    assert d["clients"] == {"total": 1, "active": 1, "inactive": 0, "delinquent": 1}
    assert d["received_total"] == d["received_month"] == 500
    assert d["overdue_total"] + d["pending_total"] == 500 * 2
    assert d["monthly_revenue"] == [{"month": today.strftime("%Y-%m"), "value": 500}]
    assert d["clients_by_plan"] == [{"plan": "Flex", "count": 1}]


def test_health(api):
    assert api.get("/health").json() == {"status": "ok"}


def test_seed_populates_demo_data(anon):
    from app import seed
    from tests.conftest import login, reset_database

    reset_database()  # banco sem usuários: o seed cria os de demonstração
    seed.run()
    seed.run()  # idempotente
    email, _, _, password = seed.DEMO_USERS[0]
    h = login(anon, email, password)
    d = anon.get("/dashboard", headers=h).json()
    assert d["clients"]["total"] == len(seed.NAMES)
    assert d["clients"]["delinquent"] >= 1
    assert len(anon.get("/plans", headers=h).json()) == 13


def test_seed_creates_demo_users_even_with_existing_admin(anon):
    from app import seed
    from tests.conftest import login

    seed.run()  # o fixture já criou outros usuários (como faria ADMIN_EMAIL)
    for email, _, _, password in seed.DEMO_USERS:
        login(anon, email, password)


# --- Paginação e migrations -------------------------------------------------


def test_pagination_is_optional_and_reports_total(api, make_contract):
    make_contract(date(2026, 1, 1), months=5)
    full = api.get("/charges")
    assert len(full.json()) == 5 and full.headers["x-total-count"] == "5"
    page = api.get("/charges?limit=2&offset=2")
    assert [c["id"] for c in page.json()] == [c["id"] for c in full.json()[2:4]]
    assert page.headers["x-total-count"] == "5"
    assert api.get("/clients?limit=0").status_code == 422


def test_client_row_exposes_active_contract(api, make_contract):
    k = make_contract(date.today())
    assert api.get("/clients").json()[0]["contract_id"] == k["id"]
    api.post(f"/contracts/{k['id']}/cancel")
    assert api.get("/clients").json()[0]["contract_id"] is None


def test_migrations_match_models(anon):
    """Falha se alguém alterar models.py sem gerar a migration correspondente."""
    from alembic import command

    from app.bootstrap import alembic_config

    command.check(alembic_config())
