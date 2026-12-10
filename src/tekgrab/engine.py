"""yt-dlp + ffmpeg orchestration: probe a URL, download one item, finalize the file."""
from __future__ import annotations

import copy

import hashlib
import shutil
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import formats as fm
from .ffmpeg import (Cancelled, FFmpegError, SubtitleFile, build_audio_cmd, build_video_cmd, usable_encoders,
                     locate_ffmpeg, probe_file, run_ffmpeg)
from .settings import Settings
from .ytdlp_loader import yt_dlp


TMP_DIRNAME = ".tekgrab-tmp"


class EngineError(Exception):
    pass


@dataclass
class OutputSpec:
    mode: str = "video"            # video | audio
    container: str = "mp4"
    max_height: int = 1080
    audio_format: str = "mp3"
    audio_bitrate: int = 0
    subtitles: bool = False
    embed_subtitles: bool = False

    @classmethod
    def from_preset(cls, p) -> "OutputSpec":
        return cls(p.mode, p.container, p.max_height, p.audio_format, p.audio_bitrate, p.subtitles, p.embed_subtitles)

    def label(self) -> str:
        if self.mode == "audio":
            br = f" {self.audio_bitrate}k" if self.audio_bitrate else ""
            return f"{self.audio_format.upper()}{br}"
        q = f"{self.max_height}p" if self.max_height else "best"
        return f"{self.container.upper()} {q}"


@dataclass
class ProbeEntry:
    url: str
    title: str
    duration: float | None = None


@dataclass
class ProbeResult:
    kind: str                       # video | playlist
    title: str
    url: str
    info: dict | None = None        # full info for single videos
    entries: list[ProbeEntry] = field(default_factory=list)
    heights: list[int] = field(default_factory=list)
    duration: float | None = None
    uploader: str | None = None


class _QuietLogger:
    def __init__(self, sink: Callable[[str], None] | None = None):
        self.sink = sink
        self.last_error = ""

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        if self.sink:
            self.sink(f"warning: {msg}")

    def error(self, msg):
        self.last_error = str(msg)
        if self.sink:
            self.sink(str(msg))


def _js_runtimes(settings: Settings) -> dict | None:
    rt = settings.js_runtime
    if rt == "none":
        return {}
    if rt != "auto":
        return {rt: ({"path": settings.js_runtime_path} if settings.js_runtime_path else {})}
    found: dict = {}
    from .paths import app_base_dir
    for name in ("deno.exe", "deno"):
        cand = app_base_dir() / "deno" / name
        if cand.is_file():
            found["deno"] = {"path": str(cand)}
            break
    for name in ("deno", "node", "bun"):
        if name not in found and shutil.which(name):
            found[name] = {}
    return found or None


def base_options(settings: Settings, logger: _QuietLogger | None = None) -> dict:
    opts: dict = {
        "quiet": True,
        "no_warnings": False,
        "noprogress": True,
        "logger": logger or _QuietLogger(),
        "continuedl": True,
        "retries": 5,
        "fragment_retries": 10,
        "noplaylist": True,
        "windowsfilenames": True,
        "trim_file_name": 180,
    }
    ff = locate_ffmpeg(settings.ffmpeg_variant, settings.ffmpeg_custom_path)
    if ff:
        opts["ffmpeg_location"] = str(ff.parent)
    if settings.proxy.strip():
        opts["proxy"] = settings.proxy.strip()
    if settings.cookies_browser:
        opts["cookiesfrombrowser"] = (settings.cookies_browser, settings.cookies_profile or None, None, None)
    rts = _js_runtimes(settings)
    if rts is not None:
        opts["js_runtimes"] = rts
    return opts


def _friendly(exc: Exception, logger: _QuietLogger | None = None) -> Exception:
    msg = str(exc) or (logger.last_error if logger else "")
    if fm.is_drm_message(msg) or isinstance(exc, fm.DrmError):
        return fm.DrmError("Not supported: this media is DRM-protected. TekGrab only downloads unprotected content.")
    msg = msg.replace("ERROR: ", "").strip()
    return EngineError(msg or exc.__class__.__name__)


