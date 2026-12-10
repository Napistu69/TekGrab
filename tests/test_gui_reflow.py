"""Pages must fit (or scroll) at big text and big scale, and the mouse wheel must work everywhere.

Offscreen. Window sizes are logical pixels: 2560 is a 4K screen at 150%, 1920 is a full-HD screen at 100%.
"""
import time

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QScrollArea  # noqa: E402

from tekgrab.gui.theme import Appearance, ThemeManager, set_manager  # noqa: E402
from tekgrab.gui.theme.palette import FONT_SIZE_MAX  # noqa: E402

MAIN_PAGES = ("download", "queue", "history", "about")
SETTINGS_PAGES = ("general", "downloads", "formats", "network", "appearance", "advanced")
# (font size, UI scale %, window width): the realistic worst cases from the brief
# 2100 stands in for a font that is ~13% wider than the box's (the Windows PC's fonts were)
COMBOS = [(FONT_SIZE_MAX, 200, 2560), (FONT_SIZE_MAX, 200, 2100), (10, 150, 1920), (20, 200, 2560)]


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion")
    return a


def pump(app, secs=0.2):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


def build(app, isolated_config, tmp_path, font, scale, width, height=1400):
    from tekgrab.gui.theme.wheel import install_wheel_router
    from tekgrab.gui.window import TekGrabWindow
    from tekgrab.settings import Settings
    set_manager(ThemeManager(Appearance(font_size=font, ui_scale=scale), isolated_config / "appearance.json"))
    s = Settings()
    s.output_dir = str(tmp_path / ("a_really_long_folder_name_" * 8) / "Downloads")
    win = TekGrabWindow(s, startup_checks=False)
    for i in range(3):       # long titles and file names, the worst case for a one-line label
        win.history.add("An extremely long video title that goes on and on " * 3, "https://example.com/v",
                        tmp_path / ("a_very_long_file_name_without_any_spaces_" * 5 + f"{i}.mp4"), "MP4 1080p")
    win.pages["history"].refresh()
    win.resize(width, height)
    win.show()
    install_wheel_router()
    pump(app)
    return win


def h_overflow(sa: QScrollArea) -> int:
    return sa.horizontalScrollBar().maximum()


def settle(app, win, show):
    show()
    pump(app, 0.1)
    app.processEvents()


@pytest.mark.parametrize("font,scale,width", COMBOS)
def test_no_main_page_clips_sideways(app, isolated_config, tmp_path, font, scale, width):
    win = build(app, isolated_config, tmp_path, font, scale, width)
    bad = {}
    for key in MAIN_PAGES:
        settle(app, win, lambda k=key: win.navigate(k))
        sa = win.pages[key].findChildren(QScrollArea)[0]
        if h_overflow(sa):
            bad[key] = h_overflow(sa)
    win.close()
    assert not bad, f"pages wider than the window at font {font}, scale {scale}%, width {width}: {bad}"


@pytest.mark.parametrize("font,scale,width", COMBOS)
def test_no_settings_page_clips_sideways(app, isolated_config, tmp_path, font, scale, width):
    win = build(app, isolated_config, tmp_path, font, scale, width)
    bad = {}
    for key in SETTINGS_PAGES:
        settle(app, win, lambda k=key: win.open_settings(k))
        sa = win.settings_panel.pages[key]
        if h_overflow(sa):
            bad[key] = h_overflow(sa)
    win.close()
    assert not bad, f"settings pages wider than the window at font {font}, scale {scale}%, width {width}: {bad}"


def test_every_page_scrolls_both_ways_when_needed(app, isolated_config, tmp_path):
    win = build(app, isolated_config, tmp_path, 10, 100, 1300)
    areas = [win.pages[k].findChildren(QScrollArea)[0] for k in MAIN_PAGES]
    win.open_settings("general")
    areas += list(win.settings_panel.pages.values())
    assert len(areas) == len(MAIN_PAGES) + len(SETTINGS_PAGES)
    for sa in areas:
        assert sa.horizontalScrollBarPolicy() == Qt.ScrollBarAsNeeded
        assert sa.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded
    win.close()


def test_small_window_still_reaches_everything(app, isolated_config, tmp_path):
    """Extreme combination: the sideways bar is allowed, but it must then actually reach the whole page."""
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 900, 700)
    settle(app, win, lambda: win.open_settings("appearance"))
    sa = win.settings_panel.pages["appearance"]
    inner = sa.widget().minimumSizeHint().width()
    assert sa.horizontalScrollBar().maximum() + sa.viewport().width() >= inner - 2
    win.close()


def wheel(win, widget, dy=-120):
    pos = QPointF(widget.mapTo(win, widget.rect().center()))
    QTest.wheelEvent(win.windowHandle(), pos, QPoint(0, dy))
    QApplication.processEvents()


def settings_scroll_area(app, win, key="advanced"):
    win.open_settings(key)
    pump(app, 0.2)
    return win.settings_panel.pages[key]


