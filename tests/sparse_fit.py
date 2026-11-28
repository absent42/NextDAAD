#!/usr/bin/env python3
"""tests/sparse_fit.py - sparse decoder costs from a bench session RS1 log (verb NXBS).

The log's rows name its layout: KR rows (S<n>R..) = sitting SPA1's (nxv2_bench_rows.RS1_SPA1;
R = vid_spa_kr on rel lists, Q = vid_spa_kq on relq lists, the part 2 geometry, page_ops=False);
no KR row = the present RS1 (Q only, Format lists with page ops, page_ops=True). The geometry
records its list form ("page_ops"; absent = part 2) and must match the log's.

Per decoder, over the six unarmed timed rows (slots 1-4, tiny, big):
  model A: T = E te + B tb + tf        E read entries, B = 512 x (list + pixel sectors)
  model B: as A with E' = E_nc + E_c x carry/common listing T (carry entries weighted)
T a frame = row T / reps - SPA_REP_HARNESS_T. The bench opens every sector through the
counted open, SPA_CROSS_T over the player's fast one; picture_t takes it off. A per-sector
term is not fitted: S = B / 512 exactly, so it would only move tb. Armed over unarmed is
T(S<n><d>A) / T(S<n><d>T) per capture, harness included in both rows.

Usage: python tests/sparse_fit.py NXBENCH.TXT --geo GEO.json [--frame <clip>:<pick> x4]
           [--sound 90=stereo,91=mono] [--control PREV_NXBENCH.TXT] [--json OUT]
       python tests/sparse_fit.py --selftest
--geo is read when it exists, else built from the four --frame specs (the bench clip's,
in slot order; extraction takes minutes) and written.
Exit 0: every sum row equal, no walked row, model A residuals within ACCEPT_PCT; 1 when
not; 2 on a refused log (a missing row, an open failure).
"""
import argparse
import json
import pathlib
import random
import sys
import tempfile

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
for _p in (REPO / "authoring-kit" / "lib", REPO / "tests" / "core303", REPO / "tests"):
    sys.path.insert(0, str(_p))

import nxv2_bench_rows as bench      # noqa: E402

FIELD_T = bench.LINES_PER_FRAME * bench.T_PER_LINE          # 567264
LINE_T = bench.T_PER_LINE
HARNESS_T = bench.SPA_REP_HARNESS_T
CROSS_T = bench.SPA_CROSS_T
SLOTS = bench.SPARSE_SLOTS
DECODERS = {"R": "rel", "Q": "relq"}
DEC_NAME = {"R": "KR", "Q": "KQ"}
# Listing T a read entry (common path, skip carrying out of the low byte), list bytes apart.
LIST_T = {"R": (133, 154), "Q": (92, 113)}
ARMED = ("2", "Y")
ACCEPT_PCT = 1.0
PREV_ARMED = {"stereo": 1.06181, "mono": 1.00784}          # nxv2enc RAW_K a (sitting 1c)
STAGED_SOUND = {90: "stereo", 91: "mono"}
CONTROL_PCT = 1.0
CONTROL_SUMS = ("NSM0", "TSTR", "TSLO", "TSUM")
CONTROL_COUNTS = ("TCN1",)
# Log layouts: the session table, its decoders, the list form its clip carried.
LAYOUTS = {"SPA1": dict(table=bench.RS1_SPA1, decoders=("R", "Q"), page_ops=False,
                        list_t=LIST_T),
           # KQ without the per-entry check: 18 T off both paths
           "RS1": dict(table=bench.SESSION_TABLES["RS1"], decoders=("Q",), page_ops=True,
                       list_t={"Q": (74, 95)})}
SPA1_DIR = REPO / "tests" / "core303" / "results" / "2026-11-27-ks3-legSPA1"
SPA1_PIN = dict(te=92.83, tb=16.539, tf=30052.0)


class FitError(Exception):
    pass


# ---------------------------------------------------------------------------
# Geometry of the bench frames
# ---------------------------------------------------------------------------

