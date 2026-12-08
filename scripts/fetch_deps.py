"""Fetch bundled third-party binaries into vendor/ for the Windows build.

    python scripts/fetch_deps.py               # LGPL ffmpeg + Deno
    python scripts/fetch_deps.py --no-deno
    python scripts/fetch_deps.py --ffmpeg-sha256 <hex>   # pin an exact build

Checksums: ffmpeg is verified against BtbN's published checksums.sha256 (or a pinned hash);
Deno against its .sha256sum release file."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tekgrab.fetchers import fetch_deno, fetch_ffmpeg, ffmpeg_asset  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--ffmpeg-sha256", default=None)
    p.add_argument("--no-deno", action="store_true")
    p.add_argument("--vendor", default=str(ROOT / "vendor"))
    a = p.parse_args()
    vendor = Path(a.vendor)
    vendor.mkdir(exist_ok=True)
    print(f"Fetching {ffmpeg_asset('lgpl')} …", flush=True)
    d = fetch_ffmpeg(vendor / "ffmpeg", "lgpl", a.ffmpeg_sha256)
    print((d / "SOURCE.txt").read_text())
    if not a.no_deno:
        print("Fetching Deno …", flush=True)
        d = fetch_deno(vendor / "deno")
        print((d / "SOURCE.txt").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