def test_wheel_scrolls_the_settings_panel_anywhere(app, isolated_config, tmp_path):
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2560, 900)
    sa = settings_scroll_area(app, win, "appearance")
    bar = sa.verticalScrollBar()
    assert bar.maximum() > 0, "need something to scroll for this test"
    before = bar.value()
    wheel(win, sa.viewport())
    assert bar.value() > before
    win.close()


def test_wheel_over_unfocused_dropdown_scrolls_the_panel_and_keeps_its_value(app, isolated_config, tmp_path):
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2560, 900)
    sa = settings_scroll_area(app, win, "advanced")
    combo = sa.widget().findChildren(QComboBox)[0]
    bar = sa.verticalScrollBar()
    sa.ensureWidgetVisible(combo)
    app.processEvents()
    combo.clearFocus()
    value, before = combo.currentIndex(), bar.value()
    wheel(win, combo)
    assert combo.currentIndex() == value
    assert bar.value() != before
    win.close()


def test_wheel_over_focused_dropdown_changes_it_and_leaves_the_panel(app, isolated_config, tmp_path):
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2560, 900)
    sa = settings_scroll_area(app, win, "advanced")
    combo = sa.widget().findChildren(QComboBox)[0]
    sa.ensureWidgetVisible(combo)
    app.processEvents()
    combo.setFocus(Qt.MouseFocusReason)
    app.processEvents()
    assert combo.hasFocus()
    value, before = combo.currentIndex(), sa.verticalScrollBar().value()
    wheel(win, combo, dy=-120 if value == 0 else 120)
    assert combo.currentIndex() != value
    assert sa.verticalScrollBar().value() == before
    win.close()


def test_wheel_scrolls_main_pages(app, isolated_config, tmp_path):
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2560, 600)
    settle(app, win, lambda: win.navigate("about"))
    sa = win.pages["about"].findChildren(QScrollArea)[0]
    assert sa.verticalScrollBar().maximum() > 0
    before = sa.verticalScrollBar().value()
    wheel(win, sa.viewport())
    assert sa.verticalScrollBar().value() > before
    win.close()


def test_value_controls_never_take_focus_from_the_wheel(app, isolated_config, tmp_path):
    from PySide6.QtWidgets import QAbstractSlider, QAbstractSpinBox, QScrollBar
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2560, 900)
    settle(app, win, lambda: win.open_settings("appearance"))
    sa = win.settings_panel.pages["appearance"]
    controls = [w for kind in (QComboBox, QAbstractSlider, QAbstractSpinBox) for w in sa.widget().findChildren(kind)
                if not isinstance(w, QScrollBar)]
    assert controls
    for w in controls:
        assert w.focusPolicy() == Qt.StrongFocus, type(w).__name__
    win.close()


@pytest.mark.parametrize("font,scale,width", COMBOS)
def test_theme_tiles_never_overlap(app, isolated_config, tmp_path, font, scale, width):
    win = build(app, isolated_config, tmp_path, font, scale, width)
    settle(app, win, lambda: win.open_settings("appearance"))
    tiles = win.settings_panel.tiles
    rects = [t.geometry() for t in tiles]
    for i, a in enumerate(rects):
        for b in rects[i + 1:]:
            assert not a.intersects(b), f"theme tiles overlap at font {font}, scale {scale}%: {a} vs {b}"
        assert a.width() >= tiles[i].width() - 1
    win.close()


@pytest.mark.parametrize("font,scale,width", [(FONT_SIZE_MAX, 200, 1700), (FONT_SIZE_MAX, 200, 1400)])
def test_sideways_bar_reaches_the_whole_main_page(app, isolated_config, tmp_path, font, scale, width):
    """Safety net: if a page still cannot fit, the sideways scroll bar must reach all of it."""
    win = build(app, isolated_config, tmp_path, font, scale, width)
    for key in MAIN_PAGES:
        settle(app, win, lambda k=key: win.navigate(k))
        sa = win.pages[key].findChildren(QScrollArea)[0]
        inner = sa.widget().minimumSizeHint().width()
        assert sa.horizontalScrollBar().maximum() + sa.viewport().width() >= inner - 2, key
    win.close()


def test_link_bar_wraps_its_buttons_under_the_field_when_narrow(app, isolated_config, tmp_path):
    from tekgrab.gui.cards import UrlBar
    win = build(app, isolated_config, tmp_path, 10, 100, 1500)
    bar = win.pages["download"].findChildren(UrlBar)[0]
    settle(app, win, lambda: win.navigate("download"))
    assert abs(bar.paste.geometry().center().y() - bar.edit.geometry().center().y()) <= 2      # roomy: one row
    win.close()
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2100)
    bar = win.pages["download"].findChildren(UrlBar)[0]
    settle(app, win, lambda: win.navigate("download"))
    assert bar.paste.y() >= bar.edit.geometry().bottom() and bar.go.y() >= bar.edit.geometry().bottom()   # narrow: under the field
    assert bar.edit.width() >= bar.width() - 2 * bar.layout().contentsMargins().left() - 2
    assert bar.paste.geometry().right() <= bar.width() and bar.go.geometry().right() <= bar.width()
    win.close()


