#!/usr/bin/env python3
"""Host execution of the sparse frame decoder (src/video.asm, VID_PAGE3, every build).

Runs the EMITTED bytes of build\\nextdaad.nex on the tests\\vidraw_contract.py machine: the raw
schedule page A built for a 320x256 clip (vid_raw_sched_build), the sparse block copied into it
by vid_spa_install from VID_PAGE3, then vid_spa_kq against port $EB serving a sparse picture
in the part 3 format (nxv2sparse.plan_picture: page ops, no per-entry check in the player).
Checks the installer's entries (direct, the return to VID_PAGE2, and in DEBUG the bench's
nxb_spa_install), the surface against apply_picture, the card position, writes and MMU2 pages
under random legal lists, the stop at a page op on the last page, the entry cost and read
spacing, the sentinel, the raw stereo sound handler fired at every instruction boundary, the
alternate set, IX and IY. The
open of a sparse clip (flags $73): nxv2_open_body's parse and its raw staging from .nosched
against a raw open of the same shape, the refusals, the pump's kinds and sector count, and a
raw open after a sparse one. The frame routine (vid_spa_frame, vid_spa_go in page A): alone
against a staged session (counts, the hold against a served play pointer, the stop key), and
the emitted vid_run from the preload through whole clips with CTC 0's handler modelled (the
two screens against nxv2dec with two screens, the switch and paint times against the sound played, under-runs,
loop mode with vid_loop_rewind modelled). The vidraw_contract Z80 model gains the IX/IY
opcodes KQ uses.

    .\\build.ps1   then   python tests\\sparse_contract.py
"""
import bisect
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sparse_proto as sp                                       # noqa: E402
import nxv2switch as sw                                         # noqa: E402
import vidraw_contract as vc                                    # noqa: E402
from dma_contract import Fail, read_sld, read_page              # noqa: E402,F401
from vidraw_contract import (SYMS, S, SLOT, SCHED_PAGE, BACK_BANK, STACK, RET, PORT_SPI,  # noqa: E402
                             Card, Stop, RawMachine, aborts, blocks, build_sched, hot_cells,
                             mapnr, nxb_machine, stray_writes, set_alt_hl, alt_hl)

FIRST = BACK_BANK * 2               # the surface's first page: pages FIRST..FIRST+9
DECODERS = ("vid_spa_kq",)
ALT = {"b": 0x11, "c": 0x22, "d": 0x33, "e": 0x44, "h": 0x55, "l": 0x66, "a": 0x77}
ALT_F = (1, 0, 1)


class Skip(Exception):
    pass


def _dd(c):
    op = c.imm8()
    if op == 0x21:
        c.ix = c.imm16()
    elif op == 0x2A:
        c.ix = c.r16(c.imm16())
    elif op == 0xE5:
        c.push(c.ix)
    elif op == 0xE1:
        c.ix = c.pop()
    elif op == 0xE9:
        c.pc = c.ix
    elif op == 0x6F:                            # ld ixl, a
        c.ix = c.ix & 0xFF00 | c.a
    elif op == 0x7D:                            # ld a, ixl
        c.a = c.ix & 0xFF
    else:
        raise Fail(f"opcode DD {op:02X} at ${c.at:04X} is not in the model")


def _fd(c):
    op = c.imm8()
    if op == 0x21:
        c.iy = c.imm16()
    elif op == 0xE5:
        c.push(c.iy)
    elif op == 0xE1:
        c.iy = c.pop()
    elif op == 0xE9:
        c.pc = c.iy
    else:
        raise Fail(f"opcode FD {op:02X} at ${c.at:04X} is not in the model")


vc.EXT[0xDD] = _dd
vc.EXT[0xFD] = _fd


# --------------------------------------------------------------------------- machine

_BASE = {}


def bench_image():
    return "dbgNoBank" in SYMS


def machine(cls=None):
    """The vidraw_contract machine (DEBUG: with NXB_PAGE) plus VID_PAGE3 in physical RAM."""
    if bench_image():
        mc = nxb_machine(cls)
    else:
        mc = (cls or RawMachine)(SYMS)
        for s in range(8):
            mc.nr[0x50 + s] = mc.mmu[s]
    p3 = S("VID_PAGE3")
    mc.phys[p3 * SLOT:(p3 + 1) * SLOT] = read_page(p3)
    set_pool(mc, range(S("BANK_EXP_FIRST"), S("BANK_EXP_LAST") + 1))
    return mc


def set_pool(mc, free):
    """bankTable: the banks in free BT_FREE, every other entry BT_RESERVED."""
    t = S("bankTable")
    for b in range(S("BANK_TABLE_SIZE")):
        mc.mem[t + b] = S("BT_FREE") if b in free else S("BT_RESERVED")


def bank_table(mc):
    t = S("bankTable")
    return bytes(mc.mem[t:t + S("BANK_TABLE_SIZE")])


def schedule():
    """A machine with page A built for a 320x256 raw clip, nothing installed; MMU7 VID_PAGE."""
    mc = machine()
    if build_sched(mc, 1, 320, 256).fc:
        raise Fail("vid_raw_sched_build set CF for 320x256")
    mapnr(mc, 7, S("VID_PAGE"))
    mapnr(mc, 6, 12)
    mapnr(mc, 2, 10)
    mc.poke("vidRawSchedPage", SCHED_PAGE)
    for n in ("vidRlDiv", "vidRlSpinDiv"):
        if n in SYMS:
            mc.poke(n, 250)
    mc.sync()
    return mc


def install(mc, entry):
    """Run one installer entry from its contract's mapping: vid_spa_install and
    vid_spa_install2 with MMU7 = VID_PAGE3, nxb_spa_install with MMU6 = NXB_PAGE and MMU7 =
    VID_PAGE. -> cpu."""
    if entry == "nxb_spa_install":
        mapnr(mc, 6, S("NXB_PAGE"))
    else:
        mapnr(mc, 7, S("VID_PAGE3"))
    return mc.run(entry)


def base():
    """A machine with page A built for a 320x256 raw clip and the sparse block installed by
    vid_spa_install; its snapshot is restored for every run."""
    if "snap" not in _BASE:
        for n in DECODERS + ("vid_spa_install", "vid_spa_install2", "vidSpaT", "vidSpaLen",
                             "VID_PAGE3", "VR_SPA", "VR_SPA_LEN", "VR_SPA_RBUF", "VR_SPA_QSLD"):
            S(n)
        p3 = S("VID_PAGE3")
        off = [n for n in ("vid_spa_install", "vid_spa_install2", "vidSpaT")
               if SYMS[n][0] != p3]
        if off:
            raise Fail(f"not VID_PAGE3 labels: {off}")
        mc = schedule()
        if install(mc, "vid_spa_install").fc:
            raise Fail("vid_spa_install refused the 320x256 classic schedule")
        if mc.mmu[2] != SCHED_PAGE or mc.mmu[7] != p3 or mc.mmu[6] != 12:
            raise Fail(f"vid_spa_install left MMU2 {mc.mmu[2]}, MMU6 {mc.mmu[6]}, "
                       f"MMU7 {mc.mmu[7]}")
        t, n = S("vidSpaT") & 0x1FFF, S("vidSpaLen")
        a = SCHED_PAGE * SLOT + S("VR_SPA") - 0xC000
        if bytes(mc.phys[a:a + n]) != bytes(mc.phys[p3 * SLOT + t:p3 * SLOT + t + n]):
            raise Fail("page A at VR_SPA is not VID_PAGE3's template")
        mapnr(mc, 7, S("VID_PAGE"))
        mapnr(mc, 2, FIRST)
        mapnr(mc, 6, SCHED_PAGE)
        mc.sync()
        _BASE["mc"] = mc
        _BASE["snap"] = (bytes(mc.phys), list(mc.mmu), dict(mc.nr))
    mc = _BASE["mc"]
    restore(mc, _BASE["snap"])
    return mc


def restore(mc, snap):
    phys, mmu, nr = snap
    mc.phys[:] = phys
    mc.mmu = list(mmu)
    for s, p in enumerate(mc.mmu):
        mc.mem[s * SLOT:(s + 1) * SLOT] = mc.phys[p * SLOT:(p + 1) * SLOT]
    if hasattr(mc.nr, "mc"):
        mc.nr.clear()
        mc.nr.update(nr)
    else:
        mc.nr = dict(nr)
    mc.nrlog, mc.mmu_writes = [], []
    mc.dac = None
    cpu = mc.cpu
    cpu.alt.update(ALT)
    cpu.alt["f"] = ALT_F
    cpu.iff = 1


def put_surface(mc, surf):
    mc.load_phys(FIRST * SLOT, np.ascontiguousarray(surf, np.uint8).reshape(-1).tobytes())


def get_surface(mc):
    mc.sync()
    return np.frombuffer(bytes(mc.phys[FIRST * SLOT:(FIRST + 10) * SLOT]),
                         np.uint8).reshape(320, 256)


def allow():
    """Writes a decode may make outside the surface: the bench block, VR_SCRATCH, the stack,
    the hot cells the sector open owns."""
    blk, lim = S("VR_SPA") - 0xC000, S("VR_SCHED_LIMIT") - 0xC000
    scr = S("VR_SCRATCH") - 0xC000
    hot = hot_cells()
    a = {SCHED_PAGE: lambda k: blk <= k < lim or scr <= k < scr + 512,
         5: lambda k: (STACK - 0x100) - 0xA000 <= k < STACK - 0xA000,
         S("VID_PAGE"): lambda k: k in hot}
    for p in range(FIRST, FIRST + 10):
        a[p] = True
    return a


def traps(mc):
    t = dict(aborts())
    if "vid_rl_poll" in SYMS:
        def noop(cpu):
            cpu.pc = cpu.pop()
        t[S("vid_rl_poll")] = noop
    return t


def run(mc, name, card, irq_at=None, budget=4_000_000):
    """One frame from the decoder's entry contract. irq_at: the instruction count at which
    video_ctc_isr_raw_st is entered as an interrupt. Returns the instructions executed."""
    mc.set_card(card)
    cpu = mc.cpu
    cpu.c, cpu.e = PORT_SPI, FIRST
    cpu.sp = STACK
    cpu.push(RET)
    cpu.pc = S(name)
    tr = traps(mc)
    isr = S("video_ctc_isr_raw_st")
    steps = 0
    while cpu.pc != RET:
        if steps == irq_at:
            cpu.iff = 0
            cpu.push(cpu.pc)
            cpu.pc = isr
            irq_at = None
        t = tr.get(cpu.pc)
        if t is not None:
            t(cpu)
            continue
        cpu.step()
        steps += 1
        if steps > budget:
            raise Fail(f"{name} did not return")
    mc.sync()
    return steps


def frame_card(fb):
    return Card(blocks(fb), waits=0, crc_first=True)


def check_pages(mc, what):
    for n, v in mc.mmu_writes:
        if n != 0x52 or not FIRST <= v <= FIRST + 9:
            raise Fail(f"{what}: NR ${n:02X} = {v} (surface pages {FIRST}..{FIRST + 9})")


def decode_frame(name, prev, fb, what):
    mc = base()
    put_surface(mc, prev)
    mc.sync()
    before = bytes(mc.phys)
    card = frame_card(fb)
    run(mc, name, card)
    if card.pos != len(card.stream):
        raise Fail(f"{what}: card at {card.pos} of {len(card.stream)}")
    stray_writes(before, bytes(mc.phys), allow())
    check_pages(mc, what)
    return mc, get_surface(mc)


# --------------------------------------------------------------------------- cases

def case_install():
    """Each installer entry on a classic schedule ending at VR_SPA - 7 (installed) and VR_SPA - 6
    (refused, page A untouched): CF, page A, MMU2 = page A after; vid_spa_install leaves MMU7 on
    VID_PAGE3, vid_spa_install2 returns on VID_PAGE2, nxb_spa_install (DEBUG) on VID_PAGE with
    MMU6 kept. Every installed page A is the same bytes."""
    entries = {"vid_spa_install": "VID_PAGE3", "vid_spa_install2": "VID_PAGE2"}
    if bench_image():
        entries["nxb_spa_install"] = "VID_PAGE"
    tail = S("vrgTail")
    done = set()
    for entry, mmu7 in entries.items():
        for v, refuse in ((S("VR_SPA") - 7, False), (S("VR_SPA") - 6, True)):
            mc = schedule()
            mc.map(7, S("VID_PAGE2"))
            mc.mem[tail:tail + 2] = v.to_bytes(2, "little")
            mapnr(mc, 7, S("VID_PAGE"))
            mc.sync()
            mc.phys[SCHED_PAGE * SLOT + S("VR_SPA") - 0xC000] ^= 0xFF
            before = bytes(mc.phys[SCHED_PAGE * SLOT:(SCHED_PAGE + 1) * SLOT])
            mmu6 = S("NXB_PAGE") if entry == "nxb_spa_install" else 12
            cpu = install(mc, entry)
            mc.sync()
            what = f"{entry} with VR_TAILA ${v:04X}"
            if bool(cpu.fc) != refuse:
                raise Fail(f"{what}: CF {cpu.fc}")
            page = bytes(mc.phys[SCHED_PAGE * SLOT:(SCHED_PAGE + 1) * SLOT])
            if (page != before) != (not refuse) or mc.mmu[2] != SCHED_PAGE:
                raise Fail(f"{what}: page A written {page != before}, MMU2 {mc.mmu[2]}")
            if (mc.mmu[6], mc.mmu[7]) != (mmu6, S(mmu7)):
                raise Fail(f"{what}: MMU6 {mc.mmu[6]}, MMU7 {mc.mmu[7]} (want {mmu7})")
            if not refuse:
                done.add(page)
    if len(done) != 1:
        raise Fail("the installer entries leave page A different")


def page_op_pair(skip_pages=()):
    """nxv2_selftest's page-op pair: 20-byte changes at 100, 3000 and 7000 of every page not in
    skip_pages, on a zero surface."""
    prev = np.zeros((320, 256), np.uint8)
    tgt = prev.copy()
    flat = tgt.reshape(-1)
    for q in range(10):
        if q not in skip_pages:
            for o in (100, 3000, 7000):
                flat[q * 8192 + o:q * 8192 + o + 20] = q + 1
    return prev, tgt


def ref_pairs():
    """(name, prev, tgt): both synthetic frames, the page-op pairs (all ten pages; pages 4 and
    5 unchanged), a run ending at a page end with a change at the next page's start."""
    out = [(k,) + tuple(sp.synthetic(k)) for k in ("tiny", "big")]
    out += [("page ops",) + page_op_pair(), ("page ops, 4 and 5 unchanged",) + page_op_pair((4, 5))]
    prev = np.zeros((320, 256), np.uint8)
    tgt = prev.copy()
    tgt.reshape(-1)[8192 - 50:8192 + 10] = 7
    return out + [("read to the page end", prev, tgt)]


def case_reference():
    """Format lists (plan_picture) of ref_pairs through KQ: the surface apply_picture gives (the
    target), the card at the picture's end (the block installed by vid_spa_install)."""
    for kind, prev, tgt in ref_pairs():
        plan = sps.plan_picture(prev, tgt)
        fb = sps.picture_bytes(plan)
        want = sps.apply_picture(prev, fb)
        if not np.array_equal(want, tgt):
            raise Fail(f"{kind}: the reference does not round trip")
        if kind.startswith("page ops") and plan.page_ops != 9:
            raise Fail(f"{kind}: {plan.page_ops} page ops")
        for name in DECODERS:
            _, got = decode_frame(name, prev, fb, f"{name} {kind}")
            if not np.array_equal(got, want):
                bad = np.argwhere(got != want)[0]
                raise Fail(f"{name} {kind}: surface differs first at x={bad[0]} y={bad[1]}")


def legal_pair(rng):
    """A random surface pair: every page edge changed one of four ways (a page's last bytes,
    the next page's first, both, a run across the edge), the surface's first and last bytes,
    scattered bytes and runs on a random subset of pages (the others left unchanged)."""
    size = 320 * 256
    prev = rng.integers(0, 256, size, dtype=np.uint8)
    tgt = prev.copy()

    def chg(a, n):
        a, b = max(0, a), min(size, a + n)
        tgt[a:b] ^= rng.integers(1, 256, b - a, dtype=np.uint8)
    for q in range(1, 10):
        e, k, how = q * 8192, int(rng.integers(1, 9)), int(rng.integers(0, 4))
        if how in (0, 2):
            chg(e - k, k)
        if how in (1, 2):
            chg(e, k)
        if how == 3:
            chg(e - k, 2 * k + int(rng.integers(0, 200)))
    chg(0, int(rng.integers(1, 4)))
    chg(size - int(rng.integers(1, 4)), 3)
    for q in range(10):
        if rng.random() < 0.4:
            continue
        for _ in range(int(rng.integers(0, 40))):
            chg(q * 8192 + int(rng.integers(0, 8192)), int(rng.integers(1, 3)))
        for _ in range(int(rng.integers(0, 3))):
            chg(q * 8192 + int(rng.integers(0, 8192)), int(rng.integers(1, 400)))
    return prev.reshape(320, 256), tgt.reshape(320, 256)


def case_legal_fuzz():
    """60 seeded random surface pairs (legal_pair) planned by plan_picture, through KQ: the
    surface apply_picture gives, the card at the picture's end, no write outside the surface
    pages and the allowed cells, no MMU2 page past the picture's last, IX and IY given back."""
    rng = np.random.default_rng(0x5A5A)
    for i in range(60):
        prev, tgt = legal_pair(rng)
        fb = sps.picture_bytes(sps.plan_picture(prev, tgt))
        want = sps.apply_picture(prev, fb)
        if not np.array_equal(want, tgt):
            raise Fail(f"pair {i}: the reference does not round trip")
        for name in DECODERS:
            what = f"pair {i} {name}"
            mc = base()
            put_surface(mc, prev)
            mc.sync()
            before = bytes(mc.phys)
            card = frame_card(fb)
            mc.cpu.ix, mc.cpu.iy = 0x1234, 0x5678
            run(mc, name, card)
            if card.pos != len(card.stream):
                raise Fail(f"{what}: card at {card.pos} of {len(card.stream)}")
            stray_writes(before, bytes(mc.phys), allow())
            check_pages(mc, what)
            if (mc.cpu.ix, mc.cpu.iy) != (0x1234, 0x5678):
                raise Fail(f"{what}: IX ${mc.cpu.ix:04X} IY ${mc.cpu.iy:04X}")
            got = get_surface(mc)
            if not np.array_equal(got, want):
                bad = np.argwhere(got != want)[0]
                raise Fail(f"{what}: surface differs first at x={bad[0]} y={bad[1]}")


def case_last_page():
    """Nine (next page, advance $2000) pairs, a read at page 9 + 5, a tenth next-page op, then a
    read and the end (apply_picture refuses the tenth): KQ stops at the tenth (the read before
    it applied, nothing after), MMU2 written only with the surface's pages 1-9 in turn, the open
    pixel sector drained (the card at its end), no stray write, IX and IY given back."""
    lst = bytes((3, 0, 35, 0)) * 9 + bytes((5, 0xFE, 3, 0, 7, 0xFE, 0, 0))
    pix = bytes((i * 13 + 1) & 0xFF for i in range(512))
    try:
        sps.apply_picture(np.zeros((320, 256), np.uint8), lst + bytes(512 - len(lst)) + pix)
        raise Fail("apply_picture took the tenth next-page op")
    except ValueError as e:
        if "page 9" not in str(e):
            raise Fail(f"apply_picture: {e}") from None
    prev = np.zeros((320, 256), np.uint8)
    want = prev.copy().reshape(-1)
    want[9 * 8192 + 5] = pix[0]
    for name in DECODERS:
        mc = base()
        put_surface(mc, prev)
        mc.sync()
        before = bytes(mc.phys)
        card = frame_card(lst + bytes(512 - len(lst)) + pix)
        mc.cpu.ix, mc.cpu.iy = 0x1234, 0x5678
        run(mc, name, card)
        if card.pos != len(card.stream):
            raise Fail(f"{name}: card at {card.pos} of {len(card.stream)}")
        stray_writes(before, bytes(mc.phys), allow())
        pages = [v for n, v in mc.mmu_writes if n == 0x52]
        if pages != list(range(FIRST + 1, FIRST + 10)):
            raise Fail(f"{name}: MMU2 pages {pages}")
        if (mc.cpu.ix, mc.cpu.iy) != (0x1234, 0x5678):
            raise Fail(f"{name}: IX ${mc.cpu.ix:04X} IY ${mc.cpu.iy:04X}")
        if not np.array_equal(get_surface(mc).reshape(-1), want):
            raise Fail(f"{name}: surface is not the one read at page 9")


def case_sentinel():
    """256 read ops and no terminator: the frame ends at the sentinel (the slide's two nops),
    exactly the list and one pixel sector read, the 256 reads applied."""
    rng = random.Random(7)
    pix = bytes(rng.randint(0, 255) for _ in range(512))
    prev = np.zeros((320, 256), np.uint8)
    want = prev.copy().reshape(-1)
    for k in range(256):
        want[k * 5 + 3:k * 5 + 5] = np.frombuffer(pix, np.uint8, 2, 2 * k)
    want = want.reshape(320, 256)
    for name, lst in (("vid_spa_kq", bytes((3, 252)) * 256),):
        mc = base()
        put_surface(mc, prev)
        mc.sync()
        before = bytes(mc.phys)
        card = frame_card(lst + pix)
        run(mc, name, card)
        if card.pos != len(card.stream):
            raise Fail(f"{name}: card at {card.pos} of {len(card.stream)}")
        stray_writes(before, bytes(mc.phys), allow())
        if not np.array_equal(get_surface(mc), want):
            raise Fail(f"{name}: surface is not the 256 reads")


def short_frame():
    """One chunk: five reads, the last two after a page op (page 0's run ends at 8120, then
    8197 and 8492 on page 1), then the end; one pixel sector."""
    rng = np.random.default_rng(3)
    prev = rng.integers(0, 256, (320, 256), dtype=np.uint8)
    tgt = prev.copy()
    flat = tgt.reshape(-1)
    for a, n in ((10, 4), (100, 3), (8100, 20), (8192 + 5, 6), (8192 + 300, 2)):
        flat[a:a + n] ^= 0xA5
    plan = sps.plan_picture(prev, tgt)
    fb = sps.picture_bytes(plan)
    if plan.list_sectors != 1 or plan.entries != 5 or plan.page_ops != 1:
        raise Fail("short frame: not one chunk of five reads and a page op")
    return prev, fb, sps.apply_picture(prev, fb)


def case_irq():
    """video_ctc_isr_raw_st entered after every instruction boundary of a short frame in turn
    (KQ), HL' in the ring: the surface and the card position never change, HL' advances
    by 2, BC' and DE' come back."""
    base_hl = S("vidAudBuf") + 0x40
    for name in DECODERS:
        prev, fb, want = short_frame()
        mc = base()
        put_surface(mc, prev)
        mc.sync()
        snap = (bytes(mc.phys), list(mc.mmu), dict(mc.nr))
        card = frame_card(fb)
        n = run(mc, name, card)
        if not np.array_equal(get_surface(mc), want) or card.pos != len(card.stream):
            raise Fail(f"{name}: the short frame fails without interrupts")
        for k in range(n):
            restore(mc, snap)
            mc.dac = []
            set_alt_hl(mc.cpu, base_hl)
            card = frame_card(fb)
            run(mc, name, card, irq_at=k)
            if len(mc.dac) != 2 or alt_hl(mc.cpu) != base_hl + 2:
                raise Fail(f"{name} irq at {k}: DAC writes {mc.dac}, HL' ${alt_hl(mc.cpu):04X}")
            alt = {r: mc.cpu.alt[r] for r in "bcde"}       # AF' is the handler's scratch
            if alt != {r: ALT[r] for r in "bcde"}:
                raise Fail(f"{name} irq at {k}: alternate set {alt}")
            if card.pos != len(card.stream):
                raise Fail(f"{name} irq at {k}: card at {card.pos} of {len(card.stream)}")
            if not np.array_equal(get_surface(mc), want):
                raise Fail(f"{name} irq at {k}: surface changed")
            stray_writes(snap[0], bytes(mc.phys), allow())


def kq_trace(data, prev=None):
    """vid_spa_kq over data (a list sector and its pixel sectors) from base(), Zilog T summed
    by tstep. -> (mc, card, T to the return, T of it at slot 7 (VID_PAGE: the sector open, the
    slide), [(I/O start T, phase, address)] per card read)."""
    mc = base()
    put_surface(mc, prev if prev is not None else np.zeros((320, 256), np.uint8))
    mc.sync()
    card = frame_card(data)
    mc.set_card(card)
    cpu = mc.cpu
    cpu.c, cpu.e = PORT_SPI, FIRST
    cpu.sp = STACK
    cpu.push(RET)
    cpu.pc = S("vid_spa_kq")
    stops = traps(mc)
    t, hot, marks = 0, 0, []
    while cpu.pc != RET:
        if cpu.pc in stops:
            raise Fail(f"kq_trace: reached ${cpu.pc:04X} (a trap)")
        pc, n = cpu.pc, len(card.log)
        op, sub = mc.mem[pc], mc.mem[(pc + 1) & 0xFFFF]
        dt = tstep(mc)
        if len(card.log) != n:
            key = ("ini" if op == 0xED and sub == 0xA2 else
                   "in r,(c)" if op == 0xED and sub & 0xC7 == 0x40 else
                   "in a,(n)" if op == 0xDB else None)
            if key is None or len(card.log) - n != 1:
                raise Fail(f"kq_trace: card read by {op:02X} {sub:02X} at ${pc:04X}")
            marks.append((t + vc.IO_START[key],) + card.log[-1])
        t += dt
        if pc >= 0xE000:
            hot += dt
        if t > 20_000_000:
            raise Fail("kq_trace: did not return")
    mc.sync()
    return mc, card, t, hot, marks


