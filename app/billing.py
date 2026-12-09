"""Regras de cobrança, independentes da camada HTTP."""

from calendar import monthrange
from datetime import date

from sqlalchemy import and_
from sqlalchemy.sql.elements import ColumnElement

from .models import Charge


def add_months(d: date, n: int, day: int) -> date:
    """Soma n meses a d, fixando o dia (limitado ao último dia do mês)."""
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(day, monthrange(y, m)[1]))


def charge_status(c: Charge, today: date | None = None) -> str:
    """Status exibido: 'overdue' é derivado, nunca gravado no banco."""
    today = today or date.today()
    return "overdue" if c.status == "pending" and c.due_date < today else c.status


def status_filter(status: str, today: date | None = None) -> ColumnElement[bool]:
    """Mesma regra de charge_status, como expressão SQL para filtrar no banco."""
    today = today or date.today()
    if status == "overdue":
        return and_(Charge.status == "pending", Charge.due_date < today)
    if status == "pending":
        return and_(Charge.status == "pending", Charge.due_date >= today)
    return Charge.status == status
