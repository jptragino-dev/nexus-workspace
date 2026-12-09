from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .bootstrap import startup
from .routers import auth, charges, clients, contracts, dashboard, plans

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    startup()  # migrations + admin inicial + (opcional) dados de demonstração
    yield


app = FastAPI(
    title="Nexus Workspace",
    description="API de gestão administrativa e financeira para coworkings: "
    "clientes, planos, contratos, cobranças e pagamentos.\n\n"
    "Use o botão **Authorize** com e-mail e senha para testar as rotas protegidas.",
    version="2.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

for module in (auth, plans, clients, contracts, charges, dashboard):
    app.include_router(module.router)


@app.get("/health", tags=["Infra"])
def health():
    return {"status": "ok"}


@app.get("/config", tags=["Infra"])
def public_config():
    """Configuração pública usada pela interface (ex.: exibir credenciais de demonstração)."""
    return {"demo": config.DEMO_MODE}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")
