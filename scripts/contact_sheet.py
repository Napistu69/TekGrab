"""Build shots/contact_sheet.png from the rendered screenshots (two columns: Charcoal Glass | Teal Glass)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

shots = Path(sys.argv[1] if len(sys.argv) > 1 else "shots")
rows = [("Download", "1x_download"), ("Settings > Appearance", "1x_settings"), ("About", "1x_about"),
        ("Queue", "1x_queue"), ("History", "1x_history"), ("Download at 4K, 150%", "150pct_download")]
W, GAP, LABEL, HEAD = 900, 24, 34, 64
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf", 22)
    big = ImageFont.truetype("/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf", 34)
except OSError:
    font = big = ImageFont.load_default()
th = round(W * 9 / 16)
H = HEAD + len(rows) * (th + LABEL + GAP) + GAP
sheet = Image.new("RGB", (GAP * 3 + W * 2, H), (14, 16, 18))
d = ImageDraw.Draw(sheet)
d.text((GAP, 14), "TekGrab glass theme mock-up: Charcoal Glass (left) and Teal Glass (right)", font=big, fill=(230, 235, 238))
for r, (name, suffix) in enumerate(rows):
    y = HEAD + r * (th + LABEL + GAP)
    d.text((GAP, y), name, font=font, fill=(160, 170, 176))
    for c, theme in enumerate(("charcoal", "teal")):
        im = Image.open(shots / f"{theme}_{suffix}.png").convert("RGBA")
        bg = Image.new("RGBA", im.size, (14, 16, 18, 255))
        bg.alpha_composite(im)
        im = bg.convert("RGB").resize((W, th), Image.LANCZOS)
        sheet.paste(im, (GAP + c * (W + GAP), y + LABEL))
sheet.save(shots / "contact_sheet.png")
print(shots / "contact_sheet.png", sheet.size)
