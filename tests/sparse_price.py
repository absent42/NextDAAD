#!/usr/bin/env python3
"""tests/sparse_price.py - price clips on the encoder's sparse timeline.

Each clip's first 10 seconds are extracted at 320x256, 25 fps; scenes and
palettes are the encoder's (nxv2enc.sparse_scenes) at each dither, and the
timeline is nxv2enc.sparse_timeline in stereo and mono: the encoder's cost
model (SPARSE_K and the raw model's terms), its quantiser hold rule, its
three-screen switch and its leave-out rule. FIT.json (tests/sparse_fit.py
--json) is checked against SPARSE_K, which carries the same fit rounded (tf
less the bench frames' page ops).

Usage: python tests/sparse_price.py --fit FIT.json [--out RESULTS.json]
           [--jobs N] [--dither 0.5,0] [--hold hidden]
           [--settings stereo:0.5,mono:0] [--leave-rule switch,return] CLIP...
       python tests/sparse_price.py --fit FIT.json --summary RESULTS.json
       python tests/sparse_price.py --fit FIT.json --rules-summary RESULTS.json
"""
import argparse
import contextlib
import io
import json
import pathlib
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "authoring-kit" / "lib"))

import nxv2enc as E          # noqa: E402

FPS = 25
SECONDS = "10"
FORMS = ("stereo", "mono")


TE_CHECK_T = 18.0      # the per-entry bound check a SPA1 fit includes and the player dropped


def fit_check(fit):
    """Lines naming any SPARSE_K term that is not the fit's, rounded. A SPA1 fit's te holds
    the bound check; an RS1 fit's tf holds the bench frames' page ops (SPARSE_K page_t)."""
    q, k, bad = fit["fit"]["QA"], E.SPARSE_K, []
    spa1 = not fit["geo"].get("page_ops", False)       # part 2 lists: SPA1
    pg = [g["Q"].get("page_ops", 0) for g in fit["geo"]["slots"].values()]
    less = {"te": TE_CHECK_T if spa1 else 0.0, "tb": 0.0,
            "tf": 0.0 if spa1 else k["page_t"] * sum(pg) / len(pg)}
    for name, tol in (("te", 0.01), ("tb", 0.001), ("tf", 1.0)):
        if abs(q[name] - less[name] - k[name]) > tol:
            bad.append(f"SPARSE_K {name} {k[name]} against the fit's {q[name]:.4f}")
    for form in FORMS:
        if abs(fit["armed"][form] - k["armed"][form]) > 1e-5:
            bad.append(f"SPARSE_K armed {form} {k['armed'][form]} against {fit['armed'][form]:.6f}")
    return bad


def uncompressed_fps(form):
    """Constant rate of plain raw 320x256: one full picture a frame."""
    c = E.sparse_costs(320, 256, FPS, form)
    return min(FPS, FPS * c["period"] * (1 - c["share"]) / c["full"][False])


def extract(src, cache):
    key = pathlib.Path(cache) / ("%s_ex.npz" % _slug(src))
    if key.exists():
        z = np.load(key)
        return dict(orig=z["orig"], chg=z["chg"], nframes=len(z["orig"]))
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ex = E._extract_source(src, 320, 256, FPS, "00:00:00", SECONDS, None, None)
    np.savez(key, orig=ex["orig"], chg=ex["chg"])
    return ex


def _slug(src):
    p = pathlib.Path(src)
    return "%s_%s" % (p.parent.name, p.stem.replace(" ", "_"))


def run_of(tl):
    pics = [s for s in tl.sections if s.kind != 3]
    off = [(s.late * tl.period_t) / 28000.0 for s in pics] or [0.0]   # S - D, ms at 28 MHz
    return dict(frames=tl.frames, shown=tl.shown, fps=tl.avg_fps, on_time=tl.on_time,
                worst=tl.worst_late, left_out=tl.left_out, forced=tl.forced_full,
                chosen_full=sum(s.kind in (0, 1) and not s.forced for s in pics),
                sparse=sum(s.kind == 2 for s in pics),
                off_worst_ms=max(off), off_mean_ms=sum(off) / len(off),
                direct=tl.direct, copper=tl.copper, next_window=tl.next_window,
                screen_waits=tl.screen_waits, palette_waits=tl.palette_waits)


def price_clip(src, cache, dithers, hold, settings=None, rules=(E.SPARSE_LEAVE_RULES[0],)):
    """{dither: {form: run}} of one clip; settings [(form, dither)] in place of
    every form at every dither; a rule other than the default keys its runs form/rule."""
    cache = pathlib.Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    ex = extract(src, cache)
    E._quant_memo_enable()          # rules share each (frame, palette) dither plan
    out = dict(src=str(src), runs={}, hold=hold)
    pairs = settings or [(form, amp) for amp in dithers for form in FORMS]
    for amp in dict.fromkeys(a for _, a in pairs):
        scene_of, pals, _cuts = E.sparse_scenes(ex, amp)
        runs = out["runs"].setdefault(str(amp), {})
        for form in [f for f, a in pairs if a == amp]:
            for rule in rules:
                key = form if rule == E.SPARSE_LEAVE_RULES[0] else "%s/%s" % (form, rule)
                runs[key] = run_of(E.sparse_timeline(ex["orig"], scene_of, form, amp, hold,
                                                     palettes=pals, leave_rule=rule))
        out["scenes_%s" % amp] = int(scene_of.max()) + 1
    E._quant_memo_disable()
    out["wall"] = time.time() - t0
    return out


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


