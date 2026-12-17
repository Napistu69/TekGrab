"""The glass theme: both themes load, the window builds and paints, settings changes take effect."""
import subprocess
import sys
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tekgrab.gui.theme import (DEFAULT_THEME, THEMES, Appearance, ThemeManager, build_theme, contrast_issues, css_color,  # noqa: E402
                               set_manager)
from tekgrab.gui.theme.colour import contrast, hls, luminance, off_doctrine_hue  # noqa: E402
from tekgrab.gui.theme.palette import FONT_SIZE_MAX, FONT_SIZE_MIN  # noqa: E402
from tekgrab.gui.theme.qss import build_qss  # noqa: E402
from tekgrab.gui.theme.manager import manager  # noqa: E402
from tekgrab.gui.theme.band import band_surface, needs_band  # noqa: E402


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion")
    return a


@pytest.fixture(autouse=True)
def fresh_manager(app, isolated_config):
    m = ThemeManager(Appearance(), isolated_config / "appearance.json")
    set_manager(m)
    yield m


def pump(app, secs=0.15):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


def test_theme_list_and_default_is_ember():
    assert list(THEMES) == ["ember", "jungle", "emerald", "forest", "void", "contrast", "teal", "charcoal"]
    assert DEFAULT_THEME == "ember" and Appearance().theme == "ember"
    assert THEMES["ember"].label == "Ember"
    assert THEMES["teal"].label == "Teal Glass" and THEMES["charcoal"].label == "Charcoal Glass"


def test_ported_palettes_keep_the_old_apps_accent_and_button_colours():
    # TEAL (accent) and GOLD (buttons) from tektribe_*/theme.py PRESETS
    old = {"emerald": ("#1FB88A", "#D9A441"), "forest": ("#86B96D", "#D9A441"),
           "void": ("#1FB5A8", "#D9A441"), "contrast": ("#00E5B0", "#FFD23F")}
    for key, (accent, action) in old.items():
        assert (THEMES[key].accent.upper(), THEMES[key].action.upper()) == (accent, action), key


def _hexes(t):
    out = [t.base, t.base_top, t.base_bottom, t.panel_tint, t.sidebar_tint, t.accent, t.accent_hover, t.action,
           t.action_hover, *t.ribbon, *t.underline, t.text]
    out += [g[3] for g in t.glows]
    return out


@pytest.mark.parametrize("key", [k for k, t in THEMES.items() if t.doctrine])
def test_doctrine_themes_have_no_blue_violet_or_magenta(key):
    bad = [h for h in _hexes(THEMES[key]) if off_doctrine_hue(h)]
    assert bad == []


def test_only_charcoal_is_flagged_outside_the_doctrine():
    assert [k for k, t in THEMES.items() if not t.doctrine] == ["charcoal"]
    assert any(off_doctrine_hue(h) for h in _hexes(THEMES["charcoal"]))     # the flag is honest


def test_tektribe_default_accents_are_in_the_sol_band():
    t = THEMES["ember"]
    for h in (t.accent, t.action, t.ribbon[0], t.ribbon[1], t.underline[0], t.underline[1], t.underline[2], t.danger):
        hue = hls(h)[0]
        assert hue <= 55 or hue >= 345, (h, hue)      # red / orange / amber / gold


@pytest.mark.parametrize("key", list(THEMES))
def test_every_built_in_theme_is_readable(key):
    t = THEMES[key]
    issues = contrast_issues(t)
    if needs_band(t):
        # Jungle: text straight on the bright background now sits on the soft dark band (Dec 17, 2026), so measure
        # that surface. The 4.5:1 requirement is unchanged, and test_jungle_band.py checks the band is really drawn.
        issues = [i for i in issues if not i.startswith("Text on the background")]
        surface = band_surface(t)
        if contrast(t.text, surface) < 4.5 - 0.01:
            issues.append(f"Text on the band: contrast {contrast(t.text, surface):.1f}:1 (wanted 4.5:1)")
    assert issues == []


@pytest.mark.parametrize("key", list(THEMES))
@pytest.mark.parametrize("size", [FONT_SIZE_MIN, 10, FONT_SIZE_MAX])
def test_style_sheet_builds_for_every_theme_and_size(key, size):
    qss = build_qss(THEMES[key], round(size * 96 / 72), "Segoe UI", "Consolas")
    assert "$" not in qss               # every placeholder was filled in
    assert THEMES[key].action in qss


