from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QSpacerItem, QSizePolicy
)

from app.config import (
    APP_NAME, APP_SLOGAN_LINHA1, APP_SLOGAN_LINHA2, RESOURCES_DIR,
    DESENVOLVEDOR_NOME, DESENVOLVEDOR_ORG, DESENVOLVEDOR_URL,
)
from app.database import autenticar


class LoginWindow(QWidget):
    """Tela de autenticação. Emite login_sucesso(usuario_row) ao validar."""

    login_sucesso = Signal(object)

    def __init__(self):
        super().__init__()
        self.setObjectName("LoginRoot")
        self.setWindowTitle(f"{APP_NAME} — Login")
        self.resize(460, 640)
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("LoginCard")
        card.setFixedWidth(380)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(36, 40, 36, 32)
        card_layout.setSpacing(14)

        # Logo (marca + wordmark em uma única imagem, com fundo transparente)
        logo_pixmap = QPixmap(str(RESOURCES_DIR / "logo_scaleflow.png"))
        logo_label = QLabel()
        logo_label.setPixmap(
            logo_pixmap.scaledToWidth(290, Qt.SmoothTransformation)
        )
        logo_label.setAlignment(Qt.AlignCenter)

        subtitle = QLabel(f"{APP_SLOGAN_LINHA1.upper()}\n{APP_SLOGAN_LINHA2.upper()}")
        subtitle.setStyleSheet("color: #C8CDD5; font-size: 10px; letter-spacing: 1px;")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setWordWrap(True)

        self.usuario_input = QLineEdit()
        self.usuario_input.setPlaceholderText("Usuário")

        self.senha_input = QLineEdit()
        self.senha_input.setPlaceholderText("Senha")
        self.senha_input.setEchoMode(QLineEdit.Password)
        self.senha_input.returnPressed.connect(self._tentar_login)

        entrar_btn = QPushButton("Entrar")
        entrar_btn.setProperty("role", "primary")
        entrar_btn.setCursor(Qt.PointingHandCursor)
        entrar_btn.clicked.connect(self._tentar_login)

        self.erro_label = QLabel("")
        self.erro_label.setStyleSheet(f"color: #FF6B6B; font-size: 11px;")
        self.erro_label.setAlignment(Qt.AlignCenter)
        self.erro_label.setVisible(False)

        esqueceu_label = QLabel("Esqueceu sua senha?")
        esqueceu_label.setStyleSheet("color: #C8CDD5; font-size: 11px;")
        esqueceu_label.setAlignment(Qt.AlignCenter)

        credito_label = QLabel(
            f'Desenvolvido por {DESENVOLVEDOR_NOME} — {DESENVOLVEDOR_ORG}<br>'
            f'<a href="{DESENVOLVEDOR_URL}" style="color:#525B66;">{DESENVOLVEDOR_URL}</a>'
        )
        credito_label.setStyleSheet("color: #525B66; font-size: 9px;")
        credito_label.setAlignment(Qt.AlignCenter)
        credito_label.setOpenExternalLinks(True)
        credito_label.setWordWrap(True)

        card_layout.addWidget(logo_label)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(18)
        card_layout.addWidget(self.usuario_input)
        card_layout.addWidget(self.senha_input)
        card_layout.addWidget(self.erro_label)
        card_layout.addWidget(entrar_btn)
        card_layout.addWidget(esqueceu_label)
        card_layout.addSpacing(10)
        card_layout.addWidget(credito_label)

        outer.addWidget(card)

    def _tentar_login(self):
        usuario = self.usuario_input.text().strip()
        senha = self.senha_input.text()

        if not usuario or not senha:
            self._mostrar_erro("Informe usuário e senha.")
            return

        row = autenticar(usuario, senha)
        if row is None:
            self._mostrar_erro("Usuário ou senha inválidos.")
            return

        self.login_sucesso.emit(row)

    def _mostrar_erro(self, texto):
        self.erro_label.setText(texto)
        self.erro_label.setVisible(True)
