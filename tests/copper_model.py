#!/usr/bin/env python3
"""Copper model from the FPGA core RTL (3.02.05), for the sparse switch contract.

RAM: 1024 16-bit words. CPU side (zxnext.vhd 6025-6044, 4509-4531, 5464-5473): NR $61 sets the
write address bits 7-0, NR $62 the mode (bits 7-6) and address bits 10-8; NR $63 on an even
address stores the byte, on an odd one writes the word (stored byte the MSB, this byte the LSB);
NR $60 writes one byte (even address the MSB, odd the LSB); both step the address.

Execution (copper.vhd 54-120), one step a 28 MHz cycle with (cvc, hc_ula): a mode change resets
the list address to 0 when the new mode is 01 or 11 and executes nothing that cycle; mode 11
restarts at cvc 0, hc 0; in a running mode, the cycle after a MOVE only clears its write pulse;
WAIT (bit 15) advances when cvc equals bits 8-0 and hc >= bits 14-9 x 8 + 12; MOVE writes bits
7-0 to register bits 14-8 unless the register is 0 (a NOP), and advances. The write reaches the
register two cycles after the MOVE (zxnext.vhd 5292-5306: copper_req one cycle after the pulse,
then the register write). $FFFF waits for line 511, which cvc never reaches: a HALT.

    python tests\\copper_model.py      (self-checks)
"""
import random
import sys

HALT = 0xFFFF


def wait(line, h=0):
    return 0x8000 | h << 9 | line


def move(reg, val):
    return reg << 8 | val


class Copper:
    """The copper with its RAM. enabled = False: an absent copper (RAM writes kept, never
    executes)."""

    def __init__(self, enabled=True):
        self.ram = [0] * 1024
        self.waddr, self.stored = 0, 0
        self.mode = 0               # nr_62_copper_mode
        self.last = 0               # last_state_s
        self.pc = 0                 # copper_list_addr_s
        self.dout = 0
        self.flight = []            # [cycles left, reg, val]: writes on their way
        self.enabled = enabled
        self.moves = 0

    # ---- CPU side
    def nr_write(self, n, v):
        """A next register write from the CPU; True when it is a copper register."""
        a = self.waddr
        if n == 0x60:
            if a & 1 == 0:
                self.stored = v
                self.ram[a >> 1] = self.ram[a >> 1] & 0xFF | v << 8
            else:
                self.ram[a >> 1] = self.ram[a >> 1] & 0xFF00 | v
            self.waddr = (a + 1) & 0x7FF
        elif n == 0x61:
            self.waddr = a & 0x700 | v
        elif n == 0x62:
            self.mode = v >> 6
            self.waddr = a & 0xFF | (v & 7) << 8
        elif n == 0x63:
            if a & 1 == 0:
                self.stored = v
            else:
                self.ram[a >> 1] = self.stored << 8 | v
            self.waddr = (a + 1) & 0x7FF
        else:
            return False
        return True

    # ---- execution
    def step(self, cvc, hc, nextreg):
        """One 28 MHz cycle at raster (cvc, hc_ula); nextreg(reg, val) receives the writes
        that land in this cycle."""
        if self.flight:
            for f in self.flight:
                f[0] -= 1
            while self.flight and self.flight[0][0] <= 0:
                _, r, v = self.flight.pop(0)
                nextreg(r, v)
        if not self.enabled:
            return
        if self.last != self.mode:
            self.last = self.mode
            if self.mode in (1, 3):
                self.pc = 0
            self.dout = 0
        elif self.mode == 3 and cvc == 0 and hc == 0:
            self.pc, self.dout = 0, 0
        elif self.mode:
            if self.dout:
                self.dout = 0
            else:
                w = self.ram[self.pc]
                if w & 0x8000:
                    if cvc == w & 0x1FF and hc >= ((w >> 9) & 0x3F) * 8 + 12:
                        self.pc = (self.pc + 1) & 0x3FF
                else:
                    if w >> 8:
                        self.dout = 1
                        self.moves += 1
                        self.flight.append([2, w >> 8, w & 0xFF])
                    self.pc = (self.pc + 1) & 0x3FF
        else:
            self.dout = 0

    def idle(self):
        """True when stepping changes nothing until the mode is written: stopped, halted on
        line 511, or absent, with no write in flight and no mode change pending."""
        if self.flight or self.dout or self.last != self.mode:
            return False
        if not self.enabled or self.mode == 0:
            return True
        return self.mode == 1 and self.ram[self.pc] & 0x81FF == 0x81FF

    def waiting(self):
        """(line, hc threshold) of the WAIT the copper is on, else None."""
        if not self.enabled or self.flight or self.dout or self.last != self.mode \
                or self.mode not in (1, 2):
            return None
        w = self.ram[self.pc]
        if not w & 0x8000:
            return None
        return w & 0x1FF, ((w >> 9) & 0x3F) * 8 + 12

    def run(self, t0, t1, raster, nextreg):
        """Cycles t0 .. t1 - 1 (absolute 28 MHz T); raster(t) -> (cvc, hc_ula);
        nextreg(reg, val, t). A WAIT is jumped to the first cycle that satisfies it,
        everything else is stepped: the same writes at the same T as step() each cycle."""
        t = t0
        while t < t1:
            if self.idle():
                return
            w = self.waiting()
            if w is not None:
                nt = raster.next_at(t, *w)
                if nt is None or nt >= t1:
                    return
                t = nt
            cvc, hc = raster(t)
            self.step(cvc, hc, lambda n, v, t=t: nextreg(n, v, t))
            t += 1


