"""Headless GUI smoke test (QT_QPA_PLATFORM=offscreen). Set TEKGRAB_SCREENSHOT=path to save a render."""
import os
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from fixtures import yt_formats  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tekgrab import engine  # noqa: E402
from tekgrab.jobqueue import JobQueue  # noqa: E402
from tekgrab.settings import Settings  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _pump(app, secs=0.3):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def test_window_flow(app, tmp_path):
    from tekgrab.gui.main_window import MainWindow
    s = Settings()
    s.output_dir = str(tmp_path / "out")
    win = MainWindow(s)
    win.queue = JobQueue(lambda: win.settings, win.bridge,
                         downloader=lambda url, spec, st, prog, cancel, pl: (prog(engine.Progress("downloading", 0.4, 2.5e6, 12)), Path(st.output_dir) / "x.mp4")[1])
    win.show()
    _pump(app)

    info = {"title": "Caminandes 3: Llamigos", "formats": yt_formats(), "duration": 150, "uploader": "Blender"}
    win._probe_done(engine.ProbeResult("video", info["title"], "https://example.org/v", info=info,
                                       heights=[2160, 1080, 720, 360], duration=150, uploader="Blender"), smart=False)
    assert "Remux into MP4" in win.plan_lbl.text() or "MP4" in win.plan_lbl.text()
    win.rb_audio.setChecked(True)
    win.audio_fmt.setCurrentIndex(win.audio_fmt.findData("mp3"))
    assert "Re-encode audio to MP3" in win.plan_lbl.text()
    win.rb_video.setChecked(True)
    win.on_add()
    _pump(app, 0.5)
    assert win.table.rowCount() == 1
    assert Settings.load().last.mode == "video"

    pl = engine.ProbeResult("playlist", "Blender shorts", "https://example.org/pl",
                            entries=[engine.ProbeEntry(f"https://example.org/v{i}", f"Short film {i}") for i in range(4)])
    win._probe_done(pl, smart=False)
    assert win.entries.count() == 4 and win.entries.isVisibleTo(win)
    win.entries.item(3).setCheckState(Qt.Unchecked)
    win.on_add()
    _pump(app, 0.5)
    assert win.table.rowCount() == 4
    win.close()


def test_screenshot(app, tmp_path):
    target = os.environ.get("TEKGRAB_SCREENSHOT")
    if not target:
        pytest.skip("set TEKGRAB_SCREENSHOT to render")
    from tekgrab.gui.main_window import MainWindow
    import threading
    s = Settings()
    s.output_dir = str(Path.home() / "Downloads" / "TekGrab")
    win = MainWindow(s)
    gates = {}

    def fake(url, spec, st, prog, cancel, pl):
        n = int(url.rsplit("v", 1)[-1])
        frac = [1.0, 0.62, 0.35, 0.0][n % 4]
        prog(engine.Progress("converting" if n == 2 else "downloading", frac, 4.2e6 if n else None, 37 if n else None))
        if n == 0:
            return Path(st.output_dir) / "done.mp4"
        gates.setdefault(n, threading.Event()).wait(30)
        return Path(st.output_dir) / "x"
    win.queue = JobQueue(lambda: win.settings, win.bridge, downloader=fake)
    win.settings.concurrency = 3
    win.resize(1100, 760)
    win.show()
    win.url.setText("https://video.blender.org/w/5ruRYckTcQMTMQvyqMnVsr")
    info = {"title": "Caminandes 3: Llamigos - Funny 3D Animated Short", "formats": yt_formats(), "duration": 150}
    win._probe_done(engine.ProbeResult("video", info["title"], win.url.text(), info=info, heights=[2160, 1440, 1080, 720, 480, 360],
                                       duration=150, uploader="Blender"), smart=False)
    titles = ["Caminandes 1: Llama Drama", "Caminandes 2: Gran Dillama", "Caminandes 3: Llamigos", "Sprite Fright"]
    specs = [engine.OutputSpec("video", "mp4", 1080), engine.OutputSpec("audio", audio_format="mp3", audio_bitrate=320),
             engine.OutputSpec("video", "webm", 720), engine.OutputSpec("video", "mkv", 2160)]
    for i, (t, sp) in enumerate(zip(titles, specs)):
        win._add_job(f"https://example.org/v{i}", sp, t, False)
    _pump(app, 1.0)
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    assert win.grab().save(target)
    for g in gates.values():
        g.set()
    win.queue.wait_idle(5)
    win.close()


def test_settings_dialog_roundtrip(app):
    from tekgrab.gui.settings_dialog import SettingsDialog
    s = Settings()
    dlg = SettingsDialog(s)
    dlg.proxy.setText("http://127.0.0.1:3128")
    dlg.browser.setCurrentIndex(dlg.browser.findText("firefox"))
    dlg.concurrency.setValue(4)
    dlg.compat.setChecked(True)
    out = dlg.apply()
    assert (out.proxy, out.cookies_browser, out.concurrency, out.compat_h264) == ("http://127.0.0.1:3128", "firefox", 4, True)
    dlg.close()


def test_about_has_links_and_licence_pointer(app):
    from PySide6.QtWidgets import QLabel, QMessageBox
    from tekgrab.gui import main_window as mw

    html = mw.about_html()
    assert "<b>TekGrab 0.1.0</b>" in html
    assert "MIT licence" in html
    assert 'href="https://github.com/Napistu69/TekGrab"' in html
    assert 'href="https://overseer.ae"' in html
    assert "Third-party licences" in html and "licenses" in html

    seen = {}

    def fake_exec(self):
        labels = self.findChildren(QLabel)
        seen["open"] = any(lb.openExternalLinks() for lb in labels)
        seen["text"] = " ".join(lb.text() for lb in labels)
        return 0

    orig = QMessageBox.exec
    QMessageBox.exec = fake_exec
    try:
        win = mw.MainWindow(Settings())
        win.on_about()
        win.close()
    finally:
        QMessageBox.exec = orig
    assert seen["open"] is True
    assert "https://github.com/Napistu69/TekGrab" in seen["text"] and "https://overseer.ae" in seen["text"]


def test_first_run_notice_shown_once_and_remembered(app, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from tekgrab.gui import main_window as mw

    shown = []
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: shown.append(a[2]) or 0))

    s = Settings()
    assert s.responsibility_notice_seen is False
    assert mw.show_responsibility_notice(None, s) is True
    assert len(shown) == 1
    assert "responsible for what you download" in shown[0]
    assert "DRM-protected content isn't supported" in shown[0]

    again = Settings.load()  # same isolated config dir
    assert again.responsibility_notice_seen is True
    assert mw.show_responsibility_notice(None, again) is False
    assert len(shown) == 1
