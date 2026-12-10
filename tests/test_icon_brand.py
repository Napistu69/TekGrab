"""App icon (packaging/icon.ico + PNG/SVG sources) and the two-colour split title."""
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ICO = ROOT / "packaging" / "icon.ico"


def ico_entries(path: Path) -> list[int]:
    b = path.read_bytes()
    reserved, kind, count = struct.unpack("<HHH", b[:6])
    assert reserved == 0 and kind == 1
    out = []
    for i in range(count):
        w = b[6 + 16 * i]
        out.append(w or 256)
    return out


def test_icon_file_exists_and_has_all_sizes():
    assert ICO.is_file() and ICO.stat().st_size > 1000
    assert {16, 24, 32, 48, 64, 128, 256} <= set(ico_entries(ICO))
    for s in (16, 24, 32, 48, 64, 128, 256):
        assert (ROOT / "packaging" / "icon" / f"tekgrab-icon-{s}.png").is_file()
    assert (ROOT / "packaging" / "icon" / "tekgrab-icon.svg").is_file()


def test_icon_loads_in_qt_and_is_found_by_paths():
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    icon = QIcon(str(ICO))
    assert not icon.isNull()
    sizes = {(s.width(), s.height()) for s in icon.availableSizes()}
    assert (16, 16) in sizes and (256, 256) in sizes
    from tekgrab import paths
    assert paths.app_icon_path() == ICO


def test_small_icons_are_not_blank_and_have_a_bright_glyph():
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QImage
    for s in (16, 24, 32):
        im = QImage(str(ROOT / "packaging" / "icon" / f"tekgrab-icon-{s}.png")).convertToFormat(QImage.Format_RGBA8888)
        assert not im.isNull()
        px = [im.pixelColor(x, y) for y in range(im.height()) for x in range(im.width())]
        opaque = [c for c in px if c.alpha() > 200]
        bright = [c for c in opaque if min(c.red(), c.green(), c.blue()) > 120]      # the off-white / gold glyph
        assert len(opaque) > 0.5 * len(px)
        assert len(bright) > 0.05 * len(opaque)


def test_build_spec_uses_the_icon_for_both_exes():
    spec = (ROOT / "packaging" / "tekgrab.spec").read_text()
    assert spec.count("icon=ICON") == 2
    assert '"icon.ico"), "icon"' in spec


def test_split_title_colours_follow_the_theme():
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from tekgrab.gui.theme.brand import SplitTitle, split_name
    from tekgrab.gui.theme.manager import manager
    assert split_name("TekGrab") == ("Tek", "Grab")
    assert split_name("Oracle") == ("Oracle", "")
    t = SplitTitle.from_name("TekGrab")
    theme = manager().theme
    assert f'color:{QColor(theme.accent).name()}">Tek<' in t.text()
    assert f'color:{QColor(theme.action).name()}">Grab<' in t.text()
    assert t.accessibleName() == "TekGrab"
