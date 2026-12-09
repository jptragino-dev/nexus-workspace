from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..auth import AdminUser, current_user
from ..billing import add_months
from ..db import get_db
from ..models import Charge, Client, Contract, Plan
from ..schemas import ContractIn

router = APIRouter(prefix="/contracts", tags=["Contratos"], dependencies=[Depends(current_user)])


@router.post("", status_code=201)
def create_contract(c: ContractIn, db: Session = Depends(get_db)):
    """Cria o contrato e já gera as cobranças mensais com o preço vigente do plano."""
    client, plan = db.get(Client, c.client_id), db.get(Plan, c.plan_id)
    if not client or not plan:
        raise HTTPException(404, "Cliente ou plano não encontrado")
    if not client.active:
        raise HTTPException(400, "Cliente inativo não pode receber novo contrato")
    if not plan.active:
        raise HTTPException(400, "Este plano está desativado e não pode ser contratado")

    k = Contract(client_id=client.id, plan_id=plan.id, price=plan.price, start_date=c.start_date, due_day=c.due_day)
    db.add(k)
    db.flush()
    db.add_all(
        Charge(contract_id=k.id, amount=plan.price, due_date=add_months(c.start_date, i, c.due_day))
        for i in range(c.months)
    )
    db.commit()
    return {"id": k.id, "charges_created": c.months}


@router.post("/{kid}/cancel")
def cancel_contract(kid: int, _: AdminUser, db: Session = Depends(get_db)):
    """Cancela o contrato e as cobranças pendentes que ainda não venceram.

    Cobranças já vencidas continuam em aberto: são dívida existente.
    """
    k = db.get(Contract, kid)
    if not k:
        raise HTTPException(404, "Contrato não encontrado")
    if k.status != "active":
        raise HTTPException(409, "Contrato não está ativo")
    k.status = "cancelled"
    result = db.execute(
        update(Charge)
        .where(Charge.contract_id == k.id, Charge.status == "pending", Charge.due_date >= date.today())
        .values(status="cancelled")
    )
    db.commit()
    return {"id": k.id, "status": k.status, "charges_cancelled": result.rowcount}