def plan_counts(plan):
    """Counts of a rel/relq/Format plan: entries, carry (skip carries out of the low byte),
    skip256 ops, sector ops, page changes at a read, page ops, read bytes, list and pixel
    sectors. A page op moves (p, HL) and leaves the linear position as it is."""
    pos = carry = s256 = sec = pages = pgo = 0
    for ch in plan.chunks:
        for op in ch.ops:
            if op[0] == "read":
                _, skip, n = op
                carry += (pos & 255) + skip > 255
                pages += (pos + skip) // 8192 != pos // 8192
                pos += skip + n
            elif op[0] == "skip256":
                s256 += 1
                pos += 256 * op[1]
            elif op[0] == "sector":
                sec += 1
            elif op[0] == "page":
                pgo += 1
    return dict(entries=plan.entries, carry=carry, skip256=s256, sector_ops=sec, pages=pages,
                page_ops=pgo, read_bytes=plan.read_bytes, list_sectors=plan.list_sectors,
                pixel_sectors=plan.pixel_sectors, widened=plan.widened)


def build_geo(specs, page_ops=True):
    """{"frames", "page_ops", "slots": {slot: {d: counts}}, "sums": {tag: R}} from the bench
    clip's specs; page_ops=False: SPA1's part 2 lists (KR rel and KQ relq)."""
    import sparse_bench_clip as sbc
    import sparse_proto as sp
    pairs = sbc.frame_pairs(specs)
    if page_ops:
        slots = {s: {"Q": plan_counts(sbc.plan(pairs[s]))} for s in SLOTS}
        sums = sbc.sums_of(pairs)
    else:
        slots, sums = {}, {}
        for s in SLOTS:
            slots[s] = {}
            for d, f in DECODERS.items():
                p = sp.plan_frame(*pairs[s], form=f)
                slots[s][d] = plan_counts(p)
                surf = sp.apply_frame(pairs[s][0], sp.frame_bytes(p), f)
                sums["S%s%sU" % (s, d)] = int(surf.astype(np.uint32).sum()) & 0xFFFF
    return dict(frames=list(specs), page_ops=page_ops, slots=slots, sums=sums)


def geo_page_ops(geo):
    """The geometry's list form; geometries written before Format lists carry no key."""
    return bool(geo.get("page_ops", False))


def load_geo(path, specs=None, page_ops=True):
    path = pathlib.Path(path)
    if path.exists():
        geo = json.loads(path.read_text())
        if specs and list(specs) != geo["frames"]:
            raise FitError("--geo %s was built from other frame specs" % path)
        if geo_page_ops(geo) != page_ops:
            raise FitError("--geo %s holds %s lists, the log's clip %s" % (
                path, *(("Format" if x else "part 2") for x in (geo_page_ops(geo), page_ops))))
        return geo
    if not specs:
        raise FitError("--geo %s does not exist and no --frame specs to build it" % path)
    geo = build_geo(specs, page_ops)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(geo, indent=1))
    return geo


# ---------------------------------------------------------------------------
# The log
# ---------------------------------------------------------------------------

def row_t(row):
    """T of a timed row (O, R, F, D) on the bench long clock."""
    return (row[2] * bench.LINES_PER_FRAME + row[3]) * LINE_T


def read_log(path):
    """The log's sections, NXBS read through sitting SPA1's RS1 layout (KR and KQ rows), a
    superset of the present RS1's."""
    import raw_fit
    now = bench.SESSION_TABLES["RS1"]
    bench.SESSION_TABLES["RS1"] = bench.RS1_SPA1
    try:
        return raw_fit.read_sections(path)
    finally:
        bench.SESSION_TABLES["RS1"] = now


def log_layout(sections):
    """"SPA1" when the NXBS captures print KR rows, "RS1" when none does; mixed: FitError."""
    kr = {any(len(t) == 4 and t[0] == "S" and t[2] == "R" and t[3] in "UTA" for t in s.rows)
          for s in sections if s.verb == "NXBS"}
    if not kr:
        raise FitError("no NXBS capture in the log")
    if len(kr) > 1:
        raise FitError("NXBS captures with and without KR rows in one log")
    return "SPA1" if kr.pop() else "RS1"


