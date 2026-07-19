from fastapi import APIRouter, Depends, Request

from app import escala_generator as gen
from web.deps import require_login
from web.routers.escalas import _montar_semanas
from web.templating import templates

router = APIRouter()


@router.get("/historico")
def index(request: Request, usuario: dict = Depends(require_login)):
    escalas = gen.listar_escalas_geradas()
    escala_atual = escalas[0] if escalas else None
    semanas = _montar_semanas(escala_atual["id"]) if escala_atual else []
    return templates.TemplateResponse(
        "historico/index.html",
        {
            "request": request, "usuario": usuario,
            "escalas": escalas, "escala_atual": escala_atual, "semanas": semanas,
        },
    )


@router.get("/historico/{escala_id}")
def detalhe(escala_id: int, request: Request, usuario: dict = Depends(require_login)):
    escalas = gen.listar_escalas_geradas()
    escala_atual = gen.obter_escala_por_id(escala_id)
    semanas = _montar_semanas(escala_id) if escala_atual else []
    return templates.TemplateResponse(
        "historico/index.html",
        {
            "request": request, "usuario": usuario,
            "escalas": escalas, "escala_atual": escala_atual, "semanas": semanas,
        },
    )
