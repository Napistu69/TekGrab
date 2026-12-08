from __future__ import annotations

from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton, QSpinBox,
                               QVBoxLayout, QWidget)

from .. import paths
from ..branding import APP_NAME
from ..ffmpeg import ffmpeg_version, is_gpl_build, locate_ffmpeg
from ..fetchers import fetch_ffmpeg
from ..settings import BROWSERS, Settings
from .tasks import run_task

JS_RUNTIMES = ["auto", "deno", "node", "bun", "quickjs", "none"]


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} settings")
        self.s = settings
        form = QFormLayout()

        self.out_dir = QLineEdit(settings.output_dir)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.out_dir)
        row.addWidget(browse)
        form.addRow("Output folder", _wrap(row))

        self.template = QLineEdit(settings.filename_template)
        self.template.setToolTip("yt-dlp output template, e.g. %(title)s [%(id)s].%(ext)s")
        form.addRow("Filename template", self.template)
        self.pl_template = QLineEdit(settings.playlist_template)
        form.addRow("Playlist template", self.pl_template)

        self.concurrency = QSpinBox()
        self.concurrency.setRange(1, 8)
        self.concurrency.setValue(settings.concurrency)
        form.addRow("Parallel downloads", self.concurrency)
        self.pl_limit = QSpinBox()
        self.pl_limit.setRange(1, 5000)
        self.pl_limit.setValue(settings.playlist_limit)
        form.addRow("Max playlist/channel items", self.pl_limit)

        self.proxy = QLineEdit(settings.proxy)
        self.proxy.setPlaceholderText("e.g. socks5://127.0.0.1:1080 or http://host:port (empty = none)")
        form.addRow("Proxy", self.proxy)

        self.browser = QComboBox()
        self.browser.addItems([b or "(off)" for b in BROWSERS])
        self.browser.setCurrentIndex(BROWSERS.index(settings.cookies_browser) if settings.cookies_browser in BROWSERS else 0)
        self.profile = QLineEdit(settings.cookies_profile)
        self.profile.setPlaceholderText("profile (optional)")
        row = QHBoxLayout()
        row.addWidget(self.browser)
        row.addWidget(self.profile)
        form.addRow("Cookies from browser", _wrap(row))

        self.sub_langs = QLineEdit(settings.subtitle_langs)
        self.sub_langs.setToolTip("Comma-separated subtitle languages (regex allowed), e.g. en.*,de")
        form.addRow("Subtitle languages", self.sub_langs)
        self.keep_srt = QCheckBox("Keep .srt files next to the video when embedding")
        self.keep_srt.setChecked(settings.keep_srt_files)
        form.addRow("", self.keep_srt)
        self.compat = QCheckBox("MP4 compatibility mode (always H.264 + AAC; re-encodes 1440p+ / VP9 / AV1)")
        self.compat.setChecked(settings.compat_h264)
        form.addRow("", self.compat)

        # ffmpeg
        self.ff_group = QButtonGroup(self)
        self.ff_bundled = QRadioButton("Bundled (LGPL)")
        self.ff_gpl = QRadioButton("GPL build (adds x264/x265)")
        self.ff_custom = QRadioButton("Custom:")
        for i, b in enumerate((self.ff_bundled, self.ff_gpl, self.ff_custom)):
            self.ff_group.addButton(b, i)
        {"bundled": self.ff_bundled, "gpl": self.ff_gpl, "custom": self.ff_custom}.get(settings.ffmpeg_variant, self.ff_bundled).setChecked(True)
        self.ff_path = QLineEdit(settings.ffmpeg_custom_path)
        self.ff_path.setPlaceholderText("path to ffmpeg(.exe) or its folder")
        self.gpl_btn = QPushButton("Download GPL ffmpeg…")
        self.gpl_btn.clicked.connect(self._download_gpl)
        self.ff_status = QLabel()
        self.ff_status.setWordWrap(True)
        col = QVBoxLayout()
        r1 = QHBoxLayout()
        r1.addWidget(self.ff_bundled)
        r1.addWidget(self.ff_gpl)
        r1.addWidget(self.gpl_btn)
        r2 = QHBoxLayout()
        r2.addWidget(self.ff_custom)
        r2.addWidget(self.ff_path)
        col.addLayout(r1)
        col.addLayout(r2)
        col.addWidget(self.ff_status)
        form.addRow("ffmpeg", _wrap(col))
        self._refresh_ff_status()

        self.js = QComboBox()
        self.js.addItems(JS_RUNTIMES)
        self.js.setCurrentText(settings.js_runtime if settings.js_runtime in JS_RUNTIMES else "auto")
        self.js.setToolTip("JavaScript runtime yt-dlp uses for YouTube. 'auto' uses the bundled Deno, else deno/node/bun on PATH.")
        self.js_path = QLineEdit(settings.js_runtime_path)
        self.js_path.setPlaceholderText("runtime path (optional)")
        row = QHBoxLayout()
        row.addWidget(self.js)
        row.addWidget(self.js_path)
        form.addRow("JS runtime", _wrap(row))

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(buttons)
        self.resize(720, 0)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Output folder", self.out_dir.text())
        if d:
            self.out_dir.setText(d)

    def _variant(self) -> str:
        return ["bundled", "gpl", "custom"][max(0, self.ff_group.checkedId())]

    def _refresh_ff_status(self):
        ff = locate_ffmpeg(self._variant(), self.ff_path.text())
        if not ff:
            self.ff_status.setText("ffmpeg not found.")
            return
        try:
            kind = "GPL" if is_gpl_build(ff) else "LGPL"
            self.ff_status.setText(f"Using {ff} — {ffmpeg_version(ff)} ({kind})")
        except Exception as exc:  # noqa: BLE001
            self.ff_status.setText(f"{ff}: {exc}")

    def _download_gpl(self):
        ok = QMessageBox.question(
            self, "Download GPL ffmpeg",
            "This downloads a GPL-licensed ffmpeg build from github.com/BtbN/FFmpeg-Builds (about 90 MB), "
            "verifies its SHA-256 and stores it in your settings folder. It adds the x264/x265 encoders. "
            "It is used only on this computer. Continue?")
        if ok != QMessageBox.Yes:
            return
        self.gpl_btn.setEnabled(False)
        self.ff_status.setText("Downloading GPL ffmpeg…")

        def done(_):
            self.gpl_btn.setEnabled(True)
            self.ff_gpl.setChecked(True)
            self._refresh_ff_status()

        def failed(exc):
            self.gpl_btn.setEnabled(True)
            self.ff_status.setText(f"Download failed: {exc}")

        run_task(fetch_ffmpeg, paths.gpl_ffmpeg_dir(), "gpl", on_done=done, on_failed=failed)

    def apply(self) -> Settings:
        s = self.s
        s.output_dir = self.out_dir.text().strip() or s.output_dir
        s.filename_template = self.template.text().strip() or s.filename_template
        s.playlist_template = self.pl_template.text().strip() or s.playlist_template
        s.concurrency = self.concurrency.value()
        s.playlist_limit = self.pl_limit.value()
        s.proxy = self.proxy.text().strip()
        s.cookies_browser = BROWSERS[self.browser.currentIndex()]
        s.cookies_profile = self.profile.text().strip()
        s.subtitle_langs = self.sub_langs.text().strip() or "en"
        s.keep_srt_files = self.keep_srt.isChecked()
        s.compat_h264 = self.compat.isChecked()
        s.ffmpeg_variant = self._variant()
        s.ffmpeg_custom_path = self.ff_path.text().strip()
        s.js_runtime = self.js.currentText()
        s.js_runtime_path = self.js_path.text().strip()
        return s


def _wrap(layout) -> QWidget:
    w = QWidget()
    layout.setContentsMargins(0, 0, 0, 0)
    w.setLayout(layout)
    return w