def clip_line(r, d):
    cells = []
    for key, x in r["runs"][d].items():
        cells.append("%s %.1f fps %.0f%% on time, %d left out, %d forced full, worst %.2f" % (
            key, x["fps"], 100 * x["on_time"], x["left_out"], x["forced"], x["worst"]))
    return "%s, dither %s: %s" % (name_of(r["src"]), d, "; ".join(cells))


def rule_table(results, out=print):
    """One row a clip, setting and leave rule: the switch study's fields."""
    out("| Clip | sound, dither | rule | fps | left out | on time | worst S-D ms | mean S-D ms "
        "| direct | copper | next window | screen waits | palette waits |")
    out("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = []
    for r in sorted(results, key=lambda r: name_of(r["src"]).lower()):
        for d, runs in r["runs"].items():
            for key, x in runs.items():
                form, _, rule = key.partition("/")
                rows.append((name_of(r["src"]), "%s %s" % (form, d), rule or E.SPARSE_LEAVE_RULES[0], x))
    for nm, st, rule, x in rows:
        out("| %s | %s | %s | %.2f | %d | %.0f%% | %+.1f | %+.1f | %d | %d | %d | %d | %d |" % (
            nm, st, rule, x["fps"], x["left_out"], 100 * x["on_time"], x["off_worst_ms"],
            x["off_mean_ms"], x["direct"], x["copper"], x["next_window"], x["screen_waits"],
            x["palette_waits"]))
    groups = {}
    for nm, st, rule, x in rows:
        groups.setdefault((st, rule), []).append(x)
    out("")
    out("| sound, dither | rule | clips | mean fps | left out | worst S-D ms | direct | copper "
        "| next window |")
    out("|---|---|---|---|---|---|---|---|---|")
    for (st, rule), xs in sorted(groups.items()):
        out("| %s | %s | %d | %.2f | %d | %+.1f | %d | %d | %d |" % (
            st, rule, len(xs), float(np.mean([x["fps"] for x in xs])),
            sum(x["left_out"] for x in xs), max(x["off_worst_ms"] for x in xs),
            sum(x["direct"] for x in xs), sum(x["copper"] for x in xs),
            sum(x["next_window"] for x in xs)))


def summary(results, out=print):
    clips = sorted(results, key=lambda r: name_of(r["src"]).lower())
    dithers = sorted({d for r in clips for d in r["runs"]}, key=lambda d: -float(d))
    out("## Per clip (encoder timeline, hold %s)" % (clips[0].get("hold", "?") if clips else "?"))
    out("")
    out("fps = average shown frames a second; on time = share of shown pictures, forced full "
        "ones apart, painted by their due time; worst = worst lateness in periods; out = source "
        "frames left out; full = forced full pictures.")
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
            s, m = r["runs"][d]["stereo"], r["runs"][d]["mono"]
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
            rs = [(name_of(r["src"]), r["runs"][d][form]) for r in clips if d in r["runs"]]
            fps = sorted(x["fps"] for _, x in rs)
            slow = min(rs, key=lambda t: t[1]["fps"])
            out("| sparse %s, dither %s | %d | %d | %d | %d | %d | %d | %.1f | %.1f (%s) |" % (
                form, d, len(rs), sum(f >= 24 for f in fps), sum(f >= 22 for f in fps),
                sum(f >= 20 for f in fps), sum(x["on_time"] >= 0.9 for _, x in rs),
                sum(x["on_time"] >= 0.5 for _, x in rs), float(np.median(fps)), slow[1]["fps"],
                slow[0]))
    for form in FORMS:
        u = uncompressed_fps(form)
        out("| uncompressed %s, any dither | %d | | | | | | %.1f | |" % (form, len(clips), u))
    out("")
    out("clip wall time (extraction, quantising, planning) %.0f s in total"
        % sum(r["wall"] for r in clips))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("clips", nargs="*")
    ap.add_argument("--fit", required=True)
    ap.add_argument("--cache", default=str(REPO / "tests" / "out" / "sparse" / "frames"))
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--dither", default="0.5,0")
    ap.add_argument("--hold", choices=E.SPARSE_HOLDS, default="hidden")
    ap.add_argument("--summary")
    ap.add_argument("--settings", help="form:dither pairs in place of every form at every "
                    "dither, e.g. stereo:0.5,mono:0")
    ap.add_argument("--leave-rule", default=E.SPARSE_LEAVE_RULES[0],
                    help="comma list of nxv2enc.SPARSE_LEAVE_RULES to price")
    ap.add_argument("--rules-summary", help="RESULTS.json: the per-rule table")
    a = ap.parse_args(argv)
    fit = json.loads(pathlib.Path(a.fit).read_text())
    bad = fit_check(fit)
    print("SPARSE_K: " + ("; ".join(bad) if bad else "agrees with the fit"), flush=True)
    if a.rules_summary:
        rule_table(json.loads(pathlib.Path(a.rules_summary).read_text()))
        return 1 if bad else 0
    if a.summary:
        summary(json.loads(pathlib.Path(a.summary).read_text()))
        return 1 if bad else 0
    dithers = [float(x) for x in a.dither.split(",")]
    settings = ([(p.split(":")[0], float(p.split(":")[1])) for p in a.settings.split(",")]
                if a.settings else None)
    rules = tuple(a.leave_rule.split(","))
    res = []
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = {ex.submit(price_clip, c, a.cache, dithers, a.hold, settings, rules): c
                for c in a.clips}
        for fu in as_completed(futs):
            try:
                r = fu.result()
            except Exception as e:                    # report and go on
                print("FAILED %s: %r" % (futs[fu], e), flush=True)
                continue
            res.append(r)
            for d in r["runs"]:
                print(clip_line(r, d), flush=True)
            if a.out:
                pathlib.Path(a.out).write_text(json.dumps(res, indent=0))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
