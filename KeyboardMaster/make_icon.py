"""Generate assets/icon.ico (needs Pillow). Clean warm-minimal keyboard heatmap icon."""
from pathlib import Path

from PIL import Image, ImageDraw

# Palette matching ui/index.html
COLD = (232, 226, 216)
WARM1 = (244, 200, 174)
WARM2 = (229, 146, 107)
HOT = (217, 119, 87)
DEEP = (176, 74, 38)

ROWS = [
    [(1.0, COLD), (1.0, WARM2), (1.0, HOT), (1.0, COLD)],
    [(1.3, WARM1), (1.0, DEEP), (1.7, WARM2)],
    [(0.95, COLD), (2.1, DEEP), (0.95, WARM1)],
]


def render() -> Image.Image:
    s = 1024
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))

    # Warm cream squircle base with subtle vertical depth
    bg_top, bg_bot = (253, 251, 248), (242, 236, 226)
    grad = Image.new("RGBA", (s, s))
    gd = ImageDraw.Draw(grad)
    for y in range(s):
        t = y / (s - 1)
        c = tuple(int(bg_top[i] + (bg_bot[i] - bg_top[i]) * t) for i in range(3)) + (255,)
        gd.line([(0, y), (s, y)], fill=c)

    m, radius = 44, 224
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((m, m, s - m, s - m), radius=radius, fill=255)
    img.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(img)
    d.rounded_rectangle((m, m, s - m, s - m), radius=radius, outline=(224, 216, 202, 255), width=14)

    # 3-row mini keyboard heatmap (4 keys / staggered 3 keys / wide spacebar row)
    w_total = 736
    row_h, row_gap, col_gap = 158, 40, 36
    h_total = row_h * 3 + row_gap * 2
    x0 = (s - w_total) // 2
    y0 = (s - h_total) // 2

    for r_idx, row in enumerate(ROWS):
        y = y0 + r_idx * (row_h + row_gap)
        n = len(row)
        usable = w_total - col_gap * (n - 1)
        w_sum = sum(w for w, _ in row)
        x = x0
        for i, (w_ratio, col) in enumerate(row):
            kw = round(usable * (w_ratio / w_sum)) if i < n - 1 else (x0 + w_total - x)
            kr = 36
            lip = tuple(max(0, int(c * 0.86)) for c in col) + (255,)
            d.rounded_rectangle((x, y + 8, x + kw, y + row_h + 8), radius=kr, fill=(70, 40, 15, 22))
            d.rounded_rectangle((x, y, x + kw, y + row_h), radius=kr, fill=lip)
            d.rounded_rectangle((x, y, x + kw, y + row_h - 14), radius=kr, fill=col + (255,))
            x += kw + col_gap
    return img


def main() -> None:
    root = Path(__file__).resolve().parent
    ico = root / "assets" / "icon.ico"
    ico.parent.mkdir(exist_ok=True)
    img = render()
    sizes = [16, 24, 32, 48, 64, 128, 256]
    img.save(ico, sizes=[(n, n) for n in sizes])
    # Also save a crisp 64x64 PNG inside ui/ for browser/Edge app-window favicon
    img.resize((64, 64), Image.Resampling.LANCZOS).save(root / "ui" / "icon.png")
    print("generated:", ico, "and ui/icon.png")


if __name__ == "__main__":
    main()
