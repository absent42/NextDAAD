"""A clip's own VIDOPTS_NNN wins over VIDASPECT/VIDFPS/VIDOPTS/VIDROUTE: one
table of cases run through video.ps1 and through vidtune's vector builder
(same vector, same hash, same set-aside notices); vectors without a conflict
unchanged; vidtune's settings, route presets and encode follow the result."""
import json
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest

from vidtune import presets
from vidtune.kitmodel import KitConfig, arg_hash, parse_config, read_generation_stamp
from vidtune.settingsmodel import (_kit_base, _parse_vector, build_arg_vector, deviations,
                                   effective_settings, set_aside_options, vector_route)

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "authoring-kit" / "lib"
VT = Path(__file__).resolve().parent
PS = shutil.which("pwsh") or shutil.which("powershell")
needs_ps = pytest.mark.skipif(PS is None or sys.platform != "win32",
                              reason="video.ps1 needs Windows PowerShell")

FAKE_VIDENC = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "out = Path(sys.argv[2])\n"
    "out.write_bytes(b'FAKEVID')\n"
    "Path(str(out) + '.argv.json').write_text(json.dumps(sys.argv[5:]))\n"
)

# (id, globals, per-clip, vector, set-aside notices, route the encoder takes)
CASES = [
    ("compressed-vs-direct", dict(vid_opts="--compressed"), "--direct",
     ["--direct"], ["--direct replaces the global --compressed"], "uncompressed"),
    ("direct-vs-compressed", dict(vid_opts="--direct"), "--compressed",
     ["--compressed"], ["--compressed replaces the global --direct"], "compressed"),
    ("compressed-and-hold", dict(vid_opts="--compressed"), "--sparse-hold hidden",
     ["--compressed", "--sparse-hold", "hidden"], [], "compressed"),
    ("compressed-applies", dict(vid_opts="--compressed"), "--dither 0",
     ["--compressed", "--dither", "0"], [], "compressed"),
    ("fps-last-wins", dict(vid_fps="16.67"), "--fps 25",
     ["--fps", "16.67", "--fps", "25"], [], "compressed"),
    ("compressed-vs-256-shape", dict(vid_opts="--compressed"), "--shape classic",
     ["--shape", "classic", "--direct"],
     ["--shape classic replaces the global --compressed"], "uncompressed"),
    ("hold-and-dither-vs-direct",
     dict(vid_opts="--compressed --sparse-hold previous --dither 0.3"), "--direct --shape 320x192",
     ["--dither", "0.3", "--direct", "--shape", "320x192"],
     ["--direct replaces the global --compressed --sparse-hold previous"], "uncompressed"),
    ("direct-only-vs-compressed", dict(vid_opts="--direct --stall-budget measured"),
     "--compressed", ["--compressed"],
     ["--compressed replaces the global --direct --stall-budget measured"], "compressed"),
    ("aspect-vs-shape", dict(vid_opts="--aspect 2.35 --width 320"), "--shape 16:9",
     ["--shape", "16:9"], ["--shape 16:9 replaces the global --aspect 2.35 --width 320"],
     "compressed"),
    ("retired-and-route", dict(vid_opts="--tile-slack 0.5 --compressed"), "--direct",
     ["--direct"], ["--direct replaces the global --compressed"], "uncompressed"),
    # no conflict: the vectors earlier kits hashed, byte for byte
    ("same-route-twice", dict(vid_opts="--direct"), "--direct --shape 320x192",
     ["--direct", "--direct", "--shape", "320x192"], [], "uncompressed"),
    ("hold-last-wins", dict(vid_opts="--sparse-hold previous"), "--sparse-hold hidden",
     ["--sparse-hold", "previous", "--sparse-hold", "hidden"], [], "compressed"),
    ("aspect-vs-aspect", dict(vid_opts="--aspect 2.35"), "--aspect 2",
     ["--aspect", "2.35", "--aspect", "2"], [], "compressed"),
    ("shape-applies", dict(vid_aspect="16:9", vid_opts="--direct"), "--dither 0",
     ["--shape", "16:9", "--direct", "--dither", "0"], [], "uncompressed"),
]
IDS = [c[0] for c in CASES]


def _cfg(glob, per):
    return KitConfig(per_clip={"001": per}, **glob)


@pytest.mark.parametrize("name, glob, per, vector, notes, route", CASES, ids=IDS)
def test_vidtune_vector(name, glob, per, vector, notes, route):
    c = _cfg(glob, per)
    assert build_arg_vector(c, "001") == vector
    assert set_aside_options(c, "001") == notes
    assert vector_route(vector)[0] == route


@pytest.mark.parametrize("name, glob, per, vector, notes, route", CASES, ids=IDS)
def test_vidtune_settings_follow_the_vector(name, glob, per, vector, notes, route):
    from vidtune.mainwindow import MainWindow
    c = _cfg(glob, per)
    s = effective_settings(c, "001")
    argv = MainWindow._argv_for_settings(SimpleNamespace(cfg=c), s)
    # vidtune writes the clip's tokens in its own order: the encoder reads the same
    assert _parse_vector(argv) == _parse_vector(vector)
    assert bool(s["direct"]) == ("--direct" in vector)


