"""
Repositório de acesso a dados (CRUD) do ScaleFlow.

Toda escrita relevante passa por `registrar_auditoria`, alimentando a tela
de Configurações / Log de Auditoria.
"""
import sqlite3
from datetime import datetime

import bcrypt

from app.database import get_connection
from app.session import get_current_user


# ---------------------------------------------------------------------------
# Auditoria
# ---------------------------------------------------------------------------
def registrar_auditoria(acao: str, detalhes: str = "", usuario_atuante=None):
    """Registra quem fez o quê.

    `usuario_atuante` é o autor explícito da ação (linha/dict de usuários).
    Quando None, cai pro usuário da sessão em memória do app desktop — assim
    o desktop continua funcionando sem precisar passar isso em toda chamada.
    O app web SEMPRE passa `usuario_atuante` explicitamente (não existe
    sessão em memória compartilhada lá, cada requisição tem seu usuário).
    """
    if usuario_atuante is None:
        usuario_atuante = get_current_user()
    usuario_id = usuario_atuante["id"] if usuario_atuante else None
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO auditoria (usuario_id, data_hora, acao, detalhes) VALUES (?, ?, ?, ?)",
            (usuario_id, datetime.now().isoformat(timespec="seconds"), acao, detalhes),
        )


def listar_auditoria(limite=200):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT a.*, u.nome as usuario_nome
            FROM auditoria a
            LEFT JOIN usuarios u ON u.id = a.usuario_id
            ORDER BY a.data_hora DESC, a.id DESC
            LIMIT ?
            """,
            (limite,),
        ).fetchall()


# ---------------------------------------------------------------------------
# Funções
# ---------------------------------------------------------------------------
def listar_funcoes():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM funcoes ORDER BY nome").fetchall()


def criar_funcao(nome, cor_hex, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute("INSERT INTO funcoes (nome, cor_hex) VALUES (?, ?)", (nome, cor_hex))
    registrar_auditoria("Criar função", nome, usuario_atuante)


def atualizar_funcao(funcao_id, nome, cor_hex, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute(
            "UPDATE funcoes SET nome = ?, cor_hex = ? WHERE id = ?", (nome, cor_hex, funcao_id)
        )
    registrar_auditoria("Editar função", nome, usuario_atuante)


def excluir_funcao(funcao_id, usuario_atuante=None):
    with get_connection() as conn:
        nome = conn.execute("SELECT nome FROM funcoes WHERE id = ?", (funcao_id,)).fetchone()["nome"]
        conn.execute("DELETE FROM funcoes WHERE id = ?", (funcao_id,))
    registrar_auditoria("Excluir função", nome, usuario_atuante)


# ---------------------------------------------------------------------------
# Horários
# ---------------------------------------------------------------------------
def listar_horarios():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM horarios ORDER BY codigo").fetchall()


def criar_horario(codigo, entrada, saida_almoco, retorno_almoco, saida, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO horarios (codigo, entrada, saida_almoco, retorno_almoco, saida) "
            "VALUES (?, ?, ?, ?, ?)",
            (codigo, entrada, saida_almoco, retorno_almoco, saida),
        )
    registrar_auditoria("Criar horário", codigo, usuario_atuante)


def atualizar_horario(horario_id, codigo, entrada, saida_almoco, retorno_almoco, saida, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute(
            "UPDATE horarios SET codigo=?, entrada=?, saida_almoco=?, retorno_almoco=?, saida=? "
            "WHERE id=?",
            (codigo, entrada, saida_almoco, retorno_almoco, saida, horario_id),
        )
    registrar_auditoria("Editar horário", codigo, usuario_atuante)


def excluir_horario(horario_id, usuario_atuante=None):
    with get_connection() as conn:
        codigo = conn.execute(
            "SELECT codigo FROM horarios WHERE id = ?", (horario_id,)
        ).fetchone()["codigo"]
        conn.execute("DELETE FROM horarios WHERE id = ?", (horario_id,))
    registrar_auditoria("Excluir horário", codigo, usuario_atuante)


# ---------------------------------------------------------------------------
# Funcionários
# ---------------------------------------------------------------------------
def listar_funcionarios():
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT f.*, fc.nome as funcao_nome, fc.cor_hex
            FROM funcionarios f
            JOIN funcoes fc ON fc.id = f.funcao_id
            ORDER BY f.nome
            """
        ).fetchall()


def obter_funcionario(funcionario_id):
    with get_connection() as conn:
        return conn.execute("SELECT * FROM funcionarios WHERE id = ?", (funcionario_id,)).fetchone()


