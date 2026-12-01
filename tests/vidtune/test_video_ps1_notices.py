"""video.ps1 lines for config the build would otherwise pass over in silence:
unknown or malformed VID keys, duplicates, per-clip keys with no source,
VIDPROFILE beside VIDASPECT, two sources for one clip (ready-made .vid files too, and
assets.ps1's staging of them); the cache rule for a
replaced source; paths with wildcard characters."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from vidtune.kitmodel import (Clip, clip_state, config_warnings, duplicate_sources, list_clips,
                              parse_config, read_generation_stamp, source_stamp)

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "authoring-kit" / "lib"
PS = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PS is None or sys.platform != "win32",
                                reason="video.ps1 needs Windows PowerShell")

FAKE_VIDENC = (
    "import sys\n"
    "from pathlib import Path\n"
    "Path(sys.argv[2]).write_bytes(b'FAKEVID')\n"
    "print('ENCODED')\n"
)


def _kit(tmp, lines, clips=("001",)):
    if not (tmp / "lib").exists():
        (tmp / "lib").mkdir()
        (tmp / "VIDEO").mkdir()
        for f in ("video.ps1", "kitplatform.ps1"):
            shutil.copy(LIB / f, tmp / "lib" / f)
        (tmp / "lib" / "videnc.py").write_text(FAKE_VIDENC)
        (tmp / "ffmpeg.exe").write_bytes(b"x")
        for n in clips:
            (tmp / "VIDEO" / f"{n}.mp4").write_bytes(b"x")
    (tmp / "CONFIG.BAT").write_text("".join(l + "\r\n" for l in lines), newline="")


def _run_any(tmp, env, src=None, ffmpeg=None):
    """(exit code, stripped stdout lines, all output) of video.ps1 for the kit at tmp;
    src: the game folder holding VIDEO (default tmp)."""
    sets = "".join(f"$env:{k}='{v}';" for k, v in env.items())
    cmd = (f"$env:TOOLSDIR='tools'; $env:FFMPEG='{ffmpeg or tmp / 'ffmpeg.exe'}';{sets}"
           f"& '{tmp / 'lib' / 'video.ps1'}' -Src '{src or tmp}'; exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=tmp, capture_output=True, text=True, timeout=300)
    return r.returncode, [l.strip() for l in r.stdout.splitlines()], r.stdout + r.stderr


def _run(tmp, env):
    code, out, text = _run_any(tmp, env)
    assert code == 0, text
    return out


def test_config_keys_the_build_would_ignore(tmp_path):
    _kit(tmp_path, ["@echo off", "REM SET VIDASPECT=", "SET VIDOPT_001=--direct",
                    "SET VIDFPS_001=20", "SET VIDOPTS_1=--direct", "SET VIDOPTS_007=--direct",
                    "SET VIDAUTO_009=accepted", "SET VIDOPTS_001 =--compressed",
                    "SET VIDFPS=12.5", "SET VIDFPS=20", "SET VIDROUTE=1", "SET VIDROUTE_001=1"])
    out = _run(tmp_path, {"VIDFPS": "20"})
    assert out[:7] == [
        "warning: VIDOPT_001 (in CONFIG.BAT) is not a video setting the build reads; it is "
        "ignored - options for one clip go in VIDOPTS_NNN, NNN its three-digit number",
        "warning: VIDFPS_001 (in CONFIG.BAT) is not a video setting the build reads; it is "
        "ignored - options for one clip go in VIDOPTS_NNN, NNN its three-digit number",
        "warning: VIDOPTS_1 (in CONFIG.BAT) is not a video setting the build reads; it is "
        "ignored - options for one clip go in VIDOPTS_NNN, NNN its three-digit number",
        "warning: VIDOPTS_007 (in CONFIG.BAT) is for clip 007, but VIDEO has no 007.mp4 or .mkv; "
        "it is ignored",
        "warning: VIDAUTO_009 (in CONFIG.BAT) is for clip 009, but VIDEO has no 009.mp4 or .mkv; "
        "it is ignored",
        "warning: CONFIG.BAT line 8 is not read: 'SET VIDOPTS_001 =--compressed' - write it as "
        "SET NAME=value, with no space before the =",
        "warning: VIDFPS is set more than once in CONFIG.BAT; the build uses the last value set, '20'",
    ], out
    assert not [l for l in out if "VIDROUTE" in l]
    # vidtune shows the same lines for the config it loads
    assert config_warnings(tmp_path / "CONFIG.BAT", {"001"}) == out[:7]


def test_vidprofile_beside_vidaspect(tmp_path):
    _kit(tmp_path, ["SET VIDASPECT=16:9", "SET VIDPROFILE=n1"])
    out = _run(tmp_path, {"VIDASPECT": "16:9", "VIDPROFILE": "n1"})
    note = ("note: VIDPROFILE=n1 is set aside: VIDASPECT=16:9 sets the shape; remove VIDPROFILE "
            "(deprecated)")
    assert note in out
    assert config_warnings(tmp_path / "CONFIG.BAT", {"001"}) == [note]


def _encodes(out):
    return [l for l in out if l.startswith("encoding ")]


def test_replaced_source_older_reencodes_and_old_sidecars_do_not(tmp_path):
    _kit(tmp_path, ["SET VIDOPTS_001=--direct"], clips=("001", "002"))
    env = {"VIDOPTS_001": "--direct"}
    assert len(_encodes(_run(tmp_path, env))) == 2
    assert _encodes(_run(tmp_path, env)) == []          # second build: nothing
    video = tmp_path / "VIDEO"
    cfg = parse_config(tmp_path / "CONFIG.BAT")
    stamp = read_generation_stamp(tmp_path)
    # the sidecar is "hash size": nothing that a fresh checkout changes
    side1 = video / "001.vid.args"
    assert side1.read_text().split()[1:] == [str((video / "001.mp4").stat().st_size)]
    assert source_stamp(video / "001.mp4") == str((video / "001.mp4").stat().st_size)
    # an earlier kit's hash-only sidecar: up to date, and gains the size
    side2 = video / "002.vid.args"
    side2.write_text(side2.read_text().split()[0])
    clip2 = Clip("002", video / "002.mp4", video / "002.vid", side2)
    assert clip_state(clip2, cfg, stamp)[1] is False
    assert _encodes(_run(tmp_path, env)) == []
    assert side2.read_text().split()[1:] == [source_stamp(video / "002.mp4")]
    # a fresh checkout: every file gets a new time, the .vid no older than its source
    fresh = time.time() - 60
    for f in video.iterdir():
        os.utime(f, (fresh, fresh))
    assert _encodes(_run(tmp_path, env)) == []
    # 001 replaced by a different-size file dated before its .vid (a copy keeps its date)
    src = video / "001.mp4"
    old = os.stat(video / "001.vid").st_mtime - 3600
    src.write_bytes(b"another clip")
    os.utime(src, (old, old))
    clip1 = Clip("001", src, video / "001.vid", side1)
    assert clip_state(clip1, cfg, stamp)[1] is True
    assert _encodes(_run(tmp_path, env)) == ["encoding 001.mp4 -> 001.vid (--direct)"]
    assert clip_state(clip1, cfg, stamp)[1] is False
    assert _encodes(_run(tmp_path, env)) == []


def test_append_idiom_is_named_not_expanded(tmp_path):
    _kit(tmp_path, ["SET VIDOPTS=--dither 0.3", "SET VIDOPTS=%VIDOPTS% --prefilter"])
    out = _run(tmp_path, {"VIDOPTS": "--dither 0.3"})
    line = ("warning: VIDOPTS in CONFIG.BAT uses %VIDOPTS%, which the build does not expand - it "
            "is read as written, '%VIDOPTS% --prefilter'; write the whole value out on one SET line")
    assert out[0] == line and not [l for l in out if "more than once" in l], out
    assert config_warnings(tmp_path / "CONFIG.BAT", {"001"}) == [line]


@pytest.mark.parametrize("extra, line", [
    (("001.mkv",), "ERROR: clip 001 has more than one source in VIDEO (001.mkv and 001.mp4) - "
                   "keep one of them"),
    (("1.mp4",), "ERROR: clip 001 has more than one source in VIDEO (001.mp4 and 1.mp4) - "
                 "keep one of them"),
    (("001.mkv", "1.mkv"), "ERROR: clip 001 has more than one source in VIDEO (001.mkv, 001.mp4 "
                           "and 1.mkv) - keep one of them"),
])
def test_two_sources_for_one_clip_are_refused(tmp_path, extra, line):
    _kit(tmp_path, [], clips=("001", "002"))
    for name in extra:
        (tmp_path / "VIDEO" / name).write_bytes(b"x")
    code, out, text = _run_any(tmp_path, {})
    assert code == 1 and out == [line], text
    assert not list((tmp_path / "VIDEO").glob("*.vid"))
    # vidtune shows the same line with its config notes
    assert duplicate_sources(list_clips(tmp_path)) == [line]


def test_one_source_per_clip_has_no_refusal(tmp_path):
    _kit(tmp_path, [], clips=("001", "002"))
    assert duplicate_sources(list_clips(tmp_path)) == []
    assert len(_encodes(_run(tmp_path, {}))) == 2
    # a source's own encode (same name, sidecar beside it) is not a second source
    assert duplicate_sources(list_clips(tmp_path)) == []
    assert _encodes(_run(tmp_path, {})) == []


@pytest.mark.parametrize("ready, line", [
    # the source's own name: an encode that lost its sidecar, or a hand-made clip
    ("001.vid", "ERROR: clip 001: 001.vid beside 001.mp4 has no build record (001.vid.args) - "
                "delete 001.vid if the build made it, or remove 001.mp4 to keep a hand-made clip"),
    ("1.vid", "ERROR: clip 001 has more than one source in VIDEO (001.mp4 and 1.vid) - "
              "keep one of them"),
])
def test_ready_made_clip_beside_a_source_is_refused(tmp_path, ready, line):
    # a supplied .vid with no sidecar is never overwritten by the source's encode
    _kit(tmp_path, [], clips=("001", "002"))
    mine = tmp_path / "VIDEO" / ready
    mine.write_bytes(b"MINE")
    code, out, text = _run_any(tmp_path, {})
    assert code == 1 and out == [line], text
    assert mine.read_bytes() == b"MINE"
    assert duplicate_sources(list_clips(tmp_path)) == [line]


def test_own_name_vid_among_more_sources_keeps_the_general_line(tmp_path):
    _kit(tmp_path, [], clips=("001", "002"))
    (tmp_path / "VIDEO" / "1.mp4").write_bytes(b"x")
    (tmp_path / "VIDEO" / "001.vid").write_bytes(b"MINE")
    line = ("ERROR: clip 001 has more than one source in VIDEO (001.mp4, 001.vid and 1.mp4) - "
            "keep one of them")
    code, out, text = _run_any(tmp_path, {})
    assert code == 1 and out == [line], text
    assert duplicate_sources(list_clips(tmp_path)) == [line]


def _assets_video(tmp, vids):
    """(exit code, stripped stdout lines, all output) of assets.ps1 -Stage Video staging the
    ready-made vids (name -> bytes) from tmp\\VIDEO into tmp\\DATA."""
    (tmp / "lib").mkdir()
    for f in ("assets.ps1", "kitplatform.ps1"):
        shutil.copy(LIB / f, tmp / "lib" / f)
    (tmp / "VIDEO").mkdir()
    (tmp / "DATA").mkdir()
    for name, data in vids.items():
        (tmp / "VIDEO" / name).write_bytes(data)
    cmd = (f"& '{tmp / 'lib' / 'assets.ps1'}' -Stage Video -Src '{tmp}' -Data '{tmp / 'DATA'}'; "
           f"exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=tmp, capture_output=True, text=True, timeout=300)
    return r.returncode, [l.strip() for l in r.stdout.splitlines()], r.stdout + r.stderr


def test_two_ready_made_clips_for_one_number_are_refused(tmp_path):
    code, out, text = _assets_video(tmp_path, {"001.vid": b"A", "1.vid": b"B", "002.vid": b"C"})
    assert code == 1 and out == ["ERROR: clip 001 has more than one source in VIDEO (001.vid and "
                                 "1.vid) - keep one of them"], text
    assert not list((tmp_path / "DATA").iterdir())


def test_one_ready_made_clip_per_number_is_staged(tmp_path):
    code, out, text = _assets_video(tmp_path, {"1.vid": b"A", "002.vid": b"C"})
    assert code == 0, text
    assert (tmp_path / "DATA" / "001.VID").read_bytes() == b"A"
    assert (tmp_path / "DATA" / "002.VID").read_bytes() == b"C"


FAILING_VIDENC = (
    "import sys\n"
    "from pathlib import Path\n"
    "Path(sys.argv[2]).write_bytes(b'PART')\n"
    "sys.exit(1)\n"
)


def test_wildcard_characters_in_paths(tmp_path):
    # [ ] in the game folder and the ffmpeg folder are names, not patterns
    _kit(tmp_path, [], clips=())
    src = tmp_path / "my [game]"
    (src / "VIDEO").mkdir(parents=True)
    (src / "VIDEO" / "001.mp4").write_bytes(b"x")
    ff = tmp_path / "ff [1]" / "ffmpeg.exe"
    ff.parent.mkdir()
    ff.write_bytes(b"x")
    vid, side = src / "VIDEO" / "001.vid", src / "VIDEO" / "001.vid.args"
    code, out, text = _run_any(tmp_path, {}, src=src, ffmpeg=ff)
    assert code == 0 and len(_encodes(out)) == 1, text
    assert vid.read_bytes() == b"FAKEVID" and side.is_file()
    assert _encodes(_run_any(tmp_path, {}, src=src, ffmpeg=ff)[1]) == []
    # a failed encode removes its partial clip and sidecar
    (src / "VIDEO" / "001.mp4").write_bytes(b"another clip")
    (tmp_path / "lib" / "videnc.py").write_text(FAILING_VIDENC)
    code, out, text = _run_any(tmp_path, {}, src=src, ffmpeg=ff)
    assert code == 1 and "ERROR: videnc failed on 001.mp4" in out, text
    assert not vid.exists() and not side.exists()
