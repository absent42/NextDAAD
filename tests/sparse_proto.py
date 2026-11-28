"""Host reference for sparse video frames: plan, encode and decode.

Surface: numpy uint8 (320, 256) indexed [x][y], address x*256 + y, 10 pages
of 8192 bytes. Frame = chunks of one 512-byte list sector followed by the
whole pixel sectors its reads consume. Two list forms:
  abs: 3-byte ops (n, offset lo, hi), at most 170; n = 0: control code in lo,
       0 end, 1 page step, 2 pixel sector, 3 chunk.
  rel: 2-byte ops (skip, n), at most 256; n >= 1: the position advances by
       skip, then n bytes are read there; n = 0: control code in skip, 0 end,
       1 pixel sector, 2 chunk, 3 end, c >= 4 the position advances by
       (c - 3) * 256. The position is linear over the 10 pages from 0 at the
       frame start; a read never crosses a page end.
  relq: rel with the read's second byte j = (256 - 2n) & 255, 1 <= n <= 127 (the low byte
       of the entry into the decoder's slide); j = 0 marks a control op. Planned, encoded
       and decoded by authoring-kit/lib/nxv2sparse.py with page_ops=False (the part 2
       list the bench clips carry: no page ops, code 3 an end).
"""
import pathlib
import sys
from dataclasses import dataclass, field

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "authoring-kit" / "lib"))
import nxv2sparse  # noqa: E402

PAGE = 8192
PAGES = 10
SECTOR = 512
MAX_OPS = 170
MAX_OPS_REL = 256           # a list sector of 2-byte ops, terminator included
SECTOR_OPS_REL = 254        # ops one pixel sector may take before gap widening
SKIP256_MAX = 252
SURFACE = PAGE * PAGES

CODES = {"end": 0, "page": 1, "sector": 2, "chunk": 3}
CODES_REL = {"end": 0, "sector": 1, "chunk": 2}


@dataclass
class Chunk:
    ops: list
    pixels: bytes


@dataclass
class Plan:
    chunks: list = field(default_factory=list)
    entries: int = 0
    read_bytes: int = 0
    list_sectors: int = 0
    pixel_sectors: int = 0
    widened: int = 0
    form: str = "abs"


