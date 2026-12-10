"""The glass theme: both themes load, the window builds and paints, settings changes take effect."""
import subprocess
import sys
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tekgrab.gui.theme import THEMES, Appearance, ThemeManager, css_color, set_manager  # noqa: E402
from tekgrab.gui.theme.palette import FONT_SIZES  # noqa: E402
from tekgrab.gui.theme.qss import build_qss  # noqa: E402


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion")
    return a


@pytest.fixture(autouse=True)
def fresh_manager(app):
    m = ThemeManager(Appearance())
    set_manager(m)
    yield m


def pump(app, secs=0.15):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


def test_two_themes_exist():
    assert set(THEMES) == {"charcoal", "teal"}
    assert THEMES["charcoal"].label == "Charcoal Glass" and THEMES["teal"].label == "Teal Glass"


@pytest.mark.parametrize("key", list(THEMES))
@pytest.mark.parametrize("size", list(FONT_SIZES))
def test_style_sheet_builds_for_every_theme_and_size(key, size):
    qss = build_qss(THEMES[key], FONT_SIZES[size], "Segoe UI", "Consolas")
    assert "$" not in qss               # every placeholder was filled in
    assert THEMES[key].accent in qss


def test_css_color_reads_rgba_and_hex():
    assert css_color("rgba(255,0,0,0.5)").alpha() in (127, 128)
    assert css_color("#2fd27a").name() == "#2fd27a"
    assert css_color("rgba(0,0,0,0.5)", 5.0).alpha() == 255        # opacity is clamped, never invalid


@pytest.mark.parametrize("key", list(THEMES))
def test_window_builds_and_paints_for_each_theme(app, fresh_manager, key):
    from tekgrab.gui.glass.window import GlassWindow
    fresh_manager.appearance.theme = key
    win = GlassWindow()
    win.resize(1200, 760)
    win.show()
    pump(app)
    win.ensure_backdrop()
    img = win.grab().toImage()
    assert img.width() >= 1200
    centre = img.pixelColor(img.width() // 2, img.height() // 2)
    assert centre.alpha() == 255                     # painted, not empty
    assert set(win.sidebar.buttons) == {"download", "queue", "history", "settings", "about"}
    for page in ("download", "queue", "history", "about"):
        win.navigate(page)
        pump(app, 0.05)
        assert win.stack.currentWidget() is win.pages[page]
    win.close()


def test_settings_panel_has_appearance_and_theme_switch_takes_effect(app, fresh_manager, tmp_path):
    from tekgrab.gui.glass.window import GlassWindow
    win = GlassWindow()
    win.show()
    pump(app)
    win.open_settings("appearance")
    assert win.settings_panel.isVisible()
    assert [t for t in win.settings_panel.nav_buttons] == ["general", "downloads", "formats", "network", "appearance", "advanced"]
    win.set_appearance(theme="teal", font_size="large", background=False)
    pump(app, 0.3)
    ap = fresh_manager.appearance
    assert (ap.theme, ap.font_size, ap.background) == ("teal", "large", False)
    assert win._settings_open and win.settings_panel.isVisible()       # panel reopens after the restyle
    saved = Appearance.load()                                           # and the choice was written to disk
    assert (saved.theme, saved.font_size, saved.background) == ("teal", "large", False)
    win.close()


def test_native_frame_fallback(app, fresh_manager):
    from tekgrab.gui.glass.window import GlassWindow
    win = GlassWindow()
    win.show()
    pump(app)
    assert win.windowFlags() & Qt.FramelessWindowHint
    assert win.titlebar.isVisible()
    win.set_appearance(native_frame=True)
    pump(app, 0.3)
    assert not (win.windowFlags() & Qt.FramelessWindowHint)
    assert not win.titlebar.isVisible()
    win.set_appearance(native_frame=False)
    pump(app, 0.3)
    assert win.windowFlags() & Qt.FramelessWindowHint
    win.close()


def test_titlebar_maximise_button_toggles(app):
    from tekgrab.gui.glass.window import GlassWindow
    win = GlassWindow()
    win.resize(1000, 700)
    win.show()
    pump(app)
    win.titlebar.toggle_max()      # offscreen has no window manager, so only check that the click path runs cleanly
    pump(app, 0.2)
    win.titlebar.sync_state()
    win.close()


def test_appearance_file_ignores_bad_values(tmp_path):
    f = tmp_path / "a.json"
    f.write_text('{"theme": "neon", "font_size": 99, "dim": 500, "background": "yes", "native_frame": true}')
    a = Appearance.load(f)
    assert (a.theme, a.font_size, a.dim, a.background, a.native_frame) == ("charcoal", "medium", 100, True, True)
    a.theme = "teal"
    a.save(f)
    assert Appearance.load(f).theme == "teal"


def test_download_engine_does_not_import_the_gui():
    code = ("import sys, tekgrab.engine, tekgrab.jobqueue, tekgrab.formats, tekgrab.fetchers, tekgrab.updater;"
            "print(any(m.startswith('PySide6') for m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={**__import__('os').environ, "PYTHONPATH": str(__import__('pathlib').Path(__file__).resolve().parents[1] / "src")})
    assert out.stdout.strip() == "False"
