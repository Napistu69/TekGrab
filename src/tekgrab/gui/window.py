"""TekGrab's main window: the glass shell wired to the download engine and queue."""
from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from dataclasses import asdict
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QGuiApplication, QPixmap
from PySide6.QtWidgets import QFileDialog, QInputDialog

from .. import app_update, engine, paths, ytdlp_loader
from ..branding import APP_NAME, APP_VERSION
from ..ffmpeg import is_gpl_build, locate_ffmpeg
from ..fetchers import fetch_ffmpeg
from ..formats import DrmError
from ..history import History
from ..jobqueue import ACTIVE, DONE, PAUSED, RUNNING, UNSUPPORTED, JobQueue
from ..presets import PresetStore
from ..settings import Settings, SmartPreset
from ..stats import snapshot
from ..updater import check_ytdlp, update_ytdlp
from . import settings_pages, thumbs
from .pages import AboutPage, DownloadPage, HistoryPage, QueuePage, title_roles
from .tasks import QueueBridge, run_task
from .theme.settings_kit import PreviewText
from .theme.shell import SETTINGS, GlassShell, NavItem, SidebarAction, SidebarGroup
from .theme.widgets import label


def responsibility_notice_text() -> str:
    return ("You're responsible for what you download. Only save media you have the right to save, "
            "and respect each site's terms and copyright.\n\nDRM-protected content isn't supported.")


def default_open_path(p: Path) -> None:
    p = Path(p)
    if p.suffix == "" or p.is_dir():
        p.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(p))  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(p)])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))


def friendly_unlisted_plan(spec) -> str:
    """Plan text for links where the site gives no list of formats (plain file links, some embeds)."""
    if spec.mode == "audio":
        return (f"Plan: the site doesn't list sizes, so TekGrab will take the best audio available "
                f"and convert it to {spec.audio_format.upper()} if needed.")
    return (f"Plan: the site doesn't list sizes, so TekGrab will take the best available "
            f"and convert to {spec.container.upper()} if needed.")


