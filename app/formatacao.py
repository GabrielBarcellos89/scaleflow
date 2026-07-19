"""
Formatação de datas por extenso em português.

Não usa locale.setlocale/strftime("%A"/"%B") de propósito: depende do
locale estar instalado no SO (nem sempre é o caso, principalmente em
servidores Linux), e o sistema já rodou em inglês por causa disso.
"""
from datetime import date

DIAS_SEMANA = [
    "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
    "Sexta-feira", "Sábado", "Domingo",
]

MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]


def data_por_extenso(d: date) -> str:
    """Ex: data_por_extenso(date(2026, 7, 18)) -> 'Sábado, 18 de julho de 2026'."""
    dia_semana = DIAS_SEMANA[d.weekday()]
    mes = MESES[d.month - 1]
    return f"{dia_semana}, {d.day:02d} de {mes} de {d.year}"
