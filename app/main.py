from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import Base, engine
from .routers import charges, clients, contracts, dashboard, plans

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # projeto de demonstração; em produção usar migrations (Alembic)
    yield


app = FastAPI(
    title="Nexus Workspace",
    description="API de gestão administrativa e financeira para coworkings: "
    "clientes, planos, contratos, cobranças e pagamentos.",
    version="1.1.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

for module in (plans, clients, contracts, charges, dashboard):
    app.include_router(module.router)


@app.get("/health", tags=["Infra"])
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")
