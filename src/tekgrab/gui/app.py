from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .. import paths
from ..branding import APP_NAME, APP_VERSION, ORG_NAME
from .theme.manager import install


def main(argv: list[str] | None = None) -> int:
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    install(paths.config_dir())          # appearance.json lives next to TekGrab's settings.json
    from .window import TekGrabWindow
    win = TekGrabWindow()
    win.show()
    win.show_responsibility_notice()
    return app.exec()
