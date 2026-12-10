"""The real TekGrab glass window, headless (QT_QPA_PLATFORM=offscreen): wiring, notices, settings, history."""
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from fixtures import yt_formats  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tekgrab import engine  # noqa: E402
from tekgrab.history import History  # noqa: E402
from tekgrab.jobqueue import DONE, PAUSED, UNSUPPORTED  # noqa: E402
from tekgrab.settings import Settings  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def kit(isolated_config):
    from tekgrab.gui.theme.manager import install
    install(isolated_config)


def pump(app, secs=0.3, until=None):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        if until and until():
            return True
        time.sleep(0.01)
    return bool(until and until())


def make(tmp_path, downloader=None, **kw):
    from tekgrab.gui.window import TekGrabWindow
    s = Settings()
    s.output_dir = str(tmp_path / "out")
    win = TekGrabWindow(s, downloader=downloader, startup_checks=False, **kw)
    win.open_path = lambda p: win.__dict__.setdefault("opened", []).append(Path(p))
    win.open_url = lambda u: win.__dict__.setdefault("urls", []).append(u)
    win.resize(1300, 860)
    win.show()
    return win


def test_shipped_app_has_no_sample_data(app, kit, tmp_path):
    win = make(tmp_path)
    pump(app)
    page = win.download_page
    assert page.title.text() == "No link yet"
    assert page.jobs.cards == {} and not page.add_btn.isEnabled()
    assert win.pages["history"].win.history.entries == []
    assert win.toast is None                       # no update toast unless the user's own check finds one
    import tekgrab.gui as g
    assert not list((Path(g.__file__).parent / "glass").glob("*.py"))
    assert not (Path(g.__file__).parent / "main_window.py").exists()
    win.close()


def test_probe_plan_add_and_playlist(app, kit, tmp_path):
    seen = []

    def fake(url, spec, st, prog, cancel, pl):
        seen.append((url, spec.label()))
        prog(engine.Progress("downloading", 0.5, 2e6, 3))
        out = Path(st.output_dir) / f"{len(seen)}.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"x" * 10)
        return out

    win = make(tmp_path, fake)
    info = {"title": "Caminandes 3", "formats": yt_formats(), "duration": 150, "uploader": "Blender"}
    win._probe_done(engine.ProbeResult("video", "Caminandes 3", "https://example.org/v", info=info,
                                       heights=[2160, 1080, 720], duration=150, uploader="Blender"), smart=False)
    page = win.download_page
    assert page.title.text() == "Caminandes 3" and "2160p" in page.meta.text()
    assert "MP4" in page.plan.text()
    page.mode.set_current("audio", emit=True)
    page.audio_fmt.setCurrentIndex(page.audio_fmt.findData("mp3"))
    assert "MP3" in page.plan.text()
    page.mode.set_current("video", emit=True)
    page.add_btn.click()
    assert pump(app, 5, lambda: win.queue.jobs() and win.queue.jobs()[0].state == DONE)
    pump(app, 0.3)
    assert Settings.load().last.mode == "video"
    assert win.history.entries[0].title == "Caminandes 3"
    assert History(win.history.path).entries[0].label == "MP4 1080p"     # persisted

    pl = engine.ProbeResult("playlist", "Shorts", "https://example.org/pl",
                            entries=[engine.ProbeEntry(f"https://example.org/v{i}", f"Short {i}") for i in range(4)])
    win._probe_done(pl, smart=False)
    assert page.entries.count() == 4 and page.entries.isVisibleTo(win)
    from PySide6.QtCore import Qt
    page.entries.item(3).setCheckState(Qt.Unchecked)
    page.add_btn.click()
    assert pump(app, 5, lambda: len(seen) == 4)
    assert "https://example.org/v3" not in [u for u, _ in seen]
    win.close()


def test_pause_resume_cancel_and_open_folder(app, kit, tmp_path):
    import threading
    gate = threading.Event()

    def slow(url, spec, st, prog, cancel, pl):
        prog(engine.Progress("downloading", 0.2, 1e6, 9))
        while not cancel.is_set() and not gate.is_set():
            time.sleep(0.02)
        if cancel.is_set():
            from tekgrab.ffmpeg import Cancelled
            raise Cancelled()
        return Path(st.output_dir) / "x.mp4"

    win = make(tmp_path, slow)
    win.queue.add("https://example.org/a", engine.OutputSpec(), "A")
    assert pump(app, 3, lambda: 1 in [len(win.download_page.jobs.cards)])
    card = next(iter(win.download_page.jobs.cards.values()))
    card.btn_main.click()                                          # pause
    assert pump(app, 3, lambda: win.queue.jobs()[0].state == PAUSED and card.chip.text() == "Paused")
    card.btn_main.click()                                          # resume
    assert pump(app, 3, lambda: win.queue.jobs()[0].state == "Running")
    card.btn_end.click()                                           # cancel
    assert pump(app, 3, lambda: win.queue.jobs()[0].state == "Cancelled" and card.chip.text() == "Cancelled")
    card.btn_folder.click()
    assert win.opened[-1] == Path(win.settings.output_dir)
    card.btn_end.click()                                           # now "remove"
    pump(app, 0.2)
    assert win.queue.jobs() == [] and win.download_page.jobs.cards == {}
    gate.set()
    win.close()


def test_sidebar_presets_are_real(app, kit, tmp_path):
    win = make(tmp_path)
    btn = next(b for b in win.sidebar.group_buttons["Smart presets"] if b.text() == "Music MP3 320")
    btn.click()
    pump(app, 0.1)
    assert (win.choice.mode, win.choice.audio_format, win.choice.audio_bitrate) == ("audio", "mp3", 320)
    assert win.download_page.mode.current == "audio" and win.download_page.bitrate.currentData() == 320
    assert win.current_spec().label() == "MP3 320k"
    win.close()


