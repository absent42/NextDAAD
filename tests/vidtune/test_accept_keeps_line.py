"""Accept after Encode Full leaves a saved clip line that means the same as
written: no config write, no .bak, and the build finds the clip up to date."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QTimer, Signal

from vidtune import mainwindow as vt_mainwindow
from vidtune.kitmodel import clip_state, parse_config
from vidtune.mainwindow import MainWindow

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "authoring-kit" / "lib"
PS = shutil.which("pwsh") or shutil.which("powershell")

LINES = ["--direct --fps 25", "--fps=25", "--width 320 --aspect 2.0", "--fps 25",
         "--sparse-hold hidden", "--width 256", "--dither=0.2 --direct"]
GLOBALS = [{}, {"VIDASPECT": "16:9", "VIDFPS": "20", "VIDOPTS": "--dither 0.3"}]

FAKE_VIDENC = "import sys\nopen(sys.argv[2], 'wb').write(b'FAKEVID')\nprint('ENCODED')\n"


class _FakeEncodeJob(QObject):
    line = Signal(str)
    progress = Signal(dict)
    finished = Signal(int, dict)

    def __init__(self, encoder_argv, ffmpeg, parent=None):
        super().__init__(parent)

    def start(self, input_path, output_path, args):
        Path(output_path).write_bytes(b"FAKEVID")
        QTimer.singleShot(0, lambda: self.finished.emit(0, {}))

    def cancel(self):
        pass


def _kit(tmp, glob, per):
    (tmp / "lib").mkdir()
    (tmp / "VIDEO").mkdir()
    for f in ("video.ps1", "kitplatform.ps1"):
        shutil.copy(LIB / f, tmp / "lib" / f)
    (tmp / "lib" / "videnc.py").write_text(FAKE_VIDENC)
    (tmp / "ffmpeg.exe").write_bytes(b"x")
    (tmp / "VIDEO" / "001.mp4").write_bytes(b"x")
    env = {"VIDASPECT": "", "VIDFPS": "", "VIDOPTS": "", **glob, "VIDOPTS_001": per}
    (tmp / "CONFIG.BAT").write_text(
        "@echo off\r\nSET TOOLSDIR=tools\r\n" + "".join(f"SET {k}={v}\r\n" for k, v in env.items()),
        newline="")
    return env


def _files(kit):
    return {p.name: p.read_bytes() for p in kit.iterdir() if p.is_file()}


def _build_encodes(kit, env):
    sets = "".join(f"$env:{k}='{v}';" for k, v in env.items())
    cmd = (f"$env:TOOLSDIR='tools'; $env:FFMPEG='{kit / 'ffmpeg.exe'}';{sets}"
           f"& '{kit / 'lib' / 'video.ps1'}' -Src '{kit}'; exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=kit, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return [l.strip() for l in r.stdout.splitlines() if l.strip().startswith("encoding ")]


@pytest.mark.parametrize("glob", GLOBALS, ids=["no-globals", "globals"])
@pytest.mark.parametrize("per", LINES)
def test_accept_keeps_a_line_of_the_same_meaning(tmp_path, qtbot, monkeypatch, glob, per):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _FakeEncodeJob)
    env = _kit(tmp_path, glob, per)
    before = _files(tmp_path)
    win = MainWindow(tmp_path)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    assert win.stamp == "sp5"
    win.on_encode_full()
    qtbot.waitUntil(lambda: win._job is None, timeout=5000)
    assert win.accept_button.isEnabled()
    win.on_accept()
    after = _files(tmp_path)
    assert {n: after[n] for n in after if n.upper().startswith("CONFIG")} == \
        {n: before[n] for n in before if n.upper().startswith("CONFIG")}
    assert not list(tmp_path.glob("*.bak"))
    clip = win.clips[0]
    assert clip.vid.read_bytes() == b"FAKEVID"
    assert not clip_state(clip, parse_config(tmp_path / "CONFIG.BAT"), "sp5")[1]
    if PS is not None and sys.platform == "win32":
        assert _build_encodes(tmp_path, env) == []


def test_accept_rewrites_a_line_naming_two_routes(tmp_path, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _FakeEncodeJob)
    _kit(tmp_path, {}, "--direct --compressed")
    win = MainWindow(tmp_path)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    win.on_encode_full()
    qtbot.waitUntil(lambda: win._job is None, timeout=5000)
    win.on_accept()
    assert parse_config(tmp_path / "CONFIG.BAT").per_clip["001"] == "--direct"
