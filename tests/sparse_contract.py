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

    .\\build.ps1   then   python .superpowers\\run_named.py sparse_contract "*"
"""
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

import nxv2dec                                                  # noqa: E402
import nxv2sparse as sps                                        # noqa: E402

TICK = 1792                 # T per CTC 0 tick: a stereo pair or a mono byte (15625 Hz, 28 MHz)
T_DDX = {0x21: 14, 0x2A: 20, 0xE9: 8, 0x6F: 8, 0x7D: 8, 0xE5: 15, 0xE1: 14}
T_FDX = {0x21: 14, 0xE9: 8, 0xE5: 15, 0xE1: 14}
PAL_NRS = (0x40, 0x41, 0x43, 0x44)
NR_L2_BANK = 0x12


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


class SpaMachine(vc.LoopMachine):
    """LoopMachine whose port $FE reads a key down while key(machine) is true, logging every
    next register write with the sound consumed then and the section being decoded."""

    def __init__(self, syms):
        super().__init__(syms)
        self.key, self.consumed, self.section, self.wlog = None, 0, -1, []

    def port_in(self, port):
        if port & 0xFF == 0xFE:
            return 0xFE if self.key and self.key(self) else 0xFF
        return super().port_in(port)

    def nextreg(self, n, v):
        self.wlog.append((n, v, self.consumed, self.section))
        super().nextreg(n, v)


def spa_clip(w, h, ch, kinds, seed=1, pal_seed=None):
    """A sparse clip of the kinds (header and sections, as nxv2_selftest builds one): kind 1
    and 0 random full pictures (kind 1 with a palette sector), kind 2 a change of the screen
    it is painted on, kind 3 none; each section's sound distinct. -> (bytes, padded)."""
    rng = np.random.default_rng(seed)
    _r, _n, real, padded = nxv2enc.audio_layout(25, ch, raw=True)
    shown = np.zeros((320, 256), np.uint8)
    hidden = shown.copy()
    secs = []
    for i, k in enumerate(kinds):
        if k == 3:
            secs.append((k, b"", None))
            continue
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
        hidden, shown = shown, new
    cap = nxv2enc.raw_layout(w, h, 320)["cap_blocks"]
    hdr = nxv2enc.pack_header(width=320, height=h, fps=25, channels=ch, arate=15625,
                              frame_count=len(kinds) - 1, audio_bytes_per_frame=real,
                              ring_start_margin_blocks=cap, per_frame_cap_blocks=cap,
                              raw_width=w, flags=0x13, sparse=True)
    body = b"".join(nxv2enc.emit_sparse_section(
        bytes((i * 37 + j * 11 + 1) & 0x7F for j in range(real)), padded, k, p, pal)
        for i, (k, p, pal) in enumerate(secs))
    return hdr + body, padded


def ref_screens(buf, passes=1):
    """[(front, back, switched)] after each section, picture areas in memory form, both
    screens kept as nxv2dec._iter_sparse_frames keeps them with two screens (the player's until
    its switch takes three), passes times in a row."""
    hdr = nxv2enc.unpack_header(buf)
    w, h = hdr["raw_width"], hdr["height"] or 256
    got = list(nxv2dec._iter_sparse_frames(buf, hdr, screens=2))
    front = back = sps.to_memory(np.zeros((w, h), np.uint8), w, h)
    out = []
    for _ in range(passes):
        for _pal, surf, sw, _s, _u in got:
            if sw:
                front, back = sps.to_memory(surf.reshape(w, h), w, h), front
            out.append((front, back, sw))
    return out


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


