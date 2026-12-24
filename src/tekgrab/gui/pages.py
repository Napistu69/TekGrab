"""TekGrab screens: Download, Queue, History, About. Each draws itself from the window's state, so a look change
(which rebuilds every widget) loses nothing."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt

from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from .. import humanize, paths, ytdlp_loader
from ..branding import APP_NAME, APP_VERSION, URL_GITHUB, URL_OVERSEER
from ..formats import AUDIO_BITRATES, AUDIO_FORMATS, QUALITY_LADDER, VIDEO_CONTAINERS, DrmError
from ..jobqueue import ACTIVE, FAILED, PAUSED, UNSUPPORTED
from .cards import EngineCard, JobCard, LiveMonitor, UrlBar, set_chip
from .theme.flowlayout import FlowLayout
from .theme.layout import FlowColumns, SideBySide, header, hline, k as scale_k, pad, px, scroll_page
from .theme.band import BandLabel, band_row
from .theme.widgets import ShrinkLabel, mgr
from .theme.brand import AppLogo, SplitTitle

TITLE_ROLES = ("accent", "action")
THEME_TITLE_ROLES = {"jungle": ("action", "text")}   # Jungle: "Tek" in spring green #00FF7F, "Grab" in white


def title_roles() -> tuple[str, str]:
    return THEME_TITLE_ROLES.get(mgr().appearance.theme, TITLE_ROLES)
from .theme.widgets import (AppMark, ElidedLabel, GlassCombo, GlassPanel, SegmentedControl, ThumbWidget, ToggleSwitch,
                            button, ibutton, icon_only, label)
from .thumbs import hue_for

AUDIO_LABELS = {"mp3": "MP3", "m4a": "M4A (AAC)", "aac": "AAC (raw .aac)", "opus": "Opus", "ogg": "OGG (Vorbis/Opus)",
                "flac": "FLAC (lossless)", "wav": "WAV (PCM)"}


def _combo(items, current, width=150) -> GlassCombo:
    c = GlassCombo()
    for text, data in items:
        c.addItem(text, data)
    i = c.findData(current)
    c.setCurrentIndex(i if i >= 0 else 0)
    c.setMinimumWidth(min(px(width), pad(width)))
    return c


class JobList(QWidget):
    """A column of JobCards kept in step with the queue."""

    def __init__(self, win, filter_fn=None, empty_text="", parent=None):
        super().__init__(parent)
        self.win, self.filter_fn = win, filter_fn or (lambda j: True)
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(px(10))
        self.cards: dict[int, JobCard] = {}
        self.empty = BandLabel(empty_text)
        self.empty.setProperty("role", "dim")
        self.empty.setWordWrap(True)      # as the ordinary dim labels do
        self.v.addWidget(self.empty)
        self.sync()

    def sync(self):
        jobs = [j for j in self.win.queue.jobs() if self.filter_fn(j)]
        keep = {j.id for j in jobs}
        for jid in list(self.cards):
            if jid not in keep:
                c = self.cards.pop(jid)
                c.setParent(None)
                c.deleteLater()
        for j in jobs:
            if j.id in self.cards:
                self.cards[j.id].update_job(j)
            else:
                c = JobCard(self.win, j)
                self.cards[j.id] = c
                self.v.addWidget(c)
        self.empty.setVisible(not jobs and bool(self.empty.text()))

    def update_job(self, job):
        if (job.id in self.cards) != self.filter_fn(job) or job.id not in self.cards:
            self.sync()
        else:
            self.cards[job.id].update_job(job)


class DownloadPage(QWidget):
    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        root = scroll_page(self, 18)
        root.addWidget(header("Download", f"Paste a link. {APP_NAME} picks the best way to save it."))
        cols = FlowColumns(2, spacing=20, min_col_width=420)
        left, right = cols.columns
        left.setSpacing(px(18))
        right.setSpacing(px(16))
        root.addWidget(cols, 1)

        self.url = UrlBar()
        self.url.edit.setText(win.url_text)
        self.url.edit.textChanged.connect(lambda t: setattr(win, "url_text", t))
        self.url.fetch.connect(win.on_fetch)
        self.url.paste.clicked.connect(win.on_paste)
        left.addWidget(self.url)

        card = GlassPanel("panel", 16)
        cv = QVBoxLayout(card)
        cv.setContentsMargins(pad(20), pad(18), pad(20), pad(18))
        cv.setSpacing(px(12))
        self.thumb = ThumbWidget(hue_for(""), 168, 94)
        info_holder = QWidget()
        info = QVBoxLayout(info_holder)
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(px(4))
        self.title = label("", "h2", wrap=True)
        self.meta = label("", "dim", wrap=True)
        self.plan = label("", "accent", wrap=True)
        self.status_chip = label("", chip="danger")
        info.addWidget(self.title)
        info.addWidget(self.meta)
        info.addSpacing(px(4))
        info.addWidget(self.status_chip, 0, Qt.AlignLeft)
        info.addWidget(self.plan)
        info.addStretch(1)
        cv.addWidget(SideBySide(self.thumb, info_holder, min_main=220))
        self.entries = QListWidget()
        self.entries.setMaximumHeight(px(200))
        self.entries.itemChanged.connect(self._entry_toggled)
        cv.addWidget(self.entries)
        sel = FlowLayout(spacing=px(8))
        self.sel_all = button("Select all", "flat")
        self.sel_none = button("Select none", "flat")
        self.sel_all.clicked.connect(lambda: self._check_all(True))
        self.sel_none.clicked.connect(lambda: self._check_all(False))
        sel.addWidget(self.sel_all)
        sel.addWidget(self.sel_none)
        self.sel_row = QWidget()
        self.sel_row.setLayout(sel)
        sel.setContentsMargins(0, 0, 0, 0)
        cv.addWidget(self.sel_row)
        cv.addWidget(hline())

        c = win.choice
        opts = FlowLayout(spacing=px(10))
        self.mode = SegmentedControl([("video", "Video"), ("audio", "Audio")], c.mode)
        self.container = SegmentedControl([(x, x.upper().replace("WEBM", "WebM")) for x in VIDEO_CONTAINERS], c.container)
        self.quality = _combo(QUALITY_LADDER, c.max_height, 150)
        self.audio_fmt = _combo([(AUDIO_LABELS[a], a) for a in AUDIO_FORMATS], c.audio_format, 150)
        self.bitrate = _combo([("Best / original" if b == 0 else f"{b} kbps", b) for b in AUDIO_BITRATES], c.audio_bitrate, 140)
        self.bitrate.setToolTip("Used when audio has to be re-encoded. Copied audio keeps its own bitrate.")
        for w in (self.mode, self.container, self.quality, self.audio_fmt, self.bitrate):
            opts.addWidget(w)
        opts.addStretch(1)
        cv.addLayout(opts)
        opts2 = FlowLayout(spacing=px(8))
        opts2.setSpacing(px(8))
        self.subs = ToggleSwitch(c.subtitles)
        self.embed = ToggleSwitch(c.embed_subtitles)
        self.smart = ToggleSwitch(win.settings.smart_mode)
        self.smart.setToolTip("Pasted links download straight away with these choices.")
        for sw, text in ((self.subs, "Subtitles"), (self.embed, "Embed in video"), (self.smart, "Smart Mode")):
            opts2.addWidget(sw)
            opts2.addWidget(label(text, "dim"))
            opts2.addSpacing(px(8))
        opts2.addStretch(1)
        self.save_preset = button("Save as preset", "flat")
        self.save_preset.clicked.connect(win.save_current_as_preset)
        opts2.addWidget(self.save_preset)
        self.add_btn = ibutton("Add to queue", "download", "primary")
        self.add_btn.clicked.connect(win.on_add)
        opts2.addWidget(self.add_btn)
        cv.addLayout(opts2)
        left.addWidget(card)

        self.mode.changed.connect(lambda _: self._choice_changed())
        self.container.changed.connect(lambda _: self._choice_changed())
        for w in (self.quality, self.audio_fmt, self.bitrate):
            w.currentIndexChanged.connect(lambda _=0: self._choice_changed())
        self.subs.toggled.connect(lambda _: self._choice_changed())
        self.embed.toggled.connect(lambda _: self._choice_changed())
        self.smart.toggled.connect(win.set_smart)

        qh = FlowLayout(spacing=px(8))
        qh.addWidget(label("Downloads", "h2"))
        qh.addSpacing(8)
        self.counts = label("", "dim")
        qh.addWidget(self.counts)
        qh.addStretch(1)
        pause_all = button("Pause all", "flat")
        pause_all.clicked.connect(win.pause_all)
        clear = button("Clear finished", "flat")
        clear.clicked.connect(win.clear_finished)
        qh.addWidget(pause_all)
        qh.addWidget(clear)
        qh_host = band_row(QWidget())
        qh_host.setLayout(qh)
        qh.setContentsMargins(0, 0, 0, 0)     # same place as when the row sat straight in its page
        left.addWidget(qh_host)
        self.jobs = JobList(win, empty_text="Nothing downloading yet. Fetch a link, then press Add to queue.")
        left.addWidget(self.jobs)
        left.addStretch(1)

        self.monitor = LiveMonitor()
        self.engine = EngineCard(win)
        saving = GlassPanel("panel", 16)
        sv = QVBoxLayout(saving)
        sv.setContentsMargins(pad(18), pad(16), pad(18), pad(16))
        sv.setSpacing(px(8))
        sv.addWidget(label("Saving to", "title"))
        self.out_dir = ElidedLabel("", mode=Qt.ElideMiddle)
        self.out_dir.setProperty("role", "mono")
        sv.addWidget(self.out_dir)
        brow = FlowLayout(spacing=px(8))
        of = ibutton("Open folder", "folder")
        of.clicked.connect(win.open_output_folder)
        ch = button("Change…", "flat")
        ch.clicked.connect(win.choose_output_folder)
        brow.addWidget(of)
        brow.addWidget(ch)
        sv.addLayout(brow)
        for w in (self.monitor, self.engine, saving):
            right.addWidget(w)          # fills its column; the column stacks under the left one when narrow
        right.addStretch(1)
        self.refresh()

    # ---- state -> widgets
    def refresh(self):
        self.render_probe()
        self.render_settings()
        self.render_counts()

    def render_settings(self):
        w = self.win
        self.out_dir.setText(w.settings.output_dir)
        self.smart.blockSignals(True)
        self.smart.setChecked(w.settings.smart_mode)
        self.smart.blockSignals(False)
        self.url.go.setLabel("Download" if w.settings.smart_mode else "Fetch")

    def apply_choice(self):
        """Put the window's current choice into the controls (after a preset is picked)."""
        c = self.win.choice
        widgets = (self.quality, self.audio_fmt, self.bitrate, self.subs, self.embed)
        for x in widgets:
            x.blockSignals(True)
        self.mode.set_current(c.mode)
        self.container.set_current(c.container)
        for combo, val in ((self.quality, c.max_height), (self.audio_fmt, c.audio_format), (self.bitrate, c.audio_bitrate)):
            i = combo.findData(val)
            if i >= 0:
                combo.setCurrentIndex(i)
        self.subs.setChecked(c.subtitles)
        self.embed.setChecked(c.embed_subtitles)
        for x in widgets:
            x.blockSignals(False)
        self._sync_enabled()
        self.render_plan()

    def _choice_changed(self):
        c = self.win.choice
        c.mode = self.mode.current
        c.container = self.container.current
        c.max_height = int(self.quality.currentData())
        c.audio_format = self.audio_fmt.currentData()
        c.audio_bitrate = int(self.bitrate.currentData())
        c.subtitles = self.subs.isChecked()
        c.embed_subtitles = self.subs.isChecked() and self.embed.isChecked()
        self._sync_enabled()
        self.render_plan()

    def _sync_enabled(self):
        video = self.mode.current == "video"
        self.container.setVisible(video)
        self.quality.setVisible(video)
        self.audio_fmt.setVisible(not video)
        self.embed.setEnabled(self.subs.isChecked() and video)

    def render_plan(self):
        self.plan.setText(self.win.plan_text())
        self.plan.setVisible(bool(self.plan.text()))

    def render_probe(self):
        w = self.win
        r = w.probe
        self.status_chip.setVisible(False)
        self.entries.setVisible(False)
        self.sel_row.setVisible(False)
        self.thumb.set_pixmap(None)
        if w.fetching:
            self.title.setText("Reading the link…")
            self.meta.setText(w.url_text)
        elif w.probe_error:
            self.title.setText("Can't download this link")
            drm = isinstance(w.probe_error_exc, DrmError)
            set_chip(self.status_chip, "Not supported" if drm else "Error", "danger")
            self.status_chip.setVisible(True)
            self.meta.setText(w.probe_error)
        elif r is None:
            self.title.setText("No link yet")
            self.meta.setText("Paste a video, playlist or channel link above and press Fetch. "
                              "Choose Video or Audio below; the plan shows whether it will be copied as-is or converted.")
        elif r.kind == "playlist":
            self.title.setText(r.title)
            self.meta.setText(f"Playlist or channel · {len(r.entries)} items · tick the ones you want")
            self.entries.blockSignals(True)
            self.entries.clear()
            for i, e in enumerate(r.entries):
                it = QListWidgetItem(e.title + (f"   ({humanize.clock(e.duration)})" if e.duration else ""))
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked if w.entry_checked[i] else Qt.Unchecked)
                self.entries.addItem(it)
            self.entries.blockSignals(False)
            self.entries.setVisible(True)
            self.sel_row.setVisible(True)
        else:
            self.title.setText(r.title)
            bits = [x for x in (r.uploader, humanize.clock(r.duration) if r.duration else "") if x]
            hs = ", ".join(f"{h}p" for h in r.heights[:8])
            bits.append(f"video sizes: {hs}" if hs else "video size not listed by the site")
            self.meta.setText("  ·  ".join(bits))
            pm = w.thumb_pixmap(r.url)
            if pm is not None:
                self.thumb.set_pixmap(pm)
        self.thumb.hue = hue_for(r.title if r else "")
        self.thumb.audio = w.choice.mode == "audio"
        self.add_btn.setEnabled(r is not None and not w.fetching)
        self.url.go.setEnabled(not w.fetching)
        self._sync_enabled()
        self.render_plan()

    def render_counts(self):
        jobs = self.win.queue.jobs()
        run = sum(1 for j in jobs if j.state in ACTIVE)
        paused = sum(1 for j in jobs if j.state == PAUSED)
        self.counts.setText(f"{run} active · {paused} paused" if jobs else "")

    def _entry_toggled(self, item):
        self.win.entry_checked[self.entries.row(item)] = item.checkState() == Qt.Checked

    def _check_all(self, on: bool):
        self.win.entry_checked = [on] * len(self.win.entry_checked)
        self.render_probe()