def test_settings_sections_save_real_settings(app, kit, tmp_path):
    win = make(tmp_path)
    win.open_settings("network")
    win.update_setting(proxy="http://127.0.0.1:3128", cookies_browser="firefox", concurrency=4, compat_h264=True)
    s = Settings.load()
    assert (s.proxy, s.cookies_browser, s.concurrency, s.compat_h264) == ("http://127.0.0.1:3128", "firefox", 4, True)
    assert s.app_update_check is False                                   # off by default
    assert list(win.settings_panel.nav_buttons) == ["general", "downloads", "formats", "network", "appearance", "advanced"]
    win.close()


def test_about_has_links_and_licence_pointer(app, kit, tmp_path):
    from tekgrab.gui.pages import about_html
    html = about_html()
    assert 'href="https://github.com/Napistu69/TekGrab"' in html and 'href="https://overseer.ae"' in html
    assert "MIT licence" in html and "THIRD_PARTY_NOTICES.md" in html and "licenses" in html
    win = make(tmp_path)
    win.navigate("about")
    assert win.pages["about"].links.openExternalLinks()
    win.close()


def test_first_run_notice_shown_once_and_remembered(app, kit, tmp_path):
    win = make(tmp_path)
    assert win.show_responsibility_notice() is True
    msg = win.message
    assert msg is not None and "responsible for what you download" in msg.body.text()
    assert "DRM-protected content isn't supported" in msg.body.text()
    msg.buttons[0].click()
    assert win.message is None and Settings.load().responsibility_notice_seen is True
    win.close()
    win2 = make(tmp_path)
    win2.settings = Settings.load()
    assert win2.show_responsibility_notice() is False
    win2.close()


def test_ytdlp_toast_only_when_users_check_finds_update(app, kit, tmp_path, monkeypatch):
    # 15 s, not 3: in a full run the shared worker pool can still be busy with earlier tests' background jobs
    from tekgrab.gui import window as W
    win = make(tmp_path)
    monkeypatch.setattr(W, "check_ytdlp", lambda cur: (False, cur))
    win.check_ytdlp_update()
    assert pump(app, 15, lambda: not win.ytdlp_busy)
    assert win.toast is None and "up to date" in win.ytdlp_status
    monkeypatch.setattr(W, "check_ytdlp", lambda cur: (True, "2099.1.1"))
    win.check_ytdlp_update()
    assert pump(app, 15, lambda: win.toast is not None)
    assert "2099.1.1" in win.toast.body.text()
    win.close()


def test_app_update_check_is_off_by_default_and_never_runs_unasked(app, kit, tmp_path, monkeypatch):
    from tekgrab import app_update
    calls = []
    monkeypatch.setattr(app_update, "check_latest", lambda *a, **k: calls.append(1))
    from tekgrab.gui.window import TekGrabWindow
    win = TekGrabWindow(Settings())                       # startup_checks on, but the setting is off
    pump(app, 2.0)
    assert calls == []
    win.close()


def test_drm_job_shows_not_supported(app, kit, tmp_path):
    from tekgrab.formats import DrmError

    def drm(*a):
        raise DrmError("Not supported: this media is DRM-protected.")
    win = make(tmp_path, drm)
    win.queue.add("https://example.org/drm", engine.OutputSpec(), "Locked")
    assert pump(app, 3, lambda: win.queue.jobs()[0].state == UNSUPPORTED)
    pump(app, 0.2)
    card = next(iter(win.download_page.jobs.cards.values()))
    assert card.chip.text() == "Not supported" and "DRM" in card.left.text()
    win.close()


def test_live_monitor_uses_real_values_only(app, kit, tmp_path):
    from tekgrab.stats import disk_space
    win = make(tmp_path)
    pump(app, 0.2)
    mon = win.download_page.monitor
    assert mon.chip.text() == "Idle" and mon.speed.value.text() == "0 B/s"
    free, total = disk_space(win.settings.output_dir)
    from tekgrab import humanize
    assert mon.space.value.text() == f"{humanize.size(free)} of {humanize.size(total)}"
    win.close()


def test_glass_kit_has_no_app_imports():
    import tekgrab.gui.theme as t
    for f in Path(t.__file__).parent.glob("*.py"):
        src = f.read_text(encoding="utf-8")
        assert "tekgrab" not in src.lower().replace("tektribe", ""), f.name
        assert "from ..." not in src and "from .. " not in src, f.name


def test_plan_line_is_friendly_when_site_lists_no_formats(app, kit, tmp_path):
    win = make(tmp_path)
    info = {"title": "clip", "formats": []}
    win._probe_done(engine.ProbeResult("video", "clip", "http://x/clip.mp4", info=info), smart=False)
    text = win.download_page.plan.text()
    assert "doesn't list sizes" in text and "convert to MP4 if needed" in text
    assert "?" not in text and "yt-dlp" not in text
    win.download_page.mode.set_current("audio", emit=True)
    assert "best audio available" in win.download_page.plan.text() and "MP3" in win.download_page.plan.text()
    win.close()


def test_history_page_refreshes_repeatedly_without_errors(app, kit, tmp_path):
    """Regression (found on Windows): refresh() read item.widget() again after setParent(None), got None and
    crashed inside the job-finished slot, so the History page could go stale after a real download."""
    win = make(tmp_path)
    page = win.pages["history"]
    page.refresh()                                   # replaces the "Nothing here yet" label
    f = tmp_path / "a.mp4"
    f.write_bytes(b"x")
    win.history.add("Caminandes 3", "https://example.org/v", f, "MP4 1080p")
    page.refresh()                                   # replaces real cards
    page.refresh()
    win.close()
