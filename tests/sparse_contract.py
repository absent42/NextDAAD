#!/usr/bin/env python3
"""Host execution of the sparse frame bench decoders (src/video.asm, DEBUG only).

Runs the EMITTED bytes of build\\nextdaad.nex on the tests\\vidraw_contract.py machine: the raw
schedule page A built for a 320x256 clip (vid_raw_sched_build), the bench block copied into it
by nxb_spa_install, then vid_spa_k0 / vid_spa_k1 (abs lists) and vid_spa_kr (rel lists) against
port $EB serving a sparse frame from tests\\sparse_proto.py. Checks the surface against apply_frame, the card position,
confinement of writes and MMU2 pages under fuzzed lists, the sentinel, the raw stereo sound
handler fired at every instruction boundary, and the alternate register set.

    .\\build.ps1   then   python .superpowers\\run_named.py sparse_contract "*"
"""
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sparse_proto as sp                                       # noqa: E402
from dma_contract import Fail, read_sld                         # noqa: E402,F401
from vidraw_contract import (SYMS, S, SLOT, SCHED_PAGE, BACK_BANK, STACK, RET, PORT_SPI,  # noqa: E402
                             Card, Stop, aborts, blocks, build_sched, hot_cells, mapnr,
                             nxb_machine, stray_writes, set_alt_hl, alt_hl)

FIRST = BACK_BANK * 2               # the surface's first page: pages FIRST..FIRST+9
DECODERS = ("vid_spa_k0", "vid_spa_k1", "vid_spa_kr")
CHECKED = ("vid_spa_k1", "vid_spa_kr")
FORM = {"vid_spa_k0": "abs", "vid_spa_k1": "abs", "vid_spa_kr": "rel"}
ALT = {"b": 0x11, "c": 0x22, "d": 0x33, "e": 0x44, "h": 0x55, "l": 0x66, "a": 0x77}
ALT_F = (1, 0, 1)


class Skip(Exception):
    pass


# --------------------------------------------------------------------------- machine

_BASE = {}


def base():
    """A machine with page A built for a 320x256 raw clip and the bench block installed; its
    snapshot is restored for every run."""
    if "dbgNoBank" not in SYMS:
        raise Skip("Release image: the sparse bench is DEBUG-only")
    if "snap" not in _BASE:
        for n in DECODERS + ("nxb_spa_install", "VR_SPA", "VR_SPA_LEN", "VR_SPA_BUF",
                             "VR_SPA_RBUF"):
            S(n)
        mc = nxb_machine()
        if build_sched(mc, 1, 320, 256).fc:
            raise Fail("vid_raw_sched_build set CF for 320x256")
        mapnr(mc, 7, S("VID_PAGE"))
        mapnr(mc, 6, S("NXB_PAGE"))
        mapnr(mc, 2, 10)
        mc.poke("vidRawSchedPage", SCHED_PAGE)
        for n in ("vidRlDiv", "vidRlSpinDiv"):
            if n in SYMS:
                mc.poke(n, 250)
        if mc.run("nxb_spa_install").fc:
            raise Fail("nxb_spa_install refused the 320x256 classic schedule")
        if mc.mmu[2] != SCHED_PAGE or mc.mmu[6] != S("NXB_PAGE"):
            raise Fail(f"nxb_spa_install left MMU2 {mc.mmu[2]}, MMU6 {mc.mmu[6]}")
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

