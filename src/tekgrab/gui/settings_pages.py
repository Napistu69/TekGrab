"""TekGrab's own settings sections (the Appearance section comes from the glass kit). Changes save at once."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QWidget

from .. import paths, ytdlp_loader
from ..settings import BROWSERS
from .theme.settings_kit import APPEARANCE, Section, SettingRow, combo, field, section
from .theme.widgets import SegmentedControl, ToggleSwitch, button, label

JS_RUNTIMES = ["auto", "deno", "node", "bun", "quickjs", "none"]


def _row(*widgets) -> QWidget:
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(8)
    for x in widgets:
        h.addWidget(x)
    return w


def sections(win) -> list[Section]:
    s = win.settings

    def text_field(attr, mono=True, width=300, required=False, after=None):
        e = field(getattr(s, attr), mono, width)

        def commit():
            val = e.text().strip()
            if required and not val:
                e.setText(getattr(s, attr))
                return
            win.update_setting(**{attr: val})
            if after:
                after()
        e.editingFinished.connect(commit)
        return e

    def toggle(attr):
        t = ToggleSwitch(getattr(s, attr))
        t.toggled.connect(lambda on: win.update_setting(**{attr: on}))
        return t

    def general():
        win.w_out = text_field("output_dir", width=300, required=True)
        browse = button("Browse…")
        browse.clicked.connect(win.choose_output_folder)
        check = button("Check now")
        check.clicked.connect(lambda: win.check_app_update(manual=True))
        win.w_app_status = label(win.app_update_status, "caption", wrap=True)
        return section("General", [
            SettingRow("Save downloads to", "New files go here. Each playlist gets its own folder.", _row(win.w_out, browse)),
            SettingRow("File names", "yt-dlp name pattern for single videos.", text_field("filename_template", required=True)),
            SettingRow("Playlist file names", "Pattern for playlist items.", text_field("playlist_template", required=True)),
            SettingRow("Check for TekGrab updates at start-up",
                       "Off by default. When on, asks GitHub once at start-up if a newer TekGrab exists. Sends nothing about you.",
                       toggle("app_update_check")),
            SettingRow("Check for a newer TekGrab now", "", check),
            win.w_app_status,
        ])

    def downloads():
        conc = combo([str(i) for i in range(1, 9)], s.concurrency - 1, 80)
        conc.currentIndexChanged.connect(lambda i: win.update_setting(concurrency=i + 1))
        lim = field(str(s.playlist_limit), False, 90)

        def lim_done():
            try:
                win.update_setting(playlist_limit=max(1, min(5000, int(lim.text()))))
            except ValueError:
                pass
            lim.setText(str(s.playlist_limit))
        lim.editingFinished.connect(lim_done)
        return section("Downloads", [
            SettingRow("Downloads at the same time", "More is faster but uses more of your connection.", conc),
            SettingRow("Smart Mode", "Pasted links start downloading straight away with your current choices.", toggle("smart_mode")),
            SettingRow("Longest playlist to accept", "Stops a channel link from queueing thousands of videos.", lim),
            SettingRow("Subtitle languages", "Comma-separated, like en.*,es.", text_field("subtitle_langs", width=180)),
            SettingRow("Keep .srt files when embedding", "Also save the subtitle file next to the video.", toggle("keep_srt_files")),
        ])

    def formats():
        seg = SegmentedControl([("bundled", "Bundled (LGPL)"), ("gpl", "GPL build"), ("custom", "My own")], s.ffmpeg_variant)
        seg.changed.connect(lambda k: (win.update_setting(ffmpeg_variant=k), win.refresh_ffmpeg()))
        custom = text_field("ffmpeg_custom_path", width=260, after=win.refresh_ffmpeg)
        custom.setPlaceholderText("path to ffmpeg(.exe) or its folder")
        gpl = button("Download GPL ffmpeg…")
        gpl.clicked.connect(win.ask_download_gpl)
        win.w_ff_status = label(win.ffmpeg_status, "caption", wrap=True)
        rows = [
            SettingRow("Make MP4s play everywhere", "Always H.264 + AAC. Re-encodes 1440p+, VP9 and AV1, so it is slower.",
                       toggle("compat_h264")),
            SettingRow("ffmpeg", "The program that joins and converts audio and video.", seg),
            SettingRow("Your own ffmpeg", "Used when 'My own' is chosen.", custom),
            SettingRow("GPL ffmpeg (optional)", "Adds the x264/x265 encoders. About 90 MB from github.com/BtbN, checksum-checked, "
                       "kept in your settings folder.", gpl),
            win.w_ff_status,
        ]
        for p in win.presets.user:
            rm = button("Remove", "flat")
            rm.clicked.connect(lambda _=False, n=p.name: win.remove_preset(n))
            rows.append(SettingRow(f"Preset: {p.name}", "Saved from the Download screen.", rm))
        return section("Formats", rows)

    def network():
        browser = combo([b or "Off" for b in BROWSERS], BROWSERS.index(s.cookies_browser) if s.cookies_browser in BROWSERS else 0, 160)
        browser.currentIndexChanged.connect(lambda i: win.update_setting(cookies_browser=BROWSERS[i]))
        prof = text_field("cookies_profile", width=160)
        prof.setPlaceholderText("profile (optional)")
        proxy = text_field("proxy", width=300)
        proxy.setPlaceholderText("e.g. socks5://127.0.0.1:1080 (empty = direct)")
        return section("Network", [
            SettingRow("Proxy", "Leave empty to connect directly. Used for downloads, thumbnails and update checks.", proxy),
            SettingRow("Use my browser's login", "Reads that browser's cookies so you can save videos that need you signed in.",
                       _row(browser, prof)),
        ])

    def advanced():
        js = combo(JS_RUNTIMES, JS_RUNTIMES.index(s.js_runtime) if s.js_runtime in JS_RUNTIMES else 0, 120)
        js.currentIndexChanged.connect(lambda i: win.update_setting(js_runtime=JS_RUNTIMES[i]))
        jsp = text_field("js_runtime_path", width=220)
        jsp.setPlaceholderText("runtime path (optional)")
        bundled = (paths.app_base_dir() / "deno").is_dir()
        upd = button("Check for update")
        upd.clicked.connect(win.check_ytdlp_update)
        reset = button("Reset…", "danger")
        reset.clicked.connect(win.ask_reset_settings)
        overlay = " (updated copy)" if ytdlp_loader.from_overlay() else ""
        win.w_ytdlp_status = label(win.ytdlp_status, "caption", wrap=True)
        return section("Advanced", [
            SettingRow("YouTube helper", "JavaScript runtime yt-dlp needs for YouTube. 'auto' uses the bundled Deno.",
                       _row(js, jsp)),
            SettingRow("Bundled Deno", "Ships inside TekGrab." if bundled else "Not found next to the program; 'auto' looks on PATH.",
                       label("Bundled" if bundled else "Not bundled", chip="accent" if bundled else "warn")),
            SettingRow("yt-dlp", f"The download engine, version {ytdlp_loader.version()}{overlay}. Checks only when you press.", upd),
            win.w_ytdlp_status,
            SettingRow("Reset all settings", "Back to first-run settings. Your downloads and history stay.", reset),
        ])

    return [Section("general", "General", "sliders", general), Section("downloads", "Downloads", "download", downloads),
            Section("formats", "Formats", "film", formats), Section("network", "Network", "network", network),
            Section(APPEARANCE, "Appearance", "palette"), Section("advanced", "Advanced", "bolt", advanced)]