def captures(sections, sound, layout="SPA1"):
    """{form: rows} for the NXBS captures; refuses a failed open, an error or a missing row."""
    want = [r[0] for r in LAYOUTS[layout]["table"] if r[1] in ("spsum", "sptim")]
    out = {}
    for s in sections:
        if s.verb != "NXBS":
            continue
        if s.failure or s.err:
            raise FitError("section %d: %s" % (s.index, s.failure or "ERR=%02X" % s.err))
        if s.clip not in sound:
            raise FitError("section %d: clip %s has no sound form (--sound)" % (s.index, s.clip))
        miss = [t for t in want if t not in s.rows]
        if miss:
            raise FitError("section %d (clip %s): rows missing: %s" % (s.index, s.clip,
                                                                        " ".join(miss)))
        form = sound[s.clip]
        if form in out:
            raise FitError("two NXBS captures for %s" % form)
        out[form] = dict(s.rows, _section=s.index, _clip=s.clip)
    if not out:
        raise FitError("no NXBS capture in the log")
    return out


def check_rows(caps, geo):
    """-> (sum lines, bad sums, walked rows)."""
    lines, bad, walked = [], [], []
    for form, rows in caps.items():
        for tag, want in sorted(geo["sums"].items()):
            got = rows[tag][1]
            ok = got == want
            lines.append("%-6s %s R=%04X want %04X %s" % (form, tag, got, want,
                                                         "equal" if ok else "DIFFERS"))
            if not ok:
                bad.append((form, tag))
        for tag, row in rows.items():
            if not tag.startswith("_") and row[0] == bench.RW1_WALK_O:
                walked.append((form, tag))
    return lines, bad, walked


def frame_times(rows, decs=tuple(DECODERS)):
    """{(d, slot): T a frame, harness removed} for one capture's unarmed timed rows."""
    return {(d, s): row_t(rows["S%s%sT" % (s, d)]) / rows["S%s%sT" % (s, d)][1] - HARNESS_T
            for d in decs for s in SLOTS}


def armed_ratios(rows, decs=tuple(DECODERS)):
    """{(d, slot): T(A) / T(T)} per rep, harness in both."""
    return {(d, s): (row_t(rows["S%s%sA" % (s, d)]) / rows["S%s%sA" % (s, d)][1])
            / (row_t(rows["S%s%sT" % (s, d)]) / rows["S%s%sT" % (s, d)][1])
            for d in decs for s in ARMED}


# ---------------------------------------------------------------------------
# The fit
# ---------------------------------------------------------------------------

def _x(c, d, model, lt=None):
    e = c["entries"]
    if model == "B":
        lo, hi = lt or LIST_T[d]
        e = e - c["carry"] + c["carry"] * hi / lo
    return [e, 512 * (c["list_sectors"] + c["pixel_sectors"]), 1.0]


def fit_decoder(times, geo, d, model="A", lt=None):
    """Least squares over the six slots -> dict(te, tb, tf, se, resid {slot: pct}, lt)."""
    lt = list(lt or LIST_T[d])
    X = np.array([_x(geo["slots"][s][d], d, model, lt) for s in SLOTS], float)
    y = np.array([times[(d, s)] for s in SLOTS], float)
    k, *_ = np.linalg.lstsq(X, y, rcond=None)
    r = y - X @ k
    dof = len(y) - 3
    cov = np.linalg.inv(X.T @ X) * (r @ r / dof if dof > 0 else 0.0)
    return dict(model=model, te=k[0], tb=k[1], tf=k[2], se=list(np.sqrt(np.diag(cov))),
                resid={s: 100 * r[i] / y[i] for i, s in enumerate(SLOTS)},
                model_t={s: float(X[i] @ k) for i, s in enumerate(SLOTS)}, lt=lt)


def listing_te(geo, d, lt=None):
    """Entry-weighted listing T an entry over the six slots."""
    lo, hi = lt or LIST_T[d]
    e = sum(geo["slots"][s][d]["entries"] for s in SLOTS)
    c = sum(geo["slots"][s][d]["carry"] for s in SLOTS)
    return (lo * (e - c) + hi * c) / e


def picture_t(c, f, fast=True):
    """Fitted unarmed T of one sparse picture of counts c; fast: the player's sector open."""
    d = f.get("d", "Q")
    x = _x(c, d, f["model"], f.get("lt"))
    s = c["list_sectors"] + c["pixel_sectors"]
    return x[0] * f["te"] + x[1] * f["tb"] + f["tf"] - (CROSS_T * s if fast else 0)


# ---------------------------------------------------------------------------
# The control run (NXBP on a clip, against an earlier log's same capture)
# ---------------------------------------------------------------------------

