from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QComboBox, QCheckBox,
    QDialogButtonBox, QDateEdit, QLabel, QTimeEdit, QWidget
)
from PySide6.QtCore import QDate, QTime


class FuncaoDialog(QDialog):
    def __init__(self, parent=None, funcao_row=None):
        super().__init__(parent)
        self.setWindowTitle("Função")
        self.funcao_row = funcao_row

        layout = QFormLayout(self)
        self.nome_input = QLineEdit(funcao_row["nome"] if funcao_row else "")
        self.cor_input = QLineEdit(funcao_row["cor_hex"] if funcao_row else "#3498DB")
        layout.addRow("Nome da função", self.nome_input)
        layout.addRow("Cor (hex)", self.cor_input)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

    def dados(self):
        return {"nome": self.nome_input.text().strip(), "cor_hex": self.cor_input.text().strip()}


class HorarioDialog(QDialog):
    def __init__(self, parent=None, horario_row=None):
        super().__init__(parent)
        self.setWindowTitle("Horário")
        self.horario_row = horario_row

        layout = QFormLayout(self)
        self.codigo_input = QLineEdit(horario_row["codigo"] if horario_row else "")

        def time_edit(valor_padrao):
            te = QTimeEdit()
            te.setDisplayFormat("HH:mm")
            h, m = map(int, valor_padrao.split(":"))
            te.setTime(QTime(h, m))
            return te

        self.entrada_input = time_edit(horario_row["entrada"] if horario_row else "07:30")
        self.saida_almoco_input = time_edit(horario_row["saida_almoco"] if horario_row else "11:00")
        self.retorno_input = time_edit(horario_row["retorno_almoco"] if horario_row else "13:00")
        self.saida_input = time_edit(horario_row["saida"] if horario_row else "17:30")

        layout.addRow("Código", self.codigo_input)
        layout.addRow("Entrada", self.entrada_input)
        layout.addRow("Saída almoço", self.saida_almoco_input)
        layout.addRow("Retorno almoço", self.retorno_input)
        layout.addRow("Saída", self.saida_input)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

    def dados(self):
        return {
            "codigo": self.codigo_input.text().strip(),
            "entrada": self.entrada_input.time().toString("HH:mm"),
            "saida_almoco": self.saida_almoco_input.time().toString("HH:mm"),
            "retorno_almoco": self.retorno_input.time().toString("HH:mm"),
            "saida": self.saida_input.time().toString("HH:mm"),
        }


