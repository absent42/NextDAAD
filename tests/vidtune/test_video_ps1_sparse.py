"""video.ps1 against vidtune's arg vector for saved settings from an older
kit: options of the old compressed format dropped with a notice naming the
clip, a 256-wide compressed shape encoded uncompressed, the same hash."""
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


def test_video_ps1_retires_old_options_like_vidtune(tmp_path):
    (tmp_path / "lib").mkdir()
    (tmp_path / "VIDEO").mkdir()
    (tmp_path / "tools").mkdir()
    for f in ("video.ps1", "kitplatform.ps1"):
        shutil.copy(LIB / f, tmp_path / "lib" / f)
    (tmp_path / "lib" / "videnc.py").write_text(FAKE_VIDENC)
    ffmpeg = tmp_path / "ffmpeg.exe"
    ffmpeg.write_bytes(b"x")
    for n in PER_CLIP:
        (tmp_path / "VIDEO" / f"{n}.mp4").write_bytes(b"x")
    lines = "".join(f"SET VIDOPTS_{n}={v}\r\n" for n, v in PER_CLIP.items())
    (tmp_path / "CONFIG.BAT").write_text(
        "SET TOOLSDIR=tools\r\nSET VIDASPECT=\r\nSET VIDFPS=\r\n"
        "SET VIDOPTS=--no-merge\r\n" + lines, newline="")

    env = "".join(f"$env:VIDOPTS_{n}='{v}';" for n, v in PER_CLIP.items())
    cmd = (f"$env:TOOLSDIR='tools'; $env:VIDASPECT=''; $env:VIDFPS='';"
           f"$env:VIDOPTS='--no-merge'; $env:VIDPROFILE=''; $env:FFMPEG='{ffmpeg}';"
           f"{env} & '{tmp_path / 'lib' / 'video.ps1'}'")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=tmp_path, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr

    cfg = parse_config(tmp_path / "CONFIG.BAT")
    stamp = read_generation_stamp(tmp_path)
    assert stamp == "sp1"
    for clip in list_clips(tmp_path):
        want = build_arg_vector(cfg, clip.num3)
        got = json.loads(Path(str(clip.vid) + ".argv.json").read_text())
        assert got == want, clip.num3
        assert clip.sidecar.read_text().strip() == arg_hash(stamp, want), clip.num3
    out = r.stdout
    assert "001: dropped --no-merge --tile-slack 0.5 --kf-cadence 2" in out
    assert "002: dropped --no-merge --tile-slack 0.5" in out
    assert "002: shape classic plays on the 256-wide screen" in out
    assert "003: dropped --no-merge" in out
    assert "003: shape" not in out
    assert build_arg_vector(cfg, "002") == ["--shape", "classic", "--direct"]
