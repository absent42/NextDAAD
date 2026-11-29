#!/usr/bin/env python3
"""tests/sparse_fixture_check.py - byte checks and prediction line for one sparse fixture.

  sparse_fixture_check.py VID REPORT --num N --name TEXT --sound stereo|mono|auto
                          --shape WxH [--expect leftout|noleftout|scenes|zoom]
                          (noleftout: nothing left out after the third picture)
  sparse_fixture_check.py VID REPORT --raw-twin --sound stereo|mono|auto --shape WxH --fps F
  sparse_fixture_check.py VID --old

Sparse: flags $73, report route sparse, channels (auto: the form the report names), shape,
nxv2dec.validate clean, opening section kind 3, the first picture kind 1 and every kind 1
followed by two kind 0 pictures (unless a kind 1 or the clip end comes first),
section kinds agree with the report, file size equals the report's bytes, a next-page op in
at least one kind 2 picture of a full-screen clip, and the --expect property. Prints
"PREDICT<TAB>..." (fields from the report JSON).
--raw-twin: flags $13, the shape, report route raw, and the header's rate and sound equal to
nxv2enc.uncompressed_best_fit(w, h, fps, sound). Prints "TWIN<TAB>fps<TAB>form".
--old: flags $33 (the format the player refuses), nothing else.
Exits 1 with "FAIL:" lines.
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
          "left_out", "forced_full", "worst_late", "direct", "copper", "next_window",
          "screen_waits", "palette_waits", "uncompressed_fps", "bytes")


def sections(buf, hdr):
    """(kind, picture bytes) per section in file order, the opening one included."""
    apad = nxv2enc.audio_pad_bytes(hdr["audio_bytes_per_frame"], raw=True)
    pos, out = nxv2enc.HEADER_SIZE, []
    for _ in range(hdr["frame_count"] + 1):
        count, kind = buf[pos + apad - 2], buf[pos + apad - 1]
        start = pos + apad
        out.append((kind, buf[start:start + count * 512]))
        pos = start + count * 512
    if pos != len(buf):
        raise ValueError(f"sections end at byte {pos}, file is {len(buf)} bytes")
    return out


def page_ops(data):
    """Next-page ops (control code 3) in a sparse picture's lists, up to its end op."""
    n, pos = 0, 0
    while pos + 512 <= len(data):
        lst, pos = data[pos:pos + 512], pos + 1024     # list sector, then its first pixel sector
        for i in range(sps.LIST_OPS):
            code, j = lst[2 * i], lst[2 * i + 1]
            if j:
                continue
            if code == sps.CODES["end"]:
                return n
            if code == sps.CODES["page"]:
                n += 1
            elif code == sps.CODES["sector"]:
                pos += 512
            elif code == sps.CODES["chunk"]:
                break
    return n


def check_order(pics):
    """Faults in the three-screen opening rule over the picture kinds."""
    out = []
    # the clip opens 1, 0, 0 unless its first scene has fewer pictures (rule below)
    if not pics or pics[0] != sps.KIND_FULL_PAL:
        out.append(f"first picture kind {pics[0] if pics else None}, expected 1")
    for i, k in enumerate(pics):
        if k != sps.KIND_FULL_PAL:
            continue
        for d in (1, 2):
            if i + d >= len(pics) or pics[i + d] == sps.KIND_FULL_PAL:
                break
            if pics[i + d] != sps.KIND_FULL:
                out.append(f"picture {i + d}: kind {pics[i + d]} {d} after the kind 1 at picture {i}")
                break
    return out