def case_reference():
    """Both synthetic frames through each decoder in its list form: the surface apply_frame
    gives, the card at the frame's end. The installer refuses a classic schedule reaching
    VR_SPA."""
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
    tail = S("vrgTail")
    for v, refuse in ((S("VR_SPA") - 7, False), (S("VR_SPA") - 6, True)):
        mc = base()
        mapnr(mc, 6, S("NXB_PAGE"))
        mapnr(mc, 2, 10)
        mc.map(7, S("VID_PAGE2"))
        mc.mem[tail:tail + 2] = v.to_bytes(2, "little")
        mapnr(mc, 7, S("VID_PAGE"))
        mc.sync()
        mc.phys[SCHED_PAGE * SLOT + S("VR_SPA") - 0xC000] ^= 0xFF
        before = bytes(mc.phys[SCHED_PAGE * SLOT:(SCHED_PAGE + 1) * SLOT])
        cpu = mc.run("nxb_spa_install")
        mc.sync()
        if bool(cpu.fc) != refuse:
            raise Fail(f"nxb_spa_install with VR_TAILA ${v:04X}: CF {cpu.fc}")
        changed = bytes(mc.phys[SCHED_PAGE * SLOT:(SCHED_PAGE + 1) * SLOT]) != before
        if changed != (not refuse) or mc.mmu[2] != SCHED_PAGE:
            raise Fail(f"nxb_spa_install with VR_TAILA ${v:04X}: page A written {changed}, "
                       f"MMU2 {mc.mmu[2]}")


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


def fuzz_list(rng, i):
    """An abs list sector: no terminator, 12 page ops, reads at offset 8191 n 255, junk."""
    ops = []
    shape = i % 4
    count = 170 if shape == 0 else rng.randint(1, 170)
    pages = 0
    for k in range(count):
        r = rng.random()
        if shape == 1 and pages < 12 and (k % 6 == 0 or count - k <= 12 - pages):
            ops.append((0, 1, 0))
            pages += 1
            continue
        if r < 0.6 or (shape == 0 and r < 0.9) or shape == 1:
            n = rng.choice((rng.randint(1, 8), rng.randint(1, 8), rng.randint(1, 255), 255))
            off = rng.choice((rng.randint(0, 8191), 8191, 8190, max(0, 8192 - n),
                              min(8191, 8193 - n), rng.randint(0x1F00, 0x1FFF),
                              rng.randint(0, 0xFFFF)))
            if shape == 2 and k % 5 == 0:
                n, off = 255, 8191
            elif shape == 1:                    # legal reads: the page steps are reached
                n, off = rng.randint(1, 8), rng.randint(0, 7000)
            ops.append((n, off & 255, off >> 8 & 255))
        elif r < 0.72 or shape == 0:
            ops.append((0, 1, 0))
        elif r < 0.84:
            ops.append((0, 2, 0))
        elif shape == 0:
            ops.append((0, 2, 0))
        elif r < 0.87:
            ops.append((0, 3, 0))
        elif r < 0.91:
            ops.append((0, rng.randint(4, 255), rng.randint(0, 255)))
        elif r < 0.94:
            ops.append((0, 0, rng.randint(1, 255)))
        else:
            ops.append(tuple(rng.randint(0, 255) for _ in range(3)))
    lst = bytearray(b"".join(bytes(op) for op in ops))
    lst += bytes(rng.randint(0, 255) for _ in range(512 - len(lst))) if shape == 0 else \
        bytes(512 - len(lst))
    return bytes(lst)


def skip_to(pos):
    """skip256 control ops (code k + 3) that advance a position by pos rounded down to 256."""
    ops, k = [], pos // 256
    while k:
        step = min(252, k)
        ops.append((step + 3, 0))
        k -= step
    return ops


