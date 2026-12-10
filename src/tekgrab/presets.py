"""Smart presets: one-click output choices shown in the sidebar (no Qt).

Four built-in presets plus any the user saves; user presets live in presets.json in the settings folder."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from . import paths
from .formats import AUDIO_BITRATES, AUDIO_FORMATS, VIDEO_CONTAINERS
from .settings import SmartPreset


@dataclass
class Preset:
    name: str
    choice: SmartPreset
    builtin: bool = False

    @property
    def icon(self) -> str:
        return "music" if self.choice.mode == "audio" else "film"


BUILTIN = [
    Preset("Video 1080p MP4", SmartPreset("video", "mp4", 1080, "mp3", 0, False, False), True),
    Preset("Music MP3 320", SmartPreset("audio", "mp4", 1080, "mp3", 320, False, False), True),
    Preset("Podcast Opus", SmartPreset("audio", "mp4", 1080, "opus", 96, False, False), True),
    Preset("Archive MKV best", SmartPreset("video", "mkv", 0, "mp3", 0, True, True), True),
]


def _valid(c: SmartPreset) -> bool:
    return (c.mode in ("video", "audio") and c.container in VIDEO_CONTAINERS and c.audio_format in AUDIO_FORMATS
            and c.audio_bitrate in AUDIO_BITRATES and isinstance(c.max_height, int) and c.max_height >= 0)


class PresetStore:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else paths.config_dir() / "presets.json"
        self.user: list[Preset] = []
        self.load()

    def all(self) -> list[Preset]:
        return BUILTIN + self.user

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = []
        names = {f.name for f in fields(SmartPreset)}
        out = []
        for item in raw if isinstance(raw, list) else []:
            if not (isinstance(item, dict) and isinstance(item.get("name"), str) and isinstance(item.get("choice"), dict)):
                continue
            try:
                c = SmartPreset(**{k: v for k, v in item["choice"].items() if k in names})
            except TypeError:
                continue
            if _valid(c) and item["name"].strip():
                out.append(Preset(item["name"].strip()[:40], c))
        self.user = out

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".presets-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump([{"name": p.name, "choice": asdict(p.choice)} for p in self.user], fh, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    def add(self, name: str, choice: SmartPreset) -> Preset:
        name = name.strip()[:40] or "My preset"
        self.user = [p for p in self.user if p.name != name]
        p = Preset(name, SmartPreset(**asdict(choice)))
        self.user.append(p)
        self.save()
        return p

    def remove(self, name: str) -> None:
        self.user = [p for p in self.user if p.name != name]
        self.save()
