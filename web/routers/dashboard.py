from datetime import date

from fastapi import APIRouter, Depends, Request

from app.database import get_connection
from app.formatacao import data_por_extenso
from web.deps import require_login
from web.templating import templates

router = APIRouter()


def _carregar_indicadores():
    """Mesma query de app/ui/main_window.py:DashboardPage._carregar_indicadores."""
    with get_connection() as conn:
        ativos = conn.execute(
            "SELECT COUNT(*) FROM funcionarios WHERE situacao = 'Ativo'"
        ).fetchone()[0]
        ferias = conn.execute(
            "SELECT COUNT(*) FROM funcionarios WHERE situacao = 'Férias'"
        ).fetchone()[0]
        escalas = conn.execute("SELECT COUNT(*) FROM escalas").fetchone()[0]
        ultima = conn.execute(
            "SELECT indice_justica FROM escalas ORDER BY data_inicio DESC LIMIT 1"
        ).fetchone()
    return {
        "ativos": ativos,
        "ferias": ferias,
        "escalas": escalas,
        "indice": ultima["indice_justica"] if ultima else None,
    }


@router.get("/")
def dashboard(request: Request, usuario: dict = Depends(require_login)):
    stats = _carregar_indicadores()
    now_formatado = data_por_extenso(date.today())
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "usuario": usuario,
            "stats": stats,
            "now_formatado": now_formatado,
        },
    )
