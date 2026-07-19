"""
Proteção CSRF simples: token gerado por sessão, verificado em todo POST/PUT/DELETE.

SameSite=Lax já cobre navegação top-level, mas não cobre POST via XHR/htmx
disparado por um contexto de outra origem — por isso o token explícito.
"""
import secrets

from fastapi import HTTPException, Request


def get_or_create_csrf_token(request: Request) -> str:
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return token


def rotate_csrf_token(request: Request) -> str:
    token = secrets.token_urlsafe(32)
    request.session["csrf_token"] = token
    return token


def verify_csrf(request: Request, csrf_token: str) -> None:
    esperado = request.session.get("csrf_token")
    if not esperado or not secrets.compare_digest(csrf_token, esperado):
        raise HTTPException(status_code=403, detail="Token CSRF inválido ou expirado.")


async def check_csrf(request: Request) -> None:
    """Dependência genérica pra rotas de mutação (POST/PUT/DELETE).

    Aceita o token tanto no corpo do formulário (POST/PUT normais) quanto no
    header X-CSRF-Token (usado pelos botões hx-delete, que não têm form).
    """
    esperado = request.session.get("csrf_token")
    token = request.headers.get("X-CSRF-Token")
    if not token:
        form = await request.form()
        token = form.get("csrf_token")
    if not esperado or not token or not secrets.compare_digest(str(token), esperado):
        raise HTTPException(status_code=403, detail="Token CSRF inválido ou expirado.")