QUEUE_FILTERS = {"all": lambda j: True, "active": lambda j: j.state in ACTIVE, "paused": lambda j: j.state == PAUSED,
                 "failed": lambda j: j.state in (FAILED, UNSUPPORTED)}


class QueuePage(QWidget):
    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        root = scroll_page(self, 14)
        seg = SegmentedControl([("all", "All"), ("active", "Active"), ("paused", "Paused"), ("failed", "Failed")],
                               win.queue_filter)
        seg.changed.connect(self._filter)
        root.addWidget(header("Queue", "Everything downloading, waiting, paused or finished in this session.", seg))
        row = FlowLayout(spacing=px(8))
        for text, fn in (("Pause all", win.pause_all), ("Resume all", win.resume_all), ("Clear finished", win.clear_finished)):
            b = button(text, "flat")
            b.clicked.connect(fn)
            row.addWidget(b)
        row_host = band_row(QWidget())
        row_host.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)     # same place as when the row sat straight in its page
        root.addWidget(row_host)
        self.jobs = JobList(win, QUEUE_FILTERS[win.queue_filter], "Nothing here.")
        root.addWidget(self.jobs)
        root.addStretch(1)

    def _filter(self, key):
        self.win.queue_filter = key
        self.jobs.filter_fn = QUEUE_FILTERS[key]
        self.jobs.sync()


