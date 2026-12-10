"""One shared place that knows which theme is active and tells widgets when it changes."""
from __future__ import annotations

import re

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QApplication

from . import fonts
from .palette import Appearance, Theme
from .qss import build_qss

_RGBA = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)")


def css_color(value: str, opacity: float = 1.0) -> QColor:
    """Turn '#rrggbb' or 'rgba(r,g,b,0.5)' into a QColor (QColor itself cannot read rgba())."""
    m = _RGBA.fullmatch(value.strip())
    if m:
        r, g, b = int(m[1]), int(m[2]), int(m[3])
        a = float(m[4]) if m[4] is not None else 1.0
        return QColor(r, g, b, round(255 * max(0.0, min(1.0, a * opacity))))
    c = QColor(value)
    if opacity != 1.0:
        c.setAlphaF(max(0.0, min(1.0, c.alphaF() * opacity)))
    return c


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, appearance: Appearance | None = None):
        super().__init__()
        self.appearance = appearance or Appearance()

    @property
    def theme(self) -> Theme:
        return self.appearance.palette

    @property
    def base_px(self) -> int:
        return self.appearance.base_px

    def ui_font(self, scale: float = 1.0, weight: int | None = None) -> QFont:
        f = QFont(fonts.ui_family())
        f.setPixelSize(max(8, round(self.base_px * scale)))
        if weight is not None:
            f.setWeight(QFont.Weight(weight))
        return f

    def mono_font(self, scale: float = 0.93) -> QFont:
        f = QFont(fonts.mono_family())
        f.setPixelSize(max(8, round(self.base_px * scale)))
        return f

    def apply(self, app: QApplication | None = None) -> None:
        app = app or QApplication.instance()
        if app is not None:
            app.setFont(self.ui_font())
            app.setStyleSheet(build_qss(self.theme, self.base_px, fonts.ui_family(), fonts.mono_family()))
        self.changed.emit()

    def set_appearance(self, **changes) -> None:
        for k, v in changes.items():
            setattr(self.appearance, k, v)
        self.apply()


_manager: ThemeManager | None = None


def manager() -> ThemeManager:
    global _manager
    if _manager is None:
        _manager = ThemeManager(Appearance.load())
    return _manager


def set_manager(m: ThemeManager) -> None:
    global _manager
    _manager = m
