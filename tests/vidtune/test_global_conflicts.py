"""Two global settings that disagree, and an option repeated inside one line:
the build names the one used and the one set aside, vidtune shows the same
lines, and the vectors do not change."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from vidtune.kitmodel import config_warnings, parse_config
from vidtune.mainwindow import MainWindow
from vidtune.settingsmodel import build_arg_vector, picture_shape
import nxv2enc

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "authoring-kit" / "lib"
PS = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PS is None or sys.platform != "win32",
                                reason="video.ps1 needs Windows PowerShell")

FAKE_VIDENC = (
    "import json, sys\n"
    "from pathlib import Path\n"
    "Path(sys.argv[2]).write_bytes(b'FAKEVID')\n"
    "Path(sys.argv[2] + '.argv.json').write_text(json.dumps(sys.argv[5:]))\n"
)

CASES = [
    ({"VIDFPS": "20", "VIDOPTS": "--fps 25"},
     ["note: --fps 25 in VIDOPTS replaces VIDFPS=20"], []),
    ({"VIDASPECT": "16:9", "VIDOPTS": "--shape scope"},
     ["note: --shape scope in VIDOPTS replaces VIDASPECT=16:9"], []),
    ({"VIDASPECT": "16:9", "VIDOPTS": "--aspect 2.0"},
     ["note: --aspect 2.0 in VIDOPTS replaces VIDASPECT=16:9"], []),
    ({"VIDASPECT": "2.35", "VIDOPTS": "--shape scope"},
     ["note: VIDASPECT=2.35 replaces --shape scope in VIDOPTS"], []),
    ({"VIDOPTS": "--dither 0.2 --dither 0.4"},
     ["note: --dither 0.4 replaces the earlier --dither 0.2 in VIDOPTS"], []),
    ({"VIDOPTS_001": "--dither 0.2 --dither=0.4"},
     [], ["--dither=0.4 replaces the earlier --dither 0.2 in VIDOPTS_001"]),
    ({"VIDOPTS": "--dither 0.3", "VIDOPTS_001": "--dither 0.2 --dither 0.4"},
     [], ["its own --dither 0.4 replaces the global --dither 0.3",
          "--dither 0.4 replaces the earlier --dither 0.2 in VIDOPTS_001"]),
    ({"VIDFPS": "25", "VIDOPTS": "--fps=25 --shape 16:9 --direct --direct",
      "VIDASPECT": "16:9"}, [], []),
    # a comma decimal is the same rate as its dot form
    ({"VIDFPS": "12,5", "VIDOPTS": "--fps 12.5"}, [], []),
    ({"VIDFPS": "12,5", "VIDOPTS": "--fps 20"},
     ["note: --fps 20 in VIDOPTS replaces VIDFPS=12,5"], []),
]


def test_comma_decimal_vidfps_reaches_the_encoder_with_a_dot(tmp_path):
    env = {"VIDFPS": "12,5"}
    _kit(tmp_path, env)
    _run(tmp_path, env)
    argv = json.loads((tmp_path / "VIDEO" / "001.vid.argv.json").read_text())
    assert argv[argv.index("--fps") + 1] == "12.5"
    assert argv == build_arg_vector(parse_config(tmp_path / "CONFIG.BAT"), "001")


def test_vidprofile_shape_and_rate_against_vidopts(tmp_path):
    # VIDPROFILE alone sets the shape and its v1 rate (n0: full, 12.5); vidtune does not
    # encode it (it asks for VIDASPECT) but shows the build's lines
    env = {"VIDPROFILE": "n0", "VIDOPTS": "--fps 25 --shape scope"}
    _kit(tmp_path, env)
    out = _run(tmp_path, env)
    before = [l for l in out if not re.match(r"\d{3}: |encoding ", l)]
    assert before == [
        "note: VIDPROFILE is deprecated (v1 profiles are gone) - using shape 'full' and fps 12.5 "
        "(v1 n0's own rate); set VIDASPECT/VIDFPS instead",
        "note: --shape scope in VIDOPTS replaces VIDPROFILE=n0",
        "note: --fps 25 in VIDOPTS replaces the rate of VIDPROFILE=n0"], out
    assert config_warnings(tmp_path / "CONFIG.BAT", {"001"}) == before


def _kit(tmp, env):
    (tmp / "lib").mkdir()
    (tmp / "VIDEO").mkdir()
    for f in ("video.ps1", "kitplatform.ps1"):
        shutil.copy(LIB / f, tmp / "lib" / f)
    (tmp / "lib" / "videnc.py").write_text(FAKE_VIDENC)
    (tmp / "ffmpeg.exe").write_bytes(b"x")
    (tmp / "VIDEO" / "001.mp4").write_bytes(b"x")
    (tmp / "CONFIG.BAT").write_text("".join(f"SET {k}={v}\r\n" for k, v in env.items()),
                                    newline="")


def _run(tmp, env):
    sets = "".join(f"$env:{k}='{v}';" for k, v in env.items())
    cmd = (f"$env:TOOLSDIR='tools'; $env:FFMPEG='{tmp / 'ffmpeg.exe'}';{sets}"
           f"& '{tmp / 'lib' / 'video.ps1'}' -Src '{tmp}'; exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=tmp, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return [l.strip() for l in r.stdout.splitlines() if l.strip()]


@pytest.mark.parametrize("env, glob, clip", CASES)
def test_build_and_vidtune_name_the_setting_used(tmp_path, qtbot, env, glob, clip):
    _kit(tmp_path, env)
    out = _run(tmp_path, env)
    before = [l for l in out if not re.match(r"\d{3}: |encoding ", l)]
    assert before == glob, out
    own = [l[len("001: "):] for l in out
           if l.startswith("001: ") and not l.startswith("001: applying ")]
    assert own == clip, out
    cfg = parse_config(tmp_path / "CONFIG.BAT")
    argv = json.loads((tmp_path / "VIDEO" / "001.vid.argv.json").read_text())
    assert argv == build_arg_vector(cfg, "001")
    assert config_warnings(tmp_path / "CONFIG.BAT", {"001"}) == glob
    win = MainWindow(tmp_path)
    qtbot.addWidget(win)
    win.select_clip("001")
    assert win._config_notes.text().split("\n") == (glob or [""])
    notes = win.settings_panel.notes_label.text()
    assert (notes.split("\n") if notes else []) == clip


def test_bare_width_uses_the_ratio_the_notes_name(tmp_path, qtbot):
    # VIDASPECT=2.35 wins over VIDOPTS --shape scope; a clip's bare --width keeps that ratio
    env = {"VIDASPECT": "2.35", "VIDOPTS": "--shape scope", "VIDOPTS_001": "--width 288"}
    _kit(tmp_path, env)
    out = _run(tmp_path, env)
    assert "note: VIDASPECT=2.35 replaces --shape scope in VIDOPTS" in out, out
    assert "001: its own --width 288 takes its height from VIDASPECT=2.35" in out, out
    argv = json.loads((tmp_path / "VIDEO" / "001.vid.argv.json").read_text())
    assert argv == build_arg_vector(parse_config(tmp_path / "CONFIG.BAT"), "001")
    h = nxv2enc.free_height(288, 2.35)[0]
    assert picture_shape(argv)["dims"] == (288, h)
    win = MainWindow(tmp_path)
    qtbot.addWidget(win)
    win.select_clip("001")
    assert win._config_notes.text() == "note: VIDASPECT=2.35 replaces --shape scope in VIDOPTS"
    assert win.settings_panel.notes_label.text().split("\n") == [
        "its own --width 288 takes its height from VIDASPECT=2.35",
        "note: --aspect 2.35 sets the shape; --shape scope is set aside",
        f"note: --aspect 2.35: width 288 -> free height {h}"]


@pytest.mark.parametrize("env, label", [
    ({"VIDFPS": "20", "VIDOPTS": "--fps 25"}, "--fps 25 in VIDOPTS"),
    ({"VIDFPS": "20"}, "VIDFPS=20"),
    ({"VIDOPTS": "--fps 20 --fps=25"}, "--fps=25 in VIDOPTS"),
])
def test_kit_wide_label_names_the_source_that_wins(tmp_path, qtbot, env, label):
    _kit(tmp_path, env)
    win = MainWindow(tmp_path)
    qtbot.addWidget(win)
    assert win.settings_panel.kit_wide["fps"] == label
