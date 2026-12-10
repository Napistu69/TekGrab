"""Build shots/contact_sheet.png from the rendered screenshots."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

shots = Path(sys.argv[1] if len(sys.argv) > 1 else "shots")
SECTIONS = [
    ("Default: TekTribe Ember (1080p)", ["tektribe_1x_download", "tektribe_1x_settings"], 2),
    ("Custom colours example: accent #E5573B, buttons #F2B544, background #120807, text #FFF1E0", ["tektribe_1x_download_custom-sunset", "tektribe_1x_settings_custom-sunset"], 2),
    ("Other TekTribe themes: Emerald Forest, Forest, Void, High contrast", ["emerald_1x_download", "forest_1x_download", "void_1x_download", "contrast_1x_download"], 2),
    ("Extras: Teal Glass, Charcoal Glass (outside the doctrine: blue/violet streaks)", ["teal_1x_download", "charcoal_1x_download"], 2),
    ("Warnings: violet accent, grey text, light background", ["tektribe_1x_settings_custom-warnings", "tektribe_1x_about"], 2),
    ("4K at 150%", ["tektribe_150pct_download", "tektribe_150pct_settings"], 2),
]
W, GAP, LABEL, HEAD = 900, 24, 34, 64
FONT = "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"
try:
    font, big = ImageFont.truetype(FONT, 22), ImageFont.truetype(FONT, 34)
except OSError:
    font = big = ImageFont.load_default()
th = round(W * 9 / 16)
rows = sum((len(f) + 1) // 2 for _, f, _ in SECTIONS)
H = HEAD + rows * (th + GAP) + len(SECTIONS) * LABEL + GAP
sheet = Image.new("RGB", (GAP * 3 + W * 2, H), (14, 14, 14))
d = ImageDraw.Draw(sheet)
d.text((GAP, 14), "TekGrab glass themes, doctrine edition: TekTribe Ember is the default", font=big, fill=(240, 232, 220))
y = HEAD
for title, files, cols in SECTIONS:
    d.text((GAP, y), title, font=font, fill=(190, 170, 140))
    y += LABEL
    for i, name in enumerate(files):
        im = Image.open(shots / f"{name}.png").convert("RGBA")
        bg = Image.new("RGBA", im.size, (14, 14, 14, 255))
        bg.alpha_composite(im)
        im = bg.convert("RGB").resize((W, th), Image.LANCZOS)
        sheet.paste(im, (GAP + (i % cols) * (W + GAP), y + (i // cols) * (th + GAP)))
    y += ((len(files) + 1) // 2) * (th + GAP)
sheet.save(shots / "contact_sheet.png")
print(shots / "contact_sheet.png", sheet.size)