def control(sections, prev_sections):
    """[(tag, now, ref, verdict text, ok)] for each NXBP capture with a match in prev."""
    out = []
    ref_by = {}
    for s in prev_sections:
        if s.verb == "NXBP" and not s.failure:
            ref_by.setdefault(s.clip, []).append(s)
    for s in sections:
        if s.verb != "NXBP" or s.clip not in ref_by:
            continue
        ref = ref_by[s.clip][-1]
        peers = [p for c, v in ref_by.items() for p in v]
        for tag, now in s.rows.items():
            old = ref.rows.get(tag)
            if old is None:
                out.append((s.clip, tag, now, None, "no reference row", False))
                continue
            if tag == "IDEN":
                ok = now == old
                why = "equal" if ok else "DIFFERS"
            elif tag in CONTROL_SUMS:
                ok = now[1:3] == old[1:3]
                why = "sum equal" if ok else "SUM DIFFERS"
            elif tag in CONTROL_COUNTS or tag == "TCHK":
                a = (now[2] & 0xFF) << 16 | now[1] if tag != "TCHK" else now[1]
                b = (old[2] & 0xFF) << 16 | old[1] if tag != "TCHK" else old[1]
                pct = 100.0 * (a - b) / b
                ok = abs(pct) <= CONTROL_PCT and (tag != "TCHK" or (now[0] == old[0] and abs(
                    100.0 * (now[2] - old[2]) / old[2]) <= CONTROL_PCT))
                why = "count %+.3f%%" % pct
            else:
                tn, to = row_t(now) / now[1], row_t(old) / old[1]
                pct = 100.0 * (tn - to) / to
                sp = [row_t(p.rows[tag]) / p.rows[tag][1] for p in peers if tag in p.rows]
                spread = 100.0 * (max(sp) - min(sp)) / min(sp) if sp else 0.0
                ok = abs(pct) <= CONTROL_PCT
                why = "T %+.3f%% (that session's spread over %d captures %.3f%%)" % (
                    pct, len(sp), spread)
            out.append((s.clip, tag, now, old, why, ok))
    return out


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def run(log, geo, sound=None, prev=None, out=print):
    """-> (exit code, result dict). The log's rows choose the layout (log_layout); the
    geometry must hold the same list form."""
    import nxv2enc
    sound = sound or STAGED_SOUND
    secs = read_log(log)
    layout = log_layout(secs)
    lay = LAYOUTS[layout]
    decs = lay["decoders"]
    if geo_page_ops(geo) != lay["page_ops"]:
        raise FitError("the log is in the %s layout (%s lists), the geometry holds %s lists" % (
            layout, *(("Format" if x else "part 2") for x in (lay["page_ops"], geo_page_ops(geo)))))
    caps = captures(secs, sound, layout)
    lines, bad, walked = check_rows(caps, geo)
    out("Layout %s: decoders %s, %s lists" % (layout, " ".join(DEC_NAME[d] for d in decs),
                                               "Format (page ops)" if lay["page_ops"] else "part 2"))
    out("")
    out("Sum rows (expected = sparse_bench_clip sums of the rebuilt frames):")
    for ln in lines:
        out("  " + ln)
    if walked:
        out("Walked rows (O=01, not a figure, RE-RUN): %s" % walked)
    res = dict(layout=layout, fit={}, armed={}, frames={}, sums_ok=not bad, walked=walked)
    out("")
    out("Geometry (rebuilt plans, gap 8):")
    out("  slot dec entries carry skip256 secops pageops read_bytes list pixel")
    for s in SLOTS:
        for d in decs:
            c = geo["slots"][s][d]
            out("  %-4s %-3s %7d %5d %7d %6d %7d %10d %4d %5d" % (
                s, DEC_NAME[d], c["entries"], c["carry"], c["skip256"], c["sector_ops"],
                c.get("page_ops", 0), c["read_bytes"], c["list_sectors"], c["pixel_sectors"]))
    times = {form: frame_times(rows, decs) for form, rows in caps.items()}
    forms = sorted(times)
    out("")
    out("T a frame, harness (%d T a rep) removed, counted opens included:" % HARNESS_T)
    out("  slot dec " + " ".join("%12s" % f for f in forms) + "   diff")
    for s in SLOTS:
        for d in decs:
            v = [times[f][(d, s)] for f in forms]
            out("  %-4s %-3s " % (s, DEC_NAME[d]) + " ".join("%12.1f" % x for x in v)
                + "   %+.3f%%" % (100 * (max(v) - min(v)) / min(v)))
    mean = {k: sum(times[f][k] for f in forms) / len(forms) for k in times[forms[0]]}
    res["frames"] = {"%s%s" % (d, s): v for (d, s), v in mean.items()}
    worst = 0.0
    ref = nxv2enc.SPARSE_K
    for d in decs:
        lt = lay["list_t"][d]
        out("")
        out("%s (%s lists), mean of the captures:" % (
            DEC_NAME[d], "Format" if lay["page_ops"] else DECODERS[d]))
        for model in ("A", "B"):
            f = fit_decoder(mean, geo, d, model, lt)
            f["d"] = d
            res["fit"]["%s%s" % (d, model)] = f
            out("  model %s: te %.2f (se %.2f)  tb %.4f (se %.4f)  tf %.0f (se %.0f)" % (
                model, f["te"], f["se"][0], f["tb"], f["se"][1], f["tf"], f["se"][2]))
            out("    residuals %: " +"  ".join("%s %+.3f" % (s, f["resid"][s]) for s in SLOTS))
            if model == "A":
                worst = max(worst, max(abs(v) for v in f["resid"].values()))
        fa = res["fit"]["%sA" % d]
        if d == "Q":
            out("  model A beside the encoder's SPARSE_K: te %.2f / %.2f  tb %.4f / %.3f  "
                "tf %.0f / %.0f" % (fa["te"], ref["te"], fa["tb"], ref["tb"], fa["tf"], ref["tf"]))
        lo, hi = lt
        out("  listing: %d T common, %d carry; entry-weighted over the slots %.2f T; 16 T a "
            "stream byte" % (lo, hi, listing_te(geo, d, lt)))
        out("  tb - 16 = %.3f T a byte = %.0f T a sector in the bench (%d of it the counted "
            "open), %.0f with the fast open" % (fa["tb"] - 16, (fa["tb"] - 16) * 512, CROSS_T,
                                                (fa["tb"] - 16) * 512 - CROSS_T))
    out("")
    out("Armed over unarmed (T(A) / T(T) a rep):")
    for form, rows in sorted(caps.items()):
        r = armed_ratios(rows, decs)
        for d in decs:
            out("  %-6s %s: " % (form, DEC_NAME[d]) + "  ".join(
                "slot %s %.5f" % (s, r[(d, s)]) for s in ARMED))
        q = sum(r[("Q", s)] for s in ARMED) / len(ARMED)
        res["armed"][form] = q
        out("  %-6s KQ mean %.5f (sitting 1c a %.5f, %+.3f%%; SPARSE_K %.5f)" % (
            form, q, PREV_ARMED[form], 100 * (q / PREV_ARMED[form] - 1), ref["armed"][form]))
    ctl = []
    if prev:
        ctl = control(secs, read_log(prev))
        out("")
        out("Control (NXBP against %s):" % prev)
        for clip, tag, now, old, why, ok in ctl:
            out("  %03d %s now %s ref %s: %s %s" % (clip, tag, now, old, why,
                                                    "agrees" if ok else "DOES NOT AGREE"))
    res["control_ok"] = all(c[5] for c in ctl)
    res["max_resid_A"] = worst
    code = 0 if (not bad and not walked and worst <= ACCEPT_PCT and res["control_ok"]) else 1
    out("")
    out("VERDICT: sums %s, walked rows %d, model A max residual %.3f%% (limit %.1f)%s -> exit %d"
        % ("all equal" if not bad else "%d DIFFER" % len(bad), len(walked), worst, ACCEPT_PCT,
           ("" if not prev else ", control %s" % ("agrees" if res["control_ok"] else "DOES NOT"
                                                  " AGREE")), code))
    return code, res


