# Pixel-shape fixture art for build-tests.ps1 -VidShape.
#
#   mkshapes.py <outdir>
#
# Writes:
#   frame1080.png   1920x1080 square-pixel still: grid, centred disc, edge bands
#   dot.png         the small disc that orbits the centre in the clip
#   IMAGES\101-103.png  320x192 ruler pictures (the 320x256 screen)
#   IMAGES\111-113.png  256x192 ruler pictures (the 256x192 screen)
# tests/shape_fixture_check.py imports the geometry below.

import os
import sys

from PIL import Image, ImageDraw, ImageFont

# --- the source still (square pixels) --------------------------------
SRC_W, SRC_H = 1920, 1080
GRID = 120                       # grid pitch: 16 x 9 square cells
GRID_LINE = 4
DISC_D = 900                     # centred disc diameter
DISC_RING = 12                   # white rim inside DISC_D
DOT_D = 48
ORBIT_R = 300                    # dot path radius, one turn in ORBIT_S
ORBIT_S = 4
CLIP_S = 8
BAND = 120                       # left (red) / right (blue) bands, x
INNER_X0, INNER_W = 240, 60      # orange bands at the 4:3 frame edges
TB_BAND = 60                     # top (yellow) / bottom (green) bands, y

BG = (16, 16, 40)
GRIDC = (110, 110, 110)
DISC = (0, 190, 200)
RIM = (255, 255, 255)
LEFT = (230, 20, 20)
RIGHT = (30, 60, 240)
TOP = (240, 220, 0)
BOTTOM = (0, 200, 60)
INNER = (255, 140, 0)

# --- the ruler pictures ----------------------------------------------
# One outlined shape per picture, outer edges W x H, line LINE px inside them.
# 16:15 pixels: 150 x 160 shows as a circle / square, 160 x 160 shows 16/15 wide.
LINE = 2
TOP_CLEAR = 16                   # left black: the rows 60 Hz HDMI does not show
LABEL_Y = 16
SHAPE_Y = 30
PIC_H = 192
RULER = {
    101: (320, "ELLIPSE", 150, 160),
    102: (320, "RECTANGLE", 150, 160),
    103: (320, "SQUARE", 160, 160),
    111: (256, "ELLIPSE", 150, 160),
    112: (256, "RECTANGLE", 150, 160),
    113: (256, "SQUARE", 160, 160),
}
# palette indices
P_BLACK, P_WHITE, P_YELLOW, P_CYAN = 0, 1, 2, 3
PALETTE = [(0, 0, 0), (255, 255, 255), (255, 255, 0), (0, 255, 255)]


def font(size):
    return ImageFont.load_default(size=size)


def shape_box(num):
    """(x0, y0, x1, y1) outer edges, inclusive, of picture num's shape."""
    width, _, w, h = RULER[num]
    x0 = (width - w) // 2
    return x0, SHAPE_Y, x0 + w - 1, SHAPE_Y + h - 1


def source_frame():
    im = Image.new("RGB", (SRC_W, SRC_H), BG)
    d = ImageDraw.Draw(im)
    for x in range(0, SRC_W + 1, GRID):
        d.rectangle([x - GRID_LINE // 2, 0, x + GRID_LINE // 2 - 1, SRC_H - 1], fill=GRIDC)
    for y in range(0, SRC_H + 1, GRID):
        d.rectangle([0, y - GRID_LINE // 2, SRC_W - 1, y + GRID_LINE // 2 - 1], fill=GRIDC)
    d.rectangle([0, 0, BAND - 1, SRC_H - 1], fill=LEFT)
    d.rectangle([SRC_W - BAND, 0, SRC_W - 1, SRC_H - 1], fill=RIGHT)
    d.rectangle([INNER_X0, 0, INNER_X0 + INNER_W - 1, SRC_H - 1], fill=INNER)
    d.rectangle([SRC_W - INNER_X0 - INNER_W, 0, SRC_W - INNER_X0 - 1, SRC_H - 1], fill=INNER)
    d.rectangle([0, 0, SRC_W - 1, TB_BAND - 1], fill=TOP)
    d.rectangle([0, SRC_H - TB_BAND, SRC_W - 1, SRC_H - 1], fill=BOTTOM)
    cx, cy, r = SRC_W // 2, SRC_H // 2, DISC_D // 2
    d.ellipse([cx - r, cy - r, cx + r - 1, cy + r - 1], fill=RIM)
    d.ellipse([cx - r + DISC_RING, cy - r + DISC_RING, cx + r - 1 - DISC_RING, cy + r - 1 - DISC_RING], fill=DISC)
    for txt, x, y, size in (("L", 30, SRC_H // 2 - 50, 90), ("R", SRC_W - 90, SRC_H // 2 - 50, 90),
                            ("TOP", SRC_W // 2 - 50, 4, 48), ("BOTTOM", SRC_W // 2 - 100, SRC_H - TB_BAND + 4, 48)):
        d.text((x, y), txt, fill=(0, 0, 0), font=font(size))
    return im


def dot():
    im = Image.new("RGBA", (DOT_D, DOT_D), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([0, 0, DOT_D - 1, DOT_D - 1], fill=(255, 255, 255, 255))
    return im


def ruler(num):
    width, kind, w, h = RULER[num]
    im = Image.new("P", (width, PIC_H), P_BLACK)
    pal = [c for rgb in PALETTE for c in rgb]
    im.putpalette(pal + [0] * (768 - len(pal)))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = shape_box(num)
    col = P_CYAN if kind == "SQUARE" else P_WHITE
    if kind == "ELLIPSE":
        d.ellipse([x0, y0, x1, y1], outline=col, width=LINE)
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        d.line([x0 + LINE, cy, x1 - LINE, cy], fill=P_YELLOW)
        d.line([cx, y0 + LINE, cx, y1 - LINE], fill=P_YELLOW)
    else:
        d.rectangle([x0, y0, x1, y1], outline=col, width=LINE)
    d.text((x0, LABEL_Y), f"{num} {kind} {w} x {h} PIXELS", fill=P_YELLOW, font=font(12))
    return im


def main(argv):
    out = argv[1]
    os.makedirs(os.path.join(out, "IMAGES"), exist_ok=True)
    source_frame().save(os.path.join(out, "frame1080.png"))
    dot().save(os.path.join(out, "dot.png"))
    for num in RULER:
        ruler(num).save(os.path.join(out, "IMAGES", f"{num:03d}.png"))
    print(f"mkshapes: frame1080.png, dot.png, {len(RULER)} ruler pictures -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
