"""Cards used on the glass screens."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from ..theme.icons import draw_icon
from ..theme.manager import css_color
from ..theme.widgets import (ElidedLabel, GlassPanel, IconButton, ThumbWidget, button, ibutton, icon_only, label, mgr,
                             polish)
from .mockdata import FakeJob

TONES = {"downloading": ("Downloading", "accent", None), "converting": ("Converting", "accent", None),
         "paused": ("Paused", "warn", "warn"), "queued": ("Queued", "dim", "dim"),
         "failed": ("Failed", "danger", "danger"), "done": ("Done", "accent", None)}


class QueueCard(GlassPanel):
    def __init__(self, job: FakeJob, parent=None):
        super().__init__("card", 14, parent)
        k = mgr().base_px / 14
        lay = QHBoxLayout(self)
        lay.setContentsMargins(round(15 * k), round(13 * k), round(15 * k), round(13 * k))
        lay.setSpacing(round(15 * k))
        lay.addWidget(ThumbWidget(job.hue, 124, 70, job.duration, job.audio), 0, Qt.AlignVCenter)

        mid = QVBoxLayout()
        mid.setSpacing(round(3 * k))
        top = QHBoxLayout()
        top.setSpacing(8)
        title = ElidedLabel(job.title)
        title.setProperty("role", "title")
        text, chip, tone = TONES[job.state]
        self.chip = label(text, chip=chip)
        top.addWidget(title, 1)
        top.addWidget(self.chip, 0)
        mid.addLayout(top)
        mid.addWidget(label(job.detail, "caption"))
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(job.percent)
        bar.setTextVisible(False)
        if tone:
            bar.setProperty("tone", tone)
        bar.setFixedHeight(6)
        mid.addSpacing(round(5 * k))
        mid.addWidget(bar)
        foot = QHBoxLayout()
        foot.addWidget(label(f"{job.percent}%  ·  {job.size}" if job.size else "Waiting for a free slot", "faint"))
        foot.addStretch(1)
        right = " · ".join(x for x in (job.speed, job.eta) if x)
        foot.addWidget(label(right, "faint"))
        mid.addLayout(foot)
        lay.addLayout(mid, 1)

        btns = QHBoxLayout()
        btns.setSpacing(4)
        main_icon = {"paused": "play", "queued": "play", "failed": "retry"}.get(job.state, "pause")
        btns.addWidget(icon_only(main_icon, "Pause / resume"))
        btns.addWidget(icon_only("folder", "Open folder"))
        btns.addWidget(icon_only("close", "Cancel"))
        lay.addLayout(btns)


class MonitorRow(QWidget):
    def __init__(self, name: str, value: str, percent: int, tone: str | None = None, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        row = QHBoxLayout()
        row.addWidget(label(name, "dim"))
        row.addStretch(1)
        row.addWidget(label(value, "mono"))
        v.addLayout(row)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(percent)
        bar.setTextVisible(False)
        if tone:
            bar.setProperty("tone", tone)
        v.addWidget(bar)


class LiveMonitor(GlassPanel):
    def __init__(self, parent=None):
        super().__init__("panel", 16, parent)
        k = mgr().base_px / 14
        v = QVBoxLayout(self)
        v.setContentsMargins(round(18 * k), round(16 * k), round(18 * k), round(18 * k))
        v.setSpacing(round(12 * k))
        head = QHBoxLayout()
        head.addWidget(label("Live monitor", "title"))
        head.addStretch(1)
        head.addWidget(label("2 active", chip="accent"))
        v.addLayout(head)
        for args in (("Network", "30.3 MB/s", 72, None), ("Disk write", "29.8 MB/s", 41, None),
                     ("ffmpeg convert", "1 job", 88, None), ("Free space", "412 GB", 22, "dim")):
            v.addWidget(MonitorRow(*args))


class EngineCard(GlassPanel):
    """Shows what TekGrab is running on, in plain words."""

    def __init__(self, parent=None):
        super().__init__("panel", 16, parent)
        k = mgr().base_px / 14
        v = QVBoxLayout(self)
        v.setContentsMargins(round(18 * k), round(16 * k), round(18 * k), round(16 * k))
        v.setSpacing(round(9 * k))
        v.addWidget(label("Engine", "title"))
        for name, val, ok in (("yt-dlp", "2026.12.6", True), ("ffmpeg", "LGPL, bundled", True),
                              ("YouTube helper (Deno)", "bundled", True)):
            row = QHBoxLayout()
            row.addWidget(label(name, "dim"))
            row.addStretch(1)
            row.addWidget(label(val, chip="accent" if ok else "warn"))
            v.addLayout(row)
        v.addSpacing(2)
        v.addWidget(button("Update yt-dlp", "flat"))


class UrlBar(GlassPanel):
    """Big rounded link bar with the gradient underline."""
    fetch = Signal(str)

    def __init__(self, parent=None):
        super().__init__("field", 999, parent)
        self.underline = True
        k = mgr().base_px / 14
        self._k = k
        lay = QHBoxLayout(self)
        lay.setContentsMargins(round(22 * k), round(9 * k), round(12 * k), round(9 * k))
        lay.setSpacing(round(10 * k))
        self.edit = QLineEdit()
        self.edit.setProperty("bare", True)
        self.edit.setPlaceholderText("Paste a video or playlist link, then press Fetch")
        self.edit.setClearButtonEnabled(False)
        lay.addSpacing(round(26 * k))
        lay.addWidget(self.edit, 1)
        lay.addWidget(button("Paste", "flat"))
        self.go = ibutton("Fetch", "search", "primary")
        lay.addWidget(self.go)
        self.setFixedHeight(round(62 * k))
        self.go.clicked.connect(lambda: self.fetch.emit(self.edit.text()))

    def radius_fix(self):
        self.radius = self.height() // 2 - 3

    def resizeEvent(self, e):
        self.radius = max(8, (self.height() - 6) // 2)
        super().resizeEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        sz = mgr().base_px * 1.35
        draw_icon(p, "link", QRectF(self._k * 24, (self.height() - sz) / 2, sz, sz), css_color(mgr().theme.text_dim), 1.7)
        p.end()


class Toast(GlassPanel):
    """Small card in the bottom-right corner, with Later / Update."""
    dismissed = Signal()

    def __init__(self, title: str, body: str, parent=None):
        super().__init__("panel", 14, parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
        k = mgr().base_px / 14
        v = QVBoxLayout(self)
        v.setContentsMargins(round(18 * k), round(15 * k), round(18 * k), round(15 * k))
        v.setSpacing(round(6 * k))
        head = QHBoxLayout()
        head.setSpacing(8)
        dot = label("", chip="accent")
        dot.setFixedSize(round(8 * k), round(8 * k))
        dot.setStyleSheet(f"background:{mgr().theme.accent}; border-radius:{round(4 * k)}px; padding:0; border:none;")
        head.addWidget(dot, 0, Qt.AlignVCenter)
        head.addWidget(label(title, "title"))
        head.addStretch(1)
        v.addLayout(head)
        v.addWidget(label(body, "dim", wrap=True))
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        later = button("Later")
        upd = button("Update", "primary")
        row.addWidget(later)
        row.addWidget(upd)
        v.addSpacing(4)
        v.addLayout(row)
        later.clicked.connect(self._close)
        upd.clicked.connect(self._close)
        self.setFixedWidth(round(330 * k))

    def _close(self):
        self.hide()
        self.dismissed.emit()
