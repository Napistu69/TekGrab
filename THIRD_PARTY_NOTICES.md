# Third-party notices

TekGrab's own source code is MIT-licensed (see `LICENSE`). The Windows build bundles or uses
the following components, each under its own license. None of them are modified by TekGrab.
The full license texts are in the `licenses/` folder next to this file.

| Component | How TekGrab uses it | License | License text | Source |
|---|---|---|---|---|
| **yt-dlp** | Python library, bundled; self-updatable into the user's settings folder | The Unlicense (public domain) | `licenses/yt-dlp-Unlicense.txt` | https://github.com/yt-dlp/yt-dlp |
| **yt-dlp-ejs** | JavaScript challenge solver package used by yt-dlp | The Unlicense (public domain); its bundled JS parts are MIT / ISC | `licenses/yt-dlp-Unlicense.txt` | https://github.com/yt-dlp/ejs |
| **FFmpeg** (BtbN "lgpl-shared" Windows build, dated release `autobuild-2026-12-07-13-42`, FFmpeg `n9.1-12-g79619c55e3`) | Separate programs `ffmpeg.exe` / `ffprobe.exe` + their DLLs, started as child processes; never linked into TekGrab | **GNU LGPL v3-or-later** (built with `--enable-version3`; no GPL or non-free parts) | `licenses/FFmpeg-LGPL-3.0.txt` (and `_internal/ffmpeg/LICENSE.txt`) | Dated release: https://github.com/BtbN/FFmpeg-Builds/releases/tag/autobuild-2026-12-07-13-42 · build scripts: https://github.com/BtbN/FFmpeg-Builds/tree/autobuild-2026-12-07-13-42 · FFmpeg source: https://github.com/FFmpeg/FFmpeg/commit/79619c55e3 · exact file name and SHA-256 in `_internal/ffmpeg/SOURCE.txt` |
| **FFmpeg GPL build** (optional) | Only downloaded when the user clicks *Settings → Download GPL ffmpeg*; stored in the user's settings folder; not redistributed by TekGrab | GNU GPL v3-or-later | (included in that download) | Same dated BtbN release as above |
| **Qt for Python / PySide6 + Qt 6** | GUI toolkit, dynamically linked shared libraries (replaceable in the one-folder build) | GNU LGPL v3 | `licenses/LGPL-3.0.txt` + `licenses/GPL-3.0.txt` | https://code.qt.io/ · https://doc.qt.io/qtforpython/ |
| **Shiboken6** | Python/C++ binding library used by PySide6, dynamically linked | GNU LGPL v3 | `licenses/LGPL-3.0.txt` + `licenses/GPL-3.0.txt` | https://doc.qt.io/qtforpython/ |
| **Deno** | JavaScript runtime yt-dlp uses for YouTube player challenges (`_internal/deno/deno.exe`) | MIT | `licenses/Deno-MIT.txt` | https://github.com/denoland/deno |
| **CPython** | Embedded by PyInstaller | PSF License v2 | `licenses/CPython-PSF.txt` | https://www.python.org/ |
| yt-dlp optional deps (certifi, brotli, websockets, requests, urllib3, pycryptodomex, curl_cffi where present) | Python libraries | MPL-2.0 / MIT / BSD / Apache-2.0 / Public domain (see each package) | (see each package) | PyPI |

## Not included: mutagen
yt-dlp can optionally use **mutagen**, which is licensed under the **GNU GPL v2-or-later**. TekGrab
does not use it (it is only needed for embedding cover art), so the Windows build deliberately
leaves it out (`excludes=["mutagen"]` in `packaging/tekgrab.spec`). TekGrab's build therefore
ships no GPL library.

## LGPL notes
* FFmpeg and Qt/Shiboken are used as separate programs or dynamically loaded libraries. You may
  replace the DLLs in `_internal/ffmpeg/bin/` or the Qt DLLs in `_internal/PySide6/` with your own
  compatible builds.
* Corresponding source code for the bundled FFmpeg build is available from the dated BtbN release
  linked above (dated releases are kept; the "latest" tag is rebuilt daily). On request we will
  also provide the exact source archive for the bundled build.

## Content notice
TekGrab is a tool. You are responsible for what you download: download only media you have the
right to save, and respect each site's terms.
DRM-protected media is not supported and TekGrab will not attempt to bypass any protection.
