#!/usr/bin/env python3
"""tests/sparse_price.py - price clips on the sparse two-screen timeline with fitted costs.

Each picture is painted to the hidden screen, which holds the picture shown two switches
ago. Painting starts at the previous switch; the source frame is the one due when the paint
lands; the switch is at the later of landing and due; a source frame is left out when
lateness reaches a period. The clip's first picture is painted before sound starts (switch at
0). A picture is full (raw model) when it is one of the first two of the clip or of a scene,
or when a full picture is cheaper; else sparse (sparse_proto.plan_frame, relq, gap per policy).

Work of a sparse picture (T, armed) = a x (picture_t fast open + RAW_FRAME_OV_T) + RAW_K tf
+ glue_t; a full picture: raw_frame_t total less its sound term. The sound term is charged as
a share of elapsed time (RAW_K tsnd x padded sectors a period over the period), so landing =
start + work / (1 - share). The period is 625 samples x RAW_SAMPLE_T.

Usage: python tests/sparse_price.py --fit FIT.json --cache DIR --out RESULTS.json
           [--jobs N] [--dither 0.5,0] [--gaps 4,8,12,16] CLIP...
       python tests/sparse_price.py --fit FIT.json --summary RESULTS.json
"""
import argparse
import contextlib
import io
import json
import math
import pathlib
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
for _p in (REPO / "authoring-kit" / "lib", REPO / "tests"):
    sys.path.insert(0, str(_p))

import nxv2enc as E          # noqa: E402
import sparse_fit as sf      # noqa: E402
import sparse_proto as sp    # noqa: E402

FPS = 25
SECONDS = "10"
FORMS = ("stereo", "mono")
CHANNELS = {"stereo": 2, "mono": 1}
GAPS = (4, 6, 8, 10, 12, 16)
EPS = 1e-6


def period_t(form):
    return E.audio_layout(FPS, CHANNELS[form], raw=True)[1] * E.RAW_SAMPLE_T[form]


def costs(fit, form):
    """Per-form constants: period, sound share, full picture work (palette, none), sparse
    picture overhead terms."""
    p = period_t(form)
    full = {pal: E.raw_frame_t(320, 256, 320, FPS, form, palette=pal) for pal in (True, False)}
    snd = full[False]["snd_t"]
    k = E.RAW_K[form]
    return dict(period=p, share=snd / p, snd_t=snd,
                full={pal: full[pal]["total_t"] - snd for pal in full},
                a=fit["armed"][form], frame_ov=E.RAW_FRAME_OV_T, tf=k["tf"],
                glue=full[False]["glue_t"])


def sparse_work(c, fq, cf):
    return cf["a"] * (sf.picture_t(c, fq) + cf["frame_ov"]) + cf["tf"] + cf["glue"]


def uncompressed_fps(cf):
    """Constant rate of plain raw 320x256: one full picture a frame, sound by elapsed time."""
    return min(FPS, FPS * cf["period"] * (1 - cf["share"]) / cf["full"][False])


# ---------------------------------------------------------------------------
# Frames
# ---------------------------------------------------------------------------

def extract(src):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ex = E._extract_source(src, 320, 256, FPS, "00:00:00", SECONDS, None, None)
    return ex


def quantise(ex, amp):
    """(surfaces (N, 320, 256) uint8, scene id a frame) as sparse_proto.clip_frames
    quantises, at dither amplitude amp (palette and dither)."""
    orig = ex["orig"]
    n = len(orig)
    starts = [0] + [c for c in E.detect_scene_cuts(ex["chg"]) if 0 < c < n]
    bounds = starts + [n]
    scene = np.zeros(n, np.int32)
    surf = np.empty((n, 320, 256), np.uint8)
    for s, (a, b) in enumerate(zip(bounds, bounds[1:])):
        scene[a:b] = s
        pal = E.scene_palette(orig, a, b, amplitude=amp)
        prev = None
        for f in range(a, b):
            idx, _ = E.dither_quantize(orig[f], pal, amplitude=amp, prev_idx=prev,
                                       hysteresis_eps=E.HYSTERESIS_EPS if prev is not None
                                       else None)
            prev = idx
            surf[f] = idx.T
    return surf, scene


def frames(src, amp, cache):
    """Cached quantised frames of one clip at one dither."""
    key = pathlib.Path(cache) / ("%s_d%s.npz" % (_slug(src), amp))
    if key.exists():
        z = np.load(key)
        return z["surf"], z["scene"]
    return None


def _slug(src):
    p = pathlib.Path(src)
    return "%s_%s" % (p.parent.name, p.stem.replace(" ", "_"))


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------

class Planner:
    """plan_frame counts cached by (hidden frame, target frame, gap)."""

    def __init__(self, surf):
        self.surf = surf
        self.memo = {}
        self.calls = 0
        self.secs = 0.0

    def counts(self, a, f, g):
        key = (a, f, g)
        if key not in self.memo:
            t0 = time.perf_counter()
            p = sp.plan_frame(self.surf[a], self.surf[f], gap=g, form="relq")
            self.secs += time.perf_counter() - t0
            self.calls += 1
            self.memo[key] = dict(entries=p.entries, list_sectors=p.list_sectors,
                                  pixel_sectors=p.pixel_sectors, carry=0)
        return self.memo[key]


