"""
Itens do menu lateral — espelha app/ui/main_window.py:NAV_ITEMS.

(key, label, somente_admin, rota)
"""

NAV_ITEMS = [
    ("dashboard", "Dashboard", False, "/"),
    ("funcionarios", "Funcionários", False, "/funcionarios"),
    ("funcoes", "Funções", True, "/funcoes"),
    ("horarios", "Horários", True, "/horarios"),
    ("escalas", "Escalas", False, "/escalas"),
    ("ferias", "Férias", False, "/ferias"),
    ("historico", "Histórico", False, "/historico"),
    ("configuracoes", "Configurações", True, "/configuracoes"),
    ("usuarios", "Usuários", True, "/usuarios"),
]