class TekGrabWindow(GlassShell):
    def __init__(self, settings: Settings | None = None, downloader=None, history: History | None = None,
                 presets: PresetStore | None = None, startup_checks: bool = True):
        super().__init__(APP_NAME, APP_VERSION, glyph="download", start_page="download", defer_build=True,
                         logo_path=paths.app_icon_path(), split_prefix="Tek")
        self.settings = settings or Settings.load()
        self.bridge = QueueBridge()
        self.bridge.job_changed.connect(self._on_job_changed, Qt.QueuedConnection)
        self.queue = JobQueue(lambda: self.settings, self.bridge, downloader=downloader)
        self.history = history or History()
        self.presets = presets or PresetStore()
        self.choice = SmartPreset(**asdict(self.settings.last))
        self.url_text = ""
        self.probe: engine.ProbeResult | None = None
        self.probe_error = ""
        self.probe_error_exc: Exception | None = None
        self.fetching = False
        self.entry_checked: list[bool] = []
        self._thumbs: dict[str, QPixmap] = {}
        self.queue_filter = "all"
        self.ytdlp_status, self.ytdlp_busy = "", False
        self.app_update_status, self.app_update_busy = "", False
        self.ffmpeg_status = ""
        self._ff_kind: str | None = None
        self.peak_speed = 0.0
        self._recorded: set[int] = set()
        self._quit_ok = False
        self.open_path = default_open_path      # tests replace these two
        self.open_url = webbrowser.open
        self.build()
        self.refresh_ffmpeg()
        self._tick = QTimer(self)
        self._tick.setInterval(1000)
        self._tick.timeout.connect(self.refresh_monitor)
        self._tick.start()
        if startup_checks and self.settings.app_update_check:
            QTimer.singleShot(1500, lambda: self.check_app_update(manual=False))

    # ---- shell hooks -----------------------------------------------------------------
    def nav_items(self):
        return [NavItem("download", "download", "Download", lambda: DownloadPage(self)),
                NavItem("queue", "queue", "Queue", lambda: QueuePage(self)),
                NavItem("history", "history", "History", lambda: HistoryPage(self)),
                NavItem(SETTINGS, "settings", "Settings", None, bottom=True),
                NavItem("about", "info", "About", lambda: AboutPage(self), bottom=True)]

    def sidebar_groups(self):
        return [SidebarGroup("Smart presets", [SidebarAction(p.name, p.icon, lambda p=p: self.apply_preset(p),
                                                             "Use these choices on the Download screen")
                                               for p in self.presets.all()])]

    def sidebar_footer(self):
        return label(f"v{APP_VERSION} · offline unless you ask", "faint")

    def settings_sections(self):
        return settings_pages.sections(self)

    def preview_text(self):
        return PreviewText("Your video title", "1080p · MP4 · copied, no re-encode", "Downloading", "Add to queue")

    def badge(self, key):
        if key == "queue":
            n = sum(1 for j in self.queue.jobs() if j.state in ACTIVE or j.state == PAUSED)
            return str(n) if n else ""
        return ""

    def on_built(self):
        tb = getattr(self, "titlebar", None)
        if tb is not None and hasattr(getattr(tb, "title", None), "first_role"):
            tb.title.first_role, tb.title.second_role = title_roles()
            tb.title._refresh()
        self.refresh_monitor()

    @property
    def download_page(self) -> DownloadPage:
        return self.pages["download"]

    # ---- link -> probe ---------------------------------------------------------------
    def on_paste(self):
        text = QGuiApplication.clipboard().text().strip()
        if text:
            self.download_page.url.edit.setText(text)
            if self.settings.smart_mode:
                self.on_fetch()

    def on_fetch(self):
        url = self.download_page.url.edit.text().strip()
        if not url or self.fetching:
            return
        self.url_text = url
        self.fetching, self.probe, self.probe_error, self.probe_error_exc = True, None, "", None
        self.download_page.render_probe()
        smart = self.settings.smart_mode
        run_task(engine.probe, url, self.settings, on_done=lambda r: self._probe_done(r, smart), on_failed=self._probe_failed)

    def _probe_failed(self, exc):
        self.fetching, self.probe = False, None
        self.probe_error_exc = exc
        self.probe_error = str(exc) if isinstance(exc, DrmError) else f"Could not read this link: {exc}"
        self.download_page.render_probe()

    def _probe_done(self, r: engine.ProbeResult, smart: bool):
        self.fetching, self.probe = False, r
        self.entry_checked = [True] * len(r.entries)
        self.download_page.render_probe()
        turl = thumbs.thumbnail_url(r.info)
        if turl and r.url not in self._thumbs:
            run_task(thumbs.fetch, turl, self.settings, on_done=lambda data, u=r.url: self._thumb_done(u, data))
        if smart:
            self.on_add()

    def _thumb_done(self, url: str, data):
        if not data:
            return
        pm = QPixmap()
        if pm.loadFromData(data):
            self._thumbs[url] = pm
            if self.probe and self.probe.url == url:
                self.download_page.render_probe()
            for page in (self.pages.get("download"), self.pages.get("queue")):
                page.jobs.sync() if page else None

    def thumb_pixmap(self, url: str):
        return self._thumbs.get(url)

    def plan_text(self) -> str:
        r = self.probe
        if r and r.kind == "video" and r.info:
            plan = engine.plan_summary(r.info, self.current_spec(), self.settings)
            if not r.info.get("formats") or "No format list" in plan:
                return friendly_unlisted_plan(self.current_spec())
            return "Plan: " + plan
        if r and r.kind == "playlist":
            return "Plan: each item is matched to your choice; copied as-is when possible, converted otherwise."
        return ""

    # ---- choices / presets ------------------------------------------------------------
    def current_spec(self) -> engine.OutputSpec:
        return engine.OutputSpec.from_preset(self.choice)

    def remember(self):
        self.settings.last = SmartPreset(**asdict(self.choice))
        self.settings.save()

    def set_smart(self, on: bool):
        self.update_setting(smart_mode=on)

    def apply_preset(self, p):
        self.choice = SmartPreset(**asdict(p.choice))
        self.navigate("download")
        self.download_page.apply_choice()

    def save_current_as_preset(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Name for these choices:")
        if ok and name.strip():
            self.presets.add(name, self.choice)
            self.rebuild()

    def remove_preset(self, name: str):
        self.presets.remove(name)
        self.rebuild()

    # ---- queue ----------------------------------------------------------------------
    def on_add(self):
        r = self.probe
        if not r or self.fetching:
            return
        spec = self.current_spec()
        self.remember()
        if r.kind == "playlist":
            for e, on in zip(r.entries, self.entry_checked):
                if on:
                    self.queue.add(e.url, spec, e.title, True)
        else:
            self.queue.add(r.url, spec, r.title, False)
        self.url_text = ""
        self.download_page.url.edit.clear()
        self._sync_jobs()

    def _on_job_changed(self, job_id: int):
        job = self.queue.get(job_id)
        if job is None:
            return
        for key in ("download", "queue"):
            page = self.pages.get(key)
            if page is not None:
                page.jobs.update_job(job)
        if job.state == DONE and job.id not in self._recorded and job.output:
            self._recorded.add(job.id)
            self.history.add(job.title, job.url, job.output, job.spec.label(), job.spec.mode)
            if "history" in self.pages:
                self.pages["history"].refresh()
        if job.state == RUNNING and job.speed:
            self.peak_speed = max(self.peak_speed, float(job.speed))
        self.download_page.render_counts()
        self.set_badge("queue", self.badge("queue"))
        self.refresh_monitor()

    def _sync_jobs(self):
        for key in ("download", "queue"):
            page = self.pages.get(key)
            if page is not None:
                page.jobs.sync()
        self.download_page.render_counts()
        self.set_badge("queue", self.badge("queue"))

    def remove_job(self, job_id: int):
        self.queue.remove(job_id)
        self._sync_jobs()

    def clear_finished(self):
        self.queue.clear_finished()
        self._sync_jobs()

    def pause_all(self):
        for j in self.queue.jobs():
            if j.state in ACTIVE:
                self.queue.pause(j.id)

    def resume_all(self):
        for j in self.queue.jobs():
            if j.state == PAUSED:
                self.queue.resume(j.id)

    def open_job_folder(self, job_id: int):
        job = self.queue.get(job_id)
        if job and job.state == DONE and job.output:
            self.open_path(job.output.parent)
        else:
            self.open_output_folder()

    def open_output_folder(self):
        self.open_path(Path(self.settings.output_dir).expanduser())

    def refresh_monitor(self):
        page = self.pages.get("download")
        if page is None:
            return
        s = snapshot(self.queue.jobs(), self.settings.concurrency, self.settings.output_dir)
        self.peak_speed = max(self.peak_speed, s.speed)
        page.monitor.show_stats(s, self.peak_speed)

    # ---- history ----------------------------------------------------------------------
    def remove_history(self, entry_id: str):
        self.history.remove(entry_id)
        self.pages["history"].refresh()

    def ask_clear_history(self):
        if not self.history.entries:
            return
        self.show_message("Clear history?", "This forgets the list of finished downloads. The files themselves stay where they are.",
                          [("Keep", "flat", None), ("Clear history", "danger", self._clear_history)])

    def _clear_history(self):
        self.history.clear()
        self.pages["history"].refresh()

    # ---- settings ---------------------------------------------------------------------
    def update_setting(self, **changes):
        for k, v in changes.items():
            setattr(self.settings, k, v)
        self.settings.save()
        if "download" in self.pages:
            self.download_page.render_settings()
            self.download_page.engine.refresh()
        if "concurrency" in changes:
            self.queue._pump()

    def choose_output_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Save downloads to", self.settings.output_dir)
        if d:
            self.update_setting(output_dir=d)
            w = getattr(self, "w_out", None)
            if w is not None:
                try:
                    w.setText(d)
                except RuntimeError:
                    pass

    def ask_reset_settings(self):
        self.show_message("Reset all settings?", "Puts every setting back the way it was on first run. "
                          "Your downloads, history, presets and look stay.",
                          [("Cancel", "flat", None), ("Reset", "danger", self._reset_settings)])

    def _reset_settings(self):
        fresh = Settings()
        fresh.responsibility_notice_seen = self.settings.responsibility_notice_seen
        self.settings = fresh
        self.settings.save()
        self.choice = SmartPreset(**asdict(fresh.last))
        self.refresh_ffmpeg()
        self.rebuild()

    def _set_label(self, attr: str, text: str):
        w = getattr(self, attr, None)
        if w is not None:
            try:
                w.setText(text)
            except RuntimeError:       # widget was rebuilt
                pass

    # ---- engine info ------------------------------------------------------------------
    def refresh_ffmpeg(self):
        ff = locate_ffmpeg(self.settings.ffmpeg_variant, self.settings.ffmpeg_custom_path)
        if not ff:
            self._ff_kind = "not found"
            self.ffmpeg_status = "ffmpeg not found. Reinstall TekGrab or pick your own in Settings → Formats."
        else:
            try:
                self._ff_kind = "GPL" if is_gpl_build(ff) else "LGPL"
            except Exception:  # noqa: BLE001
                self._ff_kind = "unknown build"
            self.ffmpeg_status = f"Using {ff} ({self._ff_kind})"
        self._set_label("w_ff_status", self.ffmpeg_status)
        if "download" in self.pages:
            self.download_page.engine.refresh()

    def engine_info(self) -> dict:
        try:
            ytv = ytdlp_loader.version() + (" (updated)" if ytdlp_loader.from_overlay() else "")
        except Exception:  # noqa: BLE001
            ytv = "?"
        ff = self._ff_kind or "…"
        if self.settings.js_runtime == "none":
            js = ("off", False)
        elif (paths.app_base_dir() / "deno").is_dir():
            js = ("Deno, bundled", True)
        else:
            js = ("from PATH" if self.settings.js_runtime == "auto" else self.settings.js_runtime, True)
        return {"ytdlp": (ytv, True), "ffmpeg": (ff if ff != "not found" else "not found", ff not in ("not found",)), "js": js}

    def ask_download_gpl(self):
        self.show_message("Download GPL ffmpeg?",
                          "This downloads a GPL-licensed ffmpeg build from github.com/BtbN/FFmpeg-Builds (about 90 MB), "
                          "checks its SHA-256 and keeps it in your settings folder. It adds the x264/x265 encoders "
                          "and is used only on this computer.",
                          [("Cancel", "flat", None), ("Download", "primary", self._download_gpl)])

    def _download_gpl(self):
        self.ffmpeg_status = "Downloading GPL ffmpeg… (about 90 MB)"
        self._set_label("w_ff_status", self.ffmpeg_status)

        def done(_):
            self.update_setting(ffmpeg_variant="gpl")
            self.refresh_ffmpeg()
            self.rebuild()

        def failed(exc):
            self.ffmpeg_status = f"Download failed: {exc}"
            self._set_label("w_ff_status", self.ffmpeg_status)

        run_task(fetch_ffmpeg, paths.gpl_ffmpeg_dir(), "gpl", on_done=done, on_failed=failed)

    # ---- yt-dlp update (only when asked) ---------------------------------------------------
    def _ytdlp_state(self, text: str, busy: bool):
        self.ytdlp_status, self.ytdlp_busy = text, busy
        self._set_label("w_ytdlp_status", text)
        if "download" in self.pages:
            self.download_page.engine.refresh()

    def check_ytdlp_update(self):
        if self.ytdlp_busy:
            return
        self._ytdlp_state("Checking PyPI for a newer yt-dlp…", True)
        current = ytdlp_loader.version()

        def done(res):
            newer, latest = res
            if newer:
                self._ytdlp_state(f"yt-dlp {latest} is available (you have {current}).", False)
                self.show_toast("yt-dlp update ready", f"Version {latest} is available (you have {current}). "
                                "Newer versions fix sites that changed. Install it now?",
                                [("Later", None, None), ("Update", "primary", self._install_ytdlp)])
            else:
                self._ytdlp_state(f"yt-dlp is up to date ({current}).", False)

        run_task(check_ytdlp, current, on_done=done,
                 on_failed=lambda exc: self._ytdlp_state(f"Could not check: {exc}", False))

    def _install_ytdlp(self):
        self._ytdlp_state("Installing the new yt-dlp…", True)
        run_task(update_ytdlp, ytdlp_loader.version(), on_done=lambda msg: self._ytdlp_state(msg, False),
                 on_failed=lambda exc: self._ytdlp_state(f"Update failed: {exc}", False))

    # ---- TekGrab update check (off unless asked) --------------------------------------------
    def check_app_update(self, manual: bool = True):
        if self.app_update_busy:
            return
        self.app_update_busy = True
        if manual:
            self._app_status("Checking GitHub for a newer TekGrab…")

        def done(res: app_update.UpdateResult):
            self.app_update_busy = False
            if manual or res.update_available:
                self._app_status(res.message)
            if res.update_available:
                self.show_toast("TekGrab update available", res.message,
                                [("Later", None, None), ("Open release page", "primary", lambda: self.open_url(res.url))])

        def failed(exc):
            self.app_update_busy = False
            if manual:
                self._app_status(f"Could not check: {exc}")

        run_task(app_update.check_latest, APP_VERSION, proxy=self.settings.proxy, on_done=done, on_failed=failed)

    def _app_status(self, text: str):
        self.app_update_status = text
        self._set_label("w_app_status", text)
        about = self.pages.get("about")
        if about is not None:
            about.update_status.setText(text)

    # ---- first-run notice / closing ----------------------------------------------------------
    def show_responsibility_notice(self) -> bool:
        """Shown once, in glass. Remembered as soon as it is acknowledged (button, Esc or click outside)."""
        if self.settings.responsibility_notice_seen:
            return False
        self.show_message(f"Welcome to {APP_NAME}", responsibility_notice_text(),
                          [("I understand", "primary", self._notice_seen)], on_dismiss=self._notice_seen)
        return True

    def _notice_seen(self):
        self.update_setting(responsibility_notice_seen=True)

    def closeEvent(self, event):
        running = [j for j in self.queue.jobs() if j.state == RUNNING]
        if running and not self._quit_ok:
            event.ignore()
            n = len(running)
            self.show_message("Downloads are running", f"{n} download{'s are' if n > 1 else ' is'} still running. "
                              "Pause and quit? You can resume them next time by adding the links again.",
                              [("Keep downloading", "flat", None), ("Pause and quit", "danger", self._pause_and_quit)])
            return
        for j in running:
            self.queue.pause(j.id)
        self.remember()
        self._tick.stop()
        super().closeEvent(event)

    def _pause_and_quit(self):
        self._quit_ok = True
        self.close()