def timeline(planner, scene, cf, fq, gaps):
    """-> dict of the run: shown frames, fps, on-time share, worst lateness (periods), left
    out, full pictures (forced, chosen), gap wins."""
    n = len(scene)
    P = cf["period"]
    tax = 1.0 / (1.0 - cf["share"])
    shown, sw = [0], 0.0
    on_time = forced = chosen_full = 0
    worst = 0.0
    wins = {g: 0 for g in gaps}
    lates = []

    def work(k, f):
        if k < 2 or scene[f] != scene[shown[k - 2]]:
            return cf["full"][bool(scene[f] != scene[shown[k - 1]])], "forced", None
        full = cf["full"][bool(scene[f] != scene[shown[k - 1]])]
        best, bg = None, None
        for g in gaps:
            w = sparse_work(planner.counts(shown[k - 2], f, g), fq, cf)
            if best is None or w < best:
                best, bg = w, g
        return (full, "full", None) if full < best else (best, "sparse", bg)

    while True:
        k, last = len(shown), shown[-1]
        f = last + 1
        if f >= n:
            break
        for _ in range(8):
            w, kind, g = work(k, f)
            land = sw + w * tax
            fd = max(last + 1, int(math.floor(land / P + EPS)))
            if fd <= f or fd >= n:
                break
            f = fd
        if f >= n or (fd >= n and land >= n * P):
            break
        due = f * P
        switch = max(land, due)
        late = (switch - due) / P
        lates.append(late)
        worst = max(worst, late)
        on_time += land <= due + EPS
        forced += kind == "forced"
        chosen_full += kind == "full"
        if g is not None:
            wins[g] += 1
        shown.append(f)
        sw = switch
    span = shown[-1] + 1
    pics = len(shown) - 1                       # the opening picture is not timed
    return dict(frames=n, shown=len(shown), fps=FPS * len(shown) / n,
                on_time=on_time / pics if pics else 1.0, worst=worst,
                left_out=n - len(shown), forced=forced, chosen_full=chosen_full,
                wins={str(g): v for g, v in wins.items()}, span=span)


def price_clip(src, fit, cache, dithers, gaps):
    """Every run of one clip: {dither: {form: {policy: run}}}, plus plan timing."""
    cache = pathlib.Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    fq = fit["fit"]["QA"]
    cfs = {f: costs(fit, f) for f in FORMS}
    out = dict(src=str(src), runs={}, plan_calls=0, plan_secs=0.0)
    ex = None
    t0 = time.time()
    for amp in dithers:
        got = frames(src, amp, cache)
        if got is None:
            if ex is None:
                ex = extract(src)
            got = quantise(ex, amp)
            np.savez(cache / ("%s_d%s.npz" % (_slug(src), amp)), surf=got[0], scene=got[1])
        surf, scene = got
        pl = Planner(surf)
        runs = {}
        for form in FORMS:
            runs[form] = {"best": timeline(pl, scene, cfs[form], fq, gaps)}
            for g in gaps:
                runs[form][str(g)] = timeline(pl, scene, cfs[form], fq, (g,))
        out["runs"][str(amp)] = runs
        out["scenes_%s" % amp] = int(scene.max()) + 1
        out["plan_calls"] += pl.calls
        out["plan_secs"] += pl.secs
    out["wall"] = time.time() - t0
    return out


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def name_of(src):
    p = pathlib.Path(src)
    par = p.parent.name
    if par == "test-clips":
        return p.stem
    if par == "VIDEO" and "URBAN" in str(p):
        return "Urban Upstart " + p.stem
    if par == "VIDEO":
        return "Rollercoaster " + p.stem
    return p.stem.split("_1080")[0].replace("_", " ")