# ENTRY_LIST through vid_spa_kq on the part 2 decoder bytes (e2ab5f2, unchanged in be886a4),
# with the per-entry bound check: 34813 T in all (kq_trace, DEBUG build of be886a4), of which
# DEBUG's VID_PAGE (unchanged since) takes ENTRY_HOT_DEBUG. The rest is the same in every build.
ENTRY_LIST = bytes((1, 0xFE)) * 100 + bytes(2)
ENTRY_HOT_DEBUG = 328
ENTRY_T_PART2 = 34813 - ENTRY_HOT_DEBUG


def case_entry_cost():
    """100 one-byte reads inside page 0, then the end: kq_trace's T outside VID_PAGE is
    ENTRY_T_PART2 less 1800 (18 T an entry: ld a, h / cp $5F / jr nc gone); the surface and the
    card as the reference; no card read gap under 15 T (under 16 only within a CRC pair), the
    gap from one entry's read to the next printed."""
    pix = bytes((i * 7 + 3) & 0xFF for i in range(512))
    mc, card, t, hot, marks = kq_trace(ENTRY_LIST + bytes(512 - len(ENTRY_LIST)) + pix)
    want = np.zeros(320 * 256, np.uint8)
    want[1:200:2] = np.frombuffer(pix, np.uint8, 100)
    if not np.array_equal(get_surface(mc).reshape(-1), want) or card.pos != len(card.stream):
        raise Fail(f"surface or card ({card.pos} of {len(card.stream)}) not the 100 reads")
    gaps = [b[0] - a[0] for a, b in zip(marks, marks[1:])]
    for a, b in zip(marks, marks[1:]):
        if b[0] - a[0] < 15 or b[0] - a[0] < 16 and not a[1] == b[1] == "crc":
            raise Fail(f"{a[1]} read at ${a[2]:04X} to {b[1]} at ${b[2]:04X}: {b[0] - a[0]} T")
    data = [m[0] for m in marks if m[1] == "data"]
    entry = sorted({b - a for a, b in zip(data[512:611], data[513:612])})
    print(f"  kq entry cost: {t} T, {hot} at VID_PAGE, {t - hot} outside (part 2 "
          f"{ENTRY_T_PART2}); entry to entry read gap {entry} T, least gap {min(gaps)} T")
    if t - hot != ENTRY_T_PART2 - 1800:
        raise Fail(f"{t - hot} T outside VID_PAGE, expected {ENTRY_T_PART2} - 1800")


def case_alt():
    """AF', BC', DE', HL', IX and IY hold sentinels before each decoder (no interrupts) and
    after."""
    for name in DECODERS:
        prev, fb, want = short_frame()
        mc = base()
        put_surface(mc, prev)
        mc.sync()
        mc.cpu.ix, mc.cpu.iy = 0xDEAD, 0xBEEF
        run(mc, name, frame_card(fb))
        got = dict(mc.cpu.alt)
        if {r: got[r] for r in ALT} != ALT or got["f"] != ALT_F:
            raise Fail(f"{name}: alternate set {got}")
        if (mc.cpu.ix, mc.cpu.iy) != (0xDEAD, 0xBEEF):
            raise Fail(f"{name}: IX ${mc.cpu.ix:04X} IY ${mc.cpu.iy:04X}")
        if not np.array_equal(get_surface(mc), want):
            raise Fail(f"{name}: surface")


# --------------------------------------------------------------------------- open and staging

import nxv2enc                                                  # noqa: E402 (path: sparse_proto)

HDR_PAGE = 104              # the header's page at MMU6 for the parse (ring page 0's stand-in)
MMU2_ENTRY = 9              # vidSvMmu2: the page the open's entry captured at MMU2
SHAPES = ((320, 256, 2), (320, 192, 1), (280, 224, 2))


