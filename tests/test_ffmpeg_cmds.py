from pathlib import Path

import pytest

from tekgrab import ffmpeg as ff
from tekgrab import formats as fm

FF = Path("/opt/ffmpeg")


def test_remux_uses_stream_copy_and_faststart():
    cmd = ff.build_video_cmd(FF, Path("in.mkv"), Path("out.mp4"), fm.decide_video("mp4", "h264", "aac"), frozenset())
    assert cmd[cmd.index("-c:v") + 1] == "copy" and cmd[cmd.index("-c:a") + 1] == "copy"
    assert "+faststart" in cmd and cmd[-2:] == ["mp4", "out.mp4"]


def test_h264_encoder_preference_and_lgpl_fallback():
    d = fm.decide_video("mp4", "vp9", "opus", compat=True)
    gpl = ff.build_video_cmd(FF, Path("a"), Path("b.mp4"), d, frozenset({"libx264", "libopenh264"}), 1080)
    assert gpl[gpl.index("-c:v") + 1] == "libx264"
    lgpl = ff.build_video_cmd(FF, Path("a"), Path("b.mp4"), d, frozenset({"libopenh264", "aac"}), 1080)
    assert lgpl[lgpl.index("-c:v") + 1] == "libopenh264" and "8M" in lgpl
    assert lgpl[lgpl.index("-c:a") + 1] == "aac"


def test_no_h264_encoder_gives_clear_error():
    with pytest.raises(ff.FFmpegError, match="GPL ffmpeg"):
        ff.video_encoder_args("mp4", frozenset({"libvpx-vp9"}), 720)


def test_webm_reencode_uses_vp9_and_opus():
    d = fm.decide_video("webm", "h264", "aac")
    cmd = ff.build_video_cmd(FF, Path("a"), Path("b.webm"), d, frozenset({"libvpx-vp9", "libopus"}), 720)
    assert cmd[cmd.index("-c:v") + 1] == "libvpx-vp9" and cmd[cmd.index("-c:a") + 1] == "libopus"


def test_subtitles_are_mapped_with_container_codec():
    subs = [ff.SubtitleFile(Path("x.en.srt"), "en"), ff.SubtitleFile(Path("x.de.srt"), "de")]
    cmd = ff.build_video_cmd(FF, Path("a.mp4"), Path("b.mp4"), fm.decide_video("mp4", "h264", "aac"), frozenset(), subs=subs)
    assert cmd.count("-i") == 3 and "mov_text" in cmd and "language=de" in cmd
    mkv = ff.build_video_cmd(FF, Path("a"), Path("b.mkv"), fm.decide_video("mkv", "h264", "aac"), frozenset(), subs=subs)
    assert mkv[mkv.index("-c:s") + 1] == "srt"


@pytest.mark.parametrize("target,src,bitrate,expect", [
    ("mp3", "opus", 192, ["-c:a", "libmp3lame", "-b:a", "192k"]),
    ("mp3", "opus", 0, ["-c:a", "libmp3lame", "-q:a", "0"]),
    ("m4a", "aac", 128, ["-c:a", "copy"]),
    ("aac", "opus", 0, ["-c:a", "aac", "-b:a", "256k"]),
    ("ogg", "opus", 0, ["-c:a", "copy"]),
    ("ogg", "aac", 160, ["-c:a", "libvorbis", "-b:a", "160k"]),
    ("flac", "aac", 0, ["-c:a", "flac"]),
    ("wav", "aac", 0, ["-c:a", "pcm_s16le"]),
])
def test_audio_cmds(target, src, bitrate, expect):
    cmd = ff.build_audio_cmd(FF, Path("in"), Path(f"out.{target}"), fm.decide_audio(target, src), bitrate)
    i = cmd.index("-c:a")
    assert cmd[i:i + len(expect)] == expect
    assert cmd[-2] == ff.AUDIO_MUXER[target]


def test_encoder_list_parsing(monkeypatch):
    sample = """Encoders:
 V..... = Video
 ------
 V....D libopenh264          OpenH264
 V..... h264_qsv             QSV
 A....D aac                  AAC
"""
    monkeypatch.setattr(ff, "_run", lambda *a, **k: sample)
    ff.list_encoders.cache_clear()
    assert ff.list_encoders("x") == frozenset({"libopenh264", "h264_qsv", "aac"})
    ff.list_encoders.cache_clear()
