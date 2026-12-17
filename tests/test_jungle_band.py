"""Soft dark band behind text that sits straight on the bright Jungle background (Napistu, Dec 17, 2026),
and the About links in the theme's accent colour instead of Qt's default blue.

The painted-band check looks at the pixels inside each piece of text's own box (between and around the
letters) and compares them with the plain background just to the right of that text. With the band, the
inside is clearly darker; without it, the two are the same. This fails if the band is not painted."""
import json
import os
import statistics
import time

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QTextDocument  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

from tekgrab.gui.theme import THEMES, Appearance, ThemeManager, set_manager  # noqa: E402
from tekgrab.gui.theme import band  # noqa: E402
from tekgrab.gui.theme.band import BAND_ALPHA, band_surface, needs_band  # noqa: E402
from tekgrab.gui.theme.colour import contrast, luminance  # noqa: E402

BAND_DARKENS_BY = 0.6     # inside the text box must be at most 60 % as bright as the plain background beside it


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion")
    return a


def pump(app, secs=0.3):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


def _window(app, theme, config_dir=None):
    set_manager(ThemeManager(Appearance(theme=theme)))
    from tekgrab.gui.window import TekGrabWindow
    w = TekGrabWindow(startup_checks=False)
    w.resize(1400, 860)
    w.show()
    pump(app)
    w.ensure_backdrop()
    pump(app)
    return w


def _rgb(img, x, y):
    return img.pixelColor(x, y).getRgb()[:3]


def _hex(p):
    return "#%02X%02X%02X" % tuple(p)


def _text_box(lb: QLabel) -> QRect:
    """The label's text area in the label's own coordinates."""
    txt = lb.text()
    if "<" in txt and ">" in txt:
        doc = QTextDocument()
        doc.setDefaultFont(lb.font())
        doc.setDocumentMargin(0)
        doc.setHtml(txt)
        return QRect(0, 0, round(doc.idealWidth()) + 1, lb.height())
    fm = lb.fontMetrics()
    r = fm.boundingRect(lb.contentsRect(), int(lb.alignment()) | (Qt.TextWordWrap if lb.wordWrap() else 0), txt)
    return QRect(0, 0, min(r.width(), lb.width()), lb.height())


def _median(pixels):
    return tuple(int(statistics.median([p[i] for p in pixels])) for i in range(3))


def _inside_and_beside(img, win, widget, box: QRect):
    """Median background colour inside the text box, and the plain background around it.

    The plain background is looked for above the text and to its right; beside a row the right-hand side can
    still be inside the same band, and above a subtitle is the heading's band, so the brighter of the two is
    the plain background."""
    tl = widget.mapTo(win, box.topLeft())
    x0, y0, bw, bh = tl.x(), tl.y(), box.width(), box.height()
    y_top, y_bot = y0 + 2, y0 + bh - 2
    inside = [_rgb(img, x, y) for x in range(x0 + 1, x0 + bw - 1) for y in range(y_top, y_bot)]
    inside = [p for p in inside if luminance(_hex(p)) < 0.2]          # drop letter strokes and their edges
    right = [_rgb(img, x, y) for x in range(x0 + bw + 22, min(x0 + bw + 60, img.width() - 1))
             for y in range(y_top, y_bot)]
    cands = [_median(right)]
    if y0 - 16 >= 1:
        cands.append(_median([_rgb(img, x, y) for x in range(x0 + 1, x0 + bw - 1) for y in range(y0 - 15, y0 - 10)]))
    beside = max(cands, key=lambda c: luminance(_hex(c)))
    return _median(inside), beside


def _page_targets(w, page):
    out = []
    pg = w.pages[page]
    for lb in pg.findChildren(QLabel):
        if not lb.isVisible() or not lb.text():
            continue
        if lb.property("role") == "h1" or (lb.property("role") == "dim" and lb.property("band")):
            out.append((f"{page}: {lb.text()[:24]}", lb, _text_box(lb)))
        if page == "download" and lb.text() == "Downloads":
            out.append(("download: Downloads row", lb, _text_box(lb)))
    for b in pg.findChildren(QPushButton):
        if b.property("variant") == "flat" and b.isVisible() and b.text() in ("Pause all", "Clear history"):
            # the right end of a row of flat buttons: its own box is the button
            out.append((f"{page}: row ending '{b.text()}'", b, b.rect()))
    return out


