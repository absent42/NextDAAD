"""Sparse bench clip for NXB session RS1 (verb NXBS).

The clip opens as a raw 320x256 clip (flags $13: raw + direct + delta, 25 fps, stereo or mono)
whose payload after the header is what RS1's rows read, in table order: a sum row's prev as one
raw frame (silent sound, tag 0, the 160 pixel sectors) then the frame once as a Format list
(nxv2sparse.plan_picture with page ops); a timed or armed row the frame repeated for its reps;
then NXB_RW_MIN spare blocks. The KQ decoder does not bound-check entries, so every frame is
decoded by nxv2sparse.apply_picture before it is written.

Slots 1-4 are real frame pairs, one --frame <clip>:<light|typical|worst> each, in slot order
(sparse_proto.clip_frames picks); slot Y is sparse_proto.synthetic("tiny"), G "big".

python tests/sparse_bench_clip.py --frame A.mp4:typical --frame A.mp4:worst
    --frame B.mp4:worst --frame C.mp4:typical --sound stereo --out tests/out/sparse/b.vid
"""
import argparse
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "authoring-kit" / "lib"))
import nxv2_bench_rows as bench          # noqa: E402
import nxv2sparse as sps                # noqa: E402
import sparse_proto as sp               # noqa: E402

FPS = 25
CHANNELS = {"stereo": 2, "mono": 1}
FIELD_T = bench.LINES_PER_FRAME * bench.T_PER_LINE
ENTRY_T = 107                            # estimate per entry; 16 T per stream byte
KQ_PARAM = 1                             # RS1 rows: the KQ decoder


def parse_spec(spec):
    """'<clip>:<pick>' -> (clip, pick); the clip path may hold a drive colon."""
    clip, _, pick = spec.rpartition(":")
    if not clip or pick not in sp.PICKS:
        raise ValueError(f"--frame {spec!r}: want <clip>:<light|typical|worst>")
    return clip, pick


def frame_pairs(specs):
    """Four frame specs -> {slot: (prev, tgt)} for the six RS1 slots; each distinct clip is
    extracted once."""
    specs = [parse_spec(s) if isinstance(s, str) else tuple(s) for s in specs]
    if len(specs) != 4:
        raise ValueError(f"{len(specs)} frame specs, RS1 has four real slots")
    by_clip = {}
    for clip, pick in specs:
        by_clip.setdefault(clip, []).append(pick)
    got = {clip: sp.clip_frames(clip, picks=tuple(dict.fromkeys(picks)))
           for clip, picks in by_clip.items()}
    pairs = {slot: got[clip][pick] for slot, (clip, pick) in zip("1234", specs)}
    for slot, kind in bench.SPARSE_SYNTH.items():
        pairs[slot] = sp.synthetic(kind)
    return pairs


def _enc():
    import nxv2enc
    return nxv2enc


def raw_frame(prev, channels):
    """prev as one raw frame: silent sound, tag 0 (no palette), the column-major pixels."""
    enc = _enc()
    _rate, _n, real, padded = enc.audio_layout(FPS, channels, raw=True)
    return enc.emit_raw_frame(bytes([enc.SILENCE_U8]) * real, padded,
                              np.ascontiguousarray(prev, np.uint8).tobytes(), None)


def header(channels, frames):
    enc = _enc()
    rate, _n, real, _p = enc.audio_layout(FPS, channels, raw=True)
    cap = enc.raw_layout(320, 256, 320)["cap_blocks"]
    return enc.pack_header(width=320, height=256, fps=FPS, channels=channels, arate=rate,
                           frame_count=frames, audio_bytes_per_frame=real,
                           ring_start_margin_blocks=cap, per_frame_cap_blocks=cap,
                           flags=enc.FLAG_DELTA_STREAM | enc.FLAG_DIRECT_SERVE | enc.FLAG_RAW,
                           raw_width=320)


def plan(pair):
    """The Format list (page ops) turning prev into tgt."""
    return sps.plan_picture(*pair, page_ops=True)


