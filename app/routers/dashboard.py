from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from ..auth import current_user
from ..billing import status_filter
from ..db import get_db
from ..models import Charge, Client, Contract, Payment, Plan

router = APIRouter(tags=["Dashboard"], dependencies=[Depends(current_user)])


def _money(db: Session, stmt) -> float:
    return float(db.scalar(stmt) or 0)


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    """Indicadores agregados direto no banco (não carrega tabelas inteiras na memória)."""
    today = date.today()
    overdue, pending = status_filter("overdue", today), status_filter("pending", today)

    total, active = db.execute(
        select(func.count(Client.id), func.count(Client.id).filter(Client.active.is_(True)))
    ).one()
    delinquent = db.scalar(select(func.count(func.distinct(Contract.client_id))).join(Charge).where(overdue))

    year, month = extract("year", Payment.paid_at), extract("month", Payment.paid_at)
    monthly = db.execute(
        select(year, month, func.sum(Payment.amount))
        .group_by(year, month)
        .order_by(year.desc(), month.desc())
        .limit(12)
    ).all()

    by_plan = db.execute(
        select(Plan.name, func.count(Contract.id))
        .join(Contract)
        .where(Contract.status == "active")
        .group_by(Plan.name)
        .order_by(func.count(Contract.id).desc())
    ).all()

    upcoming = db.execute(
        select(Client.name, Charge.due_date, Charge.amount)
        .select_from(Charge)
        .join(Contract)
        .join(Client)
        .where(pending)
        .order_by(Charge.due_date)
        .limit(6)
    ).all()

    return {
        "clients": {"total": total, "active": active, "inactive": total - active, "delinquent": delinquent},
        "received_total": _money(db, select(func.sum(Payment.amount))),
        "received_month": _money(db, select(func.sum(Payment.amount)).where(year == today.year, month == today.month)),
        "pending_total": _money(db, select(func.sum(Charge.amount)).where(pending)),
        "overdue_total": _money(db, select(func.sum(Charge.amount)).where(overdue)),
        "monthly_revenue": [{"month": f"{int(y)}-{int(m):02d}", "value": float(v)} for y, m, v in reversed(monthly)],
        "clients_by_plan": [{"plan": name, "count": n} for name, n in by_plan],
        "upcoming": [{"client": name, "due_date": d.isoformat(), "amount": float(a)} for name, d, a in upcoming],
    }
