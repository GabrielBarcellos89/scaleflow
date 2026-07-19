"""
Autenticação por requisição — substitui app/session.py (variável global de
processo, que vaza entre usuários concorrentes) por resolução a partir do
cookie de sessão a cada chamada.
"""
from typing import Optional

from fastapi import Depends, HTTPException, Request

from app.database import get_connection


class NotAuthenticated(Exception):
    """Levantada quando a rota exige login e não há usuário na sessão."""


def get_current_user(request: Request) -> Optional[dict]:
    usuario_id = request.session.get("usuario_id")
    if not usuario_id:
        return None
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM usuarios WHERE id = ? AND ativo = 1", (usuario_id,)
        ).fetchone()
    return dict(row) if row else None


def require_login(request: Request) -> dict:
    usuario = get_current_user(request)
    if usuario is None:
        raise NotAuthenticated()
    return usuario


def require_admin(usuario: dict = Depends(require_login)) -> dict:
    if usuario["perfil"] != "Administrador":
        raise HTTPException(status_code=403, detail="Acesso restrito a administradores.")
    return usuario
