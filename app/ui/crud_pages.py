from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QAbstractItemView
)
from app import repositories as repo
from app.session import is_admin
from app.ui.dialogs import (
    FuncaoDialog, HorarioDialog, FuncionarioDialog, FeriasDialog, UsuarioDialog,
    RedefinirSenhaDialog,
)


def _swatch(cor_hex):
    """Célula de tabela com um chip colorido, usado no lugar de exibir o hex cru."""
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setAlignment(Qt.AlignCenter)
    chip = QLabel()
    chip.setFixedSize(18, 18)
    chip.setStyleSheet(
        f"background-color: {cor_hex}; border-radius: 4px; border: 1px solid #C8CDD5;"
    )
    layout.addWidget(chip)
    return container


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


class BasePage(QWidget):
    """Cabeçalho padrão (título + botão de ação) usado por todas as páginas de CRUD."""

    def __init__(self, titulo, texto_botao=None, on_novo=None):
        super().__init__()
        self.layout_raiz = QVBoxLayout(self)
        self.layout_raiz.setContentsMargins(28, 24, 28, 24)
        self.layout_raiz.setSpacing(14)

        header_layout = QHBoxLayout()
        titulo_label = QLabel(titulo)
        titulo_label.setProperty("role", "title")
        header_layout.addWidget(titulo_label)
        header_layout.addStretch()

        if texto_botao and on_novo:
            novo_btn = QPushButton(texto_botao)
            novo_btn.setProperty("role", "primary")
            novo_btn.setCursor(Qt.PointingHandCursor)
            novo_btn.clicked.connect(on_novo)
            header_layout.addWidget(novo_btn)

        self.layout_raiz.addLayout(header_layout)

    def montar_tabela(self, colunas):
        tabela = QTableWidget(0, len(colunas))
        tabela.setHorizontalHeaderLabels(colunas)
        tabela.verticalHeader().setVisible(False)
        tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.layout_raiz.addWidget(tabela)
        return tabela


# ---------------------------------------------------------------------------
# Funções
# ---------------------------------------------------------------------------
class FuncoesPage(BasePage):
    def __init__(self):
        super().__init__("Funções", "+ Nova função" if is_admin() else None,
                          self._novo if is_admin() else None)
        self.tabela = self.montar_tabela(["Nome", "Cor", "Ações"])
        self.recarregar()

    def recarregar(self):
        funcoes = repo.listar_funcoes()
        self.tabela.setRowCount(len(funcoes))
        for row, f in enumerate(funcoes):
            self.tabela.setItem(row, 0, QTableWidgetItem(f["nome"]))
            self.tabela.setCellWidget(row, 1, _swatch(f["cor_hex"]))

            acoes = QWidget()
            acoes_layout = QHBoxLayout(acoes)
            acoes_layout.setContentsMargins(0, 0, 0, 0)
            if is_admin():
                editar_btn = QPushButton("Editar")
                editar_btn.setProperty("role", "secondary")
                editar_btn.clicked.connect(lambda _, fid=f["id"]: self._editar(fid))
                excluir_btn = QPushButton("Excluir")
                excluir_btn.setProperty("role", "secondary")
                excluir_btn.clicked.connect(lambda _, fid=f["id"], nome=f["nome"]: self._excluir(fid, nome))
                acoes_layout.addWidget(editar_btn)
                acoes_layout.addWidget(excluir_btn)
            self.tabela.setCellWidget(row, 2, acoes)

    def _novo(self):
        dialog = FuncaoDialog(self)
        if dialog.exec():
            dados = dialog.dados()
            if dados["nome"]:
                repo.criar_funcao(dados["nome"], dados["cor_hex"])
                self.recarregar()

    def _editar(self, funcao_id):
        atual = next(f for f in repo.listar_funcoes() if f["id"] == funcao_id)
        dialog = FuncaoDialog(self, atual)
        if dialog.exec():
            dados = dialog.dados()
            repo.atualizar_funcao(funcao_id, dados["nome"], dados["cor_hex"])
            self.recarregar()

    def _excluir(self, funcao_id, nome):
        if QMessageBox.question(self, "Excluir função", f"Excluir '{nome}'?") == QMessageBox.Yes:
            try:
                repo.excluir_funcao(funcao_id)
                self.recarregar()
            except Exception as e:
                QMessageBox.warning(self, "Não foi possível excluir",
                                     "Existem funcionários vinculados a esta função.")


