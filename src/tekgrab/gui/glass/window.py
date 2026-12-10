"""The glass main window: slim custom title bar, sidebar, pages, settings overlay, update toast."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtWidgets import QApplication, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from ...branding import APP_NAME, APP_VERSION
from ..theme.background import make_backdrop
from ..theme.icons import draw_icon
from ..theme.manager import css_color, manager
from ..theme.palette import Appearance
from ..theme.widgets import GlassPanel, NavButton, TitleBar, label, mgr
from . import mockdata
from .cards import Toast
from .pages import AboutPage, DownloadPage, HistoryPage, QueuePage
from .settings_panel import SettingsPanel

EDGE = 7          # px of invisible resize border around the frameless window
RADIUS = 12       # outer corner radius while not maximised


class Avatar(QWidget):
    def __init__(self, letter: str = "T", parent=None):
        super().__init__(parent)
        self.letter = letter
        s = round(34 * mgr().base_px / 14)
        self.setFixedSize(s, s)

    def paintEvent(self, ev):
        from PySide6.QtGui import QLinearGradient
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(t.action_hover))
        g.setColorAt(1, QColor(t.accent))
        p.setBrush(g)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.drawEllipse(r)
        p.setPen(QColor(t.action_text))
        p.setFont(mgr().ui_font(1.0, 700))
        p.drawText(r, Qt.AlignCenter, self.letter)
        p.end()


class GroupHeader(QWidget):
    """Collapsible group title in the sidebar ('Presets')."""

    def __init__(self, text: str, expanded: bool = True, parent=None):
        super().__init__(parent)
        self.text, self.expanded = text, expanded
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(round(28 * mgr().base_px / 14))
        self.on_toggle = None

    def mousePressEvent(self, e):
        self.expanded = not self.expanded
        self.update()
        if self.on_toggle:
            self.on_toggle(self.expanded)

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        p.setFont(mgr().ui_font(0.8, 700))
        p.setPen(css_color(t.text_faint, 1.2))
        s = mgr().base_px * 0.95
        draw_icon(p, "chevron_down" if self.expanded else "chevron_right", QRectF(14, (self.height() - s) / 2, s, s), css_color(t.text_faint, 1.2), 2.0)
        p.drawText(QRectF(14 + s + 6, 0, self.width(), self.height()), Qt.AlignVCenter, self.text.upper())
        p.end()


class Sidebar(GlassPanel):
    def __init__(self, window: "GlassWindow"):
        super().__init__("sidebar", 0)
        k = mgr().base_px / 14
        self.setFixedWidth(round(204 * k))
        v = QVBoxLayout(self)
        v.setContentsMargins(round(10 * k), round(10 * k), round(10 * k), round(12 * k))
        v.setSpacing(round(2 * k))
        self.buttons: dict[str, NavButton] = {}

        def add(key, icon, text, badge=""):
            b = NavButton(icon, text, badge)
            b.setChecked(False)
            b.clicked.connect(lambda _=False, kk=key: window.navigate(kk))
            self.buttons[key] = b
            v.addWidget(b)

        add("download", "download", "Download")
        add("queue", "queue", "Queue", "5")
        add("history", "history", "History")
        v.addSpacing(round(14 * k))
        gh = GroupHeader("Smart presets")
        v.addWidget(gh)
        group = QWidget()
        gv = QVBoxLayout(group)
        gv.setContentsMargins(0, 0, 0, 0)
        gv.setSpacing(0)
        for text, icon in mockdata.PRESETS:
            b = NavButton(icon, text, compact=True)
            gv.addWidget(b)
        v.addWidget(group)
        gh.on_toggle = group.setVisible
        v.addStretch(1)
        add("settings", "settings", "Settings")
        add("about", "info", "About")
        v.addSpacing(round(8 * k))
        who = QHBoxLayout()
        who.setContentsMargins(round(6 * k), 0, 0, 0)
        who.setSpacing(round(10 * k))
        who.addWidget(Avatar("T"))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label("Local profile", "title"))
        col.addWidget(label(f"v{APP_VERSION} · no account", "faint"))
        who.addLayout(col, 1)
        v.addLayout(who)

    def check(self, key: str):
        for k, b in self.buttons.items():
            b.setChecked(k == key)


class GlassWindow(QWidget):
    PAGES = ("download", "queue", "history", "about")

    def __init__(self, appearance: Appearance | None = None, toast: bool = True):
        super().__init__()
        m = manager()
        if appearance is not None:
            m.appearance = appearance
        m.apply()
        self.backdrop = None
        self._toast_on = toast
        self._edge_cursor = False
        self._settings_open = False
        self._page_key = "download"
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(900, 600)
        self.resize(1280, 800)
        self._apply_frame()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self.refresh_backdrop)
        self._build()
        QShortcut(QKeySequence("Ctrl+,"), self, activated=lambda: self.open_settings())
        QApplication.instance().installEventFilter(self)

    # ---- frame --------------------------------------------------------------
    def _apply_frame(self):
        native = manager().appearance.native_frame
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.FramelessWindowHint, not native)
        self.setAttribute(Qt.WA_TranslucentBackground, not native)
        if was_visible:
            self.show()

    def _radius(self) -> int:
        if manager().appearance.native_frame or self.isMaximized() or self.isFullScreen():
            return 0
        return RADIUS

    # ---- build / rebuild ----------------------------------------------------
    def _build(self):
        k = mgr().base_px / 14
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.titlebar = TitleBar(APP_NAME)
        self.titlebar.setVisible(not manager().appearance.native_frame)
        root.addWidget(self.titlebar)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = Sidebar(self)
        body.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        self.pages = {"download": DownloadPage(), "queue": QueuePage(), "history": HistoryPage(), "about": AboutPage()}
        for p in self.pages.values():
            self.stack.addWidget(p)
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        self.settings_panel = SettingsPanel(self.set_appearance, self)
        self.settings_panel.closed.connect(self._settings_closed)
        self.settings_panel.hide()
        self.toast = Toast("yt-dlp update ready", "Version 2026.12.8 fixes some YouTube links. Update now or later?", self)
        self.toast.setVisible(self._toast_on)
        self.navigate(self._page_key if self._page_key != "settings" else "download")

    def _teardown(self):
        for ch in self.children():
            if isinstance(ch, QWidget):
                ch.setParent(None)
                ch.deleteLater()
        lay = self.layout()
        if lay is not None:
            QWidget().setLayout(lay)

    def set_appearance(self, **changes):
        """Called by the Settings panel. Saves the choice, restyles, and rebuilds the screens."""
        m = manager()
        frame_changed = "native_frame" in changes and changes["native_frame"] != m.appearance.native_frame
        for k, v in changes.items():
            setattr(m.appearance, k, v)
        try:
            m.appearance.save()
        except OSError:
            pass
        QTimer.singleShot(0, lambda: self._restyle(frame_changed))

    def _restyle(self, frame_changed: bool):
        m = manager()
        reopen = self._settings_open
        section = getattr(self.settings_panel, "current", "appearance")
        scroll = self.settings_panel.pages[section].verticalScrollBar().value() if section in self.settings_panel.pages else 0
        m.apply()
        self._teardown()
        if frame_changed:
            self._apply_frame()
        self._build()
        self.backdrop = None
        self.ensure_backdrop()
        if reopen:
            self.open_settings(section)
            QTimer.singleShot(0, lambda: self.settings_panel.pages[section].verticalScrollBar().setValue(scroll))
        self.update()

    # ---- navigation -----------------------------------------------------------
    def navigate(self, key: str):
        if key == "settings":
            self.open_settings()
            return
        self._page_key = key
        self.stack.setCurrentWidget(self.pages[key])
        self.sidebar.check(key)

    def open_settings(self, section: str = "appearance"):
        self._settings_open = True
        self.settings_panel.setGeometry(0, self.titlebar.height() if self.titlebar.isVisible() else 0, self.width(),
                                        self.height() - (self.titlebar.height() if self.titlebar.isVisible() else 0))
        self.settings_panel.show_section(section)
        self.settings_panel.show()
        self.settings_panel.raise_()
        self.toast.raise_()
        self.sidebar.buttons["settings"].setChecked(True)
        self.settings_panel.setFocus()

    def _settings_closed(self):
        self._settings_open = False
        self.sidebar.check(self._page_key)

    # ---- backdrop -----------------------------------------------------------------
    def ensure_backdrop(self):
        if self.backdrop is None or self._timer.isActive():
            self._timer.stop()
            self.refresh_backdrop()

    def refresh_backdrop(self):
        ap = manager().appearance
        self.backdrop = make_backdrop(manager().theme, self.width(), self.height(), self.devicePixelRatioF(), ap.background, ap.dim)
        self.update()

    def paintEvent(self, ev):
        if self.backdrop is None:
            self.refresh_backdrop()
        t = manager().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self._radius()
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        p.setClipPath(path)
        p.drawPixmap(self.rect(), self.backdrop.sharp)
        p.setClipping(False)
        if not manager().appearance.native_frame:
            p.setPen(QPen(css_color(t.border_hot, 0.7), 1))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        p.end()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.backdrop is not None:
            self._timer.start()
        if self._settings_open:
            top = self.titlebar.height() if self.titlebar.isVisible() else 0
            self.settings_panel.setGeometry(0, top, self.width(), self.height() - top)
        self._place_toast()

    def _place_toast(self):
        k = mgr().base_px / 14
        self.toast.adjustSize()
        self.toast.move(self.width() - self.toast.width() - round(28 * k), self.height() - self.toast.height() - round(28 * k))
        self.toast.raise_()

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._place_toast)

    def changeEvent(self, e):
        if e.type() == QEvent.WindowStateChange:
            self.titlebar.sync_state()
            self.update()
        super().changeEvent(e)

    # ---- edge resizing for the frameless window ------------------------------------
    def eventFilter(self, obj: QObject, ev) -> bool:
        if manager().appearance.native_frame or self.isMaximized() or self.isFullScreen() or not self.isVisible():
            return False
        et = ev.type()
        if et not in (QEvent.MouseMove, QEvent.MouseButtonPress) or not isinstance(obj, QWidget) or obj.window() is not self:
            return False
        gp = ev.globalPosition().toPoint()
        lp = self.mapFromGlobal(gp)
        edges = self._edges_at(lp)
        if et == QEvent.MouseMove:
            if edges:
                shape = self._cursor_for(edges)
                if not self._edge_cursor:
                    QGuiApplication.setOverrideCursor(shape)
                    self._edge_cursor = True
                else:
                    QGuiApplication.changeOverrideCursor(shape)
            elif self._edge_cursor:
                QGuiApplication.restoreOverrideCursor()
                self._edge_cursor = False
        elif et == QEvent.MouseButtonPress and edges and ev.button() == Qt.LeftButton:
            h = self.windowHandle()
            if h is not None:
                h.startSystemResize(edges)
                return True
        return False

    def _edges_at(self, p: QPoint) -> Qt.Edges:
        e = Qt.Edges()
        if p.x() <= EDGE:
            e |= Qt.LeftEdge
        if p.x() >= self.width() - EDGE:
            e |= Qt.RightEdge
        if p.y() <= EDGE:
            e |= Qt.TopEdge
        if p.y() >= self.height() - EDGE:
            e |= Qt.BottomEdge
        return e

    @staticmethod
    def _cursor_for(edges: Qt.Edges) -> Qt.CursorShape:
        L, R, T, B = Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge
        if (edges & L and edges & T) or (edges & R and edges & B):
            return Qt.SizeFDiagCursor
        if (edges & R and edges & T) or (edges & L and edges & B):
            return Qt.SizeBDiagCursor
        if edges & (L | R):
            return Qt.SizeHorCursor
        return Qt.SizeVerCursor

    def closeEvent(self, e):
        QApplication.instance().removeEventFilter(self)
        if self._edge_cursor:
            QGuiApplication.restoreOverrideCursor()
            self._edge_cursor = False
        super().closeEvent(e)
