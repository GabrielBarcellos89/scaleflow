import os
import sys
from pathlib import Path

# Garante que "app" (lógica de negócio do desktop) seja importável quando o
# uvicorn é iniciado a partir da raiz do projeto.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.database import init_db
from web.deps import NotAuthenticated
from web.routers import (
    auth, configuracoes, dashboard, escalas, ferias, funcionarios, funcoes, historico,
    horarios, usuarios,
)

BASE_DIR = Path(__file__).resolve().parent

SECRET_KEY = os.environ.get("SCALEFLOW_SECRET_KEY")
if not SECRET_KEY:
    if os.environ.get("SCALEFLOW_ENV") == "production":
        raise RuntimeError(
            "SCALEFLOW_SECRET_KEY é obrigatório em produção (defina no EnvironmentFile do systemd)."
        )
    SECRET_KEY = "dev-only-insecure-secret-nao-use-em-producao"

HTTPS_ONLY = os.environ.get("SCALEFLOW_HTTPS_ONLY", "0") == "1"

app = FastAPI(title="ScaleFlow")

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    session_cookie="scaleflow_session",
    same_site="lax",
    https_only=HTTPS_ONLY,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.exception_handler(NotAuthenticated)
def _not_authenticated_handler(request: Request, exc: NotAuthenticated):
    return RedirectResponse("/login", status_code=303)


@app.on_event("startup")
def _startup():
    init_db()


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(funcoes.router)
app.include_router(horarios.router)
app.include_router(funcionarios.router)
app.include_router(ferias.router)
app.include_router(usuarios.router)
app.include_router(escalas.router)
app.include_router(historico.router)
app.include_router(configuracoes.router)
