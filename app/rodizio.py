"""
Motor de rodízio inteligente do ScaleFlow.

Analisa o histórico de cada colaborador (quantas vezes abriu, fechou ou
trabalhou em horário intermediário) e escolhe, a cada geração de escala,
o horário do tipo menos utilizado por aquele colaborador — distribuindo a
carga de forma justa ao longo do tempo.
"""
from collections import defaultdict

from app.config import LOJA_ABERTURA, LOJA_FECHAMENTO
from app.database import get_connection

TIPO_ABERTURA = "abertura"
TIPO_FECHAMENTO = "fechamento"
TIPO_INTERMEDIARIO = "intermediario"
TIPOS = (TIPO_ABERTURA, TIPO_FECHAMENTO, TIPO_INTERMEDIARIO)


def classificar_horario(horario_row) -> str:
    if horario_row["entrada"] == LOJA_ABERTURA:
        return TIPO_ABERTURA
    if horario_row["saida"] == LOJA_FECHAMENTO and horario_row["entrada"] != LOJA_ABERTURA:
        return TIPO_FECHAMENTO
    return TIPO_INTERMEDIARIO


def contar_historico(funcionario_id, conn=None) -> dict:
    def _consultar(c):
        return c.execute(
            "SELECT tipo, COUNT(*) as qtd FROM historico_rodizio "
            "WHERE funcionario_id = ? GROUP BY tipo",
            (funcionario_id,),
        ).fetchall()

    if conn is not None:
        rows = _consultar(conn)
    else:
        with get_connection() as c:
            rows = _consultar(c)

    contagem = {t: 0 for t in TIPOS}
    for row in rows:
        contagem[row["tipo"]] = row["qtd"]
    return contagem


def contar_uso_horario(funcionario_id, horario_id, conn=None) -> int:
    """Quantas vezes esse funcionário já usou esse horário específico —
    permite rodízio fino dentro de uma mesma categoria (abertura/fechamento/
    intermediário) que tenha mais de um horário equivalente."""
    def _consultar(c):
        return c.execute(
            "SELECT COUNT(*) as qtd FROM historico_rodizio "
            "WHERE funcionario_id = ? AND horario_id = ?",
            (funcionario_id, horario_id),
        ).fetchone()["qtd"]

    if conn is not None:
        return _consultar(conn)
    with get_connection() as c:
        return _consultar(c)


def indice_justica(funcionario_id, conn=None) -> float:
    """
    Índice 0–100: quanto mais equilibrada a distribuição histórica entre
    abertura/fechamento/intermediário para o colaborador, mais perto de 100.
    """
    contagem = contar_historico(funcionario_id, conn=conn)
    valores = list(contagem.values())
    total = sum(valores)
    if total == 0:
        return 100.0
    media = total / len(valores)
    desvio_medio = sum(abs(v - media) for v in valores) / len(valores)
    indice = max(0.0, 100.0 - (desvio_medio / media * 100))
    return round(indice, 1)


def indice_justica_geral(funcionario_ids, conn=None) -> float:
    ids_unicos = list(set(funcionario_ids))
    if not ids_unicos:
        return 0.0
    return round(sum(indice_justica(fid, conn=conn) for fid in ids_unicos) / len(ids_unicos), 1)


def escolher_horario_para_funcionario(funcionario_id, horarios_disponiveis, conn=None, excluir_tipos=None):
    """
    Escolhe, entre os horários disponíveis, o do tipo (abertura/fechamento/
    intermediário) menos usado historicamente pelo colaborador — e, dentro
    do tipo escolhido, o horário específico menos usado por ele (rodízio
    fino: evita que, dentro de "fechamento" por exemplo, ele sempre caia no
    mesmo horário específico, com o mesmo intervalo de almoço).

    excluir_tipos: conjunto de tipos a nunca escolher (ex: {"abertura"} pra
    quem está voltando de férias durante a semana). Se não sobrar nenhum
    tipo permitido com horário disponível, cai pro fallback (melhor
    atribuir algo do que deixar sem horário).

    Retorna (horario_row, tipo) ou (None, None) se não houver horários.
    """
    if not horarios_disponiveis:
        return None, None

    excluir_tipos = excluir_tipos or set()
    contagem = contar_historico(funcionario_id, conn=conn)
    por_tipo = defaultdict(list)
    for h in horarios_disponiveis:
        por_tipo[classificar_horario(h)].append(h)

    tipos_por_prioridade = sorted(TIPOS, key=lambda t: contagem.get(t, 0))
    for tipo in tipos_por_prioridade:
        if tipo in excluir_tipos:
            continue
        candidatos = por_tipo.get(tipo)
        if candidatos:
            candidatos_ordenados = sorted(
                candidatos, key=lambda h: contar_uso_horario(funcionario_id, h["id"], conn=conn)
            )
            return candidatos_ordenados[0], tipo

    h = horarios_disponiveis[0]
    return h, classificar_horario(h)


def registrar_uso(funcionario_id, tipo, data_str, horario_id=None, conn=None):
    def _inserir(c):
        c.execute(
            "INSERT INTO historico_rodizio (funcionario_id, tipo, data, horario_id) VALUES (?, ?, ?, ?)",
            (funcionario_id, tipo, data_str, horario_id),
        )

    if conn is not None:
        _inserir(conn)
    else:
        with get_connection() as c:
            _inserir(c)


def resumo_por_funcionario():
    """Usado na futura tela de 'Índice de Justiça' — lista todo mundo com sua contagem."""
    with get_connection() as conn:
        funcionarios = conn.execute(
            "SELECT id, nome FROM funcionarios WHERE participa_rodizio = 1"
        ).fetchall()
    resultado = []
    for f in funcionarios:
        contagem = contar_historico(f["id"])
        resultado.append({
            "funcionario_id": f["id"],
            "nome": f["nome"],
            **contagem,
            "indice_justica": indice_justica(f["id"]),
        })
    return resultado
