"""Sparse video screen switch model: raster, safe window and the switch rule.

Shared by the encoder timeline and the player agreement test. Times are T
(28 MHz, 4 T per hc_ula) from the sound clock start; raster lines are cvc.
"""

import math
from collections import namedtuple

START_LAT_T = 700           # T from the ULA field tick to the play clock's start; stereo PH agrees
COPPER_T = 52               # line start to NR $12: WAIT at hc_ula 12, NOP, MOVE, 2 cycles
COPPER_PAL_T = 1            # more when the NOP is MOVE NR $43 (a MOVE leaves an idle cycle)
COPPER_NOW_T = 5            # start write to NR $12 when the WAIT is already met
T_PER_BYTE = {"stereo": 896.0, "mono": 1799.64}
TO_FIELDS = 3               # screen wait that takes the copper to be absent
# player switch path offsets (T): reads are the play pointer's HL' read and NR $1F's
PATH_KEYS = ("w2_s", "w2_x", "cvc", "due_cvc", "due_rr", "due_wr", "topm_rr", "topm_wr",
             "cu_a", "wrap", "stale", "back")


class Raster(namedtuple("Raster", "lines line_t int_cvc int_t start_lat_t")):
    """Field of `lines` lines of `line_t` T; the field tick is at cvc
    `int_cvc`, `int_t` T in; the clock starts `start_lat_t` T after it."""
    __slots__ = ()

    @property
    def offset(self):
        """T from cvc 0 of the tick's field to clip time 0."""
        return self.int_cvc * self.line_t + self.int_t + self.start_lat_t

    def abs_line(self, t):
        """Line count from cvc 0 of the tick's field at clip time t."""
        return math.floor((self.offset + t) / self.line_t)

    def line_start(self, a):
        """Clip time at which absolute line a starts."""
        return a * self.line_t - self.offset

    def cvc_at(self, t):
        """Raster line (float, mod lines) at clip time t."""
        return ((self.offset + t) / self.line_t) % self.lines


BENCH = Raster(311, 1824, 248, 8, START_LAT_T)


def picture_rows(h):
    """Display rows (y1, y2) of an h-row picture, as the player centres it."""
    y1 = (256 - h) // 2
    return y1, y1 + h - 1


class Window:
    """Safe cvc lines [bot_c, topm] (circular) for an h-row picture."""

    def __init__(self, h, raster=BENCH):
        y1, y2 = picture_rows(h)
        self.lines = raster.lines
        self.bot_c = y2 - 31
        self.top_c = (y1 - 32) % self.lines
        self.topm = (self.top_c - 2) % self.lines
        self.length = (self.topm - self.bot_c) % self.lines + 1

    def in_window(self, cvc_int):
        return (cvc_int - self.bot_c) % self.lines < self.length


def early_bytes(h, form, raster=BENCH):
    """E in sound bytes: one byte under the row gap G = lines - window lines,
    so polling never starts inside the window before D's on any raster."""
    g = raster.lines - Window(h, raster).length
    return math.floor(g * raster.line_t / T_PER_BYTE[form]) - 1


Switch = namedtuple("Switch", "s how decided window ret", defaults=(None,))


