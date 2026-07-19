"""
Geração de escala do ScaleFlow.

A unidade de atribuição é a SEMANA (segunda a sábado — domingo é
desprezado, a loja não abre). O colaborador segue o mesmo horário a
semana inteira; não existe granularidade diária.

A escala NÃO é presa a mês/ano: o usuário escolhe a semana inicial (uma
segunda-feira) e quantas semanas gerar a partir dali — útil pra gerar,
por exemplo, a partir do dia 20/07 sem se prender ao início do mês.

Fluxo:
1. Recebe data_inicio (segunda-feira) e num_semanas. Calcula as semanas
   (seg-sáb) consecutivas a partir dali.
2. Para cada semana e cada colaborador participante do rodízio:
   - Se estiver de férias em QUALQUER dia da semana -> marca a semana
     inteira como férias, com observação "Retorno DD/MM" (data de fim
     da férias mais recente que cobre a semana).
   - Se for Menor Aprendiz -> aplica horário fixo (13:30–17:30), fora do
     rodízio.
   - Caso contrário -> pergunta ao motor de rodízio qual horário (do tipo
     menos usado historicamente) atribuir PARA A SEMANA, registra o uso
     uma única vez (não por dia) e grava a atribuição.
3. Ao final de cada semana, valida a cobertura mínima (abertura e
   intervalo de almoço) — como a atribuição é igual todo dia da semana,
   a validação roda uma vez por semana, não por dia — e acumula avisos.
4. Calcula o índice de justiça geral da escala gerada.
"""
from datetime import date, timedelta

from app.database import get_connection
from app import rodizio
from app.validacoes import validar_cobertura_dia

TECNICO_SERVICO_FUNCAO = "Técnico de Serviços"

# Cota fixa de horários pra Técnico de Serviços — H01 (abertura) e H05
# (almoço mais tarde) são os horários-chave, com rodízio fino pra não
# sobrecarregar sempre a mesma pessoa; H02 nunca é usado por essa função.
# Com o headcount da semana != 6 (soma do plano ideal), H01 e H05 são
# preenchidos primeiro (1 cada, enquanto houver gente), e o restante se
# divide entre H03/H04. Com 1 só técnico disponível, ele cobre a abertura.
def _plano_slots_tecnicos(qtd_tecnicos):
    if qtd_tecnicos <= 0:
        return []
    if qtd_tecnicos == 1:
        return [("H01", 1)]
    resto = qtd_tecnicos - 2
    h03_qtd = (resto + 1) // 2
    h04_qtd = resto // 2
    plano = [("H01", 1), ("H05", 1)]
    if h03_qtd:
        plano.append(("H03", h03_qtd))
    if h04_qtd:
        plano.append(("H04", h04_qtd))
    return plano


def segunda_da_semana(qualquer_dia: date) -> date:
    return qualquer_dia - timedelta(days=qualquer_dia.weekday())


def proximas_segundas(passadas: int = 8, futuras: int = 16):
    """Segundas-feiras pra popular o seletor de 'semana inicial' na UI —
    algumas passadas (pra reabrir/conferir) e várias futuras."""
    hoje = segunda_da_semana(date.today())
    return [hoje + timedelta(weeks=i) for i in range(-passadas, futuras + 1)]


def _semanas_a_partir(data_inicio: date, num_semanas: int):
    """Lista de (segunda, sábado) — num_semanas blocos consecutivos a partir
    da segunda-feira de data_inicio (se não for segunda, ajusta pra trás)."""
    cursor = segunda_da_semana(data_inicio)
    semanas = []
    for _ in range(num_semanas):
        semanas.append((cursor, cursor + timedelta(days=5)))
        cursor += timedelta(days=7)
    return semanas


