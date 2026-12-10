"""Colour tokens for the glass themes, plus the user's saved appearance choices.

No Qt imports here, so this file can be tested and read without a display.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from ... import paths


@dataclass(frozen=True)
class Theme:
    key: str
    label: str
    tagline: str
    # window base + background art
    base: str            # window base colour
    base_top: str        # top of the plain (no picture) gradient
    base_bottom: str
    glows: tuple         # (x, y, radius, "#rrggbb", alpha) soft light pools for the picture
    ribbon: tuple        # two colours for the flowing ribbons in the picture
    texture: str         # "grain" | "diagonal"
    # glass
    panel_tint: str      # rgb of the frosted panel tint
    panel_alpha: int     # 0-255
    sidebar_tint: str
    sidebar_alpha: int
    border: str          # rgba() css for 1px panel borders
    border_hot: str      # rgba() used on hover / selected
    highlight: int       # alpha of the bright hairline along the top edge of a panel
    glow_always: bool    # Hermes-style: cards carry a faint glowing border all the time
    # text
    text: str
    text_dim: str
    text_faint: str
    # accent
    accent: str
    accent_hover: str
    accent_press: str
    accent_text: str     # text on top of the accent colour
    accent_soft: str     # translucent accent fill (rgba css)
    # states
    ok: str
    warn: str
    danger: str
    # controls
    field_bg: str        # rgba css, input fields / combo boxes
    field_border: str
    hover_bg: str        # rgba css, hovered rows / ghost buttons
    select_bg: str       # rgba css, selected sidebar item / list row
    menu_bg: str         # opaque colour for combo popups
    scrim: str           # rgba css behind modals


CHARCOAL_GLASS = Theme(
    key="charcoal", label="Charcoal Glass", tagline="Near-black, green accent",
    base="#0b0d0e", base_top="#15181a", base_bottom="#070808",
    glows=((0.12, 0.10, 0.55, "#23876a", 215), (0.90, 0.25, 0.50, "#3454a8", 190),
           (0.60, 1.00, 0.62, "#6a3a86", 175), (0.45, 0.50, 0.30, "#2fd27a", 60)),
    ribbon=("#2fd27a", "#5b8cff"), texture="grain",
    panel_tint="#14171a", panel_alpha=150, sidebar_tint="#0a0c0d", sidebar_alpha=178,
    border="rgba(255,255,255,0.085)", border_hot="rgba(255,255,255,0.20)", highlight=42, glow_always=False,
    text="#eceff1", text_dim="#a0a9ae", text_faint="#6c767b",
    accent="#2fd27a", accent_hover="#47e08e", accent_press="#22b865", accent_text="#04170c",
    accent_soft="rgba(47,210,122,0.16)",
    ok="#2fd27a", warn="#f2b84b", danger="#ff6b6b",
    field_bg="rgba(255,255,255,0.055)", field_border="rgba(255,255,255,0.11)",
    hover_bg="rgba(255,255,255,0.07)", select_bg="rgba(255,255,255,0.10)",
    menu_bg="#16191b", scrim="rgba(0,0,0,0.52)",
)

TEAL_GLASS = Theme(
    key="teal", label="Teal Glass", tagline="Deep teal, glowing edges",
    base="#0b3237", base_top="#0f4147", base_bottom="#072428",
    glows=((0.12, 0.08, 0.60, "#1a9aa6", 200), (0.92, 0.30, 0.50, "#12767c", 190),
           (0.55, 1.00, 0.65, "#0c3f66", 170), (0.45, 0.45, 0.28, "#35e0c0", 55)),
    ribbon=("#35e0c0", "#1aa6c9"), texture="diagonal",
    panel_tint="#0a3a40", panel_alpha=128, sidebar_tint="#06272b", sidebar_alpha=170,
    border="rgba(72,214,200,0.24)", border_hot="rgba(94,240,222,0.62)", highlight=50, glow_always=True,
    text="#e6f6f3", text_dim="#93bdb9", text_faint="#5f8c89",
    accent="#35e0b4", accent_hover="#57efc6", accent_press="#27c299", accent_text="#03231c",
    accent_soft="rgba(53,224,180,0.17)",
    ok="#35e0b4", warn="#f4c25b", danger="#ff7a7a",
    field_bg="rgba(4,32,36,0.55)", field_border="rgba(72,214,200,0.26)",
    hover_bg="rgba(72,214,200,0.12)", select_bg="rgba(72,214,200,0.20)",
    menu_bg="#0a3036", scrim="rgba(2,18,20,0.58)",
)

THEMES: dict[str, Theme] = {t.key: t for t in (CHARCOAL_GLASS, TEAL_GLASS)}
DEFAULT_THEME = "charcoal"

FONT_SIZES = {"small": 13, "medium": 14, "large": 16}   # base pixel size at 100% scaling


@dataclass
class Appearance:
    theme: str = DEFAULT_THEME
    background: bool = True          # picture behind the glass
    dim: int = 40                    # 0-100, how much the picture is darkened
    font_size: str = "medium"        # small | medium | large
    native_frame: bool = False       # True = ordinary Windows title bar instead of the slim one
    extra: dict = field(default_factory=dict)

    @staticmethod
    def file() -> Path:
        return paths.config_dir() / "appearance.json"

    @classmethod
    def from_dict(cls, data) -> "Appearance":
        a = cls()
        if not isinstance(data, dict):
            return a
        if data.get("theme") in THEMES:
            a.theme = data["theme"]
        if isinstance(data.get("background"), bool):
            a.background = data["background"]
        if isinstance(data.get("dim"), int) and not isinstance(data["dim"], bool):
            a.dim = max(0, min(100, data["dim"]))
        if data.get("font_size") in FONT_SIZES:
            a.font_size = data["font_size"]
        if isinstance(data.get("native_frame"), bool):
            a.native_frame = data["native_frame"]
        return a

    @classmethod
    def load(cls, path: Path | None = None) -> "Appearance":
        try:
            return cls.from_dict(json.loads((path or cls.file()).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls()

    def save(self, path: Path | None = None) -> Path:
        path = path or self.file()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".appearance-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({k: v for k, v in asdict(self).items() if k != "extra"}, fh, indent=2)
        os.replace(tmp, path)
        return path

    @property
    def base_px(self) -> int:
        return FONT_SIZES[self.font_size]

    @property
    def palette(self) -> Theme:
        return THEMES[self.theme]
