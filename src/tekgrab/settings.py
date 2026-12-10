"""Settings persisted as JSON in the user config dir."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import paths

DEFAULT_TEMPLATE = "%(title)s [%(id)s].%(ext)s"
BROWSERS = ["", "chrome", "edge", "firefox", "brave", "opera", "vivaldi", "chromium", "safari", "whale"]


def _same_type(default, value) -> bool:
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    return isinstance(value, type(default))


@dataclass
class SmartPreset:
    mode: str = "video"          # "video" | "audio"
    container: str = "mp4"       # mp4 | mkv | webm
    max_height: int = 1080       # 0 = best available
    audio_format: str = "mp3"    # mp3 m4a aac opus ogg flac wav
    audio_bitrate: int = 0       # kbps; 0 = best / original
    subtitles: bool = False
    embed_subtitles: bool = False


@dataclass
class Settings:
    output_dir: str = field(default_factory=lambda: str(paths.default_download_dir()))
    filename_template: str = DEFAULT_TEMPLATE
    playlist_template: str = "%(playlist_title)s/%(playlist_index)03d - %(title)s [%(id)s].%(ext)s"
    concurrency: int = 2
    proxy: str = ""
    cookies_browser: str = ""
    cookies_profile: str = ""
    subtitle_langs: str = "en.*,en"
    keep_srt_files: bool = True
    compat_h264: bool = False
    playlist_limit: int = 200
    ffmpeg_variant: str = "bundled"   # bundled | gpl | custom
    ffmpeg_custom_path: str = ""
    js_runtime: str = "auto"          # auto | deno | node | bun | quickjs | none
    js_runtime_path: str = ""
    smart_mode: bool = False
    responsibility_notice_seen: bool = False   # first-run notice shown once
    app_update_check: bool = False             # check GitHub for a newer TekGrab at start-up (off = never online unless asked)
    last: SmartPreset = field(default_factory=SmartPreset)

    # ---- persistence -------------------------------------------------
    @staticmethod
    def file() -> Path:
        return paths.config_dir() / "settings.json"

    @classmethod
    def from_dict(cls, data: dict) -> "Settings":
        s = cls()
        if not isinstance(data, dict):
            return s
        for f in fields(cls):
            if f.name not in data:
                continue
            value = data[f.name]
            if f.name == "last":
                preset = SmartPreset()
                if isinstance(value, dict):
                    for pf in fields(SmartPreset):
                        pv = value.get(pf.name)
                        if pv is not None and _same_type(getattr(preset, pf.name), pv):
                            setattr(preset, pf.name, pv)
                s.last = preset
                continue
            default = getattr(s, f.name)
            if _same_type(default, value):
                setattr(s, f.name, value)
        s.concurrency = max(1, min(8, s.concurrency))
        s.playlist_limit = max(1, s.playlist_limit)
        if s.cookies_browser not in BROWSERS:
            s.cookies_browser = ""
        return s

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or cls.file()
        try:
            return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls()

    def save(self, path: Path | None = None) -> Path:
        path = path or self.file()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".settings-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return path