def probe(url: str, settings: Settings) -> ProbeResult:
    logger = _QuietLogger()
    opts = base_options(settings, logger)
    opts.update({"noplaylist": False, "extract_flat": "in_playlist", "playlistend": settings.playlist_limit,
                 "skip_download": True})
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if info and info.get("_type") in ("playlist", "multi_video"):
                entries = list(info.get("entries") or [])
                # Channel roots can return tabs (Videos/Shorts/Live) as nested playlists: expand the first.
                if entries and all((e or {}).get("ie_key") == "YoutubeTab" or (e or {}).get("_type") == "playlist" for e in entries) \
                        and len(entries) <= 5:
                    sub = ydl.extract_info(entries[0].get("url") or entries[0].get("webpage_url"), download=False)
                    if sub and sub.get("entries") is not None:
                        info = {**sub, "title": info.get("title") or sub.get("title")}
                        entries = list(sub.get("entries") or [])
                out = []
                for e in entries[: settings.playlist_limit]:
                    if not e:
                        continue
                    link = e.get("webpage_url") or e.get("url")
                    if not link:
                        continue
                    if e.get("ie_key") == "Youtube" and not str(link).startswith("http"):
                        link = f"https://www.youtube.com/watch?v={link}"
                    out.append(ProbeEntry(link, e.get("title") or link, e.get("duration")))
                return ProbeResult("playlist", info.get("title") or url, url, entries=out)
            if info and info.get("_type") == "url":
                info = ydl.extract_info(info["url"], download=False)
    except Exception as exc:  # noqa: BLE001 - yt-dlp raises many types
        raise _friendly(exc, logger) from exc
    if not info:
        raise EngineError("Nothing found at this link.")
    fmts = info.get("formats") or []
    if fmts and all(f.get("has_drm") for f in fmts):
        raise fm.DrmError("Not supported: this media is DRM-protected. TekGrab only downloads unprotected content.")
    return ProbeResult("video", info.get("title") or url, url, info=info, heights=fm.available_heights(fmts),
                       duration=info.get("duration"), uploader=info.get("uploader"))


def plan_summary(info: dict, spec: OutputSpec, settings: Settings) -> str:
    try:
        if spec.mode == "audio":
            sel = fm.select_audio(info.get("formats") or [], spec.audio_format)
            src = f"{sel.acodec or '?'} {int(sel.abr) if sel.abr else ''}k".strip()
            return f"Source audio: {src} → {sel.notes[-1]}"
        sel = fm.select_video(info.get("formats") or [], spec.container, spec.max_height, settings.compat_h264)
        return f"Source: {sel.vcodec or '?'} {sel.height or ''}p + {sel.acodec or '?'} → {sel.notes[-1]}"
    except fm.DrmError:
        return "Not supported: DRM-protected"


@dataclass
class Progress:
    stage: str = "queued"           # downloading | converting | done
    fraction: float = 0.0
    speed: float | None = None      # bytes/s
    eta: float | None = None
    text: str = ""


