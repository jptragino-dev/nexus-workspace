from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.config import SECRET_KEY
from app.security import hash_password, verify_password
from tests.conftest import ADMIN, OPERATOR

PROTECTED = [
    ("get", "/dashboard"),
    ("get", "/clients"),
    ("get", "/plans"),
    ("get", "/charges"),
    ("get", "/clients/export.csv"),
    ("post", "/contracts/1/cancel"),
    ("get", "/auth/me"),
]


def test_password_hash_roundtrip():
    h = hash_password("segredo123")
    assert h.startswith("scrypt$") and "segredo123" not in h
    assert verify_password("segredo123", h)
    assert not verify_password("errada", h)
    assert hash_password("segredo123") != h  # salt aleatório
    assert not verify_password("x", "formato-invalido")


@pytest.mark.parametrize("method, path", PROTECTED)
def test_routes_require_token(anon, method, path):
    assert getattr(anon, method)(path).status_code == 401


def test_public_routes(anon):
    assert anon.get("/health").status_code == 200
    assert anon.get("/config").json() == {"demo": False}
    assert anon.get("/").status_code == 200


def test_login_and_me(anon):
    r = anon.post("/auth/login", data={"username": ADMIN[0].upper(), "password": ADMIN[1]})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer" and body["user"]["role"] == "admin"
    me = anon.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}).json()
    assert me["email"] == ADMIN[0]


@pytest.mark.parametrize("email, password", [(ADMIN[0], "errada"), ("ninguem@teste.dev", "qualquer")])
def test_login_rejects_bad_credentials_with_same_message(anon, email, password):
    r = anon.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 401
    assert r.json()["detail"] == "E-mail ou senha incorretos"  # não revela se o e-mail existe


@pytest.mark.parametrize(
    "token",
    [
        "nao-e-um-jwt",
        jwt.encode({"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, "outra-chave-qualquer-com-32-bytes!!"),
        jwt.encode({"sub": "1", "exp": datetime.now(UTC) - timedelta(seconds=1)}, SECRET_KEY),
        jwt.encode({"sub": "9999", "exp": datetime.now(UTC) + timedelta(hours=1)}, SECRET_KEY),
    ],
    ids=["malformado", "assinatura-errada", "expirado", "usuario-inexistente"],
)
def test_invalid_tokens_are_rejected(anon, token):
    assert anon.get("/dashboard", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_operator_can_operate_but_not_administer(api, operator_headers, client_id):
    h = operator_headers
    assert api.get("/dashboard", headers=h).status_code == 200
    assert api.get("/clients", headers=h).status_code == 200
    assert api.post("/plans", json={"name": "Novo", "price": 10}, headers=h).status_code == 403
    assert api.patch(f"/clients/{client_id}/active?active=false", headers=h).status_code == 403
    assert api.post("/contracts/1/cancel", headers=h).status_code == 403
    novo = {"email": "x@teste.dev", "name": "X", "password": "12345678"}
    assert api.post("/auth/users", json=novo, headers=h).status_code == 403


def test_admin_creates_user_who_can_login(api):
    body = {"email": "Novo@Teste.dev", "name": "Novo Operador", "password": "senha-forte-1"}
    r = api.post("/auth/users", json=body)
    assert r.status_code == 201 and r.json()["role"] == "operator"
    assert api.post("/auth/users", json=body).status_code == 409
    assert api.post("/auth/users", json={**body, "email": "y@t.dev", "password": "curta"}).status_code == 422
    login = api.post("/auth/login", data={"username": "novo@teste.dev", "password": "senha-forte-1"})
    assert login.status_code == 200


def test_deactivated_user_loses_access_immediately(api, operator_headers):
    from app.db import SessionLocal
    from app.models import User

    with SessionLocal() as db, db.begin():
        db.query(User).filter(User.email == OPERATOR[0]).update({"active": False})
    assert api.get("/dashboard", headers=operator_headers).status_code == 401
    r = api.post("/auth/login", data={"username": OPERATOR[0], "password": OPERATOR[1]})
    assert r.status_code == 401
