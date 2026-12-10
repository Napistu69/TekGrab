"""Pure format-selection and remux-vs-re-encode logic (no I/O, fully unit-tested).

Two stages:
1. *Selection* — pick concrete yt-dlp format IDs that avoid re-encoding when possible.
2. *Decision* — given the codecs actually downloaded (from ffprobe), decide per stream
   whether the final container can take them as-is (remux / stream copy) or must re-encode.
"""
from __future__ import annotations

from dataclasses import dataclass, field

VIDEO_CONTAINERS = ("mp4", "mkv", "webm")
AUDIO_FORMATS = ("mp3", "m4a", "aac", "opus", "ogg", "flac", "wav")
LOSSLESS_AUDIO = ("flac", "wav")

# (label, max height; 0 = best available)
QUALITY_LADDER = [
    ("Best available", 0),
    ("8K (4320p)", 4320),
    ("4K (2160p)", 2160),
    ("1440p", 1440),
    ("1080p", 1080),
    ("720p", 720),
    ("480p", 480),
    ("360p", 360),
    ("240p", 240),
    ("144p", 144),
]
AUDIO_BITRATES = [0, 320, 256, 192, 160, 128, 96, 64]   # 0 = best / original

# Which codecs each container accepts without re-encoding. None = anything (Matroska).
CONTAINER_VIDEO: dict[str, set[str] | None] = {
    "mp4": {"h264", "hevc", "av1", "vp9"},
    "webm": {"vp8", "vp9", "av1"},
    "mkv": None,
}
CONTAINER_AUDIO: dict[str, set[str] | None] = {
    "mp4": {"aac", "mp3", "opus", "ac3", "eac3", "flac", "alac"},
    "webm": {"opus", "vorbis"},
    "mkv": None,
}
# "Compatibility mode" for MP4: only H.264 + AAC plays everywhere (old TVs, editors, phones).
COMPAT_VIDEO = {"h264"}
COMPAT_AUDIO = {"aac"}

# Preference among accepted codecs at equal resolution (higher wins).
VIDEO_PREF = {
    "mp4": {"h264": 4, "av1": 3, "vp9": 2, "hevc": 1},
    "webm": {"av1": 3, "vp9": 2, "vp8": 1},
    "mkv": {"av1": 4, "vp9": 3, "hevc": 2, "h264": 1},
}
AUDIO_PREF = {
    "mp4": {"aac": 3, "mp3": 2, "opus": 1},
    "webm": {"opus": 2, "vorbis": 1},
    "mkv": {"opus": 2, "aac": 1},
}

# Audio-only target -> source codecs that can be stream-copied into it.
AUDIO_COPYABLE = {
    "mp3": {"mp3"},
    "m4a": {"aac", "alac"},
    "aac": {"aac"},
    "opus": {"opus"},
    "ogg": {"opus", "vorbis", "flac"},
    "flac": {"flac"},
    "wav": set(),            # always decoded to PCM
}
AUDIO_EXT = {"mp3": "mp3", "m4a": "m4a", "aac": "aac", "opus": "opus", "ogg": "ogg", "flac": "flac", "wav": "wav"}


class DrmError(Exception):
    """The media is DRM-protected; TekGrab does not support it."""


def is_drm_message(msg: object) -> bool:
    return "drm" in str(msg).lower()


def normalize_vcodec(codec: str | None) -> str | None:
    if not codec or codec == "none":
        return None
    c = codec.lower().split(".")[0]
    if c in ("avc1", "avc3", "h264", "avc"):
        return "h264"
    if c in ("hev1", "hvc1", "h265", "hevc"):
        return "hevc"
    if c in ("vp09", "vp9"):
        return "vp9"
    if c in ("vp08", "vp8"):
        return "vp8"
    if c in ("av01", "av1"):
        return "av1"
    return c


