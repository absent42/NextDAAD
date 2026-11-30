#!/usr/bin/env python3
"""tests/sparse_replay.py - replay an encoded sparse clip on the encoder's timeline.

Reads the clip's own sections (kind, sector count, list entries, page ops)
and walks them with the encoder's cost model and three-screen schedule
(nxv2enc.SparseClock) and the player's pacing: picture k is released at its
release point (kP until a slip), paints, then switches by the switch rule
(nxv2switch); a loop top a whole period or more past its release point drops
the deficit (SLIP=) and moves every later release point. late counts pictures
ending past their due point (the play log's SPA middle field), slips the
SLIP= field.
Stress terms: a scale on every section's work per sound form, a scale on
kind 2 work, extra T a list entry or card byte of a kind 2 picture. Kind 2
work includes SPARSE_K["play"]: a clip planned at another play replays its
own prediction at --sparse-scale (its play / the current one).

--debug prices full pictures for the plain DEBUG build (a DEBUG leg's prediction).

Usage: python tests/sparse_replay.py [--scale-stereo S] [--scale-mono S]
           [--sparse-scale S] [--extra-te T] [--extra-tb T] [--debug] CLIP.VID...
"""
import argparse
import pathlib
import sys
from types import SimpleNamespace

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "authoring-kit" / "lib"))

import nxv2enc as E          # noqa: E402
import nxv2sparse as S       # noqa: E402


def read_sections(path):
    """(hdr, [(kind, sectors, entries, page_ops)]) of a sparse clip, the opening section included."""
    buf = pathlib.Path(path).read_bytes()
    hdr = E.unpack_header(buf)
    if not hdr["sparse"]:
        raise ValueError(f"{path}: not a sparse clip")
    apad = E.audio_pad_bytes(hdr["audio_bytes_per_frame"], raw=True)
    pos, out = E.HEADER_SIZE, []
    for _ in range(hdr["frame_count"] + 1):
        count, kind = buf[pos + apad - 2], buf[pos + apad - 1]
        pos += apad
        entries, pages = picture_ops(buf, pos) if kind == S.KIND_SPARSE else (0, 0)
        out.append((kind, count, entries, pages))
        pos += count * S.SECTOR
    return hdr, out


def picture_ops(buf, at=0):
    """(read ops, next-page ops) in the sparse picture starting at buf[at]."""
    entries = pages = 0
    while True:
        lst, nsec = buf[at:at + S.SECTOR], 1
        for i in range(S.LIST_OPS):
            skip, j = lst[2 * i], lst[2 * i + 1]
            if j:
                entries += 1
            elif skip == 0:
                return entries, pages
            elif skip == 1:
                nsec += 1
            elif skip == 2:
                break
            elif skip == 3:
                pages += 1
        at += S.SECTOR * (1 + nsec)


def picture_entries(buf, at=0):
    """Read ops in the sparse picture starting at buf[at]."""
    return picture_ops(buf, at)[0]


def timeline_sections(tl):
    """[(kind, sectors, entries, page_ops)] of an nxv2enc.sparse_timeline result."""
    out = []
    for s in tl.sections:
        n = (len(s.picture) + S.SECTOR - 1) // S.SECTOR + (s.kind == S.KIND_FULL_PAL)
        out.append((s.kind, n) + (picture_ops(s.picture) if s.kind == S.KIND_SPARSE else (0, 0)))
    return out


def form_of(hdr):
    return "stereo" if hdr["channels"] == 2 else "mono"


def rate_of(hdr):
    """A rate whose sound samples a frame equal the header's sound bytes (the player's period);
    the header's fps x 10 byte rounds 18.92 to 18.9, one sample longer."""
    ch = hdr["channels"]
    samples = hdr["audio_bytes_per_frame"] // ch
    for fps in (hdr["fps_x10"] / 10.0, round(E.RATE_STEREO / samples, 2)):
        if E.audio_layout(fps, ch, raw=True)[1] == samples:
            return fps
    raise ValueError(f"no rate gives {samples} samples a frame")