def header(flags=0x73, channels=2, w=320, h=256, fps=25, real=None):
    """A 512-byte raw header on the 320 surface (pack_header), its flags byte then flags."""
    areal = nxv2enc.audio_layout(fps, channels, raw=True)[2]
    hdr = bytearray(nxv2enc.pack_header(
        width=320, height=h, fps=fps, channels=channels, arate=nxv2enc.RATE_STEREO,
        frame_count=10, audio_bytes_per_frame=areal, ring_start_margin_blocks=2,
        per_frame_cap_blocks=-(-w * h // 512) + 1, flags=0x13, raw_width=w))
    hdr[S("NXV2_OFF_FLAGS")] = flags
    if real is not None:
        hdr[S("NXV2_OFF_ABYTES"):S("NXV2_OFF_ABYTES") + 2] = vc.le(real)
    return bytes(hdr)


def ends(table):
    """Traps {address: value} that end a run, the value appended to the returned list (a
    callable value is given the cpu)."""
    got = []

    def end(v):
        def t(cpu):
            got.append(v(cpu) if callable(v) else v)
            cpu.pc = RET
        return t
    return {S(k): end(v) for k, v in table.items()}, got


def parse(mc, hdr):
    """nxv2_open_body from .h_ok (shape and height staged, the header at MMU6) to .geodone
    or .badu. -> True when the header is accepted."""
    mapnr(mc, 7, S("VID_PAGE2"))
    mapnr(mc, 6, HDR_PAGE)
    mc.load_phys(HDR_PAGE * SLOT, hdr)
    mc.poke("savedMMU6", 12)
    mc.poke("vidP_Shape", hdr[S("NXV2_OFF_WIDTH")])
    mc.poke("vidP_HeightB", hdr[S("NXV2_OFF_HEIGHT")])
    traps, got = ends({"nxv2_open_body.badu": False, "nxv2_open_body.geodone": True})
    mc.run("nxv2_open_body.h_ok", traps=traps)
    return got[0]


def stage(mc, hdr, w, h, tweak=None):
    """An accepted header's open to its handoff: the parse; vid_raw_sched_build in page A as
    .direct_setup runs it; tweak(mc); then .nosched (vid_stage_common, the direct extras,
    vid_raw_stage) with data_save modelled, MMU2 = 10. -> None at .handoff, else B at .fail."""
    if not parse(mc, hdr):
        raise Fail(f"flags ${hdr[S('NXV2_OFF_FLAGS')]:02X} {w}x{h}: the header was refused")
    if build_sched(mc, 1, w, h).fc:
        raise Fail(f"{w}x{h}: vid_raw_sched_build set CF")
    sec = -(-w * h // 512)
    mc.poke("vidRawSecC", sec)
    mc.poke("vidCapBlkC", sec + 1)
    mc.poke("vidSizeLo", vc.le(0xD000))
    mc.poke("vidSizeHi", vc.le(0x0007))
    mc.poke("vidSvMmu2", MMU2_ENTRY)
    mc.poke("vidDeliverDir", 1)                 # .direct_setup's first write
    mapnr(mc, 6, 12)
    mapnr(mc, 2, 10)
    if tweak:
        tweak(mc)
    mc.sync()

    def save(cpu):
        mc.poke("savedMMU6", mc.mmu[6])
    traps, got = ends({"nxv2_open_body.handoff": None, "nxv2_open_body.fail": lambda c: c.b})
    traps[S("data_save")] = vc.ret_trap(save)
    mc.nrlog = []
    mc.run("nxv2_open_body.nosched", traps=traps)
    return got[0]


def page(mc, p):
    return bytes(mc.phys[p * SLOT:(p + 1) * SLOT])


def off(name):
    return S(name) & 0x1FFF


def spa_pump():
    """The pump template with a sparse session's patches: the tag store a call to
    vid_spa_tag, the kind bound 4."""
    b = bytearray(vc.pump_template())
    t, k = S("vrPumpT.tag") - S("VR_PUMP"), S("vrPumpT.kind") - S("VR_PUMP")
    if b[t] != 0x32 or b[k:k + 2] != b"\xFE\x02":
        raise Fail("the pump template's tag store or kind bound moved")
    b[t:t + 3] = b"\xCD" + vc.le(S("vid_spa_tag"))
    b[k + 1] = 4
    return bytes(b)


def diffs(a, b, skip=()):
    """Offsets where pages a and b differ, outside the [lo, hi) ranges in skip."""
    return [k for k in range(SLOT) if a[k] != b[k] and not any(lo <= k < hi for lo, hi in skip)]


def case_open_accepted():
    """A $73 header passes the parse with vidP_Sparse 1, vidP_Raw 1 and the direct hint. For
    320x256 stereo, 320x192 mono and 280x224 stereo, the sparse open and the $13 open of the
    same shape on fresh machines both reach the handoff; against the raw one the sparse one
    differs on VID_PAGE only in vidSparse (1), vid_decode_any.raw's operand (vid_spa_frame),
    vidFrames (the header's 10, plus the opening section) and in DEBUG vid_run.uruncall's
    operand (spa_urun),
    on VID_PAGE2 only in vidP_Sparse, in page A only in the sparse block (VID_PAGE3's template
    at VR_SPA, vid_spa_tag at VR_SPA_TAG) and the pump's two patches, page B not at all; MMU2
    is the entry's capture after the sparse open and untouched by the raw one."""
    mc = machine()
    if not parse(mc, header()) or (mc.peek("vidP_Sparse"), mc.peek("vidP_Raw"),
                                   mc.peek("vidHdrDirectC")) != (1, 1, 2):
        raise Fail(f"$73: vidP_Sparse {mc.peek('vidP_Sparse')}, vidP_Raw {mc.peek('vidP_Raw')}, "
                   f"vidHdrDirectC {mc.peek('vidHdrDirectC')}")
    p3 = read_page(S("VID_PAGE3"))
    tmpl = p3[off("vidSpaT"):off("vidSpaT") + S("vidSpaLen")]
    tag = p3[off("vidSpaTagT"):off("vidSpaTagT") + S("vidSpaTagLen")]
    hot, p2 = S("VID_PAGE"), S("VID_PAGE2")
    blk = (S("VR_SPA") - 0xC000, S("VR_SCHED_LIMIT") - 0xC000)
    pump = S("VR_PUMP") - 0xC000
    for w, h, ch in SHAPES:
        what = f"{w}x{h} {'stereo' if ch == 2 else 'mono'}"
        runs = {}
        for flags in (0x73, 0x13):
            m = machine()
            v = stage(m, header(flags, ch, w, h), w, h)
            if v is not None:
                raise Fail(f"{what} flags ${flags:02X}: the open failed, B = {v}")
            runs[flags] = (m, page(m, hot), page(m, p2), page(m, SCHED_PAGE),
                           page(m, SCHED_PAGE + 1))
        (ms, hs, s2, sa, sb), (mr, hr, r2, ra, rb) = runs[0x73], runs[0x13]
        sp_ = off("vidSparse")
        dec = off("vid_decode_any.raw") + 1
        fr = off("vidFrames")
        nfr = int.from_bytes(hr[fr:fr + 2], "little")
        ok = {sp_, dec, dec + 1, fr, fr + 1}
        if "vid_run.uruncall" in SYMS:          # DEBUG: URUN= through spa_urun
            u = off("vid_run.uruncall")
            ok |= {u, u + 1}
            if hs[u:u + 2] != vc.le(S("spa_urun")) or hr[u:u + 2] != vc.le(S("vid_dbg_urun")):
                raise Fail(f"{what}: vid_run.uruncall {hs[u:u + 2].hex()}/{hr[u:u + 2].hex()}")
        if not set(diffs(hs, hr)) <= ok or hs[sp_] != 1 \
                or hr[sp_] != 0 or hs[dec:dec + 2] != vc.le(S("vid_spa_frame")) \
                or hr[dec:dec + 2] != vc.le(S("vid_raw_frame")) or nfr != 10 \
                or hs[fr:fr + 2] != vc.le(nfr + 1):
            raise Fail(f"{what}: VID_PAGE differs at {[hex(k) for k in diffs(hs, hr)]}")
        if diffs(s2, r2) != [off("vidP_Sparse")]:
            raise Fail(f"{what}: VID_PAGE2 differs at {[hex(k) for k in diffs(s2, r2)]}")
        pn = S("vrPumpLen")
        if diffs(sa, ra, (blk, (pump, pump + pn))) or sb != rb \
                or sa[pump:pump + pn] != spa_pump() or ra[pump:pump + pn] != vc.pump_template():
            raise Fail(f"{what}: page A outside the block or the pump, or page B, differs")
        a, t = S("VR_SPA") - 0xC000, S("VR_SPA_TAG") - 0xC000
        if sa[a:a + len(tmpl)] != tmpl or sa[t:t + len(tag)] != tag:
            raise Fail(f"{what}: the block or vid_spa_tag is not VID_PAGE3's template")
        if (ms.mmu[2], ms.mmu[6], ms.mmu[7]) != (MMU2_ENTRY, hot, p2) \
                or (mr.mmu[2], mr.mmu[6], mr.mmu[7]) != (10, hot, p2) \
                or any(n == 0x52 for n, _ in mr.nrlog):
            raise Fail(f"{what}: MMU2/6/7 sparse {ms.mmu[2]}/{ms.mmu[6]}/{ms.mmu[7]}, raw "
                       f"{mr.mmu[2]}/{mr.mmu[6]}/{mr.mmu[7]}")


def case_open_refused():
    """Every flags byte through the parse, stereo and mono: accepted exactly $01, $03, $13 and
    $73 stereo, $13 and $73 mono (named: the part 2 sparse $33, $53, $63, $F3, $23, $31, $32 and
    the mono $03 and $23 reach .badu, as an unknown flag does); vidP_Sparse is 1 only for $73.
    A sparse clip whose sound leaves fewer than 3 pad bytes (real & 511 = 510, 511) fails at
    .fail with B = 1, nothing written to page A, MMU6 back, MMU2 the entry's; 509 opens."""
    for ch, want in ((2, {0x01, 0x03, 0x13, 0x73}), (1, {0x13, 0x73})):
        mc = machine()
        got = set()
        for f in range(256):
            if parse(mc, header(f, ch)):
                got.add(f)
                if mc.peek("vidP_Sparse") != (f == 0x73):
                    raise Fail(f"flags ${f:02X}: vidP_Sparse {mc.peek('vidP_Sparse')}")
        named = got & {0x33, 0x53, 0x63, 0xF3}
        if named:
            raise Fail(f"{ch} channels: accepted {sorted(hex(f) for f in named)}")
        if got != want:
            raise Fail(f"{ch} channels: accepted {sorted(hex(f) for f in got)}, expected "
                       f"{sorted(hex(f) for f in want)}")
    for real, refuse in ((1024 + 510, True), (1024 + 511, True), (1024 + 509, False)):
        mc = machine()
        holder = {}
        v = stage(mc, header(real=real), 320, 256,
                  tweak=lambda m: holder.setdefault("a", page(m, SCHED_PAGE)))
        if refuse:
            if v != 1 or page(mc, SCHED_PAGE) != holder["a"] \
                    or (mc.mmu[2], mc.mmu[6]) != (MMU2_ENTRY, 12):
                raise Fail(f"real {real}: B {v}, page A written {page(mc, SCHED_PAGE) != holder['a']}"
                           f", MMU2 {mc.mmu[2]}, MMU6 {mc.mmu[6]}")
        elif v is not None:
            raise Fail(f"real {real}: the open failed, B = {v}")


def case_open_noroom():
    """No legal shape's classic schedule reaches the block (the worst ends 353 bytes short), so
    vrgTail is set to VR_SPA - 6 after the build: the sparse open fails at .fail with B = 1,
    page A unwritten, MMU6 back (data_restore), MMU2 the entry's; VR_SPA - 7 opens."""
    for tail, refuse in ((S("VR_SPA") - 6, True), (S("VR_SPA") - 7, False)):
        mc = machine()
        holder = {}

        def tweak(m):
            m.map(7, S("VID_PAGE2"))
            m.poke("vrgTail", vc.le(tail))
            holder["a"] = page(m, SCHED_PAGE)
        v = stage(mc, header(), 320, 256, tweak=tweak)
        what = f"VR_TAILA ${tail:04X}"
        if refuse:
            if v != 1 or page(mc, SCHED_PAGE) != holder["a"] \
                    or (mc.mmu[2], mc.mmu[6]) != (MMU2_ENTRY, 12):
                raise Fail(f"{what}: B {v}, MMU2 {mc.mmu[2]}, MMU6 {mc.mmu[6]}")
        elif v is not None:
            raise Fail(f"{what}: the open failed, B = {v}")


_STAGED = {}


def staged(flags, ch):
    """A machine after a 320x256 open (flags, ch channels), restored from a snapshot."""
    key = (flags, ch)
    if key not in _STAGED:
        mc = machine()
        if stage(mc, header(flags, ch), 320, 256) is not None:
            raise Fail(f"flags ${flags:02X} {ch} channels: the open failed")
        mc.sync()
        _STAGED[key] = (mc, (bytes(mc.phys), list(mc.mmu), dict(mc.nr)))
    mc, snap = _STAGED[key]
    restore(mc, snap)
    return mc


def pump_ready(mc, real, nsec, section, wr):
    """A staged machine at the pump's entry, as vidraw_contract.pump_mc stages one (MMU7 =
    VID_PAGE, MMU6 = PUMP_PAGE, a CRC due, the ring $EE and empty, vidSpaSec $5A)."""
    mapnr(mc, 6, vc.PUMP_PAGE)
    mapnr(mc, 7, S("VID_PAGE"))
    for name, v in (("vidStreaming", 0), ("vidRawTag", 0x77), ("vidDsCrcDue", 1),
                    ("vidDsFrmBlk", 0), ("vidDsBound", 255), ("vidApadBlk", nsec),
                    ("vidSpaSec", 0x5A)):
        mc.poke(name, v)
    for name, v in (("vidAudFeedRem", real), ("vidDsAudBlkRem", 0), ("vidAudWr", wr),
                    ("vidStrmRunBlkH", 1000)):
        mc.poke(name, vc.le(v))
    mc.poke("vidStrmRemainBlk", (0x012345).to_bytes(3, "little"))
    for n in ("vidRlDiv", "vidRlSpinDiv"):
        if n in SYMS:
            mc.poke(n, 250)
    base = S("vidAudBuf")
    mc.mem[base:base + 8192] = bytes([0xEE]) * 8192
    set_alt_hl(mc.cpu, wr)
    mc.cpu.iff = 1
    mc.dma = vc.dma_playing(vc.Dma(), wr) if mc.peek("vidSndPath") == 2 else None
    mc.set_card(Card(blocks(section), waits=1, crc_first=True))


def sections(ch):
    """(real, nsec, [(kind, count, sound area bytes)]) for ch channels at 25 fps, from
    emit_sparse_section: kind 0 a 320x256 picture, 1 with its palette sector, 2 seven
    sectors, 3 none; then a kind 4 (the kind byte overwritten)."""
    _, _, real, padded = nxv2enc.audio_layout(25, ch, raw=True)
    snd = vc.snd_section(real, padded // 512, 0)[:real]
    pics = {0: (bytes(320 * 256), None), 1: (bytes(320 * 256), bytes(nxv2enc.PAL_BLOCK_SIZE)),
            2: (bytes(range(256)) * 14, None), 3: (b"", None)}
    out = []
    for kind, (pic, pal) in pics.items():
        sec = nxv2enc.emit_sparse_section(snd, padded, kind, picture=pic, pal=pal)
        out.append((kind, sec[padded - 2], sec[:padded]))
    bad = bytearray(out[2][2])
    bad[-1] = 4
    out.append((4, bad[-2], bytes(bad)))
    return real, padded // 512, snd, out


def pump_case(mc, real, nsec, area, cells):
    """The pump over one sound area: (Stop or None, vidRawTag, vidSpaSec). Checks the ring
    and the writes (cells: the VID_PAGE cells it may write) when it returns."""
    wr = S("vidAudBuf") + 100
    pump_ready(mc, real, nsec, area, wr)
    mc.sync()
    before = bytes(mc.phys)
    try:
        vc.pump_run(mc)
    except Stop as e:
        return e, mc.peek("vidRawTag"), mc.peek("vidSpaSec")
    stray_writes(before, bytes(mc.phys), vc.pump_allow(mc, cells))
    if mc.peek("vidAudFeedRem", 2) or mc.card.pos != len(mc.card.stream) \
            or bytes(mc.mem[S("vidAudBuf"):S("vidAudBuf") + 8192]) != vc.ring_want(wr, area[:real]):
        raise Fail(f"{real} bytes: the feed, the card or the ring is not as a raw section's")
    return None, mc.peek("vidRawTag"), mc.peek("vidSpaSec")


def case_pump():
    """Sparse sessions (320x256, stereo and mono): kinds 0-3 each leave the kind in vidRawTag
    and its sector count (160, 161, 7, 0) in vidSpaSec, the ring and the card as a raw section,
    nothing else written; kind 4 stops at vid_dec_abort with VID_ERR_OP. A raw session: kinds 2
    and 3 stop the same way, kinds 0 and 1 leave vidSpaSec $5A."""
    spa_cells = vc.PUMP_CELLS + (("vidSpaSec", 1),)
    for ch in (2, 1):
        real, nsec, _snd, secs = sections(ch)
        for flags in (0x73, 0x13):
            for kind, count, area in secs:
                what = f"{'sparse' if flags == 0x73 else 'raw'} {ch} channels kind {kind}"
                stop, tag, cnt = pump_case(staged(flags, ch), real, nsec, area,
                                           spa_cells if flags == 0x73 else vc.PUMP_CELLS)
                bad = kind > 3 or (flags == 0x13 and kind > 1)
                if bad:
                    if stop is None or not vc.reached(stop, "vid_dec_abort") \
                            or stop.a != S("VID_ERR_OP"):
                        raise Fail(f"{what}: {stop or 'returned'}, expected VID_ERR_OP")
                    continue
                want = (kind, count if flags == 0x73 else 0x5A)
                if stop is not None or (tag, cnt) != want:
                    raise Fail(f"{what}: {stop}, (vidRawTag, vidSpaSec) = {(tag, cnt)}, "
                               f"expected {want}")


def case_raw_after_sparse():
    """A sparse 320x256 open, then a raw 320x192 mono open on the same machine: VID_PAGE,
    VID_PAGE2 and page B equal those after a raw 320x256 open then the same raw open on
    another machine, page A too outside the sparse block
    (the pump the raw template), vidSparse 0, vid_decode_any.raw's operand vid_raw_frame, no MMU2
    write by the raw open; its pump then refuses kinds 2 and 3 and takes 1."""
    mc, fresh = machine(), machine()
    if stage(mc, header(), 320, 256) is not None or \
            stage(fresh, header(0x13), 320, 256) is not None:
        raise Fail("the first open failed")
    for m in (mc, fresh):
        if stage(m, header(0x13, 1, 320, 192), 320, 192) is not None:
            raise Fail("the raw open failed")
    hot, p2 = S("VID_PAGE"), S("VID_PAGE2")
    blk = (S("VR_SPA") - 0xC000, S("VR_SCHED_LIMIT") - 0xC000)
    for p, skip in ((hot, ()), (p2, ()), (SCHED_PAGE, (blk,)), (SCHED_PAGE + 1, ())):
        d = diffs(page(mc, p), page(fresh, p), skip)
        if d:
            raise Fail(f"page {p} differs from a fresh raw open at {[hex(k) for k in d[:8]]}")
    h = page(mc, hot)
    dec = off("vid_decode_any.raw") + 1
    if h[off("vidSparse")] or h[dec:dec + 2] != vc.le(S("vid_raw_frame")) \
            or any(n == 0x52 for n, _ in mc.nrlog):
        raise Fail("the raw open after a sparse one left vidSparse, the decode or MMU2 changed")
    real, nsec, _snd, secs = sections(1)
    mc.sync()
    snap = (bytes(mc.phys), list(mc.mmu), dict(mc.nr))
    for kind, _count, area in secs[1:4]:
        restore(mc, snap)
        stop, tag, cnt = pump_case(mc, real, nsec, area, vc.PUMP_CELLS)
        if kind > 1:
            if stop is None or stop.a != S("VID_ERR_OP"):
                raise Fail(f"kind {kind}: {stop or 'returned'}, expected VID_ERR_OP")
        elif stop is not None or (tag, cnt) != (1, 0x5A):
            raise Fail(f"kind 1: {stop}, (vidRawTag, vidSpaSec) = {(tag, cnt)}")


# --------------------------------------------------------------------------- the frame routine

import copper_model as cm                                       # noqa: E402
import nxv2dec                                                  # noqa: E402
import nxv2sparse as sps                                        # noqa: E402

TICK = 1792                 # T per CTC 0 tick: a stereo pair or a mono byte (15625 Hz, 28 MHz)
T_DDX = {0x21: 14, 0x2A: 20, 0xE9: 8, 0x6F: 8, 0x7D: 8, 0xE5: 15, 0xE1: 14}
T_FDX = {0x21: 14, 0xE9: 8, 0xE5: 15, 0xE1: 14}
PAL_NRS = (0x40, 0x41, 0x43, 0x44)
NR_L2_BANK = 0x12
TICK_CVC, TICK_T = 248, 8   # the ULA field tick (frameCounter + 1): +3 50 Hz vc 1, hc 126
SPA_SCR3 = 103              # the third screen of a session machine (a full pool's pick)
SPA_LABELS = ("vid_spa_frame", "vid_spa_go", "spa_post", "spa_post.ready", "spa_post.w2",
              "spa_post.poll", "spa_post.due", "spa_post.dir", "spa_post.done", "spa_end",
              "vid_raw_rdv", "spa_cvc")


def tstep(mc):
    """vidraw_contract.tstep plus the IX and IY opcodes KQ runs."""
    m, pc = mc.mem, mc.cpu.pc
    op = m[pc]
    if op in (0xDD, 0xFD):
        t = (T_DDX if op == 0xDD else T_FDX).get(m[(pc + 1) & 0xFFFF])
        if t is None:
            raise Fail(f"tstep: {op:02X} {m[(pc + 1) & 0xFFFF]:02X} at ${pc:04X} has no T entry")
        mc.cpu.step()
        return t
    return vc.tstep(mc)


class ClockNr(dict):
    """Next registers with NR $1E/$1F the clocked machine's cvc."""

    def __init__(self, mc):
        super().__init__()
        self.mc = mc

    def get(self, n, default=0):
        if n in (0x1E, 0x1F):
            if n == 0x1F:
                self.mc.lsb_reads.append(self.mc.abs_t())
            v = self.mc.cvc()
            return v >> 8 if n == 0x1E else v & 0xFF
        return dict.get(self, n, default)


class SpaMachine(vc.LoopMachine):
    """LoopMachine with a clock: absolute T = phase + now; a raster of lines x line_t T (cvc
    and hc_ula, NR $1E/$1F read it); the copper model stepped with the clock (copper=False:
    absent); frameCounter + 1 at every cvc 248 + 8 T. Port $FE reads a key down while
    key(machine) is true. wlog: every next register write (reg, value, sound consumed,
    section, absolute T, "cpu" or "cu"); progs: (T, the RAM words to the first HALT) at
    each copper start; shots: (T, bank, that bank's surface) at each NR $12 write."""

    def __init__(self, syms):
        super().__init__(syms)
        self.key, self.consumed, self.section, self.wlog = None, 0, -1, []
        nr = ClockNr(self)
        nr.update(self.nr)
        self.nr = nr
        self.clock(311, 1824)

    def clock(self, lines, line_t, copper=True, phase=0):
        self.raster = cm.Raster(lines, line_t)
        self.field = lines * line_t
        self.cu = cm.Copper(enabled=copper)
        self.cu.ram[0] = cm.HALT
        self.phase, self.now = phase, 0
        t248 = TICK_CVC * line_t + TICK_T
        self.next_tick = phase + (t248 - phase) % self.field
        self.progs, self.shots, self.wlog, self.lsb_reads = [], [], [], []
        self.dma_reads = []

    def abs_t(self):
        return self.phase + self.now

    def cvc(self):
        return self.raster(self.abs_t())[0]

    def nextreg(self, n, v):
        t = self.abs_t()
        self.wlog.append((n, v, self.consumed, self.section, t, "cpu"))
        if self.cu.nr_write(n, v) and n == 0x62 and v >> 6 == 1:
            words = list(self.cu.ram[:8])
            self.progs.append((t, words[:words.index(cm.HALT) + 1] if cm.HALT in words
                               else words))
        super().nextreg(n, v)
        if n == NR_L2_BANK:
            self.shots.append((t, v, surface(self, v).copy()))

    def cu_write(self, n, v, t):
        dict.__setitem__(self.nr, n, v)
        self.wlog.append((n, v, self.consumed, self.section, t, "cu"))
        if n == NR_L2_BANK:
            self.shots.append((t, v, surface(self, v).copy()))

    def advance(self, dt):
        t0 = self.abs_t()
        t1 = t0 + dt
        self.cu.run(t0, t1, self.raster, self.cu_write)
        while self.next_tick < t1:
            fc = S("frameCounter")
            self.mem[fc] = (self.mem[fc] + 1) & 0xFF
            self.next_tick += self.field
        self.now += dt

    def port_in(self, port):
        if port & 0xFF == 0xFE:
            return 0xFE if self.key and self.key(self) else 0xFF
        if port & 0xFF == vc.DMA_PORT and self.dma is not None:
            self.dma_reads.append(self.abs_t())
        return super().port_in(port)

    def port_out(self, port, v):
        if port & 0xFF == vc.DMA_PORT and self.dma is not None:
            self.dma.write(v)                   # $87 (vidDmaGo at the field tick) arms
            if v in (0x87, 0x83, 0xC3):
                self.armed = v == 0x87
            return
        super().port_out(port, v)


def spa_addr(name):
    return S("SPA_PAGE") * SLOT + S(name) - 0xC000


def spa_poke(mc, name, data):
    mc.load_phys(spa_addr(name), bytes([data]) if isinstance(data, int) else bytes(data))


def form_of(ch):
    return "stereo" if ch == 2 else "mono"


def snd_path(ch, dma=False):
    """vidSndPath of a raw session: 0 stereo, 1 CTC mono, 2 DMA mono."""
    return 0 if ch == 2 else 2 if dma else 1


DMA_BYTE_T = 1800           # T a DMA mono byte at TC 112: 32 ((TC + 1) >> 1) + 8 (want_early)


def spa_init(mc, h, ch, lines=311, line_t=1824, copper=True, phase=0, dma=False):
    """The clock and the SPA_PAGE cells and hardware as vid_spa_hw_on leaves a session of an
    h-row picture, ch channels (mono from CTC 0, or the zxnDMA when dma): spaScr (BACK_BANK,
    SPA_SCR3, FRONT_BANK),
    the window and spaEarly by the player's rule, spaFirst 1, the rest and the DEBUG counters
    0; the copper stopped with a HALT at 0, NR $7F 0, NR $64 0, NR $12 the front bank; the
    third screen zero."""
    mc.clock(lines, line_t, copper, phase)
    w = sw.Window(h, sw.Raster(lines, line_t, TICK_CVC, TICK_T, 700))
    cells = bytes([BACK_BANK, SPA_SCR3, vc.FRONT_BANK, 0, 0, 0, 1, 0])
    for v in (want_early(lines, h, snd_path(ch, dma)), w.bot_c, w.top_c, w.topm, lines):
        cells += vc.le(v)
    dbg_n = S("spaCellsLen") - len(cells)
    if dbg_n not in (0, 12):
        raise Fail(f"spaCellsLen {S('spaCellsLen')}: the cell layout moved")
    spa_poke(mc, "spaCells", cells + bytes(dbg_n))
    for n in ("spaPh", "spaDue"):
        if n in SYMS:
            spa_poke(mc, n, bytes(2))
    spa_poke(mc, "spaWLen", vc.le(w.length - 1))    # as the first section leaves it
    for reg, v in ((0x7F, 0), (0x64, 0), (0x62, 0), (NR_L2_BANK, vc.FRONT_BANK)):
        dict.__setitem__(mc.nr, reg, v)
    mc.load_phys(SPA_SCR3 * 0x4000, bytes(0x14000))
    for n, v in (("vidSvSpa", 1), ("vidSvNr64", 0x22), ("vidSvNr7F", 0x5A)):
        p3_poke(mc, n, v)
    return w


def spa_clip(w, h, ch, kinds, seed=1):
    """A sparse clip of the kinds (header and sections, as nxv2_selftest builds one) on three
    screens: kinds 1 and 0 random full pictures (kind 1 with a palette sector), kind 2 a change
    of the screen that showed the picture three back, kind 3 none; each section's sound
    distinct. -> (bytes, padded)."""
    rng = np.random.default_rng(seed)
    _r, _n, real, padded = nxv2enc.audio_layout(25, ch, raw=True)
    ring = [np.zeros((320, 256), np.uint8) for _ in range(3)]
    secs, pics = [], 0
    for k in kinds:
        if k == 3:
            secs.append((k, b"", None))
            continue
        hidden = ring[pics % 3]
        if k in (0, 1):
            pic = rng.integers(0, 256, (w, h), dtype=np.uint8)
            pal = bytes(rng.integers(0, 256, 512, dtype=np.uint8)) if k == 1 else None
            secs.append((k, pic.tobytes(), pal))
            new = sps.to_memory(pic, w, h, base=hidden)
        else:
            area = np.array(sps.from_memory(hidden, w, h)).reshape(w, h).copy()
            x, y = int(rng.integers(0, w - 40)), int(rng.integers(0, h - 24))
            area[x:x + 40, y:y + 24] ^= 0x5A
            area[int(rng.integers(0, w)), :] ^= 0x33
            area[::7, int(rng.integers(0, h))] = 7
            new = sps.to_memory(area, w, h, base=hidden)
            secs.append((k, sps.picture_bytes(sps.plan_picture(hidden, new)), None))
        ring[pics % 3] = new
        pics += 1
    cap = nxv2enc.raw_layout(w, h, 320)["cap_blocks"]
    hdr = nxv2enc.pack_header(width=320, height=h, fps=25, channels=ch, arate=15625,
                              frame_count=len(kinds) - 1, audio_bytes_per_frame=real,
                              ring_start_margin_blocks=cap, per_frame_cap_blocks=cap,
                              raw_width=w, flags=0x13, sparse=True)
    body = b"".join(nxv2enc.emit_sparse_section(
        bytes((i * 37 + j * 11 + 1) & 0x7F for j in range(real)), padded, k, p, pal)
        for i, (k, p, pal) in enumerate(secs))
    return hdr + body, padded


def ref_pictures(buf, passes=1):
    """The pictures nxv2dec (three screens) shows, in order, in memory form, passes times."""
    hdr = nxv2enc.unpack_header(buf)
    w, h = hdr["raw_width"], hdr["height"] or 256
    got = [sps.to_memory(surf.reshape(w, h), w, h)
           for _pal, surf, swd, _s, _u in nxv2dec._iter_sparse_frames(buf, hdr, screens=3) if swd]
    return got * passes


def surface(mc, bank):
    mc.sync()
    return np.frombuffer(bytes(mc.phys[bank * 0x4000:bank * 0x4000 + 0x14000]),
                         np.uint8).reshape(320, 256)


ARM = "vid_key_any.arm"


def set_arm(mc, v):
    """The stop key's arm byte (MMU7 VID_PAGE): 0 as every clip start leaves it, $FF armed.
    No-op on an image without it."""
    if ARM in SYMS:
        mc.poke(ARM, v)


def spa_session(buf, w, h, ch, loop=False, passes=1, lines=311, line_t=1824, copper=True,
                phase=None, dma=False):
    """A SpaMachine after the sparse open of buf's header (stage: the parse, the schedule, the
    raw and sparse staging), the session cells as the orchestrator, l2setup and vid_spa_hw_on
    leave them (spa_init: the clock at phase, default a field position from the clip), the
    three surfaces zero, the card serving the sections (loop: then a header block and the
    sections, passes more times). Mono from CTC 0's handler (HL' the pointer), or with dma from
    the zxnDMA (vid_raw_rdv on vid_dma_rd_hl, the model programmed as l2setup leaves it, $87 at
    the field tick arms it). MMU7 VID_PAGE, MMU6 page 12. -> (mc, card, info)."""
    mc = machine(SpaMachine)
    dma = bool(dma and ch == 1)

    def tweak(m):
        m.map(7, S("VID_PAGE"))
        m.poke("vidMonoDma", int(dma))
        m.map(7, S("VID_PAGE2"))
    if stage(mc, buf[:512], w, h, tweak=tweak) is not None:
        raise Fail(f"{w}x{h}: the sparse open failed")
    mapnr(mc, 6, 12)
    mapnr(mc, 7, S("VID_PAGE"))
    if dma:
        if mc.peek("vid_raw_rdv", 3) != 0xC3 | S("vid_dma_rd_hl") << 8:
            raise Fail("DMA mono open: vid_raw_rdv is not jp vid_dma_rd_hl")
        mc.dma = vc.dma_program(vc.Dma())
    hdr = nxv2enc.unpack_header(buf)
    nsec = hdr["frame_count"] + 1
    if mc.peek("vidFrames", 2) != nsec:
        raise Fail(f"vidFrames {mc.peek('vidFrames', 2)} after the open, expected {nsec}")
    sectors = blocks(buf[512:])
    one = len(sectors)
    if loop:
        for _ in range(passes):
            sectors += [buf[:512]] + blocks(buf[512:])
    real = hdr["audio_bytes_per_frame"]
    padded = nxv2enc.audio_pad_bytes(real, raw=True)
    sec = -(-w * h // 512)
    for name, v in (("l2BackBank", BACK_BANK), ("l2FrontBank", vc.FRONT_BANK),
                    ("vidStreaming", 0), ("vidDsCrcDue", 0), ("vidDsFrmBlk", 0),
                    ("vidDsBound", sec + 1 + padded // 512 + 1), ("vidApadBlk", padded // 512),
                    ("vidLoopMode", int(loop)), ("vidStrmEntryCnt", 1), ("vidStrmEntryIdx", 1),
                    ("vidWinOpenH", 1), ("vidPalCtrl", S("PAL_L2_FIRST")), ("vidPalPending", 0),
                    ("vidInSpan", 0), ("vidCtcTc", 112)):
        mc.poke(name, v)
    for name, v in (("vidAudFeedRem", 0), ("vidDsAudBlkRem", 0), ("vidStrmRunBlkH", one),
                    ("vidFramesLeft", nsec)):
        mc.poke16(name, v)
    mc.poke("vidStrmRemainBlk", one.to_bytes(3, "little"))
    for n in ("vidRlDiv", "vidRlSpinDiv"):
        if n in SYMS:
            mc.poke(n, 250)
    set_arm(mc, 0)                              # as vid_run_l2setup_body leaves it
    base, ring = S("vidAudBuf"), S("NXV_AUD_RING")
    mc.mem[base:base + ring] = bytes([0xEE]) * ring
    for bank in (BACK_BANK, vc.FRONT_BANK):
        mc.load_phys(bank * 0x4000, bytes(0x14000))
    if phase is None:
        phase = (len(buf) * 7919) % (lines * line_t)
    win = spa_init(mc, h, ch, lines, line_t, copper, phase, dma)
    spa_poke(mc, "spaWLen", bytes([0xEE, 0xEE]))       # the first section computes it
    card = Card(sectors, waits=1)
    mc.set_card(card)
    return mc, card, {"real": real, "nsec": nsec, "one": one, "w": w, "h": h, "ch": ch,
                      "win": win, "lines": lines, "line_t": line_t,
                      "early": want_early(lines, h, snd_path(ch, dma)), "dma": dma,
                      "tpb": DMA_BYTE_T if dma else TICK / ch}


def spa_run(mc, card, info, stop_loops, delays=None, budget=60_000_000, teardown=False,
            extra=None):
    """vid_run from ld (vidDecSp),sp before .ixp1 (the preload, the CTC arm at the field tick)
    through the frame loop until its stop_loops-th return to .frameloop, vid_run.restore or an
    abort, on the clock (the copper and frameCounter stepped). CTC 0's raw handler is
    modelled: HL' += 2 (stereo) or 1 per 1792 T while interrupts are on (a DMA mono session:
    the model's port A address + 1 per DMA_BYTE_T, interrupts or not), counting an under-run
    when it reads a byte the pump has not written. delays: {section: T} spent once,
    interrupts on, at that section's paint entry. teardown: from vid_run.restore on into the
    restore body (vid_win_close_h and the DEBUG vid_play_close skipped, the frees trapped) to
    its hop back. Records label arrivals (extra: more, {address: (name, MMU6 page or None)}),
    spa_post's due point and ready time, interrupt-off spans in SPA_PAGE code. -> dict."""
    cpu = mc.cpu
    start = S("vid_run.ixp1") - 4
    cpu.sp = STACK
    cpu.push(RET)
    cpu.pc, cpu.iff = start, 1
    base, ring = S("vidAudBuf"), S("NXV_AUD_RING")
    bpt = 2 if info["ch"] == 2 else 1
    dma = info.get("dma", False)
    tick = DMA_BYTE_T if dma else TICK
    delays = dict(delays or {})
    loop = S("vid_run.frameloop")
    paint = {S("vid_spa_kqn"), S("vid_raw_frame")}
    stops = {S("vid_dec_abort"): "vid_dec_abort", S("vid_dec_abort_pos"): "vid_dec_abort_pos",
             S("vid_run.restore"): "vid_run.restore"}
    rl = S("vid_rl_poll") if "vid_rl_poll" in SYMS else None
    rewind = S("vid_loop_rewind")
    labels = {}
    for n in SPA_LABELS:
        labels[S(n)] = (n, None if S(n) >= 0xE000 else
                        SCHED_PAGE if n == "vid_spa_go" else S("SPA_PAGE"))
    labels.update(extra or {})
    paint = {a:(None if a >= 0xE000 else SCHED_PAGE) for a in paint}
    post, ready = S("spa_post"), S("spa_post.ready")
    spa_pg = S("SPA_PAGE")
    skip = {S(n) for n in ("vid_win_close_h", "vid_play_close") if n in SYMS}
    frees = {S(n) for n in ("vid_snap_restore_body", "vid_ring_free", "vid_aud_bank_free",
                            "vid_snap_free", "vid_stream_close")}
    r = {"snaps": [], "events": [], "urun": 0, "why": None, "marks": [], "posts": [],
         "ticks": [], "di": [], "arm": None, "restore_t": None}
    acc, loops, written, last_wr, consumed = 0, 0, 0, base, 0
    di_at, wait_left = None, 0
    while True:
        pc = cpu.pc
        if teardown and r["restore_t"] is not None:
            if pc == S("vid_hop1"):
                r["why"] = r["why"] or ("hop", 0)
                break
            if pc in skip or pc in frees:
                cpu.pc = cpu.pop()
                continue
        elif pc in stops:
            r["why"] = (stops[pc], cpu.a)
            if pc == S("vid_run.restore"):
                r["restore_t"] = mc.abs_t()
                if teardown:
                    mc.map(7, S("VID_PAGE2"))
                    mc.poke16("vidSvCtcStub", S("ctc_isr"))
                    mc.poke("vidSvMmu2", mc.mmu[2])
                    mc.poke("vidSvMmu3", mc.mmu[3])
                    mc.map(7, S("VID_PAGE"))
                    continue
            break
        if pc == rl:
            cpu.pc = cpu.pop()
            continue
        if pc == rewind:                        # the direct rewind, modelled (see case_loop)
            card.pos += 2 + 1 + 1 + 512             # CRC, wait, token, the header block
            mc.poke("vidDsCrcDue", 1)
            mc.poke16("vidStrmRunBlkH", info["one"])
            mc.poke("vidStrmRemainBlk", info["one"].to_bytes(3, "little"))
            mc.poke("vidDsFrmBlk", mc.peek("vidDsFrmBlk") + 1)
            mc.poke("vidInSpan", 0)
            r["events"].append(("rewind", mc.section, mc.abs_t(), consumed))
            r.setdefault("rewind_cells", []).append(
                tuple(spa_peek(mc, n) for n in ("spaIdx", "spaPend", "spaPendPal")))
            cpu.pc = cpu.pop()
            continue
        if pc == loop:
            if loops >= stop_loops:
                break
            mc.section = loops
            loops += 1
        lab = labels.get(pc)
        if lab and (lab[1] is None or mc.mmu[6] == lab[1]):
            name = lab[0]
            r["marks"].append((name, mc.section, mc.abs_t(), consumed))
            if name == "vid_spa_frame":
                r["events"].append(("start", mc.section, mc.abs_t(), consumed))
            elif name == "spa_post":
                r["events"].append(("end", mc.section, mc.abs_t(), consumed))
                if mc.peek("vidRawTag") < 3:
                    rem = mc.peek("vidPaceRem", 2)
                    rem -= (rem & 0x8000) << 1
                    ptr = mc.dma.addr if dma else vc.alt_hl(cpu)
                    played = (ptr - mc.peek("vidAudRdPrev", 2)) & (ring - 1)
                    r["posts"].append({"section": mc.section, "t": mc.abs_t(),
                                       "due": consumed + rem - played, "at": consumed})
            elif name == "spa_post.ready" and r["posts"]:
                r["posts"][-1]["ready"] = mc.abs_t()
        if pc in paint and (paint[pc] is None or mc.mmu[6] == paint[pc]) \
                and mc.section in delays:
            wait_left = delays.pop(mc.section)
            r["events"].append(("delay", mc.section, mc.abs_t(), consumed))
        iff = cpu.iff
        at6 = mc.mmu[6] == spa_pg and 0xC000 <= pc < 0xE000
        if wait_left:                           # a delay: the clock runs, no instruction
            t = min(wait_left, 448)
            wait_left -= t
        else:
            t = tstep(mc)
        mc.advance(t)
        if iff and not cpu.iff:
            di_at = (mc.abs_t() - t, at6)
        elif not iff and cpu.iff and di_at is not None:
            r["di"].append((mc.abs_t() - di_at[0], di_at[1]))
            di_at = None
        if mc.armed:
            if r["arm"] is None:
                r["arm"] = mc.abs_t()
            acc += t
            while acc >= tick and (dma or cpu.iff):
                acc -= tick
                wr = mc.peek("vidAudWr", 2)
                written += (wr - last_wr) % ring
                last_wr = wr
                if consumed + bpt > written:
                    r["urun"] += 1
                if dma:                         # a byte to the DAC, interrupts or not
                    mc.dma.advance()
                else:
                    hl = vc.alt_hl(cpu) + bpt
                    vc.set_alt_hl(cpu, base if hl >= base + ring else hl)
                consumed += bpt
                mc.consumed = consumed
                r["ticks"].append((consumed, mc.abs_t() - acc))
        budget -= 1
        if budget <= 0:
            r["why"] = ("budget", 0)
            break
    r["consumed"] = consumed
    r["a"] = info["real"]
    return r


def by_section(r, kind):
    """{section: consumed} at the first event of the kind in each section."""
    out = {}
    for k, s, _now, c in r["events"]:
        if k == kind and s not in out:
            out[s] = c
    return out


def dbg(mc, name, n=2):
    if name not in SYMS:
        return None
    if SYMS[name][0] == S("SPA_PAGE"):
        return spa_peek(mc, name, n)
    return mc.peek(name, n)


# ----- the switch log and its invariants

def l2_switches(mc):
    """NR $12 changes in time order: [(T, bank, source, consumed)], a write of the value it
    already holds (the step 4 race) dropped."""
    out, cur = [], vc.FRONT_BANK
    for n, v, c, _s, t, src in sorted(mc.wlog, key=lambda x: x[4]):
        if n == NR_L2_BANK and v != cur:
            out.append((t, v, src, c))
            cur = v
    return out


def in_rows(t, h, raster):
    """True when absolute T t falls while a picture row y1..y2 is drawn: row r from hc_ula 436
    of cvc r - 33 to hc_ula 299 of cvc r - 32."""
    y1, y2 = sw.picture_rows(h)
    lt, f = raster.line_t, raster.lines * raster.line_t
    start = ((y1 - 33) % raster.lines) * lt + 436 * 4
    end = ((y2 - 32) % raster.lines) * lt + 300 * 4
    return (t - start) % f < (end - start) % f


def check_switches(mc, r, info, want, what, pending_ok=False):
    """The switch invariants of a run: every NR $12 change and every NR $43 change of the shown
    palette (bit 2) outside the picture rows; such an NR $43 change immediately before an NR $12
    change by the same writer; a top_c line start between any two switches; at each switch the
    bank switched to holds the next reference picture and differs from the bank shown; no
    MMU2 write of a paint maps a page of the shown bank or of a pending copper switch's bank;
    no interrupt-off span in SPA_PAGE code over 400 T. -> the switches."""
    h, ras, win = info["h"], mc.raster, info["win"]
    sws = l2_switches(mc)
    log = sorted(mc.wlog, key=lambda x: x[4])
    for t, v, src, _c in sws:
        if in_rows(t, h, ras):
            raise Fail(f"{what}: NR $12 = {v} by the {src} at cvc {ras(t)[0]} hc {ras(t)[1]}, "
                       f"inside the picture rows")
    cur43 = None
    for i, (n, v, _c, _s, t, src) in enumerate(log):
        if n != 0x43:
            continue
        if cur43 is not None and (v ^ cur43) & 4:
            if in_rows(t, h, ras):
                raise Fail(f"{what}: NR $43 = ${v:02X} by the {src} at cvc {ras(t)[0]}, inside "
                           f"the picture rows")
            nxt = [x for x in log[i + 1:] if x[5] == src and x[0] != 0x52]
            if not nxt or nxt[0][0] != NR_L2_BANK or nxt[0][4] - t > 200:
                raise Fail(f"{what}: NR $43 = ${v:02X} by the {src} not followed by its NR $12 "
                           f"({nxt[:1]})")
        cur43 = v
    for (ta, va, *_), (tb, vb, *_) in zip(sws, sws[1:]):
        if ras.next_at(ta + 1, win.top_c, 0) > tb:
            raise Fail(f"{what}: switches to {va} and {vb} in one window (cvc {ras(ta)[0]}, "
                       f"{ras(tb)[0]})")
    shots = {}
    for t, v, s in mc.shots:
        shots.setdefault((t, v), s)
    shown = vc.FRONT_BANK
    for k, (t, v, src, _c) in enumerate(sws):
        if k >= len(want):
            raise Fail(f"{what}: switch {k} to {v}, but the reference shows {len(want)} pictures")
        if v == shown or not np.array_equal(shots[(t, v)], want[k]):
            raise Fail(f"{what}: switch {k} (bank {v}, the {src}): the bank does not hold "
                       f"picture {k}")
        shown = v
    if len(sws) != len(want) and not pending_ok:
        raise Fail(f"{what}: {len(sws)} switches, the reference shows {len(want)} pictures")
    # paint MMU2 writes against the shown and the pending bank
    ev = sorted((e for e in r["marks"] if e[0] in ("vid_spa_go", "spa_post")), key=lambda e: e[2])
    spans = [(a[2], b[2]) for a, b in zip(ev, ev[1:]) if a[0] == "vid_spa_go"
             and b[0] == "spa_post"]
    progs = mc.progs
    for n, v, _c, _s, t, _src in log:
        if n != 0x52 or not any(a <= t <= b for a, b in spans):
            continue
        bank = v // 2
        vis = vc.FRONT_BANK
        for tt, vv, *_ in sws:
            if tt <= t:
                vis = vv
        pend = None
        for tp, words in progs:
            if tp <= t:
                b12 = [w & 0xFF for w in words if w >> 8 == NR_L2_BANK]
                pend = b12[0] if b12 and not any(tp < tt <= t and vv == b12[0]
                                                 for tt, vv, *_ in sws) else None
        if bank == vis or bank == pend:
            raise Fail(f"{what}: a paint mapped page {v} (bank {bank}) while bank {vis} was "
                       f"shown and {pend} pending")
    long_di = [d for d, at6 in r["di"] if at6 and d > 400]
    if long_di:
        raise Fail(f"{what}: interrupts off {max(long_di)} T in SPA_PAGE code")
    return sws


def switch_bytes(sws):
    return [c for _t, _v, _s, c in sws]


def check_timing(mc, r, info, kinds, what, field_slack=2):
    """Per picture (section g): its paint starts once (g - 1) periods have played; its switch
    lands no earlier than D - E (D = g periods) and no later than the later of D and its
    paint's end plus field_slack fields."""
    a, bpt = info["real"], 2 if info["ch"] == 2 else 1
    fb = mc.field // (TICK // bpt)
    starts, ends = by_section(r, "start"), by_section(r, "end")
    sws = switch_bytes(l2_switches(mc))
    pics = [g for g in range(len(r["snaps"]) + 99) if g in ends and kinds[g % len(kinds)] != 3]
    for k, g in enumerate(pics):
        if g and starts[g] < (g - 1) * a:
            raise Fail(f"{what}: section {g} painted from {starts[g]} bytes, before {(g - 1) * a}")
        if k >= len(sws):
            break
        if not g * a - info["early"] - 2 <= sws[k] <= max(g * a, ends[g]) + field_slack * fb:
            raise Fail(f"{what}: section {g} switched at {sws[k]} bytes; D {g * a}, E "
                       f"{info['early']}, paint ended {ends[g]}")
    return starts, ends, pics


def check_counts(mc, r, kinds, n, what, slip=0):
    """DEBUG: SPA= pictures, kind 3 sections, SLIP= and URUN= against the run, and the switch
    counters against the switches (direct + copper = pictures)."""
    if "vidSpaPic" not in SYMS:
        return
    ks = [kinds[g % len(kinds)] for g in range(n)]
    pics = sum(1 for k in ks if k != 3)
    got = (dbg(mc, "vidSpaPic"), dbg(mc, "vidSpaNone"), dbg(mc, "vidSpaSlip", 1),
           dbg(mc, "vidUrunCnt"))
    if got[:3] != (pics, ks.count(3), slip) or (not slip and got[3]):
        raise Fail(f"{what}: SPA pictures/none/SLIP/URUN {got}, expected {pics}/{ks.count(3)}/"
                   f"{slip}/0")
    sw_n = dbg(mc, "spaSwDir") + dbg(mc, "spaSwCop") + dbg(mc, "spaSwNext")
    if sw_n != pics:
        raise Fail(f"{what}: switch counters {sw_n}, pictures {pics}")


def run_clip(kinds, w=320, h=256, ch=2, seed=1, delays=None, what="clip", loop=False,
             passes=1, stop_loops=999, urun_ok=False, extra=None, **kw):
    """A clip of the kinds through vid_run to its drain's end (or stop_loops), every switch
    invariant checked; extra: spa_run's, or a function of the machine giving it.
    -> (mc, card, info, r, buf, switches)."""
    buf, _ = spa_clip(w, h, ch, kinds, seed=seed)
    mc, card, info = spa_session(buf, w, h, ch, loop=loop, passes=passes, **kw)
    r = spa_run(mc, card, info, stop_loops=stop_loops, delays=delays,
                extra=extra(mc) if callable(extra) else extra)
    if not loop and (r["why"] is None or r["why"][0] != "vid_run.restore"):
        raise Fail(f"{what}: ended with {r['why']}")
    if not loop and card.pos != len(card.stream):
        raise Fail(f"{what}: card at {card.pos} of {len(card.stream)}")
    if r["urun"] and not urun_ok:
        raise Fail(f"{what}: {r['urun']} under-run ticks")
    sws = check_switches(mc, r, info, ref_pictures(buf, passes + 1 if loop else 1), what,
                         pending_ok=loop)
    return mc, card, info, r, buf, sws


KINDS6 = (3, 1, 0, 2, 3, 2)


def case_frame_kinds():
    """Kinds 3, 1, 0, 2, 3, 2 at 320x256 stereo and 280x224 mono (letterboxed) through the
    emitted vid_run on the clock: every switch outside the picture rows, one a window, showing
    nxv2dec's next picture (three screens) from a bank neither shown nor painted; no palette
    write but at kind 1; paint and switch times against the due points; no under-run; the
    play-once drain waits out the last section's own sound; DEBUG: the counters."""
    for w, h, ch in ((320, 256, 2), (280, 224, 1)):
        what = f"{w}x{h} {form_of(ch)}"
        mc, card, info, r, buf, sws = run_clip(KINDS6, w, h, ch, seed=w + h, what=what)
        check_timing(mc, r, info, KINDS6, what)
        n = info["nsec"]
        if not n * info["real"] <= r["consumed"] <= n * info["real"] + 8:
            raise Fail(f"{what}: the drain ended at {r['consumed']} bytes, the last section's "
                       f"sound ends at {n * info['real']}")
        pal = [x for x in mc.wlog if x[0] in PAL_NRS]
        if any(KINDS6[x[3]] != 1 for x in pal if x[3] >= 0 and x[5] == "cpu"
               and x[0] != 0x43):
            raise Fail(f"{what}: palette data written outside a kind 1 section")
        check_counts(mc, r, KINDS6, n, what)
        if spa_peek(mc, "spaWLen", 2) != info["win"].length - 1:
            raise Fail(f"{what}: spaWLen {spa_peek(mc, 'spaWLen', 2)}")


def case_frame_heavy():
    """Kinds 3, 1, 0, 2, 2, 2, 2 at 320x256 stereo, section 3's paint 1.3 periods: it is late,
    its switch is deferred to the copper (or a window it ends in) and section 4's paint starts
    before that switch; no under-run. Then a paint of 2.3 periods (section 2 of kinds 3, 1, 2,
    2, 2, 2): the pacing drops the deficit; every picture right; the ring ran dry (the model
    and DEBUG URUN= see it) and DEBUG SLIP= 1."""
    kinds = (3, 1, 0, 2, 2, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    mc, card, info, r, buf, sws = run_clip(kinds, seed=9, what="heavy",
                                           delays={3: (13 * real // 20 + 1) * TICK})
    starts, ends, pics = check_timing(mc, r, info, kinds, "heavy")
    k3 = pics.index(3)
    if ends[3] - starts[3] < 1.3 * real or sws[k3][3] < ends[3]:
        raise Fail(f"heavy: section 3 painted {starts[3]}..{ends[3]}, switched {sws[k3]}")
    if starts[4] > sws[k3][3] and sws[k3][2] == "cu":
        raise Fail(f"heavy: section 4 started {starts[4]} after section 3's copper switch")
    check_counts(mc, r, kinds, info["nsec"], "heavy")
    kinds = (3, 1, 2, 2, 2, 2)
    buf, _ = spa_clip(320, 256, 2, kinds, seed=11)
    mc, card, info = spa_session(buf, 320, 256, 2)
    r = spa_run(mc, card, info, stop_loops=999, delays={2: (23 * real // 20 + 1) * TICK})
    if r["why"] is None or r["why"][0] != "vid_run.restore" or card.pos != len(card.stream):
        raise Fail(f"slip: ended with {r['why']}, card at {card.pos} of {len(card.stream)}")
    check_switches(mc, r, info, ref_pictures(buf), "slip")
    if "vidSpaSlip" in SYMS and (dbg(mc, "vidSpaSlip", 1) != 1 or not dbg(mc, "vidUrunCnt")):
        raise Fail(f"slip: SLIP= {dbg(mc, 'vidSpaSlip', 1)}, URUN= {dbg(mc, 'vidUrunCnt')}, "
                   f"expected 1 and the under-run counted")
    if not r["urun"]:
        raise Fail("slip: the model saw no under-run past the one-period margin")


def case_frame_slip_sat():
    """DEBUG: case_frame_heavy's 2.3 period paint with SLIP= preset to $FF after the open: the
    drop leaves it $FF (saturates, no wrap to 0)."""
    if "vidSpaSlip" not in SYMS:
        raise Skip("Release build: no SLIP= counter")
    kinds = (3, 1, 2, 2, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    buf, _ = spa_clip(320, 256, 2, kinds, seed=11)
    mc, card, info = spa_session(buf, 320, 256, 2)
    mc.poke("vidSpaSlip", 0xFF)
    r = spa_run(mc, card, info, stop_loops=999, delays={2: (23 * real // 20 + 1) * TICK})
    if r["why"] is None or r["why"][0] != "vid_run.restore":
        raise Fail(f"slip sat: ended with {r['why']}")
    if dbg(mc, "vidSpaSlip", 1) != 0xFF:
        raise Fail(f"slip sat: SLIP= {dbg(mc, 'vidSpaSlip', 1):02X} from $FF, expected FF")


def case_frame_none():
    """Kinds 3, 1, 3, 3, 3, 0 at 320x256 stereo: the three kind 3 sections write no NR $12 of
    their own and no palette register; the sound runs on (no under-run) and section 5 switches
    by its due point; DEBUG: 4 kind 3 sections."""
    kinds = (3, 1, 3, 3, 3, 0)
    mc, card, info, r, buf, sws = run_clip(kinds, seed=3, what="no picture")
    check_timing(mc, r, info, kinds, "no picture")
    if len(sws) != 2:
        raise Fail(f"no picture: {len(sws)} switches")
    for g in (2, 3, 4):
        bad = [x for x in mc.wlog if x[3] == g and x[5] == "cpu" and x[0] in PAL_NRS]
        if bad:
            raise Fail(f"no picture: section {g} wrote palette registers {bad[:3]}")
    check_counts(mc, r, kinds, info["nsec"], "no picture")


def spa_staged():
    """A SpaMachine after a 320x256 stereo sparse open (flags $73), from a snapshot, MMU6
    page 12 and MMU7 VID_PAGE."""
    key = ("spa", 0x73, 2)
    if key not in _STAGED:
        mc = machine(SpaMachine)
        if stage(mc, header(0x73, 2), 320, 256) is not None:
            raise Fail("the 320x256 sparse open failed")
        mapnr(mc, 6, 12)
        mapnr(mc, 7, S("VID_PAGE"))
        mc.sync()
        _STAGED[key] = (mc, (bytes(mc.phys), list(mc.mmu), dict(mc.nr)))
    mc, snap = _STAGED[key]
    restore(mc, snap)
    mc.wlog, mc.key = [], None
    return mc


def crun(mc, name, traps, budget=6_000_000):
    """name from its entry with the clock running (RawMachine.run's contract)."""
    cpu = mc.cpu
    cpu.sp = STACK
    cpu.push(RET)
    cpu.pc = S(name)
    while cpu.pc != RET:
        t = traps.get(cpu.pc)
        if t is not None:
            t(cpu)
            continue
        budget -= 1
        if budget <= 0:
            raise Fail(f"{name} did not return")
        mc.advance(tstep(mc))
    mc.sync()
    return cpu


def unit_frame(kind, count, data, rem=-1, prev=None, run=1000, remain=0x12345, rd=None,
               key=None, first=0, left=5, loop=0, walk=None, rdprev=0, arm=None, line=100,
               pend=0, nocop=0, h=256):
    """vid_spa_frame alone on a staged 320x256 stereo session, on the clock from cvc line:
    vidSpaSec / vidRawTag the count and kind, a CRC pending, the card serving data, the paint
    screen (BACK_BANK) prev, the play pointer at vidAudBuf with vidAudRdPrev + rdprev and
    vidPaceRem rem; first: spaFirst; rd(i, mc): positions vid_raw_rdv returns in turn (it is
    trapped); key(mc): a key down; walk: HL vid_run_walk_h returns (trapped); arm: the stop
    key's arm byte if given; pend: spaPend. -> (mc, card, A or Stop, rd calls)."""
    mc = spa_staged()
    spa_init(mc, h, 2, phase=line * 1824)
    if arm is not None:
        set_arm(mc, arm)
    base = S("vidAudBuf")
    for name, v in (("vidSpaSec", count), ("vidRawTag", kind), ("l2BackBank", BACK_BANK),
                    ("l2FrontBank", vc.FRONT_BANK), ("vidDsCrcDue", 1),
                    ("vidPalCtrl", S("PAL_L2_FIRST")), ("vidPalPending", 0),
                    ("vidLoopMode", loop)):
        mc.poke(name, v)
    for name, v in (("vidStrmRunBlkH", run), ("vidPaceRem", rem & 0xFFFF),
                    ("vidAudRdPrev", base + rdprev), ("vidFramesLeft", left)):
        mc.poke16(name, v)
    mc.poke("vidStrmRemainBlk", remain.to_bytes(3, "little"))
    spa_poke(mc, "spaFirst", first)
    spa_poke(mc, "spaPend", pend)
    spa_poke(mc, "spaNoCop", nocop)
    mc.load_phys(BACK_BANK * 0x4000, np.ascontiguousarray(
        prev if prev is not None else np.zeros((320, 256), np.uint8)).tobytes())
    mc.load_phys(vc.FRONT_BANK * 0x4000, bytes(0x14000))
    vc.set_alt_hl(mc.cpu, base)
    card = Card(blocks(data), waits=1, crc_first=True) if data else Card([], crc_first=True)
    mc.set_card(card)
    mc.key = key
    calls = [0]
    traps = dict(aborts())
    if "vid_rl_poll" in SYMS:
        traps[S("vid_rl_poll")] = vc.ret_trap(lambda c: None)
    if rd is not None:
        def rdv(cpu):
            cpu.hl = rd(calls[0], mc)
            calls[0] += 1
            cpu.pc = cpu.pop()
        traps[S("vid_raw_rdv")] = rdv
    walks = []
    if walk is not None:
        def wk(cpu):
            walks.append(cpu.hl)
            cpu.hl, cpu.fc = walk, 0
            cpu.pc = cpu.pop()
        traps[S("vid_run_walk_h")] = wk
    mc.sync()
    mc.before = bytes(mc.phys)
    mc.walks = walks
    mc.cpu.iff = 1
    try:
        cpu = crun(mc, "vid_spa_frame", traps)
        out = cpu.a
    except Stop as e:
        out = e
    mc.sync()
    return mc, card, out, calls[0]


def frame_allow(extra=()):
    """Writes vid_spa_frame may make: the back surface, page A's block and VR_SCRATCH, the hot
    cells a frame owns, the DEBUG counters, l2BackBank and l2FrontBank, the SPA_PAGE cells,
    the stack."""
    blk, lim = S("VR_SPA") - 0xC000, S("VR_SCHED_LIMIT") - 0xC000
    scr = S("VR_SCRATCH") - 0xC000
    hot = set(hot_cells())
    for name, n in (("vidPaceRem", 2), ("vidSpaPic", 2), ("vidSpaLate", 2), ("vidSpaNone", 2),
                    ("vidSpaSlip", 1), ("vidPalCtrl", 1), ("vidPalPending", 1),
                    ("vidDsFrmBlk", 1)) + tuple(extra):
        if name in SYMS:
            hot |= {off(name) + k for k in range(n)}
    l2 = {S(n) for n in ("l2BackBank", "l2FrontBank", "frameCounter")}     # and the clock
    cells = (S("spaCells") - 0xC000, S("spa_pre") - 0xC000)
    a = {SCHED_PAGE: lambda k: blk <= k < lim or scr <= k < scr + 512,
         5: lambda k: (STACK - 0x100) - 0xA000 <= k < STACK - 0xA000 or k + 0xA000 in l2,
         4: lambda k: k + 0x8000 in l2,
         S("SPA_PAGE"): lambda k: cells[0] <= k < cells[1],
         S("VID_PAGE"): lambda k: k in hot}
    for p in range(BACK_BANK * 2, BACK_BANK * 2 + 10):
        a[p] = True
    return a


def light_picture(seed=5):
    """(prev, picture bytes, the surface after, sectors) for a small kind 2 change."""
    rng = np.random.default_rng(seed)
    prev = rng.integers(0, 256, (320, 256), dtype=np.uint8)
    tgt = prev.copy()
    tgt[30:70, 10:40] ^= 0x5A
    tgt[200, :] ^= 0x11
    data = sps.picture_bytes(sps.plan_picture(prev, tgt))
    return prev, data, sps.apply_picture(prev, data), len(data) // 512


def timed_rd(start_line, rem):
    """A play pointer for unit_frame: 2 bytes a 1792 T tick from the run's start, so D (rem
    bytes after vidAudRdPrev) falls (rem / 2) ticks in. -> rd(i, mc)."""
    base = S("vidAudBuf")

    def rd(i, mc):
        return base + (2 * (mc.now // TICK)) % 8192
    return rd


def l2_cpu_writes(mc):
    return [(t, v) for n, v, _c, _s, t, src in mc.wlog if n == NR_L2_BANK and src == "cpu"]


def case_switch_on_time():
    """A light kind 2 picture ready early (vid_spa_frame alone, the play pointer advancing
    with the clock, no switch pending): D at a window line switches by the CPU at D (within
    one poll pass and the write), in that window; D at a picture row switches on the topm line
    of the window before D, never before D - E; DEBUG spaSwDir counts it. Full screen and 136
    rows (the window through line 0)."""
    prev, data, after, n = light_picture()
    for h in (256, 136):
        win = sw.Window(h, sw.Raster(311, 1824, TICK_CVC, TICK_T, 700))
        e = want_early(311, h, 0)
        for target in ("window", "rows"):
            # D at line Ld: a window line 10 lines in, or 40 lines into the rows
            ld = (win.bot_c + 10) % 311 if target == "window" else (win.top_c + 40) % 311
            start = (win.top_c + 5) % 311 if target == "window" else (win.bot_c + 20) % 311
            gap_t = ((ld - start) % 311) * 1824 + 700
            rem = 2 * (gap_t // TICK)
            if rem > e and target == "rows":
                pass
            what = f"h {h}, D in the {target}"
            mc, card, out, _calls = unit_frame(2, n, data, rem=rem, prev=prev,
                                               rd=timed_rd(start, rem), line=start, h=h)
            if out != S("VOP_FEND") or not np.array_equal(surface(mc, BACK_BANK), after):
                raise Fail(f"{what}: {out}, the picture")
            ws = l2_cpu_writes(mc)
            d_t = start * 1824 + (rem // 2) * TICK
            if len(ws) != 1 or ws[0][1] != BACK_BANK:
                raise Fail(f"{what}: CPU NR $12 writes {ws}")
            t, ln = ws[0][0], mc.raster(ws[0][0])[0]
            if not win.in_window(ln) or in_rows(t, h, mc.raster):
                raise Fail(f"{what}: switched at cvc {ln}, outside the window")
            if target == "window" and not 0 <= t - d_t <= 1200:
                raise Fail(f"{what}: switched {t - d_t} T after D")
            if target == "rows":
                lo = d_t - e * 896
                if ln != win.topm or t < lo or t > d_t:
                    raise Fail(f"{what}: switched at cvc {ln} ({d_t - t} T before D), expected "
                               f"the topm line {win.topm}, not before D - E")
            if dbg(mc, "spaSwDir") not in (None, 1):
                raise Fail(f"{what}: spaSwDir {dbg(mc, 'spaSwDir')}")
            stray_writes(mc.before, bytes(mc.phys), frame_allow())


def case_frame_bad_count():
    """vid_spa_frame on a staged session, the count charged against the kind: kind 2 with
    count 0 (no read), one less than the picture uses (stops at the open past the count, that
    sector unread), one more (the decoder ends with a sector left unread); kind 0 at 159 and
    161, kind 1 at 160, kind 3 at 1 (no read); kind 2 past vidStrmRemainBlk (no read): each a
    stop through vid_dec_abort_pos, no write outside the paint screen and the cells a frame
    owns. Controls: the right count returns VOP_FEND with the picture applied, card at its
    end, the fast open; a run shorter than the picture takes the counted open (one walk);
    kind 1 at 161 is the raw picture and its palette sector, its palette riding the switch."""
    prev, data, after, n = light_picture(seed=8)
    op, ovr = S("VID_ERR_OP"), S("VID_ERR_SRCOVR")
    pad = data + bytes(512)
    rows = (("kind 2 count 0", 2, 0, data, op, 0),
            ("kind 2 one short", 2, n - 1, data, ovr, (n - 1) * 516),
            ("kind 2 one over", 2, n + 1, pad, op, n * 516),
            ("kind 0 count 159", 0, 159, bytes(160 * 512), op, 0),
            ("kind 0 count 161", 0, 161, bytes(160 * 512), op, 0),
            ("kind 1 count 160", 1, 160, bytes(161 * 512), op, 0),
            ("kind 3 count 1", 3, 1, bytes(512), op, 0))
    for what, kind, count, d, code, pos in rows:
        mc, card, out, _ = unit_frame(kind, count, d, prev=prev)
        if not isinstance(out, Stop) or not vc.reached(out, "vid_dec_abort_pos") or out.a != code:
            raise Fail(f"{what}: {out}, expected vid_dec_abort_pos with ${code:02X}")
        if card.pos != pos:
            raise Fail(f"{what}: card at {card.pos}, expected {pos}")
        stray_writes(mc.before, bytes(mc.phys), frame_allow())
    mc, card, out, _ = unit_frame(2, n, data, prev=prev, remain=n - 1)
    if not isinstance(out, Stop) or out.a != ovr or card.pos:
        raise Fail(f"kind 2 past the file: {out}, card at {card.pos}")
    for run, walks in ((1000, 0), (n - 1, 1)):
        mc, card, out, _ = unit_frame(2, n, data, prev=prev, run=run, walk=500)
        entry = mc.peek("vr_sector_n", 2)
        want_e = S("VR_ENT_FAST") if not walks else S("VR_ENT_CROSS")
        if out != S("VOP_FEND") or card.pos != len(card.stream) or len(mc.walks) != walks \
                or entry != want_e or not np.array_equal(surface(mc, BACK_BANK), after):
            raise Fail(f"kind 2 run {run}: {out}, card {card.pos}/{len(card.stream)}, walks "
                       f"{len(mc.walks)}, entry ${entry:04X}")
        stray_writes(mc.before, bytes(mc.phys), frame_allow())
    px = bytes((i * 7 + 3) & 255 for i in range(320 * 256))
    mc, card, out, _ = unit_frame(1, 161, bytes(range(256)) * 2 + px, prev=prev)
    p43 = [x for x in mc.wlog if x[0] == 0x43]
    if out != S("VOP_FEND") or card.pos != len(card.stream) or mc.peek("vidPalPending") \
            or mc.peek("vidPalCtrl") != S("PAL_L2_FIRST") ^ 0x44 \
            or not np.array_equal(surface(mc, BACK_BANK), sps.to_memory(px, 320, 256)) \
            or len(p43) != 1 or p43[0][1] != S("PAL_L2_FIRST") ^ 0x40:
        raise Fail(f"kind 1 count 161: {out}, card {card.pos}/{len(card.stream)}, pending "
                   f"{mc.peek('vidPalPending')}, control ${mc.peek('vidPalCtrl'):02X}, NR $43 "
                   f"{p43}")
    words = mc.progs[-1][1] if mc.progs else []
    direct = [x for x in mc.wlog if x[0] == 0x43 and x[1] == S("PAL_L2_FIRST") ^ 0x44]
    if not direct and cm.move(0x43, S("PAL_L2_FIRST") ^ 0x44) not in words:
        raise Fail(f"kind 1 count 161: the new palette rides neither a direct write nor the "
                   f"copper program {[hex(w) for w in words]}")


def case_frame_stop_key():
    """The stop key ends the switch waits: vid_spa_frame with the play pointer never reaching
    D returns VOP_FEND at the first pass that sees an armed key down (7 key reads, 6 pointer
    reads, one more in DEBUG for the late count), the switch armed as for a due picture.
    Through vid_run (kinds 3, 1, 2, 2, 2, 2 at 320x256 stereo), a key down from part way into
    section 3's wait: the frame loop stops at vid_run.restore without starting section 4."""
    prev, data, _after, n = light_picture()
    base = S("vidAudBuf")
    seen = []
    dl = 1 if "vidSpaLate" in SYMS else 0
    mc, card, out, calls = unit_frame(2, n, data, rem=300, prev=prev,
                                      rd=lambda i, m: base + 10,
                                      key=lambda m: seen.append(1) or len(seen) > 6, arm=0xFF)
    sws = l2_cpu_writes(mc)
    if out != S("VOP_FEND") or len(seen) != 7 or calls != 6 + dl or not (sws or mc.progs):
        raise Fail(f"unit: {out}, {len(seen)} key reads, {calls} pointer reads, switch "
                   f"{sws or mc.progs}; expected 7, {6 + dl}")
    kinds = (3, 1, 2, 2, 2, 2)
    buf, _ = spa_clip(320, 256, 2, kinds, seed=4)
    mc, card, info = spa_session(buf, 320, 256, 2)
    a = info["real"]
    hold3 = {}

    def key(m):
        if m.section == 3 and m.consumed >= 3 * a - 300 and "at" not in hold3:
            hold3["at"] = m.consumed
        return "at" in hold3
    mc.key = key
    r = spa_run(mc, card, info, stop_loops=999)
    starts = by_section(r, "start")
    if r["why"] is None or r["why"][0] != "vid_run.restore" or "at" not in hold3 \
            or max(starts) != 3:
        raise Fail(f"loop: ended with {r['why']}, key at {hold3}, sections started "
                   f"{sorted(starts)}")


def key_calls(seq, arm=0):
    """vid_key_any called once per reading in seq (True: a key down) on a staged session,
    the arm byte first set to arm. -> ([stop per call], the arm byte after, or None)."""
    mc = spa_staged()
    set_arm(mc, arm)
    out = []
    for down in seq:
        mc.key = lambda m, d=down: d
        out.append(not mc.run("vid_key_any", budget=200).fz)
    return out, (mc.peek(ARM) if ARM in SYMS else None)


def key_run(key, kinds=(3, 1, 2, 2, 2, 2), seed=4):
    """A sparse clip through vid_run, key(mc) the port $FE reading. -> (mc, card, info, r,
    the clip)."""
    buf, _ = spa_clip(320, 256, 2, kinds, seed=seed)
    mc, card, info = spa_session(buf, 320, 256, 2)
    mc.key = key
    return mc, card, info, spa_run(mc, card, info, stop_loops=999), buf


def stopped_at(mc, r, info, g, what):
    """The run ended at vid_run.restore after section g, no later section started."""
    starts = by_section(r, "start")
    if r["why"] is None or r["why"][0] != "vid_run.restore" or max(starts) != g:
        raise Fail(f"{what}: ended with {r['why']}, sections started {sorted(starts)}")


def case_key_held_start():
    """A key down when the clip starts: vid_key_any reports no stop at any of 8 readings with
    the key held, nor after down, down, idle, down. Through vid_run (kinds 3, 1, 2, 2, 2, 2,
    320x256 stereo), the key held for the whole clip: every section plays and switches by the
    rule (no wait ended by the key), the card read to its end, the run ends at the drain."""
    for seq in ((True,) * 8, (True, True, False, True)):
        got, _ = key_calls(seq)
        if any(got):
            raise Fail(f"readings {seq}: stops {got}, expected none")
    kinds = (3, 1, 2, 2, 2, 2)
    mc, card, info, r, buf = key_run(lambda m: True, kinds)
    if r["why"] is None or r["why"][0] != "vid_run.restore" or card.pos != len(card.stream):
        raise Fail(f"held: ended with {r['why']}, card at {card.pos} of {len(card.stream)}")
    check_switches(mc, r, info, ref_pictures(buf), "held")
    check_timing(mc, r, info, kinds, "held")


def case_key_release_arms():
    """Two idle readings in a row at vid_key_any arm the stop key; the next key down stops:
    down, down, idle, idle, down stops at the last reading only, and idle, idle, down (no key
    at the start) likewise. Through vid_run: down in section 0, idle in 1 and 2, down from 3:
    the clip stops after section 3; idle in 0 and 1, down from 2: stops after section 2."""
    for seq in ((True, True, False, False, True), (False, False, True)):
        got, _ = key_calls(seq)
        if got != [False] * (len(seq) - 1) + [True]:
            raise Fail(f"readings {seq}: stops {got}, expected the last only")
    mc, card, info, r, _ = key_run(lambda m: m.section == 0 or m.section >= 3)
    stopped_at(mc, r, info, 3, "down, idle, idle, down")
    mc, card, info, r, _ = key_run(lambda m: m.section >= 2)
    stopped_at(mc, r, info, 2, "idle, idle, down")


def case_key_bounce():
    """One idle reading between two down readings does not arm: down, idle, down, idle,
    down, idle, idle, down stops at the last reading only; armed ($FF), a key down stops at
    once."""
    seq = (True, False, True, False, True, False, False, True)
    got, _ = key_calls(seq)
    if got != [False] * 7 + [True]:
        raise Fail(f"readings {seq}: stops {got}, expected the last only")
    got, _ = key_calls((True,), arm=0xFF)
    if got != [True]:
        raise Fail(f"armed, key down: stops {got}")


def case_key_clip_start():
    """vid_run_l2setup_body leaves the stop key unarmed: the arm byte $FF before, 0 after."""
    if ARM not in SYMS:
        raise Fail(f"{ARM} is not in the SLD")
    mc = vc.dma_machine()
    vc.set_table(mc)
    vc.snd_open(mc, 1, 2, 0)
    mc.map(7, S("VID_PAGE"))
    mc.poke(ARM, 0xFF)
    vc.l2setup(mc)
    if mc.peek(ARM) != 0:
        raise Fail(f"arm byte ${mc.peek(ARM):02X} after l2setup, expected 0")


def case_key_hold_poll():
    """The switch waits' poll never arms and stops only armed: a light kind 2 picture, the
    play pointer reaching D at the 44th read (vidPaceRem 300, steps of 7), the beam in the
    rows. A key down, not armed: waits to that read, the arm byte still 0; idle after one
    idle reading (arm 1): to it, the arm byte still 1; armed ($FF) and a key down: the wait
    ends before any pointer read but DEBUG's late count."""
    prev, data, _after, n = light_picture()
    base = S("vidAudBuf")
    dl = 1 if "vidSpaLate" in SYMS else 0

    def rd(i, mc):
        return base + (8000 + i * 7) % 8192
    for what, key, arm, want in (("down, not armed", True, 0, 44), ("idle, arm 1", False, 1, 44),
                                 ("down, armed", True, 0xFF, dl)):
        mc, card, out, calls = unit_frame(2, n, data, rem=300, prev=prev, rd=rd, rdprev=8000,
                                          key=lambda m, k=key: k, arm=arm, line=60)
        after = mc.peek(ARM) if ARM in SYMS else None
        if out != S("VOP_FEND") or calls != want or (arm != 0xFF and after != arm):
            raise Fail(f"{what}: {out}, {calls} pointer reads, arm byte {after}; expected "
                       f"VOP_FEND after {want}, arm byte {arm}")


LOOPK = (3, 1, 0, 0, 2, 3, 2)


def case_frame_loop():
    """Loop mode, kinds 3, 1, 0, 0, 2, 3, 2 (each pass opens 1, 0, 0) at 320x256 stereo, two passes and the next pass's
    first section through vid_run; vid_loop_rewind is modelled: every switch shows the
    reference's next picture across the passes, every invariant holds; the pass's last
    switch is made before the next pass starts (no switch pending at the rewind), spaIdx 0
    and spaPend, spaPendPal 0 there; the timing runs on across the pass (the lead taken
    once); no under-run; DEBUG: PASS 2, the counters over both passes."""
    buf, _ = spa_clip(320, 256, 2, LOOPK, seed=21)
    mc, card, info = spa_session(buf, 320, 256, 2, loop=True, passes=2)
    n = info["nsec"]
    rewinds = []
    r = spa_run(mc, card, info, stop_loops=2 * n)
    if r["why"] is not None:
        raise Fail(f"loop: stopped with {r['why']}")
    rw = [e for e in r["events"] if e[0] == "rewind"]
    if [e[1] for e in rw] != [n - 1, 2 * n - 1]:
        raise Fail(f"loop: rewinds at sections {[e[1] for e in rw]}")
    sws = check_switches(mc, r, info, ref_pictures(buf, 3), "loop", pending_ok=True)
    for e in rw:
        before = [s for s in sws if s[0] <= e[2]]
        pics_before = sum(1 for g in range(e[1] + 1) if LOOPK[g % n] != 3)
        if len(before) != pics_before:
            raise Fail(f"loop: {len(before)} switches before the rewind at section {e[1]}, "
                       f"{pics_before} pictures painted")
        rewinds.append(e)
    if r["rewind_cells"] != [(0, 0, 0)] * 2:
        raise Fail(f"loop: spaIdx, spaPend, spaPendPal at the rewinds {r['rewind_cells']}")
    check_timing(mc, r, info, LOOPK, "loop")
    if r["urun"]:
        raise Fail(f"loop: {r['urun']} under-run ticks")
    check_counts(mc, r, LOOPK, 2 * n, "loop")
    if "vidLoopPass" in SYMS and mc.peek("vidLoopPass") != 2:
        raise Fail(f"loop: vidLoopPass {mc.peek('vidLoopPass')}")


def case_switch_rows():
    """Never in the picture rows, one a window, three screens: kinds 3, 1, 0, 0, 2, 2, 3, 2, 2,
    1, 0, 0, 2 at h 256 and 136, stereo and mono, random paint delays (0 to 1.4 periods):
    every invariant of check_switches (each switch shows nxv2dec's next picture from a bank
    neither shown nor pending at any paint's MMU2 write, palettes ride their switch)."""
    kinds = (3, 1, 0, 0, 2, 2, 3, 2, 2, 1, 0, 0, 2)
    rng = random.Random(31)
    for h in (256, 136):
        for ch in (2, 1):
            real = nxv2enc.audio_layout(25, ch, raw=True)[2]
            tpb = TICK // (2 if ch == 2 else 1)
            delays = {g: int(rng.random() * 1.4 * real * tpb) for g in range(2, len(kinds))
                      if kinds[g] != 3 and rng.random() < 0.6}
            what = f"h {h} {form_of(ch)}"
            mc, card, info, r, buf, sws = run_clip(kinds, 320, h, ch, seed=h + ch,
                                                   delays=delays, what=what, urun_ok=True)
            check_timing(mc, r, info, kinds, what)


def case_switch_late():
    """A late picture deferred: kinds 3, 1, 0, 2, 2, 2, section 3's paint made to end in the
    picture rows after D: its switch is made by the copper at the next bot_c (program A, the
    NR $12 write 52-53 T into that line) and section 4's paint starts before that switch."""
    kinds = (3, 1, 0, 2, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    for extra in range(0, 311, 37):
        buf, _ = spa_clip(320, 256, 2, kinds, seed=40)
        mc, card, info = spa_session(buf, 320, 256, 2, phase=0)
        r = spa_run(mc, card, info, stop_loops=999,
                    delays={3: int(1.1 * real * 896) + extra * 1824})
        sws = check_switches(mc, r, info, ref_pictures(buf), "late")
        post = [p for p in r["posts"] if p["section"] == 3][0]
        ln = mc.raster(post["ready"])[0]
        if info["win"].in_window(ln) or post["at"] < post["due"]:
            continue
        k = [p["section"] for p in r["posts"]].index(3)
        t, v, src, c = sws[k]
        cvc, hc = mc.raster(t)
        start4 = [m[2] for m in r["marks"] if m[0] == "vid_spa_frame" and m[1] == 4][0]
        if src != "cu" or cvc != info["win"].bot_c or not 48 <= hc * 4 + (t % 4) <= 56 \
                or not start4 < t:
            raise Fail(f"late: switch by the {src} at cvc {cvc} hc {hc}, section 4 started "
                       f"{start4 - t} T from it")
        return
    raise Fail("late: no delay ended section 3's paint in the rows after D")


def case_switch_next():
    """Program B: kinds 3, 1, 0, 0, 2, 2, 2, section 4's paint 0.85 periods: section 5, light,
    ready after its due point inside the window of section 4's switch, is switched by the
    copper (a program opening WAIT top_c, WAIT bot_c) at bot_c of the next window, 52-53 T into
    the line; DEBUG spaSwNext 1."""
    kinds = (3, 1, 0, 0, 2, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    mc, card, info, r, buf, sws = run_clip(kinds, seed=41, what="next",
                                           delays={4: int(0.85 * real * 896)})
    win = info["win"]
    for k, (t, v, src, _c) in enumerate(sws):
        prog = [w for tp, w in mc.progs if tp < t]
        if src == "cu" and prog and len(prog[-1]) > 1 and prog[-1][1] & 0x8000:
            cvc, hc = mc.raster(t)
            if prog[-1][0] != 0x8000 | win.top_c or cvc != win.bot_c \
                    or not 52 <= t % mc.raster.line_t <= 53 or k == 0:
                raise Fail(f"next: program {[hex(w) for w in prog[-1]]}, switch at cvc {cvc} "
                           f"T {t % mc.raster.line_t} into the line")
            if "spaSwNext" in SYMS and dbg(mc, "spaSwNext") != 1:
                raise Fail(f"next: spaSwNext {dbg(mc, 'spaSwNext')}")
            return
    raise Fail("next: no program B switch")


def case_switch_screen_wait():
    """Screen wait: a picture whose paint ends while the previous picture's copper switch is
    pending arms nothing until NR $12 reads that bank (the next switch lands after it) and
    DEBUG spaWScr counts it: kinds 3, 1, 0, 2, 2, 2 with section 3 late and section 4 empty
    of work."""
    kinds = (3, 1, 0, 2, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    for extra in range(0, 311, 29):
        buf, _ = spa_clip(320, 256, 2, kinds, seed=42)
        mc, card, info = spa_session(buf, 320, 256, 2, phase=0)
        r = spa_run(mc, card, info, stop_loops=999,
                    delays={3: int(1.0 * real * 896) + extra * 1824})
        sws = check_switches(mc, r, info, ref_pictures(buf), "screen wait")
        posts = r["posts"]
        k = [p["section"] for p in posts].index(4)
        if posts[k]["t"] < sws[k - 1][0]:          # section 4's paint ended with 3 pending
            if posts[k]["ready"] < sws[k - 1][0]:
                raise Fail(f"screen wait: section 4 ready {posts[k]['ready']} before section "
                           f"3's switch {sws[k - 1][0]}")
            if "spaWScr" in SYMS and not dbg(mc, "spaWScr"):
                raise Fail("screen wait: spaWScr 0")
            return
    raise Fail("screen wait: no run ended section 4's paint with section 3 pending")


def case_switch_palette_wait():
    """Palette wait: kinds 3, 1, 1, 0, 2 with section 1 (a full picture, late by itself) still program pending when
    section 2's kind 1 starts): no NR $40, $41, $43, $44 write by the CPU while a palette-
    carrying program is armed (from its start to its NR $12), section 2's palette loads after
    section 1's switch, and DEBUG spaWPal counts it; each new palette lands with its picture."""
    kinds = (3, 1, 1, 0, 2)
    for extra in range(0, 311, 31):
        buf, _ = spa_clip(320, 256, 2, kinds, seed=43)
        mc, card, info = spa_session(buf, 320, 256, 2, phase=0)
        r = spa_run(mc, card, info, stop_loops=999,
                    delays={1: extra * 1824})
        sws = check_switches(mc, r, info, ref_pictures(buf), "palette wait")
        armed = []
        for tp, words in mc.progs:
            if cm.move(0x43, 0) >> 8 in [w >> 8 for w in words]:
                b = [w & 0xFF for w in words if w >> 8 == NR_L2_BANK][0]
                land = [t for t, v, *_ in sws if v == b and t > tp]
                armed.append((tp, land[0] if land else 1 << 60))
        for n, v, _c, _s, t, src in mc.wlog:
            if src == "cpu" and n in PAL_NRS and any(a < t < b for a, b in armed):
                raise Fail(f"palette wait: NR ${n:02X} written by the CPU at {t} while a "
                           f"palette program was armed {armed}")
        if armed and "spaWPal" in SYMS and dbg(mc, "spaWPal"):
            return
        if armed and "spaWPal" not in SYMS:
            return
    raise Fail("palette wait: no run had section 2 wait for section 1's palette")


def case_switch_copper_absent():
    """The copper absent: kinds 3, 1, 0, 2, 2, 2, 1, 0 at h 256 and 136: the first copper
    switch never comes, the screen wait ends after SPA_TO_FIELDS fields, the copper is stopped
    and every switch from then on is the CPU's at a window start: all outside the rows, one a
    window, the clip completes; DEBUG spaTo 1."""
    kinds = (3, 1, 0, 2, 2, 2, 1, 0)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    for h in (256, 136):
        mc, card, info, r, buf, sws = run_clip(kinds, 320, h, 2, seed=44 + h, copper=False,
                                               delays={3: int(1.1 * real * 896)},
                                               what=f"no copper h {h}", urun_ok=True)
        if any(src != "cpu" for _t, _v, src, _c in sws):
            raise Fail(f"no copper h {h}: a copper switch")
        if "spaTo" in SYMS and (dbg(mc, "spaTo") != 1 or spa_peek(mc, "spaNoCop") != 1):
            raise Fail(f"no copper h {h}: spaTo {dbg(mc, 'spaTo')}, spaNoCop "
                       f"{spa_peek(mc, 'spaNoCop')}")


def case_switch_stop_key():
    """The stop key during the D - E wait and during a pending copper switch: the session
    stops after that section; in the restore body the copper is stopped before NR $12 is
    restored and no copper write lands after that stop."""
    kinds = (3, 1, 0, 2, 2, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    for what, g, delays, at in (("D - E wait", 3, {}, -900),
                                ("pending copper", 3, {3: int(1.1 * real * 896)}, 40)):
        buf, _ = spa_clip(320, 256, 2, kinds, seed=45)
        mc, card, info = spa_session(buf, 320, 256, 2, phase=0)
        set_arm(mc, 0xFF)
        mark = {}

        def key(m, g=g, at=at):
            if m.section == g and m.consumed >= g * real + at:
                mark.setdefault("at", m.consumed)
            return "at" in mark
        mc.key = key
        r = spa_run(mc, card, info, stop_loops=999, delays=delays, teardown=True)
        starts = by_section(r, "start")
        if r["restore_t"] is None or max(starts) != g or r["why"][0] == "budget":
            raise Fail(f"{what}: {r['why']}, sections started {sorted(starts)}")
        after = [x for x in mc.wlog if x[4] >= r["restore_t"]]
        stop = [x[4] for x in after if x[0] == 0x62 and x[1] >> 6 == 0 and x[5] == "cpu"]
        n12 = [x[4] for x in after if x[0] == NR_L2_BANK and x[5] == "cpu"]
        late = [x for x in after if x[5] == "cu" and stop and x[4] > stop[0]]
        if not stop or not n12 or stop[0] > n12[0] or late:
            raise Fail(f"{what}: copper stop at {stop[:1]}, NR $12 restore at {n12[:1]}, "
                       f"copper writes after the stop {late}")


def case_switch_kind3_pending():
    """A kind 3 section while a switch is pending: kinds 3, 1, 0, 2, 3, 2, 2 with section 3
    late: the kind 3 section arms nothing, the pending switch lands, section 5's switch
    follows it; every invariant holds."""
    kinds = (3, 1, 0, 2, 3, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    mc, card, info, r, buf, sws = run_clip(kinds, seed=46, what="kind 3 pending",
                                           delays={3: int(1.1 * real * 896)})
    if [x for x in mc.wlog if x[3] == 4 and x[0] == 0x62 and x[1] == 0x40]:
        raise Fail("kind 3 pending: section 4 started a copper program")


def case_switch_end_pending():
    """The play-once clip's last picture late (its switch pending when its spa_post would
    return): the switch is made before the drain ends and before teardown; the last picture
    is shown (the switch count equals the pictures)."""
    kinds = (3, 1, 0, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    mc, card, info, r, buf, sws = run_clip(kinds, seed=47, what="end pending",
                                           delays={4: int(1.15 * real * 896)})
    if not sws or sws[-1][0] >= r["restore_t"]:
        raise Fail(f"end pending: last switch {sws[-1:]} not before the teardown")


def case_switch_other_rasters():
    """L = 312 (1792 T lines) and L = 264 (1824 T): kinds 3, 1, 0, 2, 2, 2, 2 with random
    paint delays, h 256 and 136: never in the rows, one a window, the right pictures."""
    kinds = (3, 1, 0, 2, 2, 2, 2)
    rng = random.Random(48)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    for lines, lt in ((312, 1792), (264, 1824)):
        for h in (256, 136):
            delays = {g: int(rng.random() * 1.3 * real * 896) for g in range(2, 7)}
            run_clip(kinds, 320, h, 2, seed=lines + h, delays=delays, lines=lines, line_t=lt,
                     what=f"L {lines} h {h}", urun_ok=True)


RD_HL = 10                  # vid_raw_rdv entry to its HL' read (jp, then di): the play position


def rd_of(mc, info, t):
    """The play position read of the vid_raw_rdv call entered at t: HL' (RD_HL in), or on the
    DMA path vid_dma_rd_hl's last port read (the low byte it keeps, after the high)."""
    if not info.get("dma"):
        return t + RD_HL
    i = bisect.bisect_left(mc.dma_reads, t)
    j = bisect.bisect_left(mc.dma_reads, t + 400, i)    # the call's reads, a retry included
    return mc.dma_reads[j - 1]


def call_after(mem, start, target, n=200):
    """The address after the first call target at or after start; mem(a, n) -> bytes."""
    want = bytes((0xCD, target & 0xFF, target >> 8))
    for a in range(start, start + n):
        if mem(a, 3) == want:
            return a + 3
    raise Fail(f"no call ${target:04X} within {n} bytes of ${start:04X}")


def cost_labels(mc):
    """spa_run's extra labels for the cost walk: the frame loop's return from vid_decode_any,
    the trampoline's from vid_spa_go, vid_raw_frame, KQ and its return in vid_spa_go (page A),
    spa_direct, the copper loads A and B, spa_confirm."""
    pa = SCHED_PAGE * SLOT - 0xC000
    sp = S("SPA_PAGE")

    def hot(a, n):
        return bytes(mc.mem[a:a + n])

    def pga(a, n):
        return bytes(mc.phys[pa + a:pa + a + n])
    return {call_after(hot, S("vid_run.fed"), S("vid_decode_any")): ("dec_ret", None),
            call_after(hot, S("vid_spa_frame"), S("vid_spa_go")): ("go_ret", None),
            S("vid_raw_frame"): ("rawf", None), S("vid_spa_kqn"): ("kqn", SCHED_PAGE),
            call_after(pga, S("vid_spa_go"), S("vid_spa_kqn")): ("kqn_ret", SCHED_PAGE),
            S("spa_direct"): ("spa_direct", sp), S("spa_cu_A"): ("cu_a", sp),
            S("spa_cu_B"): ("cu_b", sp), S("spa_confirm"): ("conf", sp)}


def _at(ms, name, after=-1):
    return next((t for n, t in ms if n == name and t > after), None)


def walk_sections(mc, r, kinds, info):
    """Per section from a cost_labels run: T samples of the switch path (dict of lists, names
    as SPARSE_K: pre_t, post_t, pend (post_t after a confirmed copper switch), scr_t (previous
    switch to step 2 after a screen wait), w2_t, poll_t, sec_sparse, sec_full, sec_none,
    arm_direct, arm_copper, arm_next and the path offsets; wrap: cu_a when the line is below
    bot_c; stale: a step 3 pass on topm in a window that is not fresh), and one row a picture: (section, kind, ready = step 2's start, NR $12 change T,
    how, return T, due tick T, the clip's last section)."""
    marks = {}
    for n, s, t, _c in r["marks"]:
        marks.setdefault(s, []).append((n, t))
    wl = {}
    for n, v, _c, s, t, src in mc.wlog:
        wl.setdefault(s, []).append((n, v, t, src))
    lsb = sorted(mc.lsb_reads)

    def lsb_at(t):
        return next(x for x in lsb if x >= t)
    sws = l2_switches(mc)
    ticks = r["ticks"]
    bot = info["win"].bot_c

    def rd_after(seq, t):
        return rd_of(mc, info, _at(seq, "vid_raw_rdv", t))
    out ={k: [] for k in ("pre_t", "post_t", "pend", "scr_t", "w2_t", "poll_t", "sec_sparse",
                           "sec_full", "sec_none", "arm_direct", "arm_copper", "arm_next")
           + sw.PATH_KEYS}
    rows, pic, prev_src = [], 0, None
    posts = {p["section"]: p for p in r["posts"]}
    for s in range(len(kinds)):
        ms = marks.get(s, [])
        k = kinds[s]
        t0 = _at(ms, "vid_spa_frame")
        ret = _at(ms, "dec_ret", t0 if t0 is not None else -1)
        if t0 is None or ret is None:
            break
        last = s == len(kinds) - 1
        if k == 3:
            if 0 < s and not last:
                out["sec_none"].append(ret - t0)
            continue
        go, post = _at(ms, "vid_spa_go"), _at(ms, "spa_post")
        if _at(ms, "conf", t0) > go:                    # no palette wait in spa_pre
            out["pre_t"].append(go - t0)
        if k == 2:
            out["sec_sparse"].append(_at(ms, "kqn") - go + post - _at(ms, "kqn_ret"))
        else:
            out["sec_full"].append(_at(ms, "rawf") - go + post - _at(ms, "go_ret"))
        w2 = _at(ms, "spa_post.w2", post)
        conf, ready = _at(ms, "conf", post), _at(ms, "spa_post.ready", post)
        sw_t, sw_v, src, _c = sws[pic]
        if ready - conf < 150:
            out["pend" if prev_src == "cu" else "post_t"].append(w2 - post)
        elif prev_src == "cu":
            out["scr_t"].append(w2 - sws[pic - 1][0])
        seq = [(n, t) for n, t in ms if t >= w2]
        w2s = [t for n, t in seq if n == "spa_post.w2"]
        polls = [t for n, t in seq if n == "spa_post.poll"]
        out["w2_t"] += [b - a for a, b in zip(w2s, w2s[1:])]
        out["w2_s"].append(rd_after(seq, w2) - w2)
        if polls:
            lw = max(t for t in w2s if t < polls[0])
            out["w2_x"].append(rd_after(seq, polls[0]) - rd_after(seq, lw))
        for a, b in zip(polls, polls[1:]):
            if not any(n in ("spa_post.due", "spa_direct") and a < t < b for n, t in seq):
                cv = _at(seq, "spa_cvc", a)
                stale = cv < b and mc.raster(lsb_at(cv))[0] == info["win"].topm
                out["stale" if stale else "poll_t"].append(b - a)
                if cv < b:
                    out["cvc"].append(lsb_at(cv) - rd_after(seq, a))
        due, dr = _at(seq, "spa_post.due"), _at(seq, "spa_direct")
        rd = (rd_of(mc, info, max(t for n, t in seq if n == "vid_raw_rdv" and t < due))
              if due is not None else None)
        if due is not None and (dr is None or due < dr):
            out["due_cvc"].append(lsb_at(_at(seq, "spa_cvc", due)) - rd)
        cu = [t for n, v, t, sr in wl.get(s, []) if n == 0x62 and v == 0x40 and sr == "cpu"]
        if src == "cpu":
            how = "direct"
            rr = lsb_at(_at(seq, "spa_cvc", dr))
            if due is not None and due < dr:
                out["due_rr"].append(rr - rd)
                out["due_wr"].append(sw_t - rd)
            else:
                cv = lsb_at(_at(seq, "spa_cvc", max(t for t in polls if t < dr)))
                out["topm_rr"].append(rr - cv)
                out["topm_wr"].append(sw_t - cv)
            if not last:
                out["arm_direct"].append(ret - sw_t)
        else:
            prog = [w for tp, w in mc.progs if tp < sw_t][-1]
            how = "next" if prog[1] & 0x8000 else "copper"
            if dr is not None:                  # backed off: the decision is the later due read
                due = max(t for n, t in seq if n == "spa_post.due" and t < cu[-1])
                rd = rd_of(mc, info, max(t for n, t in seq if n == "vid_raw_rdv" and t < due))
            # spa_inw's wrap branch (the line below bot_c): the terms are the branch not taken
            wrap = mc.raster(lsb_at(_at(seq, "spa_cvc", due)))[0] < bot
            if how == "copper":
                out["wrap" if wrap else "cu_a"].append(cu[-1] - rd)
            if not last and not wrap:
                out["arm_" + how].append(ret - rd)
        dt = next((t for c, t in ticks if c >= posts[s]["due"]), None)
        rows.append((s, k, w2, sw_t, how, ret, dt, last))
        prev_src = src
        pic += 1
    return out, rows


COST_RUNS = (((3, 1, 0, 0, 2, 2, 3, 2, 2, 3, 2, 2, 1, 0, 0, 2, 2), 52, None),
             ((3, 1, 0, 0) + (2,) * 36, 49, (49, 0.0, 1.2, 4, 40)),
             ((3, 1, 0, 0) + (2,) * 12, 51, (51, 0.85, 0.2, 4, 16)))
_COSTS = {}


FORMS = ("stereo", "mono")         # mono: the DMA path (vidMonoDma 1), as the board plays it


def form_session(form):
    """run_clip's channels and sound path for a form, and the T a sound byte."""
    return (dict(ch=2), 896) if form == "stereo" else (dict(ch=1, dma=True), DMA_BYTE_T)


def cost_run(i, form="stereo", spec=None):
    """COST_RUNS[i] (or spec) in a sound form through run_clip with cost_labels, cached: (mc,
    info, r, samples, rows). Delays (seed, base, spread, first, end): base + spread x random
    periods at sections first..end - 1, or {section: T}."""
    key = (i, form)
    if key not in _COSTS:
        kinds, seed, dl = spec or COST_RUNS[i]
        kw, tpb = form_session(form)
        delays = None
        if isinstance(dl, dict):
            delays = dl
        elif dl:
            rng = random.Random(dl[0])
            real = nxv2enc.audio_layout(25, kw["ch"], raw=True)[2]
            delays = {g: int((dl[1] + dl[2] * rng.random()) * real * tpb)
                      for g in range(dl[3], dl[4])}
        mc, _card, info, r, _buf, _sws = run_clip(kinds, seed=seed, delays=delays,
                                                  what=f"costs {seed} {form}", urun_ok=True,
                                                  extra=cost_labels, **kw)
        out, rows = walk_sections(mc, r, kinds, info)
        _COSTS[key] = (mc, info, r, out, rows)
    return _COSTS[key]


def page_op_t():
    """T of each next-page op of page_op_pair through vid_spa_kq: from the decoder loop's
    .lp that reads it to the next .lp (dispatch, spa_ctlr, spa_pgc)."""
    prev, tgt = page_op_pair()
    plan = sps.plan_picture(prev, tgt)
    mc = base()
    put_surface(mc, prev)
    mc.sync()
    mc.set_card(frame_card(sps.picture_bytes(plan)))
    cpu = mc.cpu
    cpu.c, cpu.e = PORT_SPI, FIRST
    cpu.sp = STACK
    cpu.push(RET)
    cpu.pc = S("vid_spa_kq")
    lp, pgc = S("vid_spa_kqn.lp"), S("spa_pgc")
    t, ev = 0, []
    while cpu.pc != RET:
        if cpu.pc in (lp, pgc):
            ev.append((cpu.pc, t))
        t += tstep(mc)
        if t > 20_000_000:
            raise Fail("page_op_t: did not return")
    got = []
    for i, (pc, tt) in enumerate(ev):
        if pc == pgc:
            got.append(next(x for p, x in ev[i:] if p == lp)
                       - max(x for p, x in ev[:i] if p == lp))
    if len(got) != plan.page_ops:
        raise Fail(f"page_op_t: {len(got)} page ops timed, the plan has {plan.page_ops}")
    return got


def _med(v):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def player_costs(form="stereo"):
    """The image's switch path T in a sound form as SPARSE_K names them (medians over
    COST_RUNS and the back-off run; page_t from page_op_t; pend_t = post_t after a confirmed
    copper switch less post_t; path offsets in "path", arm_t a dict), with the sound handlers
    and the DMA at 0 T: unarmed CPU T."""
    if ("player", form) not in _COSTS:
        sm = {}
        for i in range(len(COST_RUNS)):
            for k, v in cost_run(i, form)[3].items():
                sm.setdefault(k, []).extend(v)
        sm["back"] = backoff_run(form)[3]["back"]
        c = {k: _med(sm[k]) for k in ("pre_t", "post_t", "scr_t", "sec_sparse", "sec_full",
                                      "sec_none")}
        # passes: the mean (DEBUG's divider call makes one in 250 longer)
        c.update({k: round(sum(sm[k]) / len(sm[k]), 2) for k in ("w2_t", "poll_t")})
        c["pend_t"] = _med(sm["pend"]) - c["post_t"]
        c["page_t"] = _med(page_op_t())
        c["arm_t"] = {n: _med(sm["arm_" + n]) for n in ("direct", "copper", "next")}
        c["path"] = {k: _med(sm[k]) for k in sw.PATH_KEYS if sm[k]}
        c["path"]["wrap"] = _med(sm["wrap"]) - c["path"]["cu_a"]
        c["path"]["stale"] = _med(sm["stale"]) - _med(sm["poll_t"])
        _COSTS[("player", form)] = c
    return _COSTS[("player", form)]


BACKOFF_KINDS = (3, 1, 0, 0, 2, 2, 2, 2)


def backoff_run(form):
    """A late picture (section 5) whose due read sees the window's last line and whose DI
    re-read lands on the next: the player backs off to program A at the next window. Its paint
    delay is found by moving the first try's step 2 start so the first step 3 read falls
    mid-way through that span. -> cost_run's tuple, samples with "back" (the failed re-read's
    NR $1F read to the next play position read)."""
    if ("back", form) in _COSTS:
        return _COSTS[("back", form)]
    kw, tpb = form_session(form)
    real = nxv2enc.audio_layout(25, kw["ch"], raw=True)[2]
    delay = int(1.3 * real * tpb)
    sm = {}
    for i in range(len(COST_RUNS)):
        for n in ("due_cvc", "due_rr"):
            sm.setdefault(n, []).extend(cost_run(i, form)[3][n])
    aim = (_med(sm["due_cvc"]) + _med(sm["due_rr"])) // 2
    for tries in range(4):
        _COSTS.pop((99, form), None)
        run = cost_run(99, form, (BACKOFF_KINDS, 53, {5: delay}))
        mc, info, r, out, rows = run
        ms = [(n, t) for n, s, t, _c in r["marks"] if s == 5]
        ready = _at(ms, "spa_post.w2", _at(ms, "spa_post"))
        dr = _at(ms, "spa_direct", ready)
        polls = [t for n, t in ms if n == "spa_post.poll"]
        nxt = _at(ms, "spa_post.poll", dr) if dr is not None else None
        if dr is not None and nxt is not None and _at(ms, "cu_a", dr) is not None:
            rr = next(x for x in sorted(mc.lsb_reads) if x >= _at(ms, "spa_cvc", dr))
            out["back"] = [rd_of(mc, info, _at(ms, "vid_raw_rdv", nxt)) - rr]
            _COSTS[("back", form)] = run
            return run
        # aim the first step 3 read (late: D passed) mid-way into [end - due_rr, end - due_cvc)
        p0 = rd_of(mc, info, _at(ms, "vid_raw_rdv", polls[0]))
        lt, w = info["line_t"], info["win"]
        a = (p0 // lt) + ((w.topm - p0 // lt % info["lines"]) % info["lines"])
        target = (a + 1) * lt - aim
        delay += int((target - p0) % mc.field)
    raise Fail(f"{form}: no back-off after {tries + 1} delays")


def model_rows(run, k):
    """A cost run's pictures against SwitchModel (nxv2enc.sparse_switch_model with the terms
    k, cpu 1) given the machine's own step 2 start, due tick, previous switch and palette:
    [(section, machine s, model s, how, model how, machine return, model return)]."""
    mc, info, r, _out, rows = run
    lines, lt = info["lines"], info["line_t"]
    arm = r["arm"]
    ras = sw.Raster(lines, lt, TICK_CVC, TICK_T, (arm - (TICK_CVC * lt + TICK_T)) % (lines * lt))
    m = nxv2enc.sparse_switch_model(info["h"], form_of(info["ch"]), ras, k)
    m.early_t = info["early"] * info["tpb"]
    got, prev = [], None
    for s, kind, ready, sw_t, how, ret, dt, last in rows:
        if dt is None:
            break
        res = m.switch(ready - arm, dt - arm, None if prev is None else m.window_id(prev), prev,
                       pal=kind == 1)
        # the last section's return carries spa_end's confirm and the drain's pacing: not compared
        got.append((s, sw_t - arm, res.s, how, res.how, ret - arm, ret - arm if last else res.ret))
        prev = sw_t - arm
    return got


# T: model write and return against the machine's, both forms. A read meeting D - E within a
# pass's spread can land a pass apart (97 T seen); the first picture polls with the stop key
# not yet armed (118 T); the rest agree within 63 T.
AGREE_S, AGREE_RET = 100, 120


def pinned_image():
    """True on the DEBUG build, the one SPARSE_K is pinned to."""
    return bench_image() and "nxbQuietImage" not in SYMS


def case_switch_model():
    """Model agreement, stereo and DMA mono: COST_RUNS 1 and 2 (40 sections with paint delays
    of 0 to 1.2 periods; 16 with 0.85 to 1.05) and the back-off run, 320x256: for every picture
    SwitchModel (SPARSE_K for the form on the DEBUG build, else this image's player_costs)
    given the machine's step 2 start, due point, previous switch and palette gives the same
    how, the NR $12 write within AGREE_S T of the machine's and the return to the frame loop
    within AGREE_RET."""
    bad = []
    for form in FORMS:
        k = (nxv2enc.sparse_form_k(nxv2enc.SPARSE_K, form) if pinned_image()
             else player_costs(form))
        rows = (model_rows(cost_run(1, form), k) + model_rows(cost_run(2, form), k)
                + model_rows(backoff_run(form), k))
        hows = {h: sum(x[3] == h for x in rows) for h in ("direct", "copper", "next")}
        print(f"    agreement {form}: {len(rows)} pictures {hows}, write within "
              f"{max(abs(x[1] - x[2]) for x in rows):.0f} T, return within "
              f"{max(abs(x[5] - x[6]) for x in rows):.0f} T")
        off = [x for x in rows if x[3] != x[4] or abs(x[1] - x[2]) > AGREE_S
               or abs(x[5] - x[6]) > AGREE_RET]
        if off or len(rows) < 50 or not all(hows.values()):
            bad.append(f"{form}: {len(rows)} pictures {hows}, disagreements (section, machine "
                       f"s, model s, how, model how, machine ret, model ret): {off[:4]}")
    if bad:
        raise Fail("model: " + "; ".join(bad))


def _flat(c):
    """{name: T}: arm_t and path entries as arm_t.<n> and path.<n>."""
    out = {}
    for k, v in c.items():
        if isinstance(v, dict):
            out.update({f"{k}.{n}": x for n, x in v.items()})
        else:
            out[k] = v
    return out


PIN = ("pre_t", "post_t", "pend_t", "scr_t", "w2_t", "poll_t", "sec_sparse", "sec_full",
       "sec_none", "page_t", "arm_t.direct", "arm_t.copper", "arm_t.next") \
    + tuple("path." + k for k in sw.PATH_KEYS)


def case_costs_pinned():
    """SPARSE_K against the DEBUG player (the build whose play log a sitting is judged by): the
    trampoline and spa_pre (no wait), spa_post to step 2 (no wait, and after a confirmed copper
    switch), the screen wait's tail, a step 2 and a step 3 pass, the paint sections outside
    the decoder and vid_raw_frame, a kind 3 section, one next-page op, the returns after a
    direct, copper and next-window switch, the path offsets (the back-off run's included), in
    stereo and in DMA mono against SPARSE_K for that form: each within 5 percent, or 30 T when
    that is more. Skipped on another build."""
    if not pinned_image():
        raise Skip("SPARSE_K is pinned to the DEBUG build")
    bad = []
    for form in FORMS:
        got = _flat(player_costs(form))
        k = _flat(nxv2enc.sparse_form_k(nxv2enc.SPARSE_K, form))
        for n in PIN:
            m, want = got.get(n), k.get(n)
            if m is None or want is None or abs(m - want) > max(0.05 * want, 30):
                bad.append(f"{form} {n} {want} against {m}")
        print(f"    player {form}: " + ", ".join(f"{n} {got.get(n)}" for n in PIN))
    if bad:
        raise Fail("SPARSE_K off the player: " + "; ".join(bad))


def pass_t(r, label):
    """Median T between successive arrivals at a label with no other label between."""
    ms = [m for m in r["marks"] if m[0] not in SAMPLES]
    d = sorted(b[2] - a[2] for a, b in zip(ms, ms[1:]) if a[0] == b[0] == label)
    return d[len(d) // 2] if d else None


SPA_COST = {}
SAMPLES = ("vid_raw_rdv", "spa_cvc")


def case_switch_costs():
    """T of the switch path on a clocked session (recorded for the encoder's constants): the
    trampoline and spa_pre for a picture with no wait (vid_spa_frame to vid_spa_go), spa_post
    to its first poll, a step 2 pass, a step 3 pass, the direct path from the deciding pass's
    start to the write, the copper loads, the longest interrupt-off span in SPA_PAGE code."""
    kinds = (3, 1, 0, 0) + (2,) * 8
    mc, card, info, r, buf, sws = run_clip(kinds, seed=50, what="costs")
    ms = [m for m in r["marks"] if m[0] not in SAMPLES]
    pre = [b[2] - a[2] for a, b in zip(ms, ms[1:]) if a[0] == "vid_spa_frame"
           and b[0] == "vid_spa_go"]
    first = [b[2] - a[2] for a, b in zip(ms, ms[1:]) if a[0] == "spa_post"
             and b[0] in ("spa_post.ready",)]
    w2 = [b[2] - a[2] for a, b in zip(ms, ms[1:]) if a[0] == "spa_post.ready"
          and b[0] == "spa_post.w2"]
    SPA_COST["pre"] = min(pre)
    SPA_COST["post"] = min(first) + min(w2)
    SPA_COST["w2"] = pass_t(r, "spa_post.w2")
    SPA_COST["poll"] = pass_t(r, "spa_post.poll")
    cpu_w = l2_cpu_writes(mc)
    dirs = []
    for t, _v in cpu_w:
        before = [m for m in ms if m[2] <= t and m[0] in ("spa_post.poll", "spa_post.w2")]
        if before:
            dirs.append(t - before[-1][2])
    SPA_COST["dir"] = max(dirs) if dirs else 0
    # copper loads, alone
    m2 = spa_staged()
    spa_init(m2, 256, 2, phase=100 * 1824)
    mapnr(m2, 6, S("SPA_PAGE"))
    for name in ("spa_cu_A", "spa_cu_B", "spa_cu_C"):
        m2.cpu.b, m2.cpu.c = BACK_BANK, 0x54
        t0 = m2.now
        crun(m2, name, {})
        SPA_COST[name] = m2.now - t0             # the routine and its ret, not the call
    SPA_COST["arm"] = SPA_COST["spa_cu_A"]
    SPA_COST["di"] = max((d for d, at6 in r["di"] if at6), default=0)
    print("    costs: " + ", ".join(f"{k} {v}" for k, v in SPA_COST.items()))


def case_switch_window():
    """One a window: kinds 3, 1, 0, 0 then twelve light kind 2 pictures, paint delays of 0.85
    to 1.05 periods (pictures ready near their due points and in their previous switch's
    window): a top_c line start between any two switches (check_switches)."""
    kinds = (3, 1, 0, 0) + (2,) * 12
    rng = random.Random(51)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    delays = {g: int((0.85 + 0.2 * rng.random()) * real * 896) for g in range(4, 16)}
    run_clip(kinds, seed=51, delays=delays, what="one a window", urun_ok=True)


def case_switch_three():
    """Three screens: kinds 3, 1, 0, 0, 2, 2, 3, 2, 2, 1, 0, 0, 2 at 320x256 stereo, no delays:
    each switch shows nxv2dec's next picture (three screens), switched from a bank neither
    shown nor pending at any MMU2 write of a paint."""
    kinds = (3, 1, 0, 0, 2, 2, 3, 2, 2, 1, 0, 0, 2)
    run_clip(kinds, seed=52, what="three screens")


def case_switch_palette():
    """The palette at the switch: kinds 3, 1, 0, 2, 1, 0, 2 with the second kind 1 late and
    on time in two runs: each change of the shown palette (NR $43 bit 2) lands right before
    its NR $12 by the same writer (check_switches), the copper program carrying it holds the
    MOVE $43 before the MOVE $12; vidPalPending is 0 at every return to vid_run."""
    kinds = (3, 1, 0, 2, 1, 0, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    for d in (0, int(1.1 * real * 896)):
        buf, _ = spa_clip(320, 256, 2, kinds, seed=53)
        mc, card, info = spa_session(buf, 320, 256, 2)
        r = spa_run(mc, card, info, stop_loops=999, delays={4: d} if d else {})
        check_switches(mc, r, info, ref_pictures(buf), "palette")
        for _tp, words in mc.progs:
            regs = [w >> 8 for w in words if not w & 0x8000]
            if 0x43 in regs and regs.index(0x43) > regs.index(NR_L2_BANK):
                raise Fail(f"palette: program {[hex(w) for w in words]}")
        if mc.peek("vidPalPending"):
            raise Fail("palette: vidPalPending left set")
        changes = [x for x in mc.wlog if x[0] == 0x43]
        if len({x[1] & 4 for x in changes}) < 2:
            raise Fail(f"palette: the shown palette never changed {changes[:4]}")


# --------------------------------------------------------------------------- report row (task 9)

def tl_report(mc):
    """vid_tl_report_body to its hop back, the prints trapped. -> {row: text}."""
    scr = vc.Screen(mc)
    traps = scr.traps()

    def hop(c):
        c.pc = RET
    traps[S("vid_hop1")] = hop
    mapnr(mc, 7, S("VID_PAGE2"))
    mc.run("vid_tl_report_body", traps=traps)
    rows = {}
    for row, col, text in scr.lines:
        if col != 0 or row in rows:
            raise Fail(f"report: row {row} column {col} printed twice or off column 0")
        rows[row] = text
    return rows


def want_sw(mc):
    """The switch row from the SPA_PAGE counters: d direct, c copper at bot_c, n copper at the
    next window (disjoint, as the encoder's sparse_direct / sparse_copper /
    sparse_next_window), waits and timeouts saturating at $FF, L and the phase as three
    digits."""
    v = {n: spa_peek(mc, n, 2) for n in SPA_DBG + ("spaLines", "spaPh")}
    return (f"SW     ={v['spaSwDir']:04X}/{v['spaSwCop']:04X}/"
            f"{v['spaSwNext']:04X} WAIT={min(v['spaWScr'], 255):02X}/{min(v['spaWPal'], 255):02X} "
            f"TO={min(v['spaTo'], 255):02X} LN={v['spaLines'] & 0xFFF:03X} "
            f"PH={v['spaPh'] & 0xFFF:03X}")


def case_report_switch_row():
    """The DEBUG report after a short sparse session prints the switch row on row 29 (the
    seventh capture row) from the SPA_PAGE counters, at most 53 characters, the other report
    rows on 24-28; with counters poked past a byte the waits and TO print FF and the copper
    count prints alone (not plus the next-window count); after a raw
    open's parse (vidP_Sparse 0) the row is absent."""
    if "spaSwDir" not in SYMS or "vid_tl_report_body" not in SYMS:
        raise Skip("no switch counters in this image")
    row0 = S("VID_TL_ROW0")
    kinds = (3, 1, 0, 0, 2, 2, 2, 2)
    real = nxv2enc.audio_layout(25, 2, raw=True)[2]
    mc, *_ = run_clip(kinds, seed=61, delays={5: int(1.1 * real * 896)}, what="report")
    if not spa_peek(mc, "spaSwDir", 2) or not spa_peek(mc, "spaLines", 2):
        raise Fail("report: the session left no direct switch or no L")
    for poke in (None, {"spaWScr": 0x123, "spaWPal": 0x100, "spaTo": 0x2FF, "spaSwDir": 0xBEEF,
                        "spaSwCop": 0x1234, "spaSwNext": 0x0042, "spaPh": 0x13F}):
        for n, v in (poke or {}).items():
            spa_poke(mc, n, v.to_bytes(2, "little"))
        rows = tl_report(mc)
        want = want_sw(mc)
        got = rows.get(row0 + 5)
        if got != want or len(got) > 53 or sorted(rows) != list(range(row0, row0 + 6)):
            raise Fail(f"report{' (poked)' if poke else ''}: row {row0 + 5} {got!r}, expected "
                       f"{want!r}; rows printed {sorted(rows)}")
    if not parse(mc, header(0x13)):
        raise Fail("report: the raw header was refused")
    rows = tl_report(mc)
    if sorted(rows) != list(range(row0, row0 + 5)) or any(t.startswith("SW") for t in rows.values()):
        raise Fail(f"report after a raw open: rows {sorted(rows)}")


# --------------------------------------------------------------------------- picture cache flush

CACHE_RUN = 16                      # banks a cache entry holds in these pools


def cache_machine(free, cache, taken=()):
    """machine() with OVL0_PAGE and OVL2_PAGE loaded; bankTable: free BT_FREE, the cache banks and taken
    BT_USED, every other bank BT_RESERVED; the picture cache holds the cache banks in entries
    of CACHE_RUN (pictures 1, 2, ...), picture 1 staged."""
    mc = machine()
    for o in (S("OVL0_PAGE"), S("OVL2_PAGE")):
        mc.phys[o * SLOT:(o + 1) * SLOT] = read_page(o)
    set_pool(mc, set(free))
    t = S("bankTable")
    for b in tuple(cache) + tuple(taken):
        mc.mem[t + b] = S("BT_USED")
    cache = list(cache)
    mc.mem[S("gfxBankList"):S("gfxBankList") + len(cache)] = bytes(cache)
    mc.poke("gfxBankNext", len(cache))
    ent = [(k // CACHE_RUN, k, min(CACHE_RUN, len(cache) - k)) for k in range(0, len(cache), CACHE_RUN)]
    for i, first, n in ent:
        e = S("gfxCache") + i * S("GFX_ENTRY_SIZE")
        mc.mem[e:e + 6] = bytes([i + 1, first, n, 1, 0, i + 1])
    mc.poke("gfxTick", len(ent))
    if ent:
        mc.poke("stagedPic", 1)
        mc.poke("stagedEntry", 0)
        mc.poke("stagedMode", 1)
    return mc


def cache_state(mc):
    """The picture cache's resident state as bytes: tick, staged cells, cursor, list, slots."""
    out = bytes(mc.peek(n) for n in ("gfxTick", "stagedPic", "stagedMode", "stagedHeight",
                                     "stagedEntry", "gfxBankNext"))
    lst, c = S("gfxBankList"), S("gfxCache")
    return out + bytes(mc.mem[lst:lst + S("GFX_BANKLIST_MAX")]) \
        + bytes(mc.mem[c:c + S("GFX_CACHE_MAX") * S("GFX_ENTRY_SIZE")])


def cache_empty(mc):
    e = S("GFX_EMPTY")
    slots = bytes(mc.mem[S("gfxCache"):S("gfxCache") + S("GFX_CACHE_MAX") * 6])
    return mc.peek("gfxBankNext") == 0 and mc.peek("stagedPic") == e \
        and mc.peek("stagedEntry") == e and all(slots[k] == e for k in range(0, len(slots), 6))


def full_open(mc, hdr, size=0x7D000, reopen=True, bad_read=False, frag=False):
    """vid_open_mem from VID_PAGE2, the whole open from its first bank: the file serves hdr
    (the first read after an open copies it into the page it is given, later reads $2000
    bytes; bad_read: the first read fails), the card's window, run and block routines succeed,
    Layer 2 was hidden at entry (no snapshot banks), one filemap entry (frag: one past the hot
    copy).
    vid_stream_close and the reopen (vid_stream_open_body, CF = not reopen) are counted, and
    gfx_cache_free_banks' entries. -> (B, {"close", "reopen", "flush"})."""
    mapnr(mc, 7, S("VID_PAGE2"))
    mapnr(mc, 6, 12)
    mapnr(mc, 2, 10)
    mc.poke("vidSizeLo", vc.le(size & 0xFFFF))
    mc.poke("vidSizeHi", vc.le(size >> 16))
    mc.poke("vidSvMmu2", MMU2_ENTRY)
    mc.poke("vidSvNr69", 0)
    mc.poke("vidSvNr70", 0)
    ents = S("VID_STRM_HOT_ENT") + 1 if frag else 1
    mc.poke16("vidStrmEntryEnd", S("vidFilemapBuf") + 6 * ents)
    p3_poke(mc, "vidSpaScr3", 0)
    mc.sync()
    n = {"close": 0, "reopen": 0, "flush": 0, "reads": 0, "pos": 0}

    def rd(c):
        n["reads"] += 1
        if bad_read:
            c.a, c.fc = 5, 1
            return
        data = hdr if n["pos"] == 0 else b""
        n["pos"] += 1
        mc.load_phys(c.a * SLOT, bytes(data) + bytes(0x2000 - len(data)))
        c.b, c.c, c.fc = 0x20, 0, 0

    def ok(c):
        c.fc = 0

    def close(c):
        n["close"] += 1

    def reopen_(c):
        n["reopen"] += 1
        n["pos"] = 0
        c.fc = 0 if reopen else 1
        if not reopen:
            c.a = 5

    def save(c):
        mc.poke("savedMMU6", mc.mmu[6])

    def flush(c):
        n["flush"] += 1
        c.step()
    traps = {S("vid_stream_read"): vc.ret_trap(rd), S("vid_stream_close"): vc.ret_trap(close),
             S("vid_stream_open_body"): vc.ret_trap(reopen_), S("data_save"): vc.ret_trap(save),
             S("gfx_cache_free_banks"): flush}
    for name in ("vid_win_close", "vid_next_run", "vid_win_open", "vid_read_block"):
        traps[S(name)] = vc.ret_trap(ok)
    cpu = mc.run("vid_open_mem", traps=traps, budget=6_000_000)
    return cpu.b, n


def held(mc):
    """The banks the open holds: the ring list, the audio bank, the third screen's five."""
    out = set(mc.mem[S("vidRingBanksC"):S("vidRingBanksC") + mc.peek("vidRingCntC")])
    if mc.peek("vidAudBankC"):
        out.add(mc.peek("vidAudBankC"))
    s3 = p3_peek(mc, "vidSpaScr3")
    if s3:
        out |= set(range(s3, s3 + 5))
    return out


def want_table(before, freed, used):
    t = bytearray(before)
    for b in freed:
        t[b] = S("BT_FREE")
    for b in used:
        t[b] = S("BT_USED")
    return bytes(t)


def check_flushed_open(mc, b, n, before, cache, what, flags):
    if b != 0 or n["flush"] != 1 or n["reopen"] != 1 or not cache_empty(mc):
        raise Fail(f"{what}: B {b}, calls {n}, cache empty {cache_empty(mc)}")
    h = held(mc)
    if not h <= set(cache) or (flags == 0x73) != bool(p3_peek(mc, "vidSpaScr3")):
        raise Fail(f"{what}: the open holds {sorted(h)}, outside the freed cache banks or "
                   f"vidSpaScr3 {p3_peek(mc, 'vidSpaScr3')}")
    if bank_table(mc) != want_table(before, set(cache) - h, h):
        raise Fail(f"{what}: bank table after the open is not the cache freed less the open's "
                   f"{sorted(h)}")


def case_flush_succeeds():
    """Pool exhausted by picture-cache banks (48-111 all the cache's, nothing free): a raw
    ($13) and a sparse ($73) 320x256 open each refuse for want of a bank, the cache is emptied
    once, the file reopened once, and the open then succeeds (B = 0): the cache is empty
    (cursor 0, every slot and the stage empty), the banks it held are free except those the
    open now holds (ring bank 0, the audio bank, for sparse the third screen). A streamed
    delta clip whose ring cannot hold a frame (two free banks, verdict 3) is opened the same
    way."""
    cache = list(range(48, 112))
    for flags in (0x13, 0x73):
        mc = cache_machine((), cache)
        before = bank_table(mc)
        b, n = full_open(mc, header(flags))
        check_flushed_open(mc, b, n, before, cache, f"flags ${flags:02X}", flags)
    cache = list(range(50, 112))
    mc = cache_machine((48, 49), cache)
    before = bank_table(mc)
    b, n = full_open(mc, header(0x01), size=0x7C000)
    if b != 0 or n["flush"] != 1 or n["reopen"] != 1 or not cache_empty(mc) \
            or not mc.peek("vidRingCntC"):
        raise Fail(f"delta streamed: B {b}, calls {n}, cache empty {cache_empty(mc)}, ring "
                   f"{mc.peek('vidRingCntC')}")


def case_flush_third_screen():
    """Free banks but no five in a row (every fourth bank of 48-111 the cache's): the sparse
    open's ring and audio banks are found, its third screen is not, it is refused, the cache
    emptied, and the second open succeeds with the third screen in banks the cache held."""
    cache = list(range(48, 112, 4))
    free = [x for x in range(48, 112) if x not in cache]
    mc = cache_machine(free, cache)
    before = bank_table(mc)
    b, n = full_open(mc, header(0x73))
    s3 = p3_peek(mc, "vidSpaScr3")
    if b != 0 or n["flush"] != 1 or n["reopen"] != 1 or not cache_empty(mc) or not s3 \
            or not set(range(s3, s3 + 5)) & set(cache):
        raise Fail(f"third screen: B {b}, calls {n}, cache empty {cache_empty(mc)}, vidSpaScr3 "
                   f"{s3}")
    h = held(mc)
    if bank_table(mc) != want_table(before, cache, h):
        raise Fail(f"third screen: bank table is not the cache freed less the open's {sorted(h)}")


def case_flush_healthy():
    """An open that succeeds at once (raw and sparse, free banks 48-95, the cache holding
    96-111) leaves the cache exactly as it was, frees none of its banks, and neither reopens
    the file nor calls gfx_cache_free_banks."""
    cache = list(range(96, 112))
    for flags in (0x13, 0x73):
        mc = cache_machine(range(48, 96), cache)
        st = cache_state(mc)
        b, n = full_open(mc, header(flags))
        t = bank_table(mc)
        if b != 0 or n["flush"] or n["reopen"] or cache_state(mc) != st \
                or any(t[x] != S("BT_USED") for x in cache):
            raise Fail(f"healthy ${flags:02X}: B {b}, calls {n}, cache changed "
                       f"{cache_state(mc) != st}")


def case_flush_refused():
    """Pool exhausted by banks that are not the cache's (48-111 used, the cache holding one of
    them): the raw and sparse opens refuse with B = 2 after one flush and one reopen; no bank
    of either attempt stays claimed (the table is the first one with the cache's bank freed),
    the cache is empty. With an empty cache: B = 2, no flush, no reopen, the table unchanged.
    A file that does not reopen after the flush: B = 2, the cache empty."""
    for flags in (0x13, 0x73):
        mc = cache_machine((), [60], taken=[x for x in range(48, 112) if x != 60])
        before = bank_table(mc)
        b, n = full_open(mc, header(flags))
        if b != 2 or n["flush"] != 1 or n["reopen"] != 1 or not cache_empty(mc) \
                or bank_table(mc) != want_table(before, [60], ()) or held(mc):
            raise Fail(f"refused ${flags:02X}: B {b}, calls {n}, cache empty "
                       f"{cache_empty(mc)}, held {sorted(held(mc))}")
        mc = cache_machine((), (), taken=range(48, 112))
        before = bank_table(mc)
        b, n = full_open(mc, header(flags))
        if b != 2 or n["flush"] or n["reopen"] or bank_table(mc) != before:
            raise Fail(f"refused ${flags:02X}, empty cache: B {b}, calls {n}")
    mc = cache_machine((), list(range(48, 112)))
    b, n = full_open(mc, header(0x73), reopen=False)
    if b != 2 or n["flush"] != 1 or n["reopen"] != 1 or not cache_empty(mc) or held(mc):
        raise Fail(f"no reopen: B {b}, calls {n}, held {sorted(held(mc))}")


def case_flush_other():
    """Refusals that are not for memory, with the pool exhausted by the cache so a flush would
    be visible: a bad magic and the old sparse flags $33 (B = 1), a failed card read (B = 1)
    and a filemap past the hot copy (B = 4): the cache and the bank table are unchanged, no
    reopen, no flush."""
    cache = list(range(52, 112))
    bad = bytearray(header())
    bad[S("NXV2_OFF_MAGIC")] ^= 0xFF
    for what, hdr, kw, want in (("bad magic", bytes(bad), {}, 1),
                                ("flags $33", header(0x33), {}, 1),
                                ("card read", header(), {"bad_read": True}, 1),
                                ("filemap", header(), {"frag": True}, 4)):
        mc = cache_machine(range(48, 52), cache)
        st, before = cache_state(mc), bank_table(mc)
        b, n = full_open(mc, hdr, **kw)
        if b != want or n["flush"] or n["reopen"] or cache_state(mc) != st \
                or bank_table(mc) != before:
            raise Fail(f"{what}: B {b}, expected {want}; calls {n}, cache changed "
                       f"{cache_state(mc) != st}, table changed {bank_table(mc) != before}")


# ----- the picture a flush unstaged comes back at DISPLAY (no other host harness runs overlay2's
# picture paths: this one runs the real DISPLAY entry and gfx_load with esxDOS stubbed)

PIC_ROWS = 8


def pic_file(rows=PIC_ROWS):
    """A raw 320-wide NX2: the 512-byte palette, then rows x 320 pixel bytes."""
    return bytes(k & 0xFF for k in range(512)) + bytes((k * 7) & 0xFF for k in range(320 * rows))


def pend(mc):
    return mc.peek("gfxPendPic")


def esx_traps(mc, files, log):
    """esxDOS stubbed: files {name: bytes} open by exact name, reads served from them."""
    open_ = {}

    def cstr(a):
        s = ""
        while mc.mem[a]:
            s, a = s + chr(mc.mem[a]), a + 1
        return s

    def getsetdrv(c):
        c.a, c.fc = ord("C"), 0

    def fopen(c):
        name = cstr(c.ix)
        log.append(name)
        if name in files:
            h = len(open_) + 1
            open_[h] = [files[name], 0]
            c.a, c.fc = h, 0
        else:
            c.a, c.fc = 5, 1

    def fread(c):
        data, pos = open_[c.a]
        n = min(c.b << 8 | c.c, len(data) - pos)
        mc.mem[c.ix:c.ix + n] = data[pos:pos + n]
        open_[c.a][1] = pos + n
        c.b, c.c, c.fc = n >> 8, n & 0xFF, 0

    def fclose(c):
        c.fc = 0
    return {S("esx_getsetdrv"): vc.ret_trap(getsetdrv), S("esx_fopen"): vc.ret_trap(fopen),
            S("esx_fread"): vc.ret_trap(fread), S("esx_fclose"): vc.ret_trap(fclose)}


def display(mc, files=None):
    """DISPLAY 0 (h_display, B = 0) on overlay2 to the draw: gfx_rows_blit or gfx_blit_pos ends it
    as "drawn" (the stage it draws), gfx_pos_consume as "empty". -> (end, gfx_load entries,
    names opened)."""
    mapnr(mc, 7, S("OVL2_PAGE"))
    mapnr(mc, 6, 12)
    got, n, names = [], {"load": 0}, []
    traps = esx_traps(mc, files or {}, names)

    def end(what):
        def t(c):
            got.append((what, mc.peek("stagedPic"), mc.peek("stagedEntry")))
            c.pc = RET
        return t

    def load(c):
        n["load"] += 1
        c.step()
    traps.update({S("spr_stop_all"): vc.ret_trap(lambda c: None), S("gfx_load"): load,
                  S("gfx_rows_blit"): end("drawn"), S("gfx_blit_pos"): end("drawn"),
                  S("gfx_pos_consume"): end("empty")})
    mc.run("h_display", traps=traps, b=0, budget=6_000_000)
    return got[0], n["load"], names


def staged_entry(mc):
    """(picture, count, height) of the staged cache entry, None when nothing is staged."""
    e = mc.peek("stagedEntry")
    if e == S("GFX_EMPTY"):
        return None
    a = S("gfxCache") + e * S("GFX_ENTRY_SIZE")
    return mc.mem[a], mc.mem[a + 2], mc.mem[a + 4]


def flushed(flags=0x73, staged=True, free=(), cache=range(48, 112), taken=(), pending=0):
    """A machine after an open that flushed the picture cache (picture 1 staged unless not
    staged; gfxPendPic preset to pending). -> (mc, B)."""
    mc = cache_machine(free, list(cache), taken)
    if not staged:
        mc.poke("stagedPic", S("GFX_EMPTY"))
        mc.poke("stagedEntry", S("GFX_EMPTY"))
    mc.poke("gfxPendPic", pending)
    b, n = full_open(mc, header(flags))
    if n["flush"] != 1:
        raise Fail(f"the open did not flush: B {b}, calls {n}")
    return mc, b


def case_pend_back():
    """PICTURE 1 staged, a sparse open that succeeds after a flush: gfxPendPic = 2 (picture
    + 1), nothing staged. DISPLAY then loads 001.NX2 through gfx_load once and draws picture 1
    (a cache entry of one bank, 8 rows); gfxPendPic 0. The same after a flush whose second
    attempt is refused (B = 2): the picture comes back at DISPLAY."""
    for what, kw, want_b in (("opened", {}, 0),
                             ("refused twice", {"cache": [60], "taken": [x for x in range(48, 112)
                                                                         if x != 60]}, 2)):
        mc, b = flushed(**kw)
        if b != want_b or pend(mc) != 2 or mc.peek("stagedPic") != S("GFX_EMPTY"):
            raise Fail(f"{what}: B {b}, gfxPendPic {pend(mc)}, stagedPic {mc.peek('stagedPic')}")
        got, loads, names = display(mc, {"001.NX2": pic_file()})
        if got[:2] != ("drawn", 1) or loads != 1 or staged_entry(mc) != (1, 1, PIC_ROWS) \
                or pend(mc) or "001.NX2" not in names:
            raise Fail(f"{what}: DISPLAY ended {got}, {loads} loads, entry {staged_entry(mc)}, "
                       f"gfxPendPic {pend(mc)}, opened {names}")


def case_pend_none():
    """A flush with nothing staged records nothing (gfxPendPic stays 0) and keeps an earlier
    flush's pending picture (5 stays 5); DISPLAY with nothing pending loads nothing and finds
    nothing staged."""
    mc, _ = flushed(staged=False)
    if pend(mc):
        raise Fail(f"nothing staged: gfxPendPic {pend(mc)}")
    got, loads, names = display(mc, {"001.NX2": pic_file()})
    if got[0] != "empty" or loads or names:
        raise Fail(f"nothing pending: DISPLAY ended {got}, {loads} loads, opened {names}")
    mc, _ = flushed(staged=False, pending=5)
    if pend(mc) != 5:
        raise Fail(f"an earlier pending picture: gfxPendPic {pend(mc)}, expected 5")


def case_pend_noflush():
    """An open that needs no flush leaves gfxPendPic 0; DISPLAY never enters gfx_load and draws
    the staged picture 1 from the cache as before."""
    mc = cache_machine(range(48, 96), list(range(96, 112)))
    b, n = full_open(mc, header(0x73))
    if b or n["flush"] or pend(mc):
        raise Fail(f"healthy open: B {b}, calls {n}, gfxPendPic {pend(mc)}")
    got, loads, names = display(mc)
    if got[:3] != ("drawn", 1, 0) or loads or names:
        raise Fail(f"no flush: DISPLAY ended {got}, {loads} loads, opened {names}")


def case_pend_picture():
    """A new PICTURE (h_picture, B = 7) clears gfxPendPic before gfx_load starts; a later
    DISPLAY then has nothing pending."""
    mc, _ = flushed()
    mapnr(mc, 7, S("OVL2_PAGE"))
    seen = []

    def load(c):
        seen.append((c.a, pend(mc)))
        c.pc = RET
    mc.run("h_picture", traps={S("spr_stop_all"): vc.ret_trap(lambda c: None),
                               S("gfx_load"): load}, b=7)
    if seen != [(7, 0)]:
        raise Fail(f"PICTURE 7: gfx_load entered with (A, gfxPendPic) {seen}, expected [(7, 0)]")


PEND_FILES = {"001.NX2": pic_file()}


def run_site(mc, name, page, regs):
    if page:
        mapnr(mc, 7, S(page))
    noop = vc.ret_trap(lambda c: None)
    mc.run(name, traps={S("spr_stop_all"): noop, S("cyc_stop"): noop, S("kb_flush"): noop,
                        S("spr_boot_init"): noop}, **regs)


def parity(name, page=None, regs=None):
    """Picture 1 staged, then the site, then DISPLAY: once with no video (the cache intact)
    and once after a flushing open. -> ((end, picture) without, with the flush, gfxPendPic
    after the site, gfx_load entries with the flush)."""
    mc = cache_machine(range(48, 96), list(range(96, 112)))
    run_site(mc, name, page, regs or {})
    plain, _, _ = display(mc, PEND_FILES)
    mc, _ = flushed()
    run_site(mc, name, page, regs or {})
    after = pend(mc)
    got, loads, _ = display(mc, PEND_FILES)
    return plain[:2], got[:2], after, loads


def case_pend_restart():
    """Parity: RESTART (h_restart, condact 117, every move) leaves the stage as it is today,
    so it leaves the pending picture too: PICTURE 1, a flushing video, RESTART, DISPLAY shows
    picture 1, as without the video."""
    plain, got, after, loads = parity("h_restart", "OVL0_PAGE")
    if plain != ("drawn", 1) or got != plain or after != 2 or loads != 1:
        raise Fail(f"RESTART: without the flush {plain}, with it {got}, gfxPendPic after RESTART "
                   f"{after}, {loads} loads")


def case_pend_walker():
    """Parity: game start, same-part LOAD and RAMLOAD clear only the transient buffer state
    (gfx_drawtarget_clear) and leave the stage, so the pending picture stays: DISPLAY shows
    picture 1 with and without the flush."""
    plain, got, after, loads = parity("gfx_drawtarget_clear", None, {"a": 0})
    if plain != ("drawn", 1) or got != plain or after != 2 or loads != 1:
        raise Fail(f"game start / LOAD / RAMLOAD: without the flush {plain}, with it {got}, "
                   f"gfxPendPic {after}, {loads} loads")


def case_pend_part():
    """Parity: a part switch empties the cache and the stage (gfx_cache_free_banks), so it
    cancels the pending picture: DISPLAY finds nothing staged with and without the flush."""
    plain, got, after, loads = parity("gfx_cache_free_banks", "OVL0_PAGE")
    if plain[0] != "empty" or got[0] != "empty" or after or loads:
        raise Fail(f"part switch: without the flush {plain}, with it {got}, gfxPendPic {after}, "
                   f"{loads} loads")


def case_pend_boot():
    """Boot, cold or a warm re-entry, empties the cache (gfx_cache_reset) and rebuilds the
    bank table (bank_table_init), which clears gfxPendPic."""
    mc = cache_machine((), list(range(48, 64)))
    mc.poke("gfxPendPic", 2)
    run_site(mc, "bank_table_init", None, {})
    if pend(mc):
        raise Fail(f"boot: gfxPendPic {pend(mc)}, expected 0")


def case_pend_fails():
    """The deferred load fails quietly: with no file DISPLAY loads once, finds nothing staged
    (as for an empty stage), gfxPendPic 0; with a compressed file and no free bank (no fallback
    for a compressed picture) the same, every bank as it was."""
    mc, _ = flushed()
    got, loads, names = display(mc, {})
    if got[0] != "empty" or loads != 1 or pend(mc) or mc.peek("stagedPic") != S("GFX_EMPTY"):
        raise Fail(f"no file: DISPLAY ended {got}, {loads} loads, gfxPendPic {pend(mc)}")
    mc, _ = flushed()
    t = S("bankTable")
    for x in range(S("BANK_TABLE_SIZE")):
        if mc.mem[t + x] == S("BT_FREE"):
            mc.mem[t + x] = S("BT_USED")
    before = bank_table(mc)
    got, loads, names = display(mc, {"001.NX2.ZX0": pic_file()})
    if got[0] != "empty" or loads != 1 or pend(mc) or bank_table(mc) != before:
        raise Fail(f"no bank: DISPLAY ended {got}, {loads} loads, gfxPendPic {pend(mc)}, table "
                   f"changed {bank_table(mc) != before}, opened {names}")


# --------------------------------------------------------------------------- session room (task 6)

def p3_addr(name):
    return S("VID_PAGE3") * SLOT + S(name) - 0xE000


def p3_peek(mc, name, n=1):
    mc.sync()
    return int.from_bytes(mc.phys[p3_addr(name):p3_addr(name) + n], "little")


def p3_poke(mc, name, v):
    mc.load_phys(p3_addr(name), bytes([v]))


def spa_peek(mc, name, n=1):
    mc.sync()
    a = S("SPA_PAGE") * SLOT + S(name) - 0xC000
    return int.from_bytes(mc.phys[a:a + n], "little")


def copper(nrlog):
    """(mode, words) after the copper writes in nrlog: the NR $62 mode (None: unwritten) and
    the RAM words written through NR $63 (an NR $60 write fails)."""
    addr, mode, msb, ram = 0, None, 0, {}
    for n, v in nrlog:
        if n == 0x60:
            raise Fail("an NR $60 write")
        if n == 0x61:
            addr = addr & 0x700 | v
        elif n == 0x62:
            mode, addr = v >> 6, addr & 0xFF | (v & 7) << 8
        elif n == 0x63:
            if addr & 1:
                ram[addr >> 1] = msb << 8 | v
            else:
                msb = v
            addr = (addr + 1) & 0x7FF
    return mode, ram


def run_fail(mc):
    """The open's .fail cluster to its return, vid_stream_close a no-op. MMU7 = VID_PAGE2."""
    mapnr(mc, 7, S("VID_PAGE2"))
    return mc.run("nxv2_open_body.fail", traps={S("vid_stream_close"): vc.ret_trap(lambda c: None)},
                  b=2)


def scr_alloc(free):
    """vid_spa_scr_alloc on a pool of free banks. -> (CF, vidSpaScr3, table before, after)."""
    mc = machine()
    set_pool(mc, free)
    before = bank_table(mc)
    mapnr(mc, 7, S("VID_PAGE3"))
    p3_poke(mc, "vidSpaScr3", 0)
    cpu = mc.run("vid_spa_scr_alloc")
    return cpu.fc, p3_peek(mc, "vidSpaScr3"), before, bank_table(mc)


def case_scr_allocated():
    """vid_spa_scr_alloc takes the highest five consecutive free banks at or below SPA_SCR_MAX
    (107), down to BANK_EXP_FIRST: banks 48-111 free gives 103-107; with 104 used, 99-103;
    only 48-52 free, 48; the first in vidSpaScr3, the five BT_USED, nothing else changed."""
    exp = range(48, 112)
    for free, first in ((exp, 103), ([b for b in exp if b != 104], 99), (range(48, 53), 48)):
        fc, got, before, after = scr_alloc(set(free))
        want = bytearray(before)
        want[first:first + 5] = bytes([S("BT_USED")]) * 5
        if fc or got != first or after != bytes(want):
            raise Fail(f"free {min(free)}-{max(free)} ({len(free)}): CF {fc}, vidSpaScr3 {got}, "
                       f"expected {first}; table changed at "
                       f"{[b for b in range(len(after)) if after[b] != want[b]]}")


def case_scr_refused():
    """No five free banks in a row (every fifth bank used, or the free run above 107, or only
    pool B free): vid_spa_scr_alloc sets CF and writes nothing; a sparse open with such a
    pool fails with B = 2, and after the .fail cluster no bank is BT_USED that was not and
    vidSpaScr3 is 0."""
    for free in ({b for b in range(48, 112) if b % 5}, set(range(104, 112)) | {48, 49, 50, 51},
                 set(range(38, 48))):
        fc, got, before, after = scr_alloc(free)
        if not fc or got or after != before:
            raise Fail(f"free {sorted(free)[:6]}...: CF {fc}, vidSpaScr3 {got}, "
                       f"table changed {after != before}")
        mc = machine()
        set_pool(mc, free)
        before = bank_table(mc)
        v = stage(mc, header(), 320, 256)
        run_fail(mc)
        if v != 2 or bank_table(mc) != before or p3_peek(mc, "vidSpaScr3"):
            raise Fail(f"free {sorted(free)[:6]}...: the open's verdict {v}, expected 2; table "
                       f"changed {bank_table(mc) != before}, vidSpaScr3 "
                       f"{p3_peek(mc, 'vidSpaScr3')}")


def case_scr_freed():
    """A sparse open takes 103-107 (vidSpaScr3 103). The open's .fail cluster and the restore
    body each give them back (BT_FREE, vidSpaScr3 0); a second run of either changes no bank
    and no cell."""
    for how in ("fail", "restore"):
        mc = machine()
        v = stage(mc, header(), 320, 256)
        t = bank_table(mc)
        if v is not None or p3_peek(mc, "vidSpaScr3") != 103 \
                or t[103:108] != bytes([S("BT_USED")]) * 5:
            raise Fail(f"{how}: the open B {v}, vidSpaScr3 {p3_peek(mc, 'vidSpaScr3')}, "
                       f"banks 103-107 {list(t[103:108])}")
        for k in range(2):
            if how == "fail":
                run_fail(mc)
            else:
                vc.restore_body(mc)
            t2 = bank_table(mc)
            want = bytearray(t)
            want[103:108] = bytes([S("BT_FREE")]) * 5
            if t2 != bytes(want) or p3_peek(mc, "vidSpaScr3"):
                raise Fail(f"{how}, run {k + 1}: banks 103-107 {list(t2[103:108])}, others "
                           f"changed {[b for b in range(len(t2)) if t2[b] != want[b]]}, "
                           f"vidSpaScr3 {p3_peek(mc, 'vidSpaScr3')}")


class RasterNr(dict):
    """Next registers with NR $1E/$1F the raster line of a RasterMachine."""

    def __init__(self, mc):
        super().__init__()
        self.mc = mc

    def get(self, n, default=0):
        if n in (0x1E, 0x1F):
            v = self.mc.line()
            return v >> 8 if n == 0x1E else v & 0xFF
        return dict.get(self, n, default)


class RasterMachine(RawMachine):
    """The DMA machine (vidraw_contract.dma_machine) with a raster: lines of line_t T, each
    instruction STEP_T T. frameCounter does not step."""
    STEP_T = 8

    def __init__(self, lines, line_t):
        super().__init__(SYMS)
        self.lines, self.line_t = lines, line_t
        self.nr = RasterNr(self)
        self.dma, self.trace, self.dac = vc.Dma(), [], []

    def line(self):
        return self.cpu.steps * self.STEP_T // self.line_t % self.lines


SPA_ZERO = ("spaIdx", "spaPend", "spaPendPal", "spaNoCop")
SPA_DBG = ("spaWScr", "spaWPal", "spaTo", "spaSwDir", "spaSwCop", "spaSwNext")
NR64, NR7F, SCR3, BACK, FRONT = 0x22, 0x5A, 103, 30, 9


def hw_session(lines, line_t, h, ch, mono_dma=1, timing=0):
    """vid_run_l2setup_body for a sparse h-row clip of ch channels (mono through the DMA when
    mono_dma) on a raster of lines x line_t; NR $64, $7F and $62 hold earlier values, SPA_PAGE
    $A5 throughout. -> the machine (MMU7 = VID_PAGE)."""
    mc = RasterMachine(lines, line_t)
    vc.set_table(mc)
    vc.snd_open(mc, 1, ch, mono_dma if ch == 1 else None)
    mc.map(7, S("VID_PAGE2"))
    y1 = (256 - h) // 2
    mc.poke("vidP_Sparse", 1)
    mc.poke("vidP_ClipY1", y1)
    mc.poke("vidP_ClipY2", y1 + h - 1)
    mc.map(7, S("VID_PAGE"))
    p3_poke(mc, "vidSpaScr3", SCR3)
    mc.poke("l2BackBank", BACK)
    mc.poke("l2FrontBank", FRONT)
    sp_ = S("SPA_PAGE")
    mc.load_phys(sp_ * SLOT, bytes([0xA5]) * SLOT)
    mc.nr.update({0x64: NR64, 0x7F: NR7F, 0x62: 0x40})
    mc.nrlog = []
    vc.l2setup(mc, timing)
    return mc


def want_early(lines, h, path, tc=112):
    """E by the player's rule: G lines of 1824 T (L = 311) or 1792 T, over 8 TC T a stereo
    byte (path 0), 16 TC a CTC mono byte (path 1), 32 ((TC + 1) >> 1) + 8 a DMA byte (path 2)."""
    g = lines - sw.Window(h, sw.Raster(lines, 1824, 248, 8, 700)).length
    lt = 1824 if lines == 311 else 1792
    tb = (8 * tc, 16 * tc, 32 * ((tc + 1) >> 1) + 8)[path]
    return g * lt // tb - 1


def case_hw_on_off():
    """vid_run_l2setup_body for a sparse clip: the copper stopped (NR $62 = 0) with a HALT at
    index 0; NR $64 and NR $7F saved (vidSvNr64, vidSvNr7F, vidSvSpa 1) and set 0; spaLines the
    raster's L (311, 312, 264); spaBot, spaTop, spaTopM as nxv2switch.Window for h 256 and 136;
    spaEarly as nxv2switch.early_bytes for h 256 and 136, stereo and DMA mono, on the bench
    raster, and by the same rule elsewhere; spaScr (l2BackBank, vidSpaScr3, l2FrontBank), spaIdx,
    spaPend, spaPendPal, spaNoCop 0, spaFirst 1, the DEBUG counters 0; MMU6 back to 12. Then the
    restore body: the copper stopped with a HALT at 0 and NR $64, NR $7F back before its NR $12
    write, vidSvSpa 0; a second restore body writes none of NR $60-$64 or $7F."""
    runs = [(311, 1824, h, ch, path) for h in (256, 136) for ch, path in ((2, 0), (1, 2))]
    runs += [(311, 1824, 256, 1, 1), (312, 1792, 256, 2, 0), (264, 1792, 136, 2, 0),
             (264, 1792, 256, 1, 2)]
    for lines, lt, h, ch, path in runs:
        what = f"L {lines}, h {h}, sound path {path}"
        mc = hw_session(lines, lt, h, ch, mono_dma=int(path == 2))
        mode, ram = copper(mc.nrlog)
        sv = (p3_peek(mc, "vidSvNr64"), p3_peek(mc, "vidSvNr7F"), p3_peek(mc, "vidSvSpa"))
        if mode != 0 or ram.get(0) != S("CU_HALT") or (mc.nr.get(0x64), mc.nr.get(0x7F)) != (0, 0) \
                or sv != (NR64, NR7F, 1) or mc.mmu[6] != 12:
            raise Fail(f"{what}: copper mode {mode}, word 0 {ram.get(0)}, NR $64 "
                       f"{mc.nr.get(0x64)}, NR $7F {mc.nr.get(0x7F)}, saved {sv}, MMU6 {mc.mmu[6]}")
        w = sw.Window(h, sw.Raster(lines, lt, 248, 8, 700))
        early = sw.early_bytes(h, "stereo" if path == 0 else "mono") \
            if lines == 311 and path != 1 else want_early(lines, h, path)
        if lines == 311 and path != 1 and early != want_early(lines, h, path):
            raise Fail(f"{what}: the rule gives {want_early(lines, h, path)}, early_bytes {early}")
        got = {n: spa_peek(mc, n, 2) for n in ("spaLines", "spaBot", "spaTop", "spaTopM",
                                               "spaEarly")}
        want = {"spaLines": lines, "spaBot": w.bot_c, "spaTop": w.top_c, "spaTopM": w.topm,
                "spaEarly": early}
        if got != want:
            raise Fail(f"{what}: {got}, expected {want}")
        cells = {n: spa_peek(mc, n) for n in SPA_ZERO + ("spaFirst",)}
        cells["spaScr"] = tuple(mc.phys[S("SPA_PAGE") * SLOT + S("spaScr") - 0xC000:][:3])
        dbg_ = {n: spa_peek(mc, n, 2) for n in SPA_DBG if n in SYMS}
        if cells != dict({n: 0 for n in SPA_ZERO}, spaFirst=1, spaScr=(BACK, SCR3, FRONT)) \
                or any(dbg_.values()):
            raise Fail(f"{what}: cells {cells}, counters {dbg_}")
        if (lines, h, path) != (311, 256, 0):
            continue
        mc.nrlog = []
        vc.restore_body(mc)
        log = list(mc.nrlog)
        n12 = [k for k, (n, _) in enumerate(log) if n == 0x12]
        hw = [k for k, (n, _) in enumerate(log) if 0x60 <= n <= 0x64 or n == 0x7F]
        mode, ram = copper(log)
        if not n12 or not hw or max(hw) > n12[0] or mode != 0 or ram.get(0) != S("CU_HALT") \
                or (mc.nr.get(0x64), mc.nr.get(0x7F)) != (NR64, NR7F) \
                or p3_peek(mc, "vidSvSpa"):
            raise Fail(f"restore body: hardware writes at {hw}, NR $12 at {n12[:1]}, copper "
                       f"mode {mode}, word 0 {ram.get(0)}, NR $64 {mc.nr.get(0x64)}, NR $7F "
                       f"{mc.nr.get(0x7F)}, vidSvSpa {p3_peek(mc, 'vidSvSpa')}")
        mc.nrlog = []
        vc.restore_body(mc)
        again = [(n, v) for n, v in mc.nrlog if 0x60 <= n <= 0x64 or n == 0x7F]
        if again:
            raise Fail(f"a second restore body wrote {again}")


def hw_writes(log):
    return [(n, v) for n, v in log if 0x60 <= n <= 0x64 or n == 0x7F]


def case_raw_no_copper():
    """A raw (flags $13) open, a refused open's .fail cluster, l2setup and the restore body of a
    raw and of a delta (not raw) session write none of NR $60-$64 or $7F."""
    mc = machine()
    if stage(mc, header(0x13), 320, 256) is not None:
        raise Fail("the $13 open failed")
    if hw_writes(mc.nrlog):
        raise Fail(f"the raw open wrote {hw_writes(mc.nrlog)}")
    mc.nrlog = []
    run_fail(mc)
    if hw_writes(mc.nrlog):
        raise Fail(f"the .fail cluster wrote {hw_writes(mc.nrlog)}")
    for raw in (1, 0):
        mc = vc.dma_machine()
        vc.set_table(mc)
        vc.snd_open(mc, raw, 2)
        mc.nrlog = []
        vc.l2setup(mc)
        vc.restore_body(mc)
        if hw_writes(mc.nrlog):
            raise Fail(f"{'raw' if raw else 'delta'} session wrote {hw_writes(mc.nrlog)}")


# --------------------------------------------------------------------------- all-full rates

ALLFULL_N = 39                      # source frames: 40 sections with the opening one
ALLFULL_PAINT_TOL = 1000            # T: a section's paint and glue against its target
ALLFULL_LAG = 4                     # bytes: a release past the first section's lag
ALLFULL_APART = 3                   # pictures whose return may be a step 3 pass apart
_ALLFULL = {}


def allfull_tl(fps, form, scene_of):
    """nxv2enc.sparse_timeline(all_full=True) of 320x256 random frames, one scene id a frame."""
    key = ("tl", fps, form, tuple(scene_of))
    if key not in _ALLFULL:
        rng = np.random.default_rng(len(scene_of))
        frames = rng.integers(0, 256, (len(scene_of), 256, 320, 3), dtype=np.uint8)
        _ALLFULL[key] = nxv2enc.sparse_timeline(frames, np.asarray(scene_of), form, fps=fps,
                                                all_full=True)
    return _ALLFULL[key]


def allfull_buf(tl, hdr_fps=None):
    """The file _encode_sparse writes for tl, each section's sound distinct; the header's
    fps x 10 from hdr_fps when given."""
    ch = 2 if tl.form == "stereo" else 1
    _r, _n, real, padded = nxv2enc.audio_layout(tl.fps, ch, raw=True)
    snd = bytes((j * 11 + j // 997 + 1) & 0x7F for j in range(tl.frames * real))
    cap = nxv2enc.raw_layout(320, 256, 320)["cap_blocks"]
    hdr = nxv2enc.pack_header(width=320, height=256, fps=hdr_fps or tl.fps, channels=ch,
                              arate=15625, frame_count=tl.frames, audio_bytes_per_frame=real,
                              ring_start_margin_blocks=cap, per_frame_cap_blocks=cap,
                              raw_width=320, flags=0x13, sparse=True)
    return hdr + b"".join(nxv2enc.sparse_sections(tl, snd, real, padded))


def paced_labels():
    return {S("vid_run.frameloop"): ("loop", None), S("vid_run.paced"): ("paced", None),
            S("vid_run.rclamp"): ("rclamp", None)}


def paint_t(r):
    """{section: T from its release (vid_run.paced) to spa_post}."""
    t0, out = {}, {}
    for name, s, now, _c in r["marks"]:
        if name == "paced":
            t0.setdefault(s, now)
        elif name == "spa_post" and s in t0:
            out.setdefault(s, now - t0[s])
    return out


def glue_t(r):
    """{section: T from its return to the frame loop to the next section's .frameloop}: the
    sound staging and pump, the key check, which SparseClock counts in a picture's work."""
    marks = [(n, s, t) for n, s, t, _c in r["marks"] if n in ("dec_ret", "loop")]
    out = {}
    for (n, s, t), (n2, s2, t2) in zip(marks, marks[1:]):
        if n == "dec_ret" and n2 == "loop" and s2 == s + 1:
            out.setdefault(s, t2 - t)
    return out


def machine_paint(fps, form):
    """{kind: paint_t, "glue": glue_t} of an undelayed kind 1 and kind 0 section on the
    clocked machine."""
    key = ("paint", fps, form)
    if key not in _ALLFULL:
        tl = allfull_tl(fps, form, (0, 0, 0))
        buf = allfull_buf(tl)
        kw, _tpb = form_session(form)
        mc, card, info = spa_session(buf, 320, 256, **kw)
        labels = cost_labels(mc)
        labels.update(paced_labels())
        r = spa_run(mc, card, info, stop_loops=999, extra=labels)
        p = paint_t(r)
        _ALLFULL[key] = {1: p[1], 0: p[2], "glue": glue_t(r)[2]}
    return _ALLFULL[key]


def allfull_run(fps, form, scene_of, extra=None, hdr_fps=None, poke=None):
    """allfull_tl's clip through vid_run on the clock, each picture's paint_t + glue_t made
    the timeline's end - start by a delay, plus extra {section: T}; poke(mc)
    after the open; cost_labels and vid_run.paced / .rclamp recorded. Cached without extra or
    poke. -> dict(tl, buf, mc, card, info, r, kinds, model)."""
    tl = allfull_tl(fps, form, scene_of)
    buf = allfull_buf(tl, hdr_fps)
    key = ("run", fps, form, tuple(scene_of), buf[:512])
    if extra is None and poke is None and key in _ALLFULL:
        return _ALLFULL[key]
    mp = machine_paint(fps, form)
    kw, _tpb = form_session(form)
    mc, card, info = spa_session(buf, 320, 256, **kw)
    if poke:
        poke(mc)
    delays, model = {}, {}
    for i, s in enumerate(tl.sections):
        if s.kind != sps.KIND_NONE:
            # the machine's own T stands where it is the longer (unarmed, no card waits)
            own = mp[s.kind] + mp["glue"]
            model[i] = max(int(round(s.end - s.start)), own)
            if own > 1.005 * (s.end - s.start):
                raise Fail(f"{fps} {form}: section {i} machine paint {own} T, model "
                           f"{s.end - s.start:.0f}")
            delays[i] = model[i] - own + (extra or {}).get(i, 0)
    labels = cost_labels(mc)
    labels.update(paced_labels())
    r = spa_run(mc, card, info, stop_loops=999, delays=delays, extra=labels)
    out = dict(tl=tl, buf=buf, mc=mc, card=card, info=info, r=r, model=model,
               kinds=tuple(s.kind for s in tl.sections))
    if extra is None and poke is None:
        _ALLFULL[key] = out
    return out


def check_allfull_steady(fps, form):
    """A steady all-full clip at fps (ALLFULL_N full pictures, one scene) with the model's
    paint times: the model leaves nothing out and has no late picture; the player shows every
    picture (check_switches: outside rows y1..y2, one a window, three screens), each against
    its due point (check_timing); no under-run, no SLIP, no vid_run.paced clamp of vidPaceRem,
    no release later than the first's lag plus ALLFULL_LAG bytes; each section's paint and
    glue its target; SwitchModel agrees on how, the write (AGREE_S) and the return
    (AGREE_RET, or one step 3 pass for at most ALLFULL_APART pictures)."""
    what = f"{fps} {form}"
    x = allfull_run(fps, form, (0,) * ALLFULL_N)
    tl, mc, info, r, buf, kinds = (x[k] for k in ("tl", "mc", "info", "r", "buf", "kinds"))
    if kinds != (3, 1) + (0,) * (ALLFULL_N - 1) or tl.late or tl.left_out:
        raise Fail(f"{what}: model kinds {kinds}, late {tl.late}, left out {tl.left_out}")
    if r["why"] is None or r["why"][0] != "vid_run.restore" or x["card"].pos != len(
            x["card"].stream) or r["urun"]:
        raise Fail(f"{what}: ended {r['why']}, card at {x['card'].pos}, {r['urun']} under-runs")
    check_switches(mc, r, info, ref_pictures(buf), what)
    check_timing(mc, r, info, kinds, what)
    check_counts(mc, r, kinds, info["nsec"], what)
    names = [m[0] for m in r["marks"]]
    if names.count("rclamp") or names.count("paced") < info["nsec"] - 1:
        raise Fail(f"{what}: vid_run.paced {names.count('paced')} times, clamped "
                   f"{names.count('rclamp')}")
    p, g = paint_t(r), glue_t(r)
    off = {s: (p[s] + g[s], t) for s, t in x["model"].items() if s in g
           and abs(p[s] + g[s] - t) > ALLFULL_PAINT_TOL}
    if off or len(g) < ALLFULL_N - 1:
        raise Fail(f"{what}: paint + glue (machine, model) T {dict(list(off.items())[:4])}")
    a = info["real"]
    lag = {s: c - (s - 1) * a for name, s, _t, c in r["marks"] if name == "paced" and s > 0}
    lag = [lag[s] for s in sorted(lag)]
    if max(lag) > lag[0] + ALLFULL_LAG:
        raise Fail(f"{what}: releases drift: bytes past (g - 1) periods {lag}")
    k = (nxv2enc.sparse_form_k(nxv2enc.SPARSE_K, form) if pinned_image()
         else player_costs(form))
    out, rows = walk_sections(mc, r, kinds, info)
    rows = model_rows((mc, info, r, out, rows), k)
    hows = {h: sum(y[3] == h for y in rows) for h in ("direct", "copper", "next")}
    # a due read can land one step 3 pass apart (the read phase; the first picture's
    # passes are shorter, the stop key unarmed): its return then differs by that pass
    apart = [y for y in rows if abs(y[5] - y[6]) > AGREE_RET
             and abs(abs(y[5] - y[6]) - k["poll_t"]) <= AGREE_RET]
    print(f"    {what}: {len(rows)} pictures {hows}, write within "
          f"{max(abs(y[1] - y[2]) for y in rows):.0f} T, return within "
          f"{max(abs(y[5] - y[6]) for y in rows if y not in apart):.0f} T, "
          f"{len(apart)} a pass apart {[(y[0], round(y[5] - y[6])) for y in apart]}")
    bad = [y for y in rows if y[3] != y[4] or abs(y[1] - y[2]) > AGREE_S
           or (abs(y[5] - y[6]) > AGREE_RET and y not in apart)]
    if bad or len(rows) < ALLFULL_N - 1 or len(apart) > ALLFULL_APART:
        raise Fail(f"{what}: {len(rows)} pictures, disagreements (section, machine s, model s, "
                   f"how, model how, machine ret, model ret): {bad[:4]}")


def case_allfull_stereo():
    """320x256 all-full at 18.92 fps stereo: check_allfull_steady."""
    check_allfull_steady(18.92, "stereo")


def case_allfull_mono():
    """320x256 all-full at 20.27 fps mono (the DMA path): check_allfull_steady."""
    check_allfull_steady(20.27, "mono")


def case_allfull_cut_pair():
    """Scene cuts on consecutive frames at 18.92 stereo with the model's paint times: the
    one-frame opening scene is left out (kinds 3, 3, 1, 0, 0), so no palette wait; no NR $40,
    $41, $43, $44 write by the CPU while a palette-carrying program is armed; every switch
    invariant holds; DEBUG spaWPal 0, SLIP 0."""
    x = allfull_run(18.92, "stereo", (0, 1, 1, 1))
    mc, r, info, buf, tl = x["mc"], x["r"], x["info"], x["buf"], x["tl"]
    waits = [i for i, s in enumerate(tl.sections) if s.wait_pal > 0]
    if x["kinds"] != (3, 3, 1, 0, 0) or tl.left_out != 1 or waits:
        raise Fail(f"cut pair: model kinds {x['kinds']}, left out {tl.left_out}, palette "
                   f"waits at {waits}")
    sws = check_switches(mc, r, info, ref_pictures(buf), "cut pair")
    check_counts(mc, r, x["kinds"], info["nsec"], "cut pair")
    armed = []
    for tp, words in mc.progs:
        if cm.move(0x43, 0) >> 8 in [w >> 8 for w in words]:
            b = [w & 0xFF for w in words if w >> 8 == NR_L2_BANK][0]
            land = [t for t, v, *_ in sws if v == b and t > tp]
            armed.append((tp, land[0] if land else 1 << 60))
    for n, _v, _c, _s, t, src in mc.wlog:
        if src == "cpu" and n in PAL_NRS and any(a < t < b for a, b in armed):
            raise Fail(f"cut pair: NR ${n:02X} written by the CPU at {t} while a palette "
                       f"program was armed {armed}")
    if not armed or ("spaWPal" in SYMS and dbg(mc, "spaWPal") != 0):
        raise Fail(f"cut pair: {len(armed)} palette programs, spaWPal {dbg(mc, 'spaWPal')}")


def case_allfull_header_rate():
    """The 18.92 stereo clip with its header fps x 10 at 189 and at 250: identical NR $12
    changes (T, bank, writer), drain end and sound consumed."""
    runs = [allfull_run(18.92, "stereo", (0,) * ALLFULL_N, hdr_fps=f) for f in (18.9, 25.0)]
    off = nxv2enc.HDR_OFF_FPSX10
    a, b = (x["buf"] for x in runs)
    if (a[off], b[off]) != (189, 250) or a[:off] + a[off + 1:] != b[:off] + b[off + 1:]:
        raise Fail(f"header rate: fps bytes {a[off]}, {b[off]}, or the clips differ elsewhere")
    got = [([s[:3] for s in l2_switches(x["mc"])], x["r"]["restore_t"], x["r"]["consumed"])
           for x in runs]
    if not got[0][0] or got[0] != got[1]:
        d = next((i for i, (p, q) in enumerate(zip(got[0][0], got[1][0])) if p != q), None)
        raise Fail(f"header rate: {len(got[0][0])} and {len(got[1][0])} switches, first "
                   f"difference at {d}; drain {got[0][1:]} against {got[1][1:]}")


CASES = [
    (3, "installer entries", case_install),
    (3, "kq matches the reference", case_reference),
    (37, "kq legal lists (fuzz)", case_legal_fuzz),
    (37, "kq page op at the last page", case_last_page),
    (3, "kq stops at the sentinel", case_sentinel),
    (37, "kq entry cost", case_entry_cost),
    (3, "sound interrupt mid-decode", case_irq),
    (3, "alternate set untouched", case_alt),
    (3, "sparse open - accepted", case_open_accepted),
    (3, "sparse open - refused", case_open_refused),
    (3, "sparse open - no room refused", case_open_noroom),
    (3, "sparse pump - kind and count", case_pump),
    (3, "raw open - unchanged", case_raw_after_sparse),
    (4, "sparse frame - kinds", case_frame_kinds),
    (4, "sparse frame - heavy picture", case_frame_heavy),
    (4, "sparse frame - SLIP saturates", case_frame_slip_sat),
    (4, "sparse frame - no picture", case_frame_none),
    (4, "sparse frame - bad count", case_frame_bad_count),
    (4, "sparse frame - stop key in the wait", case_frame_stop_key),
    (5, "stop key - held from the start", case_key_held_start),
    (5, "stop key - armed by the release", case_key_release_arms),
    (5, "stop key - bounce does not arm", case_key_bounce),
    (5, "stop key - unarmed at clip start", case_key_clip_start),
    (5, "stop key - hold poll never arms", case_key_hold_poll),
    (36, "third screen - allocated", case_scr_allocated),
    (36, "third screen - no run refused", case_scr_refused),
    (36, "third screen - freed on every exit", case_scr_freed),
    (36, "session hardware - on and off", case_hw_on_off),
    (36, "raw session - no copper", case_raw_no_copper),
    (38, "switch - costs", case_switch_costs),
    (38, "switch - never in the picture rows", case_switch_rows),
    (38, "switch - one a window", case_switch_window),
    (38, "switch - on time", case_switch_on_time),
    (38, "switch - late picture deferred", case_switch_late),
    (38, "switch - next window", case_switch_next),
    (38, "switch - screen wait", case_switch_screen_wait),
    (38, "switch - three screens", case_switch_three),
    (38, "switch - palette at the switch", case_switch_palette),
    (38, "switch - palette wait", case_switch_palette_wait),
    (38, "switch - copper absent", case_switch_copper_absent),
    (38, "switch - stop key", case_switch_stop_key),
    (38, "switch - loop pass", case_frame_loop),
    (38, "switch - kind 3 while pending", case_switch_kind3_pending),
    (38, "switch - end of clip while pending", case_switch_end_pending),
    (38, "switch - other rasters", case_switch_other_rasters),
    (38, "switch - model agreement", case_switch_model),
    (40, "sparse costs - pinned to the player", case_costs_pinned),
    (39, "report - switch row", case_report_switch_row),
    (40, "cache flush - open succeeds after the flush", case_flush_succeeds),
    (40, "cache flush - third screen run", case_flush_third_screen),
    (40, "cache flush - not for a healthy open", case_flush_healthy),
    (40, "cache flush - still refused", case_flush_refused),
    (40, "cache flush - not for other failures", case_flush_other),
    (40, "cache flush - staged picture comes back at DISPLAY", case_pend_back),
    (40, "cache flush - nothing staged, nothing pending", case_pend_none),
    (40, "cache flush - no flush, DISPLAY loads nothing", case_pend_noflush),
    (40, "cache flush - new PICTURE cancels the pending one", case_pend_picture),
    (40, "cache flush - restart keeps the pending picture", case_pend_restart),
    (40, "cache flush - game start, LOAD and RAMLOAD keep it", case_pend_walker),
    (40, "cache flush - part switch cancels", case_pend_part),
    (40, "cache flush - boot clears it", case_pend_boot),
    (40, "cache flush - deferred load fails quietly", case_pend_fails),
    (54, "allfull - 18.92 stereo steady", case_allfull_stereo),
    (54, "allfull - 20.27 mono steady", case_allfull_mono),
    (54, "allfull - cut pair", case_allfull_cut_pair),
    (54, "allfull - header rate is display only", case_allfull_header_rate),
]

def main():
    import dma_contract
    if not dma_contract.NEX.exists() or not dma_contract.SLD.exists():
        print("sparse_contract: FAIL - no build\\nextdaad.nex / .sld (run .\\build.ps1 first)")
        return 1
    SYMS.update(read_sld())
    passed = failed = 0
    for _step, name, fn in CASES:
        try:
            fn()
        except Skip as exc:
            print(f"  skip {name}: {exc}")
            continue
        except Exception as exc:
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            passed += 1
            print(f"  ok   {name}")
    print(f"sparse_contract: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
