from alembic import context

from app import models  # noqa: F401  (registra as tabelas no metadata)
from app.db import Base, engine

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=connection.dialect.name == "sqlite",  # ALTER TABLE no SQLite
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()
