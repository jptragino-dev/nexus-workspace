"""Popula um banco de demonstração com dados FICTÍCIOS.

Execute: python -m app.seed
Só age em banco vazio; não execute em um banco de produção.
"""

import random
from datetime import date

from sqlalchemy import select

from .billing import add_months
from .bootstrap import upgrade_db
from .catalog import PLANS
from .db import SessionLocal
from .models import Charge, Client, Contract, Payment, Plan, User
from .security import hash_password

NAMES = [
    "Marina Alves",
    "Studio Fénix Ltda",
    "Rafael Tonelli",
    "Cláudia Reis",
    "Oficina Pixel ME",
    "Bruno Nakamura",
    "Helena Prado",
    "Vértice Contabilidade",
    "Diego Marques",
    "Lúcia Fontes",
    "Atlas Jurídico",
    "Tiago Braga",
]
COMPANY_MARKERS = ("Ltda", "ME", "Contabilidade", "Jurídico")
INACTIVE = {9}  # índices de clientes inativos
LATE = {2, 6}  # índices de clientes com cobranças em atraso

# Usuários de demonstração (exibidos na tela de login quando DEMO_MODE=true)
DEMO_USERS = [
    ("admin@nexus.dev", "Administrador Demo", "admin", "admin123"),
    ("operador@nexus.dev", "Operador Demo", "operator", "operador123"),
]


def fake_cpf(rng: random.Random) -> str:
    d = [rng.randint(0, 9) for _ in range(9)]
    for n in (9, 10):
        d.append((sum(v * (n + 1 - i) for i, v in enumerate(d)) * 10 % 11) % 10)
    return "".join(map(str, d))


def fake_cnpj(rng: random.Random) -> str:
    d = [rng.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    for w in (w1, [6] + w1):
        r = sum(v * x for v, x in zip(d, w, strict=False)) % 11
        d.append(0 if r < 2 else 11 - r)
    return "".join(map(str, d))


def run() -> None:
    rng = random.Random(7)
    today = date.today()
    upgrade_db()

    with SessionLocal() as db, db.begin():
        # Cria cada usuário de demonstração que faltar, mesmo que ADMIN_EMAIL já tenha criado outro usuário:
        # a tela de login exibe estas credenciais quando DEMO_MODE=true.
        existing = set(db.scalars(select(User.email)))
        db.add_all(
            User(email=e, name=n, role=r, password_hash=hash_password(p))
            for e, n, r, p in DEMO_USERS
            if e not in existing
        )
        if db.query(Client).count():
            print("Banco já possui clientes. Nenhum dado foi alterado.")
            return

        plans = [Plan(name=n, description=d, price=p) for n, d, p in PLANS]
        db.add_all(plans)

        for i, name in enumerate(NAMES):
            pj = any(m in name for m in COMPANY_MARKERS)
            client = Client(
                person_type="PJ" if pj else "PF",
                name=name,
                document=fake_cnpj(rng) if pj else fake_cpf(rng),
                email=f"contato{i}@exemplo.com",
                active=i not in INACTIVE,
            )
            plan = rng.choice(plans)
            contract = Contract(
                client=client,
                plan=plan,
                price=plan.price,
                start_date=add_months(today, -rng.randint(3, 8), 1),
                due_day=rng.choice([5, 10, 15]),
                status="active" if client.active else "ended",
            )
            db.add(contract)

            for m in range(10):
                due = add_months(contract.start_date, m, contract.due_day)
                charge = Charge(contract=contract, due_date=due, amount=plan.price)
                db.add(charge)
                recent = add_months(today, -1, 1) <= due
                if due < today and not (i in LATE and recent):
                    charge.status = "paid"
                    db.add(
                        Payment(
                            charge=charge,
                            transaction_id=f"DEMO-{i:02d}-{m:02d}",
                            method=rng.choice(["pix", "boleto"]),
                            amount=charge.amount,
                            paid_at=due,
                        )
                    )

    print(f"Dados fictícios criados: {len(PLANS)} planos e {len(NAMES)} clientes.")


if __name__ == "__main__":
    run()
