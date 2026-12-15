# TekGrab

Open-source (MIT) video & audio downloader for Windows, built on **yt-dlp** and **ffmpeg** with a
**PySide6** GUI. macOS/Linux run from source today; packaged builds are planned.

![TekGrab main window, first start](docs/screenshot.png)

| A finished download | Settings | Appearance |
|---|---|---|
| ![Finished local download](docs/screenshot-download-done.png) | ![Settings](docs/screenshot-settings.png) | ![Appearance](docs/screenshot-appearance.png) |

Screenshots are real renders of the app (no sample data), made with `scripts/render_shots.py`; the finished
download is a real local test clip downloaded by the end-to-end test.

## Getting started (plain-language guide)

**What it does.** TekGrab saves videos and audio from a link to your computer. Paste a link to a
video, playlist or channel, choose video or audio-only and the quality, and it downloads it. It's
free and open source (MIT licence).

**Install on Windows**
**Windows, two ways** (on the [Releases page](https://github.com/Napistu69/TekGrab/releases), from the next release on):
- **Installer (recommended):** `TekGrab-<version>-win64-setup.exe`. Installs for you only, no admin rights needed. A newer
  version installs over the old one in the same place, so your Start-menu and desktop shortcuts keep working.
- **Portable:** `TekGrab-<version>-win64-portable.zip`. Unzip it anywhere and double-click **`TekGrab.exe`** in the `TekGrab`
  folder. Keep the folder together. The video tools it uses are already inside it.
- **`SHA256SUMS.txt`** lists the checksum of both files, so you can check a download is complete and unchanged.

(TekGrab 0.1.0 shipped only as `TekGrab-0.1.0-win64.zip`.)

*If Windows shows a blue "Windows protected your PC" message:* this happens with new programs that
aren't code-signed yet. If you downloaded the zip from the official GitHub page, click
**More info**, then **Run anyway**.

**Use it**
1. Copy a video link from your browser.
2. Click **Paste** in TekGrab, then **Fetch**. TekGrab shows the title and what it will do.
3. Choose **Video** or **Audio**, the format (MP4, MKV, WebM, or MP3 and others for audio)
   and the quality. Or click a **Smart preset** in the sidebar. The *Plan* line says whether the file
   is copied as it is (fast, no quality loss) or converted.
4. Click **Add to queue**. Each download gets a card with progress, speed and time left, and
   buttons to pause, resume, cancel or try again. Finished downloads are listed under **History**.
5. Click **Open folder** to find your files. They go to `Downloads\TekGrab` unless you change the
   folder in **Settings → General**.

**Looks.** Settings → Appearance has 8 colour themes (Ember is the default; Jungle is the deep forest-green one), your own text,
accent, background and button colours, font and size, UI scale for 4K screens, and a choice between the
slim glass title bar and the normal Windows one.

**Privacy.** TekGrab only goes online for the links you give it. It never checks for updates on its own:
yt-dlp and TekGrab update checks run only when you press the button (or switch on the TekGrab start-up
check in Settings → General). No tracking, no account.

**Your responsibility.** You're responsible for what you download. Only save media you have the
right to save, and respect each site's terms. DRM-protected content isn't supported.

The technical details follow below.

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
* **Check for yt-dlp update** (Download screen, Settings → Advanced): looks on PyPI; only if a newer one exists does a
  note offer to install it (wheel SHA-256 checked, used after restart).
* Optional TekGrab update check (Settings → General, off by default): one request to the GitHub releases API.
* History of finished downloads (`history.json`) and your own Smart presets (`presets.json`), next to the settings.
* Live monitor with measured values only: download speed, slots in use, converting jobs, free disk space.
* Glass UI with 7 themes and custom colours; the look is a reusable kit for other TekTribe tools (`docs/GLASS_KIT.md`).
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
One command on a Windows PC with Python 3.12 (same steps as CI: venv, pinned ffmpeg + Deno, tests,
PyInstaller, smoke test, installer, portable zip, SHA256SUMS.txt):
```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# -> release\TekGrab-<version>-win64-setup.exe, TekGrab-<version>-win64-portable.zip, SHA256SUMS.txt
# (the installer needs Inno Setup 6 or 7; add -SkipInstaller for the zip only)
```
Both the LGPL ffmpeg (BtbN `autobuild-2026-12-07-13-42`) and Deno (`v2.9.9`) are pinned with SHA-256
checksums in `src/tekgrab/fetchers.py`.
The GitHub Actions workflow `.github/workflows/build-windows.yml` does the same on `windows-latest`
and uploads the installer, portable zip and `SHA256SUMS.txt` as a build artifact (never as a release).

## Tests
`python -m pytest` runs unit tests (format selection, remux/re-encode tables, ffmpeg command
building, settings, queue state machine, updater/fetcher checks), local end-to-end downloads
through yt-dlp + ffmpeg from a local HTTP server, and headless GUI tests (`QT_QPA_PLATFORM=offscreen`),
including a real local download and a real DRM refusal driven through the window's own buttons.
`TEKGRAB_TEST_FFMPEG=/path/to/ffmpeg` picks the ffmpeg to test with. Screenshots:
`QT_SCALE_FACTOR=1.5 python scripts/render_shots.py --out docs`.

## Renaming
The product name lives in one constant: `src/tekgrab/branding.py` (`APP_NAME`).

## License
MIT for TekGrab's code. Third-party components: see `THIRD_PARTY_NOTICES.md`.
Clean-room: TekGrab is designed from public yt-dlp/ffmpeg behaviour only; it contains no code,
assets or text from any commercial downloader.
