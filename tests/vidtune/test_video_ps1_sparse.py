"""video.ps1 against vidtune's arg vector for saved settings from an older
kit: options of the old compressed format dropped with a notice naming the
clip, a 256-wide compressed shape encoded uncompressed, the same hash; a
leftover VIDROUTE line ignored."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from vidtune.kitmodel import arg_hash, list_clips, parse_config, read_generation_stamp
from vidtune.settingsmodel import build_arg_vector

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "authoring-kit" / "lib"
PS = shutil.which("pwsh") or shutil.which("powershell")

pytestmark = pytest.mark.skipif(PS is None or sys.platform != "win32",
                                reason="video.ps1 needs Windows PowerShell")

FAKE_VIDENC = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "out = Path(sys.argv[2])\n"
    "out.write_bytes(b'FAKEVID')\n"
    "Path(str(out) + '.argv.json').write_text(json.dumps(sys.argv[5:]))\n"
)

PER_CLIP = {
    "001": "--tile-slack 0.5 --dither 0 --kf-cadence 2",
    "002": "--shape classic --tile-slack 0.5",
    "003": "--direct --shape 256x192",
}


def _kit(tmp_path, per_clip, vidopts="", vidroute="", vidaspect=""):
    (tmp_path / "lib").mkdir()
    (tmp_path / "VIDEO").mkdir()
    (tmp_path / "tools").mkdir()
    for f in ("video.ps1", "kitplatform.ps1"):
        shutil.copy(LIB / f, tmp_path / "lib" / f)
    (tmp_path / "lib" / "videnc.py").write_text(FAKE_VIDENC)
    for n in per_clip:
        (tmp_path / "VIDEO" / f"{n}.mp4").write_bytes(b"x")
    lines = "".join(f"SET VIDOPTS_{n}={v}\r\n" for n, v in per_clip.items())
    (tmp_path / "CONFIG.BAT").write_text(
        f"SET TOOLSDIR=tools\r\nSET VIDASPECT={vidaspect}\r\nSET VIDFPS=\r\n"
        f"SET VIDOPTS={vidopts}\r\nSET VIDROUTE={vidroute}\r\n" + lines, newline="")


def _run(tmp_path, per_clip, vidopts="", vidroute="", vidaspect=""):
    ffmpeg = tmp_path / "ffmpeg.exe"
    ffmpeg.write_bytes(b"x")
    env = "".join(f"$env:VIDOPTS_{n}='{v}';" for n, v in per_clip.items())
    cmd = (f"$env:TOOLSDIR='tools'; $env:VIDASPECT='{vidaspect}'; $env:VIDFPS='';"
           f"$env:VIDOPTS='{vidopts}'; $env:VIDROUTE='{vidroute}'; $env:VIDPROFILE='';"
           f"$env:FFMPEG='{ffmpeg}';"
           f"{env} & '{tmp_path / 'lib' / 'video.ps1'}'; exit $LASTEXITCODE")
    return subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                          cwd=tmp_path, capture_output=True, text=True, timeout=300)


def _check_parity(tmp_path):
    cfg = parse_config(tmp_path / "CONFIG.BAT")
    stamp = read_generation_stamp(tmp_path)
    assert stamp == "sp5"
    got_all = {}
    for clip in list_clips(tmp_path):
        want = build_arg_vector(cfg, clip.num3)
        got = json.loads(Path(str(clip.vid) + ".argv.json").read_text())
        assert got == want, clip.num3
        assert clip.sidecar.read_text().split()[0] == arg_hash(stamp, want), clip.num3
        got_all[clip.num3] = got
    return cfg, got_all


def test_video_ps1_retires_old_options_like_vidtune(tmp_path):
    _kit(tmp_path, PER_CLIP, vidopts="--no-merge")
    r = _run(tmp_path, PER_CLIP, vidopts="--no-merge")
    assert r.returncode == 0, r.stdout + r.stderr
    cfg, _ = _check_parity(tmp_path)
    out = r.stdout
    assert "001: dropped --no-merge --tile-slack 0.5 --kf-cadence 2" in out
    assert "002: dropped --no-merge --tile-slack 0.5" in out
    assert ("002: shape classic is not offered compressed - encoding it uncompressed "
            "(--direct)") in out
    assert "003: dropped --no-merge" in out
    assert "003: shape" not in out
    assert build_arg_vector(cfg, "002") == ["--shape", "classic", "--direct"]


@pytest.mark.parametrize("vidroute", ["uncompressed", "fast"])
def test_leftover_vidroute_line_is_ignored(tmp_path, vidroute):
    # an unknown key, as any other: no notice, no change to vector or hash
    per = {"001": "--dither 0", "002": "--compressed"}
    _kit(tmp_path, per, vidroute=vidroute)
    r = _run(tmp_path, per, vidroute=vidroute)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "VIDROUTE" not in r.stdout and "--default-route" not in r.stdout
    _cfg, got = _check_parity(tmp_path)
    assert got["001"] == ["--dither", "0"]
    assert got["002"] == ["--compressed"]


def test_parity_hold_256_wide_direct_preset(tmp_path):
    per = {"001": "--sparse-hold previous", "002": "--shape 256x192",
           "003": "--direct --shape 280x224 --fps 25"}
    _kit(tmp_path, per)
    r = _run(tmp_path, per)
    assert r.returncode == 0, r.stdout + r.stderr
    _cfg, got = _check_parity(tmp_path)
    assert got["001"] == ["--sparse-hold", "previous"]
    assert got["002"] == ["--shape", "256x192", "--direct"]
    assert got["003"] == ["--direct", "--shape", "280x224", "--fps", "25"]


@pytest.mark.parametrize("opts, vidaspect, vidopts, shape, named", [
    ("--shape classic --compressed", "", "", "classic (from VIDOPTS_001)",
     "--compressed (from VIDOPTS_001)"),
    ("--shape 256x192 --sparse-hold previous", "", "", "256x192 (from VIDOPTS_001)",
     "--sparse-hold previous (from VIDOPTS_001)"),
    ("--compressed", "classic", "", "classic (from VIDASPECT)", "--compressed (from VIDOPTS_001)"),
    ("--dither 0", "", "--shape 256x144 --compressed", "256x144 (from VIDOPTS)",
     "--compressed (from VIDOPTS)"),
])
def test_compressed_on_the_256_screen_names_what_the_author_wrote(tmp_path, opts, vidaspect,
                                                                  vidopts, shape, named):
    per = {"001": opts}
    _kit(tmp_path, per, vidopts=vidopts, vidaspect=vidaspect)
    r = _run(tmp_path, per, vidopts=vidopts, vidaspect=vidaspect)
    assert r.returncode == 1
    assert (f"ERROR: 001: shape {shape} plays only on the 256-wide screen, which the "
            f"compressed route does not use, and {named} asks for the compressed route - "
            f"remove one of them, or choose a 320-wide shape") in r.stdout
    assert "--direct" not in r.stdout
    assert not (tmp_path / "VIDEO" / "001.vid").exists()
