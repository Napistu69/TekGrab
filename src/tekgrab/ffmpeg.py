"""Locating, probing and running ffmpeg as a separate program (never linked)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import threading
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

from . import paths
from .formats import AudioDecision, VideoDecision

EXE = ".exe" if sys.platform == "win32" else ""
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class FFmpegError(RuntimeError):
    pass


class Cancelled(Exception):
    pass


def _bin_in(folder: Path) -> Path | None:
    for cand in (folder / f"ffmpeg{EXE}", folder / "bin" / f"ffmpeg{EXE}"):
        if cand.is_file():
            return cand
    return None


def locate_ffmpeg(variant: str = "bundled", custom: str = "") -> Path | None:
    """Return the ffmpeg executable to use, following the user's choice, then fallbacks."""
    order: list[Path | None] = []
    if variant == "custom" and custom:
        p = Path(custom)
        order.append(p if p.is_file() else _bin_in(p))
    if variant == "gpl":
        order.append(_bin_in(paths.gpl_ffmpeg_dir()))
    order.append(_bin_in(paths.app_base_dir() / "ffmpeg"))
    which = shutil.which("ffmpeg")
    order.append(Path(which) if which else None)
    for p in order:
        if p and p.is_file():
            return p
    return None


def ffprobe_for(ffmpeg: Path) -> Path:
    cand = ffmpeg.with_name(f"ffprobe{EXE}")
    if cand.is_file():
        return cand
    which = shutil.which("ffprobe")
    if which:
        return Path(which)
    raise FFmpegError("ffprobe not found next to ffmpeg")


def _run(args: list[str], timeout: float = 60) -> str:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=_NO_WINDOW).stdout


@lru_cache(maxsize=8)
def list_encoders(ffmpeg: str) -> frozenset[str]:
    out = _run([ffmpeg, "-hide_banner", "-encoders"])
    names = set()
    for line in out.splitlines():
        m = re.match(r"^\s*[VAS][\.F][\.S][\.X][\.B][\.D]\s+(\S+)", line)
        if m and m.group(1) != "=":
            names.add(m.group(1))
    return frozenset(names)


HW_ENCODERS = ("h264_nvenc", "h264_qsv", "h264_amf", "h264_mf")


@lru_cache(maxsize=32)
def encoder_works(ffmpeg: str, encoder: str) -> bool:
    """GPU encoders are listed even without the hardware; try a 0.2 s test encode."""
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=0.2",
                            "-c:v", encoder, "-f", "null", "-"], capture_output=True, timeout=30, creationflags=_NO_WINDOW)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def usable_encoders(ffmpeg: Path) -> frozenset[str]:
    listed = list_encoders(str(ffmpeg))
    return frozenset(e for e in listed if e not in HW_ENCODERS or encoder_works(str(ffmpeg), e))


def ffmpeg_version(ffmpeg: Path) -> str:
    first = _run([str(ffmpeg), "-hide_banner", "-version"]).splitlines()
    return first[0] if first else "unknown"


def is_gpl_build(ffmpeg: Path) -> bool:
    return "--enable-gpl" in _run([str(ffmpeg), "-hide_banner", "-buildconf"])


@dataclass
class StreamInfo:
    vcodec: str | None = None
    acodec: str | None = None
    duration: float = 0.0
    height: int = 0


def probe_file(ffmpeg: Path, path: Path) -> StreamInfo:
    from .formats import normalize_acodec, normalize_vcodec
    out = _run([str(ffprobe_for(ffmpeg)), "-v", "error", "-show_entries",
                "stream=codec_type,codec_name,height:format=duration", "-of", "json", str(path)])
    data = json.loads(out or "{}")
    info = StreamInfo()
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and info.vcodec is None and s.get("codec_name") not in ("mjpeg", "png"):
            info.vcodec = normalize_vcodec(s.get("codec_name"))
            info.height = int(s.get("height") or 0)
        elif s.get("codec_type") == "audio" and info.acodec is None:
            info.acodec = normalize_acodec(s.get("codec_name"))
    try:
        info.duration = float(data.get("format", {}).get("duration") or 0)
    except ValueError:
        pass
    return info


# ---------------------------------------------------------------- encoder choice
H264_ORDER = ["libx264", "h264_nvenc", "h264_qsv", "h264_amf", "h264_mf", "libopenh264"]
WEBM_ORDER = ["libvpx-vp9", "libsvtav1", "libaom-av1", "libvpx"]


def _rate_for_height(height: int) -> str:
    for h, rate in ((4320, "80M"), (2160, "35M"), (1440, "16M"), (1080, "8M"), (720, "5M"), (480, "2500k")):
        if height >= h:
            return rate
    return "1200k"


def video_encoder_args(container: str, encoders: frozenset[str], height: int) -> list[str]:
    if container == "webm":
        for enc in WEBM_ORDER:
            if enc in encoders:
                return {
                    "libvpx-vp9": ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4"],
                    "libsvtav1": ["-c:v", "libsvtav1", "-crf", "35", "-preset", "8"],
                    "libaom-av1": ["-c:v", "libaom-av1", "-crf", "32", "-b:v", "0", "-cpu-used", "6", "-row-mt", "1"],
                    "libvpx": ["-c:v", "libvpx", "-crf", "10", "-b:v", _rate_for_height(height)],
                }[enc]
        raise FFmpegError("This ffmpeg build has no WebM video encoder (VP9/AV1/VP8).")
    # mp4 (and mkv never re-encodes)
    for enc in H264_ORDER:
        if enc in encoders:
            return {
                "libx264": ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"],
                "h264_nvenc": ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "21", "-pix_fmt", "yuv420p"],
                "h264_qsv": ["-c:v", "h264_qsv", "-global_quality", "21"],
                "h264_amf": ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "21", "-qp_p", "21"],
                "h264_mf": ["-c:v", "h264_mf", "-b:v", _rate_for_height(height), "-pix_fmt", "nv12"],
                "libopenh264": ["-c:v", "libopenh264", "-b:v", _rate_for_height(height), "-pix_fmt", "yuv420p"],
            }[enc]
    raise FFmpegError("No H.264 encoder in this ffmpeg build. Enable a GPU or download the GPL ffmpeg in Settings.")


