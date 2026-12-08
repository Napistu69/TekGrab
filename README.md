# TekGrab

Open-source (MIT) video & audio downloader for Windows, built on **yt-dlp** and **ffmpeg** with a
**PySide6** GUI. macOS/Linux run from source today; packaged builds are planned.

![TekGrab main window](docs/screenshot.png)

## Features (v1)
* Paste a link: single video, playlist or channel (pick items with checkboxes).
* Quality picker 144p → 8K; **video**: MP4, MKV, WebM; **audio only**: MP3, M4A (AAC), AAC (raw), Opus, OGG, FLAC, WAV with a bitrate picker.
* **Remux when possible, re-encode only when needed** (shown before you download):

  | Output | Stream copy (no quality loss) when the source is… | Otherwise |
  |---|---|---|
  | MP4 | H.264/HEVC/AV1/VP9 video + AAC/MP3/Opus audio | re-encode (H.264 + AAC). *Compatibility mode* forces H.264 + AAC |
  | MKV | anything | never re-encodes |
  | WebM | VP9/AV1/VP8 + Opus/Vorbis | re-encode (VP9 + Opus) |
  | M4A / AAC | AAC | AAC encode |
  | Opus | Opus | libopus encode |
  | OGG | Opus / Vorbis | Vorbis encode |
  | MP3 | MP3 | LAME encode (CBR at chosen bitrate, or VBR V0 for "best") |
  | FLAC / WAV | FLAC (FLAC only) | lossless decode (no quality gain over a lossy source) |
* Download queue: progress, speed, ETA, pause/resume (continues the partial file), cancel, retry, parallel downloads.
* Output folder and filename template (yt-dlp syntax), separate playlist template.
* Subtitles: save `.srt`, optionally embed (mov_text in MP4, SRT in MKV, WebVTT in WebM).
* **Smart Mode**: remembers your last choices; paste/Download goes straight to the queue.
* Proxy (HTTP/HTTPS/SOCKS), cookies from your browser (for age-restricted/private lists you can access).
* DRM-protected media is detected and reported as **not supported**.
* Settings saved as JSON in `%APPDATA%\TekGrab\settings.json` (macOS: `~/Library/Application Support/TekGrab`, Linux: `~/.config/tekgrab`).
* *Tools → Update yt-dlp*: fetches the newest yt-dlp wheel from PyPI, checks its SHA-256, uses it after restart.
* Bundled **LGPL** ffmpeg (run as a separate program). *Settings → Download GPL ffmpeg* fetches a GPL build (adds x264/x265) for your own machine.

## Run from source
```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"        # Windows: .venv\Scripts\pip
.venv/bin/python -m tekgrab              # GUI
.venv/bin/python -m tekgrab --cli URL --audio mp3 --bitrate 320
.venv/bin/python -m tekgrab --cli URL --container mkv --height 2160 --subs --embed-subs
```
Needs ffmpeg/ffprobe on PATH (or `python scripts/fetch_deps.py` on Windows) and, for YouTube, a
JavaScript runtime (Deno is bundled on Windows; otherwise deno/node/bun on PATH).

## Build the Windows zip
```powershell
pip install -e ".[dev]"
python scripts/fetch_deps.py            # LGPL ffmpeg (shared) + Deno into vendor/, SHA-256 checked
python -m pytest
pyinstaller packaging/tekgrab.spec --noconfirm
# -> dist/TekGrab/TekGrab.exe (GUI) and dist/TekGrab/tekgrab-cli.exe
```
The GitHub Actions workflow `.github/workflows/build-windows.yml` does the same on `windows-latest`
and uploads `TekGrab-<version>-win64.zip` (+ `.sha256`) as a build artifact.

## Tests
`python -m pytest` runs unit tests (format selection, remux/re-encode tables, ffmpeg command
building, settings, queue state machine, updater/fetcher checks), local end-to-end downloads
through yt-dlp + ffmpeg from a local HTTP server, and a headless GUI smoke test
(`QT_QPA_PLATFORM=offscreen`). `TEKGRAB_TEST_FFMPEG=/path/to/ffmpeg` picks the ffmpeg to test
with; `TEKGRAB_SCREENSHOT=docs/screenshot.png` re-renders the screenshot.

## Renaming
The product name lives in one constant: `src/tekgrab/branding.py` (`APP_NAME`).

## License
MIT for TekGrab's code. Third-party components: see `THIRD_PARTY_NOTICES.md`.
Clean-room: TekGrab is designed from public yt-dlp/ffmpeg behaviour only; it contains no code,
assets or text from any commercial downloader.
