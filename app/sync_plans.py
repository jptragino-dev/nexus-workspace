"""Sincroniza a tabela de planos do banco com app/catalog.py.

Cria/atualiza os planos do catálogo e desativa (sem excluir) os que saíram dele.
Execute: python -m app.sync_plans
"""

from sqlalchemy import select

from .catalog import PLANS
from .db import SessionLocal
from .models import Plan


def sync() -> None:
    with SessionLocal() as db, db.begin():
        existing = {p.name: p for p in db.scalars(select(Plan))}
        for name, description, price in PLANS:
            plan = existing.pop(name, None)
            if plan is None:
                db.add(Plan(name=name, description=description, price=price))
                print(f"Criado: {name} - R$ {price}")
            else:
                plan.description, plan.price, plan.active = description, price, True
                print(f"Atualizado: {name} - R$ {price}")
        for plan in existing.values():
            if plan.active:
                plan.active = False
                print(f"Desativado: {plan.name}")
    print("\nPlanos sincronizados com sucesso!")


if __name__ == "__main__":
    sync()