def video_audio_encoder_args(container: str, bitrate: int) -> list[str]:
    if container == "webm":
        return ["-c:a", "libopus", "-b:a", f"{bitrate or 160}k"]
    return ["-c:a", "aac", "-b:a", f"{bitrate or 192}k"]


AUDIO_MUXER = {"mp3": "mp3", "m4a": "ipod", "aac": "adts", "opus": "opus", "ogg": "ogg", "flac": "flac", "wav": "wav"}


def audio_encoder_args(target: str, bitrate: int, encoders: frozenset[str] | None = None) -> list[str]:
    if target == "mp3":
        return ["-c:a", "libmp3lame"] + (["-b:a", f"{bitrate}k"] if bitrate else ["-q:a", "0"])
    if target in ("m4a", "aac"):
        return ["-c:a", "aac", "-b:a", f"{bitrate or 256}k"]
    if target == "opus":
        return ["-c:a", "libopus", "-b:a", f"{bitrate or 160}k"]
    if target == "ogg":
        return ["-c:a", "libvorbis"] + (["-b:a", f"{bitrate}k"] if bitrate else ["-q:a", "6"])
    if target == "flac":
        return ["-c:a", "flac", "-compression_level", "8"]
    if target == "wav":
        return ["-c:a", "pcm_s16le"]
    raise ValueError(target)


SUB_CODEC = {"mp4": "mov_text", "mkv": "srt", "webm": "webvtt"}


@dataclass
class SubtitleFile:
    path: Path
    lang: str


def build_video_cmd(ffmpeg: Path, src: Path, dst: Path, decision: VideoDecision, encoders: frozenset[str],
                    height: int = 0, audio_bitrate: int = 0, subs: list[SubtitleFile] | None = None,
                    metadata: dict[str, str] | None = None) -> list[str]:
    subs = subs or []
    cmd = [str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-i", str(src)]
    for s in subs:
        cmd += ["-i", str(s.path)]
    cmd += ["-map", "0:v:0?", "-map", "0:a?"]
    for i, _ in enumerate(subs, start=1):
        cmd += ["-map", f"{i}:0"]
    cmd += ["-map_metadata", "0"]
    cmd += video_encoder_args(decision.container, encoders, height) if decision.video == "encode" else ["-c:v", "copy"]
    cmd += video_audio_encoder_args(decision.container, audio_bitrate) if decision.audio == "encode" else ["-c:a", "copy"]
    if subs:
        cmd += ["-c:s", SUB_CODEC[decision.container]]
        for k, s in enumerate(subs):
            cmd += [f"-metadata:s:s:{k}", f"language={s.lang}"]
    for key, val in (metadata or {}).items():
        if val:
            cmd += ["-metadata", f"{key}={val}"]
    if decision.container == "mp4":
        cmd += ["-movflags", "+faststart"]
    cmd += ["-f", {"mp4": "mp4", "mkv": "matroska", "webm": "webm"}[decision.container], str(dst)]
    return cmd


def build_audio_cmd(ffmpeg: Path, src: Path, dst: Path, decision: AudioDecision, bitrate: int = 0,
                    metadata: dict[str, str] | None = None) -> list[str]:
    cmd = [str(ffmpeg), "-hide_banner", "-nostdin", "-y", "-i", str(src), "-vn", "-sn", "-map", "0:a:0", "-map_metadata", "0"]
    cmd += ["-c:a", "copy"] if decision.copy else audio_encoder_args(decision.target, bitrate)
    for key, val in (metadata or {}).items():
        if val and decision.target != "wav":
            cmd += ["-metadata", f"{key}={val}"]
    cmd += ["-f", AUDIO_MUXER[decision.target], str(dst)]
    return cmd


def run_ffmpeg(cmd: list[str], duration: float = 0.0, on_progress: Callable[[float], None] | None = None,
               cancel: threading.Event | None = None) -> None:
    """Run ffmpeg, reporting 0..1 progress, killable via `cancel`."""
    full = cmd[:1] + ["-progress", "pipe:1", "-nostats"] + cmd[1:]
    proc = subprocess.Popen(full, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                            errors="replace", creationflags=_NO_WINDOW)
    err_tail: list[str] = []

    def drain_err():
        assert proc.stderr
        for line in proc.stderr:
            err_tail.append(line.rstrip())
            del err_tail[:-25]

    t = threading.Thread(target=drain_err, daemon=True)
    t.start()
    assert proc.stdout
    for line in proc.stdout:
        if cancel is not None and cancel.is_set():
            proc.kill()
            proc.wait()
            raise Cancelled()
        if line.startswith("out_time_us=") and duration > 0 and on_progress:
            try:
                on_progress(min(1.0, int(line.split("=", 1)[1]) / 1e6 / duration))
            except ValueError:
                pass
    rc = proc.wait()
    t.join(timeout=2)
    if cancel is not None and cancel.is_set():
        raise Cancelled()
    if rc != 0:
        raise FFmpegError("ffmpeg failed:\n" + "\n".join(err_tail[-8:]))
