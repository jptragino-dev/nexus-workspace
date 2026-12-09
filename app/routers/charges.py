from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..auth import current_user
from ..billing import charge_status, status_filter
from ..db import get_db
from ..models import Charge, Contract, Payment
from ..pagination import PageParams
from ..schemas import ChargeStatus, PaymentIn

router = APIRouter(prefix="/charges", tags=["Cobranças"], dependencies=[Depends(current_user)])


@router.get("")
def list_charges(page: PageParams, status: ChargeStatus | None = None, db: Session = Depends(get_db)):
    today = date.today()
    stmt = (
        select(Charge)
        .options(joinedload(Charge.contract).options(joinedload(Contract.client), joinedload(Contract.plan)))
        .order_by(Charge.due_date, Charge.id)
    )
    if status:
        stmt = stmt.where(status_filter(status, today))
    return [
        {
            "id": ch.id,
            "client": ch.contract.client.name,
            "plan": ch.contract.plan.name,
            "due_date": ch.due_date.isoformat(),
            "amount": float(ch.amount),
            "status": charge_status(ch, today),
        }
        for ch in page.scalars(db, stmt)
    ]


@router.post("/{chid}/payments", status_code=201)
def register_payment(chid: int, p: PaymentIn, db: Session = Depends(get_db)):
    """Só marca como paga com id de transação único e valor exato da cobrança."""
    ch = db.get(Charge, chid)
    if not ch:
        raise HTTPException(404, "Cobrança não encontrada")
    if ch.status != "pending":
        raise HTTPException(409, "Cobrança não está pendente")
    if p.amount != ch.amount:
        raise HTTPException(422, "Valor diferente do valor da cobrança")
    ch.status = "paid"
    db.add(
        Payment(
            charge_id=ch.id,
            transaction_id=p.transaction_id,
            method=p.method,
            amount=p.amount,
            paid_at=p.paid_at or date.today(),
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Transação já registrada (duplicidade evitada)") from None
    return {"charge_id": chid, "status": "paid"}
