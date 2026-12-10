"""Per-user locations, cross-platform, without depending on Qt."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from .branding import APP_NAME


def config_dir() -> Path:
    override = os.environ.get("TEKGRAB_CONFIG_DIR")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / APP_NAME
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_NAME.lower()
    base.mkdir(parents=True, exist_ok=True)
    return base


def default_download_dir() -> Path:
    downloads = Path.home() / "Downloads"
    return (downloads if downloads.is_dir() else Path.home()) / APP_NAME


def app_base_dir() -> Path:
    """Folder holding bundled extras (ffmpeg/, deno/) next to the app."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def ytdlp_overlay_dir() -> Path:
    """Self-updated yt-dlp wheels are unpacked here and put first on sys.path."""
    return config_dir() / "ytdlp-overlay"


def gpl_ffmpeg_dir() -> Path:
    return config_dir() / "ffmpeg-gpl"


def app_icon_path() -> Path | None:
    """The app icon (.ico): bundled next to the frozen app, or packaging/icon.ico in a source checkout."""
    base = app_base_dir()
    for cand in (base / "icon" / "icon.ico", base / "packaging" / "icon.ico", base / "icon.ico"):
        if cand.is_file():
            return cand
    return None
