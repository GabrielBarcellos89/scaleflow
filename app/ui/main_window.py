from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QStackedWidget
)

from app.config import APP_NAME, RESOURCES_DIR
from app.database import get_connection
from app.formatacao import data_por_extenso
from app.theme import GRAY_DARK, PRIMARY_RED
from app.session import is_admin
from app.ui.crud_pages import FuncionariosPage, FuncoesPage, HorariosPage, FeriasPage, UsuariosPage
from app.ui.escalas_page import EscalasPage
from app.ui.historico_page import HistoricoPage
from app.ui.configuracoes_page import ConfiguracoesPage

# (key, label, somente_admin)
NAV_ITEMS = [
    ("dashboard", "Dashboard", False),
    ("funcionarios", "Funcionários", False),  # ações de edição checam is_admin() por dentro
    ("funcoes", "Funções", True),
    ("horarios", "Horários", True),
    ("escalas", "Escalas", False),
    ("ferias", "Férias", False),
    ("historico", "Histórico", False),
    ("configuracoes", "Configurações", True),
    ("usuarios", "Usuários", True),
]


class Sidebar(QFrame):
    def __init__(self, on_navigate, usuario_logado, on_sair):
        super().__init__()
        self.setObjectName("Sidebar")
        self._on_navigate = on_navigate
        self._buttons = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(4)

        brand_pixmap = QPixmap(str(RESOURCES_DIR / "logo_scaleflow.png"))
        brand = QLabel()
        brand.setPixmap(brand_pixmap.scaledToWidth(160, Qt.SmoothTransformation))
        brand.setAlignment(Qt.AlignCenter)
        brand.setStyleSheet("padding: 6px 8px 20px 8px;")
        layout.addWidget(brand)

        admin = is_admin()
        for key, label, somente_admin in NAV_ITEMS:
            if somente_admin and not admin:
                continue
            btn = QPushButton(label)
            btn.setProperty("role", "nav")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, k=key: self._select(k))
            layout.addWidget(btn)
            self._buttons[key] = btn

        layout.addStretch()

        rodape = QFrame()
        rodape_layout = QVBoxLayout(rodape)
        rodape_layout.setContentsMargins(8, 8, 8, 0)
        usuario_label = QLabel(f"{usuario_logado['nome']}")
        usuario_label.setStyleSheet("color: white; font-size: 12px; font-weight: 600;")
        perfil_label = QLabel(usuario_logado["perfil"])
        perfil_label.setStyleSheet("color: #888888; font-size: 10px;")
        sair_btn = QPushButton("Sair")
        sair_btn.setProperty("role", "nav")
        sair_btn.setCursor(Qt.PointingHandCursor)
        sair_btn.clicked.connect(on_sair)

        rodape_layout.addWidget(usuario_label)
        rodape_layout.addWidget(perfil_label)
        rodape_layout.addWidget(sair_btn)
        layout.addWidget(rodape)

        self._select("dashboard")

    def _select(self, key):
        for k, btn in self._buttons.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._on_navigate(key)


class MetricCard(QFrame):
    def __init__(self, titulo, valor, legenda, cor_destaque=PRIMARY_RED):
        super().__init__()
        self.setProperty("role", "card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        titulo_label = QLabel(titulo)
        titulo_label.setStyleSheet(f"color: {GRAY_DARK}; font-size: 11px; font-weight: 600;")
        valor_label = QLabel(str(valor))
        valor_label.setStyleSheet(f"color: {cor_destaque}; font-size: 26px; font-weight: 700;")
        legenda_label = QLabel(legenda)
        legenda_label.setStyleSheet(f"color: {GRAY_DARK}; font-size: 10px;")
        layout.addWidget(titulo_label)
        layout.addWidget(valor_label)
        layout.addWidget(legenda_label)


class DashboardPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        header = QLabel("Olá! 👋")
        header.setProperty("role", "title")
        subheader = QLabel(data_por_extenso(date.today()))
        subheader.setProperty("role", "subtitle")
        layout.addWidget(header)
        layout.addWidget(subheader)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(14)
        stats = self._carregar_indicadores()
        cards_layout.addWidget(MetricCard("FUNCIONÁRIOS", stats["ativos"], "Ativos"))
        cards_layout.addWidget(MetricCard("EM FÉRIAS", stats["ferias"], "Colaborador(es)", "#F39C12"))
        cards_layout.addWidget(MetricCard("ESCALAS GERADAS", stats["escalas"], "No total", "#27AE60"))
        cards_layout.addWidget(MetricCard(
            "ÍNDICE DE JUSTIÇA", f"{stats['indice']:.0f}" if stats["indice"] is not None else "—",
            "Última escala", "#3498DB"
        ))
        layout.addLayout(cards_layout)
        layout.addStretch()

    def _carregar_indicadores(self):
        with get_connection() as conn:
            ativos = conn.execute("SELECT COUNT(*) FROM funcionarios WHERE situacao = 'Ativo'").fetchone()[0]
            ferias = conn.execute("SELECT COUNT(*) FROM funcionarios WHERE situacao = 'Férias'").fetchone()[0]
            escalas = conn.execute("SELECT COUNT(*) FROM escalas").fetchone()[0]
            ultima = conn.execute(
                "SELECT indice_justica FROM escalas ORDER BY data_inicio DESC LIMIT 1"
            ).fetchone()
        return {
            "ativos": ativos, "ferias": ferias, "escalas": escalas,
            "indice": ultima["indice_justica"] if ultima else None,
        }


class MainWindow(QMainWindow):
    def __init__(self, usuario_logado, on_logout=None):
        super().__init__()
        self.usuario_logado = usuario_logado
        self._on_logout = on_logout
        self.setWindowTitle(APP_NAME)
        self.resize(1360, 820)

        central = QWidget()
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.stack = QStackedWidget()
        self._pages = {}
        self._page_factories = {
            "dashboard": DashboardPage,
            "funcionarios": FuncionariosPage,
            "funcoes": FuncoesPage,
            "horarios": HorariosPage,
            "escalas": EscalasPage,
            "ferias": FeriasPage,
            "historico": HistoricoPage,
            "configuracoes": ConfiguracoesPage,
            "usuarios": UsuariosPage,
        }

        admin = is_admin()
        for key, label, somente_admin in NAV_ITEMS:
            if somente_admin and not admin:
                continue
            page = self._page_factories[key]()
            self.stack.addWidget(page)
            self._pages[key] = page

        sidebar = Sidebar(on_navigate=self._navegar, usuario_logado=usuario_logado, on_sair=self._sair)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(self.stack, stretch=1)
        self.setCentralWidget(central)

    def _navegar(self, key):
        page = self._pages.get(key)
        if page:
            if hasattr(page, "recarregar"):
                page.recarregar()
            self.stack.setCurrentWidget(page)

    def _sair(self):
        self.close()
        if self._on_logout:
            self._on_logout()
