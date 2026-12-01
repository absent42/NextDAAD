"""A hand-written VIDOPTS_NNN line opens as not edited whatever its token
order; a real change still shows as edited; Encode Stale + Edited leaves a
hand-ordered line as written, with the build's hash."""
import re
from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QTimer, Signal

from vidtune import mainwindow as vt_mainwindow
from vidtune.kitmodel import arg_hash, clip_state, parse_config
from vidtune.mainwindow import MainWindow
from vidtune.settingsmodel import build_arg_vector

REPO = Path(__file__).resolve().parents[2]
LINES = sorted(set(l.strip() for l in re.findall(r"SET VIDOPTS_\d{3}=(.*)",
                              (REPO / "manual" / "video.md").read_text(encoding="utf-8")) if l.strip()))


def _kit(tmp, per):
    (tmp / "VIDEO").mkdir()
    (tmp / "lib").mkdir()
    (tmp / "lib" / "video.ps1").write_text("# fixture: no stamp\n")
    (tmp / "VIDEO" / "001.mp4").write_bytes(b"x")
    (tmp / "CONFIG.BAT").write_text(
        "@echo off\r\nSET TOOLSDIR=tools\r\nSET VIDASPECT=\r\nSET VIDFPS=\r\nSET VIDOPTS=\r\n"
        f"SET VIDOPTS_001={per}\r\nSET VIDPROFILE=\r\n", newline="")
    return tmp


def _status(win, num3="001"):
    for i in range(win.clip_list.count()):
        item = win.clip_list.item(i)
        if item.data(vt_mainwindow.Qt.UserRole) == num3:
            return item.data(vt_mainwindow._ClipDelegate.STATUS_ROLE)
    return None


def _window(kit, qtbot):
    win = MainWindow(kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    return win


def test_manual_has_example_lines():
    assert len(LINES) >= 4 and any(l.split()[0] != "--direct" for l in LINES), LINES


@pytest.mark.parametrize("per", LINES)
def test_manual_line_opens_not_edited(tmp_path, qtbot, per):
    win = _window(_kit(tmp_path, per), qtbot)
    assert not win._has_unsaved_edits("001")
    assert _status(win) != "edited"


@pytest.mark.parametrize("per, change", [
    ("--compressed --dither 0", dict(dither=0.3)),
    ("--direct --shape 256x192", dict(shape="320x192")),
])
def test_a_real_change_shows_as_edited(tmp_path, qtbot, per, change):
    win = _window(_kit(tmp_path, per), qtbot)
    s = dict(win.settings_panel.get_settings(), **change)
    win.settings_panel.set_settings(s, win.kit_base)
    win._on_panel_touched()
    win._refresh_current_status()
    assert win._has_unsaved_edits("001")
    assert _status(win) == "edited"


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


def test_encode_stale_keeps_a_hand_ordered_line(tmp_path, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _FakeEncodeJob)
    kit = _kit(tmp_path, "--direct --shape 256x192")
    before = {p.name: p.read_bytes() for p in kit.glob("CONFIG*.BAT")}
    win = _window(kit, qtbot)
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    win.stamp = "sp5"
    clip = win.clips[0]
    assert clip_state(clip, win.cfg, win.stamp)[1]          # stale: no .vid yet
    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=5000)
    assert {p.name: p.read_bytes() for p in kit.glob("CONFIG*.BAT")} == before
    cfg = parse_config(kit / "CONFIG.BAT")
    assert clip.sidecar.read_text().split()[0] == arg_hash("sp5", build_arg_vector(cfg, "001"))
    assert not clip_state(clip, cfg, "sp5")[1]
