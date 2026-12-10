"""Download + checksum-verify third-party binaries (ffmpeg builds by BtbN, Deno).

Used by the build script (LGPL ffmpeg bundled in the zip) and by Settings
("Download GPL ffmpeg", fetched at the user's request, never redistributed by us)."""
from __future__ import annotations

import hashlib
import io
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from .branding import APP_NAME, APP_VERSION

# Pinned to one dated BtbN release so the bundled ffmpeg, its checksum and its source stay findable.
# (BtbN's "latest" tag is rebuilt daily and its files are replaced.)
BTBN_RELEASE = "autobuild-2026-12-07-13-42"
BTBN = f"https://github.com/BtbN/FFmpeg-Builds/releases/download/{BTBN_RELEASE}"
BTBN_RELEASE_PAGE = f"https://github.com/BtbN/FFmpeg-Builds/releases/tag/{BTBN_RELEASE}"
FFMPEG_BRANCH = "n9.1"        # stable release branch
FFMPEG_BUILD = "n9.1-12-g79619c55e3"  # exact FFmpeg revision in that dated release
FFMPEG_SHA256 = {
    "lgpl": "0a815b30835695c08bdcc280ae288378d636f3d42f1421521ce74df3ce9e0a4c",
    "gpl": "e4ef450ba028007f3d688ebe7af327ba60d2e9904519a33654e811f3e00fc27a",
}
# Deno pinned to one release with its checksum, like ffmpeg, so every build bundles the same file.
DENO_VERSION = "v2.9.9"
DENO_URL = f"https://github.com/denoland/deno/releases/download/{DENO_VERSION}/deno-x86_64-pc-windows-msvc.zip"
DENO_SHA256 = "efdeb5d780faba02b4af2dddaaae6b360c188f97f0e43774df56e0240b7aeade"


class FetchError(Exception):
    pass


def ffmpeg_asset(variant: str = "lgpl", platform: str = "win64", branch: str = FFMPEG_BRANCH, shared: bool = True) -> str:
    """Shared builds (DLLs next to ffmpeg.exe) are half the size of static ones and keep the
    LGPL libraries user-replaceable."""
    if variant not in ("lgpl", "gpl"):
        raise ValueError(variant)
    ver = branch.lstrip("n")
    ext = "zip" if platform.startswith("win") else "tar.xz"
    kind = f"{variant}-shared" if shared else variant
    build = FFMPEG_BUILD if branch == FFMPEG_BRANCH else f"{branch}-latest"
    return f"ffmpeg-{build}-{platform}-{kind}-{ver}.{ext}"


def _get(url: str, progress: Callable[[float], None] | None = None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310 - fixed https URLs
        total = int(r.headers.get("Content-Length") or 0)
        buf = io.BytesIO()
        while chunk := r.read(1 << 16):
            buf.write(chunk)
            if progress and total:
                progress(buf.tell() / total)
    return buf.getvalue()


def parse_checksums(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 64:
            out[parts[1].lstrip("*")] = parts[0].lower()
    return out


def verify(blob: bytes, expected: str) -> None:
    got = hashlib.sha256(blob).hexdigest()
    if got.lower() != expected.lower():
        raise FetchError(f"SHA-256 mismatch: expected {expected}, got {got}")


def fetch_ffmpeg(dest: Path, variant: str = "lgpl", expected_sha256: str | None = None,
                 progress: Callable[[float], None] | None = None) -> Path:
    """Fetch the Windows ffmpeg build into dest/bin, returning dest. Verifies against BtbN's checksums file
    (or a pinned hash). Also keeps the LICENSE text for redistribution."""
    name = ffmpeg_asset(variant)
    if expected_sha256 is None:
        expected_sha256 = FFMPEG_SHA256.get(variant)
    if expected_sha256 is None:
        sums = parse_checksums(_get(f"{BTBN}/checksums.sha256").decode())
        if name not in sums:
            raise FetchError(f"{name} not listed in BtbN checksums; the branch may have changed.")
        expected_sha256 = sums[name]
    blob = _get(f"{BTBN}/{name}", progress)
    verify(blob, expected_sha256)
    tmp = dest.with_name(dest.name + ".new")
    shutil.rmtree(tmp, ignore_errors=True)
    (tmp / "bin").mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for member in zf.namelist():
            parts = member.split("/")
            base = parts[-1]
            if len(parts) >= 2 and parts[-2] == "bin" and (base.endswith(".dll") or base in ("ffmpeg.exe", "ffprobe.exe")):
                (tmp / "bin" / base).write_bytes(zf.read(member))
            elif base in ("LICENSE.txt", "LICENSE") and len(parts) <= 2:
                (tmp / "LICENSE.txt").write_bytes(zf.read(member))
    (tmp / "SOURCE.txt").write_text(
        f"Build: {name}\nSHA-256: {expected_sha256}\nFrom: {BTBN}/{name}\n"
        f"BtbN release (dated, kept permanently): {BTBN_RELEASE_PAGE}\n"
        f"Build scripts source: https://github.com/BtbN/FFmpeg-Builds/tree/{BTBN_RELEASE}\n"
        f"FFmpeg source code: https://github.com/FFmpeg/FFmpeg/commit/{FFMPEG_BUILD.split('-g')[-1]} "
        "and https://ffmpeg.org/download.html\n",
        encoding="utf-8")
    if not (tmp / "bin" / "ffmpeg.exe").is_file():
        raise FetchError("ffmpeg.exe missing from archive")
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)
    return dest


def fetch_deno(dest: Path, progress: Callable[[float], None] | None = None, expected_sha256: str = DENO_SHA256) -> Path:
    """Deno (MIT) is the JavaScript runtime yt-dlp uses for YouTube's player challenges.
    Pinned: the download must match DENO_SHA256 exactly or nothing is written."""
    expected = expected_sha256.lower()
    blob = _get(DENO_URL, progress)
    verify(blob, expected)
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        (dest / "deno.exe").write_bytes(zf.read("deno.exe"))
    (dest / "SOURCE.txt").write_text(f"Deno {DENO_VERSION} (MIT) from {DENO_URL}\nSHA-256: {expected}\n", encoding="utf-8")
    return dest


if __name__ == "__main__":  # pragma: no cover
    print(ffmpeg_asset(sys.argv[1] if len(sys.argv) > 1 else "lgpl"))
