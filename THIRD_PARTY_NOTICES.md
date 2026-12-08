# Third-party notices

TekGrab's own source code is MIT-licensed (see `LICENSE`). The Windows build bundles or uses
the following components, each under its own license. None of them are modified by TekGrab.

| Component | How TekGrab uses it | License | Source |
|---|---|---|---|
| **yt-dlp** | Python library, bundled; self-updatable into the user's settings folder | The Unlicense (public domain) | https://github.com/yt-dlp/yt-dlp |
| **yt-dlp-ejs** | JavaScript challenge solver package used by yt-dlp | The Unlicense (public domain), bundled JS deps under their own permissive licenses (see the package) | https://github.com/yt-dlp/ejs |
| **FFmpeg** (BtbN "lgpl-shared" Windows build) | Separate programs `ffmpeg.exe` / `ffprobe.exe` + their DLLs, started as child processes; never linked into TekGrab | GNU LGPL v2.1-or-later (this build is configured without GPL or non-free parts) | https://ffmpeg.org/ · build scripts: https://github.com/BtbN/FFmpeg-Builds · exact build name and SHA-256 in `_internal/ffmpeg/SOURCE.txt`, license text in `_internal/ffmpeg/LICENSE.txt` |
| **FFmpeg GPL build** (optional) | Only downloaded when the user clicks *Settings → Download GPL ffmpeg*; stored in the user's settings folder; not redistributed by TekGrab | GNU GPL v3-or-later | https://github.com/BtbN/FFmpeg-Builds |
| **Qt for Python / PySide6 + Qt 6** | GUI toolkit, dynamically linked shared libraries (replaceable in the one-folder build) | GNU LGPL v3 | https://code.qt.io/ · https://doc.qt.io/qtforpython/ |
| **Deno** | JavaScript runtime yt-dlp uses for YouTube player challenges (`_internal/deno/deno.exe`) | MIT | https://github.com/denoland/deno |
| **CPython** | Embedded by PyInstaller | PSF License | https://www.python.org/ |
| yt-dlp optional deps (certifi, brotli, websockets, requests, urllib3, mutagen, pycryptodomex, curl_cffi where present) | Python libraries | MPL-2.0 / MIT / BSD / Apache-2.0 / Public domain (see each package) | PyPI |

## LGPL notes
* FFmpeg and Qt are used as separate, dynamically loaded libraries/programs. You may replace the
  DLLs in `_internal/ffmpeg/bin/` or the Qt DLLs in `_internal/PySide6/` with your own compatible builds.
* Corresponding source code for FFmpeg is available from the links above; on request we will provide
  the exact source archive for the bundled build.

## Content notice
TekGrab is a tool. Download only media you have the right to save, and respect each site's terms.
DRM-protected media is not supported and TekGrab will not attempt to bypass any protection.