def _when(e) -> str:
    d = e.when
    if d is None:
        return ""
    today = datetime.now().date()
    t = d.strftime("%I:%M %p").lstrip("0")
    if d.date() == today:
        return f"Today, {t}"
    if (today - d.date()).days == 1:
        return f"Yesterday, {t}"
    return d.strftime("%b %d, %Y").replace(" 0", " ")


class HistoryPage(QWidget):
    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        root = scroll_page(self, 12)
        clear = button("Clear history", "flat")
        clear.clicked.connect(win.ask_clear_history)
        root.addWidget(header("History", "Finished downloads, kept on this computer only.", clear))
        self.box = QVBoxLayout()
        self.box.setSpacing(px(10))
        root.addLayout(self.box)
        root.addStretch(1)
        self.refresh()

    def refresh(self):
        while self.box.count():
            w = self.box.takeAt(0).widget()     # hold it: the item forgets its widget once unparented
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        if not self.win.history.entries:
            nothing = BandLabel("Nothing here yet. Finished downloads show up here.")
            nothing.setProperty("role", "dim")
            nothing.setWordWrap(True)      # as the ordinary dim labels do
            self.box.addWidget(nothing)
            return
        for e in self.win.history.entries:
            c = GlassPanel("card", 14)
            h = QHBoxLayout(c)
            h.setContentsMargins(pad(15), pad(11), pad(15), pad(11))
            h.setSpacing(round(15 * min(scale_k(), 1.3)))
            h.addWidget(ThumbWidget(hue_for(e.title), 96, 54, "", e.mode == "audio", cap=1.3))
            col = QVBoxLayout()
            col.setSpacing(2)
            t = ElidedLabel(e.title)
            t.setProperty("role", "title")
            col.addWidget(t)
            sub = ElidedLabel("  ·  ".join(x for x in (e.label, humanize.size(e.size) if e.size else "", Path(e.path).name) if x),
                              mode=Qt.ElideMiddle)
            sub.setProperty("role", "caption")
            col.addWidget(sub)
            h.addLayout(col, 1)
            exists = Path(e.path).exists()
            right = QVBoxLayout()              # date above the status chip: narrower than side by side
            right.setSpacing(pad(4))
            when = label(_when(e), "faint")
            when.setProperty("clip_ok", True)
            when.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            right.addWidget(when)
            right.addWidget(label("Done" if exists else "File moved", chip="accent" if exists else "dim"), 0, Qt.AlignRight)
            h.addLayout(right)
            of = icon_only("folder", "Open folder" if exists else "The file was moved or deleted")
            of.setEnabled(exists)
            of.clicked.connect(lambda _=False, p=e.path: self.win.open_path(Path(p).parent))
            rm = icon_only("trash", "Remove from history (the file stays)")
            rm.clicked.connect(lambda _=False, i=e.id: self.win.remove_history(i))
            h.addWidget(of)
            h.addWidget(rm)
            self.box.addWidget(c)


