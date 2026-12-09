from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query, Response
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


@dataclass
class Page:
    """Paginação opcional por limit/offset; o total vai no header X-Total-Count."""

    response: Response
    limit: Annotated[int | None, Query(ge=1, le=500, description="Máximo de itens (omitido = todos)")] = None
    offset: Annotated[int, Query(ge=0)] = 0

    def scalars(self, db: Session, stmt: Select):
        total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        self.response.headers["X-Total-Count"] = str(total)
        if self.limit is not None:
            stmt = stmt.limit(self.limit)
        return db.scalars(stmt.offset(self.offset)).unique()


PageParams = Annotated[Page, Depends()]