def fuzz_rel(rng, i):
    """A rel list sector: 256 ops and no terminator, skips that carry out of L at H = $5F,
    reads at L = $FF n 255 on the last page, skip256 runs past the last page, junk."""
    shape = i % 5
    ops = []
    if shape == 1:                              # near a page end: skips carry at H = $5F
        ops += skip_to(rng.randrange(8) * 8192 + 7936)
    elif shape == 2:                            # the last page's last 256 bytes
        ops += skip_to(9 * 8192 + 7936)
        ops += [(rng.choice((255, 254, 200)), rng.choice((1, 2, 255))) for _ in range(3)]
    elif shape == 3:                            # skip256 runs past the last page
        ops += [(255, 0)] * rng.randint(1, 6) + [(rng.randint(4, 255), 0)] * rng.randint(0, 3)
    count = 256 if shape == 0 else rng.randint(len(ops) + 1, 256)
    while len(ops) < count:
        r = rng.random()
        if shape in (0, 1, 2) and r < 0.8 or r < 0.55:
            skip = rng.choice((0, rng.randint(0, 255), 255, rng.randint(150, 255)))
            ops.append((skip, rng.choice((rng.randint(1, 8), rng.randint(1, 255), 255))))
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
    """200 seeded random abs list sectors through K1 and 200 rel ones through KR: no write
    outside the surface pages (and the allowed cells), no MMU2 page past the picture's last,
    the routine returns."""
    rng = random.Random(0x5A5A)
    for name, make in (("vid_spa_k1", fuzz_list), ("vid_spa_kr", fuzz_rel)):
        for i in range(200):
            lst = make(rng, i)
            pix = bytes(rng.randint(0, 255) for _ in range(512 * 3))
            prev = np.frombuffer(bytes(rng.randint(0, 255) for _ in range(256)) * 320,
                                 np.uint8).reshape(320, 256)
            mc = base()
            put_surface(mc, prev)
            mc.sync()
            before = bytes(mc.phys)
            card = FuzzCard(lst + pix)
            try:
                run(mc, name, card, budget=2_000_000)
            except Stop as e:
                raise Fail(f"fuzz {i} {name}: {e}") from None
            stray_writes(before, bytes(mc.phys), allow())
            check_pages(mc, f"fuzz {i} {name}")


def case_sentinel():
    """A full list sector with no terminator (K1: 170 read ops, the last two bytes poisoned;
    KR: 256 read ops), the bytes after the buffer poisoned with read ops: the frame ends at
    the sentinel, exactly the list and one pixel sector read, the reads applied."""
    rng = random.Random(7)
    pix = bytes(rng.randint(0, 255) for _ in range(512))
    prev = np.zeros((320, 256), np.uint8)
    abs_lst = b"".join(bytes((3, (k * 40) & 255, (k * 40) >> 8)) for k in range(170)) + b"\x07\x01"
    rel_lst = bytes((3, 2)) * 256
    cases = (("vid_spa_k1", abs_lst, S("VR_SPA_BUF") + 512, [(k * 40, 3) for k in range(170)]),
             ("vid_spa_kr", rel_lst, S("VR_SPA_RBUF") + 514, [(k * 5 + 3, 2) for k in range(256)]))
    for name, lst, poison, reads in cases:
        want = prev.copy().reshape(-1)
        at = 0
        for a, n in reads:
            want[a:a + n] = np.frombuffer(pix, np.uint8, n, at)
            at += n
        mc = base()
        mc.mem[poison:poison + 6] = b"\x05\x10\x00\x05\x20\x00"
        put_surface(mc, prev)
        mc.sync()
        before = bytes(mc.phys)
        card = frame_card(lst + pix)
        run(mc, name, card)
        if card.pos != len(card.stream):
            raise Fail(f"{name}: card at {card.pos} of {len(card.stream)}")
        stray_writes(before, bytes(mc.phys), allow())
        if not np.array_equal(get_surface(mc), want.reshape(320, 256)):
            raise Fail(f"{name}: surface is not the {len(reads)} reads")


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
    (K1 and KR), HL' in the ring: the surface and the card position never change, HL' advances
    by 2, BC' and DE' come back."""
    base_hl = S("vidAudBuf") + 0x40
    for name in CHECKED:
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
    """AF', BC', DE', HL' hold sentinels before each decoder (no interrupts) and after."""
    for name in DECODERS:
        prev, fb, want = short_frame(FORM[name])
        mc = base()
        put_surface(mc, prev)
        mc.sync()
        run(mc, name, frame_card(fb))
        got = dict(mc.cpu.alt)
        if {r: got[r] for r in ALT} != ALT or got["f"] != ALT_F:
            raise Fail(f"{name}: alternate set {got}")
        if not np.array_equal(get_surface(mc), want):
            raise Fail(f"{name}: surface")


CASES = [
    (3, "k0 k1 kr match the reference", case_reference),
    (3, "k1 kr confined (fuzz)", case_fuzz),
    (3, "k1 kr stop at the sentinel", case_sentinel),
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
