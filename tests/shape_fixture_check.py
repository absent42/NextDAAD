#!/usr/bin/env python3
"""tests/shape_fixture_check.py - picture checks for the pixel-shape fixtures (-VidShape).

  shape_fixture_check.py clip VID --expect full|wide [--preview PNG]
  shape_fixture_check.py pictures PNGDIR DATADIR

clip: a clip of tests/art/mkshapes.py's source. nxv2dec.validate clean; the middle frame's
disc shows round at 16:15 pixels (displayed width over height within 3 percent of 1);
--expect full: no red or blue edge band, an orange band at each side, equal to a pixel;
--expect wide: red band at the left edge, blue at the right; both: yellow band on the top
rows, green on the bottom rows. --preview writes the frame stretched to 16:15 pixels.
pictures: each ruler picture (mkshapes.RULER) converted to DATADIR\\NNN.NX2 / NNN.NXI is
512 + width x 192 bytes and its pixels equal the PNG's (row or column order); the shape's
outer edges are the RULER size. Prints one line a file; exits 1 with FAIL: lines.
"""
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "authoring-kit" / "lib"))
sys.path.insert(0, str(HERE / "art"))

import mkshapes as S  # noqa: E402

PIXEL = Fraction(16, 15)
CLASSES = {"bg": S.BG, "grid": S.GRIDC, "disc": S.DISC, "rim": S.RIM, "left": S.LEFT, "right": S.RIGHT,
           "top": S.TOP, "bottom": S.BOTTOM, "inner": S.INNER, "black": (0, 0, 0)}


def classify(rgb):
    """(H, W, 3) uint8 -> (H, W) index into CLASSES by nearest colour."""
    ref = np.array(list(CLASSES.values()), dtype=np.int32)
    d = ((rgb[:, :, None, :].astype(np.int32) - ref[None, None]) ** 2).sum(axis=3)
    return d.argmin(axis=2)


def runs(mask):
    """Indices of the longest unbroken run where the mask holds (stray band-edge pixels drop out)."""
    idx = np.flatnonzero(mask)
    if not len(idx):
        return idx
    parts = np.split(idx, np.flatnonzero(np.diff(idx) != 1) + 1)
    return max(parts, key=len)