def about_html() -> str:
    return (f'{APP_NAME} {APP_VERSION} · MIT licence · no tracking, no account.<br>'
            f'<a href="{URL_GITHUB}">GitHub</a> · <a href="{URL_OVERSEER}">overseer.ae</a><br>'
            "Third-party licences: see THIRD_PARTY_NOTICES.md and the <i>licenses</i> folder next to the program.")


class LinkLabel(ShrinkLabel):
    """The About text with the GitHub and overseer.ae links. The links are drawn in the theme's accent text
    colour (written into the link itself, and refreshed when the theme changes) instead of Qt's default
    blue #0000FF, which is hard to read on the dark glass."""

    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self._html = text
        self.setWordWrap(True)
        self._apply_link_colour()
        mgr().changed.connect(self._apply_link_colour)

    def _apply_link_colour(self, *_):
        colour = mgr().theme.accent_fg
        self.setText(re.sub(r'<a href="([^"]*)">', lambda m: f'<a href="{m.group(1)}" style="color:{colour}">',
                            self._html))


class AboutPage(QWidget):
    BUILT_ON = [("yt-dlp", "Unlicense", "Finds and downloads the video"),
                ("ffmpeg", "LGPL, separate program", "Joins and converts audio and video"),
                ("Qt for Python (PySide6)", "LGPL", "The windows and controls you see"),
                ("Deno", "MIT", "Helper that keeps YouTube links working")]

    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        root = scroll_page(self, 8)
        wrap = QHBoxLayout()
        wrap.addStretch(1)
        card = GlassPanel("panel", 20)
        card.setMaximumWidth(px(780))          # a limit, not a fixed width: the card shrinks with the window
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        wrap.addWidget(card, 100)
        wrap.addStretch(1)
        root.addLayout(wrap)
        root.addStretch(1)
        v = QVBoxLayout(card)
        v.setContentsMargins(pad(36), pad(32), pad(36), pad(30))
        v.setSpacing(px(8))
        logo = AppLogo(paths.app_icon_path(), 68)
        col_holder = QWidget()
        col = QVBoxLayout(col_holder)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(3)
        row = FlowLayout(spacing=10)
        first_role, second_role = title_roles()
        title = SplitTitle.from_name(APP_NAME, "Tek", first_role=first_role, second_role=second_role)
        title.setProperty("role", "h1")
        row.addWidget(title)
        row.addWidget(label(f"v{APP_VERSION}", chip="accent"))
        col.addLayout(row)
        col.addWidget(label("Open-source video & audio downloader for Windows. MIT licence, no tracking, no account.", "dim", wrap=True))
        v.addWidget(SideBySide(logo if logo.has_image() else AppMark(68, "download"), col_holder,
                               min_main=300, spacing=20))
        v.addSpacing(px(14))
        v.addWidget(label("BUILT ON", "eyebrow"))
        try:
            ytv = ytdlp_loader.version()
        except Exception:  # noqa: BLE001
            ytv = "?"
        for name, lic, why in self.BUILT_ON:
            r = FlowLayout(spacing=px(14))          # wraps onto a second line when narrow
            r.setContentsMargins(0, px(7), 0, px(7))
            r.addWidget(label(f"{name} {ytv}" if name == "yt-dlp" else name, "title"))
            r.addWidget(label(why, "caption"))
            r.addWidget(label(lic, chip="accent"))
            holder = QWidget()
            holder.setLayout(r)
            v.addWidget(holder)
        v.addSpacing(px(6))
        self.links = LinkLabel(about_html().replace("_", "_\u200b"))   # allow a line break after "_"
        self.links.setProperty("role", "dim")
        self.links.setTextFormat(Qt.RichText)
        self.links.setOpenExternalLinks(True)
        self.links.setTextInteractionFlags(Qt.TextBrowserInteraction)
        v.addWidget(self.links)
        v.addWidget(label("Download only what you have the right to save. DRM-protected media is not supported.",
                          "faint", wrap=True))
        v.addSpacing(px(12))
        row = FlowLayout(spacing=10)
        gh = ibutton("GitHub", "link", "primary")
        ov = ibutton("overseer.ae", "link")
        up = ibutton(f"Check for {APP_NAME} updates", "retry")
        gh.clicked.connect(lambda: win.open_url(URL_GITHUB))
        ov.clicked.connect(lambda: win.open_url(URL_OVERSEER))
        up.clicked.connect(lambda: win.check_app_update(manual=True))
        for b in (gh, ov, up):
            row.addWidget(b)
        v.addLayout(row)
        self.update_status = label(win.app_update_status, "faint", wrap=True)
        v.addWidget(self.update_status)