def _situacao_ferias_na_semana(funcionario_id, semana_inicio, semana_fim, ferias_map):
    """
    data_fim do cadastro de férias é a DATA DE RETORNO ao trabalho (não o
    último dia de férias) — é o que já é exibido em toda a aplicação como
    "Retorno DD/MM".

    Retorna:
    - ("semana_toda", data_retorno): ainda de férias a semana inteira (o
      retorno cai depois do fim dessa semana) — semana inteira bloqueada.
    - ("retorno_na_semana", data_retorno): o retorno cai dentro dessa semana
      (ou bem no início dela) — o colaborador tem atribuição normal, mas sem
      horário de abertura (evita impactar a loja logo na volta) e com
      observação indicando a data de retorno.
    - (None, None): férias não afeta essa semana.
    """
    retorno = None
    for inicio, fim in ferias_map.get(funcionario_id, []):
        if inicio <= semana_fim and fim > semana_inicio:
            if retorno is None or fim > retorno:
                retorno = fim
    if retorno is None:
        return None, None
    if retorno > semana_fim:
        return "semana_toda", retorno
    return "retorno_na_semana", retorno


def _montar_atribuicao(funcionario_row, horario_row):
    return {
        "funcionario_id": funcionario_row["id"],
        "funcao_nome": funcionario_row["funcao_nome"],
        "entrada": horario_row["entrada"],
        "saida_almoco": horario_row["saida_almoco"],
        "retorno_almoco": horario_row["retorno_almoco"],
        "saida": horario_row["saida"],
    }


def _atribuir_tecnicos_servico(tecnicos_info, horarios_por_codigo, escala_id, semana_inicio, semana_fim,
                                atribuicoes_semana, conn):
    """Distribui os Técnicos de Serviço ativos na semana pela cota fixa
    (ver _plano_slots_tecnicos), com rodízio fino nos horários-chave H01 e
    H05: dentro de cada horário, prioriza quem menos usou aquele horário
    específico até agora (empate: menor total de atribuições; depois id).

    tecnicos_info: lista de {"funcionario": row, "sem_abertura": bool,
    "observacao": str|None} — sem_abertura marca quem está voltando de
    férias durante essa semana e por isso não pode pegar H01 (abertura)."""
    avisos = []
    pool = list(tecnicos_info)
    plano = _plano_slots_tecnicos(len(pool))

    def _ordenar_e_selecionar(candidatos, qtd):
        candidatos = sorted(candidatos, key=lambda item: (
            rodizio.contar_uso_horario(item["funcionario"]["id"], horario["id"], conn=conn),
            sum(rodizio.contar_historico(item["funcionario"]["id"], conn=conn).values()),
            item["funcionario"]["id"],
        ))
        return candidatos[:qtd]

    for codigo, qtd in plano:
        horario = horarios_por_codigo.get(codigo)
        if horario is None:
            avisos.append(
                f"Horário {codigo} não está cadastrado — {qtd} Técnico(s) de Serviços "
                f"ficaram sem atribuição na semana de {semana_inicio.strftime('%d/%m')}."
            )
            continue

        if codigo == "H01":
            candidatos = [item for item in pool if not item["sem_abertura"]]
            if not candidatos:
                # Todo mundo disponível está voltando de férias essa semana —
                # melhor abrir com alguém do que deixar a loja sem cobertura.
                candidatos = list(pool)
                if candidatos:
                    avisos.append(
                        "Todos os Técnicos de Serviços disponíveis na semana de "
                        f"{semana_inicio.strftime('%d/%m')} estão em retorno de férias — "
                        "abertura coberta mesmo assim por falta de opção."
                    )
        else:
            candidatos = list(pool)

        selecionados = _ordenar_e_selecionar(candidatos, qtd)
        ids_selecionados = {item["funcionario"]["id"] for item in selecionados}
        pool = [item for item in pool if item["funcionario"]["id"] not in ids_selecionados]

        tipo = rodizio.classificar_horario(horario)
        for item in selecionados:
            f = item["funcionario"]
            conn.execute(
                "INSERT INTO escala_funcionarios "
                "(escala_id, funcionario_id, semana_inicio, semana_fim, horario_id, observacao) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    escala_id, f["id"], semana_inicio.isoformat(), semana_fim.isoformat(),
                    horario["id"], item["observacao"],
                ),
            )
            rodizio.registrar_uso(f["id"], tipo, semana_inicio.isoformat(), horario_id=horario["id"], conn=conn)
            atribuicoes_semana.append(_montar_atribuicao(f, horario))

    for item in pool:
        avisos.append(
            f"Sem horário disponível na cota de Técnico de Serviços — {item['funcionario']['nome']} "
            f"ficou sem atribuição na semana de {semana_inicio.strftime('%d/%m')}."
        )

    return avisos


