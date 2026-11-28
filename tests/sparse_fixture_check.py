#!/usr/bin/env python3
"""tests/sparse_fixture_check.py - byte checks and prediction line for one sparse fixture.

  sparse_fixture_check.py VID REPORT --num N --name TEXT --sound stereo|mono|auto
                          --shape WxH [--expect leftout|noleftout|scenes]

Checks: flags $33, channels (auto: the form the report names), shape, nxv2dec.validate
clean, opening section kind 3, first picture kind 1, section kinds agree with the
report, file size equals the report's bytes, and the --expect property. Prints
"PREDICT<TAB>..." (fields from the report JSON) and exits 1 with "FAIL:" lines.
"""
import argparse
import json
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "authoring-kit" / "lib"
sys.path.insert(0, str(LIB))

import nxv2dec  # noqa: E402
import nxv2enc  # noqa: E402
import nxv2sparse as sps  # noqa: E402

FIELDS = ("clip", "name", "sound", "frames", "sections", "pictures", "avg_fps", "on_time",
          "left_out", "forced_full", "worst_late", "bytes")


def kinds(buf, hdr):
    """Section kinds in file order, the opening one included (sector count from the pad)."""
    apad = nxv2enc.audio_pad_bytes(hdr["audio_bytes_per_frame"], raw=True)
    pos, out = nxv2enc.HEADER_SIZE, []
    for _ in range(hdr["frame_count"] + 1):
        count, kind = buf[pos + apad - 2], buf[pos + apad - 1]
        out.append(kind)
        pos += apad + count * 512
    if pos != len(buf):
        raise ValueError(f"sections end at byte {pos}, file is {len(buf)} bytes")
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("vid")
    ap.add_argument("report")
    ap.add_argument("--num", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--sound", choices=("stereo", "mono", "auto"), required=True)
    ap.add_argument("--shape", required=True)
    ap.add_argument("--expect", choices=("leftout", "noleftout", "scenes"))
    a = ap.parse_args(argv[1:])
    fails = []
    buf = Path(a.vid).read_bytes()
    rep = json.loads(Path(a.report).read_text())
    hdr = nxv2enc.unpack_header(buf)
    w, h = (int(v) for v in a.shape.lower().split("x"))
    sound = rep["sparse_sound"]
    if rep.get("mode") != "sparse":
        fails.append(f"report mode {rep.get('mode')!r}, expected 'sparse'")
    if hdr["flags"] != 0x33:
        fails.append(f"header flags ${hdr['flags']:02X}, expected $33")
    if a.sound != "auto" and sound != a.sound:
        fails.append(f"report sound {sound}, asked {a.sound}")
    want_ch = 2 if sound == "stereo" else 1
    if hdr["channels"] != want_ch:
        fails.append(f"header channels {hdr['channels']}, {sound} needs {want_ch}")
    if (hdr["width"], hdr["raw_width"], hdr["height"]) != (320, w, h):
        fails.append(f"header surface {hdr['width']} picture {hdr['raw_width']}x{hdr['height']}, "
                     f"expected surface 320 picture {w}x{h}")
    issues = nxv2dec.validate(a.vid)
    if issues:
        fails.append(f"validate: {len(issues)} issue(s): {' | '.join(issues[:3])}")
    try:
        ks = kinds(buf, hdr)
    except (ValueError, IndexError) as exc:
        ks = []
        fails.append(f"section walk: {exc}")
    pics = [k for k in ks if k != sps.KIND_NONE]
    none_after = sum(k == sps.KIND_NONE for k in ks[1:])
    full_pal = sum(k == sps.KIND_FULL_PAL for k in ks)
    hist = rep.get("binding_budget_histogram", {})
    shown = hist.get("sparse", 0) + hist.get("full", 0)
    if ks:
        if ks[0] != sps.KIND_NONE:
            fails.append(f"opening section kind {ks[0]}, expected 3")
        if not pics or pics[0] != sps.KIND_FULL_PAL:
            fails.append(f"first picture kind {pics[0] if pics else None}, expected 1")
        if len(ks) - 1 != rep["frames"]:
            fails.append(f"{len(ks) - 1} sections after the opening one, report frames {rep['frames']}")
        if none_after != rep["sparse_left_out"]:
            fails.append(f"{none_after} kind 3 sections after the opening one, report left out "
                         f"{rep['sparse_left_out']}")
        if len(pics) != shown:
            fails.append(f"{len(pics)} pictures in the file, report shows {shown}")
    if len(buf) != rep["total_bytes"]:
        fails.append(f"file {len(buf)} bytes, report {rep['total_bytes']}")
    scenes = len(rep.get("scene_cuts") or []) + 1
    if a.expect == "leftout" and none_after < 1:
        fails.append("no kind 3 section after the opening one: the clip leaves no frame out")
    if a.expect == "noleftout" and none_after:
        fails.append(f"{none_after} kind 3 section(s) after the opening one, expected none")
    if a.expect == "scenes" and full_pal < scenes:
        fails.append(f"{full_pal} kind 1 sections, fewer than its {scenes} scenes")
    counts = {k: ks.count(k) for k in range(4)}
    print(f"kinds 0/1/2/3: {counts[0]}/{counts[1]}/{counts[2]}/{counts[3]}; scenes {scenes}; "
          f"left out {none_after}")
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    row = (a.num, a.name, sound, rep["frames"], rep["frames"] + 1, shown,
           f"{rep['sparse_avg_fps']:.2f}", f"{rep['sparse_on_time']:.3f}", rep["sparse_left_out"],
           rep["sparse_forced_full"], f"{rep['sparse_worst_late']:.3f}", rep["total_bytes"])
    print("PREDICT\t" + "\t".join(str(v) for v in row))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
