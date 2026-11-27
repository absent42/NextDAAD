#!/usr/bin/env python3
"""Host execution of the sparse frame decoder (src/video.asm, VID_PAGE3, every build).

Runs the EMITTED bytes of build\\nextdaad.nex on the tests\\vidraw_contract.py machine: the raw
schedule page A built for a 320x256 clip (vid_raw_sched_build), the sparse block copied into it
by vid_spa_install from VID_PAGE3, then vid_spa_kq (relq lists) against port $EB serving a
sparse frame from tests\\sparse_proto.py. Checks the installer's entries (direct, the return to
VID_PAGE2, and in DEBUG the bench's nxb_spa_install), the surface against apply_frame, the
card position, confinement of writes and MMU2 pages under fuzzed lists, the sentinel, the raw
stereo sound handler fired at every instruction boundary, the alternate set, IX and IY. The
vidraw_contract Z80 model gains the IX/IY opcodes KQ uses.

    .\\build.ps1   then   python .superpowers\\run_named.py sparse_contract "*"
"""
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sparse_proto as sp                                       # noqa: E402
import vidraw_contract as vc                                    # noqa: E402
from dma_contract import Fail, read_sld, read_page              # noqa: E402,F401
from vidraw_contract import (SYMS, S, SLOT, SCHED_PAGE, BACK_BANK, STACK, RET, PORT_SPI,  # noqa: E402
                             Card, Stop, RawMachine, aborts, blocks, build_sched, hot_cells,
                             mapnr, nxb_machine, stray_writes, set_alt_hl, alt_hl)

FIRST = BACK_BANK * 2               # the surface's first page: pages FIRST..FIRST+9
DECODERS = ("vid_spa_kq",)
FORM = {"vid_spa_kq": "relq"}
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


def machine():
    """The vidraw_contract machine (DEBUG: with NXB_PAGE) plus VID_PAGE3 in physical RAM."""
    if bench_image():
        mc = nxb_machine()
    else:
        mc = RawMachine(SYMS)
        for s in range(8):
            mc.nr[0x50 + s] = mc.mmu[s]
    p3 = S("VID_PAGE3")
    mc.phys[p3 * SLOT:(p3 + 1) * SLOT] = read_page(p3)
    return mc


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


def case_reference():
    """Both synthetic frames through KQ (relq): the surface apply_frame gives, the card at the
    frame's end (the block installed by vid_spa_install)."""
    for kind in ("tiny", "big"):
        prev, tgt = sp.synthetic(kind)
        for name in DECODERS:
            form = FORM[name]
            fb = sp.frame_bytes(sp.plan_frame(prev, tgt, form=form))
            want = sp.apply_frame(prev, fb, form=form)
            if not np.array_equal(want, tgt):
                raise Fail(f"{kind} {form}: the reference does not round trip")
            _, got = decode_frame(name, prev, fb, f"{name} {kind}")
            if not np.array_equal(got, want):
                bad = np.argwhere(got != want)[0]
                raise Fail(f"{name} {kind}: surface differs first at x={bad[0]} y={bad[1]}")


class FuzzCard:
    """Port $EB: reads made from VID_PAGE (the sector open, its CRC and token wait) give the
    token; every other read takes the next stream byte, zeros past its end."""

    def __init__(self, data):
        self.stream, self.pos, self.cpu = bytes(data), 0, None
        self.data_reads = 0

    def read(self):
        if self.cpu.at >= 0xE000:
            return 0xFE
        self.data_reads += 1
        if self.pos < len(self.stream):
            self.pos += 1
            return self.stream[self.pos - 1]
        return 0


def skip_to(pos):
    """skip256 control ops (code k + 3) that advance a position by pos rounded down to 256."""
    ops, k = [], pos // 256
    while k:
        step = min(252, k)
        ops.append((step + 3, 0))
        k -= step
    return ops


