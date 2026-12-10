"""Plain-language numbers for the UI (no Qt)."""
from __future__ import annotations


def speed(bps: float | None) -> str:
    if not bps:
        return ""
    return size(bps) + "/s"


def size(n: float | None) -> str:
    if n is None:
        return ""
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def clock(seconds: float | None) -> str:
    """3725 -> '1:02:05', 75 -> '1:15'."""
    if seconds is None:
        return ""
    s = max(0, int(seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def eta(seconds: float | None) -> str:
    return f"{clock(seconds)} left" if seconds is not None else ""
