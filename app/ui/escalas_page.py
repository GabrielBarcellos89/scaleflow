from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QSpinBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QFileDialog,
    QAbstractItemView, QDialog, QFormLayout, QDialogButtonBox, QScrollArea
)
from PySide6.QtGui import QColor

from app import escala_generator as gen
from app import repositories as repo
from app.session import is_admin
from app.theme import GRAY_DARK, PRIMARY_RED, BLACK
from app.exportacao import exportar_pdf, exportar_excel

COLUNAS = ["Função", "Nome", "Entrada", "Saída", "Entrada", "Saída", "Observação"]


def _badge_funcao(nome, cor_hex):
    """Célula de tabela com o nome da função dentro de um selo colorido,
    mais legível que só tingir a fonte."""
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(6, 4, 6, 4)
    layout.setAlignment(Qt.AlignLeft)
    badge = QLabel(nome)
    badge.setStyleSheet(
        f"background-color: {cor_hex}; color: white; font-weight: 600; "
        "font-size: 11px; border-radius: 8px; padding: 3px 10px;"
    )
    layout.addWidget(badge)
    return container


class EscolherHorarioDialog(QDialog):
    """Usado na alteração manual: escolhe um novo horário (ou folga) pra semana."""

    def __init__(self, parent, horarios, atual_horario_id=None):
        super().__init__(parent)
        self.setWindowTitle("Alterar atribuição")
        layout = QFormLayout(self)

        self.combo = QComboBox()
        self.combo.addItem("Folga / Férias", None)
        for h in horarios:
            self.combo.addItem(
                f"{h['codigo']} ({h['entrada']}-{h['saida']}, "
                f"almoço {h['saida_almoco']}-{h['retorno_almoco']})",
                h["id"],
            )
        if atual_horario_id:
            idx = self.combo.findData(atual_horario_id)
            if idx >= 0:
                self.combo.setCurrentIndex(idx)

        layout.addRow("Novo horário (vale a semana toda)", self.combo)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

    def horario_id_escolhido(self):
        return self.combo.currentData()


class TrocarColegaDialog(QDialog):
    """Troca o horário de dois colaboradores na mesma semana (ex: um pede
    pra trocar de turno com o outro)."""

    def __init__(self, parent, registros):
        super().__init__(parent)
        self.setWindowTitle("Trocar com colega")
        self._registros = registros

        layout = QFormLayout(self)

        self.semana_combo = QComboBox()
        semanas_vistas = []
        for r in registros:
            chave = (r["semana_inicio"], r["semana_fim"])
            if chave not in semanas_vistas:
                semanas_vistas.append(chave)
                self.semana_combo.addItem(_rotulo_semana(*chave), chave)
        self.semana_combo.currentIndexChanged.connect(self._atualizar_funcionarios)

        self.funcionario_a_combo = QComboBox()
        self.funcionario_b_combo = QComboBox()

        layout.addRow("Semana", self.semana_combo)
        layout.addRow("Funcionário", self.funcionario_a_combo)
        layout.addRow("Trocar com", self.funcionario_b_combo)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self._confirmar)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

        self._atualizar_funcionarios()

    def _atualizar_funcionarios(self):
        chave = self.semana_combo.currentData()
        self.funcionario_a_combo.clear()
        self.funcionario_b_combo.clear()
        if chave is None:
            return
        for r in self._registros:
            if (r["semana_inicio"], r["semana_fim"]) == chave:
                rotulo = f"{r['funcionario_nome']} ({r['funcao_nome']})"
                self.funcionario_a_combo.addItem(rotulo, r["id"])
                self.funcionario_b_combo.addItem(rotulo, r["id"])
        if self.funcionario_b_combo.count() > 1:
            self.funcionario_b_combo.setCurrentIndex(1)

    def _confirmar(self):
        if self.funcionario_a_combo.currentData() == self.funcionario_b_combo.currentData():
            QMessageBox.warning(self, "Selecione colaboradores diferentes",
                                 "Escolha dois colaboradores diferentes pra trocar.")
            return
        self.accept()

    def ids_escolhidos(self):
        return self.funcionario_a_combo.currentData(), self.funcionario_b_combo.currentData()


def _rotulo_semana(semana_inicio, semana_fim):
    di, mi = semana_inicio[8:10], semana_inicio[5:7]
    df, mf = semana_fim[8:10], semana_fim[5:7]
    return f"Horários de {di}/{mi} Até {df}/{mf}"


