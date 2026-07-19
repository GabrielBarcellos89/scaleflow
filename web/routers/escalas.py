import io
from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse, Response

from app import escala_generator as gen
from app import repositories as repo
from app.database import get_connection
from app.exportacao import exportar_excel, exportar_pdf
from web.csrf import check_csrf, get_or_create_csrf_token
from web.deps import require_login
from web.templating import templates

router = APIRouter()


def _rotulo_semana(semana_inicio, semana_fim):
    di, mi = semana_inicio[8:10], semana_inicio[5:7]
    df, mf = semana_fim[8:10], semana_fim[5:7]
    return f"Horários de {di}/{mi} Até {df}/{mf}"


def _montar_semanas(escala_id):
    """Mesma lógica de app/ui/escalas_page.py:_popular_semanas, mas devolvendo
    estruturas prontas pro template em vez de popular um QTableWidget.
    Retorna [(rotulo, [linhas...]), ...] em ordem cronológica."""
    registros = gen.obter_grade_escala(escala_id)

    por_semana = {}
    for r in registros:
        chave = (r["semana_inicio"], r["semana_fim"])
        por_semana.setdefault(chave, []).append(r)

    semanas = []
    for (inicio, fim) in sorted(por_semana.keys()):
        semanas.append((_rotulo_semana(inicio, fim), por_semana[(inicio, fim)]))
    return semanas


@router.get("/escalas")
def index(
    request: Request, inicio: str = None, semanas: int = 4,
    usuario: dict = Depends(require_login),
):
    data_inicio = date.fromisoformat(inicio) if inicio else gen.segunda_da_semana(date.today())

    escala = gen.obter_escala(data_inicio)
    semanas_grade = _montar_semanas(escala["id"]) if escala else []

    avisos = request.session.pop("flash_avisos", None)
    token = get_or_create_csrf_token(request)

    opcoes_semana = gen.proximas_segundas()

    return templates.TemplateResponse(
        "escalas/index.html",
        {
            "request": request, "usuario": usuario, "csrf_token": token,
            "opcoes_semana": opcoes_semana, "data_inicio": data_inicio, "num_semanas": semanas,
            "escala": escala, "semanas": semanas_grade,
            "avisos": avisos,
        },
    )


@router.post("/escalas/gerar", dependencies=[Depends(check_csrf)])
def gerar(
    request: Request,
    inicio: str = Form(...),
    semanas: int = Form(4),
    confirmar_cobertura: str = Form(""),
    confirmar_sobrescrita: str = Form(""),
    usuario: dict = Depends(require_login),
):
    token = get_or_create_csrf_token(request)
    data_inicio = date.fromisoformat(inicio)

    if not confirmar_cobertura:
        funcoes_frageis = gen.verificar_funcoes_com_cobertura_frágil()
        if funcoes_frageis:
            return templates.TemplateResponse(
                "escalas/confirmar.html",
                {
                    "request": request, "usuario": usuario, "csrf_token": token,
                    "inicio": inicio, "semanas": semanas,
                    "titulo": "Cobertura com apenas 2 colaboradores",
                    "mensagem": (
                        "As seguintes funções têm apenas 2 colaboradores ativos no rodízio: "
                        f"{', '.join(funcoes_frageis)}. Confirme que há cobertura (ex: férias "
                        "cadastradas corretamente) antes de gerar."
                    ),
                    "confirmar_cobertura_valor": "1",
                    "confirmar_sobrescrita_valor": confirmar_sobrescrita,
                },
            )

    if not confirmar_sobrescrita:
        existente = gen.obter_escala(data_inicio)
        if existente:
            return templates.TemplateResponse(
                "escalas/confirmar.html",
                {
                    "request": request, "usuario": usuario, "csrf_token": token,
                    "inicio": inicio, "semanas": semanas,
                    "titulo": "Escala já existe",
                    "mensagem": (
                        f"Já existe uma escala gerada a partir de {data_inicio.strftime('%d/%m/%Y')}. "
                        "Regenerar substitui a atual."
                    ),
                    "confirmar_cobertura_valor": "1",
                    "confirmar_sobrescrita_valor": "1",
                },
            )

    try:
        escala_id, avisos = gen.gerar_escala(data_inicio, semanas, sobrescrever=bool(confirmar_sobrescrita))
    except ValueError as e:
        request.session["flash_avisos"] = [str(e)]
        return RedirectResponse(f"/escalas?inicio={inicio}&semanas={semanas}", status_code=303)

    request.session["flash_avisos"] = _resumir_avisos(avisos)
    return RedirectResponse(f"/escalas?inicio={inicio}&semanas={semanas}", status_code=303)


