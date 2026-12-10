"""Settings as a rounded glass panel floating over a dimmed screen, with a nav list on the left."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QColorDialog, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QSizePolicy, QSlider,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..theme import fonts
from ..theme.background import make_backdrop
from ..theme.colour import clean_hex
from ..theme.custom import build_theme
from ..theme.icons import draw_icon
from ..theme.manager import css_color, manager
from ..theme.palette import (COLOUR_ROWS, FONT_SIZE_DEFAULT, FONT_SIZE_MAX, FONT_SIZE_MIN, THEMES, UI_SCALE_CHOICES, Appearance)
from ..theme.widgets import (GlassCombo, GlassPanel, IconButton, NavButton, SegmentedControl, ToggleSwitch, button, ibutton,
                             icon_only, label, mgr)
from .pages import scrolled

AUTO_FONT = "Automatic (Segoe UI)"

SECTIONS = [("general", "General", "sliders"), ("downloads", "Downloads", "download"), ("formats", "Formats", "film"),
            ("network", "Network", "network"), ("appearance", "Appearance", "palette"), ("advanced", "Advanced", "bolt")]


class SettingRow(QWidget):
    """Title + help text on the left, the control on the right, hairline underneath."""

    def __init__(self, title: str, help_: str, control: QWidget | None, last: bool = False, parent=None):
        super().__init__(parent)
        k = mgr().base_px / 14
        self.last = last
        h = QHBoxLayout(self)
        h.setContentsMargins(0, round(14 * k), 0, round(14 * k))
        h.setSpacing(round(24 * k))
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(title, "title"))
        if help_:
            col.addWidget(label(help_, "caption", wrap=True))
        h.addLayout(col, 1)
        if control is not None:
            h.addWidget(control, 0, Qt.AlignVCenter | Qt.AlignRight)

    def paintEvent(self, ev):
        if not self.last:
            p = QPainter(self)
            p.setPen(QPen(css_color(mgr().theme.border, 0.8), 1))
            p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
            p.end()


def field(text: str, mono: bool = False, width: int = 280) -> QLineEdit:
    e = QLineEdit(text)
    if mono:
        e.setProperty("mono", True)
    e.setMinimumWidth(round(width * mgr().base_px / 14))
    return e


def combo(items: list[str], cur: int = 0, width: int = 200) -> GlassCombo:
    c = GlassCombo()
    c.addItems(items)
    c.setCurrentIndex(cur)
    c.setMinimumWidth(round(width * mgr().base_px / 14))
    return c


def section(title: str, rows: list[SettingRow]) -> QWidget:
    k = mgr().base_px / 14
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(round(30 * k), round(26 * k), round(30 * k), round(20 * k))
    v.setSpacing(0)
    v.addWidget(label(title, "h2"))
    v.addSpacing(round(6 * k))
    for r in rows:
        v.addWidget(r)
    if rows:
        rows[-1].last = True
    v.addStretch(1)
    return w


class ThemeTile(QWidget):
    clicked = Signal(str)

    def __init__(self, key: str, selected: bool, parent=None):
        super().__init__(parent)
        self.key, self.selected = key, selected
        self.theme = THEMES[key]
        k = mgr().base_px / 14
        self.setFixedSize(round(112 * k), round(96 * k))
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setToolTip(f"{self.theme.label}: {self.theme.tagline}")
        self._bd = make_backdrop(self.theme, 112, 64, self.devicePixelRatioF(), True, 30)

    def mousePressEvent(self, e):
        self.clicked.emit(self.key)

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        k = mgr().base_px / 14
        prev = QRectF(1.5, 1.5, self.width() - 3, self.height() - 3 - round(28 * k))
        path = QPainterPath()
        path.addRoundedRect(prev, 10, 10)
        p.save()
        p.setClipPath(path)
        p.drawPixmap(prev, self._bd.sharp, QRectF(0, 0, self._bd.sharp.width(), self._bd.sharp.height()))
        th = self.theme
        p.fillRect(QRectF(prev.left(), prev.top(), prev.width() * 0.22, prev.height()), css_color(th.sidebar_tint, 0.75))
        p.setPen(QPen(css_color(th.border), 1))
        for i in range(2):
            p.setBrush(css_color(th.panel_tint, 0.62))
            p.drawRoundedRect(QRectF(prev.left() + prev.width() * 0.28, prev.top() + 8 + i * (prev.height() * 0.34),
                                     prev.width() * 0.62, prev.height() * 0.28), 5, 5)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th.accent))
        p.drawRoundedRect(QRectF(prev.left() + prev.width() * 0.30, prev.top() + prev.height() * 0.66, prev.width() * 0.3, 5), 2.5, 2.5)
        p.setBrush(QColor(th.action))
        p.drawRoundedRect(QRectF(prev.left() + prev.width() * 0.66, prev.top() + prev.height() * 0.66, prev.width() * 0.24, 8), 4, 4)
        p.restore()
        border = QColor(t.accent) if self.selected else css_color(t.border_hot if self.underMouse() else t.border)
        p.setPen(QPen(border, 2 if self.selected else 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(prev, 10, 10)
        p.setFont(mgr().ui_font(0.82, 600))
        p.setPen(QColor(t.text) if self.selected else css_color(t.text_dim, 1.2))
        name = self.theme.label
        p.drawText(QRectF(2, prev.bottom() + 3, self.width() - 4, round(24 * k)), Qt.AlignLeft | Qt.AlignVCenter,
                   name if self.theme.doctrine else name + " *")
        if self.selected:
            r = round(8 * k)
            c = QRectF(prev.right() - 8 - 2 * r, prev.top() + 7, 2 * r, 2 * r)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent))
            p.drawEllipse(c)
            draw_icon(p, "check", c.adjusted(3, 3, -3, -3), QColor(t.accent_text), 2.6)
        p.end()


class Stepper(QWidget):
    """[-] 10 [+]  for the font size, with the same 7 to 28 range as the other TekTribe tools."""
    changed = Signal(int)

    def __init__(self, value: int, lo: int, hi: int, parent=None):
        super().__init__(parent)
        self.lo, self.hi, self.value = lo, hi, value
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        self.minus, self.plus = icon_only("min", "Smaller"), icon_only("plus", "Larger")
        self.edit = QLineEdit(str(value))
        self.edit.setAlignment(Qt.AlignCenter)
        self.edit.setFixedWidth(round(58 * mgr().base_px / 14))
        h.addWidget(self.minus)
        h.addWidget(self.edit)
        h.addWidget(self.plus)
        self.minus.clicked.connect(lambda: self._set(self.value - 1))
        self.plus.clicked.connect(lambda: self._set(self.value + 1))
        self.edit.editingFinished.connect(self._typed)

    def _typed(self):
        try:
            self._set(int(self.edit.text()))
        except ValueError:
            self.edit.setText(str(self.value))

    def _set(self, v: int):
        v = max(self.lo, min(self.hi, v))
        self.edit.setText(str(v))
        if v != self.value:
            self.value = v
            self.changed.emit(v)


def default_pick_colour(initial: str, title: str, parent=None) -> str:
    """Colour picker (Qt's own colour dialog). Returns '#RRGGBB' or '' if cancelled."""
    dlg = QColorDialog(QColor(initial) if initial else QColor("#FFFFFF"), parent)
    dlg.setWindowTitle(title)
    dlg.setOption(QColorDialog.DontUseNativeDialog, True)
    if dlg.exec():
        return dlg.currentColor().name().upper()
    return ""


class ColourRow(QWidget):
    """One custom colour: label, swatch, hex field, Pick..., clear. Empty hex = use the theme's own colour."""
    edited = Signal(str, str)      # key, text typed so far (live preview)
    committed = Signal(str, str)   # key, clean hex or '' (save + restyle)

    def __init__(self, key: str, title: str, value: str, theme_default: str, pick, parent=None):
        super().__init__(parent)
        k = mgr().base_px / 14
        self.key, self.default, self._pick, self.title = key, theme_default, pick, title
        h = QHBoxLayout(self)
        h.setContentsMargins(0, round(4 * k), 0, round(4 * k))
        h.setSpacing(round(10 * k))
        lab = label(title, "title")
        lab.setMinimumWidth(round(112 * k))
        h.addWidget(lab)
        self.swatch = _Swatch(self)
        self.swatch.clicked.connect(self.pick)
        h.addWidget(self.swatch)
        self.edit = QLineEdit(value)
        self.edit.setProperty("mono", True)
        self.edit.setPlaceholderText(theme_default)
        self.edit.setMaxLength(7)
        self.edit.setMinimumWidth(round(96 * k))
        h.addWidget(self.edit, 1)
        pick_btn = button("Pick…")
        pick_btn.clicked.connect(self.pick)
        self.clear = icon_only("close", "Use the theme's colour")
        self.clear.clicked.connect(self.clear_value)
        h.addWidget(pick_btn)
        h.addWidget(self.clear)
        self.edit.textChanged.connect(self._text)
        self.edit.editingFinished.connect(self._done)
        self._text(value)

    def current(self) -> str:
        return clean_hex(self.edit.text())

    def _text(self, text: str):
        self.swatch.colour = self.current() or self.default
        self.swatch.update()
        self.clear.setVisible(bool(text.strip()))
        self.edited.emit(self.key, text)

    def _done(self):
        txt = self.edit.text().strip()
        if not txt or self.current():
            self.committed.emit(self.key, self.current())

    def pick(self):
        got = self._pick(self.current() or self.default, self.title, self.window())
        if got:
            self.edit.setText(clean_hex(got))
            self.committed.emit(self.key, clean_hex(got))

    def clear_value(self):
        self.edit.setText("")
        self.committed.emit(self.key, "")


class _Swatch(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        s = round(28 * mgr().base_px / 14)
        self.setFixedSize(s, s)
        self.colour = "#808080"
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, e):
        self.clicked.emit()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setBrush(QColor(self.colour))
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        p.drawRoundedRect(r, 8, 8)
        p.end()


class PreviewCard(QWidget):
    """Mini window drawn with the theme as it would look right now, before it is saved."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme = mgr().theme
        self.setFixedHeight(round(150 * mgr().base_px / 14))
        self._bd = None

    def set_theme(self, theme):
        self.theme = theme
        self._bd = None
        self.update()

    def paintEvent(self, ev):
        th = self.theme
        k = mgr().base_px / 14
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._bd is None:
            ap = mgr().appearance
            self._bd = make_backdrop(th, self.width(), self.height(), self.devicePixelRatioF(), ap.background, ap.dim)
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        p.setClipPath(path)
        p.drawPixmap(self.rect(), self._bd.sharp)
        p.fillRect(QRectF(0, 0, r.width() * 0.2, r.height()), css_color(th.sidebar_tint, th.sidebar_alpha / 255))
        card = QRectF(r.width() * 0.24, 10 * k, r.width() * 0.72, r.height() - 20 * k)
        p.setBrush(css_color(th.panel_tint, th.panel_alpha / 255))
        p.setPen(QPen(css_color(th.border), 1))
        p.drawRoundedRect(card, 10, 10)
        x, y = card.left() + 14 * k, card.top() + 8 * k
        f = mgr().ui_font(1.0, 600)
        p.setFont(f)
        p.setPen(QColor(th.text))
        p.drawText(QRectF(x, y, card.width() - 28 * k, 22 * k), Qt.AlignVCenter, "Caminandes 3: Llamigos")
        f2 = mgr().ui_font(0.85)
        p.setFont(f2)
        p.setPen(QColor(th.text_dim))
        p.drawText(QRectF(x, y + 21 * k, card.width() - 28 * k, 20 * k), Qt.AlignVCenter, "1080p · MP4 · remux, no re-encode")
        # progress bar
        bar = QRectF(x, y + 50 * k, card.width() - 28 * k, 6 * k)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 28))
        p.drawRoundedRect(bar, 3, 3)
        p.setBrush(QColor(th.accent))
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * 0.62, bar.height()), 3, 3)
        # chips + button
        yy = y + 66 * k
        p.setFont(mgr().ui_font(0.78, 700))
        p.setBrush(css_color(th.accent_soft, 1.4))
        p.drawRoundedRect(QRectF(x, yy, 86 * k, 20 * k), 10 * k, 10 * k)
        p.setPen(QColor(th.accent))
        p.drawText(QRectF(x, yy, 86 * k, 20 * k), Qt.AlignCenter, "Downloading")
        bx = card.right() - 14 * k - 104 * k
        g = QColor(th.action)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(bx, yy - 2 * k, 104 * k, 24 * k), 12 * k, 12 * k)
        p.setPen(QColor(th.action_text))
        p.setFont(mgr().ui_font(0.85, 700))
        p.drawText(QRectF(bx, yy - 2 * k, 104 * k, 24 * k), Qt.AlignCenter, "Add to queue")
        p.setClipping(False)
        p.setPen(QPen(css_color(th.border_hot, 0.8), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()


class SettingsPanel(QWidget):
    """Full-window overlay: dims what is behind, shows the rounded panel in the middle."""
    closed = Signal()

    def __init__(self, appearance_changed, parent=None):
        super().__init__(parent)
        self._on_appearance = appearance_changed
        self.pick_colour = default_pick_colour      # tests replace this
        k = mgr().base_px / 14
        self.setAttribute(Qt.WA_StyledBackground, False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(round(40 * k), round(30 * k), round(40 * k), round(40 * k))
        self.panel = GlassPanel("panel", 18)
        self.panel.setMaximumSize(round(1260 * k), round(900 * k))
        self.panel.setMinimumSize(round(860 * k), round(520 * k))
        self.panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        outer.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.panel, 12, Qt.AlignVCenter)
        row.addStretch(1)
        outer.addLayout(row, 100)
        outer.addStretch(1)

        h = QHBoxLayout(self.panel)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        nav = QWidget()
        nav.setFixedWidth(round(220 * k))
        nv = QVBoxLayout(nav)
        nv.setContentsMargins(round(14 * k), round(20 * k), round(10 * k), round(16 * k))
        nv.setSpacing(round(2 * k))
        nv.addWidget(label("Settings", "title"))
        nv.addSpacing(round(10 * k))
        self.stack = QStackedWidget()
        self.nav_buttons: dict[str, NavButton] = {}
        for key, text, icon in SECTIONS:
            b = NavButton(icon, text, compact=True)
            b.clicked.connect(lambda _=False, kk=key: self.show_section(kk))
            self.nav_buttons[key] = b
            nv.addWidget(b)
        nv.addStretch(1)
        nv.addWidget(label(f"TekGrab 0.1.0", "faint"))
        h.addWidget(nav)
        sep = QFrame()
        sep.setFixedWidth(1)
        sep.setStyleSheet(f"background:{mgr().theme.border}; border:none;")
        h.addWidget(sep)
        h.addWidget(self.stack, 1)
        self.pages = {}
        for key, text, _ in SECTIONS:
            w = getattr(self, f"_build_{key}")()
            sa = scrolled(w)
            self.stack.addWidget(sa)
            self.pages[key] = sa

        close = icon_only("close", "Close (Esc)")
        close.setParent(self.panel)
        close.clicked.connect(self.close_panel)
        self._close_btn = close
        self.panel.installEventFilter(self)
        self.show_section("general")

    # ---- section builders -------------------------------------------------
    def _build_general(self):
        return section("General", [
            SettingRow("Save downloads to", "New files go here. Each playlist gets its own folder.", field("C:\\Users\\You\\Downloads\\TekGrab", True, 300)),
            SettingRow("File names", "How saved files are named.", field("%(title)s [%(id)s].%(ext)s", True, 300)),
            SettingRow("Open the folder when a download finishes", "", ToggleSwitch(False)),
            SettingRow("Notify me when downloads finish", "A small Windows notification.", ToggleSwitch(True)),
        ])

    def _build_downloads(self):
        return section("Downloads", [
            SettingRow("Downloads at the same time", "More is faster but uses more of your connection.",
                       SegmentedControl([("1", "1"), ("2", "2"), ("3", "3"), ("4", "4")], "2")),
            SettingRow("Smart Mode", "Pasted links start downloading right away with your last choices.", ToggleSwitch(True)),
            SettingRow("Longest playlist to accept", "Stops a channel link from queueing thousands of videos.", field("200", False, 90)),
            SettingRow("Subtitle languages", "Comma-separated, like en,es.", field("en.*,en", True, 180)),
        ])

    def _build_formats(self):
        return section("Formats", [
            SettingRow("Preferred video format", "Used when you press Add to queue.",
                       SegmentedControl([("mp4", "MP4"), ("mkv", "MKV"), ("webm", "WebM")], "mp4")),
            SettingRow("Preferred audio format", "For Audio-only downloads.", combo(["MP3", "M4A (AAC)", "Opus", "FLAC (lossless)", "WAV"], 0, 190)),
            SettingRow("Make MP4s play everywhere", "Re-encodes to H.264 when the original would not play on older devices.", ToggleSwitch(False)),
            SettingRow("ffmpeg", "The program that joins and converts audio and video.", combo(["Bundled (LGPL)", "Download GPL build", "Choose my own"], 0, 210)),
        ])

    def _build_network(self):
        return section("Network", [
            SettingRow("Proxy", "Leave empty to connect directly.", field("", True, 280)),
            SettingRow("Use my browser's login", "Lets TekGrab save videos that need you to be signed in.",
                       combo(["Off", "Chrome", "Edge", "Firefox", "Brave"], 0, 190)),
        ])

    def _build_advanced(self):
        deno = label("Bundled", chip="accent")
        return section("Advanced", [
            SettingRow("YouTube helper (Deno)", "Needed so YouTube links keep working. It ships inside TekGrab.", deno),
            SettingRow("yt-dlp", "The download engine. Version 2026.12.6.", button("Check for update")),
            SettingRow("Reset all settings", "Puts everything back the way it was on first run.", button("Reset…", "danger")),
        ])

    def _card(self, title: str, hint: str = "") -> tuple[GlassPanel, QVBoxLayout]:
        k = mgr().base_px / 14
        c = GlassPanel("card", 14)
        v = QVBoxLayout(c)
        v.setContentsMargins(round(18 * k), round(14 * k), round(18 * k), round(14 * k))
        v.setSpacing(round(4 * k))
        v.addWidget(label(title, "title"))
        if hint:
            v.addWidget(label(hint, "caption", wrap=True))
        return c, v

    def _build_appearance(self):
        k = mgr().base_px / 14
        ap = mgr().appearance
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(round(28 * k), round(22 * k), round(28 * k), round(20 * k))
        outer.setSpacing(round(12 * k))
        outer.addWidget(label("Appearance", "h2"))
        cols = QHBoxLayout()
        cols.setSpacing(round(18 * k))
        outer.addLayout(cols, 1)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(round(12 * k))
        right.setSpacing(round(12 * k))
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)

        # -- colour theme
        card, v = self._card("Colour theme", "TekTribe themes follow the Colour Doctrine. * marks extras outside it.")
        grid = QGridLayout()
        grid.setSpacing(round(8 * k))
        self.tiles = []
        for i, key in enumerate(THEMES):
            t = ThemeTile(key, key == ap.theme)
            t.clicked.connect(self._pick_theme)
            self.tiles.append(t)
            grid.addWidget(t, i // 4, i % 4)
        grid.setColumnStretch(4, 1)
        v.addSpacing(round(6 * k))
        v.addLayout(grid)
        left.addWidget(card)

        # -- fonts and size (same options as the other TekTribe tools)
        card, v = self._card("Font and size")
        fam = combo([AUTO_FONT] + fonts.installed_families(), 0, 230)
        if ap.font_family:
            i = fam.findText(ap.font_family)
            fam.setCurrentIndex(i if i >= 0 else 0)
        fam.currentIndexChanged.connect(lambda i: self._apply(font_family="" if i == 0 else fam.currentText()))
        size = Stepper(ap.font_size, FONT_SIZE_MIN, FONT_SIZE_MAX)
        size.changed.connect(lambda n: self._apply(font_size=n))
        scale_items = ["Auto"] + [f"{p}%" for p in UI_SCALE_CHOICES]
        sc = combo(scale_items, 0 if not ap.ui_scale else (scale_items.index(f"{ap.ui_scale}%") if f"{ap.ui_scale}%" in scale_items else 0), 110)
        sc.currentIndexChanged.connect(lambda i: self._apply(ui_scale=0 if i == 0 else UI_SCALE_CHOICES[i - 1]))
        screen_pct = round(100 * self.window().devicePixelRatioF())
        rows = [SettingRow("Font", "", fam), SettingRow("Font size (pt)", f"{FONT_SIZE_MIN} to {FONT_SIZE_MAX}, default {FONT_SIZE_DEFAULT}", size),
                SettingRow("UI scale", f"Auto uses this display: {screen_pct}%. Raise it if text is tiny on a 4K screen.", sc, last=True)]
        for r in rows:
            v.addWidget(r)
        left.addWidget(card)

        # -- background / frame
        card, v = self._card("Window")
        bg = ToggleSwitch(ap.background)
        bg.toggled.connect(lambda on: self._apply(background=on))
        dim = QSlider(Qt.Horizontal)
        dim.setRange(0, 100)
        dim.setValue(ap.dim)
        dim.setFixedWidth(round(170 * k))
        dim.setEnabled(ap.background)
        dim.sliderReleased.connect(lambda: self._apply(dim=dim.value()))
        fr = SegmentedControl([("glass", "Slim glass"), ("native", "Windows")], "native" if ap.native_frame else "glass")
        fr.changed.connect(lambda key: self._apply(native_frame=(key == "native")))
        for r in (SettingRow("Background picture", "The gradient behind the glass, made from your colours.", bg),
                  SettingRow("Picture dimming", "", dim),
                  SettingRow("Window frame", "", fr, last=True)):
            v.addWidget(r)
        left.addWidget(card)
        left.addStretch(1)

        # -- custom colours
        card, v = self._card("Custom colours  ·  override the theme", "Leave a field empty to use the theme's colour. Hex like #E08A2E.")
        v.addSpacing(round(6 * k))
        base_theme = THEMES[ap.theme]
        defaults = {"text": base_theme.text, "accent": base_theme.accent, "bg": base_theme.base, "action": base_theme.action}
        self.colour_rows: dict[str, ColourRow] = {}
        for key, title, attr in COLOUR_ROWS:
            row = ColourRow(key, title, getattr(ap, attr), defaults[key], lambda *a: self.pick_colour(*a))
            row.edited.connect(self._colour_typed)
            row.committed.connect(self._colour_committed)
            self.colour_rows[key] = row
            v.addWidget(row)
        v.addSpacing(round(6 * k))
        brow = QHBoxLayout()
        self.reset_colours_btn = button("Reset colours")
        self.reset_colours_btn.clicked.connect(self._reset_colours)
        brow.addWidget(self.reset_colours_btn)
        brow.addStretch(1)
        v.addLayout(brow)
        right.addWidget(card)

        card, v = self._card("Live preview")
        v.addSpacing(round(6 * k))
        self.preview = PreviewCard()
        v.addWidget(self.preview)
        self.notes_label = label("", "caption", wrap=True)
        self.notes_label.setStyleSheet(f"color: {mgr().theme.warn};")
        v.addWidget(self.notes_label)
        right.addWidget(card)
        right.addStretch(1)
        reset_all = button("Reset appearance to defaults", "danger")
        reset_all.clicked.connect(self._reset_all)
        right.addWidget(reset_all, 0, Qt.AlignRight)
        self._refresh_preview()
        return w

    # ---- behaviour ---------------------------------------------------------
    def _pick_theme(self, key: str):
        self._apply(theme=key)

    def _typed_overrides(self) -> dict:
        return {k: r.current() for k, r in self.colour_rows.items()}

    def _refresh_preview(self):
        key = mgr().appearance.theme
        th, notes = build_theme(key, self._typed_overrides())
        self.preview.set_theme(th)
        bad = [r.title for r in self.colour_rows.values() if r.edit.text().strip() and not r.current()]
        if bad:
            notes = notes + ["Not a valid hex colour: " + ", ".join(bad) + " (use #RRGGBB)"]
        self.notes_label.setText("\n".join(notes))

    def _colour_typed(self, key: str, text: str):
        self._refresh_preview()

    def _colour_committed(self, key: str, hex_: str):
        attr = {k: a for k, _, a in COLOUR_ROWS}[key]
        if getattr(mgr().appearance, attr) != hex_:
            self._apply(**{attr: hex_})

    def _reset_colours(self):
        self._apply(custom_text="", custom_accent="", custom_bg="", custom_action="")

    def _reset_all(self):
        d = Appearance()
        self._apply(theme=d.theme, background=d.background, dim=d.dim, font_family=d.font_family, font_size=d.font_size,
                    ui_scale=d.ui_scale, native_frame=d.native_frame, custom_text="", custom_accent="", custom_bg="",
                    custom_action="")

    def _apply(self, **changes):
        self._on_appearance(**changes)

    def show_section(self, key: str):
        for k, b in self.nav_buttons.items():
            b.setChecked(k == key)
        self.stack.setCurrentWidget(self.pages[key])
        self.current = key

    def close_panel(self):
        self.hide()
        self.closed.emit()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_panel()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if not self.panel.geometry().contains(e.position().toPoint()):
            self.close_panel()

    def eventFilter(self, obj, ev):
        if obj is self.panel and ev.type() == QEvent.Resize:
            self._place_close()
        return False

    def resizeEvent(self, e):
        k = mgr().base_px / 14
        want = min(round(860 * k), max(round(520 * k), self.height() - round(90 * k)))
        self.panel.setFixedHeight(want)
        super().resizeEvent(e)
        self._place_close()

    def showEvent(self, e):
        super().showEvent(e)
        self._place_close()
        self.setFocus()

    def _place_close(self):
        b = self._close_btn
        b.move(self.panel.width() - b.width() - 14, 12)
        b.raise_()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), css_color(mgr().theme.scrim))
        p.end()
