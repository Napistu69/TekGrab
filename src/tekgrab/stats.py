"""Live monitor numbers, all measured, none invented (no Qt).

Speed and counts come from the download queue's own progress reports; free space comes from the disk."""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from .jobqueue import PAUSED, QUEUED, RUNNING


@dataclass
class Stats:
    downloading: int = 0
    converting: int = 0
    waiting: int = 0
    paused: int = 0
    slots: int = 1
    speed: float = 0.0              # bytes/s, sum over running downloads
    free: int | None = None         # bytes free on the output drive (None = unknown)
    total: int | None = None

    @property
    def active(self) -> int:
        return self.downloading + self.converting


def disk_space(folder: str | Path) -> tuple[int, int] | None:
    """(free, total) bytes for the drive holding folder; walks up to the nearest folder that exists."""
    p = Path(folder).expanduser()
    for cand in (p, *p.parents):
        if cand.exists():
            try:
                u = shutil.disk_usage(cand)
                return u.free, u.total
            except OSError:
                return None
    return None


def snapshot(jobs, slots: int, output_dir: str | Path) -> Stats:
    s = Stats(slots=max(1, slots))
    for j in jobs:
        if j.state == RUNNING:
            if j.stage == "converting":
                s.converting += 1
            else:
                s.downloading += 1
                s.speed += float(j.speed or 0)
        elif j.state == QUEUED:
            s.waiting += 1
        elif j.state == PAUSED:
            s.paused += 1
    space = disk_space(output_dir)
    if space:
        s.free, s.total = space
    return s
