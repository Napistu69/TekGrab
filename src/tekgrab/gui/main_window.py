from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar,
                               QPushButton, QRadioButton, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from .. import engine, ytdlp_loader
from ..branding import APP_NAME, APP_VERSION
from ..ffmpeg import is_gpl_build, locate_ffmpeg
from ..formats import AUDIO_BITRATES, AUDIO_FORMATS, QUALITY_LADDER, VIDEO_CONTAINERS, DrmError
from ..jobqueue import DONE, FAILED, PAUSED, QUEUED, RUNNING, CANCELLED, UNSUPPORTED, JobQueue
from ..settings import Settings, SmartPreset
from ..updater import update_ytdlp
from .settings_dialog import SettingsDialog
from .tasks import QueueBridge, run_task

GITHUB_URL = "https://github.com/Napistu69/TekGrab"
OVERSEER_URL = "https://overseer.ae"

COLS = ["Title", "Output", "Status", "Progress", "Speed", "ETA"]


def about_html() -> str:
    return (f"<b>{APP_NAME} {APP_VERSION}</b><br>Open-source video &amp; audio downloader. MIT licence.<br><br>"
            f"Powered by yt-dlp {ytdlp_loader.version()} (Unlicense) and ffmpeg (LGPL, run as a separate program), "
            "UI by Qt for Python / PySide6 (LGPL).<br><br>"
            f'<a href="{GITHUB_URL}">GitHub: {GITHUB_URL}</a><br>'
            f'<a href="{OVERSEER_URL}">overseer.ae</a><br><br>'
            "Third-party licences: see THIRD_PARTY_NOTICES.md and the <i>licenses</i> folder next to the program."
            "<br><br>Download only content you have the right to save. DRM-protected media is not supported.")


def responsibility_notice_text() -> str:
    return (f"Welcome to {APP_NAME}.\n\n"
            "You're responsible for what you download. Only save media you have the right to save, "
            "and respect each site's terms and copyright.\n\n"
            "DRM-protected content isn't supported.")


def show_responsibility_notice(parent, settings: Settings) -> bool:
    """Show the first-run notice once, then remember it in settings. Returns True if it was shown."""
    if settings.responsibility_notice_seen:
        return False
    QMessageBox.information(parent, f"About using {APP_NAME}", responsibility_notice_text())
    settings.responsibility_notice_seen = True
    settings.save()
    return True


def _enable_links(box: QMessageBox) -> None:
    for label in box.findChildren(QLabel):
        label.setOpenExternalLinks(True)
        label.setTextInteractionFlags(Qt.TextBrowserInteraction)


AUDIO_LABELS = {"mp3": "MP3", "m4a": "M4A (AAC)", "aac": "AAC (raw .aac)", "opus": "Opus", "ogg": "OGG (Vorbis/Opus)",
                "flac": "FLAC (lossless container)", "wav": "WAV (PCM)"}


def _fmt_speed(bps):
    if not bps:
        return ""
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if bps < 1024:
            return f"{bps:.0f} {unit}"
        bps /= 1024
    return f"{bps:.1f} TB/s"


