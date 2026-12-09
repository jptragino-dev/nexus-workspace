import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..auth import AdminUser, current_user
from ..billing import charge_status
from ..db import get_db
from ..models import Client, Contract
from ..pagination import PageParams
from ..schemas import ClientIn
from ..validators import only_digits, valid_cnpj, valid_cpf

router = APIRouter(prefix="/clients", tags=["Clientes"], dependencies=[Depends(current_user)])

# Carrega contratos, planos e cobranças em poucas queries (evita N+1).
_WITH_CONTRACTS = selectinload(Client.contracts).options(selectinload(Contract.plan), selectinload(Contract.charges))


def client_row(c: Client, today: date | None = None) -> dict:
    contract = next((k for k in c.contracts if k.status == "active"), None)
    overdue = sum(1 for k in c.contracts for ch in k.charges if charge_status(ch, today) == "overdue")
    return {
        "id": c.id,
        "person_type": c.person_type,
        "name": c.name,
        "document": c.document,
        "email": c.email,
        "phone": c.phone,
        "active": c.active,
        "plan": contract.plan.name if contract else None,
        "contract_id": contract.id if contract else None,
        "overdue_charges": overdue,
    }


def _query(q: str = "", active: bool | None = None):
    stmt = select(Client).options(_WITH_CONTRACTS).order_by(Client.name)
    if active is not None:
        stmt = stmt.where(Client.active == active)
    if q:
        conds = [Client.name.ilike(f"%{q}%")]
        if digits := only_digits(q):
            conds.append(Client.document.contains(digits))
        stmt = stmt.where(or_(*conds))
    return stmt


@router.post("", status_code=201)
def create_client(c: ClientIn, db: Session = Depends(get_db)):
    doc = only_digits(c.document)
    ok = valid_cpf(doc) if c.person_type == "PF" else valid_cnpj(doc)
    if not ok:
        raise HTTPException(422, f"{'CPF' if c.person_type == 'PF' else 'CNPJ'} inválido")
    if db.scalar(select(Client.id).where(Client.document == doc)):
        raise HTTPException(409, "Cliente já cadastrado com este documento")
    client = Client(**{**c.model_dump(), "document": doc})
    db.add(client)
    db.commit()
    return {"id": client.id, "name": client.name}


@router.get("")
def list_clients(page: PageParams, q: str = "", active: bool | None = None, db: Session = Depends(get_db)):
    """Busca por nome ou documento; filtra opcionalmente por ativos/inativos."""
    today = date.today()
    return [client_row(c, today) for c in page.scalars(db, _query(q, active))]


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _cell(value: str) -> str:
    """Neutraliza injeção de fórmula: o Excel executaria um texto como '=HYPERLINK(...)'."""
    return "'" + value if value.startswith(_FORMULA_PREFIXES) else value


@router.get("/export.csv", response_class=Response)
def export_clients(db: Session = Depends(get_db)):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "tipo", "nome", "documento", "email", "telefone", "plano", "ativo"])
    for c in map(client_row, db.scalars(_query())):
        w.writerow(
            [
                c["id"],
                c["person_type"],
                _cell(c["name"]),
                c["document"],
                _cell(c["email"]),
                _cell(c["phone"]),
                _cell(c["plan"] or ""),
                "sim" if c["active"] else "não",
            ]
        )
    # BOM para o Excel abrir acentos corretamente
    return Response(
        "\ufeff" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=clientes.csv"},
    )


@router.patch("/{cid}/active")
def set_active(cid: int, active: bool, _: AdminUser, db: Session = Depends(get_db)):
    c = db.get(Client, cid)
    if not c:
        raise HTTPException(404, "Cliente não encontrado")
    c.active = active
    db.commit()
    return client_row(c)