@pytest.mark.parametrize("glob, key, dev, vector", [
    ("--compressed", "fullrate", ["--shape", "256x192", "--direct"],
     ["--shape", "256x192", "--direct"]),
    ("--direct", "quiet", ["--compressed"], ["--compressed"]),
    ("--compressed --sparse-hold previous", "action-169",
     ["--shape", "16:9", "--direct"], ["--shape", "16:9", "--direct"]),
])
def test_route_preset_against_a_global_route(glob, key, dev, vector):
    from vidtune.mainwindow import MainWindow
    c = KitConfig(vid_opts=glob)
    base = _kit_base(c)
    s = presets.apply_route(effective_settings(c, "001"), base, presets.route_by_key(key))
    assert deviations(s, c) == dev
    assert MainWindow._argv_for_settings(SimpleNamespace(cfg=c), s) == vector
    assert bool(s["direct"]) == ("--direct" in vector)


def _kit(tmp, glob, per, videnc=FAKE_VIDENC, ffmpeg=None):
    (tmp / "lib").mkdir()
    (tmp / "VIDEO").mkdir()
    (tmp / "tools").mkdir(exist_ok=True)
    for f in ("video.ps1", "kitplatform.ps1"):
        shutil.copy(LIB / f, tmp / "lib" / f)
    (tmp / "lib" / "videnc.py").write_text(videnc)
    (tmp / "VIDEO" / "001.mp4").write_bytes(b"x")
    g = {k: glob.get(k, "") for k in ("vid_aspect", "vid_fps", "vid_opts", "vid_route")}
    (tmp / "CONFIG.BAT").write_text(
        f"SET TOOLSDIR=tools\r\nSET VIDASPECT={g['vid_aspect']}\r\nSET VIDFPS={g['vid_fps']}\r\n"
        f"SET VIDOPTS={g['vid_opts']}\r\nSET VIDROUTE={g['vid_route']}\r\n"
        f"SET VIDOPTS_001={per}\r\n", newline="")
    if ffmpeg is None:
        ffmpeg = tmp / "ffmpeg.exe"
        ffmpeg.write_bytes(b"x")
    cmd = (f"$env:TOOLSDIR='tools'; $env:VIDASPECT='{g['vid_aspect']}'; $env:VIDFPS='{g['vid_fps']}';"
           f"$env:VIDOPTS='{g['vid_opts']}'; $env:VIDROUTE='{g['vid_route']}'; $env:VIDPROFILE='';"
           f"$env:FFMPEG='{ffmpeg}'; $env:VIDOPTS_001='{per}';"
           f"& '{tmp / 'lib' / 'video.ps1'}'; exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=tmp, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


@needs_ps
@pytest.mark.parametrize("name, glob, per, vector, notes, route", CASES, ids=IDS)
def test_video_ps1(tmp_path, name, glob, per, vector, notes, route):
    out = _kit(tmp_path, glob, per)
    vid = tmp_path / "VIDEO" / "001.vid"
    assert json.loads(Path(str(vid) + ".argv.json").read_text()) == vector
    stamp = read_generation_stamp(tmp_path)
    assert stamp == "sp5"
    assert (tmp_path / "VIDEO" / "001.vid.args").read_text().strip() == arg_hash(stamp, vector)
    cfg = parse_config(tmp_path / "CONFIG.BAT")
    assert build_arg_vector(cfg, "001") == vector
    said = [l.strip()[len("001: its own "):] for l in out.splitlines()
            if l.strip().startswith("001: its own ")]
    assert said == notes, out
    if name == "compressed-vs-256-shape":
        assert ("001: shape classic is not offered compressed - encoding it uncompressed "
                "(--direct)") in out
    if name == "retired-and-route":
        assert "001: dropped --tile-slack 0.5" in out


WRAPPER = textwrap.dedent(f"""
    import sys
    sys.path.insert(0, {str(VT)!r})
    sys.path.insert(0, {str(LIB)!r})
    import nxv2enc, videnc
    from vidbuild import raw_source_ex

    def fake(src, w, h, fps, start, dur, ffmpeg, dither, **kw):
        return raw_source_ex(6, w, h, fps=float(fps), channels=kw.get("channels", 2), seed=4)
    nxv2enc._extract_source = fake
    nxv2enc.detect_scene_cuts = lambda chg: []
    videnc.probe_dimensions = lambda *a, **k: (320, 256)
    sys.exit(videnc.main(["videnc"] + sys.argv[1:]))
""")


@needs_ps
def test_build_and_vidtune_encode_the_same_bytes(tmp_path, qtbot, monkeypatch):
    from vidtune.mainwindow import MainWindow
    ffmpeg = tmp_path / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    ffmpeg.parent.mkdir(parents=True)
    ffmpeg.write_bytes(b"x")
    _kit(tmp_path, dict(vid_opts="--compressed"), "--direct", videnc=WRAPPER, ffmpeg=ffmpeg)
    vid = tmp_path / "VIDEO" / "001.vid"
    ref = vid.read_bytes()
    want = ["--direct"]
    assert (tmp_path / "VIDEO" / "001.vid.args").read_text().strip() == \
        arg_hash(read_generation_stamp(tmp_path), want)
    win = MainWindow(tmp_path)
    qtbot.addWidget(win)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    win.select_clip("001")
    assert win.full_argv("001") == want
    win.on_encode_full()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=120000)
    assert (win.scratch_dir / "full_001.vid").read_bytes() == ref
