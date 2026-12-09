from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import AdminUser, current_user
from ..db import get_db
from ..models import Plan
from ..schemas import PlanIn

router = APIRouter(prefix="/plans", tags=["Planos"], dependencies=[Depends(current_user)])


def plan_row(p: Plan) -> dict:
    return {"id": p.id, "name": p.name, "description": p.description, "price": float(p.price), "active": p.active}


@router.post("", status_code=201)
def create_plan(p: PlanIn, _: AdminUser, db: Session = Depends(get_db)):
    plan = Plan(**p.model_dump())
    db.add(plan)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Já existe um plano com esse nome") from None
    return plan_row(plan)


@router.get("")
def list_plans(db: Session = Depends(get_db)):
    """Lista apenas os planos ativos (os que podem ser contratados)."""
    return [plan_row(p) for p in db.scalars(select(Plan).where(Plan.active.is_(True)).order_by(Plan.name))]
