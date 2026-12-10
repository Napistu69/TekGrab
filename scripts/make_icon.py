"""Draws the TekGrab icon from scratch (no third-party icon assets) and writes every size.

Design: a rounded-square tile with a warm ember gradient (deep #1a0d07 base, #8E2A12 -> #B5481B glow at the
lower right) and the traditional download glyph: a thick rounded down arrow (stem + chevron) above an open
tray (U shape with rounded bottom corners), in warm off-white #FFF1E0 -> gold #D9A441.

Outputs (all under packaging/):
  icon/tekgrab-icon.svg          vector source (normal stroke)
  icon/tekgrab-icon-16.svg       vector source with the heavier small-size stroke
  icon/tekgrab-icon-<N>.png      16, 20, 24, 32, 40, 48, 64, 128, 256, 512 px
  icon.ico                       multi-size Windows icon (PNG-compressed entries, incl. 256)
  icon/tekgrab-icon-contact-sheet.png   all sizes side by side, for hand-checking

Run:  python scripts/make_icon.py
"""
from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "packaging" / "icon"
SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256, 512]
SS = 8  # supersampling factor

# Colours (TekTribe Ember)
BASE = (0x1A, 0x0D, 0x07)
MID = (0x8E, 0x2A, 0x12)
GLOW = (0xB5, 0x48, 0x1B)
GLYPH_TOP = (0xFF, 0xF1, 0xE0)
GLYPH_BOTTOM = (0xD9, 0xA4, 0x41)

# Geometry on a 256 grid
TILE_RADIUS = 56
STROKE = 26          # normal stroke
STROKE_SMALL = 32    # 16 px: heavier so the glyph stays solid at one-pixel scale
ARROW_TOP, ARROW_TIP = 48, 146
CHEVRON_X, CHEVRON_Y = 44, 104      # chevron arms from (128-44, 104) and (128+44, 104) down to the tip
TRAY_X, TRAY_TOP, TRAY_BOTTOM, TRAY_R = 52, 150, 204, 28   # open tray: up-left, down, rounded, across, up


def stroke_for(size: int) -> int:
    return STROKE_SMALL if size <= 16 else STROKE


def _hex(c) -> str:
    return "#%02x%02x%02x" % tuple(c)


def _lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def glyph_paths(stroke: int):
    """Return the glyph as lists of points (centre lines), on the 256 grid."""
    arrow = [(128, ARROW_TOP), (128, ARROW_TIP)]
    chevron = [(128 - CHEVRON_X, CHEVRON_Y), (128, ARROW_TIP), (128 + CHEVRON_X, CHEVRON_Y)]
    r = TRAY_R
    tray = [(128 - TRAY_X, TRAY_TOP), (128 - TRAY_X, TRAY_BOTTOM - r)]
    import math
    for i in range(1, 17):                       # bottom-left rounded corner
        a = math.pi - (math.pi / 2) * i / 16
        tray.append((128 - TRAY_X + r + r * math.cos(a), TRAY_BOTTOM - r + r * math.sin(a)))
    tray.append((128 + TRAY_X - r, TRAY_BOTTOM))
    for i in range(1, 17):                       # bottom-right rounded corner
        a = math.pi / 2 - (math.pi / 2) * i / 16
        tray.append((128 + TRAY_X - r + r * math.cos(a), TRAY_BOTTOM - r + r * math.sin(a)))
    tray.append((128 + TRAY_X, TRAY_TOP))
    return [arrow, chevron, tray]


_cache: dict[tuple[int, int], Image.Image] = {}


def render(size: int, stroke: int | None = None, supersample: int | None = None) -> Image.Image:
    stroke = stroke or stroke_for(size)
    SS = supersample or (16 if size <= 40 else 8 if size <= 128 else 4)
    n = size * SS
    k = n / 256.0
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))

    # tile: deep base + radial ember glow from the lower right
    # tile: deep base + radial ember glow from the lower right (computed small, scaled up smoothly)
    g = 96
    small = Image.new("RGB", (g, g), BASE)
    px = small.load()
    gx, gy = 0.80 * g, 0.95 * g
    maxd = (gx ** 2 + gy ** 2) ** 0.5 * 0.95
    for y in range(g):
        for x in range(g):
            d = ((x - gx) ** 2 + (y - gy) ** 2) ** 0.5 / maxd
            t = max(0.0, 1.0 - d)
            col = _lerp(BASE, MID, min(1.0, t * 1.35))
            col = _lerp(col, GLOW, max(0.0, (t - 0.62) / 0.38) ** 1.4)
            px[x, y] = col
    tile = small.resize((n, n), Image.BICUBIC)
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, n - 1, n - 1], radius=TILE_RADIUS * k, fill=255)
    img.paste(tile, (0, 0), mask)
    # thin warm rim so the tile edge reads on dark taskbars
    rim = ImageDraw.Draw(img)
    rim.rounded_rectangle([0.5 * k, 0.5 * k, n - 1 - 0.5 * k, n - 1 - 0.5 * k], radius=TILE_RADIUS * k,
                          outline=(0xE0, 0x8A, 0x2E, 70), width=max(1, round(2.5 * k)))

    # glyph mask (thick rounded strokes with round caps)
    gm = Image.new("L", (n, n), 0)
    gd = ImageDraw.Draw(gm)
    w = stroke * k
    for pts in glyph_paths(stroke):
        sp = [(x * k, y * k) for x, y in pts]
        gd.line(sp, fill=255, width=round(w), joint="curve")
        for (x, y) in (sp[0], sp[-1]):
            gd.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=255)

    # glyph gradient (top -> bottom of the glyph)
    grad = Image.new("RGB", (n, n))
    gp = grad.load()
    top, bot = (ARROW_TOP - stroke / 2) * k, (TRAY_BOTTOM + stroke / 2) * k
    gd2 = ImageDraw.Draw(grad)
    for y in range(n):
        c = _lerp(GLYPH_TOP, GLYPH_BOTTOM, min(1.0, max(0.0, (y - top) / (bot - top))))
        gd2.line([(0, y), (n, y)], fill=c)
    img.paste(grad, (0, 0), gm)
    return img.resize((size, size), Image.LANCZOS)


