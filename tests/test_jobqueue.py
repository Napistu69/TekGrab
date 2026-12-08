import threading
from pathlib import Path

from tekgrab import engine
from tekgrab.ffmpeg import Cancelled
from tekgrab.formats import DrmError
from tekgrab.jobqueue import CANCELLED, DONE, FAILED, PAUSED, UNSUPPORTED, JobQueue
from tekgrab.settings import Settings


def make_queue(fn, concurrency=2):
    s = Settings()
    s.concurrency = concurrency
    return JobQueue(lambda: s, downloader=fn)


def test_success_and_progress():
    def fake(url, spec, settings, progress, cancel, in_playlist):
        progress(engine.Progress("downloading", 0.5))
        return Path("/tmp/x.mp4")
    q = make_queue(fake)
    job = q.add("u", engine.OutputSpec())
    assert q.wait_idle(5)
    assert job.state == DONE and job.output == Path("/tmp/x.mp4") and job.fraction == 1.0


def test_failure_then_retry():
    calls = []

    def flaky(url, spec, settings, progress, cancel, in_playlist):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("HTTP Error 403")
        return Path("/tmp/ok")
    q = make_queue(flaky)
    job = q.add("u", engine.OutputSpec())
    q.wait_idle(5)
    assert job.state == FAILED and "403" in job.message
    q.retry(job.id)
    q.wait_idle(5)
    assert job.state == DONE and job.attempts == 2


def test_drm_is_reported_as_not_supported():
    def drm(*a):
        raise DrmError("Not supported: this media is DRM-protected.")
    q = make_queue(drm)
    job = q.add("u", engine.OutputSpec())
    q.wait_idle(5)
    assert job.state == UNSUPPORTED and "DRM" in job.message


def _blocking(started: threading.Event):
    def fn(url, spec, settings, progress, cancel, in_playlist):
        started.set()
        if not cancel.wait(5):
            return Path("/tmp/done")
        raise Cancelled()
    return fn


def test_pause_resume_and_cancel():
    started = threading.Event()
    q = make_queue(_blocking(started))
    job = q.add("u", engine.OutputSpec())
    assert started.wait(2)
    q.pause(job.id)
    q.wait_idle(5)
    assert job.state == PAUSED
    started.clear()
    q.resume(job.id)
    assert started.wait(2)
    q.cancel(job.id)
    q.wait_idle(5)
    assert job.state == CANCELLED
    q.retry(job.id)
    assert started.wait(2)
    q.cancel(job.id)
    q.wait_idle(5)


def test_concurrency_limit():
    running, peak, lock = [0], [0], threading.Lock()
    gate = threading.Event()

    def fn(url, spec, settings, progress, cancel, in_playlist):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        gate.wait(2)
        with lock:
            running[0] -= 1
        return Path("/tmp/x")
    q = make_queue(fn, concurrency=2)
    for i in range(5):
        q.add(f"u{i}", engine.OutputSpec())
    threading.Timer(0.3, gate.set).start()
    assert q.wait_idle(10)
    assert peak[0] == 2
    assert all(j.state == DONE for j in q.jobs())


def test_queued_job_can_be_paused_and_removed():
    gate = threading.Event()
    q = make_queue(lambda *a: (gate.wait(2), Path("/tmp/x"))[1], concurrency=1)
    first = q.add("a", engine.OutputSpec())
    second = q.add("b", engine.OutputSpec())
    q.pause(second.id)
    assert second.state == PAUSED
    q.cancel(second.id)
    q.remove(second.id)
    assert q.get(second.id) is None
    gate.set()
    q.wait_idle(5)
    assert first.state == DONE