def normalize_acodec(codec: str | None) -> str | None:
    if not codec or codec == "none":
        return None
    c = codec.lower().split(".")[0]
    if c in ("mp4a", "aac"):
        return "aac"
    if c in ("mp3", "mp3float"):
        return "mp3"
    if c in ("ac-3", "ac3"):
        return "ac3"
    if c in ("ec-3", "eac3"):
        return "eac3"
    if c.startswith("pcm"):
        return "pcm"
    return c


def _accepts(allowed: set[str] | None, codec: str | None) -> bool:
    return allowed is None or (codec is not None and codec in allowed)


def video_allowed(container: str, compat: bool) -> set[str] | None:
    if container == "mp4" and compat:
        return COMPAT_VIDEO
    return CONTAINER_VIDEO[container]


def audio_allowed(container: str, compat: bool) -> set[str] | None:
    if container == "mp4" and compat:
        return COMPAT_AUDIO
    return CONTAINER_AUDIO[container]


# ---------------------------------------------------------------- selection
@dataclass
class Selection:
    format_spec: str
    video_id: str | None = None
    audio_id: str | None = None
    vcodec: str | None = None
    acodec: str | None = None
    height: int | None = None
    abr: float | None = None
    merge_container: str | None = None   # what yt-dlp should merge into
    notes: list[str] = field(default_factory=list)


def generic_video_spec(max_height: int) -> str:
    if max_height:
        h = max_height
        return f"bv*[height<={h}]+ba/b[height<={h}]/wv*+ba/w"
    return "bv*+ba/b"


def _usable(formats: list[dict]) -> list[dict]:
    usable = [f for f in formats or [] if f.get("format_id") and not f.get("has_drm")]
    if formats and not usable and all(f.get("has_drm") for f in formats):
        raise DrmError("This media is DRM protected")
    return usable


def _is_video(f: dict) -> bool:
    return f.get("vcodec") not in (None, "none") or (f.get("height") or 0) > 0


def _has_audio(f: dict) -> bool:
    ac = f.get("acodec")
    if ac == "none":
        return False
    return ac is not None or not _is_video(f) or f.get("vcodec") is None


def select_video(formats: list[dict], container: str, max_height: int = 0, compat: bool = False) -> Selection:
    if container not in VIDEO_CONTAINERS:
        raise ValueError(f"unknown video container {container!r}")
    fmts = _usable(formats)
    vids = [f for f in fmts if _is_video(f)]
    if not vids:
        return Selection(format_spec=generic_video_spec(max_height), merge_container="mkv" if container != "mp4" else "mp4",
                         notes=["No format list; letting yt-dlp choose."])
    vallow = video_allowed(container, compat)
    aallow = audio_allowed(container, compat)
    vpref = VIDEO_PREF[container]
    apref = AUDIO_PREF[container]

    def h(f):
        return int(f.get("height") or 0)

    if max_height:
        within = [f for f in vids if 0 < h(f) <= max_height]
        if not within:
            lowest = min((h(f) for f in vids), default=0)
            within = [f for f in vids if h(f) == lowest]
    else:
        within = vids

    def vkey(f):
        vc = normalize_vcodec(f.get("vcodec"))
        return (h(f), 1 if _accepts(vallow, vc) else 0, float(f.get("fps") or 0),
                vpref.get(vc or "", 0), float(f.get("vbr") or f.get("tbr") or 0))

    best = max(within, key=vkey)
    sel = Selection(format_spec="", video_id=best["format_id"], vcodec=normalize_vcodec(best.get("vcodec")), height=h(best) or None)

    if best.get("acodec") not in (None, "none") and _has_audio(best):
        sel.acodec = normalize_acodec(best.get("acodec"))
        sel.format_spec = best["format_id"]
    else:
        auds = [f for f in fmts if not _is_video(f) and f.get("acodec") != "none"]
        if auds:
            def akey(f):
                ac = normalize_acodec(f.get("acodec"))
                return (1 if _accepts(aallow, ac) else 0, int(f.get("language_preference") or 0),
                        apref.get(ac or "", 0), float(f.get("abr") or f.get("tbr") or 0))
            a = max(auds, key=akey)
            sel.audio_id = a["format_id"]
            sel.acodec = normalize_acodec(a.get("acodec"))
            sel.abr = a.get("abr")
            sel.format_spec = f"{best['format_id']}+{a['format_id']}"
        else:
            sel.format_spec = best["format_id"]
    sel.format_spec += "/" + generic_video_spec(max_height)

    d = decide_video(container, sel.vcodec, sel.acodec, compat)
    sel.merge_container = container if not d.any_encode else "mkv"
    sel.notes.append(d.summary)
    return sel