class Raster:
    """lines x line_t T, 4 T an hc_ula; absolute T 0 = cvc 0, hc 0."""

    def __init__(self, lines, line_t):
        self.lines, self.line_t = lines, line_t

    def __call__(self, t):
        a, r = divmod(t, self.line_t)
        return a % self.lines, r // 4

    def next_at(self, t, line, hmin):
        """The first T >= t with cvc = line and hc >= hmin, None when that never comes."""
        if line >= self.lines or hmin * 4 >= self.line_t:
            return None
        a, r = divmod(t, self.line_t)
        if a % self.lines == line:
            return t if r >= hmin * 4 else a * self.line_t + hmin * 4
        a += 1
        a += (line - a) % self.lines
        return a * self.line_t + hmin * 4


# --------------------------------------------------------------------------- self-checks

def load(cu, words, mode=0x40):
    for n, v in ((0x62, 0), (0x61, 0)):
        cu.nr_write(n, v)
    for w in words:
        cu.nr_write(0x63, w >> 8)
        cu.nr_write(0x63, w & 0xFF)
    cu.nr_write(0x62, mode)


def case_ram_writes():
    """NR $63 pairs commit on the odd byte (MSB first); NR $60 writes single bytes; NR $62
    sets address bits 10-8, NR $61 bits 7-0."""
    cu = Copper()
    cu.nr_write(0x62, 0x01)
    cu.nr_write(0x61, 0x02)               # byte address $102: word $81
    cu.nr_write(0x63, 0x12)
    assert cu.ram[0x81] == 0, "an even NR $63 byte wrote RAM"
    cu.nr_write(0x63, 0x34)
    assert cu.ram[0x81] == 0x1234, hex(cu.ram[0x81])
    cu.nr_write(0x60, 0xAB)
    assert cu.ram[0x82] == 0xAB00
    cu.nr_write(0x60, 0xCD)
    assert cu.ram[0x82] == 0xABCD and cu.waddr == 0x106
    cu.nr_write(0x62, 0x47)
    assert cu.mode == 1 and cu.waddr == 0x706


def case_one_shot():
    """Mode 01 runs from index 0 once: WAIT(10), MOVE($12, 7), WAIT(12), MOVE($7F, 0), HALT
    writes $12 at line 10 hc 12 plus 3 cycles (mode change cycle excluded) and $7F at line 12,
    then nothing in two more fields."""
    r = Raster(311, 1824)
    cu = Copper()
    load(cu, [wait(10), move(0x12, 7), wait(12), move(0x7F, 0), HALT])
    log = []
    cu.run(0, 311 * 1824 * 3, r, lambda n, v, t: log.append((n, v)))
    assert log == [(0x12, 7), (0x7F, 0)], log
    # instants by stepping
    cu = Copper()
    load(cu, [wait(10), move(0x12, 7), HALT])
    at = []
    for t in range(0, 11 * 1824):
        cu.step(*r(t), lambda n, v, t=t: at.append(t))
    # WAIT advances at T 48 (hc 12), MOVE at 49, the register written two cycles later
    assert at == [10 * 1824 + 48 + 1 + 2], at


