"""
Identidade visual do ScaleFlow.

Toda cor, fonte e espaçamento do app deve vir daqui — nunca hardcoded
direto nos widgets. Isso mantém o tema consistente e fácil de ajustar
(ex: futura tela de Configurações com tema claro/escuro).
"""

import sys
import ctypes


def apply_dark_titlebar(widget, cor_hex="#111111"):
    """Pinta a barra de título nativa (Windows 11) na cor da marca.
    Sem efeito em outros SOs ou builds antigos do Windows — falha em silêncio.
    """
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        r = int(cor_hex[1:3], 16)
        g = int(cor_hex[3:5], 16)
        b = int(cor_hex[5:7], 16)
        colorref = ctypes.c_int(r | (g << 8) | (b << 16))
        dwmapi = ctypes.windll.dwmapi
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        DWMWA_CAPTION_COLOR = 35
        dark_mode = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd), DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(dark_mode), ctypes.sizeof(dark_mode)
        )
        dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd), DWMWA_CAPTION_COLOR,
            ctypes.byref(colorref), ctypes.sizeof(colorref)
        )
        # O Windows só repinta a área não-cliente (a barra de título) depois
        # de um SetWindowPos com SWP_FRAMECHANGED — sem isso a cor não aparece.
        SWP_NOMOVE, SWP_NOSIZE, SWP_NOZORDER, SWP_FRAMECHANGED = 0x2, 0x1, 0x4, 0x20
        ctypes.windll.user32.SetWindowPos(
            ctypes.c_void_p(hwnd), ctypes.c_void_p(0), 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
        )
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Paleta principal
# ---------------------------------------------------------------------------
PRIMARY_RED = "#E31B23"
PRIMARY_RED_GRADIENT_END = "#FF4747"
BLACK = "#111111"
WHITE = "#FFFFFF"
BG_LIGHT = "#F5F6F8"
GRAY = "#C8CDD5"
GRAY_DARK = "#525B66"

# Cores de apoio (usadas em gráficos, badges e indicadores)
SUPPORT_GREEN = "#27AE60"
SUPPORT_ORANGE = "#F39C12"
SUPPORT_RED = "#E74C3C"
SUPPORT_BLUE = "#3498DB"
SUPPORT_CYAN = "#00BCD4"
SUPPORT_PURPLE = "#9B59B6"
SUPPORT_BROWN = "#8B5E3C"

# Cor por função (usada na tabela de escala e nos cards de "Cores por Função")
# Ajustável futuramente pela tela de Cadastro de Funções.
FUNCAO_COLOR_MAP = {
    "Técnico de Serviços": SUPPORT_BLUE,
    "Consultor Técnico Linha Leve": SUPPORT_GREEN,
    "Consultor Técnico Linha Pesada": SUPPORT_ORANGE,
    "Assistente Administrativo": SUPPORT_PURPLE,
    "Auxiliar de Estoque": SUPPORT_BROWN,
    "Menor Aprendiz": SUPPORT_CYAN,
}

# ---------------------------------------------------------------------------
# Tipografia
# ---------------------------------------------------------------------------
# Rajdhani  -> títulos / branding
# Inter     -> textos e parágrafos
# Montserrat-> botões e destaques
#
# Nota: essas fontes não vêm pré-instaladas no SO. Para renderizar igual ao
# brandbook, baixe as famílias (Google Fonts) e instale localmente, ou
# carregue via QFontDatabase.addApplicationFont() apontando pros .ttf em
# app/resources/fonts/. Enquanto isso, o QSS abaixo já tem fallback pra
# fontes padrão do sistema.
FONT_TITLE = "Rajdhani, 'Segoe UI', sans-serif"
FONT_BODY = "Inter, 'Segoe UI', sans-serif"
FONT_BUTTON = "Montserrat, 'Segoe UI', sans-serif"


def build_stylesheet() -> str:
    """Gera o QSS global da aplicação a partir da paleta acima."""
    return f"""
    /* ---------- Base ---------- */
    QWidget {{
        background-color: {BG_LIGHT};
        color: {BLACK};
        font-family: {FONT_BODY};
        font-size: 13px;
    }}

    QMainWindow {{
        background-color: {BG_LIGHT};
    }}

    /* ---------- Títulos ---------- */
    QLabel[role="title"] {{
        font-family: {FONT_TITLE};
        font-size: 22px;
        font-weight: 700;
        color: {BLACK};
    }}

    QLabel[role="subtitle"] {{
        font-family: {FONT_BODY};
        font-size: 13px;
        color: {GRAY_DARK};
    }}

    /* ---------- Sidebar ---------- */
    QFrame#Sidebar {{
        background-color: {BLACK};
        min-width: 220px;
        max-width: 220px;
    }}

    QFrame#Sidebar QLabel {{
        background-color: transparent;
    }}

    QFrame#Sidebar QFrame {{
        background-color: transparent;
    }}

    QPushButton[role="nav"] {{
        background-color: transparent;
        color: {WHITE};
        text-align: left;
        padding: 10px 16px;
        border: none;
        border-radius: 6px;
        font-family: {FONT_BODY};
        font-size: 13px;
    }}

    QPushButton[role="nav"]:hover {{
        background-color: #262626;
    }}

    QPushButton[role="nav"][active="true"] {{
        background-color: {PRIMARY_RED};
        font-weight: 600;
    }}

    /* ---------- Botões primários ---------- */
    QPushButton[role="primary"] {{
        background-color: {PRIMARY_RED};
        color: {WHITE};
        font-family: {FONT_BUTTON};
        font-weight: 600;
        border: none;
        border-radius: 8px;
        padding: 10px 18px;
    }}

    QPushButton[role="primary"]:hover {{
        background-color: {PRIMARY_RED_GRADIENT_END};
    }}

    QPushButton[role="primary"]:pressed {{
        background-color: #C4151B;
    }}

    QPushButton[role="secondary"] {{
        background-color: transparent;
        color: {GRAY_DARK};
        border: 1px solid {GRAY};
        border-radius: 8px;
        padding: 8px 14px;
        font-family: {FONT_BODY};
    }}

    /* ---------- Cards ---------- */
    QFrame[role="card"] {{
        background-color: {WHITE};
        border: 1px solid {GRAY};
        border-radius: 10px;
    }}

    /* ---------- Campos de entrada ---------- */
    QLineEdit {{
        background-color: {WHITE};
        border: 1px solid {GRAY};
        border-radius: 6px;
        padding: 8px 10px;
        color: {BLACK};
        font-family: {FONT_BODY};
    }}

    QLineEdit:focus {{
        border: 1px solid {PRIMARY_RED};
    }}

    /* ---------- Tabelas ---------- */
    QTableWidget {{
        background-color: {WHITE};
        border: 1px solid {GRAY};
        gridline-color: {GRAY};
        selection-background-color: {PRIMARY_RED};
        selection-color: {WHITE};
    }}

    QHeaderView::section {{
        background-color: {BG_LIGHT};
        color: {GRAY_DARK};
        padding: 6px;
        border: none;
        font-weight: 600;
        font-family: {FONT_BODY};
    }}

    /* ---------- Tela de login (fundo escuro) ---------- */
    QWidget#LoginRoot {{
        background-color: {BLACK};
    }}

    QFrame#LoginCard {{
        background-color: #1A1A1A;
        border-radius: 12px;
    }}

    QFrame#LoginCard QLabel {{
        background-color: transparent;
    }}

    QFrame#LoginCard QLineEdit {{
        background-color: {WHITE};
    }}
    """
