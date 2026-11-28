"""Sparse video screen switch model: raster, safe window and the switch rule.

Shared by the encoder timeline and the player agreement test. Times are T
(28 MHz, 4 T per hc_ula) from the sound clock start; raster lines are cvc.
"""

import math
from collections import namedtuple

START_LAT_T = 700           # clock start after the ULA field tick (provisional)
COPPER_T = 56               # WAIT fires 12 hc_ula into its line, then the MOVE
T_PER_BYTE = {"stereo": 896.0, "mono": 1799.64}
TO_FIELDS = 3               # screen wait that takes the copper to be absent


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


Switch = namedtuple("Switch", "s how decided window")


class SwitchModel:
    """D2 steps 2-4 for one picture shape and sound form on one raster."""

    def __init__(self, h, form, raster=BENCH, poll_t=200.0, arm_t=0.0):
        self.raster = raster
        self.window = Window(h, raster)
        self.poll_t = float(poll_t)
        self.arm_t = float(arm_t)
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

    def switch(self, ready_t, due_t, prev_window, prev_s=None):
        """Switch instant for a picture painted by ready_t with due point due_t.

        prev_window: window of the previous switch (None: no previous switch).
        prev_s: its instant; ready_t before it is refused (D2 step 1 waits).
        how: "direct" (CPU write at the poll), "copper" (program A),
        "next" (program B: the bot_c after the next top_c)."""
        if prev_s is not None and ready_t < prev_s:
            raise ValueError(f"ready {ready_t:.1f} T before the pending switch at {prev_s:.1f} T")
        r, w = self.raster, self.window
        t0 = max(ready_t, due_t - self.early_t)
        k = 0
        while True:
            t = t0 + k * self.poll_t
            cvc = r.abs_line(t) % r.lines
            in_w = w.in_window(cvc)
            fresh = in_w and self.window_id(t) != prev_window
            due = t >= due_t
            if in_w and fresh and (due or cvc == w.topm):
                return Switch(t, "direct", t, self.window_id(t))
            if due:
                if in_w:
                    s = self.next_copper(self._next_line(t, w.top_c)) + COPPER_T
                    return Switch(s, "next", t, self.window_id(s))
                c = self.next_copper(t)
                done = t + self.arm_t
                if done >= c:
                    # step 4: the beam reached bot_c while loading: write directly
                    return Switch(done, "direct", t, self.window_id(done))
                s = c + COPPER_T
                return Switch(s, "copper", t, self.window_id(s))
            # nothing changes until the next event: jump to the first poll after it
            if not in_w:
                ev = self.next_copper(t)
            elif fresh:
                ev = self._next_line(t, w.topm)
            else:
                ev = self.next_copper(t)
            ev = min(ev, due_t)
            k = max(k + 1, math.ceil((ev - t0) / self.poll_t))