def verificar_funcoes_com_cobertura_frágil():
    """
    Retorna funções que têm exatamente 2 colaboradores ativos participando do
    rodízio — cenário em que o PRD pede confirmação manual de cobertura antes
    de gerar (via UI, antes de chamar gerar_escala).
    """
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT fc.nome as funcao_nome, COUNT(*) as qtd
            FROM funcionarios f
            JOIN funcoes fc ON fc.id = f.funcao_id
            WHERE f.situacao = 'Ativo' AND f.participa_rodizio = 1
            GROUP BY fc.nome
            HAVING qtd = 2
            """
        ).fetchall()
    return [r["funcao_nome"] for r in rows]


def gerar_escala(data_inicio: date, num_semanas: int = 4, sobrescrever: bool = False):
    """Gera a escala a partir de data_inicio (segunda-feira), por num_semanas
    semanas. Retorna (escala_id, avisos: list[str])."""
    avisos = []
    data_inicio = segunda_da_semana(data_inicio)
    semanas = _semanas_a_partir(data_inicio, num_semanas)
    data_fim = semanas[-1][1]

    with get_connection() as conn:
        existente = conn.execute(
            "SELECT id FROM escalas WHERE data_inicio = ? AND data_fim = ?",
            (data_inicio.isoformat(), data_fim.isoformat()),
        ).fetchone()
        if existente and not sobrescrever:
            raise ValueError(
                "Já existe uma escala gerada para este período. Regenere explicitamente se quiser substituir."
            )
        if existente and sobrescrever:
            conn.execute("DELETE FROM escala_funcionarios WHERE escala_id = ?", (existente["id"],))
            conn.execute("DELETE FROM escalas WHERE id = ?", (existente["id"],))

        funcionarios = conn.execute(
            """
            SELECT f.*, fc.nome as funcao_nome
            FROM funcionarios f
            JOIN funcoes fc ON fc.id = f.funcao_id
            WHERE f.situacao != 'Afastado'
            """
        ).fetchall()
        horarios = conn.execute("SELECT * FROM horarios").fetchall()
        horarios_por_codigo = {h["codigo"]: h for h in horarios}
        horarios_por_id = {h["id"]: h for h in horarios}
        horario_fixo_aprendiz = next(
            (h for h in horarios if h["entrada"] == "13:30" and h["saida"] == "17:30"), None
        )

        ferias_rows = conn.execute("SELECT * FROM ferias").fetchall()
        ferias_map = {}
        for fr in ferias_rows:
            ferias_map.setdefault(fr["funcionario_id"], []).append(
                (date.fromisoformat(fr["data_inicio"]), date.fromisoformat(fr["data_fim"]))
            )

        # Restrição opcional de quais horários cada funcionário concorre no
        # rodízio genérico (não vale pra Técnico de Serviços, que tem cota
        # própria). Sem linha aqui = sem restrição, concorre a todos.
        elegiveis_map = {}
        for row in conn.execute("SELECT funcionario_id, horario_id FROM funcionario_horarios_elegiveis"):
            elegiveis_map.setdefault(row["funcionario_id"], set()).add(row["horario_id"])

        cur = conn.execute(
            "INSERT INTO escalas (data_inicio, data_fim, status, data_geracao) VALUES (?, ?, 'Gerada', ?)",
            (data_inicio.isoformat(), data_fim.isoformat(), date.today().isoformat()),
        )
        escala_id = cur.lastrowid

        funcionario_ids_participantes = set()

        for semana_inicio, semana_fim in semanas:
            atribuicoes_semana = []
            tecnicos_servico_semana = []
            rotulo_semana = f"Semana {semana_inicio.strftime('%d/%m')}–{semana_fim.strftime('%d/%m')}"

            for f in funcionarios:
                situacao_ferias, retorno_ferias = _situacao_ferias_na_semana(
                    f["id"], semana_inicio, semana_fim, ferias_map
                )
                if situacao_ferias == "semana_toda":
                    conn.execute(
                        "INSERT INTO escala_funcionarios "
                        "(escala_id, funcionario_id, semana_inicio, semana_fim, horario_id, folga, observacao) "
                        "VALUES (?, ?, ?, ?, NULL, 1, ?)",
                        (
                            escala_id, f["id"], semana_inicio.isoformat(), semana_fim.isoformat(),
                            f"Retorno {retorno_ferias.strftime('%d/%m')}",
                        ),
                    )
                    continue

                # Retorno de férias dentro dessa semana: tem atribuição normal,
                # mas nunca de abertura (evita impactar a loja logo na volta),
                # com observação marcando a data de retorno.
                sem_abertura = situacao_ferias == "retorno_na_semana"
                observacao_retorno = (
                    f"Retorno {retorno_ferias.strftime('%d/%m')}" if sem_abertura else None
                )

                if not f["participa_rodizio"]:
                    # Fora do rodízio: horário fixo definido no cadastro (não
                    # passa pelo motor de rodízio nem pela cota de técnicos).
                    horario_fixo = horarios_por_id.get(f["horario_preferencial_id"])
                    if horario_fixo is None:
                        avisos.append(
                            f"{f['nome']} não participa do rodízio mas não tem horário principal "
                            f"definido — ficou sem atribuição na {rotulo_semana}."
                        )
                        continue
                    conn.execute(
                        "INSERT INTO escala_funcionarios "
                        "(escala_id, funcionario_id, semana_inicio, semana_fim, horario_id, observacao) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            escala_id, f["id"], semana_inicio.isoformat(), semana_fim.isoformat(),
                            horario_fixo["id"], observacao_retorno,
                        ),
                    )
                    atribuicoes_semana.append(_montar_atribuicao(f, horario_fixo))
                    continue

                if f["funcao_nome"] == "Menor Aprendiz":
                    if horario_fixo_aprendiz:
                        conn.execute(
                            "INSERT INTO escala_funcionarios "
                            "(escala_id, funcionario_id, semana_inicio, semana_fim, horario_id, observacao) "
                            "VALUES (?, ?, ?, ?, ?, ?)",
                            (
                                escala_id, f["id"], semana_inicio.isoformat(), semana_fim.isoformat(),
                                horario_fixo_aprendiz["id"], observacao_retorno,
                            ),
                        )
                        atribuicoes_semana.append(_montar_atribuicao(f, horario_fixo_aprendiz))
                    continue

                if f["funcao_nome"] == TECNICO_SERVICO_FUNCAO:
                    # Tratado em lote depois do loop — a cota fixa (H01/H03/
                    # H04/H05) depende de olhar todos os técnicos da semana
                    # de uma vez, não dá pra decidir um por um aqui.
                    tecnicos_servico_semana.append({
                        "funcionario": f, "sem_abertura": sem_abertura, "observacao": observacao_retorno,
                    })
                    continue

                ids_elegiveis = elegiveis_map.get(f["id"])
                horarios_candidatos = (
                    [h for h in horarios if h["id"] in ids_elegiveis] if ids_elegiveis else horarios
                )
                horario_escolhido, tipo = rodizio.escolher_horario_para_funcionario(
                    f["id"], horarios_candidatos, conn=conn,
                    excluir_tipos={rodizio.TIPO_ABERTURA} if sem_abertura else None,
                )
                if horario_escolhido is None:
                    avisos.append(f"Sem horário disponível dentro dos horários elegíveis — {f['nome']} "
                                  f"ficou sem atribuição na {rotulo_semana}.")
                    continue

                conn.execute(
                    "INSERT INTO escala_funcionarios "
                    "(escala_id, funcionario_id, semana_inicio, semana_fim, horario_id, observacao) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        escala_id, f["id"], semana_inicio.isoformat(), semana_fim.isoformat(),
                        horario_escolhido["id"], observacao_retorno,
                    ),
                )
                rodizio.registrar_uso(
                    f["id"], tipo, semana_inicio.isoformat(), horario_id=horario_escolhido["id"], conn=conn
                )
                atribuicoes_semana.append(_montar_atribuicao(f, horario_escolhido))
                funcionario_ids_participantes.add(f["id"])

            avisos.extend(_atribuir_tecnicos_servico(
                tecnicos_servico_semana, horarios_por_codigo, escala_id,
                semana_inicio, semana_fim, atribuicoes_semana, conn,
            ))
            funcionario_ids_participantes.update(
                item["funcionario"]["id"] for item in tecnicos_servico_semana
            )

            cobertura_ok, problemas = validar_cobertura_dia(atribuicoes_semana)
            if not cobertura_ok:
                for p in problemas:
                    avisos.append(f"{rotulo_semana}: {p}")

        indice = rodizio.indice_justica_geral(funcionario_ids_participantes, conn=conn)
        conn.execute("UPDATE escalas SET indice_justica = ? WHERE id = ?", (indice, escala_id))

    return escala_id, avisos


def listar_escalas_geradas():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM escalas ORDER BY data_inicio DESC").fetchall()


def obter_escala(data_inicio: date, data_fim: date = None):
    """Busca a escala pela segunda-feira inicial. Se data_fim não for
    informado, casa com qualquer duração (pega a mais recente com essa data_inicio)."""
    with get_connection() as conn:
        if data_fim:
            return conn.execute(
                "SELECT * FROM escalas WHERE data_inicio = ? AND data_fim = ?",
                (data_inicio.isoformat(), data_fim.isoformat()),
            ).fetchone()
        return conn.execute(
            "SELECT * FROM escalas WHERE data_inicio = ? ORDER BY data_fim DESC LIMIT 1",
            (data_inicio.isoformat(),),
        ).fetchone()


def obter_escala_por_id(escala_id):
    with get_connection() as conn:
        return conn.execute("SELECT * FROM escalas WHERE id = ?", (escala_id,)).fetchone()


def obter_grade_escala(escala_id):
    """Registros completos (funcionário x semana) prontos pra exibição/exportação."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT ef.*, f.nome as funcionario_nome, fc.nome as funcao_nome, fc.cor_hex,
                   h.codigo, h.entrada, h.saida_almoco, h.retorno_almoco, h.saida
            FROM escala_funcionarios ef
            JOIN funcionarios f ON f.id = ef.funcionario_id
            JOIN funcoes fc ON fc.id = f.funcao_id
            LEFT JOIN horarios h ON h.id = ef.horario_id
            WHERE ef.escala_id = ?
            ORDER BY ef.semana_inicio, fc.nome, f.nome
            """,
            (escala_id,),
        ).fetchall()


def alterar_atribuicao_manual(escala_funcionario_id, novo_horario_id, observacao=None, usuario_atuante=None):
    from app.repositories import registrar_auditoria

    # novo_horario_id None => usuário escolheu "Folga / Férias" no seletor.
    folga = 1 if novo_horario_id is None else 0
    with get_connection() as conn:
        registro = conn.execute(
            "SELECT funcionario_id, semana_inicio FROM escala_funcionarios WHERE id = ?",
            (escala_funcionario_id,),
        ).fetchone()
        conn.execute(
            "UPDATE escala_funcionarios SET horario_id = ?, folga = ?, observacao = ? WHERE id = ?",
            (novo_horario_id, folga, observacao, escala_funcionario_id),
        )
        # Sem isso, uma alteração manual "some" pro motor de rodízio — ele não
        # saberia que esse colaborador pegou esse horário, e poderia repetir
        # o mesmo horário-chave (ex: abertura) pra ele de novo sem querer.
        if novo_horario_id is not None and registro is not None:
            horario = conn.execute("SELECT * FROM horarios WHERE id = ?", (novo_horario_id,)).fetchone()
            if horario is not None:
                tipo = rodizio.classificar_horario(horario)
                rodizio.registrar_uso(
                    registro["funcionario_id"], tipo, registro["semana_inicio"],
                    horario_id=novo_horario_id, conn=conn,
                )
    registrar_auditoria(
        "Alteração manual de escala", f"escala_funcionario_id={escala_funcionario_id}", usuario_atuante
    )


def trocar_atribuicoes(escala_funcionario_id_a, escala_funcionario_id_b, usuario_atuante=None):
    """Troca o horário (ou férias/folga) entre dois colaboradores na MESMA
    semana — ex: um funcionário pede pra trocar de turno com um colega."""
    from app.repositories import registrar_auditoria

    with get_connection() as conn:
        a = conn.execute(
            "SELECT * FROM escala_funcionarios WHERE id = ?", (escala_funcionario_id_a,)
        ).fetchone()
        b = conn.execute(
            "SELECT * FROM escala_funcionarios WHERE id = ?", (escala_funcionario_id_b,)
        ).fetchone()
        if a is None or b is None:
            raise ValueError("Registro de escala não encontrado.")
        if a["escala_id"] != b["escala_id"] or a["semana_inicio"] != b["semana_inicio"]:
            raise ValueError("Só é possível trocar atribuições da mesma semana.")
        if a["funcionario_id"] == b["funcionario_id"]:
            raise ValueError("Selecione dois colaboradores diferentes.")

        conn.execute(
            "UPDATE escala_funcionarios SET horario_id = ?, folga = ?, observacao = ? WHERE id = ?",
            (b["horario_id"], b["folga"], b["observacao"], a["id"]),
        )
        conn.execute(
            "UPDATE escala_funcionarios SET horario_id = ?, folga = ?, observacao = ? WHERE id = ?",
            (a["horario_id"], a["folga"], a["observacao"], b["id"]),
        )

        # Registra o histórico pro horário que cada um PASSOU a ter, senão o
        # motor de rodízio fica com a marcação antiga (de antes da troca).
        if b["horario_id"] is not None:
            horario_b = conn.execute("SELECT * FROM horarios WHERE id = ?", (b["horario_id"],)).fetchone()
            if horario_b is not None:
                rodizio.registrar_uso(
                    a["funcionario_id"], rodizio.classificar_horario(horario_b), a["semana_inicio"],
                    horario_id=b["horario_id"], conn=conn,
                )
        if a["horario_id"] is not None:
            horario_a = conn.execute("SELECT * FROM horarios WHERE id = ?", (a["horario_id"],)).fetchone()
            if horario_a is not None:
                rodizio.registrar_uso(
                    b["funcionario_id"], rodizio.classificar_horario(horario_a), b["semana_inicio"],
                    horario_id=a["horario_id"], conn=conn,
                )

        nome_a = conn.execute(
            "SELECT nome FROM funcionarios WHERE id = ?", (a["funcionario_id"],)
        ).fetchone()["nome"]
        nome_b = conn.execute(
            "SELECT nome FROM funcionarios WHERE id = ?", (b["funcionario_id"],)
        ).fetchone()["nome"]
        rotulo_semana = f"semana {date.fromisoformat(a['semana_inicio']).strftime('%d/%m')}"

    registrar_auditoria(
        "Troca de horário entre colaboradores",
        f"{nome_a} ↔ {nome_b} ({rotulo_semana})",
        usuario_atuante,
    )


def preencher_historico_retroativo():
    """
    Manutenção pontual: preenche historico_rodizio pra atribuições que já
    existem em escala_funcionarios mas nunca passaram por registrar_uso —
    caso de escalas ajustadas manualmente antes da correção de
    alterar_atribuicao_manual/trocar_atribuicoes (essas duas agora já
    registram sozinhas, isso aqui é só pra cobrir o que ficou pra trás).

    Idempotente: seguro rodar mais de uma vez, não duplica registro.
    Retorna quantos registros foram inseridos.
    """
    with get_connection() as conn:
        atribuicoes = conn.execute(
            "SELECT id, funcionario_id, semana_inicio, horario_id FROM escala_funcionarios "
            "WHERE horario_id IS NOT NULL AND folga = 0"
        ).fetchall()

        inseridos = 0
        for a in atribuicoes:
            ja_existe = conn.execute(
                "SELECT 1 FROM historico_rodizio WHERE funcionario_id = ? AND horario_id = ? AND data = ?",
                (a["funcionario_id"], a["horario_id"], a["semana_inicio"]),
            ).fetchone()
            if ja_existe:
                continue
            horario = conn.execute("SELECT * FROM horarios WHERE id = ?", (a["horario_id"],)).fetchone()
            if horario is None:
                continue
            tipo = rodizio.classificar_horario(horario)
            conn.execute(
                "INSERT INTO historico_rodizio (funcionario_id, tipo, data, horario_id) VALUES (?, ?, ?, ?)",
                (a["funcionario_id"], tipo, a["semana_inicio"], a["horario_id"]),
            )
            inseridos += 1

    return inseridos
