"""authoring-kit/lib/nxv2sparse.py - sparse clip format: section kinds and relq pictures.

Sparse clip: a raw clip (flags $13) with bits 5 and 6 set, flags $73. Header
fields as a raw clip of the same shape and sound form; the frame count is the
number of sections after the opening one. Flags $33 (the two-screen format
without page ops) is refused.

Screens: three. Picture j (kind 3 sections are not pictures) is painted over
the screen that showed picture j - 3; a kind 2 picture is the difference
against it.

Section layout: [sound blocks] [palette sector, kind 1] [picture]. Sound: real
bytes, $80 pad to a multiple of 512, at least 3 pad bytes; the last byte is the
kind, the one before it the picture's sector count (palette sector included).
Kinds: 0 full picture (a raw frame's pixels, zero-padded to 512), 1 palette
sector then a full picture, 2 sparse picture, 3 no picture (count 0). For kinds
0 and 1 the last byte means what a raw frame's tag means.

Sparse picture: chunks, each one 512-byte list sector then the whole pixel
sectors its ops consume. Ops are 2 bytes, at most 256 a sector: read (skip, j),
j = (256 - 2n) & 255, 1 <= n <= 127: the position advances by skip, then n
pixel bytes are written there; control (code, 0): 0 end, 1 next pixel sector,
2 end of chunk, 3 next page, c >= 4 advance (c - 3) * 256. Position (p, HL):
p the page (0-9) of the 320 x 256 column-major surface (address x * 256 + y),
HL 16-bit with $4000 the page's first byte; start (0, $4000), not reset
between chunks. Read: HL += skip, n bytes written from HL, HL += n. Next page:
p += 1, HL -= $2000. Advance: HL += 256 (c - 3), no page step. Linear address
8192 p + HL - $4000. Encoder rules: a read lies in its page and pixel sector;
no op moves the position across more than one page boundary (advances split
at page ends); a next-page op immediately precedes the op whose target lies
in the next page; none at p = 9. The last pixel sector is zero-padded.

page_ops=False plans and walks the list without page ops (linear position,
code 3 an end) for refits of old bench logs only.

Surfaces here are numpy uint8 (320, 256) indexed [x][y], the surface memory. A
w x h picture sits at columns x0..x0+w-1, rows 0..h-1 of it, as in a raw
session (the Y scroll and clip window centre it); sparse reads stay inside that
area. numpy only: nxv2enc imports this module."""
from dataclasses import dataclass, field

import numpy as np

FLAG_SPARSE = 0x20          # header flags bit 5
FLAG_SP3 = 0x40             # bit 6: three screens, page ops
SPARSE_FLAGS = 0x73
OLD_SPARSE_FLAGS = 0x33     # refused: re-encode
SCREENS = 3
KIND_FULL = 0
KIND_FULL_PAL = 1
KIND_SPARSE = 2
KIND_NONE = 3
GAP = 8                     # unchanged bytes a read may carry to join two changes

SURFACE_W = 320
SURFACE_H = 256
PAGE = 8192
PAGES = 10
SURFACE = PAGE * PAGES
SECTOR = 512
LIST_OPS = 256              # 2-byte ops in a list sector, terminator included
SECTOR_OPS = 254            # ops one pixel sector may take before gap widening
READ_MAX = 127
SKIP256_MAX = 252
CODES = {"end": 0, "sector": 1, "chunk": 2, "page": 3}
HL0 = 0x4000                # HL of a page's first byte


@dataclass
class Chunk:
    ops: list               # ("read", skip, n), ("skip256", k), ("page",), ("sector",), ("chunk",), ("end",)
    pixels: bytes


@dataclass
class Plan:
    chunks: list = field(default_factory=list)
    entries: int = 0
    read_bytes: int = 0
    list_sectors: int = 0
    pixel_sectors: int = 0
    widened: int = 0
    page_ops: int = 0

    @property
    def sectors(self):
        return self.list_sectors + self.pixel_sectors


def picture_x0(width):
    """First memory column of a w-column picture, as the raw player derives it
    (src/video.asm geometry): w is 4-320 and a multiple of 4, x0 = (320 - w) / 2."""
    width = int(width)
    if not (4 <= width <= SURFACE_W and width % 4 == 0):
        raise ValueError(f"picture width must be 4-{SURFACE_W} and a multiple of 4, got {width}")
    return (SURFACE_W - width) // 2


