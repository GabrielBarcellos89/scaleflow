from fastapi import APIRouter, Depends, Form, Request, Response

from app import repositories as repo
from web.csrf import check_csrf, get_or_create_csrf_token
from web.deps import require_admin
from web.templating import templates

router = APIRouter()


@router.get("/horarios")
def listar(request: Request, usuario: dict = Depends(require_admin)):
    horarios = repo.listar_horarios()
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "horarios/list.html",
        {"request": request, "usuario": usuario, "horarios": horarios, "csrf_token": token},
    )


@router.get("/horarios/novo")
def form_novo(request: Request, usuario: dict = Depends(require_admin)):
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/horario_form.html",
        {"request": request, "csrf_token": token, "horario": None, "erro": None},
    )


@router.get("/horarios/{horario_id}/editar")
def form_editar(horario_id: int, request: Request, usuario: dict = Depends(require_admin)):
    horario = next((h for h in repo.listar_horarios() if h["id"] == horario_id), None)
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "partials/horario_form.html",
        {"request": request, "csrf_token": token, "horario": horario, "erro": None},
    )


def _validar_campos(codigo, entrada, saida_almoco, retorno_almoco, saida):
    if not codigo.strip():
        return "Informe um código."
    if not (entrada and saida_almoco and retorno_almoco and saida):
        return "Preencha todos os horários."
    return None


@router.post("/horarios", dependencies=[Depends(check_csrf)])
def criar(
    request: Request,
    codigo: str = Form(...),
    entrada: str = Form(...),
    saida_almoco: str = Form(...),
    retorno_almoco: str = Form(...),
    saida: str = Form(...),
    usuario: dict = Depends(require_admin),
):
    erro = _validar_campos(codigo, entrada, saida_almoco, retorno_almoco, saida)
    if erro:
        token = get_or_create_csrf_token(request)
        horario = {
            "id": None, "codigo": codigo, "entrada": entrada, "saida_almoco": saida_almoco,
            "retorno_almoco": retorno_almoco, "saida": saida,
        }
        return templates.TemplateResponse(
            "partials/horario_form.html",
            {"request": request, "csrf_token": token, "horario": horario, "erro": erro},
            status_code=400,
        )
    repo.criar_horario(
        codigo.strip(), entrada, saida_almoco, retorno_almoco, saida, usuario_atuante=usuario
    )
    return Response(status_code=204, headers={"HX-Redirect": "/horarios"})


@router.put("/horarios/{horario_id}", dependencies=[Depends(check_csrf)])
def editar(
    horario_id: int,
    request: Request,
    codigo: str = Form(...),
    entrada: str = Form(...),
    saida_almoco: str = Form(...),
    retorno_almoco: str = Form(...),
    saida: str = Form(...),
    usuario: dict = Depends(require_admin),
):
    erro = _validar_campos(codigo, entrada, saida_almoco, retorno_almoco, saida)
    if erro:
        token = get_or_create_csrf_token(request)
        horario = {
            "id": horario_id, "codigo": codigo, "entrada": entrada, "saida_almoco": saida_almoco,
            "retorno_almoco": retorno_almoco, "saida": saida,
        }
        return templates.TemplateResponse(
            "partials/horario_form.html",
            {"request": request, "csrf_token": token, "horario": horario, "erro": erro},
            status_code=400,
        )
    repo.atualizar_horario(
        horario_id, codigo.strip(), entrada, saida_almoco, retorno_almoco, saida,
        usuario_atuante=usuario,
    )
    return Response(status_code=204, headers={"HX-Redirect": "/horarios"})


@router.delete("/horarios/{horario_id}", dependencies=[Depends(check_csrf)])
def excluir(horario_id: int, usuario: dict = Depends(require_admin)):
    repo.excluir_horario(horario_id, usuario_atuante=usuario)
    return Response(status_code=204, headers={"HX-Redirect": "/horarios"})