def listar_horarios_elegiveis(funcionario_id):
    """IDs dos horários que esse funcionário concorre no rodízio. Lista
    vazia = sem restrição, concorre a todos."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT horario_id FROM funcionario_horarios_elegiveis WHERE funcionario_id = ?",
            (funcionario_id,),
        ).fetchall()
    return [r["horario_id"] for r in rows]


def _salvar_horarios_elegiveis(conn, funcionario_id, horario_ids):
    conn.execute("DELETE FROM funcionario_horarios_elegiveis WHERE funcionario_id = ?", (funcionario_id,))
    for horario_id in horario_ids or []:
        conn.execute(
            "INSERT INTO funcionario_horarios_elegiveis (funcionario_id, horario_id) VALUES (?, ?)",
            (funcionario_id, horario_id),
        )


def criar_funcionario(dados: dict, usuario_atuante=None):
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO funcionarios
                (nome, matricula, funcao_id, data_admissao, situacao,
                 participa_rodizio, pode_abrir, pode_fechar, observacoes,
                 horario_preferencial_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dados["nome"], dados.get("matricula"), dados["funcao_id"],
                dados.get("data_admissao"), dados.get("situacao", "Ativo"),
                int(dados.get("participa_rodizio", True)),
                int(dados.get("pode_abrir", False)),
                int(dados.get("pode_fechar", False)),
                dados.get("observacoes"),
                dados.get("horario_preferencial_id") or None,
            ),
        )
        _salvar_horarios_elegiveis(conn, cur.lastrowid, dados.get("horarios_elegiveis"))
    registrar_auditoria("Criar funcionário", dados["nome"], usuario_atuante)


def atualizar_funcionario(funcionario_id, dados: dict, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE funcionarios SET
                nome=?, matricula=?, funcao_id=?, data_admissao=?, situacao=?,
                participa_rodizio=?, pode_abrir=?, pode_fechar=?, observacoes=?,
                horario_preferencial_id=?
            WHERE id=?
            """,
            (
                dados["nome"], dados.get("matricula"), dados["funcao_id"],
                dados.get("data_admissao"), dados.get("situacao", "Ativo"),
                int(dados.get("participa_rodizio", True)),
                int(dados.get("pode_abrir", False)),
                int(dados.get("pode_fechar", False)),
                dados.get("observacoes"),
                dados.get("horario_preferencial_id") or None,
                funcionario_id,
            ),
        )
        _salvar_horarios_elegiveis(conn, funcionario_id, dados.get("horarios_elegiveis"))
    registrar_auditoria("Editar funcionário", dados["nome"], usuario_atuante)


def excluir_funcionario(funcionario_id, usuario_atuante=None):
    with get_connection() as conn:
        nome = conn.execute(
            "SELECT nome FROM funcionarios WHERE id = ?", (funcionario_id,)
        ).fetchone()["nome"]
        conn.execute("DELETE FROM funcionarios WHERE id = ?", (funcionario_id,))
    registrar_auditoria("Excluir funcionário", nome, usuario_atuante)


# ---------------------------------------------------------------------------
# Férias
# ---------------------------------------------------------------------------
def listar_ferias():
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT fe.*, f.nome as funcionario_nome
            FROM ferias fe
            JOIN funcionarios f ON f.id = fe.funcionario_id
            ORDER BY fe.data_inicio DESC
            """
        ).fetchall()


def criar_ferias(funcionario_id, data_inicio, data_fim, observacao=None, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO ferias (funcionario_id, data_inicio, data_fim, observacao) "
            "VALUES (?, ?, ?, ?)",
            (funcionario_id, data_inicio, data_fim, observacao),
        )
        conn.execute(
            "UPDATE funcionarios SET situacao = 'Férias' WHERE id = ?", (funcionario_id,)
        )
    registrar_auditoria(
        "Cadastrar férias", f"funcionario_id={funcionario_id} {data_inicio}–{data_fim}", usuario_atuante
    )


def excluir_ferias(ferias_id, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute("DELETE FROM ferias WHERE id = ?", (ferias_id,))
    registrar_auditoria("Excluir férias", f"ferias_id={ferias_id}", usuario_atuante)


# ---------------------------------------------------------------------------
# Usuários
# ---------------------------------------------------------------------------
def listar_usuarios():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM usuarios ORDER BY nome").fetchall()


def criar_usuario(nome, usuario, senha, perfil, usuario_atuante=None):
    senha_hash = bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO usuarios (nome, usuario, senha_hash, perfil) VALUES (?, ?, ?, ?)",
            (nome, usuario, senha_hash, perfil),
        )
    registrar_auditoria("Criar usuário", usuario, usuario_atuante)


def redefinir_senha(usuario_id, nova_senha, usuario_atuante=None):
    senha_hash = bcrypt.hashpw(nova_senha.encode(), bcrypt.gensalt()).decode()
    with get_connection() as conn:
        conn.execute("UPDATE usuarios SET senha_hash = ? WHERE id = ?", (senha_hash, usuario_id))
    registrar_auditoria("Redefinir senha", f"usuario_id={usuario_id}", usuario_atuante)


def alternar_ativo(usuario_id, ativo: bool, usuario_atuante=None):
    with get_connection() as conn:
        conn.execute("UPDATE usuarios SET ativo = ? WHERE id = ?", (int(ativo), usuario_id))
    registrar_auditoria(
        "Ativar/Inativar usuário", f"usuario_id={usuario_id} ativo={ativo}", usuario_atuante
    )
