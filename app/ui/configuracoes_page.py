from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView
)

from app import repositories as repo
from app.config import JORNADA_MAXIMA_HORAS, INTERVALO_OBRIGATORIO_HORAS, LOJA_ABERTURA, LOJA_FECHAMENTO
from app.theme import GRAY_DARK


class ConfiguracoesPage(QWidget):
    """Somente Administrador. Mostra as regras vigentes e o log de auditoria."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        titulo = QLabel("Configurações")
        titulo.setProperty("role", "title")
        layout.addWidget(titulo)

        regras_frame = QFrame()
        regras_frame.setProperty("role", "card")
        regras_layout = QVBoxLayout(regras_frame)
        regras_layout.setContentsMargins(16, 14, 16, 14)

        regras_titulo = QLabel("REGRAS VIGENTES")
        regras_titulo.setStyleSheet(f"color: {GRAY_DARK}; font-size: 11px; font-weight: 700;")
        regras_layout.addWidget(regras_titulo)

        regras_texto = QLabel(
            f"Jornada máxima: {JORNADA_MAXIMA_HORAS}h   •   "
            f"Intervalo obrigatório: {INTERVALO_OBRIGATORIO_HORAS}h   •   "
            f"Loja: {LOJA_ABERTURA} às {LOJA_FECHAMENTO}"
        )
        regras_texto.setStyleSheet("font-size: 12px;")
        regras_layout.addWidget(regras_texto)

        nota = QLabel(
            "Ajuste destes valores requer editar app/config.py nesta versão. "
            "Tela de edição via interface está no roadmap."
        )
        nota.setStyleSheet(f"color: {GRAY_DARK}; font-size: 10px;")
        nota.setWordWrap(True)
        regras_layout.addWidget(nota)

        layout.addWidget(regras_frame)

        log_titulo = QLabel("LOG DE AUDITORIA (últimos 200 eventos)")
        log_titulo.setStyleSheet(f"color: {GRAY_DARK}; font-size: 11px; font-weight: 700;")
        layout.addWidget(log_titulo)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Data/Hora", "Usuário", "Ação", "Detalhes"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        layout.addWidget(self.tabela)

        self._carregar_log()

    def _carregar_log(self):
        eventos = repo.listar_auditoria()
        self.tabela.setRowCount(len(eventos))
        for row, e in enumerate(eventos):
            self.tabela.setItem(row, 0, QTableWidgetItem(e["data_hora"].replace("T", " ")))
            self.tabela.setItem(row, 1, QTableWidgetItem(e["usuario_nome"] or "—"))
            self.tabela.setItem(row, 2, QTableWidgetItem(e["acao"]))
            self.tabela.setItem(row, 3, QTableWidgetItem(e["detalhes"] or ""))
