"""Generate assets/icon.ico & ui/icon.png (needs Pillow).
Sculpted warm-cream PBT keycap with crisp concentric terracotta heat glow.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 1024


def squircle_mask(size: int, margin: int, radius: int) -> Image.Image:
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle((margin, margin, size - margin, size - margin), radius=radius, fill=255)
    return m


def vgrad(size: int, top: tuple[int, int, int], bot: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(img)
    for y in range(size):
        t = y / (size - 1)
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,)
        d.line([(0, y), (size, y)], fill=c)
    return img


def render() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Outer sculpted keycap skirt (warm stone-cream)
    base = vgrad(S, (236, 229, 218), (212, 200, 184))
    img.paste(base, (0, 0), squircle_mask(S, 44, 236))
    ImageDraw.Draw(img).rounded_rectangle(
        (44, 44, S - 44, S - 44), radius=236, outline=(198, 186, 170, 255), width=8
    )

    # Top face of the keycap (shifted slightly up for natural mechanical-key perspective)
    tx1, ty1, tx2, ty2, tr = 136, 102, S - 136, S - 184, 174
    top_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(top_mask).rounded_rectangle((tx1, ty1, tx2, ty2), radius=tr, fill=255)

    # Soft shadow under the top face onto the skirt
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((tx1, ty1 + 22, tx2, ty2 + 22), radius=tr, fill=(118, 76, 48, 54))
    sh = sh.filter(ImageFilter.GaussianBlur(20))
    img.alpha_composite(sh)

    # Concentric terracotta heat rings centered on the keycap face (crisp layered falloff)
    hs = 512
    small = Image.new("RGBA", (hs, hs))
    spx = small.load()
    scx, scy = (S / 2) / 2, ((ty1 + ty2) / 2) / 2
    smax = ((tx2 - tx1) * 0.56) / 2
    # Tighter transition bands give clean, subtly crisp concentric heat rings without harsh hard edges
    stops = [
        (0.00, (176, 62, 26)),
        (0.18, (184, 68, 30)),
        (0.28, (217, 114, 78)),
        (0.45, (224, 126, 90)),
        (0.56, (242, 180, 144)),
        (0.72, (247, 204, 176)),
        (0.84, (252, 238, 227)),
        (1.00, (254, 250, 245)),
    ]
    for y in range(hs):
        for x in range(hs):
            t = min(1.0, math.hypot(x - scx, y - scy) / smax)
            for i in range(1, len(stops)):
                if t <= stops[i][0]:
                    t0, c0 = stops[i - 1]
                    t1, c1 = stops[i]
                    f = (t - t0) / (t1 - t0)
                    f = f * f * (3 - 2 * f)
                    spx[x, y] = tuple(int(c0[k] + (c1[k] - c0[k]) * f) for k in range(3)) + (255,)
                    break

    heat = small.resize((S, S), Image.Resampling.LANCZOS)
    heat = heat.filter(ImageFilter.UnsharpMask(radius=14, percent=135, threshold=2))
    img.paste(heat, (0, 0), top_mask)

    # Subtle top specular highlight rim
    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle(
        (tx1 + 4, ty1 + 4, tx2 - 4, ty2 - 4), radius=tr - 4, outline=(255, 255, 255, 145), width=6
    )
    img.alpha_composite(rim)
    return img


def main() -> None:
    root = Path(__file__).resolve().parent
    ico = root / "assets" / "icon.ico"
    ico.parent.mkdir(exist_ok=True)
    img = render()
    sizes = [16, 24, 32, 48, 64, 128, 256]
    img.save(ico, sizes=[(n, n) for n in sizes])
    # Crisp 128x128 PNG inside ui/ for both favicon and header brand icon
    img.resize((128, 128), Image.Resampling.LANCZOS).save(root / "ui" / "icon.png")
    print("generated:", ico, "and ui/icon.png")


if __name__ == "__main__":
    main()