def plans(pairs):
    """{slot: Plan}."""
    return {s: plan(pairs[s]) for s in pairs}


def frames(pairs):
    """{slot: frame bytes}, each decoded by the reference to its target first; a list it
    refuses or misapplies raises ValueError (KQ would write it unchecked)."""
    out = {}
    for s, p in plans(pairs).items():
        fb = sps.picture_bytes(p)
        surf, used = sps.walk_picture(pairs[s][0], fb, page_ops=True)
        if used != len(fb) or not np.array_equal(surf, np.asarray(pairs[s][1], np.uint8)):
            raise ValueError(f"slot {s}: the frame does not decode to its target")
        out[s] = fb
    return out


def rows(reps=None):
    """RS1's sum and timed rows in table order: (tag, kind, slot, reps); reps maps a tag to a
    count in place of the table's (the layout test's small clips only)."""
    out = []
    for tag, kind, param, n, _thr, _strm in bench.SESSION_TABLES["RS1"]:
        if kind in ("spsum", "sptim"):
            if param != KQ_PARAM:
                raise ValueError(f"RS1 row {tag}: param {param}, the clip carries KQ frames only")
            out.append((tag, kind, tag[1], (reps or {}).get(tag, n)))
    return out


def build_clip(pairs, sound, out, reps=None):
    """Write the clip; -> [(tag, file offset, bytes)] a row, the spare blocks after."""
    ch = CHANNELS[sound]
    fbs = frames(pairs)
    table = rows(reps)
    layout = []
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        f.write(header(ch, sum(1 for r in table if r[1] == "spsum")))
        for tag, kind, slot, n in table:
            at = f.tell()
            fb = fbs[slot]
            if kind == "spsum":
                f.write(raw_frame(pairs[slot][0], ch))
                f.write(fb)
            else:
                for _ in range(n):
                    f.write(fb)
            layout.append((tag, at, f.tell() - at))
        f.write(bytes(bench.NXB_RW_MIN * 512))
    return layout


def sums_of(pairs):
    """{sum tag: R} - the 16-bit byte sum of the hidden surface after the sum row: prev with
    the frame applied by the reference decoder (= tgt)."""
    out = {}
    for slot, fb in frames(pairs).items():
        surf = sps.apply_picture(pairs[slot][0], fb, page_ops=True)
        out[f"S{slot}QU"] = int(surf.astype(np.uint32).sum()) & 0xFFFF
    return out


def expected_sums(specs):
    """{sum tag: R} for four frame specs (or {slot: pair} already built)."""
    return sums_of(specs if isinstance(specs, dict) else frame_pairs(specs))


def frame_t(p):
    """Estimated T of one frame through the decoder (no token waits): a lower bound."""
    return 16 * 512 * (p.list_sectors + p.pixel_sectors) + ENTRY_T * p.entries


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--frame", action="append", required=True,
                    help="<clip>:<light|typical|worst>, four times in slot order")
    ap.add_argument("--sound", choices=sorted(CHANNELS), required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    pairs = frame_pairs(a.frame)
    pl = plans(pairs)
    layout = build_clip(pairs, a.sound, a.out)
    size = pathlib.Path(a.out).stat().st_size
    print(f"{a.out}: {size} bytes ({size / 1e6:.1f} MB), {a.sound}")
    for slot in pairs:
        p = pl[slot]
        print(f"  slot {slot}: entries {p.entries} page_ops {p.page_ops} read_bytes {p.read_bytes} "
              f"list_sectors {p.list_sectors} pixel_sectors {p.pixel_sectors} "
              f"widened {p.widened} est {frame_t(p)} T")
    by_at = {t: (at, n) for t, at, n in layout}
    for tag, kind, slot, n in rows():
        if kind == "sptim":
            fields = n * frame_t(pl[slot]) / FIELD_T
            print(f"  {tag} reps {n:3} est {fields:5.1f} fields at {by_at[tag][0]}")
    for tag, s in sums_of(pairs).items():
        print(f"  {tag} R={s:04X}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