def spa_session(buf, w, h, ch, loop=False, passes=1):
    """A SpaMachine after the sparse open of buf's header (stage: the parse, the schedule, the
    raw and sparse staging), the session cells as the orchestrator and l2setup leave them, both
    surfaces zero, the card serving the sections (loop: then a header block and the sections,
    passes more times). MMU7 VID_PAGE, MMU6 page 12. -> (mc, card, info)."""
    mc = machine(SpaMachine)

    def tweak(m):
        m.map(7, S("VID_PAGE"))
        m.poke("vidMonoDma", 0)                 # mono from CTC 0's handler: HL' is the pointer
        m.map(7, S("VID_PAGE2"))
    if stage(mc, buf[:512], w, h, tweak=tweak) is not None:
        raise Fail(f"{w}x{h}: the sparse open failed")
    mapnr(mc, 6, 12)
    mapnr(mc, 7, S("VID_PAGE"))
    hdr = nxv2enc.unpack_header(buf)
    nsec = hdr["frame_count"] + 1
    if mc.peek("vidFrames", 2) != nsec:
        raise Fail(f"vidFrames {mc.peek('vidFrames', 2)} after the open, expected {nsec}")
    sectors = blocks(buf[512:])
    one = len(sectors)
    if loop:
        for _ in range(passes):
            sectors += [buf[:512]] + blocks(buf[512:])
    _r, _n, real, padded = nxv2enc.audio_layout(25, ch, raw=True)
    sec = -(-w * h // 512)
    for name, v in (("l2BackBank", BACK_BANK), ("l2FrontBank", vc.FRONT_BANK),
                    ("vidStreaming", 0), ("vidDsCrcDue", 0), ("vidDsFrmBlk", 0),
                    ("vidDsBound", sec + 1 + padded // 512 + 1), ("vidApadBlk", padded // 512),
                    ("vidLoopMode", int(loop)), ("vidStrmEntryCnt", 1), ("vidStrmEntryIdx", 1),
                    ("vidWinOpenH", 1), ("vidPalCtrl", 0), ("vidPalPending", 0),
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
    card = Card(sectors, waits=1)
    mc.set_card(card)
    return mc, card, {"real": real, "nsec": nsec, "one": one, "w": w, "h": h, "ch": ch}


def spa_run(mc, card, info, stop_loops, delays=None, budget=40_000_000):
    """vid_run from ld (vidDecSp),sp before .ixp1 (the preload, the CTC arm at the field tick)
    through the frame loop until its stop_loops-th return to .frameloop, vid_run.restore or an
    abort. CTC 0's raw handler is modelled: HL' += 2 (stereo) or 1 per 1792 T while interrupts
    are on, counting an under-run when it reads a byte the pump has not written. delays:
    {section: T} spent once, interrupts on, at that section's paint entry (vid_spa_kqn or
    vid_raw_frame). Snapshots at every .frameloop entry. -> dict."""
    cpu = mc.cpu
    start = S("vid_run.ixp1") - 4
    cpu.sp = STACK
    cpu.push(RET)
    cpu.pc, cpu.iff = start, 1
    base, ring = S("vidAudBuf"), S("NXV_AUD_RING")
    bpt = 2 if info["ch"] == 2 else 1
    delays = dict(delays or {})
    loop, phase = S("vid_run.frameloop"), S("vid_run.phase")
    go, hold, paint = S("vid_spa_go"), S("spa_hold"), {S("vid_spa_kqn"), S("vid_raw_frame")}
    stops = {S("vid_dec_abort"): "vid_dec_abort", S("vid_dec_abort_pos"): "vid_dec_abort_pos",
             S("vid_run.restore"): "vid_run.restore"}
    rl = S("vid_rl_poll") if "vid_rl_poll" in SYMS else None
    rewind = S("vid_loop_rewind")
    r = {"snaps": [], "events": [], "urun": 0, "why": None}
    acc, loops, written, last_wr, consumed = 0, 0, 0, base, 0

    def snap():
        mc.sync()
        fb, bb = mc.peek("l2FrontBank"), mc.peek("l2BackBank")
        r["snaps"].append({"consumed": consumed, "now": mc.now, "wlog": len(mc.wlog),
                           "front": fb, "back": bb, "phys_f": surface(mc, fb),
                           "phys_b": surface(mc, bb)})
    while True:
        pc = cpu.pc
        if pc in stops:
            r["why"] = (stops[pc], cpu.a)
            if pc == S("vid_run.restore"):
                snap()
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
            r["events"].append(("rewind", mc.section, mc.now, consumed))
            cpu.pc = cpu.pop()
            continue
        if pc == loop:
            snap()
            if loops >= stop_loops:
                break
            mc.section = loops
            loops += 1
        elif mc.mmu[6] != SCHED_PAGE and 0xC000 <= pc < 0xE000:
            pass                                # page B's program at page A's addresses
        elif pc == go:
            r["events"].append(("start", mc.section, mc.now, consumed))
        elif pc == hold:
            r["events"].append(("end", mc.section, mc.now, consumed))
        elif pc in paint and mc.section in delays:
            acc += delays.pop(mc.section)
            r["events"].append(("delay", mc.section, mc.now, consumed))
        if pc == phase:
            fc = S("frameCounter")
            mc.mem[fc] = (mc.mem[fc] + 1) & 0xFF
        t = tstep(mc)
        mc.now += t
        if mc.armed:
            acc += t
            while acc >= TICK and cpu.iff:
                acc -= TICK
                wr = mc.peek("vidAudWr", 2)
                written += (wr - last_wr) % ring
                last_wr = wr
                if consumed + bpt > written:
                    r["urun"] += 1
                hl = vc.alt_hl(cpu) + bpt
                vc.set_alt_hl(cpu, base if hl >= base + ring else hl)
                consumed += bpt
                mc.consumed = consumed
        budget -= 1
        if budget <= 0:
            r["why"] = ("budget", 0)
            break
    r["consumed"] = consumed
    return r


def by_section(r, kind):
    """{section: consumed} at the first event of the kind in each section."""
    out = {}
    for k, s, _now, c in r["events"]:
        if k == kind and s not in out:
            out[s] = c
    return out


def switches(mc, r, i):
    """The NR $12 and palette writes made while section i was decoded and presented."""
    lo = r["snaps"][i]["wlog"]
    hi = r["snaps"][i + 1]["wlog"] if i + 1 < len(r["snaps"]) else len(mc.wlog)
    w = mc.wlog[lo:hi]
    return [x for x in w if x[0] == NR_L2_BANK], [x for x in w if x[0] in PAL_NRS]


def dbg(mc, name, n=2):
    return mc.peek(name, n) if name in SYMS else None


def check_session(mc, r, info, want, kinds, what):
    """Every section of a run against ref_screens: both surfaces, a switch exactly where the
    reference switches (the NR $12 value the new front bank), no palette write but at a kind 1
    section; paint start no earlier than (g-1) periods of sound and the switch no earlier than
    g periods (g the section's place in the run), each within a few ticks of the later of its
    due point and the previous switch or the paint's end. -> (starts, ends, switch points)."""
    a, bpt = info["real"], 2 if info["ch"] == 2 else 1
    n = len(want)
    if len(r["snaps"]) < n + 1:
        raise Fail(f"{what}: stopped after {len(r['snaps']) - 1} sections: {r['why']}")
    starts, ends = by_section(r, "start"), by_section(r, "end")
    sw_at, prev_sw = {}, 0
    slack_start, slack_sw = 80 * bpt, 3 * bpt
    for g in range(n):
        front, back, sw = want[g]
        k = kinds[g % len(kinds)]
        s = r["snaps"][g + 1]
        if not np.array_equal(s["phys_f"], front) or not np.array_equal(s["phys_b"], back):
            f = "front" if not np.array_equal(s["phys_f"], front) else "back"
            raise Fail(f"{what} section {g} (kind {k}): the {f} surface differs")
        l2, pal = switches(mc, r, g)
        if len(l2) != int(sw) or (sw and l2[0][1] != r["snaps"][g + 1]["front"]):
            raise Fail(f"{what} section {g} (kind {k}): NR $12 writes {l2}, switched {sw}")
        if pal and k != 1:
            raise Fail(f"{what} section {g} (kind {k}): palette writes {pal[:3]}")
        if g == 0:
            continue
        st = starts[g]
        if st < (g - 1) * a or st > max((g - 1) * a, prev_sw) + slack_start:
            raise Fail(f"{what} section {g}: paint started at {st} bytes, due {(g - 1) * a}, "
                       f"previous switch {prev_sw}")
        if sw:
            c = l2[0][2]
            if c < g * a or c > max(g * a, ends[g]) + slack_sw:
                raise Fail(f"{what} section {g}: switched at {c} bytes, due {g * a}, paint "
                           f"ended {ends[g]}")
            sw_at[g] = prev_sw = c
        else:
            prev_sw = max(prev_sw, starts[g])
    return starts, ends, sw_at


def check_counts(mc, r, kinds, ends, n, what, slip=0):
    """DEBUG: SPA= pictures, late paints (when no paint ended within 4 bytes of its due
    point), kind 3 sections, SLIP= and URUN= against the run."""
    if "vidSpaPic" not in SYMS:
        return
    a = r["a"]
    ks = [kinds[g % len(kinds)] for g in range(n)]
    pics = sum(1 for k in ks if k != 3)
    late = [g for g in range(1, n) if ks[g] != 3 and ends[g] >= g * a]
    near = [g for g in range(1, n) if ks[g] != 3 and abs(ends[g] - g * a) <= 4]
    got = (dbg(mc, "vidSpaPic"), dbg(mc, "vidSpaNone"), dbg(mc, "vidSpaSlip", 1),
           dbg(mc, "vidUrunCnt"))
    if got[:3] != (pics, ks.count(3), slip) or (not slip and got[3]):
        raise Fail(f"{what}: SPA pictures/none/SLIP/URUN {got}, expected {pics}/{ks.count(3)}/"
                   f"{slip}/0")
    if not near and dbg(mc, "vidSpaLate") != len(late):
        raise Fail(f"{what}: late paints {dbg(mc, 'vidSpaLate')}, expected {late}")


KINDS6 = (3, 1, 0, 2, 3, 2)


def case_frame_kinds():
    """The six-section clip of the format tests (kinds 3, 1, 0, 2, 3, 2) at 320x256 stereo
    and 280x224 mono (letterboxed), through the emitted vid_run from the preload: after every
    section both surfaces are nxv2dec's two screens and the switches fall where it switches;
    no palette write but at kind 1; each paint starts once the sound up to two sections back
    has played and each switch waits for the sound up to the section before (the routine's
    hold) or the paint's end; no under-run; the play-once drain waits out the last section's
    own sound; DEBUG: the SPA= counters."""
    for w, h, ch in ((320, 256, 2), (280, 224, 1)):
        what = f"{w}x{h} {'stereo' if ch == 2 else 'mono'}"
        buf, _ = spa_clip(w, h, ch, KINDS6, seed=w + h)
        mc, card, info = spa_session(buf, w, h, ch)
        r = spa_run(mc, card, info, stop_loops=99)
        r["a"] = info["real"]
        if r["why"] is None or r["why"][0] != "vid_run.restore":
            raise Fail(f"{what}: ended with {r['why']}")
        if card.pos != len(card.stream):
            raise Fail(f"{what}: card at {card.pos} of {len(card.stream)}")
        want = ref_screens(buf)
        _st, ends, _sw = check_session(mc, r, info, want, KINDS6, what)
        n = info["nsec"]
        if not n * info["real"] <= r["consumed"] <= n * info["real"] + 8:
            raise Fail(f"{what}: the drain ended at {r['consumed']} bytes, the last section's "
                       f"sound ends at {n * info['real']}")
        if r["urun"]:
            raise Fail(f"{what}: {r['urun']} under-run ticks")
        check_counts(mc, r, KINDS6, ends, n, what)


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


def unit_frame(kind, count, data, rem=-1, prev=None, run=1000, remain=0x12345, rd=None,
               key=None, first=0, left=5, loop=0, walk=None, rdprev=0, arm=None):
    """vid_spa_frame alone on a staged 320x256 stereo session: vidSpaSec / vidRawTag the
    count and kind, a CRC pending, the card serving data, the back surface prev, the play
    pointer at vidAudBuf with vidAudRdPrev there and vidPaceRem rem; first: the first-section
    flag; rd: positions vid_raw_rdv returns in turn (it is trapped); key(mc): a key down;
    walk: HL vid_run_walk_h returns (trapped); arm: the stop key's arm byte if given.
    -> (mc, card, A or Stop, rd calls)."""
    mc = spa_staged()
    if arm is not None:
        set_arm(mc, arm)
    base = S("vidAudBuf")
    for name, v in (("vidSpaSec", count), ("vidRawTag", kind), ("l2BackBank", BACK_BANK),
                    ("l2FrontBank", vc.FRONT_BANK), ("vidDsCrcDue", 1), ("vidPalCtrl", 0),
                    ("vidPalPending", 0), ("vidLoopMode", loop)):
        mc.poke(name, v)
    for name, v in (("vidStrmRunBlkH", run), ("vidPaceRem", rem & 0xFFFF),
                    ("vidAudRdPrev", base + rdprev), ("vidFramesLeft", left)):
        mc.poke16(name, v)
    mc.poke("vidStrmRemainBlk", remain.to_bytes(3, "little"))
    mc.phys[SCHED_PAGE * SLOT + S("vid_spa_go.first") - 0xC000] = first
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
            cpu.hl = rd(calls[0])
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
    try:
        cpu = mc.run("vid_spa_frame", traps=traps, budget=6_000_000)
        out = cpu.a
    except Stop as e:
        out = e
    mc.sync()
    return mc, card, out, calls[0]


def frame_allow(extra=()):
    """Writes vid_spa_frame may make: the back surface, page A's block and VR_SCRATCH, the hot
    cells a frame owns, the DEBUG counters, the stack."""
    blk, lim = S("VR_SPA") - 0xC000, S("VR_SCHED_LIMIT") - 0xC000
    scr = S("VR_SCRATCH") - 0xC000
    hot = set(hot_cells())
    for name, n in (("vidPaceRem", 2), ("vidSpaPic", 2), ("vidSpaLate", 2), ("vidSpaNone", 2),
                    ("vidSpaSlip", 1), ("vidPalCtrl", 1)) + tuple(extra):
        if name in SYMS:
            hot |= {off(name) + k for k in range(n)}
    a = {SCHED_PAGE: lambda k: blk <= k < lim or scr <= k < scr + 512,
         5: lambda k: (STACK - 0x100) - 0xA000 <= k < STACK - 0xA000,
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


def case_frame_never_early():
    """A light kind 2 picture, vid_raw_rdv serving the play pointer in steps of 7 bytes from
    vidAudBuf + 8000 (across the ring end) with vidPaceRem 300: the routine keeps polling
    until 301 bytes have played and returns VOP_KFLIP at that poll (44 reads), the pacing
    cells unchanged, the picture on the back surface. vidPaceRem -5: no read, at once; 0, or
    the first read past the point: one read. DEBUG: SPA= pictures 1, late 0 or 1. The frame
    loop runs (sparse frame - kinds, heavy picture) check every switch against its due point."""
    prev, data, after, n = light_picture()
    base = S("vidAudBuf")
    for rem, step, first_at, want_calls, late in ((300, 7, 0, 44, 0), (-5, 7, 0, 0, 1),
                                                  (0, 7, 0, 1, 1), (300, 7, 400, 1, 1)):
        what = f"vidPaceRem {rem}, first read +{first_at}"

        def rd(i, first_at=first_at, step=step):
            return base + (8000 + first_at + i * step) % 8192
        mc, card, out, calls = unit_frame(2, n, data, rem=rem, prev=prev, rd=rd, rdprev=8000)
        if out != S("VOP_KFLIP") or calls != want_calls:
            raise Fail(f"{what}: {out}, {calls} pointer reads, expected VOP_KFLIP after "
                       f"{want_calls}")
        if not np.array_equal(surface(mc, BACK_BANK), after) or card.pos != len(card.stream):
            raise Fail(f"{what}: the picture or the card")
        if (mc.peek("vidPaceRem", 2), mc.peek("vidAudRdPrev", 2)) != (rem & 0xFFFF, base + 8000):
            raise Fail(f"{what}: the pacing cells written")
        if "vidSpaPic" in SYMS and (dbg(mc, "vidSpaPic"), dbg(mc, "vidSpaLate")) != (1, late):
            raise Fail(f"{what}: SPA pictures/late {dbg(mc, 'vidSpaPic')}/"
                       f"{dbg(mc, 'vidSpaLate')}")
        stray_writes(mc.before, bytes(mc.phys), frame_allow())


def case_frame_heavy():
    """Kinds 3, 1, 0, 2, 2, 2, 2 at 320x256 stereo through vid_run, section 3's paint made
    1.3 periods long: it switches when its paint ends, section 4's paint starts at once and
    switches no earlier than its due point (a light picture after a heavy one), and with the
    modelled handler consuming the sound the ring never runs dry (no under-run tick; DEBUG
    URUN= 0). Then a paint of 2.3 periods (section 2 of kinds 3, 1, 2, 2, 2, 2): a whole
    period late, so the pacing drops the deficit; the session plays to its end with every
    picture right, the next switch a period after the late one; the ring ran dry (the model
    and DEBUG URUN= see it) and DEBUG SLIP= 1."""
    kinds = (3, 1, 0, 2, 2, 2, 2)
    buf, _ = spa_clip(320, 256, 2, kinds, seed=9)
    mc, card, info = spa_session(buf, 320, 256, 2)
    a = info["real"]
    r = spa_run(mc, card, info, stop_loops=99, delays={3: (13 * a // 20 + 1) * TICK})
    r["a"] = a
    if r["why"] is None or r["why"][0] != "vid_run.restore":
        raise Fail(f"heavy: ended with {r['why']}")
    starts, ends, sw = check_session(mc, r, info, ref_screens(buf), kinds, "heavy")
    if ends[3] - starts[3] < 1.3 * a or sw[3] <= 3 * a:
        raise Fail(f"heavy: section 3 painted {starts[3]}..{ends[3]}, switched {sw[3]}")
    if starts[4] > sw[3] + 80 * 2 or sw[4] < 4 * a:
        raise Fail(f"heavy: section 4 started {starts[4]} (section 3 switched {sw[3]}), "
                   f"switched {sw[4]}")
    if r["urun"]:
        raise Fail(f"heavy: {r['urun']} under-run ticks")
    check_counts(mc, r, kinds, ends, info["nsec"], "heavy")
    # a whole period late: the deficit dropped, picture and sound a period later
    kinds = (3, 1, 2, 2, 2, 2)
    buf, _ = spa_clip(320, 256, 2, kinds, seed=11)
    mc, card, info = spa_session(buf, 320, 256, 2)
    r = spa_run(mc, card, info, stop_loops=99, delays={2: (23 * a // 20 + 1) * TICK})
    if r["why"] is None or r["why"][0] != "vid_run.restore" or card.pos != len(card.stream):
        raise Fail(f"slip: ended with {r['why']}, card at {card.pos} of {len(card.stream)}")
    want = ref_screens(buf)
    for g in range(1, info["nsec"]):
        s = r["snaps"][g + 1] if g + 1 < len(r["snaps"]) else None
        if s is not None and not np.array_equal(s["phys_f"], want[g][0]):
            raise Fail(f"slip: section {g} front surface differs")
    sw = {g: switches(mc, r, g)[0][0][2] for g in range(1, info["nsec"])}
    if sw[3] < sw[2] + a or abs(sw[4] - sw[3] - a) > 4:
        raise Fail(f"slip: switches {sw}, expected section 3 a period after section 2")
    if "vidSpaSlip" in SYMS and (dbg(mc, "vidSpaSlip", 1) != 1 or not dbg(mc, "vidUrunCnt")):
        raise Fail(f"slip: SLIP= {dbg(mc, 'vidSpaSlip', 1)}, URUN= {dbg(mc, 'vidUrunCnt')}, "
                   f"expected 1 and the under-run counted")
    if not r["urun"]:
        raise Fail("slip: the model saw no under-run past the one-period margin")


def case_frame_none():
    """Kinds 3, 1, 3, 3, 3, 0 at 320x256 stereo: the three kind 3 sections in a row write no
    NR $12 and no palette register and leave both surfaces as they were; the sound runs on
    (no under-run) and section 5 still switches at its due point; DEBUG: 4 kind 3 sections."""
    kinds = (3, 1, 3, 3, 3, 0)
    buf, _ = spa_clip(320, 256, 2, kinds, seed=3)
    mc, card, info = spa_session(buf, 320, 256, 2)
    r = spa_run(mc, card, info, stop_loops=99)
    r["a"] = info["real"]
    if r["why"] is None or r["why"][0] != "vid_run.restore":
        raise Fail(f"no picture: ended with {r['why']}")
    _st, ends, _sw = check_session(mc, r, info, ref_screens(buf), kinds, "no picture")
    for g in (2, 3, 4):
        l2, pal = switches(mc, r, g)
        same = all(np.array_equal(r["snaps"][g + 1][k], r["snaps"][2][k])
                   for k in ("phys_f", "phys_b"))
        if l2 or pal or not same:
            raise Fail(f"no picture: section {g}: NR $12 {l2}, palette {pal[:3]}, surfaces "
                       f"kept {same}")
    if r["urun"]:
        raise Fail(f"no picture: {r['urun']} under-run ticks")
    check_counts(mc, r, kinds, ends, info["nsec"], "no picture")


def case_frame_bad_count():
    """vid_spa_frame on a staged session, the count charged against the kind: kind 2 with
    count 0 (no read), one less than the picture uses (stops at the open past the count, that
    sector unread), one more (the decoder ends with a sector left unread); kind 0 at 159 and
    161, kind 1 at 160, kind 3 at 1 (no read); kind 2 past vidStrmRemainBlk (no read): each a
    stop through vid_dec_abort_pos, no write outside the back surface and the cells a frame
    owns. Controls: the right count returns VOP_KFLIP with the picture applied, card at its
    end, the fast open; a run shorter than the picture takes the counted open (one walk);
    kind 1 at 161 is the raw picture and its palette sector."""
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
        if out != S("VOP_KFLIP") or card.pos != len(card.stream) or len(mc.walks) != walks \
                or entry != want_e or not np.array_equal(surface(mc, BACK_BANK), after):
            raise Fail(f"kind 2 run {run}: {out}, card {card.pos}/{len(card.stream)}, walks "
                       f"{len(mc.walks)}, entry ${entry:04X}")
        stray_writes(mc.before, bytes(mc.phys), frame_allow())
    px = bytes((i * 7 + 3) & 255 for i in range(320 * 256))
    mc, card, out, _ = unit_frame(1, 161, bytes(range(256)) * 2 + px, prev=prev)
    if out != S("VOP_KFLIP") or card.pos != len(card.stream) or mc.peek("vidPalPending") != 1 \
            or not np.array_equal(surface(mc, BACK_BANK), sps.to_memory(px, 320, 256)):
        raise Fail(f"kind 1 count 161: {out}, card {card.pos}/{len(card.stream)}, pending "
                   f"{mc.peek('vidPalPending')}")


def case_frame_stop_key():
    """The stop key in the hold: vid_spa_frame with the play pointer never reaching the point
    returns VOP_KFLIP at the first poll that sees a key down. Through vid_run (kinds 3, 1, 0,
    2, 2, 2 at 320x256 stereo), a key down from part way into section 3's hold: section 3
    switches before its due point, at once, and the frame loop then stops at vid_run.restore
    without decoding another section."""
    prev, data, _after, n = light_picture()
    base = S("vidAudBuf")
    seen = []
    mc, card, out, calls = unit_frame(2, n, data, rem=300, prev=prev, rd=lambda i: base + 10,
                                      key=lambda m: seen.append(1) or len(seen) > 6, arm=0xFF)
    if out != S("VOP_KFLIP") or len(seen) != 7 or calls != 7:
        raise Fail(f"unit: {out}, {len(seen)} key reads, {calls} pointer reads, expected 7, 7")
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
    r = spa_run(mc, card, info, stop_loops=99)
    if r["why"] is None or r["why"][0] != "vid_run.restore" or "at" not in hold3:
        raise Fail(f"loop: ended with {r['why']}, key at {hold3}")
    l2, _ = switches(mc, r, 3)
    starts = by_section(r, "start")
    if len(l2) != 1 or not hold3["at"] <= l2[0][2] < 3 * a or max(starts) != 3:
        raise Fail(f"loop: key at {hold3['at']}, section 3 switched {l2}, due {3 * a}, "
                   f"sections started {sorted(starts)}")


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
    return mc, card, info, spa_run(mc, card, info, stop_loops=99), buf


def stopped_at(mc, r, info, g, what):
    """The run ended at vid_run.restore after section g, whose switch came early (the hold
    ended by the key)."""
    a = info["real"]
    starts = by_section(r, "start")
    l2, _ = switches(mc, r, g)
    if r["why"] is None or r["why"][0] != "vid_run.restore" or max(starts) != g \
            or len(l2) != 1 or l2[0][2] >= g * a:
        raise Fail(f"{what}: ended with {r['why']}, sections started {sorted(starts)}, "
                   f"section {g} switched {l2}, due {g * a}")


def case_key_held_start():
    """A key down when the clip starts: vid_key_any reports no stop at any of 8 readings with
    the key held, nor after down, down, idle, down. Through vid_run (kinds 3, 1, 2, 2, 2, 2,
    320x256 stereo), the key held for the whole clip: every section plays and switches at its
    due point (no early hold end), the card read to its end, the run ends at the drain."""
    for seq in ((True,) * 8, (True, True, False, True)):
        got, _ = key_calls(seq)
        if any(got):
            raise Fail(f"readings {seq}: stops {got}, expected none")
    kinds = (3, 1, 2, 2, 2, 2)
    mc, card, info, r, buf = key_run(lambda m: True, kinds)
    if r["why"] is None or r["why"][0] != "vid_run.restore" or card.pos != len(card.stream):
        raise Fail(f"held: ended with {r['why']}, card at {card.pos} of {len(card.stream)}")
    r["a"] = info["real"]
    check_session(mc, r, info, ref_screens(buf), kinds, "held")


def case_key_release_arms():
    """Two idle readings in a row at vid_key_any arm the stop key; the next key down stops:
    down, down, idle, idle, down stops at the last reading only, and idle, idle, down (no key
    at the start) likewise. Through vid_run: down in section 0, idle in 1 and 2, down from 3:
    section 3's hold ends at once and the clip stops after it; idle in 0 and 1, down from 2:
    stops after section 2."""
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
    """spa_hold's poll never arms and stops only armed: a light kind 2 picture, the play
    pointer reaching the release point at the 44th read (vidPaceRem 300, steps of 7). A key
    down, not armed: held to that read, the arm byte still 0; idle after one idle reading
    (arm 1): held to it, the arm byte still 1; armed ($FF) and a key down: the hold ends at
    the first poll (one read)."""
    prev, data, _after, n = light_picture()
    base = S("vidAudBuf")

    def rd(i):
        return base + (8000 + i * 7) % 8192
    for what, key, arm, want in (("down, not armed", True, 0, 44), ("idle, arm 1", False, 1, 44),
                                 ("down, armed", True, 0xFF, 1)):
        mc, card, out, calls = unit_frame(2, n, data, rem=300, prev=prev, rd=rd, rdprev=8000,
                                          key=lambda m, k=key: k, arm=arm)
        after = mc.peek(ARM) if ARM in SYMS else None
        if out != S("VOP_KFLIP") or calls != want or (arm != 0xFF and after != arm):
            raise Fail(f"{what}: {out}, {calls} pointer reads, arm byte {after}; expected "
                       f"VOP_KFLIP after {want}, arm byte {arm}")


def case_frame_loop():
    """Loop mode, kinds 3, 1, 0, 2, 3, 2 at 320x256 stereo, two passes and the next pass's
    first section through vid_run; vid_loop_rewind is modelled (its direct path: the card past
    the pass header block, a CRC pending, the run and the whole-pass remain reset, the frame
    bound charged the block): every section of both passes leaves the surfaces the reference
    keeps across the pass and switches where it does; the timing runs on across the pass -
    section g's paint starts once (g - 1) periods have played and it switches at g periods or
    its paint's end, so the first section's lead is taken once, not per pass; no under-run;
    DEBUG: PASS 2, the counters over both passes."""
    buf, _ = spa_clip(320, 256, 2, KINDS6, seed=21)
    mc, card, info = spa_session(buf, 320, 256, 2, loop=True, passes=2)
    n = info["nsec"]
    r = spa_run(mc, card, info, stop_loops=2 * n)
    r["a"] = info["real"]
    if r["why"] is not None:
        raise Fail(f"loop: stopped with {r['why']}")
    rw = [e for e in r["events"] if e[0] == "rewind"]
    if [e[1] for e in rw] != [n - 1, 2 * n - 1]:
        raise Fail(f"loop: rewinds at sections {[e[1] for e in rw]}")
    want = ref_screens(buf, passes=2)
    _st, ends, _sw = check_session(mc, r, info, want, KINDS6, "loop")
    if r["urun"]:
        raise Fail(f"loop: {r['urun']} under-run ticks")
    check_counts(mc, r, KINDS6, ends, 2 * n, "loop")
    if "vidLoopPass" in SYMS and mc.peek("vidLoopPass") != 2:
        raise Fail(f"loop: vidLoopPass {mc.peek('vidLoopPass')}")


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
    (4, "sparse frame - never early", case_frame_never_early),
    (4, "sparse frame - heavy picture", case_frame_heavy),
    (4, "sparse frame - no picture", case_frame_none),
    (4, "sparse frame - bad count", case_frame_bad_count),
    (4, "sparse frame - stop key in the wait", case_frame_stop_key),
    (4, "sparse frame - loop pass", case_frame_loop),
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