def svg(stroke: int) -> str:
    paths = glyph_paths(stroke)
    d = []
    for pts in paths:
        d.append("M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts))
    arrow_d, chev_d, tray_d = d
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- TekGrab icon, drawn from scratch by scripts/make_icon.py. TekTribe Ember. -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
  <defs>
    <radialGradient id="ember" cx="0.80" cy="0.95" r="1.05">
      <stop offset="0" stop-color="{_hex(GLOW)}"/>
      <stop offset="0.40" stop-color="{_hex(MID)}"/>
      <stop offset="1" stop-color="{_hex(BASE)}"/>
    </radialGradient>
    <linearGradient id="glyph" x1="0" y1="{ARROW_TOP - stroke / 2:.1f}" x2="0" y2="{TRAY_BOTTOM + stroke / 2:.1f}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="{_hex(GLYPH_TOP)}"/>
      <stop offset="1" stop-color="{_hex(GLYPH_BOTTOM)}"/>
    </linearGradient>
  </defs>
  <rect x="1.25" y="1.25" width="253.5" height="253.5" rx="{TILE_RADIUS}" fill="url(#ember)"
        stroke="#E08A2E" stroke-opacity="0.27" stroke-width="2.5"/>
  <g fill="none" stroke="url(#glyph)" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">
    <path d="{arrow_d}"/>
    <path d="{chev_d}"/>
    <path d="{tray_d}"/>
  </g>
</svg>
"""


def write_ico(path: Path, images: dict[int, Image.Image]) -> None:
    """Multi-size ICO with PNG-compressed entries (supported by Windows Vista and later)."""
    import io
    blobs = []
    for s in sorted(images):
        b = io.BytesIO()
        images[s].save(b, "PNG", optimize=True)
        blobs.append((s, b.getvalue()))
    header = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries, data = b"", b""
    for s, blob in blobs:
        dim = 0 if s >= 256 else s
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        data += blob
    path.write_bytes(header + entries + data)


def contact_sheet(images: dict[int, Image.Image], path: Path) -> None:
    pad, label_h = 24, 28
    shown = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    zoom = [16, 24, 32]
    width = pad + sum(s + pad for s in shown) + sum(s * 4 + pad for s in zoom)
    height = pad + 256 + label_h + pad
    sheet = Image.new("RGB", (width, height), (0x14, 0x14, 0x14))
    d = ImageDraw.Draw(sheet)
    x = pad
    base_y = pad + 256
    for s in shown:
        sheet.paste(images[s], (x, base_y - s), images[s])
        d.text((x, base_y + 8), f"{s}px", fill=(220, 200, 180))
        x += s + pad
    for s in zoom:
        big = images[s].resize((s * 4, s * 4), Image.NEAREST)
        sheet.paste(big, (x, base_y - s * 4), big)
        d.text((x, base_y + 8), f"{s}px x4 (pixels)", fill=(220, 200, 180))
        x += s * 4 + pad
    sheet.save(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    images = {s: render(s) for s in SIZES}
    for s, im in images.items():
        im.save(OUT / f"tekgrab-icon-{s}.png", optimize=True)
    (OUT / "tekgrab-icon.svg").write_text(svg(STROKE), encoding="utf-8")
    (OUT / "tekgrab-icon-16.svg").write_text(svg(STROKE_SMALL), encoding="utf-8")
    write_ico(ROOT / "packaging" / "icon.ico", {s: im for s, im in images.items() if s <= 256})
    contact_sheet(images, OUT / "tekgrab-icon-contact-sheet.png")
    print("wrote", OUT, "and", ROOT / "packaging" / "icon.ico")


if __name__ == "__main__":
    main()
