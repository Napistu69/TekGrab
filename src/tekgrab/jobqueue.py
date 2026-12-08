"""Thread-based download queue with pause / resume / cancel / retry (no Qt dependency)."""
from __future__ import annotations

import itertools
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import engine
from .ffmpeg import Cancelled
from .formats import DrmError
from .settings import Settings

QUEUED, RUNNING, PAUSED, DONE, FAILED, CANCELLED, UNSUPPORTED = (
    "Queued", "Running", "Paused", "Done", "Failed", "Cancelled", "Not supported")
ACTIVE = (QUEUED, RUNNING)
_ids = itertools.count(1)


@dataclass
class Job:
    url: str
    spec: engine.OutputSpec
    title: str = ""
    in_playlist: bool = False
    id: int = field(default_factory=lambda: next(_ids))
    state: str = QUEUED
    stage: str = ""
    fraction: float = 0.0
    speed: float | None = None
    eta: float | None = None
    message: str = ""
    output: Path | None = None
    attempts: int = 0
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)
    _pause_requested: bool = field(default=False, repr=False)


Downloader = Callable[..., Path]


class JobQueue:
    def __init__(self, settings_provider: Callable[[], Settings], on_update: Callable[[Job], None] | None = None,
                 downloader: Downloader | None = None):
        self._settings = settings_provider
        self._on_update = on_update or (lambda j: None)
        self._download = downloader or engine.download
        self._jobs: dict[int, Job] = {}
        self._lock = threading.RLock()
        self._threads: dict[int, threading.Thread] = {}

    # ------------------------------------------------------------ public API
    def jobs(self) -> list[Job]:
        with self._lock:
            return list(self._jobs.values())

    def get(self, job_id: int) -> Job | None:
        return self._jobs.get(job_id)

    def add(self, url: str, spec: engine.OutputSpec, title: str = "", in_playlist: bool = False) -> Job:
        job = Job(url=url, spec=spec, title=title or url, in_playlist=in_playlist)
        with self._lock:
            self._jobs[job.id] = job
        self._notify(job)
        self._pump()
        return job

    def pause(self, job_id: int) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            if job.state == QUEUED:
                job.state = PAUSED
                self._notify(job)
            elif job.state == RUNNING:
                job._pause_requested = True
                job._cancel.set()

    def resume(self, job_id: int) -> None:
        self._requeue(job_id, (PAUSED,))

    def retry(self, job_id: int) -> None:
        self._requeue(job_id, (FAILED, CANCELLED))

    def cancel(self, job_id: int) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            if job.state == RUNNING:
                job._pause_requested = False
                job._cancel.set()
            elif job.state in (QUEUED, PAUSED):
                job.state = CANCELLED
                self._notify(job)

    def remove(self, job_id: int) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job and job.state not in ACTIVE:
                del self._jobs[job_id]

    def clear_finished(self) -> None:
        with self._lock:
            for jid in [j.id for j in self._jobs.values() if j.state in (DONE, CANCELLED)]:
                del self._jobs[jid]

    def wait_idle(self, timeout: float = 600) -> bool:
        import time
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with self._lock:
                if not any(j.state in ACTIVE for j in self._jobs.values()):
                    return True
            time.sleep(0.05)
        return False

    # ------------------------------------------------------------ internals
    def _requeue(self, job_id: int, from_states: tuple[str, ...]) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job.state not in from_states:
                return
            job.state, job.message, job._cancel = QUEUED, "", threading.Event()
            job._pause_requested = False
        self._notify(job)
        self._pump()

    def _notify(self, job: Job) -> None:
        try:
            self._on_update(job)
        except Exception:  # noqa: BLE001 - UI callback must never kill a worker
            pass

    def _pump(self) -> None:
        with self._lock:
            limit = max(1, self._settings().concurrency)
            running = sum(1 for j in self._jobs.values() if j.state == RUNNING)
            for job in self._jobs.values():
                if running >= limit:
                    break
                if job.state == QUEUED:
                    job.state, job.stage, job.attempts = RUNNING, "starting", job.attempts + 1
                    running += 1
                    t = threading.Thread(target=self._run, args=(job,), daemon=True, name=f"job-{job.id}")
                    self._threads[job.id] = t
                    self._notify(job)
                    t.start()

    def _run(self, job: Job) -> None:
        def progress(p: engine.Progress):
            job.stage, job.fraction, job.speed, job.eta, job.message = p.stage, p.fraction, p.speed, p.eta, p.text
            self._notify(job)
        try:
            job.output = self._download(job.url, job.spec, self._settings(), progress, job._cancel, job.in_playlist)
            job.state, job.fraction, job.message = DONE, 1.0, str(job.output)
        except Cancelled:
            job.state = PAUSED if job._pause_requested else CANCELLED
            if not job._pause_requested and self._download is engine.download:
                engine.discard_partial(job.url, job.spec, self._settings())
            job.message = "Paused (will resume from the partial file)" if job._pause_requested else "Cancelled"
        except DrmError as exc:
            job.state, job.message = UNSUPPORTED, str(exc)
        except Exception as exc:  # noqa: BLE001
            job.state, job.message = FAILED, str(exc) or exc.__class__.__name__
        finally:
            job.speed = job.eta = None
            self._threads.pop(job.id, None)
            self._notify(job)
            self._pump()
