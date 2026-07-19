from datetime import date, timedelta

from fastapi import APIRouter, Depends, Form, Request, Response

from app import repositories as repo
from web.csrf import check_csrf, get_or_create_csrf_token
from web.deps import require_login
from web.templating import templates

router = APIRouter()


@router.get("/ferias")
def listar(request: Request, usuario: dict = Depends(require_login)):
    registros = repo.listar_ferias()
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "ferias/list.html",
        {"request": request, "usuario": usuario, "registros": registros, "csrf_token": token},
    )


@router.get("/ferias/novo")
def form_novo(request: Request, usuario: dict = Depends(require_login)):
    funcionarios = repo.listar_funcionarios()
    if not funcionarios:
        return templates.TemplateResponse(
            "partials/aviso_modal.html",
            {"request": request, "titulo": "Cadastre um funcionário primeiro",
             "mensagem": "É necessário ter ao menos um funcionário cadastrado."},
        )
    token = get_or_create_csrf_token(request)
    hoje = date.today()
    return templates.TemplateResponse(
        "partials/ferias_form.html",
        {
            "request": request, "csrf_token": token, "erro": None,
            "funcionarios": funcionarios,
            "data_inicio_padrao": hoje.isoformat(),
            "data_fim_padrao": (hoje + timedelta(days=30)).isoformat(),
        },
    )


@router.post("/ferias", dependencies=[Depends(check_csrf)])
def criar(
    request: Request,
    funcionario_id: int = Form(...),
    data_inicio: str = Form(...),
    data_fim: str = Form(...),
    observacao: str = Form(""),
    usuario: dict = Depends(require_login),
):
    if not data_inicio or not data_fim:
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/ferias_form.html",
            {
                "request": request, "csrf_token": token, "erro": "Informe início e fim.",
                "funcionarios": repo.listar_funcionarios(),
                "data_inicio_padrao": data_inicio, "data_fim_padrao": data_fim,
            },
            status_code=400,
        )
    repo.criar_ferias(funcionario_id, data_inicio, data_fim, observacao.strip() or None, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/ferias"})


@router.delete("/ferias/{ferias_id}", dependencies=[Depends(check_csrf)])
def excluir(ferias_id: int, usuario: dict = Depends(require_login)):
    repo.excluir_ferias(ferias_id, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/ferias"})