def _fmt_eta(s):
    if s is None:
        return ""
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.settings = settings or Settings.load()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1040, 720)
        self.probe_result: engine.ProbeResult | None = None
        self.bridge = QueueBridge()
        self.bridge.job_changed.connect(self._on_job_changed, Qt.QueuedConnection)
        self.queue = JobQueue(lambda: self.settings, self.bridge)
        self._rows: dict[int, int] = {}
        self._build_ui()
        self._build_menu()
        self._restore_preset(self.settings.last)
        self._update_status_bar()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        central = QWidget()
        root = QVBoxLayout(central)

        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("Paste a video, playlist or channel link")
        self.url.returnPressed.connect(self.on_fetch)
        self.paste_btn = QPushButton("Paste")
        self.paste_btn.clicked.connect(self.on_paste)
        self.fetch_btn = QPushButton("Fetch")
        self.fetch_btn.setDefault(True)
        self.fetch_btn.clicked.connect(self.on_fetch)
        row.addWidget(self.url, 1)
        row.addWidget(self.paste_btn)
        row.addWidget(self.fetch_btn)
        root.addLayout(row)

        opts = QGroupBox("Output")
        ol = QHBoxLayout(opts)
        self.rb_video = QRadioButton("Video")
        self.rb_audio = QRadioButton("Audio only")
        self.rb_video.setChecked(True)
        self.rb_video.toggled.connect(self._mode_changed)
        self.container = QComboBox()
        for c in VIDEO_CONTAINERS:
            self.container.addItem(c.upper(), c)
        self.quality = QComboBox()
        for label, h in QUALITY_LADDER:
            self.quality.addItem(label, h)
        self.audio_fmt = QComboBox()
        for a in AUDIO_FORMATS:
            self.audio_fmt.addItem(AUDIO_LABELS[a], a)
        self.bitrate = QComboBox()
        for b in AUDIO_BITRATES:
            self.bitrate.addItem("Best / original" if b == 0 else f"{b} kbps", b)
        self.bitrate.setToolTip("Used when the audio has to be re-encoded. Remuxed audio keeps the source bitrate.")
        self.subs = QCheckBox("Subtitles (.srt)")
        self.embed = QCheckBox("Embed")
        self.subs.toggled.connect(self.embed.setEnabled)
        self.smart = QCheckBox("Smart Mode")
        self.smart.setToolTip("One click: pasted links download immediately with these remembered settings.")
        self.smart.toggled.connect(self._smart_changed)
        for w in (self.rb_video, self.rb_audio, QLabel("Container"), self.container, QLabel("Quality"), self.quality,
                  QLabel("Audio"), self.audio_fmt, QLabel("Bitrate"), self.bitrate, self.subs, self.embed):
            ol.addWidget(w)
        ol.addStretch(1)
        ol.addWidget(self.smart)
        for w in (self.container, self.quality, self.audio_fmt, self.bitrate):
            w.currentIndexChanged.connect(self._update_plan)
        root.addWidget(opts)

        info = QGroupBox("Link")
        il = QVBoxLayout(info)
        self.title_lbl = QLabel("Paste a link and press Fetch.")
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.plan_lbl = QLabel("")
        self.plan_lbl.setStyleSheet("color: #2a7;")
        self.plan_lbl.setWordWrap(True)
        self.entries = QListWidget()
        self.entries.setVisible(False)
        self.entries.setMaximumHeight(170)
        sel_row = QHBoxLayout()
        self.sel_all = QPushButton("Select all")
        self.sel_none = QPushButton("Select none")
        self.sel_all.clicked.connect(lambda: self._check_all(True))
        self.sel_none.clicked.connect(lambda: self._check_all(False))
        self.add_btn = QPushButton("Add to queue")
        self.add_btn.setEnabled(False)
        self.add_btn.clicked.connect(self.on_add)
        for w in (self.sel_all, self.sel_none):
            w.setVisible(False)
            sel_row.addWidget(w)
        sel_row.addStretch(1)
        sel_row.addWidget(self.add_btn)
        il.addWidget(self.title_lbl)
        il.addWidget(self.plan_lbl)
        il.addWidget(self.entries)
        il.addLayout(sel_row)

        qbox = QGroupBox("Queue")
        ql = QVBoxLayout(qbox)
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in range(1, len(COLS)):
            hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 170)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.doubleClicked.connect(lambda *_: self.on_open_folder())
        ql.addWidget(self.table)
        brow = QHBoxLayout()
        self.btn_pause = QPushButton("Pause")
        self.btn_resume = QPushButton("Resume")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_retry = QPushButton("Retry")
        self.btn_remove = QPushButton("Remove")
        self.btn_folder = QPushButton("Open folder")
        self.btn_clear = QPushButton("Clear finished")
        acts = [(self.btn_pause, self.queue.pause), (self.btn_resume, self.queue.resume), (self.btn_cancel, self.queue.cancel),
                (self.btn_retry, self.queue.retry), (self.btn_remove, self._remove)]
        for b, fn in acts:
            b.clicked.connect(lambda _=False, f=fn: self._for_selected(f))
            brow.addWidget(b)
        brow.addStretch(1)
        self.btn_folder.clicked.connect(self.on_open_folder)
        self.btn_clear.clicked.connect(self._clear_finished)
        brow.addWidget(self.btn_folder)
        brow.addWidget(self.btn_clear)
        ql.addLayout(brow)

        split = QSplitter(Qt.Vertical)
        split.addWidget(info)
        split.addWidget(qbox)
        split.setStretchFactor(1, 1)
        root.addWidget(split, 1)
        self.setCentralWidget(central)
        self._mode_changed()
        self._update_buttons()

    def _build_menu(self):
        m = self.menuBar().addMenu("&File")
        a = QAction("&Settings…", self)
        a.setShortcut(QKeySequence("Ctrl+,"))
        a.triggered.connect(self.on_settings)
        m.addAction(a)
        a = QAction("Open download folder", self)
        a.triggered.connect(lambda: self._open_path(Path(self.settings.output_dir)))
        m.addAction(a)
        m.addSeparator()
        a = QAction("&Quit", self)
        a.setShortcut(QKeySequence.Quit)
        a.triggered.connect(self.close)
        m.addAction(a)
        t = self.menuBar().addMenu("&Tools")
        self.update_act = QAction("Update yt-dlp", self)
        self.update_act.triggered.connect(self.on_update_ytdlp)
        t.addAction(self.update_act)
        h = self.menuBar().addMenu("&Help")
        a = QAction(f"About {APP_NAME}", self)
        a.triggered.connect(self.on_about)
        h.addAction(a)

    def _update_status_bar(self):
        ff = locate_ffmpeg(self.settings.ffmpeg_variant, self.settings.ffmpeg_custom_path)
        if ff:
            try:
                kind = "GPL" if is_gpl_build(ff) else "LGPL"
            except Exception:  # noqa: BLE001
                kind = "?"
            ff_txt = f"ffmpeg: {kind}"
        else:
            ff_txt = "ffmpeg: NOT FOUND"
        overlay = " (updated)" if ytdlp_loader.from_overlay() else ""
        self.statusBar().showMessage(f"yt-dlp {ytdlp_loader.version()}{overlay}   ·   {ff_txt}   ·   saving to {self.settings.output_dir}")

    # ------------------------------------------------------------ options
    def current_spec(self) -> engine.OutputSpec:
        return engine.OutputSpec(
            mode="audio" if self.rb_audio.isChecked() else "video",
            container=self.container.currentData(), max_height=int(self.quality.currentData()),
            audio_format=self.audio_fmt.currentData(), audio_bitrate=int(self.bitrate.currentData()),
            subtitles=self.subs.isChecked(), embed_subtitles=self.subs.isChecked() and self.embed.isChecked())

    def _restore_preset(self, p: SmartPreset):
        (self.rb_audio if p.mode == "audio" else self.rb_video).setChecked(True)
        for combo, val in ((self.container, p.container), (self.quality, p.max_height), (self.audio_fmt, p.audio_format),
                           (self.bitrate, p.audio_bitrate)):
            i = combo.findData(val)
            if i >= 0:
                combo.setCurrentIndex(i)
        self.subs.setChecked(p.subtitles)
        self.embed.setChecked(p.embed_subtitles)
        self.embed.setEnabled(p.subtitles)
        self.smart.setChecked(self.settings.smart_mode)
        self._mode_changed()

    def _remember(self):
        s = self.current_spec()
        self.settings.last = SmartPreset(s.mode, s.container, s.max_height, s.audio_format, s.audio_bitrate,
                                         s.subtitles, s.embed_subtitles)
        self.settings.smart_mode = self.smart.isChecked()
        self.settings.save()

    def _mode_changed(self, *_):
        video = self.rb_video.isChecked()
        self.container.setEnabled(video)
        self.quality.setEnabled(video)
        self.audio_fmt.setEnabled(not video)
        self._update_plan()

    def _smart_changed(self, on):
        self.fetch_btn.setText("Download" if on else "Fetch")
        self.settings.smart_mode = on
        self.settings.save()

    def _update_plan(self, *_):
        if self.probe_result and self.probe_result.kind == "video" and self.probe_result.info:
            self.plan_lbl.setText(engine.plan_summary(self.probe_result.info, self.current_spec(), self.settings))
        elif self.probe_result and self.probe_result.kind == "playlist":
            self.plan_lbl.setText("Each item is matched to your choice; remux when possible, re-encode otherwise.")
        else:
            self.plan_lbl.setText("")

    # ------------------------------------------------------------ actions
    def on_paste(self):
        text = QGuiApplication.clipboard().text().strip()
        if text:
            self.url.setText(text)
            if self.smart.isChecked():
                self.on_fetch()

    def on_fetch(self):
        url = self.url.text().strip()
        if not url:
            return
        self.fetch_btn.setEnabled(False)
        self.add_btn.setEnabled(False)
        self.title_lbl.setText(f"Fetching {url} …")
        self.plan_lbl.setText("")
        self.entries.clear()
        self._show_entries(False)
        smart = self.smart.isChecked()
        run_task(engine.probe, url, self.settings, on_done=lambda r: self._probe_done(r, smart),
                 on_failed=self._probe_failed)

    def _probe_failed(self, exc):
        self.fetch_btn.setEnabled(True)
        self.probe_result = None
        if isinstance(exc, DrmError):
            self.title_lbl.setText(f"⛔ {exc}")
        else:
            self.title_lbl.setText(f"Could not read this link: {exc}")

    def _probe_done(self, r: engine.ProbeResult, smart: bool):
        self.fetch_btn.setEnabled(True)
        self.probe_result = r
        if r.kind == "playlist":
            self.title_lbl.setText(f"<b>{_esc(r.title)}</b> — playlist/channel with {len(r.entries)} items")
            for e in r.entries:
                it = QListWidgetItem(e.title)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked)
                it.setData(Qt.UserRole, e)
                self.entries.addItem(it)
            self._show_entries(True)
        else:
            dur = f" · {_fmt_eta(r.duration)}" if r.duration else ""
            by = f" · {_esc(r.uploader)}" if r.uploader else ""
            hs = ", ".join(f"{h}p" for h in r.heights[:10]) or "n/a"
            self.title_lbl.setText(f"<b>{_esc(r.title)}</b>{by}{dur}<br>Available video heights: {hs}")
        self.add_btn.setEnabled(True)
        self._update_plan()
        if smart:
            self.on_add()

    def on_add(self):
        r = self.probe_result
        if not r:
            return
        spec = self.current_spec()
        self._remember()
        if r.kind == "playlist":
            for i in range(self.entries.count()):
                it = self.entries.item(i)
                if it.checkState() == Qt.Checked:
                    e = it.data(Qt.UserRole)
                    self._add_job(e.url, spec, e.title, True)
        else:
            self._add_job(r.url, spec, r.title, False)
        self.url.clear()

    def _add_job(self, url, spec, title, in_playlist):
        job = self.queue.add(url, spec, title, in_playlist)
        self._on_job_changed(job.id)

    def _show_entries(self, on: bool):
        for w in (self.entries, self.sel_all, self.sel_none):
            w.setVisible(on)

    def _check_all(self, on: bool):
        for i in range(self.entries.count()):
            self.entries.item(i).setCheckState(Qt.Checked if on else Qt.Unchecked)

    # ------------------------------------------------------------ queue view
    def _on_job_changed(self, job_id: int):
        job = self.queue.get(job_id)
        if job is None:
            return
        row = self._rows.get(job_id)
        if row is None:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self._rows[job_id] = row
            bar = QProgressBar()
            bar.setRange(0, 1000)
            bar.setTextVisible(True)
            self.table.setCellWidget(row, 3, bar)
            for c in (0, 1, 2, 4, 5):
                self.table.setItem(row, c, QTableWidgetItem(""))
            self.table.item(row, 0).setData(Qt.UserRole, job_id)
        self.table.item(row, 0).setText(job.title)
        self.table.item(row, 1).setText(job.spec.label())
        status = job.state
        if job.state == RUNNING and job.stage == "converting":
            status = "Converting"
        elif job.state == RUNNING and job.stage == "downloading":
            status = "Downloading"
        self.table.item(row, 2).setText(status)
        self.table.item(row, 2).setToolTip(job.message)
        self.table.item(row, 0).setToolTip(job.message or job.url)
        bar: QProgressBar = self.table.cellWidget(row, 3)
        bar.setValue(int(job.fraction * 1000))
        bar.setFormat(f"{job.fraction * 100:.0f}%")
        self.table.item(row, 4).setText(_fmt_speed(job.speed) if job.state == RUNNING else "")
        self.table.item(row, 5).setText(_fmt_eta(job.eta) if job.state == RUNNING else "")
        if job.state == UNSUPPORTED:
            self.statusBar().showMessage(job.message, 10000)
        self._update_buttons()

    def _selected_ids(self) -> list[int]:
        rows = {i.row() for i in self.table.selectedIndexes()}
        return [self.table.item(r, 0).data(Qt.UserRole) for r in sorted(rows)]

    def _for_selected(self, fn):
        for jid in self._selected_ids():
            fn(jid)
        self._update_buttons()

    def _update_buttons(self):
        states = {self.queue.get(j).state for j in self._selected_ids() if self.queue.get(j)}
        self.btn_pause.setEnabled(bool(states & {QUEUED, RUNNING}))
        self.btn_resume.setEnabled(PAUSED in states)
        self.btn_cancel.setEnabled(bool(states & {QUEUED, RUNNING, PAUSED}))
        self.btn_retry.setEnabled(bool(states & {FAILED, CANCELLED}))
        self.btn_remove.setEnabled(bool(states - {QUEUED, RUNNING}))

    def _rebuild_table(self):
        self.table.setRowCount(0)
        self._rows.clear()
        for job in self.queue.jobs():
            self._on_job_changed(job.id)

    def _remove(self, job_id):
        self.queue.remove(job_id)
        self._rebuild_table()

    def _clear_finished(self):
        self.queue.clear_finished()
        self._rebuild_table()

    def on_open_folder(self):
        ids = self._selected_ids()
        job = self.queue.get(ids[0]) if ids else None
        target = job.output.parent if job and job.state == DONE and job.output else Path(self.settings.output_dir)
        self._open_path(target)

    def _open_path(self, p: Path):
        p.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(str(p))  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    # ------------------------------------------------------------ dialogs
    def on_settings(self):
        dlg = SettingsDialog(self.settings, self)
        if dlg.exec():
            dlg.apply().save()
            self._update_status_bar()

    def on_update_ytdlp(self):
        self.update_act.setEnabled(False)
        self.statusBar().showMessage("Checking for a newer yt-dlp…")

        def done(msg):
            self.update_act.setEnabled(True)
            QMessageBox.information(self, "yt-dlp", msg)
            self._update_status_bar()

        def failed(exc):
            self.update_act.setEnabled(True)
            QMessageBox.warning(self, "yt-dlp", f"Update failed: {exc}")
            self._update_status_bar()

        run_task(update_ytdlp, ytdlp_loader.version(), on_done=done, on_failed=failed)

    def on_about(self):
        box = QMessageBox(self)
        box.setWindowTitle(f"About {APP_NAME}")
        box.setIcon(QMessageBox.Information)
        box.setTextFormat(Qt.RichText)
        box.setText(about_html())
        _enable_links(box)
        box.exec()

    def closeEvent(self, event):
        running = [j for j in self.queue.jobs() if j.state == RUNNING]
        if running and QMessageBox.question(self, APP_NAME, f"{len(running)} download(s) running. Pause them and quit?") != QMessageBox.Yes:
            event.ignore()
            return
        for j in running:
            self.queue.pause(j.id)
        self._remember()
        event.accept()


def _esc(s) -> str:
    return (str(s) if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
