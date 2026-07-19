from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QScrollArea
)
from app import escala_generator as gen
from app.theme import GRAY_DARK, BLACK
from app.ui.escalas_page import _badge_funcao

COLUNAS = ["Função", "Nome", "Entrada", "Saída", "Entrada", "Saída", "Observação"]


def _rotulo_periodo(data_inicio, data_fim):
    di, mi, ai = data_inicio[8:10], data_inicio[5:7], data_inicio[0:4]
    df, mf, af = data_fim[8:10], data_fim[5:7], data_fim[0:4]
    return f"{di}/{mi}/{ai} a {df}/{mf}/{af}"


def _rotulo_semana(semana_inicio, semana_fim):
    di, mi = semana_inicio[8:10], semana_inicio[5:7]
    df, mf = semana_fim[8:10], semana_fim[5:7]
    return f"Horários de {di}/{mi} Até {df}/{mf}"


class HistoricoPage(QWidget):
    """Navega por todas as escalas já geradas e exibe as tabelas semanais de cada uma (somente leitura)."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        titulo = QLabel("Histórico")
        titulo.setProperty("role", "title")
        layout.addWidget(titulo)

        corpo = QHBoxLayout()

        self.lista = QListWidget()
        self.lista.setMaximumWidth(220)
        self.lista.currentItemChanged.connect(self._selecionar)
        corpo.addWidget(self.lista)

        lado_direito = QVBoxLayout()
        self.indice_label = QLabel("")
        self.indice_label.setStyleSheet(f"color: {GRAY_DARK}; font-size: 11px;")
        lado_direito.addWidget(self.indice_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        self.semanas_container = QWidget()
        self.semanas_layout = QVBoxLayout(self.semanas_container)
        self.semanas_layout.setContentsMargins(0, 0, 0, 0)
        self.semanas_layout.setSpacing(18)
        scroll.setWidget(self.semanas_container)
        lado_direito.addWidget(scroll, stretch=1)

        corpo.addLayout(lado_direito, stretch=1)
        layout.addLayout(corpo)

        self._carregar_lista()

    def _carregar_lista(self):
        self.lista.clear()
        escalas = gen.listar_escalas_geradas()
        for e in escalas:
            item = QListWidgetItem(_rotulo_periodo(e["data_inicio"], e["data_fim"]))
            item.setData(Qt.UserRole, e["id"])
            self.lista.addItem(item)
        if escalas:
            self.lista.setCurrentRow(0)
        else:
            self._limpar_semanas()
            self.indice_label.setText("Nenhuma escala gerada ainda.")

    def _selecionar(self, atual, anterior):
        if atual is None:
            return
        escala_id = atual.data(Qt.UserRole)
        self._popular_semanas(escala_id)

    def _limpar_semanas(self):
        while self.semanas_layout.count():
            item = self.semanas_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _popular_semanas(self, escala_id):
        self._limpar_semanas()
        registros = gen.obter_grade_escala(escala_id)
        if not registros:
            self.indice_label.setText("Escala sem registros.")
            return

        por_semana = {}
        for r in registros:
            chave = (r["semana_inicio"], r["semana_fim"])
            por_semana.setdefault(chave, []).append(r)

        for (semana_inicio, semana_fim) in sorted(por_semana.keys()):
            linhas = por_semana[(semana_inicio, semana_fim)]

            cabecalho = QLabel(_rotulo_semana(semana_inicio, semana_fim))
            cabecalho.setStyleSheet(
                f"background-color: {BLACK}; color: white; font-weight: 700; "
                "padding: 8px 10px; border-radius: 4px;"
            )
            self.semanas_layout.addWidget(cabecalho)

            tabela = QTableWidget(len(linhas), len(COLUNAS))
            tabela.setHorizontalHeaderLabels(COLUNAS)
            tabela.verticalHeader().setVisible(False)
            tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
            tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            tabela.setMaximumHeight(36 * (len(linhas) + 1) + 10)

            for row, r in enumerate(linhas):
                tabela.setCellWidget(row, 0, _badge_funcao(r["funcao_nome"], r["cor_hex"]))
                tabela.setItem(row, 1, QTableWidgetItem(r["funcionario_nome"]))

                if r["folga"]:
                    tabela.setSpan(row, 2, 1, 4)
                    ferias_item = QTableWidgetItem("FÉRIAS")
                    ferias_item.setTextAlignment(Qt.AlignCenter)
                    tabela.setItem(row, 2, ferias_item)
                    tabela.setItem(row, 6, QTableWidgetItem(r["observacao"] or ""))
                elif r["entrada"]:
                    for col, valor in enumerate(
                        [r["entrada"], r["saida_almoco"], r["retorno_almoco"], r["saida"]], start=2
                    ):
                        item = QTableWidgetItem(valor)
                        item.setTextAlignment(Qt.AlignCenter)
                        tabela.setItem(row, col, item)
                    tabela.setItem(row, 6, QTableWidgetItem(r["observacao"] or "-"))
                else:
                    for col in range(2, 6):
                        item = QTableWidgetItem("-")
                        item.setTextAlignment(Qt.AlignCenter)
                        tabela.setItem(row, col, item)
                    tabela.setItem(row, 6, QTableWidgetItem(r["observacao"] or "-"))

            self.semanas_layout.addWidget(tabela)

        self.semanas_layout.addStretch()

        escala = next((e for e in gen.listar_escalas_geradas() if e["id"] == escala_id), None)
        if escala and escala["indice_justica"] is not None:
            self.indice_label.setText(f"Índice de justiça geral: {escala['indice_justica']:.1f}/100")
        else:
            self.indice_label.setText("")
