"""Mouse-wheel routing for scrolling pages (settings panel and main pages).

Qt sends a wheel event to the widget under the pointer. Most widgets ignore it and it bubbles up to the
scroll area, but combo boxes, sliders, spin boxes and similar controls may act on it (changing their value)
even when they are not focused. This filter makes one rule for the whole app:

* over a scrolling area, the wheel scrolls that area;
* a combo box / slider / spin box only takes the wheel when it has keyboard focus (the user clicked or tabbed into it).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication, QComboBox,
                               QTabBar, QWidget)

VALUE_CONTROLS = (QComboBox, QAbstractSlider, QAbstractSpinBox, QTabBar)


def _scroll_area_for(widget: QWidget) -> QAbstractScrollArea | None:
    w = widget
    while w is not None:
        if isinstance(w, QAbstractScrollArea) and w.viewport() is not widget:
            return w
        if isinstance(w, QAbstractScrollArea):
            # the pointer is on the viewport itself: the area handles it
            return None
        w = w.parentWidget()
    return None


class WheelRouter(QObject):
    _busy = False

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.Wheel or not isinstance(obj, QWidget):
            return False
        if isinstance(obj, VALUE_CONTROLS) and QApplication.focusWidget() is obj and obj.hasFocus() \
                and QApplication.mouseButtons() == Qt.NoButton and _clicked_into(obj):
            return False                      # the user clicked into this input: let it change its own value
        area = _scroll_area_for(obj)
        if area is None:
            return False
        vbar, hbar = area.verticalScrollBar(), area.horizontalScrollBar()
        if vbar.maximum() <= 0 and hbar.maximum() <= 0:
            return False
        if self._busy:
            return False
        # deliver to the viewport, which is what the scroll area listens to
        self._busy = True
        try:
            QApplication.sendEvent(area.viewport(), ev)
        finally:
            self._busy = False
        return True


_clicked: set[int] = set()


def _clicked_into(obj) -> bool:
    return id(obj) in _clicked


class _FocusWatcher(QObject):
    """Remember which value controls were focused by a mouse click (Qt also gives focus to them automatically)."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.MouseButtonPress and isinstance(obj, VALUE_CONTROLS):
            _clicked.add(id(obj))
        elif ev.type() == QEvent.FocusOut and isinstance(obj, VALUE_CONTROLS):
            _clicked.discard(id(obj))
        return False


_router: WheelRouter | None = None
_watcher: _FocusWatcher | None = None


def install_wheel_router() -> WheelRouter:
    global _router
    global _watcher
    if _router is None:
        _router = WheelRouter(QApplication.instance())
        _watcher = _FocusWatcher(QApplication.instance())
        QApplication.instance().installEventFilter(_router)
        QApplication.instance().installEventFilter(_watcher)
    return _router
