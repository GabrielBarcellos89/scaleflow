import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from app.database import init_db
from app.theme import build_stylesheet, apply_dark_titlebar
from app.session import set_current_user
from app.ui.login_window import LoginWindow
from app.ui.main_window import MainWindow


def main():
    init_db()

    app = QApplication(sys.argv)
    app.setStyleSheet(build_stylesheet())

    # Mantém referência viva pra evitar garbage collection das janelas
    windows = {}

    def abrir_login():
        windows["login"] = LoginWindow()
        windows["login"].login_sucesso.connect(abrir_dashboard)
        windows["login"].show()
        QTimer.singleShot(50, lambda: apply_dark_titlebar(windows["login"]))

    def abrir_dashboard(usuario_row):
        set_current_user(usuario_row)
        windows["login"].close()
        windows["main"] = MainWindow(usuario_row, on_logout=abrir_login)
        windows["main"].show()
        QTimer.singleShot(50, lambda: apply_dark_titlebar(windows["main"]))

    abrir_login()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
