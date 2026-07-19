import secrets

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.database import autenticar
from web.csrf import get_or_create_csrf_token
from web.deps import get_current_user
from web.templating import templates

router = APIRouter()


@router.get("/login")
def login_form(request: Request):
    if get_current_user(request):
        return RedirectResponse("/", status_code=303)
    token = get_or_create_csrf_token(request)
    return templates.TemplateResponse(
        "login.html", {"request": request, "csrf_token": token, "erro": None}
    )


@router.post("/login")
def login_submit(
    request: Request,
    usuario: str = Form(...),
    senha: str = Form(...),
    csrf_token: str = Form(...),
):
    esperado = request.session.get("csrf_token")
    if not esperado or not secrets.compare_digest(csrf_token, esperado):
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "csrf_token": token, "erro": "Sessão expirada, tente novamente."},
            status_code=400,
        )

    row = autenticar(usuario.strip(), senha)
    if row is None:
        token = get_or_create_csrf_token(request)
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "csrf_token": token, "erro": "Usuário ou senha inválidos."},
            status_code=401,
        )

    request.session.clear()
    request.session["usuario_id"] = row["id"]
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
