"""video.ps1 lines for config the build would otherwise pass over in silence:
unknown or malformed VID keys, duplicates, per-clip keys with no source,
VIDPROFILE beside VIDASPECT; and the cache rule for a replaced source."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from vidtune.kitmodel import (Clip, clip_state, config_warnings, parse_config,
                              read_generation_stamp, source_stamp)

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


def _run(tmp, env):
    sets = "".join(f"$env:{k}='{v}';" for k, v in env.items())
    cmd = (f"$env:TOOLSDIR='tools'; $env:FFMPEG='{tmp / 'ffmpeg.exe'}';{sets}"
           f"& '{tmp / 'lib' / 'video.ps1'}' -Src '{tmp}'; exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=tmp, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return [l.strip() for l in r.stdout.splitlines()]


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
