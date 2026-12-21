"""Generate the committed web/PWA + Linux icon assets.

Run from the repo root:  python packaging/gen_web_icons.py

One design, one script - the same terracotta upload mark as the desktop
app (desktop/public/icon.svg): a dark coffee rounded tile #33261f with
a thin #e08a64 rim and the upload-arrow-into-tray glyph. Outputs:

    web/icons/icon-192.png           192x192 rounded square
    web/icons/icon-512.png           512x512 rounded square
    web/icons/icon-maskable-512.png  512x512 full-bleed square (no
                                     rounded corners) for Android/PWA
    web/favicon.ico                  multi-size ICO (16 + 32 + 48)
    packaging/linux/opendrop.png     256x256 Linux menu/desktop icon

Pillow is already a product dependency via qrcode[pil]: this generator
adds NOTHING to the dependency set. The generated files are the
committed assets - re-run this script only when the design changes.
"""
import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ICONS_DIR = os.path.join(ROOT, "web", "icons")
LINUX_ICON = os.path.join(ROOT, "packaging", "linux", "opendrop.png")

# Coordinates below are in the 1024-unit design grid of icon.svg.
VIEW = 1024.0
TILE = (64.0, 64.0, 960.0, 960.0)
TILE_RADIUS = 268.8
RIM = (68.0, 68.0, 956.0, 956.0)
RIM_RADIUS = 264.8
RIM_WIDTH = 8.0
BG = (51, 38, 31)          # #33261f
ACCENT = (224, 138, 100)   # #e08a64
SS = 4                     # supersampling factor: draw big, downsample
MASKABLE_GLYPH_SCALE = 0.82  # keeps the mark inside the 80% safe circle

# Glyph geometry from icon.svg: group translate(265.6 255.3) scale(20.5333),
# stroke-width 1.9, round caps and joins.
GX, GY, GS = 265.6, 255.3, 20.5333
STROKE = 1.9 * GS


def _g(gx, gy):
    return GX + GS * gx, GY + GS * gy


def _glyph_polylines():
    """The upload arrow + tray as polylines in the 1024-unit grid."""
    stem = [_g(12, 16), _g(12, 4)]
    chevron = [_g(7, 9), _g(12, 4), _g(17, 9)]

    # Tray path: M4 17 v2 a2 2 0 0 0 2 2 h12 a2 2 0 0 0 2 -2 v-2
    r = 2 * GS
    left_x, right_x = _g(4, 0)[0], _g(20, 0)[0]
    mid_x, bot_y = _g(6, 0)[0], _g(0, 21)[1]
    top_y = _g(4, 17)[1]
    right_cx = _g(18, 0)[0]
    tray = [(left_x, top_y), (left_x, bot_y - r)]
    # bottom-left quarter circle: center (mid_x, bot_y - r), pi -> pi/2
    for i in range(1, 13):
        a = math.pi - (math.pi / 2) * (i / 12.0)
        tray.append((mid_x + r * math.cos(a), (bot_y - r) + r * math.sin(a)))
    # bottom edge to the bottom-right corner
    tray.append((right_cx, bot_y))
    # bottom-right quarter circle: center (right_cx, bot_y - r), pi/2 -> 0
    for i in range(1, 13):
        a = (math.pi / 2) * (1 - i / 12.0)
        tray.append((right_cx + r * math.cos(a), (bot_y - r) + r * math.sin(a)))
    tray.append((right_x, top_y))
    return [stem, chevron, tray]


def _glyph_layer(big):
    """Transparent big-px layer holding the accent upload glyph."""
    k = big / VIEW
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    width = max(1, int(round(STROKE * k)))
    radius = width / 2.0
    for line in _glyph_polylines():
        pts = [(x * k, y * k) for x, y in line]
        draw.line(pts, fill=ACCENT + (255,), width=width, joint="curve")
        # Round caps and joins: a disc on every vertex.
        for x, y in pts:
            draw.ellipse([x - radius, y - radius, x + radius, y + radius],
                         fill=ACCENT + (255,))
    return layer


def render(size, rounded=True):
    """One icon at `size` px: drawn at SSx, then downsampled."""
    big = size * SS
    k = big / VIEW
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if rounded:
        # Rounded tile with the thin terracotta rim (same as icon.svg).
        draw.rounded_rectangle([c * k for c in TILE],
                               radius=TILE_RADIUS * k, fill=BG + (255,))
        rim = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(rim).rounded_rectangle(
            [c * k for c in RIM], radius=RIM_RADIUS * k,
            outline=ACCENT + (77,), width=max(1, int(round(RIM_WIDTH * k))))
        img = Image.alpha_composite(img, rim)
        glyph = _glyph_layer(big)
    else:
        # Maskable: full-bleed tile, glyph shrunk about the centre so the
        # platform's circular mask never clips the arrow or tray.
        draw.rectangle([0, 0, big - 1, big - 1], fill=BG + (255,))
        full = _glyph_layer(big)
        inner = int(round(big * MASKABLE_GLYPH_SCALE))
        glyph = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        off = (big - inner) // 2
        glyph.paste(full.resize((inner, inner), Image.LANCZOS), (off, off))

    img = Image.alpha_composite(img, glyph)
    return img.resize((size, size), Image.LANCZOS)


def main():
    os.makedirs(ICONS_DIR, exist_ok=True)
    outputs = [
        (os.path.join(ICONS_DIR, "icon-192.png"), render(192, rounded=True)),
        (os.path.join(ICONS_DIR, "icon-512.png"), render(512, rounded=True)),
        (os.path.join(ICONS_DIR, "icon-maskable-512.png"),
         render(512, rounded=False)),
        (LINUX_ICON, render(256, rounded=True)),
    ]
    # favicon.ico: one base image, three embedded sizes.
    favicon = render(48, rounded=True)
    favicon_path = os.path.join(ROOT, "web", "favicon.ico")

    for path, img in outputs:
        img.save(path)
    favicon.save(favicon_path, format="ICO",
                 sizes=[(16, 16), (32, 32), (48, 48)])

    for path, _ in outputs:
        print(f"{os.path.relpath(path, ROOT)} {Image.open(path).size}")
    ico = Image.open(favicon_path)
    print(f"web/favicon.ico {ico.size} sizes={sorted(ico.info.get('sizes', []))}")


if __name__ == "__main__":
    main()