class EscalasPage(QWidget):
    def __init__(self):
        super().__init__()
        self.escala_atual_id = None
        self._registros_atuais = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        titulo = QLabel("Escalas")
        titulo.setProperty("role", "title")
        layout.addWidget(titulo)

        # --- Controles de geração ---
        controles = QHBoxLayout()
        self.semana_combo = QComboBox()
        self._segundas_disponiveis = gen.proximas_segundas()
        hoje_segunda = gen.segunda_da_semana(date.today())
        for seg in self._segundas_disponiveis:
            self.semana_combo.addItem(f"Semana de {seg.strftime('%d/%m/%Y')}", seg)
        idx_hoje = next(
            (i for i, s in enumerate(self._segundas_disponiveis) if s == hoje_segunda), 0
        )
        self.semana_combo.setCurrentIndex(idx_hoje)

        self.semanas_spin = QSpinBox()
        self.semanas_spin.setRange(1, 12)
        self.semanas_spin.setValue(4)

        gerar_btn = QPushButton("Gerar escala")
        gerar_btn.setProperty("role", "primary")
        gerar_btn.setCursor(Qt.PointingHandCursor)
        gerar_btn.clicked.connect(self._gerar)

        carregar_btn = QPushButton("Carregar")
        carregar_btn.setProperty("role", "secondary")
        carregar_btn.clicked.connect(self._carregar)

        pdf_btn = QPushButton("Exportar PDF")
        pdf_btn.setProperty("role", "secondary")
        pdf_btn.clicked.connect(self._exportar_pdf)

        excel_btn = QPushButton("Exportar Excel")
        excel_btn.setProperty("role", "secondary")
        excel_btn.clicked.connect(self._exportar_excel)

        trocar_btn = QPushButton("Trocar com colega")
        trocar_btn.setProperty("role", "secondary")
        trocar_btn.clicked.connect(self._trocar_colega)

        controles.addWidget(QLabel("Semana inicial"))
        controles.addWidget(self.semana_combo)
        controles.addWidget(QLabel("Semanas"))
        controles.addWidget(self.semanas_spin)
        controles.addWidget(gerar_btn)
        controles.addWidget(carregar_btn)
        controles.addWidget(trocar_btn)
        controles.addStretch()
        controles.addWidget(pdf_btn)
        controles.addWidget(excel_btn)
        layout.addLayout(controles)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"color: {GRAY_DARK}; font-size: 11px;")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        self.semanas_container = QWidget()
        self.semanas_layout = QVBoxLayout(self.semanas_container)
        self.semanas_layout.setContentsMargins(0, 0, 0, 0)
        self.semanas_layout.setSpacing(18)
        scroll.setWidget(self.semanas_container)
        layout.addWidget(scroll, stretch=1)

        dica = QLabel("Dica: dê duplo clique numa linha pra alterar manualmente o horário da semana daquele colaborador.")
        dica.setStyleSheet(f"color: {GRAY_DARK}; font-size: 10px;")
        layout.addWidget(dica)

        self._carregar()

    # ------------------------------------------------------------------
    def _data_inicio_selecionada(self):
        return self.semana_combo.currentData()

    def _gerar(self):
        data_inicio = self._data_inicio_selecionada()
        num_semanas = self.semanas_spin.value()

        funcoes_frageis = gen.verificar_funcoes_com_cobertura_frágil()
        if funcoes_frageis:
            aviso = ("As seguintes funções têm apenas 2 colaboradores ativos no rodízio:\n"
                      f"{', '.join(funcoes_frageis)}.\n\n"
                      "Confirme que há cobertura (ex: férias cadastradas corretamente) antes de gerar.")
            if QMessageBox.question(self, "Cobertura com apenas 2 colaboradores",
                                     aviso + "\n\nContinuar mesmo assim?") != QMessageBox.Yes:
                return

        existente = gen.obter_escala(data_inicio)
        sobrescrever = False
        if existente:
            resposta = QMessageBox.question(
                self, "Escala já existe",
                f"Já existe uma escala gerada a partir de {data_inicio.strftime('%d/%m/%Y')}. "
                "Regenerar (substitui a atual)?"
            )
            if resposta != QMessageBox.Yes:
                return
            sobrescrever = True

        try:
            escala_id, avisos = gen.gerar_escala(data_inicio, num_semanas, sobrescrever=sobrescrever)
        except ValueError as e:
            QMessageBox.warning(self, "Não foi possível gerar", str(e))
            return

        self.escala_atual_id = escala_id
        self._popular_semanas()

        if avisos:
            texto = "\n".join(avisos[:15])
            a_mais = f"\n... e mais {len(avisos) - 15} aviso(s)." if len(avisos) > 15 else ""
            self.status_label.setText(f"⚠ {len(avisos)} aviso(s) de cobertura — revise manualmente:\n{texto}{a_mais}")
        else:
            self.status_label.setText("✓ Escala gerada sem pendências de cobertura.")

    def _carregar(self):
        data_inicio = self._data_inicio_selecionada()
        escala = gen.obter_escala(data_inicio)
        if not escala:
            self.escala_atual_id = None
            self._limpar_semanas()
            self.status_label.setText("Nenhuma escala gerada pra essa semana inicial ainda.")
            return
        self.escala_atual_id = escala["id"]
        self._popular_semanas()
        indice = escala["indice_justica"]
        self.status_label.setText(
            f"Escala carregada. Índice de justiça geral: {indice:.1f}/100" if indice is not None else "Escala carregada."
        )

    def _limpar_semanas(self):
        while self.semanas_layout.count():
            item = self.semanas_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _popular_semanas(self):
        self._limpar_semanas()
        registros = gen.obter_grade_escala(self.escala_atual_id)
        self._registros_atuais = registros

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
            tabela.cellDoubleClicked.connect(
                lambda row, col, t=tabela: self._editar_linha(t, row, col)
            )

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

                # guarda o id na coluna 1 (Nome), usada como referência no duplo clique
                tabela.item(row, 1).setData(Qt.UserRole, r["id"])

            self.semanas_layout.addWidget(tabela)

        self.semanas_layout.addStretch()

    def _editar_linha(self, tabela, row, col):
        item = tabela.item(row, 1)
        if item is None:
            return
        escala_funcionario_id = item.data(Qt.UserRole)
        if escala_funcionario_id is None:
            return

        registro_atual = next((r for r in self._registros_atuais if r["id"] == escala_funcionario_id), None)
        horarios = repo.listar_horarios()
        dialog = EscolherHorarioDialog(
            self, horarios,
            atual_horario_id=registro_atual["horario_id"] if registro_atual else None
        )
        if dialog.exec():
            novo_horario_id = dialog.horario_id_escolhido()
            observacao = None if novo_horario_id else "Alterado manualmente"
            gen.alterar_atribuicao_manual(escala_funcionario_id, novo_horario_id, observacao)
            self._popular_semanas()

    def _trocar_colega(self):
        if not self.escala_atual_id or not self._registros_atuais:
            QMessageBox.information(self, "Nada pra trocar", "Gere ou carregue uma escala primeiro.")
            return
        dialog = TrocarColegaDialog(self, self._registros_atuais)
        if dialog.exec():
            id_a, id_b = dialog.ids_escolhidos()
            try:
                gen.trocar_atribuicoes(id_a, id_b)
            except ValueError as e:
                QMessageBox.warning(self, "Não foi possível trocar", str(e))
                return
            self._popular_semanas()
            QMessageBox.information(self, "Troca feita", "Horários trocados com sucesso.")

    def _exportar_pdf(self):
        if not self.escala_atual_id:
            QMessageBox.information(self, "Nada para exportar", "Gere ou carregue uma escala primeiro.")
            return
        escala = gen.obter_escala_por_id(self.escala_atual_id)
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar PDF", f"escala_{escala['data_inicio']}.pdf", "PDF (*.pdf)"
        )
        if caminho:
            exportar_pdf(self.escala_atual_id, caminho)
            repo.registrar_auditoria("Exportar PDF", caminho)
            QMessageBox.information(self, "Exportado", "PDF exportado com sucesso.")

    def _exportar_excel(self):
        if not self.escala_atual_id:
            QMessageBox.information(self, "Nada para exportar", "Gere ou carregue uma escala primeiro.")
            return
        escala = gen.obter_escala_por_id(self.escala_atual_id)
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar Excel", f"escala_{escala['data_inicio']}.xlsx", "Excel (*.xlsx)"
        )
        if caminho:
            exportar_excel(self.escala_atual_id, caminho)
            repo.registrar_auditoria("Exportar Excel", caminho)
            QMessageBox.information(self, "Exportado", "Excel exportado com sucesso.")
