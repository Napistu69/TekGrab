# Changelog

All notable changes to TekGrab. Versions follow semantic versioning (major.minor.patch).

## 0.1.0 (not yet released)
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