# ---------------------------------------------------------------------------
# Horários
# ---------------------------------------------------------------------------
class HorariosPage(BasePage):
    def __init__(self):
        super().__init__("Horários", "+ Novo horário" if is_admin() else None,
                          self._novo if is_admin() else None)
        self.tabela = self.montar_tabela(
            ["Código", "Entrada", "Saída almoço", "Retorno", "Saída", "Ações"]
        )
        self.recarregar()

    def recarregar(self):
        horarios = repo.listar_horarios()
        self.tabela.setRowCount(len(horarios))
        for row, h in enumerate(horarios):
            for col, campo in enumerate(["codigo", "entrada", "saida_almoco", "retorno_almoco", "saida"]):
                self.tabela.setItem(row, col, QTableWidgetItem(h[campo]))

            acoes = QWidget()
            acoes_layout = QHBoxLayout(acoes)
            acoes_layout.setContentsMargins(0, 0, 0, 0)
            if is_admin():
                editar_btn = QPushButton("Editar")
                editar_btn.setProperty("role", "secondary")
                editar_btn.clicked.connect(lambda _, hid=h["id"]: self._editar(hid))
                excluir_btn = QPushButton("Excluir")
                excluir_btn.setProperty("role", "secondary")
                excluir_btn.clicked.connect(lambda _, hid=h["id"], cod=h["codigo"]: self._excluir(hid, cod))
                acoes_layout.addWidget(editar_btn)
                acoes_layout.addWidget(excluir_btn)
            self.tabela.setCellWidget(row, 5, acoes)

    def _novo(self):
        dialog = HorarioDialog(self)
        if dialog.exec():
            d = dialog.dados()
            if d["codigo"]:
                repo.criar_horario(d["codigo"], d["entrada"], d["saida_almoco"], d["retorno_almoco"], d["saida"])
                self.recarregar()

    def _editar(self, horario_id):
        atual = next(h for h in repo.listar_horarios() if h["id"] == horario_id)
        dialog = HorarioDialog(self, atual)
        if dialog.exec():
            d = dialog.dados()
            repo.atualizar_horario(horario_id, d["codigo"], d["entrada"], d["saida_almoco"],
                                    d["retorno_almoco"], d["saida"])
            self.recarregar()

    def _excluir(self, horario_id, codigo):
        if QMessageBox.question(self, "Excluir horário", f"Excluir '{codigo}'?") == QMessageBox.Yes:
            try:
                repo.excluir_horario(horario_id)
                self.recarregar()
            except Exception:
                QMessageBox.warning(self, "Não foi possível excluir",
                                     "Este horário está em uso em alguma escala.")


