"""Render real screenshots of TekGrab's window (offscreen, no sample data): empty state and Settings.

    QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=1.5 python scripts/render_shots.py --out docs
The 'finished download' shot comes from the end-to-end test:
    TEKGRAB_SHOT_DONE=docs/screenshot-download-done.png pytest tests/test_gui_e2e.py -k real_local"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs"))
    ap.add_argument("--size", default="1600x1000")
    a = ap.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    cfg = Path(tempfile.mkdtemp(prefix="tekgrab-shots-"))
    os.environ["TEKGRAB_CONFIG_DIR"] = str(cfg)            # fresh first-run settings, nothing personal
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from tekgrab.gui.theme.manager import install
    from tekgrab.gui.window import TekGrabWindow
    from tekgrab.settings import Settings
    install(cfg)
    s = Settings()
    s.output_dir = str(Path.home() / "Downloads" / "TekGrab")
    w, h = (int(x) for x in a.size.split("x"))
    win = TekGrabWindow(s, startup_checks=False)
    win.resize(w, h)
    win.show()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    def snap(name):
        end = time.monotonic() + 0.6
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.02)
        win.ensure_backdrop()
        app.processEvents()
        path = out / name
        assert win.grab().save(str(path)), path
        print(path)

    snap("screenshot.png")
    win.open_settings("general")
    snap("screenshot-settings.png")
    win.settings_panel.show_section("appearance")
    snap("screenshot-appearance.png")
    win.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
