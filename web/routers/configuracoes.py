from fastapi import APIRouter, Depends, Request

from app import repositories as repo
from app.config import (
    INTERVALO_OBRIGATORIO_HORAS, JORNADA_MAXIMA_HORAS, LOJA_ABERTURA, LOJA_FECHAMENTO,
)
from web.deps import require_admin
from web.templating import templates

router = APIRouter()


@router.get("/configuracoes")
def index(request: Request, usuario: dict = Depends(require_admin)):
    eventos = repo.listar_auditoria()
    return templates.TemplateResponse(
        "configuracoes/index.html",
        {
            "request": request, "usuario": usuario, "eventos": eventos,
            "jornada_maxima": JORNADA_MAXIMA_HORAS,
            "intervalo_obrigatorio": INTERVALO_OBRIGATORIO_HORAS,
            "loja_abertura": LOJA_ABERTURA, "loja_fechamento": LOJA_FECHAMENTO,
        },
    )