class FuncionarioDialog(QDialog):
    def __init__(self, parent=None, funcionario_row=None, funcoes=None, horarios=None,
                 horarios_elegiveis_ids=None):
        super().__init__(parent)
        self.setWindowTitle("Funcionário")
        self.funcionario_row = funcionario_row
        funcoes = funcoes or []
        horarios = horarios or []
        horarios_elegiveis_ids = set(horarios_elegiveis_ids or [])
        self._horarios = horarios
        self._tecnico_servico_funcao_id = next(
            (f["id"] for f in funcoes if f["nome"] == "Técnico de Serviços"), None
        )

        layout = QFormLayout(self)
        self.nome_input = QLineEdit(funcionario_row["nome"] if funcionario_row else "")
        self.matricula_input = QLineEdit(
            funcionario_row["matricula"] if funcionario_row and funcionario_row["matricula"] else ""
        )

        self.funcao_combo = QComboBox()
        for f in funcoes:
            self.funcao_combo.addItem(f["nome"], f["id"])
        if funcionario_row:
            idx = self.funcao_combo.findData(funcionario_row["funcao_id"])
            if idx >= 0:
                self.funcao_combo.setCurrentIndex(idx)

        self.admissao_input = QDateEdit()
        self.admissao_input.setCalendarPopup(True)
        self.admissao_input.setDisplayFormat("dd/MM/yyyy")
        if funcionario_row and funcionario_row["data_admissao"]:
            self.admissao_input.setDate(QDate.fromString(funcionario_row["data_admissao"], "yyyy-MM-dd"))
        else:
            self.admissao_input.setDate(QDate.currentDate())

        self.situacao_combo = QComboBox()
        self.situacao_combo.addItems(["Ativo", "Férias", "Afastado"])
        if funcionario_row:
            self.situacao_combo.setCurrentText(funcionario_row["situacao"])

        self.rodizio_check = QCheckBox("Participa do rodízio")
        self.rodizio_check.setChecked(
            bool(funcionario_row["participa_rodizio"]) if funcionario_row else True
        )

        # Só relevante quando NÃO participa do rodízio: horário fixo do
        # colaborador, que não passa pelo motor de rodízio.
        self.horario_preferencial_combo = QComboBox()
        self.horario_preferencial_combo.addItem("— nenhum —", None)
        for h in horarios:
            self.horario_preferencial_combo.addItem(
                f"{h['codigo']} ({h['entrada']}-{h['saida']}, almoço {h['saida_almoco']}-{h['retorno_almoco']})",
                h["id"],
            )
        if funcionario_row and funcionario_row["horario_preferencial_id"]:
            idx = self.horario_preferencial_combo.findData(funcionario_row["horario_preferencial_id"])
            if idx >= 0:
                self.horario_preferencial_combo.setCurrentIndex(idx)
        self._horario_preferencial_label = QLabel("Horário principal (fixo)")

        # Só relevante quando PARTICIPA do rodízio e não é Técnico de
        # Serviços (que tem cota fixa própria): quais horários concorre.
        # Vazio = sem restrição, concorre a todos.
        self._elegiveis_label = QLabel("Horários que concorre no rodízio")
        self._elegiveis_container = QWidget()
        elegiveis_layout = QVBoxLayout(self._elegiveis_container)
        elegiveis_layout.setContentsMargins(0, 0, 0, 0)
        self.horario_elegivel_checks = []
        for h in horarios:
            check = QCheckBox(
                f"{h['codigo']} ({h['entrada']}-{h['saida']}, almoço {h['saida_almoco']}-{h['retorno_almoco']})"
            )
            check.setChecked(h["id"] in horarios_elegiveis_ids)
            check.setProperty("horario_id", h["id"])
            elegiveis_layout.addWidget(check)
            self.horario_elegivel_checks.append(check)
        dica = QLabel("Deixe tudo desmarcado pra concorrer a todos os horários.")
        dica.setStyleSheet("color: #888; font-size: 11px;")
        elegiveis_layout.addWidget(dica)

        self.rodizio_check.toggled.connect(self._atualizar_visibilidade_campos_horario)
        self.funcao_combo.currentIndexChanged.connect(self._atualizar_visibilidade_campos_horario)

        self.abrir_check = QCheckBox("Pode abrir a loja")
        self.abrir_check.setChecked(bool(funcionario_row["pode_abrir"]) if funcionario_row else False)
        self.fechar_check = QCheckBox("Pode fechar a loja")
        self.fechar_check.setChecked(bool(funcionario_row["pode_fechar"]) if funcionario_row else False)

        self.obs_input = QLineEdit(
            funcionario_row["observacoes"] if funcionario_row and funcionario_row["observacoes"] else ""
        )

        layout.addRow("Nome", self.nome_input)
        layout.addRow("Matrícula (opcional)", self.matricula_input)
        layout.addRow("Função", self.funcao_combo)
        layout.addRow("Data de admissão", self.admissao_input)
        layout.addRow("Situação", self.situacao_combo)
        layout.addRow(self.rodizio_check)
        layout.addRow(self._horario_preferencial_label, self.horario_preferencial_combo)
        layout.addRow(self._elegiveis_label, self._elegiveis_container)
        layout.addRow(self.abrir_check)
        layout.addRow(self.fechar_check)
        layout.addRow("Observações", self.obs_input)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

        self._atualizar_visibilidade_campos_horario()

    def _atualizar_visibilidade_campos_horario(self, *_args):
        participa = self.rodizio_check.isChecked()
        # Só faz sentido escolher um horário fixo quando o colaborador NÃO
        # participa do rodízio — senão o horário é decidido automaticamente.
        self._horario_preferencial_label.setVisible(not participa)
        self.horario_preferencial_combo.setVisible(not participa)

        # A restrição de horários elegíveis só faz sentido pra quem participa
        # do rodízio genérico — Técnico de Serviços tem cota própria (H01/
        # H03/H04/H05) e não usa isso.
        eh_tecnico_servico = self.funcao_combo.currentData() == self._tecnico_servico_funcao_id
        mostrar_elegiveis = participa and not eh_tecnico_servico
        self._elegiveis_label.setVisible(mostrar_elegiveis)
        self._elegiveis_container.setVisible(mostrar_elegiveis)

    def dados(self):
        return {
            "nome": self.nome_input.text().strip(),
            "matricula": self.matricula_input.text().strip() or None,
            "funcao_id": self.funcao_combo.currentData(),
            "data_admissao": self.admissao_input.date().toString("yyyy-MM-dd"),
            "situacao": self.situacao_combo.currentText(),
            "participa_rodizio": self.rodizio_check.isChecked(),
            "horario_preferencial_id": (
                None if self.rodizio_check.isChecked() else self.horario_preferencial_combo.currentData()
            ),
            "horarios_elegiveis": [
                c.property("horario_id") for c in self.horario_elegivel_checks if c.isChecked()
            ],
            "pode_abrir": self.abrir_check.isChecked(),
            "pode_fechar": self.fechar_check.isChecked(),
            "observacoes": self.obs_input.text().strip() or None,
        }