def to_memory(picture, width, height, base=None):
    """A w x h picture ([x][y], or bytes in surface order: columns of h) placed
    in a 320 x 256 memory surface at columns x0.., rows 0..h-1, as the raw
    player writes it; the rest is base's, or zero."""
    x0 = picture_x0(width)
    pic = np.frombuffer(bytes(picture), np.uint8) if isinstance(picture, (bytes, bytearray)) \
        else np.asarray(picture, np.uint8)
    out = (np.zeros((SURFACE_W, SURFACE_H), np.uint8) if base is None
           else np.array(base, np.uint8, copy=True).reshape(SURFACE_W, SURFACE_H))
    out[x0:x0 + width, 0:height] = pic.reshape(width, height)
    return out


def from_memory(surface, width, height):
    """The w x h picture ([x][y]) cut from a 320 x 256 memory surface."""
    x0 = picture_x0(width)
    s = np.asarray(surface, np.uint8).reshape(SURFACE_W, SURFACE_H)
    return s[x0:x0 + width, 0:height].copy()


def _runs(pos, start, gap, height=SURFACE_H, minlen=1):
    """Merged change runs from linear address `start`: changed bytes at most
    `gap` apart join; runs never cross a page and are at most READ_MAX long.
    height < SURFACE_H: runs stay in one column's rows 0..height-1, each made
    at least `minlen` long where the column allows."""
    i = int(np.searchsorted(pos, start))
    short = height < SURFACE_H
    low = start                                 # end of the last run
    while i < len(pos):
        a = int(pos[i])
        if short and a % SURFACE_H >= height:   # a change outside the picture is not read
            i += 1
            continue
        end = a - a % SURFACE_H + height if short else (a // PAGE + 1) * PAGE
        b = a + 1
        i += 1
        while i < len(pos) and pos[i] < end and pos[i] - (b - 1) <= max(gap, 1):
            b = int(pos[i]) + 1
            i += 1
        if b - a < minlen:
            col = a - a % SURFACE_H
            b = min(col + height, a + minlen)
            a = max(col, low, b - minlen)
            i = int(np.searchsorted(pos, b))
        low = b
        while a < b:
            n = min(READ_MAX, b - a)
            yield a, n
            a += n


def _run_breaks(pos, gap, height=SURFACE_H):
    """(posf, first): `pos` less the changes below a short picture, and the
    indices into it where a run of _runs(..., minlen=1) starts."""
    pos = np.asarray(pos, np.int64)
    unit = PAGE
    if height < SURFACE_H:
        pos = pos[pos % SURFACE_H < height]
        unit = SURFACE_H                        # one column
    brk = (np.diff(pos) > max(gap, 1)) | (pos[1:] // unit != pos[:-1] // unit)
    first = np.concatenate((np.zeros(min(len(pos), 1), np.int64), np.flatnonzero(brk) + 1))
    return pos, first


def _runs_fast(posf, first, start):
    """_runs(pos, start, gap, height, 1) from the _run_breaks index."""
    i = int(np.searchsorted(posf, start))
    n = len(posf)
    if i >= n:
        return
    k = int(np.searchsorted(first, i, "right"))  # next run's start
    a = int(posf[i])
    while True:
        e = int(first[k]) if k < len(first) else n
        b = int(posf[e - 1]) + 1
        while a < b:
            m = min(READ_MAX, b - a)
            yield a, m
            a += m
        if e >= n:
            return
        a = int(posf[e])
        k += 1


def _move(ops, lin, page, a, page_ops):
    """Advances (and page ops) from linear `lin` toward read target `a`;
    returns (skip of the read, page)."""
    delta = a - lin
    while delta >= 256:
        k = min(SKIP256_MAX, delta // 256)
        if page_ops:                            # target at most one page on
            k = min(k, (PAGE * (page + 2) - 1 - lin) // 256)
            if (lin + 256 * k) // PAGE > page:
                ops.append(("page",))
                page += 1
        ops.append(("skip256", k))
        lin += 256 * k
        delta -= 256 * k
    if page_ops and a // PAGE > page:
        ops.append(("page",))
        page += 1
    return delta, page


def _fill_sector_fast(posf, first, fb, cursor, state, page_ops):
    """_fill_sector with minlen 1 from the _run_breaks index in one loop; fb
    is the target's bytes. _move runs only for a skip past 255 or a page change."""
    ops, parts, budget = [], [], SECTOR
    lin, page = state
    n = len(posf)
    i = int(np.searchsorted(posf, cursor))
    if i < n:
        nf = len(first)
        k = int(np.searchsorted(first, i, "right"))  # next run's start
        a = int(posf[i])
        nxt_page = PAGE * (page + 1) if page_ops else SURFACE
        while True:
            e = int(first[k]) if k < nf else n
            b = int(posf[e - 1]) + 1
            while a < b:
                take = min(READ_MAX, b - a, budget)
                skip = a - lin
                if skip >= 256 or a >= nxt_page:
                    skip, page = _move(ops, lin, page, a, page_ops)
                    nxt_page = PAGE * (page + 1) if page_ops else SURFACE
                ops.append(("read", skip, take))
                lin = a + take
                parts.append(fb[a:lin])
                budget -= take
                if budget == 0:
                    return ops, b"".join(parts), lin, (lin, page)
                a = lin
            if e >= n:
                break
            a = int(posf[e])
            k += 1
    return ops, b"".join(parts), SURFACE, (lin, page)


def _fill_sector(pos, flat, cursor, state, gap, page_ops, height=SURFACE_H, minlen=1,
                 index=None, fb=None):
    """One pixel sector from `cursor`: (ops, data, cursor, state); state is
    (linear position after the last read, page). index: _run_breaks of
    (pos, gap, height), used while minlen is 1 (fb: flat's bytes)."""
    if index is not None and minlen == 1:
        return _fill_sector_fast(*index, flat.tobytes() if fb is None else fb, cursor, state,
                                 page_ops)
    ops, data, budget = [], bytearray(), SECTOR
    lin, page = state
    for a, n in _runs(pos, cursor, gap, height, minlen):
        take = min(n, budget)
        skip, page = _move(ops, lin, page, a, page_ops)
        ops.append(("read", skip, take))
        lin = a + take
        data += flat[a:a + take].tobytes()
        budget -= take
        if budget == 0:
            return ops, bytes(data), a + take, (lin, page)
    return ops, bytes(data), SURFACE, (lin, page)


def plan_picture(hidden, tgt, gap=GAP, page_ops=True, height=SURFACE_H, fast=True):
    """The sparse picture turning `hidden` into `tgt`. A sector whose ops pass
    SECTOR_OPS is redone with the gap widened (2g + 1) until it fits.
    height < SURFACE_H: no read leaves rows 0..height-1 of its column; past a
    column-wide gap, reads lengthen instead (doubling); None when no list fits
    (the picture goes full). page_ops=False: the list without page ops (old
    bench log refits only). fast=False: runs found byte by byte (the reference)."""
    hidden = np.ascontiguousarray(hidden, np.uint8).reshape(-1)
    flat = np.ascontiguousarray(tgt, np.uint8).reshape(-1)
    if hidden.size != SURFACE or flat.size != SURFACE:
        raise ValueError(f"surfaces must be {SURFACE_W} x {SURFACE_H}")
    pos = np.flatnonzero(hidden != flat)
    plan = Plan()
    sectors = []                                # (ops, data) per pixel sector
    height = int(height)
    short = height < SURFACE_H
    indices = {}                                # gap -> _run_breaks, once a picture
    fb = flat.tobytes() if fast else None

    def index(g):
        if not fast:
            return None
        if g not in indices:
            indices[g] = _run_breaks(pos, g, height)
        return indices[g]

    cursor, state = 0, (0, 0)
    while cursor < SURFACE and np.searchsorted(pos, cursor) < len(pos):
        g, m = gap, 1
        ops, data, nxt, nstate = _fill_sector(pos, flat, cursor, state, g, page_ops, height, m,
                                              index(g), fb)
        if len(ops) > SECTOR_OPS:
            plan.widened += 1
            while len(ops) > SECTOR_OPS:
                if short and g > SURFACE_H:     # one run a column already
                    if m >= height:
                        return None
                    m = min(height, m * 2)
                else:
                    g = g * 2 + 1
                ops, data, nxt, nstate = _fill_sector(pos, flat, cursor, state, g, page_ops,
                                                      height, m, index(g) if m == 1 else None, fb)
        sectors.append((ops, data))
        cursor, state = nxt, nstate
    if not sectors:                             # no change: an end op and one zero sector
        sectors.append(([], b""))
    cur_ops, cur_pix = [], bytearray()
    for ops, data in sectors:
        extra = 1 if cur_pix else 0             # "sector" op before a later sector
        if cur_pix and len(cur_ops) + extra + len(ops) + 1 > LIST_OPS:
            plan.chunks.append(Chunk(cur_ops + [("chunk",)], bytes(cur_pix)))
            cur_ops, cur_pix, extra = [], bytearray(), 0
        if extra:
            cur_ops.append(("sector",))
        cur_ops += ops
        cur_pix += data + bytes(SECTOR - len(data))
    plan.chunks.append(Chunk(cur_ops + [("end",)], bytes(cur_pix)))
    for ch in plan.chunks:
        reads = [op for op in ch.ops if op[0] == "read"]
        plan.entries += len(reads)
        plan.read_bytes += sum(op[2] for op in reads)
        plan.page_ops += sum(op[0] == "page" for op in ch.ops)
        plan.pixel_sectors += len(ch.pixels) // SECTOR
    plan.list_sectors = len(plan.chunks)
    return plan


def encode_list(ops):
    """One 512-byte list sector from a chunk's ops."""
    if len(ops) > LIST_OPS:
        raise ValueError(f"{len(ops)} ops in one list sector")
    out = bytearray()
    for op in ops:
        if op[0] == "read":
            _, skip, n = op
            if not (0 <= skip <= 255 and 1 <= n <= READ_MAX):
                raise ValueError(f"bad read {op}")
            out += bytes((skip, (256 - 2 * n) & 255))
        elif op[0] == "skip256":
            if not 1 <= op[1] <= SKIP256_MAX:
                raise ValueError(f"bad skip {op}")
            out += bytes((op[1] + 3, 0))
        else:
            out += bytes((CODES[op[0]], 0))
    return bytes(out) + bytes(SECTOR - len(out))


def picture_bytes(plan):
    return b"".join(encode_list(ch.ops) + ch.pixels for ch in plan.chunks)


def _crossings(hl, move):
    """Page boundaries a move of `move` from `hl` passes (HL unwrapped)."""
    return (hl + move - HL0) // PAGE - (hl - HL0) // PAGE


def walk_picture(surface, data, area=None, page_ops=True):
    """apply_picture, also returning the bytes consumed: list sectors and the
    pixel sectors opened, up to the end op."""
    out = np.array(surface, np.uint8, copy=True)
    flat = out.reshape(-1)
    if flat.size != SURFACE:
        raise ValueError(f"surface must be {SURFACE_W} x {SURFACE_H}")
    if area is not None:
        aw, ah = int(area[0]), int(area[1])
        ax0 = picture_x0(aw)
    data = bytes(data)
    pos = 0

    def take(n):
        nonlocal pos
        if pos + n > len(data):
            raise ValueError("picture runs past its bytes")
        pos += n
        return data[pos - n:pos]

    dst = 0                                     # linear position (list without page ops)
    page, hl = 0, HL0                           # (p, HL), never reset
    while True:
        lst = take(SECTOR)
        sec, sp = take(SECTOR), 0
        for i in range(LIST_OPS):
            skip, j = lst[2 * i], lst[2 * i + 1]
            if j:
                if j & 1:
                    raise ValueError(f"odd slide entry {j}")
                n = (256 - j) // 2
                if page_ops:
                    hl = (hl + skip) & 0xFFFF
                    if hl < HL0 or hl + n > HL0 + PAGE:
                        raise ValueError(f"read at HL ${hl:04X}+{n} outside page {page}")
                    dst = PAGE * page + hl - HL0
                    hl += n
                else:
                    dst += skip
                if dst + n > SURFACE:
                    raise ValueError(f"read at {dst} past the last page")
                if dst % PAGE + n > PAGE:
                    raise ValueError(f"read {dst}+{n} crosses a page end")
                if sp + n > SECTOR:
                    raise ValueError("read runs past its pixel sector")
                if area is not None:
                    c0, c1 = dst // SURFACE_H, (dst + n - 1) // SURFACE_H
                    if c0 < ax0 or c1 >= ax0 + aw or (
                            ah < SURFACE_H and (c0 != c1 or dst % SURFACE_H + n > ah)):
                        raise ValueError(f"read {dst}+{n} leaves the {aw}x{ah} picture area")
                flat[dst:dst + n] = np.frombuffer(sec, np.uint8, n, sp)
                dst += n
                sp += n
            elif skip == 0 or (skip == 3 and not page_ops):
                return out, pos                 # unread tail is drained
            elif skip == 3:
                if page == PAGES - 1:
                    raise ValueError("next-page op at page 9")
                page, hl = page + 1, (hl - PAGE) & 0xFFFF
            elif skip == 1:
                if sp != SECTOR:
                    raise ValueError("next sector opened before this one is read")
                sec, sp = take(SECTOR), 0
            elif skip == 2:
                if sp != SECTOR:
                    raise ValueError("chunk ends before its sector is read")
                break
            elif page_ops:
                move = (skip - 3) * 256
                if _crossings(hl, move) > 1:
                    raise ValueError(f"advance {move} from HL ${hl:04X} crosses two page boundaries")
                hl = (hl + move) & 0xFFFF
            else:
                dst += (skip - 3) * 256
        else:
            raise ValueError("list sector has no chunk or end op")


def apply_picture(surface, data, area=None, page_ops=True):
    """Reference decoder from the picture's bytes alone; raises ValueError on a
    list the Format refuses or the player would. area (w, h): also refuse a
    read outside the picture area in memory, which the player does not check."""
    return walk_picture(surface, data, area, page_ops)[0]