def summary(results, fit, out=print):
    cfs = {f: costs(fit, f) for f in FORMS}
    clips = sorted(results, key=lambda r: name_of(r["src"]).lower())
    dithers = sorted({d for r in clips for d in r["runs"]}, key=lambda d: -float(d))
    out("## Per clip (gap: cheapest of %s per picture)" % ", ".join(str(g) for g in GAPS))
    out("")
    out("fps = average shown frames a second; on time = share of shown pictures switched at "
        "their due time; worst = worst lateness in periods; out = source frames left out "
        "(of the clip's frames); full = forced full pictures.")
    for d in dithers:
        out("")
        out("### Dither %s" % d)
        out("")
        out("| Clip | frames | scenes | stereo fps | on time | worst | out | mono fps | on time "
            "| worst | out | full |")
        out("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in clips:
            if d not in r["runs"]:
                continue
            s, m = r["runs"][d]["stereo"]["best"], r["runs"][d]["mono"]["best"]
            out("| %s | %d | %d | %.1f | %.0f%% | %.2f | %d | %.1f | %.0f%% | %.2f | %d | %d |" % (
                name_of(r["src"]), s["frames"], r.get("scenes_%s" % d, 0), s["fps"],
                100 * s["on_time"], s["worst"], s["left_out"], m["fps"], 100 * m["on_time"],
                m["worst"], m["left_out"], s["forced"]))
    out("")
    out("## Spread over the corpus")
    out("")
    out("| Setting | clips | avg >= 24 | >= 22 | >= 20 | on time >= 90% | >= 50% | median fps "
        "| slowest |")
    out("|---|---|---|---|---|---|---|---|---|")
    for d in dithers:
        for form in FORMS:
            rs = [(name_of(r["src"]), r["runs"][d][form]["best"]) for r in clips
                  if d in r["runs"]]
            fps = sorted(x["fps"] for _, x in rs)
            slow = min(rs, key=lambda t: t[1]["fps"])
            out("| sparse %s, dither %s | %d | %d | %d | %d | %d | %d | %.1f | %.1f (%s) |" % (
                form, d, len(rs), sum(f >= 24 for f in fps), sum(f >= 22 for f in fps),
                sum(f >= 20 for f in fps), sum(x["on_time"] >= 0.9 for _, x in rs),
                sum(x["on_time"] >= 0.5 for _, x in rs), float(np.median(fps)), slow[1]["fps"],
                slow[0]))
    for form in FORMS:
        u = uncompressed_fps(cfs[form])
        n = len(clips)
        out("| uncompressed %s, any dither | %d | %d | %d | %d | %d | %d | %.1f | %.1f (every "
            "clip) |" % (form, n, n * (u >= 24), n * (u >= 22), n * (u >= 20),
                         n * (u >= 24.999), n * (u >= 24.999), u, u))
    out("")
    d0 = dithers[0]
    out("## Ten weakest clips (sparse stereo, dither %s, by average fps)" % d0)
    out("")
    out("| Clip | stereo %s | mono %s |" % (d0, d0) + "".join(
        " stereo %s | mono %s |" % (d, d) for d in dithers[1:]))
    out("|---|---|---|" + "---|---|" * len(dithers[1:]))
    weak = sorted(clips, key=lambda r: r["runs"][d0]["stereo"]["best"]["fps"])[:10]

    def cell(r, d, form):
        if d not in r["runs"]:
            return " - |"
        x = r["runs"][d][form]["best"]
        return " %.1f fps, %.0f%% on time |" % (x["fps"], 100 * x["on_time"])
    for r in weak:
        out("| %s |" % name_of(r["src"]) + "".join(cell(r, d, f) for d in dithers
                                                   for f in FORMS))
    out("")
    out("## Gap setting")
    out("")
    out("| Setting | cheapest gap a picture, mean fps | " + " | ".join(
        "gap %d fixed" % g for g in GAPS) + " | pictures won by %s |" % " / ".join(
        str(g) for g in GAPS))
    out("|---|---|" + "---|" * len(GAPS) + "---|")
    for d in dithers:
        for form in FORMS:
            rs = [r["runs"][d][form] for r in clips if d in r["runs"]]
            wins = [sum(x["best"]["wins"][str(g)] for x in rs) for g in GAPS]
            out("| %s, dither %s | %.2f | " % (form, d, np.mean([x["best"]["fps"] for x in rs]))
                + " | ".join("%.2f" % np.mean([x[str(g)]["fps"] for x in rs]) for g in GAPS)
                + " | %s |" % " / ".join(str(w) for w in wins))
    calls = sum(r["plan_calls"] for r in clips)
    secs = sum(r["plan_secs"] for r in clips)
    out("")
    out("plan_frame: %d calls, %.1f ms a call; clip wall time (extraction, quantising, "
        "pricing) %.0f s in total" % (calls, 1000 * secs / max(calls, 1),
                                      sum(r["wall"] for r in clips)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("clips", nargs="*")
    ap.add_argument("--fit", required=True)
    ap.add_argument("--cache", default=str(REPO / "tests" / "out" / "sparse" / "frames"))
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--dither", default="0.5,0")
    ap.add_argument("--gaps", default=",".join(str(g) for g in GAPS))
    ap.add_argument("--summary")
    a = ap.parse_args(argv)
    fit = json.loads(pathlib.Path(a.fit).read_text())
    if a.summary:
        summary(json.loads(pathlib.Path(a.summary).read_text()), fit)
        return 0
    dithers = [float(x) for x in a.dither.split(",")]
    gaps = tuple(int(x) for x in a.gaps.split(","))
    res = []
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = {ex.submit(price_clip, c, fit, a.cache, dithers, gaps): c for c in a.clips}
        for fu in as_completed(futs):
            try:
                r = fu.result()
            except Exception as e:                    # report and go on
                print("FAILED %s: %r" % (futs[fu], e), flush=True)
                continue
            res.append(r)
            s = r["runs"][str(dithers[0])]["stereo"]["best"]
            print("%-40s %.0f s  stereo %.1f fps %.0f%% on time" % (
                name_of(r["src"]), r["wall"], s["fps"], 100 * s["on_time"]), flush=True)
            if a.out:
                pathlib.Path(a.out).write_text(json.dumps(res, indent=0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
