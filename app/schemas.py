from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ChargeStatus = Literal["pending", "paid", "overdue", "cancelled"]


class _In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class PlanIn(_In):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field("", max_length=300)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class ClientIn(_In):
    person_type: Literal["PF", "PJ"]
    name: str = Field(min_length=2, max_length=160)
    document: str
    email: str = Field("", max_length=160)
    phone: str = Field("", max_length=30)


class ContractIn(BaseModel):
    client_id: int
    plan_id: int
    start_date: date
    due_day: int = Field(ge=1, le=28)
    months: int = Field(default=12, ge=1, le=36)


class PaymentIn(_In):
    transaction_id: str = Field(min_length=3, max_length=80)  # id confirmado do banco/PIX
    method: Literal["pix", "boleto", "card", "transfer", "cash"]
    amount: Decimal = Field(gt=0)
    paid_at: date | None = None


class UserIn(_In):
    email: str = Field(min_length=5, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["admin", "operator"] = "operator"
