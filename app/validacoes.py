"""
Validações de regras de negócio do ScaleFlow.

Usadas tanto na geração automática da escala quanto na alteração manual
(pra bloquear/alertar quando o usuário tenta salvar algo fora das regras).
"""
from app.config import JORNADA_MAXIMA_HORAS, INTERVALO_OBRIGATORIO_HORAS, LOJA_ABERTURA


def _to_minutos(hhmm: str) -> int:
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def calcular_horas_trabalhadas(horario_row) -> float:
    entrada = _to_minutos(horario_row["entrada"])
    saida_almoco = _to_minutos(horario_row["saida_almoco"])
    retorno = _to_minutos(horario_row["retorno_almoco"])
    saida = _to_minutos(horario_row["saida"])
    return ((saida_almoco - entrada) + (saida - retorno)) / 60


def validar_jornada(horario_row):
    horas = calcular_horas_trabalhadas(horario_row)
    if horas > JORNADA_MAXIMA_HORAS + 0.01:
        return False, f"Jornada de {horas:.1f}h excede o máximo de {JORNADA_MAXIMA_HORAS}h."
    return True, ""


def validar_intervalo(horario_row):
    saida_almoco = _to_minutos(horario_row["saida_almoco"])
    retorno = _to_minutos(horario_row["retorno_almoco"])
    horas_intervalo = (retorno - saida_almoco) / 60
    if horas_intervalo < INTERVALO_OBRIGATORIO_HORAS - 0.01:
        return False, (
            f"Intervalo de {horas_intervalo:.1f}h é menor que o obrigatório "
            f"de {INTERVALO_OBRIGATORIO_HORAS}h."
        )
    return True, ""


def validar_conflito(atribuicoes_dia, funcionario_id, excluir_id=None):
    """atribuicoes_dia: linhas de escala_funcionarios do mesmo dia."""
    for a in atribuicoes_dia:
        if a["funcionario_id"] == funcionario_id and a["id"] != excluir_id:
            return False, "Funcionário já possui um horário atribuído neste dia."
    return True, ""


def _esta_trabalhando_as(atrib, hhmm):
    if not atrib.get("entrada"):
        return False
    if not (atrib["entrada"] <= hhmm < atrib["saida"]):
        return False
    if atrib["saida_almoco"] <= hhmm < atrib["retorno_almoco"]:
        return False
    return True


def validar_cobertura_dia(atribuicoes_dia):
    """
    atribuicoes_dia: lista de dicts com funcao_nome, entrada, saida_almoco,
    retorno_almoco, saida — apenas de quem está trabalhando (sem folga).
    """
    problemas = []

    presentes_abertura = [a for a in atribuicoes_dia if a.get("entrada") == LOJA_ABERTURA]
    funcoes_abertura = {a["funcao_nome"] for a in presentes_abertura}

    for funcao_obrigatoria in ("Técnico de Serviços", "Consultor Técnico Linha Leve",
                                "Consultor Técnico Linha Pesada"):
        if funcao_obrigatoria not in funcoes_abertura:
            problemas.append(f"Sem {funcao_obrigatoria} na abertura ({LOJA_ABERTURA}).")

    presentes_meio_dia = [a for a in atribuicoes_dia if _esta_trabalhando_as(a, "12:30")]
    funcoes_meio_dia = {a["funcao_nome"] for a in presentes_meio_dia}

    for funcao_obrigatoria in ("Técnico de Serviços", "Consultor Técnico Linha Leve"):
        if funcao_obrigatoria not in funcoes_meio_dia:
            problemas.append(f"Sem {funcao_obrigatoria} cobrindo o intervalo de almoço (12:00–13:30).")

    return (len(problemas) == 0), problemas