class SwitchModel:
    """D2 steps 2-4 for one picture shape and sound form on one raster.

    poll_t: a step 3 pass; w2_t: a step 2 pass (None: polls start at max(ready, D - E));
    arm_t: decision to return, a number or {"direct": from the write, "copper", "next": from
    the decision}; path: PATH_KEYS offsets (missing ones 0)."""

    def __init__(self, h, form, raster=BENCH, poll_t=200.0, arm_t=0.0, w2_t=None, path=None):
        self.raster = raster
        self.window = Window(h, raster)
        self.poll_t = float(poll_t)
        if isinstance(arm_t, dict):
            self.arm = {k: float(arm_t[k]) for k in ("direct", "copper", "next")}
        else:
            self.arm = dict.fromkeys(("direct", "copper", "next"), float(arm_t))
        self.arm_t = self.arm["copper"]
        self.w2_t = None if w2_t is None else float(w2_t)
        self.path = {k: float((path or {}).get(k, 0.0)) for k in PATH_KEYS}
        self.early_t = early_bytes(h, form, raster) * T_PER_BYTE[form]
        # window ids count from the first window at or after clip time 0
        self._id0 = self._raw_id(0.0) + (not self.window.in_window(raster.abs_line(0.0) % raster.lines))

    def _next_line(self, t, c):
        """Start time of the first line c starting after t."""
        r = self.raster
        a = r.abs_line(t) + 1
        a += (c - a) % r.lines
        return r.line_start(a)

    def _raw_id(self, t):
        r, w = self.raster, self.window
        a = r.abs_line(t)
        start = a - (a % r.lines - w.bot_c) % r.lines
        return (start - w.bot_c) // r.lines

    def window_id(self, t):
        """Integer window count from the clock start; None in picture rows."""
        if not self.window.in_window(self.raster.abs_line(t) % self.raster.lines):
            return None
        return self._raw_id(t) - self._id0

    def next_copper(self, t):
        """Start of the first bot_c line after t; the WAIT's MOVE lands COPPER_T later."""
        return self._next_line(t, self.window.bot_c)

    def _line(self, t):
        return self.raster.abs_line(t) % self.raster.lines

    def _wrap(self, t):
        """The window test's wrap branch (a line below bot_c) after a read at t."""
        return self.path["wrap"] if self._line(t) < self.window.bot_c else 0.0

    def _direct(self, s, d, rr):
        """A direct write at s decided at d, the line re-read at rr (in the window: the write
        may follow on topm + 1, still clear of the picture)."""
        return Switch(s, "direct", d, self.window_id(rr), s + self.arm["direct"])

    def switch(self, ready_t, due_t, prev_window, prev_s=None, pal=False):
        """Switch for a picture whose step 2 starts at ready_t, due point due_t.

        prev_window: window of the previous switch (None: no previous switch).
        prev_s: its instant; ready_t before it is refused (D2 step 1 waits).
        s: the NR $12 write; decided: the deciding read (the play pointer's when due, else
        NR $1F's on topm); ret: the return to the frame loop. how: "direct" (CPU write after
        a re-read of the line under DI), "copper" (program A), "next" (program B: the bot_c
        after the next top_c); pal: the switch carries NR $43."""
        if prev_s is not None and ready_t < prev_s:
            raise ValueError(f"ready {ready_t:.1f} T before the pending switch at {prev_s:.1f} T")
        w, p = self.window, self.path
        cop = COPPER_T + (COPPER_PAL_T if pal else 0)
        if self.w2_t is None:
            p0 = max(ready_t, due_t - self.early_t)
        else:                                   # step 2 reads, then the first step 3 read
            r0 = ready_t + p["w2_s"]
            k = max(0, math.ceil((due_t - self.early_t - r0) / self.w2_t))
            p0 = r0 + k * self.w2_t + p["w2_x"]
        t = p0
        while True:
            if t >= due_t:
                c1 = t + p["due_cvc"]
                in_w = w.in_window(self._line(c1))
                w1 = self._wrap(c1)
                if in_w and self.window_id(c1) != prev_window:
                    rr = t + p["due_rr"] + w1
                    if w.in_window(self._line(rr)):
                        return self._direct(t + p["due_wr"] + w1 + self._wrap(rr), t, rr)
                    t = rr + p["back"]                     # left the window: poll again
                    continue
                if in_w:
                    s = self.next_copper(self._next_line(c1, w.top_c)) + cop
                    return Switch(s, "next", t, self.window_id(s), t + self.arm["next"] + w1)
                c = self.next_copper(c1)
                x = t + p["cu_a"] + w1                     # program A started
                if x >= c + self.raster.line_t:            # step 4: bot_c passed while loading
                    return self._direct(x + p["due_wr"] - p["due_cvc"], t, x)
                # a start inside the bot_c line past the WAIT's hc fires at once
                s = max(c + cop, x + COPPER_NOW_T + (COPPER_PAL_T if pal else 0))
                return Switch(s, "copper", t, self.window_id(s),
                              t + self.arm["copper"] + w1 + self._wrap(x))
            q = t + p["cvc"]
            if self._line(q) == w.topm:
                if self.window_id(q) != prev_window:
                    rr = q + p["topm_rr"]
                    if w.in_window(self._line(rr)):
                        return self._direct(q + p["topm_wr"] + self._wrap(rr), q, rr)
                    t = rr + p["back"]                     # re-read on topm + 1: poll on
                else:                                      # NR $7F read too: not fresh
                    step = self.poll_t + p["stale"]
                    end = self.raster.line_start(self.raster.abs_line(q) + 1)
                    n = max(1, min(math.ceil((end - q) / step), math.ceil((due_t - t) / step)))
                    t += n * step
                continue
            # nothing changes before D or the next topm read: jump to the first read after
            ev = min(due_t, self._next_line(q, w.topm) - p["cvc"])
            t += max(1, math.ceil((ev - t) / self.poll_t)) * self.poll_t
