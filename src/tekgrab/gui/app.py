from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from ..branding import APP_NAME, APP_VERSION, ORG_NAME
from .main_window import MainWindow, show_responsibility_notice


def main(argv: list[str] | None = None) -> int:
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    show_responsibility_notice(win, win.settings)
    return app.exec()