# ---------------------------------------------------------------------------
# Funcionários
# ---------------------------------------------------------------------------
class FuncionariosPage(BasePage):
    def __init__(self):
        super().__init__("Funcionários", "+ Novo funcionário" if is_admin() else None,
                          self._novo if is_admin() else None)
        self.tabela = self.montar_tabela(
            ["Nome", "Função", "Situação", "Abre/Fecha", "Rodízio", "Ações"]
        )
        self.recarregar()

    def recarregar(self):
        funcionarios = repo.listar_funcionarios()
        self.tabela.setRowCount(len(funcionarios))
        for row, f in enumerate(funcionarios):
            self.tabela.setItem(row, 0, QTableWidgetItem(f["nome"]))

            self.tabela.setCellWidget(row, 1, _badge_funcao(f["funcao_nome"], f["cor_hex"]))

            self.tabela.setItem(row, 2, QTableWidgetItem(f["situacao"]))
            abre_fecha = []
            if f["pode_abrir"]:
                abre_fecha.append("Abre")
            if f["pode_fechar"]:
                abre_fecha.append("Fecha")
            self.tabela.setItem(row, 3, QTableWidgetItem(", ".join(abre_fecha) or "-"))
            self.tabela.setItem(row, 4, QTableWidgetItem("Sim" if f["participa_rodizio"] else "Não"))

            acoes = QWidget()
            acoes_layout = QHBoxLayout(acoes)
            acoes_layout.setContentsMargins(0, 0, 0, 0)
            if is_admin():
                editar_btn = QPushButton("Editar")
                editar_btn.setProperty("role", "secondary")
                editar_btn.clicked.connect(lambda _, fid=f["id"]: self._editar(fid))
                excluir_btn = QPushButton("Excluir")
                excluir_btn.setProperty("role", "secondary")
                excluir_btn.clicked.connect(lambda _, fid=f["id"], nome=f["nome"]: self._excluir(fid, nome))
                acoes_layout.addWidget(editar_btn)
                acoes_layout.addWidget(excluir_btn)
            self.tabela.setCellWidget(row, 5, acoes)

    def _novo(self):
        funcoes = repo.listar_funcoes()
        if not funcoes:
            QMessageBox.warning(self, "Cadastre uma função primeiro",
                                 "É necessário ter ao menos uma função cadastrada.")
            return
        dialog = FuncionarioDialog(self, funcoes=funcoes, horarios=repo.listar_horarios())
        if dialog.exec():
            d = dialog.dados()
            if d["nome"]:
                repo.criar_funcionario(d)
                self.recarregar()

    def _editar(self, funcionario_id):
        atual = repo.obter_funcionario(funcionario_id)
        dialog = FuncionarioDialog(
            self, atual, funcoes=repo.listar_funcoes(), horarios=repo.listar_horarios(),
            horarios_elegiveis_ids=repo.listar_horarios_elegiveis(funcionario_id),
        )
        if dialog.exec():
            d = dialog.dados()
            repo.atualizar_funcionario(funcionario_id, d)
            self.recarregar()

    def _excluir(self, funcionario_id, nome):
        if QMessageBox.question(self, "Excluir funcionário", f"Excluir '{nome}'?") == QMessageBox.Yes:
            try:
                repo.excluir_funcionario(funcionario_id)
                self.recarregar()
            except Exception:
                QMessageBox.warning(self, "Não foi possível excluir",
                                     "Este funcionário está vinculado a escalas ou férias existentes.")


# ---------------------------------------------------------------------------
# Férias
# ---------------------------------------------------------------------------
class FeriasPage(BasePage):
    def __init__(self):
        super().__init__("Férias", "+ Cadastrar férias", self._novo)
        self.tabela = self.montar_tabela(["Funcionário", "Início", "Fim", "Observação", "Ações"])
        self.recarregar()

    def recarregar(self):
        registros = repo.listar_ferias()
        self.tabela.setRowCount(len(registros))
        for row, r in enumerate(registros):
            self.tabela.setItem(row, 0, QTableWidgetItem(r["funcionario_nome"]))
            self.tabela.setItem(row, 1, QTableWidgetItem(_fmt_data(r["data_inicio"])))
            self.tabela.setItem(row, 2, QTableWidgetItem(_fmt_data(r["data_fim"])))
            self.tabela.setItem(row, 3, QTableWidgetItem(r["observacao"] or "-"))

            excluir_btn = QPushButton("Remover")
            excluir_btn.setProperty("role", "secondary")
            excluir_btn.clicked.connect(lambda _, fid=r["id"]: self._excluir(fid))
            self.tabela.setCellWidget(row, 4, excluir_btn)

    def _novo(self):
        funcionarios = repo.listar_funcionarios()
        if not funcionarios:
            QMessageBox.warning(self, "Cadastre um funcionário primeiro", "")
            return
        dialog = FeriasDialog(self, funcionarios=funcionarios)
        if dialog.exec():
            d = dialog.dados()
            repo.criar_ferias(d["funcionario_id"], d["data_inicio"], d["data_fim"], d["observacao"])
            self.recarregar()

    def _excluir(self, ferias_id):
        if QMessageBox.question(self, "Remover férias", "Remover este período de férias?") == QMessageBox.Yes:
            repo.excluir_ferias(ferias_id)
            self.recarregar()