def test_css_color_reads_rgba_and_hex():
    assert css_color("rgba(255,0,0,0.5)").alpha() in (127, 128)
    assert css_color("#2fd27a").name() == "#2fd27a"
    assert css_color("rgba(0,0,0,0.5)", 5.0).alpha() == 255        # opacity is clamped, never invalid


@pytest.mark.parametrize("key", list(THEMES))
def test_window_builds_and_paints_for_each_theme(app, fresh_manager, key):
    from tekgrab.gui.window import TekGrabWindow as GlassWindow
    fresh_manager.appearance.theme = key
    win = GlassWindow(startup_checks=False)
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
    from tekgrab.gui.window import TekGrabWindow as GlassWindow
    win = GlassWindow(startup_checks=False)
    win.show()
    pump(app)
    win.open_settings("appearance")
    assert win.settings_panel.isVisible()
    assert [t for t in win.settings_panel.nav_buttons] == ["general", "downloads", "formats", "network", "appearance", "advanced"]
    win.set_appearance(theme="teal", font_size=14, background=False)
    pump(app, 0.3)
    ap = fresh_manager.appearance
    assert (ap.theme, ap.font_size, ap.background) == ("teal", 14, False)
    assert win._settings_open and win.settings_panel.isVisible()       # panel reopens after the restyle
    saved = Appearance.load(manager().path)                                           # and the choice was written to disk
    assert (saved.theme, saved.font_size, saved.background) == ("teal", 14, False)
    win.close()


def test_native_frame_fallback(app, fresh_manager):
    from tekgrab.gui.window import TekGrabWindow as GlassWindow
    win = GlassWindow(startup_checks=False)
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


def test_font_size_and_scale_match_the_other_tools():
    a = Appearance()
    assert (a.font_size, a.ui_scale, a.font_family) == (10, 0, "") and a.base_px == 13
    assert (FONT_SIZE_MIN, FONT_SIZE_MAX) == (7, 28)
    assert Appearance.from_dict({"font_size": 3}).font_size == 7
    assert Appearance.from_dict({"ui_scale": 999}).ui_scale == 200


def test_titlebar_maximise_button_toggles(app):
    from tekgrab.gui.window import TekGrabWindow as GlassWindow
    win = GlassWindow(startup_checks=False)
    win.resize(1000, 700)
    win.show()
    pump(app)
    win.titlebar.toggle_max()      # offscreen has no window manager, so only check that the click path runs cleanly
    pump(app, 0.2)
    win.titlebar.sync_state()
    win.close()


def test_appearance_file_ignores_bad_values(tmp_path):
    f = tmp_path / "a.json"
    f.write_text('{"theme": "neon", "font_size": 99, "ui_scale": 20, "dim": 500, "background": "yes", "native_frame": true,'
                 ' "custom_accent": "nope", "custom_text": "ffffff"}')
    a = Appearance.load(f)
    assert (a.theme, a.font_size, a.ui_scale, a.dim, a.background, a.native_frame) == ("ember", 28, 100, 100, True, True)
    assert (a.custom_accent, a.custom_text) == ("", "#FFFFFF")
    a.theme = "teal"
    a.save(f)
    assert Appearance.load(f).theme == "teal"


