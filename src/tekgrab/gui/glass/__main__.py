"""Run the mock-up:  python -m tekgrab.gui.glass [--theme charcoal|teal]"""
from __future__ import annotations

import argparse
import sys

from PySide6.QtWidgets import QApplication

from ...branding import APP_NAME, APP_VERSION, ORG_NAME
from ..theme import manager
from ..theme.palette import THEMES
from .window import GlassWindow


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", choices=list(THEMES), default=None)
    ns, rest = ap.parse_known_args(argv)
    app = QApplication.instance() or QApplication([sys.argv[0], *rest])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    if ns.theme:
        manager().appearance.theme = ns.theme
    win = GlassWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
