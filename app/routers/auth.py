from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import AdminUser, CurrentUser
from ..db import get_db
from ..models import User
from ..schemas import UserIn
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Autenticação"])

# Hash fixo para comparar quando o e-mail não existe: o tempo de resposta não revela se a conta existe.
_DUMMY_HASH = hash_password("dummy-password")


def user_row(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "active": u.active}


@router.post("/login")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Session = Depends(get_db)):
    """Login com e-mail (campo `username`) e senha. Retorna um token Bearer (JWT)."""
    user = db.scalar(select(User).where(func.lower(User.email) == form.username.strip().lower()))
    valid = verify_password(form.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not valid or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos")
    return {"access_token": create_token(user.id, user.role), "token_type": "bearer", "user": user_row(user)}


@router.get("/me")
def me(user: CurrentUser):
    return user_row(user)


@router.post("/users", status_code=201)
def create_user(body: UserIn, _: AdminUser, db: Session = Depends(get_db)):
    """Cadastra um usuário do sistema (apenas administradores)."""
    user = User(email=body.email.lower(), name=body.name, role=body.role, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Já existe um usuário com este e-mail") from None
    return user_row(user)