def _runs(pos, start, gap, maxn=255):
    """Merged change runs from linear address `start`: changed bytes at most
    `gap` apart join; runs never cross a page and are at most 255 long."""
    i = int(np.searchsorted(pos, start))
    while i < len(pos):
        a = int(pos[i])
        page_end = (a // PAGE + 1) * PAGE
        b = a + 1
        i += 1
        while i < len(pos) and pos[i] < page_end and pos[i] - (b - 1) <= max(gap, 1):
            b = int(pos[i]) + 1
            i += 1
        while a < b:
            n = min(maxn, b - a)
            yield a, n
            a += n


def _fill_sector(pos, flat, cursor, state, gap, form):
    """One pixel sector from `cursor`: (ops, data, cursor, state). state: the page (abs) or
    the linear position after the last read (rel)."""
    ops, data, budget = [], bytearray(), SECTOR
    for a, n in _runs(pos, cursor, gap):
        take = min(n, budget)
        if form == "abs":
            while state < a // PAGE:
                ops.append(("page",))
                state += 1
            ops.append(("read", a % PAGE, take))
        else:
            delta = a - state
            while delta >= 256:
                k = min(SKIP256_MAX, delta // 256)
                ops.append(("skip256", k))
                delta -= k * 256
            ops.append(("read", delta, take))
            state = a + take
        data += flat[a:a + take].tobytes()
        budget -= take
        if budget == 0:
            return ops, bytes(data), a + take, state
    return ops, bytes(data), SURFACE, state


def plan_frame(prev, tgt, gap=8, form="abs"):
    if form not in ("abs", "rel", "relq"):
        raise ValueError(form)
    if form == "relq":
        p = nxv2sparse.plan_picture(prev, tgt, gap=gap, page_ops=False)
        return Plan(chunks=[Chunk(list(c.ops), c.pixels) for c in p.chunks], entries=p.entries,
                    read_bytes=p.read_bytes, list_sectors=p.list_sectors,
                    pixel_sectors=p.pixel_sectors, widened=p.widened, form=form)
    sector_cap, list_cap = (MAX_OPS - 1, MAX_OPS) if form == "abs" else \
        (SECTOR_OPS_REL, MAX_OPS_REL)
    prev = np.ascontiguousarray(prev, np.uint8).reshape(-1)
    flat = np.ascontiguousarray(tgt, np.uint8).reshape(-1)
    pos = np.flatnonzero(prev != flat)
    plan = Plan(form=form)
    sectors = []                                # (ops, data) per pixel sector
    cursor, state = 0, 0
    while cursor < SURFACE and np.searchsorted(pos, cursor) < len(pos):
        g = gap
        ops, data, nxt, nstate = _fill_sector(pos, flat, cursor, state, g, form)
        if len(ops) > sector_cap:               # cap: widen gap closing for this sector
            plan.widened += 1
            while len(ops) > sector_cap:
                g = g * 2 + 1
                ops, data, nxt, nstate = _fill_sector(pos, flat, cursor, state, g, form)
        sectors.append((ops, data))
        cursor, state = nxt, nstate
    if not sectors:
        sectors.append(([], b""))
    cur_ops, cur_pix = [], bytearray()
    for ops, data in sectors:
        extra = 1 if cur_pix else 0             # "sector" op before a later sector
        if cur_pix and len(cur_ops) + extra + len(ops) + 1 > list_cap:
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
        plan.pixel_sectors += len(ch.pixels) // SECTOR
    plan.list_sectors = len(plan.chunks)
    return plan


def encode_chunk(ops, form="abs"):
    if form == "relq":
        return nxv2sparse.encode_list(ops)
    out = bytearray()
    if form == "abs":
        if len(ops) > MAX_OPS:
            raise ValueError(f"{len(ops)} ops in one list sector")
        for op in ops:
            if op[0] == "read":
                _, off, n = op
                out += bytes((n, off & 255, off >> 8))
            else:
                out += bytes((0, CODES[op[0]], 0))
    else:
        if len(ops) > MAX_OPS_REL:
            raise ValueError(f"{len(ops)} ops in one list sector")
        for op in ops:
            if op[0] == "read":
                _, skip, n = op
                if not (0 <= skip <= 255 and 1 <= n <= 255):
                    raise ValueError(f"bad read {op}")
                out += bytes((skip, n))
            elif op[0] == "skip256":
                if not 1 <= op[1] <= SKIP256_MAX:
                    raise ValueError(f"bad skip {op}")
                out += bytes((op[1] + 3, 0))
            else:
                out += bytes((CODES_REL[op[0]], 0))
    return bytes(out) + bytes(SECTOR - len(out))


def frame_bytes(plan):
    return b"".join(encode_chunk(ch.ops, plan.form) + ch.pixels for ch in plan.chunks)


def apply_frame(surface, fb, form="abs"):
    """Reference decoder from the card bytes alone."""
    if form == "relq":
        return nxv2sparse.apply_picture(surface, fb, page_ops=False)
    out = np.array(surface, np.uint8, copy=True)
    flat = out.reshape(-1)
    fb = bytes(fb)
    pos, page = 0, 0

    def take(n):
        nonlocal pos
        if pos + n > len(fb):
            raise ValueError("frame runs past its bytes")
        pos += n
        return fb[pos - n:pos]

    if form == "rel":
        return _apply_rel(out, take)
    while True:
        lst = take(SECTOR)
        sec, sp = take(SECTOR), 0
        for i in range(MAX_OPS):
            n, lo, hi = lst[3 * i:3 * i + 3]
            if n:
                off = lo | hi << 8
                if off + n > PAGE:
                    raise ValueError(f"read {off}+{n} leaves the page")
                if sp + n > SECTOR:
                    raise ValueError("read runs past its pixel sector")
                a = page * PAGE + off
                flat[a:a + n] = np.frombuffer(sec, np.uint8, n, sp)
                sp += n
            elif lo == 0:
                return out                      # unread tail is drained
            elif lo == 1:
                page += 1
                if page >= PAGES:
                    raise ValueError("step to an 11th page")
            elif lo == 2:
                if sp != SECTOR:
                    raise ValueError("next sector opened before this one is read")
                sec, sp = take(SECTOR), 0
            elif lo == 3:
                if sp != SECTOR:
                    raise ValueError("chunk ends before its sector is read")
                break
            else:
                raise ValueError(f"unknown control code {lo}")
        else:
            raise ValueError("list sector has no chunk or end op")


def _apply_rel(out, take):
    flat = out.reshape(-1)
    dst = 0                                     # linear position, never reset
    while True:
        lst = take(SECTOR)
        sec, sp = take(SECTOR), 0
        for i in range(MAX_OPS_REL):
            skip, n = lst[2 * i], lst[2 * i + 1]
            if n:
                dst += skip
                if dst + n > SURFACE:
                    raise ValueError(f"read at {dst} past the last page")
                if dst % PAGE + n > PAGE:
                    raise ValueError(f"read {dst}+{n} crosses a page end")
                if sp + n > SECTOR:
                    raise ValueError("read runs past its pixel sector")
                flat[dst:dst + n] = np.frombuffer(sec, np.uint8, n, sp)
                dst += n
                sp += n
            elif skip in (0, 3):
                return out                      # unread tail is drained
            elif skip == 1:
                if sp != SECTOR:
                    raise ValueError("next sector opened before this one is read")
                sec, sp = take(SECTOR), 0
            elif skip == 2:
                if sp != SECTOR:
                    raise ValueError("chunk ends before its sector is read")
                break
            else:
                dst += (skip - 3) * 256
        else:
            raise ValueError("list sector has no chunk or end op")


def synthetic(kind):
    rng = np.random.default_rng(0x5A)
    prev = rng.integers(0, 256, (320, 256), dtype=np.uint8)
    tgt = prev.copy()
    flat = tgt.reshape(-1)
    if kind == "tiny":                          # 4000 runs of 4, 16 apart
        starts, length = np.arange(4000) * 20, 4
    elif kind == "big":                         # 320 runs of 200, one a column
        starts, length = np.arange(320) * 256 + 28, 200
    else:
        raise ValueError(kind)
    for s in starts:
        flat[s:s + length] ^= rng.integers(1, 256, length, dtype=np.uint8)
    return prev, tgt


PICKS = {"light": 10, "typical": 50, "worst": 100}


def pick_pairs(entry_counts, spans_cut, picks=("light", "typical", "worst")):
    """Rank-based percentile over non-cut indices, ties by index."""
    valid = sorted((c, i) for i, (c, cut) in enumerate(zip(entry_counts, spans_cut))
                   if not cut)
    if not valid:
        raise ValueError("every pair spans a cut")
    m = len(valid)
    return {name: valid[int(PICKS[name] * (m - 1) / 100 + 0.5)][1] for name in picks}


def clip_frames(src, picks=("light", "typical", "worst"), duration="10"):
    """Pairs each frame with the frame two before it, as nxv2enc quantises."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent
                           / "authoring-kit" / "lib"))
    import nxv2enc
    ex = nxv2enc._extract_source(src, 320, 256, 25, "00:00:00", duration, None, None)
    orig = ex["orig"]
    n = len(orig)
    starts = [0] + [c for c in nxv2enc.detect_scene_cuts(ex["chg"]) if 0 < c < n]
    bounds = starts + [n]
    scene = np.zeros(n, int)
    surfaces = []
    for s, (a, b) in enumerate(zip(bounds, bounds[1:])):
        scene[a:b] = s
        pal = nxv2enc.scene_palette(orig, a, b)
        prev = None
        for f in range(a, b):
            idx, _ = nxv2enc.dither_quantize(
                orig[f], pal, prev_idx=prev,
                hysteresis_eps=nxv2enc.HYSTERESIS_EPS if prev is not None else None)
            prev = idx
            surfaces.append(np.ascontiguousarray(idx.T))
    pairs = list(range(2, n))
    counts = [plan_frame(surfaces[t - 2], surfaces[t]).entries for t in pairs]
    cuts = [scene[t] != scene[t - 2] for t in pairs]
    got = pick_pairs(counts, cuts, picks)
    return {name: (surfaces[pairs[k] - 2], surfaces[pairs[k]]) for name, k in got.items()}
