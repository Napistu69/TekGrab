from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .. import paths
from ..branding import APP_NAME, APP_USER_MODEL_ID, APP_VERSION, ORG_NAME
from .theme.manager import install
from .theme.wheel import install_wheel_router


def set_windows_app_id() -> None:
    """Tell Windows this process is TekGrab, so the taskbar shows TekGrab's own icon and groups its windows
    under it instead of under the Python interpreter (matters when run from source)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:  # noqa: BLE001  (cosmetic only)
        pass


def main(argv: list[str] | None = None) -> int:
    set_windows_app_id()
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORG_NAME)
    app.setStyle("Fusion")
    icon = paths.app_icon_path()
    if icon is not None:
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(icon)))
    install(paths.config_dir())          # appearance.json lives next to TekGrab's settings.json
    install_wheel_router()               # wheel scrolls the page under the pointer; inputs only when focused
    from .window import TekGrabWindow
    win = TekGrabWindow()
    win.show()
    win.show_responsibility_notice()
    return app.exec()
