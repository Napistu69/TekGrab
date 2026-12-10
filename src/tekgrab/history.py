"""Finished-download history, kept in history.json next to settings.json (no Qt, no network)."""
from __future__ import annotations

import json
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from pathlib import Path

from . import paths

LIMIT = 500


@dataclass
class Entry:
    title: str
    url: str
    path: str                 # the saved file
    label: str                # e.g. "1080p · MP4"
    mode: str = "video"       # video | audio
    finished: str = ""        # local time, ISO 8601
    size: int = 0             # bytes, 0 = unknown
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    @property
    def when(self) -> datetime | None:
        try:
            return datetime.fromisoformat(self.finished)
        except (TypeError, ValueError):
            return None


class History:
    def __init__(self, path: Path | None = None, limit: int = LIMIT):
        self.path = Path(path) if path else paths.config_dir() / "history.json"
        self.limit = limit
        self.entries: list[Entry] = []     # newest first
        self.load()

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = []
        names = {f.name for f in fields(Entry)}
        out = []
        for item in raw if isinstance(raw, list) else []:
            if isinstance(item, dict) and isinstance(item.get("title"), str) and isinstance(item.get("path"), str):
                clean = {k: v for k, v in item.items() if k in names}
                try:
                    out.append(Entry(**clean))
                except TypeError:
                    continue
        self.entries = out[: self.limit]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".history-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump([asdict(e) for e in self.entries], fh, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    def add(self, title: str, url: str, path: Path | str, label: str, mode: str = "video",
            finished: datetime | None = None) -> Entry:
        p = Path(path)
        try:
            size = p.stat().st_size
        except OSError:
            size = 0
        e = Entry(title=title, url=url, path=str(p), label=label, mode=mode,
                  finished=(finished or datetime.now()).isoformat(timespec="seconds"), size=size)
        self.entries.insert(0, e)
        del self.entries[self.limit:]
        self.save()
        return e

    def remove(self, entry_id: str) -> None:
        self.entries = [e for e in self.entries if e.id != entry_id]
        self.save()

    def clear(self) -> None:
        self.entries = []
        self.save()