def _resumir_avisos(avisos):
    """Guarda no máximo 15 avisos na sessão (que é um cookie assinado no
    cliente, com limite prático de ~4KB) — mesmo corte que o desktop usa
    na exibição (app/ui/escalas_page.py:_gerar)."""
    if not avisos:
        return ["Escala gerada sem pendências de cobertura."]
    resumo = avisos[:15]
    if len(avisos) > 15:
        resumo = resumo + [f"... e mais {len(avisos) - 15} aviso(s)."]
    return resumo


@router.get("/escalas/celula/{escala_funcionario_id}/editar")
def form_editar_celula(
    escala_funcionario_id: int, inicio: str, semanas: int, request: Request,
    usuario: dict = Depends(require_login),
):
    grade = gen.obter_grade_escala(_escala_id_para(escala_funcionario_id))
    registro = next((r for r in grade if r["id"] == escala_funcionario_id), None)
    horarios = repo.listar_horarios()
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/celula_form.html",
        {
            "request": request, "csrf_token": token, "horarios": horarios,
            "registro": registro, "escala_funcionario_id": escala_funcionario_id,
            "inicio": inicio, "semanas": semanas,
        },
    )


def _escala_id_para(escala_funcionario_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT escala_id FROM escala_funcionarios WHERE id = ?", (escala_funcionario_id,)
        ).fetchone()
    return row["escala_id"] if row else None


@router.post("/escalas/celula/{escala_funcionario_id}", dependencies=[Depends(check_csrf)])
def editar_celula(
    escala_funcionario_id: int,
    inicio: str = Form(...),
    semanas: str = Form(...),
    novo_horario_id: str = Form(""),
    usuario: dict = Depends(require_login),
):
    horario_id = int(novo_horario_id) if novo_horario_id else None
    observacao = None if horario_id else "Alterado manualmente"
    gen.alterar_atribuicao_manual(
        escala_funcionario_id, horario_id, observacao, usuario_atuante=usuario
    )
    return Response(
        status_code=204, headers={"HX-Redirect": f"/escalas?inicio={inicio}&semanas={semanas}"}
    )


@router.get("/escalas/{escala_id}/semana/{semana_inicio}/trocar")
def form_trocar(
    escala_id: int, semana_inicio: str, inicio: str, semanas: int, request: Request,
    usuario: dict = Depends(require_login),
):
    grade = gen.obter_grade_escala(escala_id)
    linhas_semana = [r for r in grade if r["semana_inicio"] == semana_inicio]
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/trocar_form.html",
        {
            "request": request, "csrf_token": token, "linhas": linhas_semana,
            "escala_id": escala_id, "semana_inicio": semana_inicio,
            "inicio": inicio, "semanas": semanas, "erro": None,
        },
    )


@router.post("/escalas/{escala_id}/semana/{semana_inicio}/trocar", dependencies=[Depends(check_csrf)])
def trocar(
    escala_id: int, semana_inicio: str, request: Request,
    funcionario_a: int = Form(...),
    funcionario_b: int = Form(...),
    inicio: str = Form(...),
    semanas: str = Form(...),
    usuario: dict = Depends(require_login),
):
    try:
        gen.trocar_atribuicoes(funcionario_a, funcionario_b, usuario_atuante=usuario)
    except ValueError as e:
        grade = gen.obter_grade_escala(escala_id)
        linhas_semana = [r for r in grade if r["semana_inicio"] == semana_inicio]
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/trocar_form.html",
            {
                "request": request, "csrf_token": token, "linhas": linhas_semana,
                "escala_id": escala_id, "semana_inicio": semana_inicio,
                "inicio": inicio, "semanas": semanas, "erro": str(e),
            },
            status_code=400,
        )
    return Response(
        status_code=204, headers={"HX-Redirect": f"/escalas?inicio={inicio}&semanas={semanas}"}
    )


@router.get("/escalas/{escala_id}/export/pdf")
def exportar_pdf_rota(escala_id: int, usuario: dict = Depends(require_login)):
    escala = gen.obter_escala_por_id(escala_id)
    buffer = io.BytesIO()
    exportar_pdf(escala_id, buffer)
    repo.registrar_auditoria("Exportar PDF", f"escala_id={escala_id}", usuario_atuante=usuario)
    buffer.seek(0)
    nome_arquivo = f"escala_{escala['data_inicio']}_a_{escala['data_fim']}.pdf"
    return Response(
        content=buffer.read(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )


@router.get("/escalas/{escala_id}/export/excel")
def exportar_excel_rota(escala_id: int, usuario: dict = Depends(require_login)):
    escala = gen.obter_escala_por_id(escala_id)
    buffer = io.BytesIO()
    exportar_excel(escala_id, buffer)
    repo.registrar_auditoria("Exportar Excel", f"escala_id={escala_id}", usuario_atuante=usuario)
    buffer.seek(0)
    nome_arquivo = f"escala_{escala['data_inicio']}_a_{escala['data_fim']}.xlsx"
    return Response(
        content=buffer.read(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'},
    )