def test_segmented_control_squeezes_and_stacks_instead_of_forcing_width(app, isolated_config, tmp_path):
    from tekgrab.gui.theme.widgets import SegmentedControl
    set_manager(ThemeManager(Appearance(font_size=FONT_SIZE_MAX, ui_scale=200), isolated_config / "appearance.json"))
    seg = SegmentedControl([("a", "Bundled (LGPL)"), ("b", "GPL build"), ("c", "My own")], "a")
    assert seg.minimumSizeHint().width() <= seg._floor() + 8
    narrow = seg._floor() + 8
    assert len(seg._rows(narrow)) == 3                       # one segment per row = stacked
    assert all(w <= narrow for w in seg._seg_widths(narrow))  # and none wider than the control (text is elided)
    assert len(seg._rows(seg.sizeHint().width())) == 1       # roomy: still one row


@pytest.mark.parametrize("width", [2560, 2100])
def test_colour_rows_wrap_under_their_label_when_narrow(app, isolated_config, tmp_path, width):
    from tekgrab.gui.theme.settings_kit import ColourRow
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, width)
    settle(app, win, lambda: win.open_settings("appearance"))
    rows = win.settings_panel.findChildren(ColourRow)
    assert rows
    for r in rows:
        assert r.edit.geometry().right() <= r.width() and r.pick_btn.geometry().right() <= r.width()
    win.close()


def test_sidebar_scrolls_instead_of_squashing_entries(app, isolated_config, tmp_path):
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2560, 900)
    sb = win.sidebar
    app.processEvents()
    bar = sb.scroll.verticalScrollBar()
    assert bar.maximum() > 0, "the sidebar should scroll at this size"
    bs = [b for b in sb.findChildren(type(sb.buttons["download"]))]
    bs.sort(key=lambda b: b.mapTo(sb.scroll.widget(), b.rect().topLeft()).y())
    for a, b in zip(bs, bs[1:]):
        ya = a.mapTo(sb.scroll.widget(), a.rect().bottomLeft()).y()
        yb = b.mapTo(sb.scroll.widget(), b.rect().topLeft()).y()
        assert yb >= ya - 1, "sidebar entries overlap"
    win.close()


@pytest.mark.parametrize("font,scale,width", COMBOS)
def test_settings_nav_labels_are_whole_or_icon_only(app, isolated_config, tmp_path, font, scale, width):
    win = build(app, isolated_config, tmp_path, font, scale, width)
    settle(app, win, lambda: win.open_settings("formats"))
    panel = win.settings_panel
    for key, b in panel.nav_buttons.items():
        if b.icon_only_mode:
            assert b.toolTip() == b.text()
        else:
            assert b.text_room() >= b.label_width(), f"nav label {b.text()!r} is cut at font {font}, scale {scale}%"
    foot = panel._footer
    if foot is not None and foot.isVisible():
        assert foot.fontMetrics().horizontalAdvance(foot.text()) <= foot.width() + 1, "footer is cut"
    win.close()


def test_settings_nav_goes_icon_only_at_large_text(app, isolated_config, tmp_path):
    win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, 2100)
    settle(app, win, lambda: win.open_settings("formats"))
    assert all(b.icon_only_mode for b in win.settings_panel.nav_buttons.values())
    win.close()


@pytest.mark.parametrize("font,scale,width", COMBOS)
def test_settings_row_label_column_keeps_twelve_characters(app, isolated_config, tmp_path, font, scale, width):
    from PySide6.QtWidgets import QBoxLayout
    from tekgrab.gui.theme.settings_kit import SettingRow
    win = build(app, isolated_config, tmp_path, font, scale, width)
    for key in SETTINGS_PAGES:
        settle(app, win, lambda k=key: win.open_settings(k))
        for r in win.settings_panel.pages[key].findChildren(SettingRow):
            if r.control is None or r.width() <= 0:
                continue
            if r._box.direction() == QBoxLayout.LeftToRight:
                assert r._label_col_width() >= r._threshold() - 2, \
                    f"label column of {r._title.text()!r} is narrower than 12 characters ({key}, font {font}, {width})"
    win.close()


def test_link_bar_buttons_keep_their_full_labels(app, isolated_config, tmp_path):
    from tekgrab.gui.cards import UrlBar
    for width in (2560, 2100, 1700):
        win = build(app, isolated_config, tmp_path, FONT_SIZE_MAX, 200, width)
        settle(app, win, lambda: win.navigate("download"))
        bar = win.pages["download"].findChildren(UrlBar)[0]
        for b in (bar.paste, bar.go):
            assert b.width() >= b.sizeHint().width() - 1, f"{width}: link-bar button is narrower than its full label"
            assert b.width() >= b.minimumSizeHint().width() - 1
            assert b.minimumSizeHint().width() >= b.sizeHint().width()
        win.close()
