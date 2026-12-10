"""End-to-end through yt-dlp + ffmpeg against a local HTTP server (no internet needed)."""
import functools
import http.server
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from tekgrab import engine
from tekgrab import formats as fm
from tekgrab.ffmpeg import probe_file
from tekgrab.settings import Settings

FFMPEG = os.environ.get("TEKGRAB_TEST_FFMPEG") or shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg not available")


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    root = tmp_path_factory.mktemp("www")
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264" if _has(FFMPEG, "libx264") else "libopenh264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(root / "clip.mp4")], check=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/clip.mp4"
    httpd.shutdown()


def _has(ff, enc):
    out = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return f" {enc} " in out


@pytest.fixture
def settings(tmp_path):
    s = Settings()
    s.output_dir = str(tmp_path / "out")
    s.ffmpeg_variant = "custom"
    s.ffmpeg_custom_path = FFMPEG
    s.js_runtime = "none"
    return s


def _ff():
    return Path(FFMPEG)


def test_probe_direct_file(server, settings):
    r = engine.probe(server, settings)
    assert r.kind == "video" and r.info


def test_mp4_remux(server, settings):
    stages = []
    out = engine.download(server, engine.OutputSpec("video", "mp4", 1080), settings, lambda p: stages.append(p.stage))
    info = probe_file(_ff(), out)
    assert out.suffix == ".mp4" and (info.vcodec, info.acodec, info.height) == ("h264", "aac", 360)
    assert stages[-1] == "done"
    assert not (Path(settings.output_dir) / engine.TMP_DIRNAME).exists()


def test_existing_file_is_never_overwritten(server, settings):
    a = engine.download(server, engine.OutputSpec("video", "mkv", 0), settings)
    b = engine.download(server, engine.OutputSpec("video", "mkv", 0), settings)
    assert a != b and a.exists() and b.exists() and b.stem.endswith("(1)")


@pytest.mark.skipif(not FFMPEG or not _has(FFMPEG, "libvpx-vp9"), reason="no VP9 encoder")
def test_webm_reencode(server, settings):
    out = engine.download(server, engine.OutputSpec("video", "webm", 0), settings)
    info = probe_file(_ff(), out)
    assert out.suffix == ".webm" and info.vcodec == "vp9" and info.acodec == "opus"


@pytest.mark.parametrize("target,codec", [("mp3", "mp3"), ("m4a", "aac"), ("aac", "aac"), ("opus", "opus"),
                                          ("ogg", "vorbis"), ("flac", "flac"), ("wav", "pcm")])
def test_audio_outputs(server, settings, target, codec):
    out = engine.download(server, engine.OutputSpec("audio", audio_format=target, audio_bitrate=128), settings)
    info = probe_file(_ff(), out)
    assert out.suffix == "." + fm.AUDIO_EXT[target]
    assert info.acodec == codec and info.vcodec is None


def test_drm_errors_become_friendly(settings):
    from tekgrab.ytdlp_loader import yt_dlp
    err = engine._friendly(yt_dlp.utils.DownloadError("ERROR: [generic] x: This video is DRM protected"))
    assert isinstance(err, fm.DrmError) and "Not supported" in str(err)


@pytest.mark.parametrize("mode", ["audio", "video"])
def test_download_never_reprocesses_an_already_processed_result(server, settings, monkeypatch, mode):
    """Regression: TekGrab handed yt-dlp an already processed result to download again. YouTube answered the
    stale per-format fields with HTTP 403 (live: Caminandes 3, MP3). Each download must start from raw data."""
    import yt_dlp
    real = yt_dlp.YoutubeDL.process_ie_result
    seen = []

    def spy(self, ie_result, download=True, extra_info=None):
        seen.append((download, bool(ie_result.get("_tekgrab_processed"))))
        out = real(self, ie_result, download, extra_info)
        if not download and isinstance(out, dict):
            out["_tekgrab_processed"] = True
        return out

    monkeypatch.setattr(yt_dlp.YoutubeDL, "process_ie_result", spy)
    spec = engine.OutputSpec("audio", audio_format="mp3") if mode == "audio" else engine.OutputSpec("video", "mp4", 0)
    engine.download(server, spec, settings)
    downloads = [stale for dl, stale in seen if dl]
    assert downloads and not any(downloads)