def download(url: str, spec: OutputSpec, settings: Settings, on_progress: Callable[[Progress], None] | None = None,
             cancel: threading.Event | None = None, in_playlist: bool = False) -> Path:
    """Download one item and return the final file path. Raises DrmError, EngineError, Cancelled."""
    cancel = cancel or threading.Event()
    emit = on_progress or (lambda p: None)
    logger = _QuietLogger()
    out_dir = Path(settings.output_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    job_dir = job_dir_for(url, spec, settings)
    job_dir.mkdir(parents=True, exist_ok=True)
    template = settings.playlist_template if in_playlist else settings.filename_template
    ffmpeg = locate_ffmpeg(settings.ffmpeg_variant, settings.ffmpeg_custom_path)
    if ffmpeg is None:
        raise EngineError("ffmpeg not found. Reinstall TekGrab or set a custom ffmpeg in Settings.")

    def hook(d):
        if cancel.is_set():
            raise yt_dlp.utils.DownloadCancelled("cancelled")
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            frac = (d.get("downloaded_bytes", 0) / total) if total else 0.0
            emit(Progress("downloading", min(frac, 1.0), d.get("speed"), d.get("eta"), d.get("_percent_str", "").strip()))

    opts = base_options(settings, logger)
    opts.update({
        "paths": {"home": str(job_dir), "temp": str(job_dir)},
        "outtmpl": {"default": template},
        "progress_hooks": [hook],
        "noplaylist": True,
    })
    if spec.subtitles:
        langs = [s.strip() for s in settings.subtitle_langs.split(",") if s.strip()] or ["en"]
        opts.update({"writesubtitles": True, "writeautomaticsub": True, "subtitleslangs": langs,
                     "subtitlesformat": "srt/vtt/best"})
        opts["postprocessors"] = [{"key": "FFmpegSubtitlesConvertor", "format": "srt", "when": "before_dl"}]

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            # Keep the raw extractor result for the real download. Re-processing an already processed
            # result leaves stale per-format fields behind, and YouTube answers those with 403 Forbidden
            # (found live on Caminandes 3, audio only). The processed copy is only used to choose formats.
            raw = ydl.extract_info(url, download=False, process=False)
            if raw is None:
                raise EngineError("Nothing found at this link.")
            info = ydl.process_ie_result(copy.deepcopy(raw), download=False)
            if info is None:
                raise EngineError("Nothing found at this link.")
            fmts = info.get("formats") or []
            if spec.mode == "audio":
                sel = fm.select_audio(fmts, spec.audio_format)
            else:
                sel = fm.select_video(fmts, spec.container, spec.max_height, settings.compat_h264)
        if cancel.is_set():
            raise Cancelled()
        opts["format"] = sel.format_spec
        if spec.mode == "video":
            opts["merge_output_format"] = sel.merge_container or "mkv"
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                result = ydl.process_ie_result(copy.deepcopy(raw), download=True)
        except yt_dlp.utils.DownloadError as exc:
            if not (spec.subtitles and "subtitle" in str(exc).lower()) or cancel.is_set():
                raise
            # Subtitles are a bonus: never fail the whole download because of them.
            emit(Progress("downloading", 0.0, text="Subtitles unavailable; continuing without them"))
            for key in ("writesubtitles", "writeautomaticsub", "subtitleslangs", "subtitlesformat", "postprocessors"):
                opts.pop(key, None)
            with yt_dlp.YoutubeDL(opts) as ydl:
                result = ydl.process_ie_result(copy.deepcopy(raw), download=True)
    except Cancelled:
        raise
    except yt_dlp.utils.DownloadCancelled as exc:
        raise Cancelled() from exc
    except fm.DrmError as exc:
        raise _friendly(exc) from exc
    except Exception as exc:  # noqa: BLE001
        if cancel.is_set():
            raise Cancelled() from exc
        raise _friendly(exc, logger) from exc

    downloads = result.get("requested_downloads") or [{}]
    src = Path(downloads[0].get("filepath") or downloads[0].get("_filename") or "")
    if not src.is_file():
        raise EngineError("Download finished but the file was not found.")
    subs = _collect_subs(result, src)
    meta = {"title": result.get("title") or "", "artist": result.get("uploader") or result.get("artist") or "",
            "date": (result.get("upload_date") or "")[:4], "comment": result.get("webpage_url") or url}
    try:
        rel = src.relative_to(job_dir)
    except ValueError:
        rel = Path(src.name)

    emit(Progress("converting", 0.0, text="Checking codecs"))
    stream = probe_file(ffmpeg, src)

    # Everything below works inside the private job folder; only the finished file is moved out.
    if spec.mode == "audio":
        decision = fm.decide_audio(spec.audio_format, stream.acodec)
        work = src.with_suffix("." + decision.ext)
        if work != src or not decision.copy or stream.vcodec:
            tmp = work.with_name(work.stem + ".tekgrab-part" + work.suffix)
            cmd = build_audio_cmd(ffmpeg, src, tmp, decision, spec.audio_bitrate, meta)
            _convert(cmd, stream.duration, emit, cancel, decision.summary)
            tmp.replace(work)
    else:
        decision = fm.decide_video(spec.container, stream.vcodec, stream.acodec, settings.compat_h264)
        embed = subs if spec.embed_subtitles else []
        encoders = usable_encoders(ffmpeg) if decision.video == "encode" else frozenset()
        work = src.with_suffix("." + spec.container)
        if decision.any_encode or embed or work != src:
            tmp = work.with_name(work.stem + ".tekgrab-part" + work.suffix)
            cmd = build_video_cmd(ffmpeg, src, tmp, decision, encoders, stream.height, spec.audio_bitrate, embed, meta)
            _convert(cmd, stream.duration, emit, cancel, decision.summary + (" + embed subtitles" if embed else ""))
            tmp.replace(work)

    final = unique_path(out_dir / rel.with_suffix(work.suffix))
    final.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(work), str(final))
    if subs and (settings.keep_srt_files or not spec.embed_subtitles):
        for sub in subs:
            if sub.path.is_file():
                shutil.move(str(sub.path), str(unique_path(final.parent / (final.stem + f".{sub.lang}.srt"))))
    shutil.rmtree(job_dir, ignore_errors=True)
    _rmdir_if_empty(job_dir.parent)
    emit(Progress("done", 1.0, text=decision.summary))
    return final


