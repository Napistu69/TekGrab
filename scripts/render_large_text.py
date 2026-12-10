"""Render Settings > Appearance at large text and large UI scale (offscreen), to check nothing is cut off.

    QT_QPA_PLATFORM=offscreen python scripts/render_large_text.py docs/screenshot-settings-large-text.png"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "screenshot-settings-large-text.png")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    cfg = Path(tempfile.mkdtemp(prefix="tekgrab-large-"))
    os.environ["TEKGRAB_CONFIG_DIR"] = str(cfg)
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from tekgrab.gui.theme import Appearance, ThemeManager, set_manager
    from tekgrab.gui.theme.wheel import install_wheel_router
    from tekgrab.gui.window import TekGrabWindow
    from tekgrab.settings import Settings
    set_manager(ThemeManager(Appearance(font_size=20, ui_scale=200), cfg / "appearance.json"))
    s = Settings()
    s.output_dir = str(Path.home() / "Downloads" / "TekGrab")
    win = TekGrabWindow(s, startup_checks=False)
    win.resize(2560, 1400)
    win.show()
    install_wheel_router()
    win.open_settings("appearance")
    end = time.monotonic() + 1.0
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)
    win.ensure_backdrop()
    app.processEvents()
    out.parent.mkdir(parents=True, exist_ok=True)
    assert win.grab().save(str(out)), out
    print(out)
    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
