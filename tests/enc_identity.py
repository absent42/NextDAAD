#!/usr/bin/env python3
"""tests/enc_identity.py - encode a fixed clip set and compare .vid/report hashes with a baseline.

  capture <dir> [--encoder videnc.exe]    encode the set, write <dir>\\manifest.json
  compare <dir> [--encoder videnc.exe] [--accept-lines]
                                          re-encode into a temp folder, compare with the manifest

Each entry runs in a fresh subprocess. --encoder runs that executable instead of the
source encoder and skips the delta entry. --accept-lines is for an intended change of printed
wording only and never rewrites hashes. idsound.mp4 in the capture folder is part of the
baseline: regenerating it is not known to be bit-stable.
"""
import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "authoring-kit" / "lib"
FFMPEG = ROOT / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
DEMO = ROOT / "tools" / "demo-files"
BBB = str(DEMO / "Big_Buck_Bunny_1080_10s_30MB.mp4")
SOUND = "@sound"      # made in the capture folder
SOUND_NAME = "idsound.mp4"

# (name, source, argv); --duration 3 goes before each argv so an entry's own wins
SET = [
    ("mono", BBB, []),
    ("stereo", BBB, ["--shape", "320x192"]),
    ("fallback", BBB, ["--dither-mode", "mixture"]),
    ("direct", BBB, ["--direct"]),
    ("narrow", BBB, ["--shape", "288x192"]),
    ("mixture", BBB, ["--dither-mode", "mixture", "--shape", "320x192"]),
    ("sound", SOUND, []),
    ("delta", BBB, ["--shape", "320x192", "--duration", "2"]),
]


def norm(line):
    # the delta layout's auto-budget line carries its probe wall time
    return re.sub(r"(probes?), \d+(\.\d+)? s", r"\g<1>, <t> s", line)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_sound(folder):
    out = Path(folder) / SOUND_NAME
    if out.exists():
        return str(out)
    cmd = [str(FFMPEG), "-y", "-loglevel", "error",
           "-f", "lavfi", "-i", "testsrc2=size=640x512:rate=25:duration=3,noise=alls=30:allf=t+u",
           "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
           "-f", "lavfi", "-i", "sine=frequency=1000:duration=3",
           "-filter_complex", "[1:a][2:a]amerge=inputs=2[a]",
           "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-shortest", str(out)]
    subprocess.run(cmd, check=True)
    return str(out)


def child_main(rest):
    """Hidden mode: run videnc.main in this process (fresh interpreter per entry)."""
    sys.path.insert(0, str(LIB))
    import videnc
    sys.exit(videnc.main(["videnc"] + rest))


def run_entry(name, source, argv, out_dir, encoder):
    vid = str(Path(out_dir) / (name + ".vid"))
    rep = str(Path(out_dir) / (name + ".json"))
    tail = ["--duration", "3"] + argv
    args = [source, vid, "--ffmpeg", str(FFMPEG), "--report", rep] + tail
    if encoder:
        cmd = [encoder] + args
    elif name == "delta":
        cmd = [sys.executable, str(ROOT / "tests" / "videnc_delta.py")] + args
    else:
        cmd = [sys.executable, str(Path(__file__).resolve()), "_child"] + args
    t0 = time.time()
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8", errors="replace")
    secs = time.time() - t0
    if p.returncode != 0 or not Path(vid).exists() or not Path(rep).exists():
        raise SystemExit(f"{name}: encode failed (exit {p.returncode})\n{p.stdout}")
    lines = [norm(l.replace(vid, "<out>").replace(rep, "<report>"))
             for l in p.stdout.splitlines()]
    r = json.loads(Path(rep).read_text(encoding="utf-8"))
    return dict(vid=sha(vid), report=sha(rep), lines=lines, route=r.get("route"),
                sparse_sound=r.get("sparse_sound"), route_fallback=r.get("route_fallback"),
                shape=r.get("shape"), secs=round(secs, 1), argv=tail)


def entries(encoder, folder):
    for name, source, argv in SET:
        if encoder and name == "delta":
            continue
        if source == SOUND:
            source = make_sound(folder)
        yield name, source, argv


# what each entry must still cover; keys not listed are not checked
EXPECTED = {
    "mono": dict(route="sparse", route_fallback=False, sparse_sound="mono"),
    "stereo": dict(route="sparse", route_fallback=False, sparse_sound="stereo"),
    "fallback": dict(route="allfull", route_fallback=True),
    "direct": dict(route="allfull", route_fallback=False),
    "narrow": dict(route="sparse", route_fallback=False),
    "mixture": dict(route="sparse", route_fallback=False),
    "sound": dict(route="sparse", route_fallback=False, sparse_sound="mono"),
}


def coverage_misses(man):
    """Entries whose route, fallback or sound no longer match EXPECTED."""
    misses = []
    for name, want in EXPECTED.items():
        if name not in man:
            continue
        for k, v in want.items():
            if man[name].get(k) != v:
                misses.append(f"{name}: {k} is {man[name].get(k)!r}, expected {v!r}")
    return misses


def capture(folder, encoder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    man = {}
    for name, source, argv in entries(encoder, folder):
        print(f"capture {name} ...", flush=True)
        man[name] = run_entry(name, source, argv, folder, encoder)
        man[name]["source"] = Path(source).name
        print(f"  {man[name]['secs']} s", flush=True)
    (folder / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(f"wrote {folder / 'manifest.json'}")
    misses = coverage_misses(man)
    for m in misses:
        print(f"COVERAGE MISS {m}")
    return 1 if misses else 0


def compare(folder, encoder, accept_lines):
    folder = Path(folder)
    mpath = folder / "manifest.json"
    man = json.loads(mpath.read_text(encoding="utf-8"))
    same = lsame = total = 0
    changed = False
    with tempfile.TemporaryDirectory() as tmp:
        for name, source, argv in entries(encoder, folder):
            if name not in man:
                raise SystemExit(f"{name}: not in the manifest")
            new = run_entry(name, source, argv, tmp, encoder)
            old = man[name]
            v = new["vid"] == old["vid"]
            r = new["report"] == old["report"]
            ln = new["lines"] == [norm(l) for l in old["lines"]]
            total += 1
            same += v and r
            lsame += ln
            print(f"{name}  vid {'same' if v else 'DIFF'}  report {'same' if r else 'DIFF'}  "
                  f"lines {'same' if ln else 'DIFF'}  {old['secs']} s -> {new['secs']} s")
            if not ln:
                for d in difflib.unified_diff([norm(l) for l in old["lines"]], new["lines"], "before", "now",
                                              lineterm="", n=0):
                    print("    " + d)
                if accept_lines and v and r:
                    old["lines"] = new["lines"]
                    changed = True
                    lsame += 1
    if changed:
        mpath.write_text(json.dumps(man, indent=1), encoding="utf-8")
        print("accepted line changes into the manifest")
    print(f"IDENTICAL {same}/{total}")
    print(f"LINES {lsame}/{total}")
    return 0 if same == total and lsame == total else 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "_child":
        child_main(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("capture", "compare"))
    ap.add_argument("dir")
    ap.add_argument("--encoder", help="videnc.exe to run instead of the source encoder")
    ap.add_argument("--accept-lines", action="store_true")
    a = ap.parse_args()
    if a.encoder:
        a.encoder = str(Path(a.encoder).resolve())
    if a.cmd == "capture":
        return capture(a.dir, a.encoder)
    return compare(a.dir, a.encoder, a.accept_lines)


if __name__ == "__main__":
    sys.exit(main())
