# TekGrab

Open-source (MIT) video & audio downloader for Windows, built on **yt-dlp** and **ffmpeg** with a
**PySide6** GUI. macOS/Linux run from source today; packaged builds are planned.

![TekGrab main window](docs/screenshot.png)

## Getting started (plain-language guide)

**What it does.** TekGrab saves videos and audio from a link to your computer. Paste a link to a
video, playlist or channel, choose video or audio-only and the quality, and it downloads it. It's
free and open source (MIT licence).

**Install on Windows**
1. Download the Windows zip (`TekGrab-<version>-win64.zip`) from the TekGrab page on GitHub:
   https://github.com/Napistu69/TekGrab (under *Releases*, once the first release is published).
2. Right-click the zip and choose **Extract All…**. Pick a folder you'll remember, for example
   inside your Downloads folder.
3. Open that folder and double-click **TekGrab.exe**. Nothing else needs installing: the video
   tools it uses are already inside the folder. Keep the folder together, because TekGrab needs the
   files next to it.

*If Windows shows a blue "Windows protected your PC" message:* this happens with new programs that
aren't code-signed yet. If you downloaded the zip from the official GitHub page, click
**More info**, then **Run anyway**.

**Use it**
1. Copy a video link from your browser.
2. Click **Paste** in TekGrab, then **Fetch**. TekGrab shows the title and what it will do.
3. Choose **Video** or **Audio only**, the container (MP4, MKV, WebM, or MP3 and others for audio)
   and the quality.
4. Click **Add to queue**. You can pause, resume, cancel or retry items in the queue.
5. Click **Open folder** to find your files. They go to `Downloads\TekGrab` unless you change the
   folder in *File → Settings*.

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
