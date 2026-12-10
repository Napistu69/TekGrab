"""Sample data for the mock-up screens. Titles are open-licensed films / made-up names, no real user data."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FakeJob:
    title: str
    detail: str          # "1080p · MP4 · remux (no re-encode)"
    state: str           # downloading | converting | paused | queued | failed | done
    percent: int
    speed: str = ""
    eta: str = ""
    size: str = ""
    duration: str = ""
    hue: int = 150
    audio: bool = False
    note: str = ""


QUEUE = [
    FakeJob("Caminandes 3: Llamigos", "1080p · MP4 · remux, no re-encode", "downloading", 62, "8.4 MB/s", "0:12 left", "41 of 66 MB", "2:30", 150),
    FakeJob("Sintel – Third Open Movie", "2160p (4K) · MKV · remux, no re-encode", "downloading", 34, "21.9 MB/s", "1:48 left", "312 of 918 MB", "14:48", 28),
    FakeJob("Lo-fi study mix, 2 hours", "Audio · MP3 · 320 kbps · converting", "converting", 88, "ffmpeg", "0:41 left", "288 of 330 MB", "2:00:11", 265, audio=True),
    FakeJob("Big Buck Bunny (60 fps)", "1440p · WebM · remux, no re-encode", "paused", 17, "", "", "52 of 301 MB", "10:34", 330),
    FakeJob("Tears of Steel", "1080p · MP4 · queued", "queued", 0, "", "waiting", "", "12:14", 205),
]

HISTORY = [
    ("Spring (Blender Studio)", "1080p · MP4", "Today, 8:41 AM", "118 MB", 130, False),
    ("Cosmos Laundromat", "1080p · MKV", "Today, 8:12 AM", "266 MB", 40, False),
    ("Forest ambience, 1 hour", "Audio · Opus", "Yesterday", "54 MB", 280, True),
    ("Agent 327: Operation Barber Shop", "720p · MP4", "Yesterday", "39 MB", 350, False),
    ("Meditation bells (loop)", "Audio · FLAC", "Dec 7", "88 MB", 175, True),
    ("Elephants Dream", "1080p · MP4", "Dec 6", "154 MB", 15, False),
]

PRESETS = [("Video 1080p", "film"), ("Music MP3", "music"), ("Podcast Opus", "music"), ("Archive MKV", "film")]

PREVIEW = {
    "title": "Caminandes 3: Llamigos",
    "meta": "Blender Studio · 2:30 · 4K available",
    "plan": "Plan: save the 1080p video and audio as they are and pack them into one MP4. No re-encoding, so it's fast and lossless.",
}