class FeriasDialog(QDialog):
    def __init__(self, parent=None, funcionarios=None):
        super().__init__(parent)
        self.setWindowTitle("Cadastrar férias")
        funcionarios = funcionarios or []

        layout = QFormLayout(self)
        self.funcionario_combo = QComboBox()
        for f in funcionarios:
            self.funcionario_combo.addItem(f["nome"], f["id"])

        self.inicio_input = QDateEdit()
        self.inicio_input.setCalendarPopup(True)
        self.inicio_input.setDisplayFormat("dd/MM/yyyy")
        self.inicio_input.setDate(QDate.currentDate())

        self.fim_input = QDateEdit()
        self.fim_input.setCalendarPopup(True)
        self.fim_input.setDisplayFormat("dd/MM/yyyy")
        self.fim_input.setDate(QDate.currentDate().addDays(30))

        self.obs_input = QLineEdit()
        self.obs_input.setPlaceholderText("Ex: Férias — cobertura por Fulano")

        layout.addRow("Funcionário", self.funcionario_combo)
        layout.addRow("Início", self.inicio_input)
        layout.addRow("Fim", self.fim_input)
        layout.addRow("Observação", self.obs_input)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

    def dados(self):
        return {
            "funcionario_id": self.funcionario_combo.currentData(),
            "data_inicio": self.inicio_input.date().toString("yyyy-MM-dd"),
            "data_fim": self.fim_input.date().toString("yyyy-MM-dd"),
            "observacao": self.obs_input.text().strip() or None,
        }


class UsuarioDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Novo usuário")

        layout = QFormLayout(self)
        self.nome_input = QLineEdit()
        self.usuario_input = QLineEdit()
        self.senha_input = QLineEdit()
        self.senha_input.setEchoMode(QLineEdit.Password)
        self.perfil_combo = QComboBox()
        self.perfil_combo.addItems(["Administrador", "Operador"])

        layout.addRow("Nome", self.nome_input)
        layout.addRow("Usuário (login)", self.usuario_input)
        layout.addRow("Senha", self.senha_input)
        layout.addRow("Perfil", self.perfil_combo)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

    def dados(self):
        return {
            "nome": self.nome_input.text().strip(),
            "usuario": self.usuario_input.text().strip(),
            "senha": self.senha_input.text(),
            "perfil": self.perfil_combo.currentText(),
        }


class RedefinirSenhaDialog(QDialog):
    def __init__(self, parent=None, usuario_nome=""):
        super().__init__(parent)
        self.setWindowTitle(f"Redefinir senha — {usuario_nome}")

        layout = QFormLayout(self)
        self.senha_input = QLineEdit()
        self.senha_input.setEchoMode(QLineEdit.Password)
        self.confirmar_input = QLineEdit()
        self.confirmar_input.setEchoMode(QLineEdit.Password)

        layout.addRow("Nova senha", self.senha_input)
        layout.addRow("Confirmar senha", self.confirmar_input)

        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        layout.addRow(botoes)

    def dados(self):
        return {"senha": self.senha_input.text(), "confirmar": self.confirmar_input.text()}