def select_audio(formats: list[dict], target: str) -> Selection:
    if target not in AUDIO_FORMATS:
        raise ValueError(f"unknown audio format {target!r}")
    fmts = _usable(formats)
    auds = [f for f in fmts if not _is_video(f) and f.get("acodec") != "none"]
    if not auds:
        auds = [f for f in fmts if f.get("acodec") not in ("none",)]
    if not auds:
        return Selection(format_spec="ba/b", notes=["No format list; letting yt-dlp choose best audio."])
    copyable = AUDIO_COPYABLE[target]

    def akey(f):
        ac = normalize_acodec(f.get("acodec"))
        # Real, directly downloadable files first. YouTube also lists codec-less HLS playlists
        # (e.g. "233") that look like the biggest audio but answer 403 Forbidden.
        known = 1 if f.get("acodec") not in (None, "") else 0
        direct = 1 if str(f.get("protocol") or "https").startswith("http") and "m3u8" not in str(f.get("protocol") or "") else 0
        plain = 0 if "drc" in str(f.get("format_id") or "").lower() or "drc" in str(f.get("format_note") or "").lower() else 1
        return (known, direct, 1 if ac in copyable else 0, plain, int(f.get("language_preference") or 0), 0 if _is_video(f) else 1,
                float(f.get("abr") or f.get("tbr") or 0))

    a = max(auds, key=akey)
    sel = Selection(format_spec=f"{a['format_id']}/ba/b", audio_id=a["format_id"],
                    acodec=normalize_acodec(a.get("acodec")), abr=a.get("abr"))
    sel.notes.append(decide_audio(target, sel.acodec).summary)
    return sel


# ---------------------------------------------------------------- decisions
@dataclass
class VideoDecision:
    container: str
    video: str   # "copy" | "encode" | "none"
    audio: str   # "copy" | "encode" | "none"

    @property
    def any_encode(self) -> bool:
        return "encode" in (self.video, self.audio)

    @property
    def summary(self) -> str:
        if not self.any_encode:
            return f"Remux into {self.container.upper()} (no re-encode)"
        parts = []
        if self.video == "encode":
            parts.append("video")
        if self.audio == "encode":
            parts.append("audio")
        return f"Re-encode {' + '.join(parts)} for {self.container.upper()}"


def decide_video(container: str, vcodec: str | None, acodec: str | None, compat: bool = False) -> VideoDecision:
    vallow = video_allowed(container, compat)
    aallow = audio_allowed(container, compat)
    v = "none" if vcodec is None else ("copy" if _accepts(vallow, vcodec) else "encode")
    a = "none" if acodec is None else ("copy" if _accepts(aallow, acodec) else "encode")
    return VideoDecision(container, v, a)


@dataclass
class AudioDecision:
    target: str
    copy: bool
    ext: str

    @property
    def summary(self) -> str:
        if self.copy:
            return f"Remux audio into .{self.ext} (no re-encode)"
        if self.target in LOSSLESS_AUDIO:
            return f"Decode to {self.target.upper()} (lossless container, no quality gain over the source)"
        return f"Re-encode audio to {self.target.upper()}"


def decide_audio(target: str, acodec: str | None, force_encode: bool = False) -> AudioDecision:
    copy = (not force_encode) and acodec is not None and acodec in AUDIO_COPYABLE[target]
    return AudioDecision(target, copy, AUDIO_EXT[target])


def available_heights(formats: list[dict]) -> list[int]:
    return sorted({int(f.get("height") or 0) for f in formats or [] if _is_video(f) and f.get("height")}, reverse=True)
