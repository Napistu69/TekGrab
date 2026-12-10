"""Video thumbnails for the Download screen. Fetched only after you press Fetch, through yt-dlp's own
networking, so your proxy and browser-cookie settings apply. Nothing is cached on disk."""
from __future__ import annotations

import zlib

MAX_BYTES = 4 * 1024 * 1024
# warm and green hues only (Colour Doctrine): used for the soft placeholder when there is no picture
SAFE_HUES = (18, 28, 38, 48, 95, 130, 150, 165)


def hue_for(text: str) -> int:
    return SAFE_HUES[zlib.crc32((text or "").encode("utf-8")) % len(SAFE_HUES)]


def thumbnail_url(info: dict | None) -> str:
    if not info:
        return ""
    url = info.get("thumbnail") or ""
    if not url:
        thumbs = [t for t in (info.get("thumbnails") or []) if isinstance(t, dict) and t.get("url")]
        url = thumbs[-1]["url"] if thumbs else ""
    return url if isinstance(url, str) and url.startswith(("http://", "https://")) else ""


def fetch(url: str, settings) -> bytes | None:
    if not url:
        return None
    import yt_dlp

    from .. import engine
    opts = engine.base_options(settings)
    with yt_dlp.YoutubeDL(opts) as ydl:
        with ydl.urlopen(url) as resp:
            data = resp.read(MAX_BYTES + 1)
    return data if 0 < len(data) <= MAX_BYTES else None