def check_twin(a, buf):
    fails = []
    rep = json.loads(Path(a.report).read_text())
    hdr = nxv2enc.unpack_header(buf)
    w, h = (int(v) for v in a.shape.lower().split("x"))
    best = nxv2enc.uncompressed_best_fit(w, h, a.fps, a.sound)
    if best is None:
        return [f"uncompressed_best_fit({w}, {h}, {a.fps}, {a.sound}) is None"], None
    rate, form = best
    ch = 2 if form == "stereo" else 1
    lay = nxv2enc.audio_layout(rate, ch, raw=True)
    if hdr["flags"] != 0x13:
        fails.append(f"header flags ${hdr['flags']:02X}, expected $13 (raw)")
    if (hdr["width"], hdr["raw_width"], hdr["height"]) != (320, w, h):
        fails.append(f"header surface {hdr['width']} picture {hdr['raw_width']}x{hdr['height']}, "
                     f"expected 320 / {w}x{h}")
    if hdr["channels"] != ch:
        fails.append(f"header channels {hdr['channels']}, best fit form {form}")
    if hdr["fps_x10"] != int(round(rate * 10)):
        fails.append(f"header fps_x10 {hdr['fps_x10']}, best fit {rate}")
    if hdr["audio_bytes_per_frame"] != lay[2]:
        fails.append(f"header sound bytes a frame {hdr['audio_bytes_per_frame']}, best fit "
                     f"{rate} {form} needs {lay[2]}")
    if rep.get("route") != "raw":
        fails.append(f"report route {rep.get('route')!r}, expected 'raw'")
    if rep.get("uncompressed_fps") != rate:
        fails.append(f"report uncompressed_fps {rep.get('uncompressed_fps')}, best fit {rate}")
    if len(buf) != rep["total_bytes"]:
        fails.append(f"file {len(buf)} bytes, report {rep['total_bytes']}")
    return fails, (rate, form)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("vid")
    ap.add_argument("report", nargs="?")
    ap.add_argument("--num")
    ap.add_argument("--name")
    ap.add_argument("--sound", choices=("stereo", "mono", "auto"))
    ap.add_argument("--shape")
    ap.add_argument("--fps", type=float, default=25.0)
    ap.add_argument("--expect", choices=("leftout", "noleftout", "scenes", "zoom"))
    ap.add_argument("--raw-twin", action="store_true")
    ap.add_argument("--old", action="store_true")
    a = ap.parse_args(argv[1:])
    buf = Path(a.vid).read_bytes()
    if a.old:
        fl = nxv2enc.unpack_header(buf)["flags"]
        if fl != sps.OLD_SPARSE_FLAGS:
            print(f"FAIL: header flags ${fl:02X}, expected ${sps.OLD_SPARSE_FLAGS:02X}")
            return 1
        print(f"OLD\tflags {fl:02X}")
        return 0
    if a.raw_twin:
        fails, best = check_twin(a, buf)
        for f in fails:
            print(f"FAIL: {f}")
        if fails:
            return 1
        print(f"TWIN\t{best[0]:g}\t{best[1]}")
        return 0
    fails = []
    rep = json.loads(Path(a.report).read_text())
    hdr = nxv2enc.unpack_header(buf)
    w, h = (int(v) for v in a.shape.lower().split("x"))
    sound = rep["sparse_sound"]
    if rep.get("mode") != "sparse" or rep.get("route") != "sparse":
        fails.append(f"report mode {rep.get('mode')!r} route {rep.get('route')!r}, expected sparse")
    if hdr["flags"] != sps.SPARSE_FLAGS:
        fails.append(f"header flags ${hdr['flags']:02X}, expected ${sps.SPARSE_FLAGS:02X}")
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
        secs = sections(buf, hdr)
    except (ValueError, IndexError) as exc:
        secs = []
        fails.append(f"section walk: {exc}")
    ks = [k for k, _ in secs]
    pics = [k for k in ks if k != sps.KIND_NONE]
    none_after = sum(k == sps.KIND_NONE for k in ks[1:])
    full_pal = sum(k == sps.KIND_FULL_PAL for k in ks)
    pg = [page_ops(d) for k, d in secs if k == sps.KIND_SPARSE]
    hist = rep.get("binding_budget_histogram", {})
    shown = hist.get("sparse", 0) + hist.get("full", 0)
    if ks:
        if ks[0] != sps.KIND_NONE:
            fails.append(f"opening section kind {ks[0]}, expected 3")
        fails += check_order(pics)
        if len(ks) - 1 != rep["frames"]:
            fails.append(f"{len(ks) - 1} sections after the opening one, report frames {rep['frames']}")
        if none_after != rep["sparse_left_out"]:
            fails.append(f"{none_after} kind 3 sections after the opening one, report left out "
                         f"{rep['sparse_left_out']}")
        if len(pics) != shown:
            fails.append(f"{len(pics)} pictures in the file, report shows {shown}")
        if h == 256 and pg and not any(pg):
            fails.append("full-screen clip: no next-page op in any kind 2 picture")
    if len(buf) != rep["total_bytes"]:
        fails.append(f"file {len(buf)} bytes, report {rep['total_bytes']}")
    scenes = len(rep.get("scene_cuts") or []) + 1
    if a.expect in ("leftout", "zoom") and none_after < 1:
        fails.append("no kind 3 section after the opening one: the clip leaves no frame out")
    if a.expect == "zoom" and not pg:
        fails.append("no kind 2 picture")
    # noleftout: none after the opening three full pictures (two back to back full paints can
    # take more than a period, so the opening may leave one out)
    pic_at = [i for i, k in enumerate(ks) if k != sps.KIND_NONE]
    late_none = sum(k == sps.KIND_NONE for k in ks[pic_at[2] + 1:]) if len(pic_at) > 2 else 0
    if a.expect == "noleftout" and late_none:
        fails.append(f"{late_none} kind 3 section(s) after the third picture, expected none")
    if a.expect == "scenes" and (full_pal < scenes or full_pal < 5):
        fails.append(f"{full_pal} kind 1 sections, fewer than five or than its {scenes} scenes")
    counts = {k: ks.count(k) for k in range(4)}
    print(f"kinds 0/1/2/3: {counts[0]}/{counts[1]}/{counts[2]}/{counts[3]}; scenes {scenes}; "
          f"left out {none_after}; page ops {sum(pg)} in {sum(1 for p in pg if p)} kind 2 pictures")
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    unc = rep.get("uncompressed_fps")
    row = (a.num, a.name, sound, rep["frames"], rep["frames"] + 1, shown,
           f"{rep['sparse_avg_fps']:.2f}", f"{rep['sparse_on_time']:.3f}", rep["sparse_left_out"],
           rep["sparse_forced_full"], f"{rep['sparse_worst_late']:.3f}", rep["sparse_direct"],
           rep["sparse_copper"], rep["sparse_next_window"], rep["sparse_screen_waits"],
           rep["sparse_palette_waits"], "-" if unc is None else f"{unc:g}", rep["total_bytes"])
    assert len(row) == len(FIELDS)
    print("PREDICT\t" + "\t".join(str(v) for v in row))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
