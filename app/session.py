"""Mantém referência ao usuário autenticado durante a execução do app."""

_current_user = None


def set_current_user(usuario_row):
    global _current_user
    _current_user = usuario_row


def get_current_user():
    return _current_user


def is_admin() -> bool:
    return bool(_current_user) and _current_user["perfil"] == "Administrador"
