"""yt-dlp self-update: fetch the latest pure-Python wheels from PyPI, verify SHA-256,
unpack into the user overlay folder (used on next start). Works in frozen builds too."""
from __future__ import annotations

import hashlib
import io
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

from .branding import APP_NAME, APP_VERSION
from .paths import ytdlp_overlay_dir

PACKAGES = ("yt-dlp", "yt-dlp-ejs")
UA = {"User-Agent": f"{APP_NAME}/{APP_VERSION}"}


class UpdateError(Exception):
    pass


def _get(url: str, timeout: float = 60) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https URLs
        return r.read()


def latest_wheel(package: str) -> tuple[str, str, str]:
    """Return (version, url, sha256) of the newest py3-none-any wheel on PyPI."""
    data = json.loads(_get(f"https://pypi.org/pypi/{package}/json"))
    ver = data["info"]["version"]
    for f in data["urls"]:
        if f["packagetype"] == "bdist_wheel" and f["filename"].endswith("-py3-none-any.whl"):
            return ver, f["url"], f["digests"]["sha256"]
    raise UpdateError(f"No universal wheel for {package} {ver}")


def install_wheel(blob: bytes, sha256: str, target: Path) -> None:
    if hashlib.sha256(blob).hexdigest() != sha256:
        raise UpdateError("Checksum mismatch; update aborted.")
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for name in zf.namelist():
            if name.startswith("/") or ".." in Path(name).parts:
                raise UpdateError("Unsafe path in wheel.")
        zf.extractall(target)


def check_ytdlp(current: str) -> tuple[bool, str]:
    """Only looks: returns (newer_available, latest_version). Installs nothing."""
    ver, _, _ = latest_wheel("yt-dlp")
    return _norm(ver) > _norm(current), ver


def update_ytdlp(current: str) -> str:
    """Returns a human-readable result. New code is used after restarting the app."""
    ver, url, sha = latest_wheel("yt-dlp")
    if _norm(ver) <= _norm(current):
        return f"yt-dlp is up to date ({current})."
    target = ytdlp_overlay_dir()
    staging = target.with_name(target.name + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    install_wheel(_get(url), sha, staging)
    try:
        _, eurl, esha = latest_wheel("yt-dlp-ejs")
        install_wheel(_get(eurl), esha, staging)
    except Exception:  # noqa: BLE001 - optional component
        pass
    shutil.rmtree(target, ignore_errors=True)
    staging.rename(target)
    return f"yt-dlp updated {current} → {ver}. Restart {APP_NAME} to use it."


def _norm(v: str) -> tuple:
    return tuple(int(x) for x in v.replace("-", ".").split(".") if x.isdigit())
