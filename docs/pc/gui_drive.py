"""Drives the real TekGrab window on this PC (real Windows platform, real internet) and screenshots it.
Reads source from the repo checkout; writes only under the TekGrab test folders."""
import os, sys, time, json
from pathlib import Path

ROOT = Path(os.environ["USERPROFILE"]) / "TekTribeTools" / "TekGrab"
CFG = ROOT / "test-config-gui"
OUT = ROOT / "test-downloads" / "gui"
SHOTS = ROOT / "pc-shots"
os.environ["TEKGRAB_CONFIG_DIR"] = str(CFG)
sys.path.insert(0, str(ROOT / "src" / "src"))
URL = "https://www.youtube.com/watch?v=SkVqJ1SGeL0"
report = {}

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QGuiApplication, QColor
app = QApplication([])
app.setStyle("Fusion")
from tekgrab import paths
from tekgrab.gui.theme.manager import install
from tekgrab.gui.window import TekGrabWindow
from tekgrab.settings import Settings
install(paths.config_dir())
s = Settings(); s.output_dir = str(OUT); s.responsibility_notice_seen = True
win = TekGrabWindow(s, startup_checks=False)
win.open_path = lambda p: None

def pump(secs=0.5, until=None):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        if until and until():
            return True
        time.sleep(0.02)
    return bool(until and until())

def shot(name):
    pump(0.8)
    win.ensure_backdrop(); pump(0.3)
    win.raise_(); win.activateWindow(); pump(0.4)
    screen = win.screen()
    g = win.frameGeometry()
    pm = screen.grabWindow(0, g.x() - screen.geometry().x(), g.y() - screen.geometry().y(), g.width(), g.height())  # real desktop pixels
    img = pm.toImage()
    lit = sum(1 for x in range(0, img.width(), 97) for y in range(0, img.height(), 89) if QColor(img.pixel(x, y)).value() > 12)
    kind = "screen"
    if lit < 20:                                        # desktop capture came back black: fall back to Qt's own render
        pm = win.grab(); kind = "render"
    path = SHOTS / name
    pm.save(str(path))
    report.setdefault("shots", {})[name] = f"{pm.width()}x{pm.height()} ({kind})"
    print("shot", path, pm.width(), pm.height(), kind, flush=True)

win.showMaximized(); pump(1.5)
report["screen"] = f"{win.screen().size().width()}x{win.screen().size().height()} logical, dpr {win.devicePixelRatioF()}"
report["window"] = f"{win.width()}x{win.height()} logical"
shot("pc-01-empty.png")

# real download through the UI (MP4 1080p)
page = win.download_page
page.url.edit.setText(URL); page.url.go.click()
ok = pump(90, lambda: win.probe is not None or bool(win.probe_error))
report["probe"] = {"title": win.probe.title if win.probe else None, "error": win.probe_error, "heights": win.probe.heights if win.probe else None,
                   "plan": page.plan.text(), "thumbnail_loaded": bool(win.thumb_pixmap(URL)) or bool(win._thumbs)}
pump(3)
shot("pc-02-fetched.png")
page.add_btn.click()
ok = pump(300, lambda: win.queue.jobs() and win.queue.jobs()[0].state in ("Done", "Failed", "Not supported"))
job = win.queue.jobs()[0]
report["gui_download"] = {"state": job.state, "message": job.message, "output": str(job.output) if job.output else None,
                          "size": job.output.stat().st_size if job.output and job.output.exists() else 0}
pump(2)
win.navigate("download"); shot("pc-03-after-download.png")
win.navigate("history"); shot("pc-04-history.png")
win.navigate("download")

# update checks, only when asked; installs nothing
win.check_ytdlp_update(); pump(60, lambda: not win.ytdlp_busy)
report["ytdlp_check"] = win.ytdlp_status
win.hide_toast()
win.check_app_update(manual=True); pump(30, lambda: not win.app_update_busy)
report["tekgrab_check"] = win.app_update_status

# settings > appearance with a custom colour (through the real colour row, with the picker replaced by a fixed answer)
win.open_settings("appearance"); pump(0.5)
panel = win.settings_panel
panel.pick_colour = lambda initial, title, parent=None: "#E5573B"
panel.colour_rows["accent"].pick(); pump(1.5)
panel = win.settings_panel
win.open_settings("appearance"); pump(1.0)
report["custom_accent_saved"] = json.loads((CFG / "appearance.json").read_text())["custom_accent"]
shot("pc-05-settings-appearance-custom-colour.png")
win.settings_panel.show_section("general"); shot("pc-06-settings-general.png")
(ROOT / "pc-checks" / "gui-run-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
win.queue.wait_idle(10)
os._exit(0)