def _band_report(w, app):
    """For each piece of text straight on the window background: (name, colour behind the text, plain colour beside it).
    Each page is grabbed while it is the one on screen."""
    rows = []
    w.navigate("download")
    pump(app, 0.3)
    img = w.grab().toImage()
    tb = w.titlebar.title
    rows.append(("window title", *_inside_and_beside(img, w, tb, _text_box(tb))))
    for page in ("download", "queue", "history"):
        w.navigate(page)
        pump(app, 0.3)
        img = w.grab().toImage()
        for name, widget, box in _page_targets(w, page):
            rows.append((name, *_inside_and_beside(img, w, widget, box)))
    return rows


@pytest.fixture
def empty_history(isolated_config):
    isolated_config.mkdir(parents=True, exist_ok=True)
    (isolated_config / "history.json").write_text("[]", encoding="utf-8")
    return isolated_config


def test_band_only_where_the_background_is_bright():
    assert needs_band(THEMES["jungle"])
    assert [k for k, t in THEMES.items() if needs_band(t)] == ["jungle"]
    j = THEMES["jungle"]
    assert (j.text, j.accent, j.base_top, j.action) == ("#FFFFFF", "#55FF00", "#00AA00", "#00FF7F")   # colours unchanged
    assert BAND_ALPHA < 200                                                                            # still see-through, soft


def test_text_on_the_band_is_readable_in_jungle():
    j = THEMES["jungle"]
    assert contrast(j.text, band_surface(j)) >= 4.5
    assert contrast(j.text_dim, band_surface(j)) >= 4.5


def test_text_on_the_bright_background_is_drawn_on_the_band(app, empty_history):
    w = _window(app, "jungle")
    t = THEMES["jungle"]
    rows = _band_report(w, app)
    w.close()
    names = [r[0] for r in rows]
    # every place named by Napistu and the others found on screen must be checked
    for must in ("window title", "download: Download", "queue: Queue", "history: History", "download: Downloads row",
                 "queue: row ending 'Pause all'", "history: row ending 'Clear history'"):
        assert must in names, (must, names)
    assert any(n.startswith("download: Paste a link") for n in names), names
    assert any(n.startswith("download: Nothing downloadin") for n in names), names
    bad = []
    for name, inside, beside in rows:
        darker = luminance(_hex(inside)) <= BAND_DARKENS_BY * luminance(_hex(beside))
        readable = contrast(t.text, _hex(inside)) >= 4.5
        if not (darker and readable):
            bad.append(f"{name}: behind text {_hex(inside)}, beside it {_hex(beside)}, "
                       f"contrast {contrast(t.text, _hex(inside)):.1f}:1")
    assert bad == [], bad


def _page_grabs(w, app):
    out = {}
    for page in ("download", "queue", "history"):
        w.navigate(page)
        pump(app, 0.3)
        out[page] = w.grab().toImage()
    return out


def test_ember_is_not_changed_by_the_band(app, empty_history, monkeypatch):
    """Ember looks exactly as it would with the band code switched off, pixel for pixel.

    (Comparing the colour inside a text box with the colour beside it does not work for Ember: its background
    runs from red-brown through a darker middle to gold, and the segmented control sits to the right of the
    Queue subtitle, so the two differ even though nothing is painted.)"""
    assert not needs_band(THEMES["ember"])
    w = _window(app, "ember")
    with_band = _page_grabs(w, app)
    monkeypatch.setattr(band, "paint_band", lambda *a, **k: None)
    without_band = _page_grabs(w, app)
    w.close()
    changed = [page for page in with_band if with_band[page] != without_band[page]]
    assert changed == [], f"the band changed Ember on: {changed}"


def test_about_links_use_the_theme_accent_not_default_blue(app, isolated_config):
    for theme in ("jungle", "ember"):
        w = _window(app, theme)
        w.navigate("about")
        pump(app)
        links = w.pages["about"].links
        assert 'style="color:%s"' % THEMES[theme].accent_fg in links.text()
        img = w.grab().toImage()
        g = links.mapTo(w, links.rect().topLeft())
        blues = 0
        for x in range(g.x(), g.x() + links.width()):
            for y in range(g.y(), g.y() + links.height()):
                r, gg, b = img.pixelColor(x, y).getRgb()[:3]
                if b > 150 and b > gg + 60 and b > r + 60:
                    blues += 1
        w.close()
        assert blues == 0, f"{theme}: {blues} blue link pixels"
