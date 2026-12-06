"""Generate assets/icon.ico (run once before packaging; needs Pillow)."""
from pathlib import Path

from PIL import Image, ImageDraw

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((8, 8, S - 8, S - 8), radius=58, fill=(217, 119, 87, 255))
cell, gap, r = 66, 20, 16
x0 = (S - (2 * cell + gap)) // 2
for i, alpha in enumerate((255, 140, 140, 140)):
    x = x0 + (i % 2) * (cell + gap)
    y = x0 + (i // 2) * (cell + gap)
    d.rounded_rectangle((x, y, x + cell, y + cell), radius=r, fill=(255, 255, 255, alpha))
out = Path(__file__).resolve().parent / "assets" / "icon.ico"
out.parent.mkdir(exist_ok=True)
img.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(out)