def test_download_engine_does_not_import_the_gui():
    code = ("import sys, tekgrab.engine, tekgrab.jobqueue, tekgrab.formats, tekgrab.fetchers, tekgrab.updater;"
            "print(any(m.startswith('PySide6') for m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         env={**__import__('os').environ, "PYTHONPATH": str(__import__('pathlib').Path(__file__).resolve().parents[1] / "src")})
    assert out.stdout.strip() == "False"


# ----------------------------------------------------------------------------- custom colours
def test_custom_colours_save_load_and_reset(tmp_path):
    f = tmp_path / "a.json"
    a = Appearance(theme="emerald", custom_accent="e5573b", custom_action="#f2b544", custom_text="#FFF1E0", custom_bg="#120807")
    a.save(f)
    b = Appearance.load(f)
    assert b.overrides() == {"text": "#FFF1E0", "accent": "#E5573B", "bg": "#120807", "action": "#F2B544"}
    assert b.has_custom_colours()
    b.reset_colours()
    assert not b.has_custom_colours() and b.theme == "emerald"
    b.save(f)
    assert not Appearance.load(f).has_custom_colours()


def test_no_custom_colours_means_the_preset_exactly():
    for key, t in THEMES.items():
        theme, notes = build_theme(key, {})
        assert theme is t and notes == []
        theme, notes = build_theme(key, {"accent": "", "bg": "not a colour"})
        assert theme is t


def test_custom_colours_change_the_theme_and_the_gradient_follows_them():
    th, _ = build_theme("ember", {"accent": "#E5573B", "action": "#F2B544", "bg": "#120807"})
    assert th.accent == "#E5573B" and th.action == "#F2B544" and th.base == "#120807"
    assert th.glows != THEMES["ember"].glows
    glow_hue = hls(th.glows[0][3])[0]
    accent_hue = hls("#E5573B")[0]
    assert min(abs(glow_hue - accent_hue), 360 - abs(glow_hue - accent_hue)) < 25
    assert th.action_text != th.action
    assert contrast(th.action_text, th.action) >= 4.5


def test_contrast_guard_fixes_unreadable_text_and_says_so():
    th, notes = build_theme("ember", {"text": "#3A3A3A"})
    assert th.text != "#3A3A3A"
    assert any("Text colour" in n and "hard to read" in n for n in notes)
    assert contrast_issues(th) == []
    assert contrast(th.text, "#1A110B") >= 4.5


def test_light_background_is_darkened_for_glass():
    th, notes = build_theme("ember", {"bg": "#F0F0F0"})
    assert luminance(th.base) <= 0.06
    assert any("dark background" in n for n in notes)
    assert contrast_issues(th) == []


@pytest.mark.parametrize("colour", ["#8A2BE2", "#FF00FF", "#00D9FF"])
def test_corruption_band_colours_get_a_doctrine_warning(colour):
    _, notes = build_theme("ember", {"accent": colour})
    assert any("Color Doctrine" in n for n in notes)


def test_sol_band_colours_get_no_doctrine_warning():
    for colour in ("#D9A441", "#E08A2E", "#E5573B", "#C0392B", "#FFB000"):
        _, notes = build_theme("ember", {"accent": colour, "action": colour})
        assert not any("Color Doctrine" in n for n in notes), colour


@pytest.mark.parametrize("ov", [{"accent": "#FFD23F"}, {"bg": "#101010", "text": "#DDDDDD"}, {"action": "#CC2200", "bg": "#0A1A12"},
                                {"accent": "#101010"}, {"text": "#FFFFFF", "bg": "#2A2A2A", "accent": "#E08A2E"}])
def test_any_custom_palette_ends_up_readable(ov):
    th, _ = build_theme("ember", ov)
    assert contrast_issues(th) == []


def test_settings_panel_colour_controls_apply_save_and_reset(app, fresh_manager):
    from tekgrab.gui.window import TekGrabWindow as GlassWindow
    win = GlassWindow(startup_checks=False)
    win.show()
    pump(app)
    win.open_settings("appearance")
    panel = win.settings_panel
    assert set(panel.colour_rows) == {"text", "accent", "bg", "action"}
    assert [r.title for r in panel.colour_rows.values()] == ["Text colour", "Accent colour", "Background", "Buttons"]
    panel.pick_colour = lambda initial, title, parent=None: "#E5573B"            # stands in for the colour dialog
    panel.colour_rows["accent"].pick()
    pump(app, 0.4)
    assert fresh_manager.appearance.custom_accent == "#E5573B"
    assert fresh_manager.theme.accent == "#E5573B"
    assert Appearance.load(manager().path).custom_accent == "#E5573B"                          # saved to appearance.json
    win.settings_panel.colour_rows["text"].edit.setText("#3A3A3A")               # typing previews live...
    assert "hard to read" in win.settings_panel.notes_label.text()
    assert fresh_manager.appearance.custom_text == ""                            # ...but is not saved until committed
    win.settings_panel.reset_colours_btn.click()
    pump(app, 0.4)
    assert not fresh_manager.appearance.has_custom_colours()
    assert not Appearance.load(manager().path).has_custom_colours()
    assert fresh_manager.theme is THEMES["ember"]
    win.close()


def test_default_window_is_ember_and_paints_warm(app, fresh_manager):
    from tekgrab.gui.window import TekGrabWindow as GlassWindow
    win = GlassWindow(startup_checks=False)
    win.resize(1200, 760)
    win.show()
    pump(app)
    win.ensure_backdrop()
    assert fresh_manager.appearance.theme == "ember"
    img = win.backdrop.sharp.toImage()
    r = g = b = n = 0
    for x in range(0, img.width(), 40):
        for y in range(0, img.height(), 40):
            c = img.pixelColor(x, y)
            r, g, b, n = r + c.red(), g + c.green(), b + c.blue(), n + 1
    assert r / n > b / n + 5                      # more red than blue: warm ember, no blue/violet cast
    win.close()
