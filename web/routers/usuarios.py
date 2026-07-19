from fastapi import APIRouter, Depends, Form, Request, Response

from app import repositories as repo
from web.csrf import check_csrf, get_or_create_csrf_token
from web.deps import require_admin
from web.templating import templates

router = APIRouter()

PERFIS = ["Administrador", "Operador"]


@router.get("/usuarios")
def listar(request: Request, usuario: dict = Depends(require_admin)):
    usuarios = repo.listar_usuarios()
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "usuarios/list.html",
        {"request": request, "usuario": usuario, "usuarios": usuarios, "csrf_token": token},
    )


@router.get("/usuarios/novo")
def form_novo(request: Request, usuario: dict = Depends(require_admin)):
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/usuario_form.html",
        {"request": request, "csrf_token": token, "erro": None, "perfis": PERFIS},
    )


@router.post("/usuarios", dependencies=[Depends(check_csrf)])
def criar(
    request: Request,
    nome: str = Form(...),
    login: str = Form(...),
    senha: str = Form(...),
    perfil: str = Form(...),
    usuario: dict = Depends(require_admin),
):
    if not (nome.strip() and login.strip() and senha):
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/usuario_form.html",
            {
                "request": request, "csrf_token": token, "perfis": PERFIS,
                "erro": "Preencha nome, usuário e senha.",
            },
            status_code=400,
        )
    try:
        repo.criar_usuario(nome.strip(), login.strip(), senha, perfil, usuario_atuante=usuario)
    except Exception:
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/usuario_form.html",
            {
                "request": request, "csrf_token": token, "perfis": PERFIS,
                "erro": "Esse nome de usuário já existe.",
            },
            status_code=400,
        )
    return Response(status_code=204, headers={"HX-Redirect": "/usuarios"})


@router.post("/usuarios/{usuario_id}/alternar-ativo", dependencies=[Depends(check_csrf)])
def alternar(usuario_id: int, request: Request, usuario: dict = Depends(require_admin)):
    atual = next((u for u in repo.listar_usuarios() if u["id"] == usuario_id), None)
    novo_status = not bool(atual["ativo"]) if atual else True
    repo.alternar_ativo(usuario_id, novo_status, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/usuarios"})


@router.get("/usuarios/{usuario_id}/senha")
def form_senha(usuario_id: int, request: Request, usuario: dict = Depends(require_admin)):
    alvo = next((u for u in repo.listar_usuarios() if u["id"] == usuario_id), None)
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/senha_form.html",
        {"request": request, "csrf_token": token, "erro": None, "alvo": alvo},
    )


@router.post("/usuarios/{usuario_id}/senha", dependencies=[Depends(check_csrf)])
def salvar_senha(
    usuario_id: int,
    request: Request,
    senha: str = Form(...),
    confirmar: str = Form(...),
    usuario: dict = Depends(require_admin),
):
    alvo = next((u for u in repo.listar_usuarios() if u["id"] == usuario_id), None)
    erro = None
    if not senha or len(senha) < 6:
        erro = "A senha deve ter ao menos 6 caracteres."
    elif senha != confirmar:
        erro = "As senhas informadas são diferentes."
    if erro:
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "partials/senha_form.html",
            {"request": request, "csrf_token": token, "erro": erro, "alvo": alvo},
            status_code=400,
        )
    repo.redefinir_senha(usuario_id, senha, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/usuarios"})