def replay(hdr, sections, scale=1.0, extra_tb=0.0, margin=None, extra_te=0.0,
           sparse_scale=1.0, debug=False):
    """Walk the sections on three screens (nxv2enc.SparseClock). extra_tb,
    extra_te: added T a card byte, a list entry of a sparse picture;
    sparse_scale: a sparse picture's work only. margin: also flag pictures
    returning past D + (1 - margin) P or switching past D + P. debug: full
    pictures priced for the plain DEBUG build (nxv2enc.sparse_costs). Returns a dict."""
    form = form_of(hdr)
    w, h, fps = hdr["raw_width"], hdr["height"], rate_of(hdr)
    clock = E.SparseClock(w, h, fps, form, debug=debug)
    c, P = clock.c, clock.P
    margin = E.SPARSE_LATE_MARGIN if margin is None else margin
    rel0 = 0.0                       # release point of picture k is rel0 + kP
    scene, scr, j = 0, [None] * S.SCREENS, 0     # scene of each screen's picture
    late = slips = forced_n = on_unforced = unforced = over_margin = 0
    worst = 0.0
    lates = []
    hows = dict(direct=0, copper=0, next=0)
    screen_waits = palette_waits = 0
    for i, (kind, sectors, entries, pages) in enumerate(sections[1:]):
        k = i
        rel = rel0 + k * P
        if clock.t_cpu - rel >= P - 1e-6:          # vid_run.paced drops the deficit
            slips += 1
            rel0 = clock.t_cpu - k * P
            rel = clock.t_cpu
        due = rel + P
        if kind == S.KIND_NONE:
            start = max(rel, clock.t_cpu)
            clock.t_cpu = start + c["none"] * clock.tax * scale
            continue
        if kind == S.KIND_FULL_PAL:
            scene += 1
        forced = scr[j % S.SCREENS] != scene
        if kind == S.KIND_SPARSE:
            plan = SimpleNamespace(entries=entries, sectors=sectors, page_ops=pages)
            work = sparse_scale * (E.sparse_picture_t(plan, form) + extra_tb * 512 * sectors
                                   + extra_te * entries)
        else:
            work = c["full"][kind == S.KIND_FULL_PAL]
        r = clock.picture(kind, work * scale, rel, due)
        clock.commit(r)
        hows[r["how"]] += 1
        screen_waits += r["wait_screen"] > 0
        palette_waits += r["wait_pal"] > 0
        end = r["end"]
        lt = (r["s"] - due) / P
        lates.append(lt)
        worst = max(worst, lt)
        if end > due + 1e-6:
            late += 1
        if r["ret"] > due + (1 - margin) * P + 1e-6 or r["s"] > due + P + 1e-6:
            over_margin += 1
        if forced:
            forced_n += 1
        else:
            unforced += 1
            on_unforced += end <= due + 1e-6
        scr[j % S.SCREENS] = scene
        j += 1
    pics = sum(1 for s in sections[1:] if s[0] != S.KIND_NONE)
    n = len(sections) - 1
    return dict(form=form, frames=n, pictures=pics, none=n + 1 - pics, left_out=n - pics,
                late=late, slips=slips, forced=forced_n, worst=worst, over_margin=over_margin,
                on_time=on_unforced / unforced if unforced else 1.0,
                avg_fps=fps * pics / n if n else 0.0, lates=lates, direct=hows["direct"],
                copper=hows["copper"], next_window=hows["next"], screen_waits=screen_waits,
                palette_waits=palette_waits)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--scale-stereo", type=float, default=1.0)
    ap.add_argument("--scale-mono", type=float, default=1.0)
    ap.add_argument("--sparse-scale", type=float, default=1.0)
    ap.add_argument("--extra-te", type=float, default=0.0)
    ap.add_argument("--extra-tb", type=float, default=0.0)
    ap.add_argument("--debug", action="store_true", help="full pictures priced for the DEBUG build")
    ap.add_argument("--switches", action="store_true",
                    help="add the switch counts (direct, copper, next window) and the screen and "
                         "palette waits, as the SW and WAIT rows")
    a = ap.parse_args(argv)
    head = "clip\tsound\tframes\tpictures\tnone\tavg_fps\ton_time\tleft_out\tforced\tlate\tworst\tslips"
    print(head + ("\tdirect\tcopper\tnext\tscr_wait\tpal_wait" if a.switches else ""))
    for p in a.clips:
        hdr, secs = read_sections(p)
        sc = a.scale_stereo if form_of(hdr) == "stereo" else a.scale_mono
        r = replay(hdr, secs, sc, a.extra_tb, extra_te=a.extra_te, sparse_scale=a.sparse_scale,
                   debug=a.debug)
        line = "%s\t%s\t%d\t%d\t%d\t%.2f\t%.3f\t%d\t%d\t%d\t%.3f\t%d" % (
            pathlib.Path(p).stem, r["form"], r["frames"], r["pictures"], r["none"], r["avg_fps"],
            r["on_time"], r["left_out"], r["forced"], r["late"], r["worst"], r["slips"])
        if a.switches:
            line += "\t%d\t%d\t%d\t%d\t%d" % (r["direct"], r["copper"], r["next_window"],
                                              r["screen_waits"], r["palette_waits"])
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