def check_clip(vid, expect, preview):
    import nxv2dec
    fails = []
    issues = nxv2dec.validate(vid)
    if issues:
        return [f"{vid}: validate: {issues[0]}"], ""
    frames = list(nxv2dec.decode(vid))
    pal, img = frames[len(frames) // 2]
    rgb = pal[img]
    h, w = img.shape
    cls = classify(rgb)
    k = {name: i for i, name in enumerate(CLASSES)}
    disc = (cls == k["disc"]) | (cls == k["rim"])
    cols = runs(disc.sum(axis=0) >= 2)
    rows = runs(disc.sum(axis=1) >= 2)
    if not len(cols) or not len(rows):
        return [f"{vid}: no disc found"], ""
    dw, dh = cols[-1] - cols[0] + 1, rows[-1] - rows[0] + 1
    shows = float(Fraction(int(dw)) * PIXEL / int(dh))
    if abs(shows - 1) > 0.03:
        fails.append(f"{vid}: disc {dw}x{dh} px shows {shows:.3f} wide per tall at 16:15, expected 1")
    third = max(1, w // 10)

    def present(name, region):
        return int((cls[region] == k[name]).sum())

    edge_l = present("left", np.s_[:, :third])
    edge_r = present("right", np.s_[:, w - third:])
    top = present("top", np.s_[:max(1, h // 10), :])
    bottom = present("bottom", np.s_[h - max(1, h // 10):, :])
    if top < w or bottom < w:
        fails.append(f"{vid}: top band {top} px, bottom band {bottom} px, expected both present")
    mid = cls[h // 2]
    inner_l = 0
    while inner_l < w and mid[inner_l] == k["inner"]:
        inner_l += 1
    inner_r = 0
    while inner_r < w and mid[w - 1 - inner_r] == k["inner"]:
        inner_r += 1
    if expect == "full":
        if present("left", np.s_[:, :]) > h or present("right", np.s_[:, :]) > h:
            fails.append(f"{vid}: red or blue band left in a full-crop picture")
        if not inner_l or not inner_r or abs(inner_l - inner_r) > 1:
            fails.append(f"{vid}: orange bands at the sides {inner_l} and {inner_r} px, expected equal and present")
    else:
        if edge_l < h or edge_r < h:
            fails.append(f"{vid}: red band {edge_l} px at the left, blue {edge_r} px at the right, expected both")
    if preview:
        Path(preview).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(rgb).resize((round(w * 32 / 15), h * 2), Image.NEAREST).save(preview)
    bands = (f"orange {inner_l}/{inner_r} px at the sides" if expect == "full"
             else f"red {edge_l} px left, blue {edge_r} px right")
    return fails, (f"{Path(vid).name} {w}x{h}: disc {dw}x{dh} px at x {cols[0]}-{cols[-1]}, rows "
                   f"{rows[0]}-{rows[-1]}, shows {shows:.3f} wide per tall; {bands}; top and bottom bands present")


def nx_pixels(path, width, height):
    """(height, width, 3) RGB of a gfx2next -pal-embed file, both pixel orders."""
    b = Path(path).read_bytes()
    pal = np.zeros((256, 3), dtype=np.uint8)
    for i in range(256):
        p0, p1 = b[2 * i], b[2 * i + 1]
        r, g, bl = p0 >> 5, (p0 >> 2) & 7, ((p0 & 3) << 1) | (p1 & 1)
        pal[i] = (r * 255 // 7, g * 255 // 7, bl * 255 // 7)
    px = np.frombuffer(b[512:], dtype=np.uint8)
    return pal[px.reshape(height, width)], pal[px.reshape(width, height).T]


def check_pictures(pngdir, datadir):
    fails, lines = [], []
    for num, (width, kind, w, h) in S.RULER.items():
        ext = "NX2" if width == 320 else "NXI"
        f = Path(datadir) / f"{num:03d}.{ext}"
        if not f.is_file():
            fails.append(f"{f.name} missing")
            continue
        size = f.stat().st_size
        if size != 512 + width * S.PIC_H:
            fails.append(f"{f.name} is {size} bytes, expected {512 + width * S.PIC_H}")
            continue
        src = np.array(Image.open(Path(pngdir) / f"{num:03d}.png").convert("RGB"))
        src = (src.astype(np.int32) >> 5) * 255 // 7
        rows, cols = nx_pixels(f, width, S.PIC_H)
        order = "row" if np.array_equal(rows, src) else "column" if np.array_equal(cols, src) else None
        if order is None:
            fails.append(f"{f.name}: pixels differ from {num:03d}.png in either order")
            continue
        img = rows if order == "row" else cols
        shape = (img[S.SHAPE_Y - 2:] != 0).any(axis=2) & ~((img[S.SHAPE_Y - 2:] == (255, 255, 0)).all(axis=2))
        ys, xs = np.nonzero(shape)
        ow, oh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        if (ow, oh) != (w, h):
            fails.append(f"{f.name}: {kind.lower()} outer edges {ow}x{oh}, expected {w}x{h}")
            continue
        lines.append(f"{f.name} {width}x{S.PIC_H} ({order} order): {kind.lower()} outer edges {ow}x{oh} at x "
                     f"{xs.min()}-{xs.max()}, rows {ys.min() + S.SHAPE_Y - 2}-{ys.max() + S.SHAPE_Y - 2}")
    return fails, lines


def clip_info(vid):
    """One line: shape, rate, sound, frames and route of a clip, after a clean validate."""
    import nxv2dec
    issues = nxv2dec.validate(vid)
    if issues:
        return [f"{vid}: validate: {issues[0]}"], ""
    buf = Path(vid).read_bytes()
    hdr = nxv2dec.unpack_header(buf)
    w, h, _ = nxv2dec.picture_shape(hdr)
    form = ("sparse" if hdr["flags"] & nxv2dec.FLAG_SPARSE else "raw") if hdr["flags"] & nxv2dec.FLAG_RAW else "delta"
    return [], (f"{Path(vid).name} {w}x{h}, flags {hdr['flags']:02X} ({form} format), {hdr['frame_count']} frames, "
                f"header rate {hdr['fps_x10'] / 10}, {hdr['channels']} sound channel(s), {len(buf)} bytes")


def main(argv):
    if len(argv) == 3 and argv[1] == "info":
        fails, line = clip_info(argv[2])
        lines = [line] if line else []
    elif len(argv) >= 3 and argv[1] == "clip":
        expect = argv[argv.index("--expect") + 1]
        preview = argv[argv.index("--preview") + 1] if "--preview" in argv else None
        fails, line = check_clip(argv[2], expect, preview)
        lines = [line] if line else []
    elif len(argv) == 4 and argv[1] == "pictures":
        fails, lines = check_pictures(argv[2], argv[3])
    else:
        print(__doc__)
        return 2
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    for line in lines:
        print(f"OK {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
