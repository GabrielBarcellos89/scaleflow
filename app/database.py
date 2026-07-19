"""
Camada de acesso a dados do ScaleFlow (SQLite).

Contém a criação do schema e um seed inicial mínimo (perfis de usuário,
funções e horários de exemplo) para o app subir funcional na primeira vez.
Todos os dados de exemplo são genéricos — sem vínculo a nenhuma empresa.
"""
import sqlite3
from contextlib import contextmanager

import bcrypt

from app.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    nome            TEXT NOT NULL,
    usuario         TEXT NOT NULL UNIQUE,
    senha_hash      TEXT NOT NULL,
    perfil          TEXT NOT NULL CHECK (perfil IN ('Administrador', 'Operador')),
    ativo           INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS funcoes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    nome            TEXT NOT NULL UNIQUE,
    cor_hex         TEXT NOT NULL DEFAULT '#3498DB'
);

CREATE TABLE IF NOT EXISTS horarios (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo          TEXT NOT NULL UNIQUE,
    entrada         TEXT NOT NULL,
    saida_almoco    TEXT NOT NULL,
    retorno_almoco  TEXT NOT NULL,
    saida           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS funcionarios (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    nome                TEXT NOT NULL,
    matricula           TEXT,
    funcao_id           INTEGER NOT NULL REFERENCES funcoes(id),
    data_admissao       TEXT,
    situacao            TEXT NOT NULL DEFAULT 'Ativo'
                        CHECK (situacao IN ('Ativo', 'Férias', 'Afastado')),
    participa_rodizio   INTEGER NOT NULL DEFAULT 1,
    pode_abrir          INTEGER NOT NULL DEFAULT 0,
    pode_fechar         INTEGER NOT NULL DEFAULT 0,
    observacoes         TEXT,
    -- Só usado quando participa_rodizio = 0: horário fixo do colaborador,
    -- que não passa pelo motor de rodízio (ex: sempre H04).
    horario_preferencial_id INTEGER REFERENCES horarios(id)
);

-- Restringe, pra funcionários que PARTICIPAM do rodízio, quais horários
-- eles concorrem (ex: alguém que nunca faz o horário de almoço mais tarde).
-- Vazio (sem linhas pra esse funcionário) = sem restrição, concorre a todos
-- os horários — mantém o comportamento atual pra quem não configurar isso.
-- Não é usado por Técnico de Serviços, que tem cota fixa própria.
CREATE TABLE IF NOT EXISTS funcionario_horarios_elegiveis (
    funcionario_id  INTEGER NOT NULL REFERENCES funcionarios(id),
    horario_id      INTEGER NOT NULL REFERENCES horarios(id),
    PRIMARY KEY (funcionario_id, horario_id)
);

CREATE TABLE IF NOT EXISTS ferias (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    funcionario_id  INTEGER NOT NULL REFERENCES funcionarios(id),
    data_inicio     TEXT NOT NULL,
    data_fim        TEXT NOT NULL,
    observacao      TEXT
);

-- Escala não é mais presa a mês/ano — o usuário escolhe a semana inicial
-- (sempre uma segunda-feira) e quantas semanas gerar a partir dali.
CREATE TABLE IF NOT EXISTS escalas (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    data_inicio         TEXT NOT NULL,
    data_fim            TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'Gerada',
    data_geracao        TEXT NOT NULL,
    indice_justica      REAL,
    UNIQUE(data_inicio, data_fim)
);

-- Atribuição é por SEMANA (segunda a sábado, domingo desprezado) — o
-- colaborador segue o mesmo horário a semana toda, não dia a dia.
CREATE TABLE IF NOT EXISTS escala_funcionarios (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    escala_id       INTEGER NOT NULL REFERENCES escalas(id),
    funcionario_id  INTEGER NOT NULL REFERENCES funcionarios(id),
    semana_inicio   TEXT NOT NULL,
    semana_fim      TEXT NOT NULL,
    horario_id      INTEGER REFERENCES horarios(id),
    folga           INTEGER NOT NULL DEFAULT 0,
    observacao      TEXT
);

-- Guarda a contagem histórica de abertura/fechamento/intermediário por
-- funcionário, usada pelo motor de rodízio pra calcular o índice de justiça.
-- horario_id permite rodízio fino: além da categoria ampla (abertura/
-- fechamento/intermediário), rastreia qual horário específico foi usado,
-- pra não repetir sempre o mesmo horário (ex: sempre o mesmo almoço) dentro
-- de uma categoria que tem mais de um horário equivalente.
CREATE TABLE IF NOT EXISTS historico_rodizio (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    funcionario_id  INTEGER NOT NULL REFERENCES funcionarios(id),
    tipo            TEXT NOT NULL CHECK (tipo IN ('abertura', 'fechamento', 'intermediario')),
    data            TEXT NOT NULL,
    horario_id      INTEGER REFERENCES horarios(id)
);

CREATE TABLE IF NOT EXISTS auditoria (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id      INTEGER REFERENCES usuarios(id),
    data_hora       TEXT NOT NULL,
    acao            TEXT NOT NULL,
    detalhes        TEXT
);

CREATE TABLE IF NOT EXISTS configuracoes (
    chave           TEXT PRIMARY KEY,
    valor           TEXT
);
"""

SEED_FUNCOES = [
    ("Assistente Administrativo", "#9B59B6"),
    ("Consultor Técnico Linha Leve", "#27AE60"),
    ("Consultor Técnico Linha Pesada", "#F39C12"),
    ("Técnico de Serviços", "#3498DB"),
    ("Auxiliar de Estoque", "#8B5E3C"),
    ("Menor Aprendiz", "#00BCD4"),
]

SEED_HORARIOS = [
    ("H01", "07:30", "11:00", "13:00", "17:30"),
    ("H02", "08:00", "11:00", "13:00", "18:00"),
    ("H03", "08:00", "11:30", "13:30", "18:00"),
    ("H04", "08:00", "12:00", "14:00", "18:00"),
    ("H05", "08:00", "13:00", "15:00", "18:00"),
]


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # WAL + busy_timeout: necessário pro app web (requisições concorrentes de
    # múltiplos usuários); inofensivo pro app desktop, que também passa por aqui.
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _migrar_historico_rodizio(conn):
    """historico_rodizio existia antes sem horario_id — ALTER TABLE idempotente
    pra bancos já em produção (CREATE TABLE IF NOT EXISTS não adiciona coluna
    em tabela existente)."""
    colunas = [row["name"] for row in conn.execute("PRAGMA table_info(historico_rodizio)")]
    if "horario_id" not in colunas:
        conn.execute("ALTER TABLE historico_rodizio ADD COLUMN horario_id INTEGER REFERENCES horarios(id)")


def _migrar_funcionarios(conn):
    """funcionarios existia antes sem horario_preferencial_id — mesmo
    esquema de migração idempotente do historico_rodizio."""
    colunas = [row["name"] for row in conn.execute("PRAGMA table_info(funcionarios)")]
    if "horario_preferencial_id" not in colunas:
        conn.execute(
            "ALTER TABLE funcionarios ADD COLUMN horario_preferencial_id INTEGER REFERENCES horarios(id)"
        )


def init_db():
    """Cria o schema (se não existir) e popula dados iniciais."""
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        _migrar_historico_rodizio(conn)
        _migrar_funcionarios(conn)

        cur = conn.execute("SELECT COUNT(*) FROM funcoes")
        if cur.fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO funcoes (nome, cor_hex) VALUES (?, ?)", SEED_FUNCOES
            )

        cur = conn.execute("SELECT COUNT(*) FROM horarios")
        if cur.fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO horarios (codigo, entrada, saida_almoco, retorno_almoco, saida) "
                "VALUES (?, ?, ?, ?, ?)",
                SEED_HORARIOS,
            )

        cur = conn.execute("SELECT COUNT(*) FROM usuarios")
        if cur.fetchone()[0] == 0:
            _criar_usuarios_iniciais(conn)


def _criar_usuarios_iniciais(conn):
    """Usuários padrão de primeira execução. Trocar a senha no primeiro login."""
    usuarios_iniciais = [
        ("Administrador", "admin", "admin123", "Administrador"),
        ("Operador", "operador", "operador123", "Operador"),
    ]
    for nome, usuario, senha, perfil in usuarios_iniciais:
        senha_hash = bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()
        conn.execute(
            "INSERT INTO usuarios (nome, usuario, senha_hash, perfil) VALUES (?, ?, ?, ?)",
            (nome, usuario, senha_hash, perfil),
        )


def autenticar(usuario: str, senha: str):
    """Retorna a linha do usuário se as credenciais forem válidas, senão None."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM usuarios WHERE usuario = ? AND ativo = 1", (usuario,)
        ).fetchone()
        if row and bcrypt.checkpw(senha.encode(), row["senha_hash"].encode()):
            return row
        return None
