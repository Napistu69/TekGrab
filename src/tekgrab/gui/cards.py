"""TekGrab cards: link bar, download job card, live monitor, engine card. Every number shown is real."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLineEdit, QProgressBar, QVBoxLayout, QWidget

from .. import humanize
from ..jobqueue import CANCELLED, DONE, FAILED, PAUSED, QUEUED, RUNNING, UNSUPPORTED, Job
from .theme.icons import draw_icon
from .theme.layout import pad, px
from .theme.manager import css_color
from .theme.widgets import ElidedLabel, GlassPanel, ThumbWidget, button, ibutton, icon_only, label, mgr, polish
from .thumbs import hue_for


def job_status(job: Job) -> tuple[str, str]:
    """(chip text, chip tone)."""
    if job.state == RUNNING:
        return ("Converting" if job.stage == "converting" else "Downloading"), "accent"
    return {QUEUED: ("Queued", "dim"), PAUSED: ("Paused", "warn"), DONE: ("Done", "accent"),
            FAILED: ("Failed", "danger"), CANCELLED: ("Cancelled", "dim"),
            UNSUPPORTED: ("Not supported", "danger")}.get(job.state, (job.state, "dim"))


def set_chip(lb, text: str, tone: str) -> None:
    lb.setText(text)
    lb.setProperty("chip", tone)
    polish(lb)


class JobCard(GlassPanel):
    """One download. Buttons change with its state: pause / resume / retry, open folder, cancel / remove."""

    def __init__(self, win, job: Job, parent=None):
        super().__init__("card", 14, parent)
        self.win, self.job_id = win, job.id
        lay = QHBoxLayout(self)
        lay.setContentsMargins(pad(15), pad(13), pad(15), pad(13))
        lay.setSpacing(pad(15))
        self.thumb = ThumbWidget(hue_for(job.title), 124, 70, "", job.spec.mode == "audio")
        pm = win.thumb_pixmap(job.url)
        if pm is not None:
            self.thumb.set_pixmap(pm)
        lay.addWidget(self.thumb, 0, Qt.AlignVCenter)
        mid = QVBoxLayout()
        mid.setSpacing(px(3))
        top = QHBoxLayout()
        top.setSpacing(8)
        self.title = ElidedLabel(job.title)
        self.title.setProperty("role", "title")
        self.chip = label("", chip="dim")
        top.addWidget(self.title, 1)
        top.addWidget(self.chip, 0)
        mid.addLayout(top)
        self.detail = label("", "caption")
        mid.addWidget(self.detail)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        mid.addSpacing(px(5))
        mid.addWidget(self.bar)
        foot = QHBoxLayout()
        self.left = label("", "faint")
        self.left.setWordWrap(True)
        self.right = label("", "faint")
        foot.addWidget(self.left, 1)
        foot.addWidget(self.right)
        mid.addLayout(foot)
        lay.addLayout(mid, 1)
        btns = QHBoxLayout()
        btns.setSpacing(4)
        self.btn_main = icon_only("pause", "Pause")
        self.btn_folder = icon_only("folder", "Open folder")
        self.btn_end = icon_only("close", "Cancel")
        for b in (self.btn_main, self.btn_folder, self.btn_end):
            btns.addWidget(b)
        lay.addLayout(btns)
        self.btn_main.clicked.connect(self._main)
        self.btn_folder.clicked.connect(lambda: win.open_job_folder(self.job_id))
        self.btn_end.clicked.connect(self._end)
        self.update_job(job)

    def update_job(self, job: Job) -> None:
        text, tone = job_status(job)
        set_chip(self.chip, text, tone)
        self.title.setText(job.title)
        detail = job.spec.label() + ("  ·  playlist item" if job.in_playlist else "")
        self.detail.setText(detail)
        self.bar.setValue(int(max(0.0, min(1.0, job.fraction)) * 1000) if job.state != DONE else 1000)
        self.bar.setProperty("tone", {PAUSED: "warn", FAILED: "danger", UNSUPPORTED: "danger", QUEUED: "dim",
                                      CANCELLED: "dim"}.get(job.state, ""))
        polish(self.bar)
        if job.state == RUNNING:
            left = f"{job.fraction * 100:.0f}%" + (f"  ·  {job.message}" if job.message else "")
            right = "  ·  ".join(x for x in (humanize.speed(job.speed), humanize.eta(job.eta)) if x)
        elif job.state == DONE:
            left, right = (job.output.name if job.output else "Saved"), ""
        elif job.state in (FAILED, UNSUPPORTED):
            left, right = job.message or "Something went wrong.", ""
        elif job.state == QUEUED:
            left, right = "Waiting for a free slot", ""
        elif job.state == PAUSED:
            left, right = f"Paused at {job.fraction * 100:.0f}%", ""
        else:
            left, right = "Cancelled", ""
        self.left.setText(left)
        self.right.setText(right)
        st = job.state
        if st in (RUNNING, QUEUED):
            self.btn_main.set_icon_name("pause")
            self.btn_main.setToolTip("Pause")
        elif st == PAUSED:
            self.btn_main.set_icon_name("play")
            self.btn_main.setToolTip("Resume")
        elif st in (FAILED, CANCELLED):
            self.btn_main.set_icon_name("retry")
            self.btn_main.setToolTip("Try again")
        self.btn_main.setVisible(st not in (DONE, UNSUPPORTED))
        active = st in (RUNNING, QUEUED, PAUSED)
        self.btn_end.set_icon_name("close" if active else "trash")
        self.btn_end.setToolTip("Cancel" if active else "Remove from the list")

    def _main(self):
        job = self.win.queue.get(self.job_id)
        if job is None:
            return
        if job.state in (RUNNING, QUEUED):
            self.win.queue.pause(job.id)
        elif job.state == PAUSED:
            self.win.queue.resume(job.id)
        elif job.state in (FAILED, CANCELLED):
            self.win.queue.retry(job.id)

    def _end(self):
        job = self.win.queue.get(self.job_id)
        if job is None:
            return
        if job.state in (RUNNING, QUEUED, PAUSED):
            self.win.queue.cancel(job.id)
        else:
            self.win.remove_job(job.id)


class MonitorRow(QWidget):
    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        row = QHBoxLayout()
        row.addWidget(label(name, "dim"))
        row.addStretch(1)
        self.value = label("", "mono")
        row.addWidget(self.value)
        v.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        v.addWidget(self.bar)

    def set(self, text: str, fraction: float | None, tone: str = "") -> None:
        self.value.setText(text)
        self.bar.setVisible(fraction is not None)
        self.bar.setValue(int(max(0.0, min(1.0, fraction or 0.0)) * 1000))
        if self.bar.property("tone") != tone:
            self.bar.setProperty("tone", tone)
            polish(self.bar)


class LiveMonitor(GlassPanel):
    """Measured values only: download speed from the running jobs, slots in use, free space from the disk."""

    def __init__(self, parent=None):
        super().__init__("panel", 16, parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(pad(18), pad(16), pad(18), pad(18))
        v.setSpacing(px(12))
        head = QHBoxLayout()
        head.addWidget(label("Live monitor", "title"))
        head.addStretch(1)
        self.chip = label("Idle", chip="dim")
        head.addWidget(self.chip)
        v.addLayout(head)
        self.speed = MonitorRow("Download speed")
        self.slots = MonitorRow("Download slots in use")
        self.convert = MonitorRow("Converting (ffmpeg)")
        self.space = MonitorRow("Free space")
        for r in (self.speed, self.slots, self.convert, self.space):
            v.addWidget(r)
        self.note = label("Speed bar: compared with the fastest speed this session. Free space: the drive you save to.", "faint", wrap=True)
        v.addWidget(self.note)

    def show_stats(self, s, peak: float) -> None:
        active = s.active
        set_chip(self.chip, f"{active} active" if active else "Idle", "accent" if active else "dim")
        self.speed.set(humanize.speed(s.speed) or "0 B/s", (s.speed / peak) if peak > 0 else 0.0)
        used = s.downloading + s.converting
        self.slots.set(f"{used} of {s.slots}" + (f"  ·  {s.waiting} waiting" if s.waiting else ""), used / max(1, s.slots))
        self.convert.set(f"{s.converting} job" + ("" if s.converting == 1 else "s"), None)
        if s.free is not None and s.total:
            self.space.set(f"{humanize.size(s.free)} of {humanize.size(s.total)}", 1 - s.free / s.total,
                           "warn" if s.free < 2 * 1024 ** 3 else "dim")
        else:
            self.space.set("unknown", None)


class EngineCard(GlassPanel):
    """What TekGrab runs on, read from this computer."""

    def __init__(self, win, parent=None):
        super().__init__("panel", 16, parent)
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(pad(18), pad(16), pad(18), pad(16))
        v.setSpacing(px(9))
        v.addWidget(label("Engine", "title"))
        self.rows = {}
        for key, name in (("ytdlp", "yt-dlp"), ("ffmpeg", "ffmpeg"), ("js", "YouTube helper")):
            row = QHBoxLayout()
            row.addWidget(label(name, "dim"))
            row.addStretch(1)
            chip = label("…", chip="dim")
            row.addWidget(chip)
            self.rows[key] = chip
            v.addLayout(row)
        self.status = label("", "faint", wrap=True)
        v.addWidget(self.status)
        self.update_btn = button("Check for yt-dlp update", "flat")
        self.update_btn.clicked.connect(win.check_ytdlp_update)
        v.addWidget(self.update_btn)
        self.refresh()

    def refresh(self) -> None:
        info = self.win.engine_info()
        for key, (text, ok) in info.items():
            set_chip(self.rows[key], text, "accent" if ok else "warn")
        self.status.setText(self.win.ytdlp_status)
        self.status.setVisible(bool(self.win.ytdlp_status))
        self.update_btn.setEnabled(not self.win.ytdlp_busy)


def mode_rows(mode: int) -> int:
    """Extra rows under the field for each link-bar layout mode."""
    return (0, 1, 2)[mode]


class UrlBar(GlassPanel):
    """Big rounded link bar with the gradient underline.

    One row (field, Paste, Fetch) when there is room. When the page is narrow (large text / UI scale) the field
    takes the full width and Paste and Fetch drop onto a second row under it."""
    fetch = Signal()

    def __init__(self, parent=None):
        super().__init__("field", 999, parent)
        self.underline = True
        self._k = min(mgr().base_px / 14, 2.5)
        self.edit = QLineEdit()
        self.edit.setProperty("bare", True)
        self.edit.setMinimumWidth(px(40))
        self.edit.setPlaceholderText("Paste a video, playlist or channel link")
        self.paste = button("Paste", "flat")
        self.go = ibutton("Fetch", "search", "primary")
        self.paste.keep_full_text = True
        self.go.keep_full_text = True
        self.edit.setTextMargins(round(mgr().base_px * 1.35) + pad(14), 0, 0, 0)     # room for the link icon, grows with the text
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(pad(22), pad(9), pad(12), pad(9))
        self._grid.setHorizontalSpacing(pad(10))
        self._grid.setVerticalSpacing(pad(6))
        self._mode: int | None = None
        self._arrange(0)
        self.go.clicked.connect(self.fetch.emit)
        self.edit.returnPressed.connect(self.fetch.emit)

    def _row_h(self) -> int:
        return max(pad(62), self.edit.sizeHint().height() + 2 * pad(9))     # big text: the field sets the height

    def _arrange(self, mode: int) -> None:
        """0: field, Paste, Fetch in one row. 1: field on top, Paste and Fetch under it.
        2: all three on their own rows (very narrow)."""
        if mode == self._mode:
            return
        self._mode = mode
        for w in (self.edit, self.paste, self.go):
            self._grid.removeWidget(w)
        if getattr(self, "_btn_row", None) is not None:
            row = self._btn_row
            while row.count():
                it = row.takeAt(0)
                if it.widget() is not None:
                    it.widget().setParent(self)
            self._grid.removeItem(row)
            row.deleteLater()
            self._btn_row = None
        if mode == 0:
            self._grid.addWidget(self.edit, 0, 0)
            self._grid.addWidget(self.paste, 0, 1)
            self._grid.addWidget(self.go, 0, 2)
        elif mode == 1:
            self._grid.addWidget(self.edit, 0, 0, 1, 3)
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(self._grid.horizontalSpacing())
            row.addStretch(1)
            row.addWidget(self.paste)
            row.addWidget(self.go)
            self._btn_row = row
            self._grid.addLayout(row, 1, 0, 1, 3)
        else:
            self._grid.addWidget(self.edit, 0, 0, 1, 3)
            self._grid.addWidget(self.paste, 1, 0, 1, 3)
            self._grid.addWidget(self.go, 2, 0, 1, 3)
        self._grid.setColumnStretch(0, 1)
        btn_h = max(self.paste.sizeHint().height(), self.go.sizeHint().height())
        self.setFixedHeight(self._row_h() + mode_rows(mode) * (btn_h + self._grid.verticalSpacing()))
        self.updateGeometry()

    def _mode_for(self, width: int) -> int:
        m = self._grid.contentsMargins()
        side = m.left() + m.right()
        gap = self._grid.horizontalSpacing()
        if width >= side + px(220) + self.paste.sizeHint().width() + self.go.sizeHint().width() + 2 * gap:
            return 0
        # full button labels, never elided: if both buttons side by side would not fit at full width, stack them
        if width >= side + self.paste.sizeHint().width() + self.go.sizeHint().width() + gap:
            return 1
        return 2

    def minimumSizeHint(self):
        from PySide6.QtCore import QSize
        m = self._grid.contentsMargins()
        w = m.left() + m.right() + max(px(40), self.paste.minimumSizeHint().width(), self.go.minimumSizeHint().width())
        return QSize(w, self.height())

    def resizeEvent(self, e):
        self._arrange(self._mode_for(self.width()))
        self.radius = max(8, (self._row_h() - 6) // 2)
        super().resizeEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        sz = mgr().base_px * 1.35
        draw_icon(p, "link", QRectF(self._k * 24, (min(self.height(), self._row_h()) - sz) / 2, sz, sz), css_color(mgr().theme.text_dim), 1.7)
        p.end()