# ---------------------------------------------------------------------------
# Usuários (somente Administrador)
# ---------------------------------------------------------------------------
class UsuariosPage(BasePage):
    def __init__(self):
        super().__init__("Usuários", "+ Novo usuário", self._novo)
        self.tabela = self.montar_tabela(["Nome", "Usuário", "Perfil", "Status", "Ações"])
        self.recarregar()

    def recarregar(self):
        usuarios = repo.listar_usuarios()
        self.tabela.setRowCount(len(usuarios))
        for row, u in enumerate(usuarios):
            self.tabela.setItem(row, 0, QTableWidgetItem(u["nome"]))
            self.tabela.setItem(row, 1, QTableWidgetItem(u["usuario"]))
            self.tabela.setItem(row, 2, QTableWidgetItem(u["perfil"]))
            self.tabela.setItem(row, 3, QTableWidgetItem("Ativo" if u["ativo"] else "Inativo"))

            acoes = QWidget()
            acoes_layout = QHBoxLayout(acoes)
            acoes_layout.setContentsMargins(0, 0, 0, 0)

            senha_btn = QPushButton("Redefinir senha")
            senha_btn.setProperty("role", "secondary")
            senha_btn.clicked.connect(
                lambda _, uid=u["id"], nome=u["nome"]: self._redefinir_senha(uid, nome)
            )
            acoes_layout.addWidget(senha_btn)

            toggle_btn = QPushButton("Inativar" if u["ativo"] else "Ativar")
            toggle_btn.setProperty("role", "secondary")
            toggle_btn.clicked.connect(
                lambda _, uid=u["id"], ativo=bool(u["ativo"]): self._alternar(uid, not ativo)
            )
            acoes_layout.addWidget(toggle_btn)

            self.tabela.setCellWidget(row, 4, acoes)

    def _redefinir_senha(self, usuario_id, nome):
        dialog = RedefinirSenhaDialog(self, usuario_nome=nome)
        if dialog.exec():
            d = dialog.dados()
            if not d["senha"] or len(d["senha"]) < 6:
                QMessageBox.warning(self, "Senha inválida", "A senha deve ter ao menos 6 caracteres.")
                return
            if d["senha"] != d["confirmar"]:
                QMessageBox.warning(self, "Senhas não conferem", "As senhas informadas são diferentes.")
                return
            repo.redefinir_senha(usuario_id, d["senha"])
            QMessageBox.information(self, "Senha redefinida", f"Senha de '{nome}' atualizada com sucesso.")

    def _novo(self):
        dialog = UsuarioDialog(self)
        if dialog.exec():
            d = dialog.dados()
            if not (d["nome"] and d["usuario"] and d["senha"]):
                QMessageBox.warning(self, "Campos obrigatórios", "Preencha nome, usuário e senha.")
                return
            try:
                repo.criar_usuario(d["nome"], d["usuario"], d["senha"], d["perfil"])
                self.recarregar()
            except Exception:
                QMessageBox.warning(self, "Não foi possível criar", "Esse nome de usuário já existe.")

    def _alternar(self, usuario_id, novo_status):
        repo.alternar_ativo(usuario_id, novo_status)
        self.recarregar()


def _fmt_data(iso_str):
    partes = iso_str.split("-")
    return f"{partes[2]}/{partes[1]}/{partes[0]}" if len(partes) == 3 else iso_str
