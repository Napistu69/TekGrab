"""End to end through the real glass UI: a real yt-dlp + ffmpeg download of a local clip, and a real DRM refusal.
No internet: both are served from a local HTTP server."""
import functools
import http.server
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication  # noqa: E402

from tekgrab.jobqueue import DONE  # noqa: E402
from tekgrab.settings import Settings  # noqa: E402

FFMPEG = os.environ.get("TEKGRAB_TEST_FFMPEG") or shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(not FFMPEG, reason="ffmpeg not available")

MPD = """<?xml version="1.0" encoding="UTF-8"?>
<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" xmlns:cenc="urn:mpeg:cenc:2013" type="static" mediaPresentationDuration="PT3S"
     minBufferTime="PT1S" profiles="urn:mpeg:dash:profile:isoff-on-demand:2011">
 <Period><AdaptationSet mimeType="video/mp4" contentType="video">
  <ContentProtection schemeIdUri="urn:mpeg:dash:mp4protection:2011" value="cenc"/>
  <ContentProtection schemeIdUri="urn:uuid:edef8ba9-79d6-4ace-a3c8-27dcd51d21ed"/>
  <Representation id="v1" bandwidth="500000" width="640" height="360" codecs="avc1.64001e"><BaseURL>v.mp4</BaseURL></Representation>
 </AdaptationSet></Period>
</MPD>"""


def _has(enc):
    return f" {enc} " in subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    root = tmp_path_factory.mktemp("www")
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264" if _has("libx264") else "libopenh264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(root / "clip.mp4")], check=True)
    (root / "locked.mpd").write_text(MPD, encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def pump(app, secs, until):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        if until():
            return True
        time.sleep(0.02)
    return until()


@pytest.fixture
def win(app, tmp_path, isolated_config):
    from tekgrab.gui.theme.manager import install
    from tekgrab.gui.window import TekGrabWindow
    install(isolated_config)
    s = Settings()
    s.output_dir = str(tmp_path / "out")
    s.ffmpeg_variant, s.ffmpeg_custom_path, s.js_runtime = "custom", FFMPEG, "none"
    w = TekGrabWindow(s, startup_checks=False)
    w.open_path = lambda p: w.__dict__.setdefault("opened", []).append(Path(p))
    w.resize(1300, 860)
    w.show()
    yield w
    w.queue.wait_idle(10)
    w.close()


def test_real_local_download_through_the_ui(app, win, server):
    page = win.download_page
    page.url.edit.setText(f"{server}/clip.mp4")
    page.url.go.click()                                                   # Fetch
    assert pump(app, 30, lambda: win.probe is not None or win.probe_error)
    assert not win.probe_error, win.probe_error
    assert page.title.text() == "clip" and "not listed" in page.meta.text()
    assert page.plan.text().startswith("Plan:") and "doesn't list sizes" in page.plan.text()
    page.container.set_current("mp4", emit=True)
    page.add_btn.click()                                                  # Add to queue
    assert pump(app, 90, lambda: win.queue.jobs() and win.queue.jobs()[0].state in (DONE, "Failed"))
    job = win.queue.jobs()[0]
    assert job.state == DONE, job.message
    pump(app, 1, lambda: False)
    assert job.output.is_file() and job.output.suffix == ".mp4" and job.output.stat().st_size > 10_000
    card = page.jobs.cards[job.id]
    assert card.chip.text() == "Done" and job.output.name in card.left.text()
    assert win.history.entries[0].path == str(job.output)                # history persisted
    win.navigate("history")
    card.btn_folder.click()
    assert win.opened[-1] == job.output.parent
    shot = os.environ.get("TEKGRAB_SHOT_DONE")
    if shot:
        win.navigate("download")
        pump(app, 0.5, lambda: False)
        win.ensure_backdrop()
        assert win.grab().save(shot)


def test_real_drm_refusal_through_the_ui(app, win, server):
    page = win.download_page
    page.url.edit.setText(f"{server}/locked.mpd")
    page.url.go.click()
    assert pump(app, 30, lambda: bool(win.probe_error))
    assert win.probe is None and "DRM-protected" in win.probe_error
    assert page.status_chip.isVisibleTo(win) and page.status_chip.text() == "Not supported"
    assert not page.add_btn.isEnabled()
    assert win.queue.jobs() == []
