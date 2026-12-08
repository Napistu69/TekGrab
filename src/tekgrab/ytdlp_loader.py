"""Import yt-dlp, preferring a self-updated copy in the user's overlay folder."""
from __future__ import annotations

import sys

from .paths import ytdlp_overlay_dir

_overlay = ytdlp_overlay_dir()
if (_overlay / "yt_dlp" / "__init__.py").is_file() and str(_overlay) not in sys.path:
    sys.path.insert(0, str(_overlay))

import yt_dlp  # noqa: E402
import yt_dlp.utils  # noqa: E402,F401

__all__ = ["yt_dlp", "version"]


def version() -> str:
    return yt_dlp.version.__version__


def from_overlay() -> bool:
    return str(_overlay) in (getattr(yt_dlp, "__file__", "") or "")
