from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.config import (
    APP_NAME, APP_SLOGAN_LINHA1, APP_SLOGAN_LINHA2, DESENVOLVEDOR_NOME,
    DESENVOLVEDOR_ORG, DESENVOLVEDOR_URL,
)
from web.nav import NAV_ITEMS

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals["nav_items"] = NAV_ITEMS
templates.env.globals["app_name"] = APP_NAME
templates.env.globals["app_slogan_linha1"] = APP_SLOGAN_LINHA1
templates.env.globals["app_slogan_linha2"] = APP_SLOGAN_LINHA2
templates.env.globals["desenvolvedor_nome"] = DESENVOLVEDOR_NOME
templates.env.globals["desenvolvedor_org"] = DESENVOLVEDOR_ORG
templates.env.globals["desenvolvedor_url"] = DESENVOLVEDOR_URL
