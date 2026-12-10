"""Settings as a rounded glass panel floating over a dimmed screen, with a nav list on the left."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLineEdit, QSizePolicy, QSlider, QStackedWidget, QVBoxLayout, QWidget)

from ..theme.manager import css_color, manager
from ..theme.palette import THEMES, Appearance
from ..theme.background import make_backdrop
from ..theme.widgets import (GlassCombo, GlassPanel, NavButton, SegmentedControl, ToggleSwitch, button, ibutton, icon_only,
                             label, mgr)
from .pages import scrolled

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
        self.setFixedSize(round(214 * k), round(138 * k))
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        dpr = self.devicePixelRatioF()
        self._bd = make_backdrop(self.theme, 214, 100, dpr, True, 35)

    def mousePressEvent(self, e):
        self.clicked.emit(self.key)

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        k = mgr().base_px / 14
        prev = QRectF(2, 2, self.width() - 4, self.height() - 4 - round(28 * k))
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(prev, 12, 12)
        p.save()
        p.setClipPath(path)
        p.drawPixmap(prev, self._bd.sharp, QRectF(0, 0, self._bd.sharp.width(), self._bd.sharp.height()))
        # a tiny sketch of the window: sidebar + two cards
        th = self.theme
        p.fillRect(QRectF(prev.left(), prev.top(), prev.width() * 0.22, prev.height()), css_color(th.sidebar_tint, 0.75))
        p.setPen(Qt.NoPen)
        for i in range(2):
            p.setBrush(css_color(th.panel_tint, 0.62))
            p.setPen(QPen(css_color(th.border), 1))
            p.drawRoundedRect(QRectF(prev.left() + prev.width() * 0.27, prev.top() + 12 + i * (prev.height() * 0.36), prev.width() * 0.66,
                                     prev.height() * 0.30), 7, 7)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th.accent))
        p.drawRoundedRect(QRectF(prev.left() + prev.width() * 0.60, prev.top() + prev.height() * 0.70, prev.width() * 0.26, 9), 4.5, 4.5)
        p.restore()
        border = QColor(t.accent) if self.selected else css_color(t.border_hot if self.underMouse() else t.border)
        p.setPen(QPen(border, 2 if self.selected else 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(prev, 12, 12)
        p.setFont(mgr().ui_font(0.96, 600))
        p.setPen(QColor(t.text))
        p.drawText(QRectF(2, prev.bottom() + 4, self.width() - 4, round(24 * k)), Qt.AlignLeft | Qt.AlignVCenter, self.theme.label)
        if self.selected:
            from ..theme.icons import draw_icon
            r = round(11 * k)
            c = QRectF(prev.right() - 12 - 2 * r, prev.top() + 10, 2 * r, 2 * r)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.accent))
            p.drawEllipse(c)
            draw_icon(p, "check", c.adjusted(4, 4, -4, -4), QColor(t.accent_text), 2.6)
        p.end()


class SettingsPanel(QWidget):
    """Full-window overlay: dims what is behind, shows the rounded panel in the middle."""
    closed = Signal()

    def __init__(self, appearance_changed, parent=None):
        super().__init__(parent)
        self._on_appearance = appearance_changed
        k = mgr().base_px / 14
        self.setAttribute(Qt.WA_StyledBackground, False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(round(40 * k), round(30 * k), round(40 * k), round(40 * k))
        self.panel = GlassPanel("panel", 18)
        self.panel.setMaximumSize(round(1040 * k), round(760 * k))
        self.panel.setMinimumSize(round(760 * k), round(480 * k))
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

    def _build_appearance(self):
        k = mgr().base_px / 14
        ap = mgr().appearance
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(round(30 * k), round(26 * k), round(30 * k), round(20 * k))
        v.setSpacing(0)
        v.addWidget(label("Appearance", "h2"))
        v.addSpacing(round(16 * k))
        v.addWidget(label("Theme", "title"))
        v.addSpacing(round(3 * k))
        v.addWidget(label("Both themes use frosted glass; pick the colour mood.", "caption"))
        v.addSpacing(round(12 * k))
        tiles = QHBoxLayout()
        tiles.setSpacing(round(16 * k))
        self.tiles = []
        for key in THEMES:
            t = ThemeTile(key, key == ap.theme)
            t.clicked.connect(self._pick_theme)
            self.tiles.append(t)
            tiles.addWidget(t)
        tiles.addStretch(1)
        v.addLayout(tiles)
        v.addSpacing(round(10 * k))

        bg = ToggleSwitch(ap.background)
        bg.toggled.connect(lambda on: self._apply(background=on))
        dim = QSlider(Qt.Horizontal)
        dim.setRange(0, 100)
        dim.setValue(ap.dim)
        dim.setFixedWidth(round(200 * k))
        dim.setEnabled(ap.background)
        dim.sliderReleased.connect(lambda: self._apply(dim=dim.value()))
        fs = SegmentedControl([("small", "Small"), ("medium", "Medium"), ("large", "Large")], ap.font_size)
        fs.changed.connect(lambda key: self._apply(font_size=key))
        fr = SegmentedControl([("glass", "Slim glass"), ("native", "Windows")], "native" if ap.native_frame else "glass")
        fr.changed.connect(lambda key: self._apply(native_frame=(key == "native")))
        for r in (SettingRow("Background picture", "A soft picture behind the glass. Off gives a plain dark surface.", bg),
                  SettingRow("Picture dimming", "Darker is easier on the eyes.", dim),
                  SettingRow("Text size", "Everything scales together.", fs),
                  SettingRow("Window frame", "Slim glass title bar, or the standard Windows one.", fr, last=True)):
            v.addWidget(r)
        v.addStretch(1)
        return w

    # ---- behaviour ---------------------------------------------------------
    def _pick_theme(self, key: str):
        self._apply(theme=key)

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
        want = min(round(720 * k), max(round(480 * k), self.height() - round(90 * k)))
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