def unique_path(p: Path) -> Path:
    """Never overwrite an existing file: append (1), (2)..."""
    if not p.exists():
        return p
    for i in range(1, 10000):
        cand = p.with_name(f"{p.stem} ({i}){p.suffix}")
        if not cand.exists():
            return cand
    raise EngineError(f"Too many files named {p.name}")


def job_dir_for(url: str, spec: OutputSpec, settings: Settings) -> Path:
    key = hashlib.sha1(f"{url}|{spec}".encode()).hexdigest()[:16]
    return Path(settings.output_dir).expanduser() / TMP_DIRNAME / key


def discard_partial(url: str, spec: OutputSpec, settings: Settings) -> None:
    """Remove partial data of a cancelled job (paused jobs keep it so they can resume)."""
    d = job_dir_for(url, spec, settings)
    shutil.rmtree(d, ignore_errors=True)
    _rmdir_if_empty(d.parent)


def _rmdir_if_empty(d: Path) -> None:
    try:
        d.rmdir()
    except OSError:
        pass


def _convert(cmd, duration, emit, cancel, label):
    emit(Progress("converting", 0.0, text=label))
    try:
        run_ffmpeg(cmd, duration, lambda f: emit(Progress("converting", f, text=label)), cancel)
    except FFmpegError as exc:
        raise EngineError(str(exc)) from exc
    except Cancelled:
        Path(cmd[-1]).unlink(missing_ok=True)
        raise


def _collect_subs(result: dict, media: Path) -> list[SubtitleFile]:
    found: list[SubtitleFile] = []
    for lang, sub in (result.get("requested_subtitles") or {}).items():
        p = sub.get("filepath")
        if p:
            path = Path(p)
            if path.suffix != ".srt" and path.with_suffix(".srt").is_file():
                path = path.with_suffix(".srt")
            if path.is_file():
                found.append(SubtitleFile(path, lang.split("-")[0][:3]))
    if not found:
        for path in media.parent.glob(f"{_glob_escape(media.stem)}.*.srt"):
            found.append(SubtitleFile(path, path.suffixes[-2].lstrip(".")[:3] if len(path.suffixes) >= 2 else "und"))
    return found


def _glob_escape(s: str) -> str:
    return "".join(f"[{c}]" if c in "[]*?" else c for c in s)