def to_json(res):
    def conv(v):
        if isinstance(v, dict):
            return {str(k): conv(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [conv(x) for x in v]
        if isinstance(v, (np.floating, np.integer)):
            return v.item()
        return v
    return json.dumps(conv(res), indent=1)


# ---------------------------------------------------------------------------
# Selftest: synthetic logs from known constants
# ---------------------------------------------------------------------------

SYNTH_GEO_SLOTS = {   # counts shaped like the bench frames
    "1": (2100, 220, 10, 99), "2": (2540, 270, 12, 67), "3": (2430, 260, 11, 63),
    "4": (1340, 310, 6, 51), "Y": (4000, 250, 31, 32), "G": (600, 320, 4, 125)}
SYNTH_K = {"R": (135.0, 16.55, 25000.0), "Q": (93.0, 16.52, 28000.0)}
SYNTH_K_RS1 = {"Q": (74.83, 16.539, 30052.0)}
SYNTH_ARMED = {"stereo": 1.0620, "mono": 1.0080}


def synth_geo(layout="SPA1"):
    lay = LAYOUTS[layout]
    slots = {}
    for s, (e, c, ls, ps) in SYNTH_GEO_SLOTS.items():
        slots[s] = {d: dict(entries=e + (30 if d == "Q" else 0), carry=c, skip256=0,
                            sector_ops=ps - ls, pages=8, page_ops=9 if lay["page_ops"] else 0,
                            read_bytes=ps * 500, list_sectors=ls, pixel_sectors=ps, widened=0)
                    for d in lay["decoders"]}
    sums = {"S%s%sU" % (s, d): (0x1234 * (i + 1)) & 0xFFFF
            for i, s in enumerate(SLOTS) for d in lay["decoders"]}
    return dict(frames=["synthetic"], page_ops=lay["page_ops"], slots=slots, sums=sums)


def _line(tag, o, r, total_t):
    lines = int(round(total_t / LINE_T))
    f, dd = divmod(lines, bench.LINES_PER_FRAME)
    return "%s O=%02X R=%04X F=%04X D=%04X" % (tag, o, r, f, dd & 0xFFFF)


def synth_log(geo, noise=0.003, seed=7, bad_sum=None, drop=None, walk=None, layout="SPA1"):
    rng = random.Random(seed)
    table = LAYOUTS[layout]["table"]
    kk = SYNTH_K if layout == "SPA1" else SYNTH_K_RS1
    out, stamp = [], 0x0D30
    for clip, form in sorted(STAGED_SOUND.items()):
        out += ["#NXB %04X" % stamp, "What now?", ">pick %d" % clip,
                "Clip %d armed - GO plays once, LOOP loops." % clip, "What next?", ">nxbs"]
        stamp += 0x0734
        for tag, kind, param, reps, _t, _s in table:
            if tag == drop or kind not in ("spsum", "sptim"):
                continue
            s, d = tag[1], tag[2]
            o = 1 if (form, tag) == walk else 0
            if tag[3] == "U":
                v = geo["sums"][tag] ^ (1 if (form, tag) == bad_sum else 0)
                out.append("%s O=%02X R=%04X F=0004 D=0010" % (tag, o, v))
                continue
            te, tb, tf = kk[d]
            c = geo["slots"][s][d]
            t = c["entries"] * te + 512 * (c["list_sectors"] + c["pixel_sectors"]) * tb + tf
            t = (t + HARNESS_T) * (SYNTH_ARMED[form] if tag[3] == "A" else 1.0)
            t *= 1 + rng.gauss(0, noise)
            out.append(_line(tag, o, reps, t * reps))
        out += [" FRM=0000/0000 ERR=00 OP=00 POS=000000 PASS=01",
                "RING   =0000/0000/00 FILL=0001 SNAP=00", "PLAY   =0000 NOM=0000 CHK=00000000",
                "LOG OK"]
    return "\r\n".join(out) + "\r\n"


def selftest():
    geo = synth_geo()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="sparse_fit_"))
    fails = []

    def go(name, text, g=None):
        p = tmp / (name + ".TXT")
        p.write_bytes(text.encode("ascii"))
        try:
            return run(p, g or geo, out=lambda *_: None)
        except FitError as e:
            return 2, str(e)

    for seed in range(1, 6):
        code, res = go("noisy%d" % seed, synth_log(geo, seed=seed))
        for d in DECODERS:
            f = res["fit"]["%sA" % d]
            for k, want in zip(("te", "tb"), SYNTH_K[d][:2]):
                err = 100 * abs(f[k] / want - 1)
                if err > 3.0:
                    fails.append("seed %d %s %s %.3f vs %.3f (%.2f%%)" % (seed, d, k, f[k],
                                                                         want, err))
        for form, want in SYNTH_ARMED.items():
            if abs(res["armed"][form] / want - 1) > 0.01:
                fails.append("seed %d armed %s %.5f vs %.5f" % (seed, form, res["armed"][form],
                                                                want))
    code, _ = go("badsum", synth_log(geo, bad_sum=("mono", "S3QU")))
    if code == 0:
        fails.append("a wrong sum row exited 0")
    code, _ = go("walked", synth_log(geo, walk=("stereo", "S1QT")))
    if code == 0:
        fails.append("a walked row exited 0")
    code, why = go("noarm", synth_log(geo, drop="SYQA"))
    if code != 2 or "SYQA" not in str(why):
        fails.append("a log missing SYQA was not refused (%s, %s)" % (code, why))
    clean, _ = go("clean", synth_log(geo, noise=0.0))
    if clean != 0:
        fails.append("a noiseless log exited %d" % clean)

    # Present RS1 (KQ rows only, Format lists): te 74.83 recovered
    geo3 = synth_geo("RS1")
    for seed in range(1, 6):
        code, res = go("rs1_%d" % seed, synth_log(geo3, seed=seed, layout="RS1"), geo3)
        if code == 2 or res.get("layout") != "RS1":
            fails.append("RS1 seed %d: %s" % (seed, res if code == 2 else res.get("layout")))
            continue
        f = res["fit"]["QA"]
        for k, want in zip(("te", "tb"), SYNTH_K_RS1["Q"][:2]):
            err = 100 * abs(f[k] / want - 1)
            if err > 3.0:
                fails.append("RS1 seed %d %s %.3f vs %.3f (%.2f%%)" % (seed, k, f[k], want, err))
    code, why = go("rs1_oldgeo", synth_log(geo3, layout="RS1"), geo)
    if code != 2:
        fails.append("an RS1 log against a part 2 geometry was not refused (%s)" % code)
    code, why = go("spa1_newgeo", synth_log(geo), geo3)
    if code != 2:
        fails.append("an SPA1 log against a Format geometry was not refused (%s)" % code)

    # The committed SPA1 log refits to its pinned values on its own (part 2) geometry
    fitj = json.loads((SPA1_DIR / "fit.json").read_text())
    try:
        code, res = run(SPA1_DIR / "NXBENCH.TXT", fitj["geo"], out=lambda *_: None)
        q = res["fit"]["QA"]
        if (res["layout"] != "SPA1" or code != 0 or abs(q["te"] - SPA1_PIN["te"]) >= 0.01
                or abs(q["tb"] - SPA1_PIN["tb"]) >= 0.001 or abs(q["tf"] - SPA1_PIN["tf"]) >= 1.0):
            fails.append("SPA1 refit %s exit %d: te %.3f tb %.4f tf %.1f" % (
                res["layout"], code, q["te"], q["tb"], q["tf"]))
    except FitError as e:
        fails.append("SPA1 refit refused: %s" % e)
    if fails:
        print("selftest FAIL: " + "; ".join(fails))
        return 1
    print("selftest OK: te and tb within 3% on 5 noisy logs (0.3% a row), armed within 1%; "
          "wrong sum, walked row and missing armed row refused; noiseless log exits 0; "
          "RS1 logs give te 74.83 within 3%; a geometry of the other list form refused; "
          + "SPA1 refits te %.2f tb %.4f tf %.0f" % (q["te"], q["tb"], q["tf"]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("log", nargs="?")
    ap.add_argument("--geo")
    ap.add_argument("--frame", action="append")
    ap.add_argument("--sound", help="clip=form,... (default 90=stereo,91=mono)")
    ap.add_argument("--control", help="an earlier log holding the same NXBP capture")
    ap.add_argument("--json", help="write the fit, armed ratios and geometry here")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.log or not a.geo:
        ap.error("a log and --geo are required")
    sound = None
    if a.sound:
        sound = {int(k): v for k, v in (p.split("=") for p in a.sound.split(","))}
    try:
        layout = log_layout(read_log(a.log))
        geo = load_geo(a.geo, a.frame, LAYOUTS[layout]["page_ops"])
        code, res = run(a.log, geo, sound, a.control)
    except FitError as e:
        print("REFUSED: %s" % e)
        return 2
    if a.json:
        res["geo"] = geo
        pathlib.Path(a.json).write_text(to_json(res))
    return code


if __name__ == "__main__":
    sys.exit(main())
