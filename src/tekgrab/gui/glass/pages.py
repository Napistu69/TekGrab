"""The five screens. Download / Queue / History / About live here; Settings is its own panel (settings_panel.py)."""
from __future__ import annotations

import webbrowser

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from ... import ytdlp_loader
from ...branding import APP_NAME, APP_VERSION
from ..theme.widgets import (AppMark, GlassCombo, GlassPanel, SegmentedControl, ThumbWidget, ToggleSwitch, button,
                             ibutton, icon_only, label, mgr)
from . import mockdata
from .cards import EngineCard, LiveMonitor, QueueCard, UrlBar

GITHUB_URL = "https://github.com/Napistu69/TekGrab"
OVERSEER_URL = "https://overseer.ae"


def scrolled(inner: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.viewport().setAutoFillBackground(False)
    inner.setAutoFillBackground(False)
    sa.setWidget(inner)
    return sa


def centered(inner: QWidget, k: float, max_w: int = 1560) -> QVBoxLayout:
    """Put page content in a column no wider than max_w, centred, so 4K windows don't stretch cards across the screen."""
    outer = QHBoxLayout(inner)
    outer.setContentsMargins(0, 0, 0, 0)
    col = QWidget()
    col.setMaximumWidth(round(max_w * k))
    col.setAutoFillBackground(False)
    outer.addStretch(1)
    outer.addWidget(col, 100)
    outer.addStretch(1)
    root = QVBoxLayout(col)
    return root


def page_margins(k: float):
    return (round(34 * k), round(22 * k), round(34 * k), round(26 * k))


def header(title: str, sub: str, right: QWidget | None = None) -> QHBoxLayout:
    row = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(label(title, "h1"))
    col.addWidget(label(sub, "dim"))
    row.addLayout(col, 1)
    if right is not None:
        row.addWidget(right, 0, Qt.AlignBottom)
    row.setContentsMargins(0, 0, 0, round(10 * mgr().base_px / 14))
    return row


class DownloadPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        k = mgr().base_px / 14
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        sa = scrolled(inner)
        outer.addWidget(sa)
        root = centered(inner, k)
        root.setContentsMargins(*page_margins(k))
        root.setSpacing(round(18 * k))
        root.addLayout(header("Download", "Paste a link. TekGrab picks the best way to save it."))

        cols = QHBoxLayout()
        cols.setSpacing(round(20 * k))
        left = QVBoxLayout()
        left.setSpacing(round(18 * k))
        cols.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(round(16 * k))
        cols.addLayout(right, 0)
        root.addLayout(cols, 1)

        # --- new download
        self.url = UrlBar()
        self.url.edit.setText("https://www.youtube.com/watch?v=SkVqJ1SGeL0")
        left.addWidget(self.url)

        card = GlassPanel("panel", 16)
        cv = QVBoxLayout(card)
        cv.setContentsMargins(round(20 * k), round(18 * k), round(20 * k), round(18 * k))
        cv.setSpacing(round(14 * k))
        prev = QHBoxLayout()
        prev.setSpacing(round(16 * k))
        prev.addWidget(ThumbWidget(150, 168, 94, mockdata.PREVIEW["meta"].split(" · ")[1]), 0, Qt.AlignTop)
        info = QVBoxLayout()
        info.setSpacing(round(4 * k))
        info.addWidget(label(mockdata.PREVIEW["title"], "h2"))
        info.addWidget(label(mockdata.PREVIEW["meta"], "dim"))
        info.addSpacing(round(4 * k))
        plan = label(mockdata.PREVIEW["plan"], "accent", wrap=True)
        info.addWidget(plan)
        info.addStretch(1)
        prev.addLayout(info, 1)
        cv.addLayout(prev)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background:{mgr().theme.border}; border:none;")
        cv.addWidget(line)

        opts = QHBoxLayout()
        opts.setSpacing(round(12 * k))
        self.mode = SegmentedControl([("video", "Video"), ("audio", "Audio")], "video")
        self.container = SegmentedControl([("mp4", "MP4"), ("mkv", "MKV"), ("webm", "WebM")], "mp4")
        self.quality = GlassCombo()
        for t in ("Best available", "8K (4320p)", "4K (2160p)", "1440p", "1080p", "720p", "480p"):
            self.quality.addItem(t)
        self.quality.setCurrentIndex(4)
        self.quality.setMinimumWidth(round(150 * k))
        opts.addWidget(self.mode)
        opts.addWidget(self.container)
        opts.addWidget(self.quality)
        opts.addSpacing(round(6 * k))
        sub_sw = ToggleSwitch(False)
        opts.addWidget(sub_sw)
        opts.addWidget(label("Subtitles", "dim"))
        opts.addSpacing(round(6 * k))
        smart = ToggleSwitch(True)
        opts.addWidget(smart)
        opts.addWidget(label("Smart Mode", "dim"))
        opts.addStretch(1)
        opts.addWidget(ibutton("Add to queue", "download", "primary"))
        cv.addLayout(opts)
        left.addWidget(card)

        # --- queue
        qh = QHBoxLayout()
        qh.addWidget(label("Downloads", "h2"))
        qh.addSpacing(8)
        qh.addWidget(label("2 active · 1 converting · 1 paused", "dim"))
        qh.addStretch(1)
        qh.addWidget(button("Pause all", "flat"))
        qh.addWidget(button("Clear finished", "flat"))
        left.addLayout(qh)
        for job in mockdata.QUEUE:
            left.addWidget(QueueCard(job))
        left.addStretch(1)

        right.addWidget(LiveMonitor())
        right.addWidget(EngineCard())
        saving = GlassPanel("panel", 16)
        sv = QVBoxLayout(saving)
        sv.setContentsMargins(round(18 * k), round(16 * k), round(18 * k), round(16 * k))
        sv.setSpacing(round(8 * k))
        sv.addWidget(label("Saving to", "title"))
        sv.addWidget(label("C:\\Users\\You\\Downloads\\TekGrab", "mono", wrap=True))
        sv.addWidget(ibutton("Open folder", "folder"))
        right.addWidget(saving)
        right.addStretch(1)
        for i in range(right.count()):
            w = right.itemAt(i).widget()
            if w is not None:
                w.setFixedWidth(round(330 * k))


class QueuePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        k = mgr().base_px / 14
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        outer.addWidget(scrolled(inner))
        root = centered(inner, k)
        root.setContentsMargins(*page_margins(k))
        root.setSpacing(round(14 * k))
        root.addLayout(header("Queue", "Everything that is downloading, waiting or paused.",
                              SegmentedControl([("all", "All"), ("active", "Active"), ("paused", "Paused"), ("failed", "Failed")], "all")))
        for job in mockdata.QUEUE:
            root.addWidget(QueueCard(job))
        root.addStretch(1)


class HistoryPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        k = mgr().base_px / 14
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        outer.addWidget(scrolled(inner))
        root = centered(inner, k)
        root.setContentsMargins(*page_margins(k))
        root.setSpacing(round(12 * k))
        root.addLayout(header("History", "Finished downloads. Double-click a row to open its folder.", button("Clear history", "flat")))
        for title, fmt, when, size, hue, audio in mockdata.HISTORY:
            c = GlassPanel("card", 14)
            h = QHBoxLayout(c)
            h.setContentsMargins(round(15 * k), round(11 * k), round(15 * k), round(11 * k))
            h.setSpacing(round(15 * k))
            h.addWidget(ThumbWidget(hue, 96, 54, "", audio))
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(label(title, "title"))
            col.addWidget(label(f"{fmt}  ·  {size}", "caption"))
            h.addLayout(col, 1)
            h.addWidget(label(when, "faint"))
            h.addWidget(label("Done", chip="accent"))
            h.addWidget(icon_only("folder", "Open folder"))
            h.addWidget(icon_only("trash", "Remove from history"))
            root.addWidget(c)
        root.addStretch(1)


class AboutPage(QWidget):
    BUILT_ON = [("yt-dlp", "Unlicense", "Finds and downloads the video"),
                ("ffmpeg", "LGPL, separate program", "Joins and converts audio and video"),
                ("Qt for Python (PySide6)", "LGPL", "Windows and controls you see"),
                ("Deno", "MIT", "Helper that keeps YouTube links working")]

    def __init__(self, parent=None):
        super().__init__(parent)
        k = mgr().base_px / 14
        outer = QVBoxLayout(self)
        outer.setContentsMargins(*page_margins(k))
        outer.addStretch(1)
        wrap = QHBoxLayout()
        wrap.addStretch(1)
        card = GlassPanel("panel", 20)
        card.setFixedWidth(round(780 * k))
        wrap.addWidget(card)
        wrap.addStretch(1)
        outer.addLayout(wrap)
        outer.addStretch(2)
        v = QVBoxLayout(card)
        v.setContentsMargins(round(36 * k), round(32 * k), round(36 * k), round(30 * k))
        v.setSpacing(round(8 * k))
        top = QHBoxLayout()
        top.setSpacing(round(20 * k))
        top.addWidget(AppMark(68), 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(3)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(label(APP_NAME, "h1"))
        row.addWidget(label(f"v{APP_VERSION}", chip="accent"), 0, Qt.AlignVCenter)
        row.addStretch(1)
        col.addLayout(row)
        col.addWidget(label("Open-source video & audio downloader for Windows. MIT licence, no tracking, no account.", "dim", wrap=True))
        top.addLayout(col, 1)
        v.addLayout(top)
        v.addSpacing(round(14 * k))
        v.addWidget(label("BUILT ON", "eyebrow"))
        try:
            ytv = ytdlp_loader.version()
        except Exception:  # noqa: BLE001
            ytv = "?"
        for i, (name, lic, why) in enumerate(self.BUILT_ON):
            r = QHBoxLayout()
            r.setContentsMargins(0, round(7 * k), 0, round(7 * k))
            r.addWidget(label(f"{name} {ytv}" if name == "yt-dlp" else name, "title"))
            r.addStretch(1)
            r.addWidget(label(why, "caption"))
            r.addSpacing(round(14 * k))
            r.addWidget(label(lic, chip="accent"))
            holder = QWidget()
            holder.setLayout(r)
            v.addWidget(holder)
        v.addSpacing(round(6 * k))
        v.addWidget(label("Download only what you have the right to save. DRM-protected media is not supported. "
                          "Full licence texts are in the licenses folder next to the program.", "faint", wrap=True))
        v.addSpacing(round(12 * k))
        row = QHBoxLayout()
        row.setSpacing(10)
        gh = ibutton("GitHub", "link", "primary")
        ov = ibutton("overseer.ae", "link")
        up = ibutton("Check for yt-dlp update", "retry")
        gh.clicked.connect(lambda: webbrowser.open(GITHUB_URL))
        ov.clicked.connect(lambda: webbrowser.open(OVERSEER_URL))
        for b in (gh, ov, up):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
