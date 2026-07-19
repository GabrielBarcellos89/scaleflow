"""
Configurações globais do ScaleFlow.
"""
from pathlib import Path

APP_NAME = "ScaleFlow"
APP_SLOGAN = "Planejamento inteligente. Equipes organizadas."
APP_SLOGAN_LINHA1 = "Planejamento inteligente."
APP_SLOGAN_LINHA2 = "Equipes organizadas."
APP_VERSION = "0.1.0"

DESENVOLVEDOR_NOME = "Gabriel Barcellos"
DESENVOLVEDOR_ORG = "BNS (Barcellos Networking Solution)"
DESENVOLVEDOR_URL = "https://barcellos.tec.br"

# Diretórios base
BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
RESOURCES_DIR = APP_DIR / "resources"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "scaleflow.db"

# Regras de negócio (genéricas, configuráveis futuramente via tela de Configurações)
JORNADA_MAXIMA_HORAS = 8
INTERVALO_OBRIGATORIO_HORAS = 2
LOJA_ABERTURA = "07:30"
LOJA_FECHAMENTO = "18:00"