def fuzz_list(rng, i, q):
    """A rel (q: relq) list sector: 256 ops and no terminator, skips that carry out of L at
    H = $5F, reads at L = $FF on the last page (n 255; relq: j 2, $FE and odd), skip256 runs
    past the last page, every odd j (relq), skip256 controls chained with large k then
    carrying skips, junk."""
    shape = i % 7

    def rd(skip):
        if q:
            return (skip, rng.choice((rng.randrange(2, 256, 2), rng.randrange(1, 256, 2),
                                      2, 0xFE, 0xF8)))
        return (skip, rng.choice((rng.randint(1, 8), rng.randint(1, 255), 255)))

    ops = []
    if shape == 1:                              # near a page end: skips carry at H = $5F
        ops += skip_to(rng.randrange(8) * 8192 + 7936)
    elif shape == 2:                            # L = $FF on the last page
        ops += skip_to(9 * 8192 + 7936)
        last = (2, 0xFE, rng.randrange(1, 256, 2)) if q else (255, 1, 2)
        ops += [(255, rng.choice(last))] + [rd(rng.choice((0, 1, 255))) for _ in range(2)]
    elif shape == 3:                            # skip256 runs past the last page
        ops += [(255, 0)] * rng.randint(1, 6) + [(rng.randint(4, 255), 0)] * rng.randint(0, 3)
    elif shape == 5 and q:                      # every odd j
        ops += [(rng.randint(0, 40), j) for j in range(1, 256, 2)]
    elif shape == 6:                            # chained skip256 with large k lift H from
        ops.append(rd(rng.randint(1, 40)))      # $40 to near $FF, then skips that carry
        left = rng.choice((0xFF, 0xFF, 0xFE, 0xF0)) - 0x40
        while left:
            k = min(left, rng.randint(17, 31))
            ops.append((k + 3, 0))
            left -= k
        ops += [rd(rng.randint(200, 255)) for _ in range(rng.randint(1, 4))]
    count = 256 if shape == 0 else rng.randint(min(256, len(ops) + 1), 256)
    while len(ops) < count:
        r = rng.random()
        if shape in (0, 1, 2) and r < 0.8 or r < 0.55:
            ops.append(rd(rng.choice((0, rng.randint(0, 255), 255, rng.randint(150, 255)))))
        elif r < 0.9 or shape == 0:
            ops.append(rng.choice(((1, 0), (rng.randint(4, 40), 0), (rng.randint(4, 255), 0))))
        elif r < 0.93:
            ops.append((2, 0))
        elif r < 0.96:
            ops.append((rng.choice((0, 3)), 0))
        else:
            ops.append((rng.randint(0, 255), rng.randint(0, 255)))
    lst = b"".join(bytes(op) for op in ops[:256])
    return lst + bytes(512 - len(lst))


def case_fuzz():
    """200 seeded random relq list sectors through KQ: no write outside the surface pages (and
    the allowed cells), no MMU2 page past the picture's last, the routine returns, IX and IY
    given back."""
    rng = random.Random(0x5A5A)
    for name in DECODERS:
        one = 0xFE if FORM[name] == "relq" else 1                 # a 1-byte read
        review = bytes((5, one) + (34, 0) * 6 + (8, 0, 255, one))   # H to $FF, then a carry
        for i in range(-1, 200):
            lst = review + bytes(512 - len(review)) if i < 0 else                 fuzz_list(rng, i, FORM[name] == "relq")
            pix = bytes(rng.randint(0, 255) for _ in range(512 * 3))
            prev = np.frombuffer(bytes(rng.randint(0, 255) for _ in range(256)) * 320,
                                 np.uint8).reshape(320, 256)
            mc = base()
            put_surface(mc, prev)
            mc.sync()
            before = bytes(mc.phys)
            card = FuzzCard(lst + pix)
            mc.cpu.ix, mc.cpu.iy = 0x1234, 0x5678
            try:
                run(mc, name, card, budget=2_000_000)
            except Stop as e:
                raise Fail(f"fuzz {i} {name}: {e}") from None
            stray_writes(before, bytes(mc.phys), allow())
            check_pages(mc, f"fuzz {i} {name}")
            if (mc.cpu.ix, mc.cpu.iy) != (0x1234, 0x5678):
                raise Fail(f"fuzz {i} {name}: IX ${mc.cpu.ix:04X} IY ${mc.cpu.iy:04X}")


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


def short_frame(form):
    """One chunk: five reads across a page end, then the end; one pixel sector."""
    rng = np.random.default_rng(3)
    prev = rng.integers(0, 256, (320, 256), dtype=np.uint8)
    tgt = prev.copy()
    flat = tgt.reshape(-1)
    for a, n in ((10, 4), (100, 3), (8100, 20), (8192 + 5, 6), (8192 + 300, 2)):
        flat[a:a + n] ^= 0xA5
    plan = sp.plan_frame(prev, tgt, form=form)
    fb = sp.frame_bytes(plan)
    if plan.list_sectors != 1 or plan.entries != 5:
        raise Fail(f"short {form} frame: not one chunk of five reads")
    return prev, fb, sp.apply_frame(prev, fb, form=form)


def case_irq():
    """video_ctc_isr_raw_st entered after every instruction boundary of a short frame in turn
    (KQ), HL' in the ring: the surface and the card position never change, HL' advances
    by 2, BC' and DE' come back."""
    base_hl = S("vidAudBuf") + 0x40
    for name in DECODERS:
        prev, fb, want = short_frame(FORM[name])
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


def case_alt():
    """AF', BC', DE', HL', IX and IY hold sentinels before each decoder (no interrupts) and
    after."""
    for name in DECODERS:
        prev, fb, want = short_frame(FORM[name])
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


CASES = [
    (3, "installer entries", case_install),
    (3, "kq matches the reference", case_reference),
    (3, "kq confined (fuzz)", case_fuzz),
    (3, "kq stops at the sentinel", case_sentinel),
    (3, "sound interrupt mid-decode", case_irq),
    (3, "alternate set untouched", case_alt),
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
