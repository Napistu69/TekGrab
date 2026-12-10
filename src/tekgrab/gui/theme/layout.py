"""Page layout helpers shared by every glass screen: scroll area, centred column, page header."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from .widgets import label, mgr


def k() -> float:
    """Size factor: 1.0 at the default 14 px body text; everything scales with the chosen font size."""
    return mgr().base_px / 14


def px(value: float) -> int:
    return round(value * k())


def scrolled(inner: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.viewport().setAutoFillBackground(False)
    inner.setAutoFillBackground(False)
    sa.setWidget(inner)
    return sa


def centered(inner: QWidget, max_w: int = 1560) -> QVBoxLayout:
    """Page content in a centred column no wider than max_w, so 4K windows don't stretch cards across the screen."""
    outer = QHBoxLayout(inner)
    outer.setContentsMargins(0, 0, 0, 0)
    col = QWidget()
    col.setMaximumWidth(px(max_w))
    col.setAutoFillBackground(False)
    outer.addStretch(1)
    outer.addWidget(col, 100)
    outer.addStretch(1)
    return QVBoxLayout(col)


def page_margins() -> tuple[int, int, int, int]:
    return (px(34), px(22), px(34), px(26))


def scroll_page(owner: QWidget, spacing: int = 14) -> QVBoxLayout:
    """Give owner a scrolling, centred page body and return the column layout to fill."""
    outer = QVBoxLayout(owner)
    outer.setContentsMargins(0, 0, 0, 0)
    inner = QWidget()
    owner.scroll = scrolled(inner)
    outer.addWidget(owner.scroll)
    root = centered(inner)
    root.setContentsMargins(*page_margins())
    root.setSpacing(px(spacing))
    return root


def header(title: str, sub: str, right: QWidget | None = None) -> QHBoxLayout:
    row = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(label(title, "h1"))
    col.addWidget(label(sub, "dim", wrap=True))
    row.addLayout(col, 1)
    if right is not None:
        row.addWidget(right, 0, Qt.AlignBottom)
    row.setContentsMargins(0, 0, 0, px(10))
    return row


def hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background:{mgr().theme.border}; border:none;")
    return line