def case_nop_move_cycles():
    """A MOVE leaves an idle cycle; a NOP (MOVE 0, 0) does not and writes nothing."""
    r = Raster(311, 1824)
    for words, want in (([wait(5), move(0x43, 1), move(0x12, 9), HALT], [(0x43, 51), (0x12, 53)]),
                        ([wait(5), 0x0000, move(0x12, 9), HALT], [(0x12, 52)])):
        cu = Copper()
        load(cu, words)
        got = []
        for t in range(0, 6 * 1824):
            cu.step(*r(t), lambda n, v, t=t: got.append((n, t - 5 * 1824)))
        assert got == want, (words, got)


def case_restart_rules():
    """Writing the same mode again does not restart; stop then $40 restarts at 0; mode 11
    restarts every field at cvc 0."""
    r = Raster(311, 1824)
    cu = Copper()
    load(cu, [wait(3), move(0x7F, 1), HALT])
    log = []
    cu.run(0, 4 * 1824, r, lambda n, v, t: log.append(v))
    cu.nr_write(0x62, 0x40)               # same value: no restart
    cu.run(4 * 1824, 311 * 1824 + 4 * 1824, r, lambda n, v, t: log.append(v))
    assert log == [1], log
    t = 311 * 1824 + 4 * 1824
    cu.nr_write(0x62, 0x00)
    cu.run(t, t + 17, r, lambda n, v, t: log.append(v))     # the copper sees the stop
    cu.nr_write(0x62, 0x40)
    cu.run(t + 17, t + 311 * 1824, r, lambda n, v, t: log.append(v))
    assert log == [1, 1], log
    cu = Copper()
    load(cu, [wait(3), move(0x7F, 2), HALT], mode=0xC0)
    log = []
    cu.run(0, 3 * 311 * 1824, r, lambda n, v, t: log.append(v))
    assert log == [2, 2, 2], log


def case_absent():
    """An absent copper keeps its RAM but never writes."""
    r = Raster(311, 1824)
    cu = Copper(enabled=False)
    load(cu, [wait(3), move(0x12, 1), HALT])
    log = []
    cu.run(0, 2 * 311 * 1824, r, lambda n, v, t: log.append(v))
    assert not log and cu.ram[1] == move(0x12, 1)


def case_run_equals_step():
    """run() in uneven chunks (WAITs jumped) and step() every cycle give the same writes at
    the same T for random one-shot programs on 311, 312 and 264-line rasters, a stop written
    part way through included."""
    rng = random.Random(7)
    for lines, lt in ((311, 1824), (312, 1792), (264, 1824)):
        r = Raster(lines, lt)
        for k in range(12):
            words = []
            for _ in range(rng.randint(1, 4)):
                words.append(wait(rng.randrange(lines), rng.randrange(0, 50)))
                words.append(rng.choice([0, move(0x12, rng.randrange(1, 100)),
                                         move(0x43, rng.randrange(256))]))
            words.append(HALT)
            t0 = rng.randrange(lines * lt)
            span = 2 * lines * lt
            stop = t0 + rng.randrange(span) if k % 3 == 0 else None
            a, b = Copper(), Copper()
            load(a, words)
            load(b, words)
            la, lb = [], []
            for t in range(t0, t0 + span):
                if t == stop:
                    a.nr_write(0x62, 0)
                a.step(*r(t), lambda n, v, t=t: la.append((n, v, t)))
            t = t0
            while t < t0 + span:
                d = min(rng.randint(4, 23), t0 + span - t)
                if stop is not None and t <= stop < t + d:
                    b.run(t, stop, r, lambda n, v, tt: lb.append((n, v, tt)))
                    b.nr_write(0x62, 0)
                    b.run(stop, t + d, r, lambda n, v, tt: lb.append((n, v, tt)))
                else:
                    b.run(t, t + d, r, lambda n, v, tt: lb.append((n, v, tt)))
                t += d
            assert la == lb, (lines, words, stop, la, lb)


CASES = [
    (38, "copper - RAM writes", case_ram_writes),
    (38, "copper - one-shot program", case_one_shot),
    (38, "copper - MOVE and NOP cycles", case_nop_move_cycles),
    (38, "copper - restart rules", case_restart_rules),
    (38, "copper - absent", case_absent),
    (38, "copper - run equals step", case_run_equals_step),
]


def main():
    bad = 0
    for _s, name, fn in CASES:
        try:
            fn()
            print(f"  ok   {name}")
        except Exception as e:
            bad += 1
            print(f"  FAIL {name}: {type(e).__name__}: {e}")
    print(f"copper_model: {len(CASES) - bad} passed, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
