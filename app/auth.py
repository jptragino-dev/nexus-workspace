"""Dependências de autenticação/autorização para as rotas."""

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")

_UNAUTHORIZED = HTTPException(
    status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada", headers={"WWW-Authenticate": "Bearer"}
)


def current_user(token: Annotated[str, Depends(oauth2)], db: Session = Depends(get_db)) -> User:
    try:
        user_id = int(decode_token(token)["sub"])
    except (jwt.PyJWTError, ValueError):
        raise _UNAUTHORIZED from None
    user = db.get(User, user_id)
    if not user or not user.active:  # desativar o usuário invalida os tokens dele na hora
        raise _UNAUTHORIZED
    return user


def require_admin(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ação permitida apenas para administradores")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
AdminUser = Annotated[User, Depends(require_admin)]
