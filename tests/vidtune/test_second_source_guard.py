"""vidtune writes no clip the build refuses as having two sources: Accept stops with the
build's line, and Encode Stale + Edited leaves the clip out and names it. A hand-made
.vid beside its source (no sidecar) and two sources of one number (001.mp4, 1.mp4) both."""
from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QTimer, Signal

from vidtune import mainwindow as vt_mainwindow
from vidtune.kitmodel import duplicate_sources, list_clips
from vidtune.mainwindow import MainWindow

HAND = ("ERROR: clip 001: 1.vid beside 1.mp4 has no build record (1.vid.args) - delete 1.vid "
        "if the build made it, or remove 1.mp4 to keep a hand-made clip")
TWO = ("ERROR: clip 001 has more than one source in VIDEO (001.mp4 and 1.mp4) - keep one of them")


class _FakeEncodeJob(QObject):
    line = Signal(str)
    finished = Signal(int, dict)
    outputs = []

    def __init__(self, encoder_argv, ffmpeg):
        super().__init__()

    def start(self, input_path, output_path, args):
        _FakeEncodeJob.outputs.append(Path(output_path).name)
        Path(output_path).write_bytes(b"FAKEVID")
        QTimer.singleShot(0, lambda: self.finished.emit(0, {}))

    def cancel(self):
        pass


@pytest.fixture
def seen(monkeypatch):
    msgs = []
    monkeypatch.setattr(vt_mainwindow.QMessageBox, "critical",
                        staticmethod(lambda parent, title, text, *a: msgs.append(text)))
    return msgs


def _layout(kit, case):
    video = kit / "VIDEO"
    if case == "hand":
        (video / "1.vid").write_bytes(b"MINE")      # no 1.vid.args: not the build's
        return HAND
    (video / "001.mp4").write_bytes(b"y")
    return TWO


def _snapshot(kit):
    return {p.relative_to(kit): p.read_bytes() for p in kit.rglob("*")
            if p.is_file() and (p.parent.name == "VIDEO" or p.suffix.upper() in (".BAT", ".CFG"))}


@pytest.mark.parametrize("case", ["hand", "two"])
def test_accept_refused(fixture_kit, qtbot, seen, case):
    line = _layout(fixture_kit, case)
    assert duplicate_sources(list_clips(fixture_kit)) == [line]
    before = _snapshot(fixture_kit)
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.stamp = "pal9k"
    assert line in win._config_notes.text().split("\n")
    win.select_clip("001")
    win.full_ok["001"] = win.full_argv("001")
    (win.scratch_dir / "full_001.vid").write_bytes(b"FAKEVID")
    win.on_accept()
    assert seen == [line]
    assert _snapshot(fixture_kit) == before


@pytest.mark.parametrize("case", ["hand", "two"])
def test_encode_stale_leaves_the_clip_out(fixture_kit, qtbot, monkeypatch, seen, case):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _FakeEncodeJob)
    _FakeEncodeJob.outputs = []
    line = _layout(fixture_kit, case)
    before = {k: v for k, v in _snapshot(fixture_kit).items() if not k.name.startswith("002")}
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.stamp = "pal9k"
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    assert "001" in [c.num3 for c, _ in win._stale_clips()]
    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=5000)
    assert _FakeEncodeJob.outputs == ["002.vid"]          # 001 never encoded
    assert (fixture_kit / "VIDEO" / "002.vid").read_bytes() == b"FAKEVID"
    assert (fixture_kit / "VIDEO" / "002.vid.args").is_file()
    after = {k: v for k, v in _snapshot(fixture_kit).items() if not k.name.startswith("002")}
    assert after == before
    assert win.metrics_bar._failure_box.toPlainText() == line
    assert seen == []
