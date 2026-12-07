"""Render a phone wallpaper in the watch face's visual language.

Usage: uv run --with pillow python extras/wallpaper.py out.png [iris|quadrants] [width height]

Dark slate base with the face's surface glow and a faint dot grid (the minute track's
texture). "quadrants" adds soft glows in the corner slot colors: blush upper left,
foam upper right, love lower left, gold lower right. "iris" keeps a single glow in the
minutes' color.
"""
import sys

from PIL import Image, ImageDraw, ImageFilter

out = sys.argv[1]
style = sys.argv[2] if len(sys.argv) > 2 else "iris"
W, H = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (1080, 2400)

BASE, SURFACE = (25, 23, 36), (31, 29, 46)
LOVE, GOLD, BLUSH, FOAM, IRIS = (235, 111, 146), (246, 193, 119), (235, 188, 186), (156, 207, 216), (196, 167, 231)


def glow(img, color, cx, cy, radius, strength):
    """Blend a blurred disc of color into img; strength is peak opacity 0-255."""
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=strength)
    mask = mask.filter(ImageFilter.GaussianBlur(radius * 0.55))
    return Image.composite(Image.new("RGB", img.size, color), img, mask)


# Work at half size: everything here is soft, and the blur is much cheaper
w, h = W // 2, H // 2
img = Image.new("RGB", (w, h), BASE)
img = glow(img, SURFACE, w * 0.5, h * 0.45, w * 0.75, 255)

if style == "quadrants":
    # Centers sit just off-screen so each color stays in its corner instead of mixing
    for color, fx, fy, strength in ((BLUSH, -0.08, 0.06, 80), (FOAM, 1.08, 0.12, 70),
                                     (LOVE, -0.08, 0.92, 78), (GOLD, 1.08, 0.98, 64)):
        img = glow(img, color, w * fx, h * fy, w * 0.50, strength)
else:
    img = glow(img, IRIS, w * 0.95, h * 0.06, w * 0.60, 70)

img = img.resize((W, H), Image.LANCZOS)

# Dot grid at full resolution so the dots stay crisp. Each dot lifts whatever is under it,
# strongest near the center glow and fading out toward the edges.
d = ImageDraw.Draw(img)
px = img.load()
step, r = W // 18, max(1.2, W / 900)
for y in range(step // 2, H, step):
    for x in range(step // 2, W, step):
        dx, dy = (x - W / 2) / W, (y - H * 0.45) / H
        fade = max(0.0, 1 - (dx * dx * 2.2 + dy * dy * 5))
        if fade <= 0.02:
            continue
        c = tuple(min(255, round(v + 20 * fade)) for v in px[x, y])
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)

img.save(out)
