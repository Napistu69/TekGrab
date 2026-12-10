"""Render offscreen screenshots of the glass mock-up.

    QT_QPA_PLATFORM=offscreen python scripts/render_theme_shots.py --scale 1   --size 1920x1080 --out shots
    QT_QPA_PLATFORM=offscreen python scripts/render_theme_shots.py --scale 1.5 --size 3840x2160 --out shots

--size is the real pixel size; the window is laid out at size/scale (so 3840x2160 at 150% is a 2560x1440 layout).
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--size", default="1920x1080")
ap.add_argument("--out", default="shots")
ap.add_argument("--themes", default="tektribe,emerald,forest,void,contrast,teal,charcoal")
ap.add_argument("--pages", default="download,settings,about,queue,history")
ap.add_argument("--font", default="10")
ap.add_argument("--no-bg", action="store_true")
ap.add_argument("--suffix", default="")
ap.add_argument("--custom", default="", help="e.g. accent=#E5573B,bg=#120807,action=#F2B544,text=#FFF1E0")
ns = ap.parse_args()

os.environ["QT_SCALE_FACTOR"] = str(ns.scale)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["TEKGRAB_CONFIG_DIR"] = tempfile.mkdtemp(prefix="tekgrab-shots-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
app.setStyle("Fusion")

from tekgrab.gui.glass.window import GlassWindow  # noqa: E402
from tekgrab.gui.theme import Appearance, manager  # noqa: E402


def pump(sec=0.25):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


W, H = (int(v) for v in ns.size.lower().split("x"))
out = Path(ns.out)
out.mkdir(parents=True, exist_ok=True)
tag = "1x" if ns.scale == 1 else f"{int(ns.scale * 100)}pct"
win = None
for theme in ns.themes.split(","):
    custom = {f"custom_{k}": v for k, v in (kv.split("=") for kv in ns.custom.split(",") if kv)}
    manager().appearance = Appearance(theme=theme, font_size=int(ns.font), background=not ns.no_bg, **custom)
    manager().apply()
    if win is not None:
        win.close()
    win = GlassWindow()
    win.resize(round(W / ns.scale), round(H / ns.scale))
    win.showMaximized() if False else win.show()
    pump()
    win.ensure_backdrop()
    for page in ns.pages.split(","):
        if page == "settings":
            win.navigate("download")
            win.open_settings("appearance")
        else:
            win._settings_open = False
            win.settings_panel.hide()
            win.navigate(page)
        pump(0.2)
        pm = win.grab()
        path = out / f"{theme}_{tag}_{page}{ns.suffix}.png"
        pm.save(str(path))
        print(path, pm.width(), pm.height(), f"dpr={pm.devicePixelRatio()}")
