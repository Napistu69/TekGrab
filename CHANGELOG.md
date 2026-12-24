# Changelog

All notable changes to TekGrab. Versions follow semantic versioning (major.minor.patch).

## 0.2.2 (2026-12-24)
- Settings → Appearance: clicking a built-in theme preset now clears saved custom colour overrides so the chosen theme takes effect immediately.
- Jungle theme: unified the split title bar and About heading to spring-green "Tek" + white "Grab" to match the rest of the TekTribe suite.
- Added a NOTICE file documenting PySide6/shiboken6 (LGPL-3.0), yt-dlp, and FFmpeg.
- CI: upgraded GitHub Actions workflow steps off deprecated Node.js 20 majors.

## 0.2.1 (2026-12-17)
- README: the Installer and portable zip are on the Releases page now (it said "from the next release on").
- Jungle: a soft, rounded dark band now sits behind the text that was straight on the bright green background: the window title, the page headings and the lines under them, the Downloads row and its empty note, the Queue buttons and its empty note, and "Clear history". The Jungle colours are unchanged, and the band only appears where the background is bright, so Ember looks as before.
- About: the small "GitHub · overseer.ae" links are in the theme's accent colour instead of dark blue, so they are easy to read.

## 0.2.0 (2026-12-15)
- Default theme is now called simply "Ember" (old "TekTribe Ember" settings still load as Ember).
- New "Jungle" theme: text #FFFFFF, accent #55FF00, background #00AA00, buttons #00FF7F.
- Every release now ships a Windows Installer (updates in place, keeps shortcuts), a portable zip and SHA256SUMS.txt.
- In-app GitHub link, update check and README point at the current repository, Napistu69/TekGrab.

## 0.1.0 (2026-12-10)
* First version: paste a link (video, playlist or channel), pick video or audio-only, quality and
  format, and download through a queue with pause, resume, cancel and retry.
* Video: MP4, MKV, WebM (144p to 8K). Audio: MP3, M4A, AAC, Opus, OGG, FLAC, WAV, with a bitrate picker.
* Subtitles, Smart Mode, proxy, cookies from your browser, and a manual "Update yt-dlp" button.
* DRM-protected media is reported as "not supported".
* Bundled LGPL ffmpeg (run as a separate program), pinned to a dated BtbN build; optional GPL
  ffmpeg download in Settings. Deno bundled for YouTube.
* Settings and About screens. About links to GitHub and overseer.ae.
* First-run notice: you're responsible for what you download.
* Licence texts for the bundled components in the `licenses/` folder. mutagen (GPL) is left out of
  the Windows build.
* New glass window (replaces the first plain window): slim title bar or the normal Windows frame, sidebar with
  Download, Queue, History, Settings and About, 4K-aware. 7 colour themes with TekTribe Ember as default, custom
  text/accent/background/button colours with a live preview, font, size and UI scale. Optional Windows 11 Mica
  (off by default).
* Download cards with real progress, speed and time left; pause, resume, cancel, retry, remove, open folder.
* Smart presets in the sidebar (4 built in, save your own). History of finished downloads, kept on your PC.
* Live monitor shows measured values only (speed, slots in use, converting, free disk space).
* Video thumbnail after Fetch (through your proxy/cookie settings).
* yt-dlp update check only when you press the button; the "update ready" note appears only if your check finds one.
* Optional "check for a newer TekGrab" (Settings → General, off by default; nothing is sent about you).
* First-run notice, About and confirmations drawn in glass inside the window.
* Deno pinned to v2.9.9 with its SHA-256, like ffmpeg. `packaging/build_windows.ps1` builds the zip on a PC
  exactly like CI, with a GUI smoke test (`TekGrab.exe --smoke-gui`).
