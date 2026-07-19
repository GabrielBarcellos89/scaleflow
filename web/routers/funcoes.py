from fastapi import APIRouter, Depends, Form, Request, Response

from app import repositories as repo
from web.csrf import check_csrf, get_or_create_csrf_token
from web.deps import require_admin
from web.templating import templates

router = APIRouter()


@router.get("/funcoes")
def listar(request: Request, usuario: dict = Depends(require_admin)):
    funcoes = repo.listar_funcoes()
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "funcoes/list.html",
        {"request": request, "usuario": usuario, "funcoes": funcoes, "csrf_token": token},
    )


@router.get("/funcoes/novo")
def form_novo(request: Request, usuario: dict = Depends(require_admin)):
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/funcao_form.html",
        {"request": request, "csrf_token": token, "funcao": None, "erro": None},
    )


@router.get("/funcoes/{funcao_id}/editar")
def form_editar(funcao_id: int, request: Request, usuario: dict = Depends(require_admin)):
    funcao = next((f for f in repo.listar_funcoes() if f["id"] == funcao_id), None)
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/funcao_form.html",
        {"request": request, "csrf_token": token, "funcao": funcao, "erro": None},
    )


@router.post("/funcoes", dependencies=[Depends(check_csrf)])
def criar(
    request: Request,
    nome: str = Form(...),
    cor_hex: str = Form(...),
    usuario: dict = Depends(require_admin),
):
    if not nome.strip():
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/funcao_form.html",
            {"request": request, "csrf_token": token, "funcao": None, "erro": "Informe um nome."},
            status_code=400,
        )
    repo.criar_funcao(nome.strip(), cor_hex, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/funcoes"})


@router.put("/funcoes/{funcao_id}", dependencies=[Depends(check_csrf)])
def editar(
    funcao_id: int,
    request: Request,
    nome: str = Form(...),
    cor_hex: str = Form(...),
    usuario: dict = Depends(require_admin),
):
    if not nome.strip():
        token = get_or_create_csrf_token(request)
        funcao = {"id": funcao_id, "nome": nome, "cor_hex": cor_hex}
        return templates.TemplateResponse(
            "partials/funcao_form.html",
            {"request": request, "csrf_token": token, "funcao": funcao, "erro": "Informe um nome."},
            status_code=400,
        )
    repo.atualizar_funcao(funcao_id, nome.strip(), cor_hex, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/funcoes"})


@router.delete("/funcoes/{funcao_id}", dependencies=[Depends(check_csrf)])
def excluir(funcao_id: int, usuario: dict = Depends(require_admin)):
    repo.excluir_funcao(funcao_id, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/funcoes"})
