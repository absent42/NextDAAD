"""A clip without saved settings opens on Auto (kit default): the panel holds
the kit's defaults and Preview / Encode Full run the build's own vector."""
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

import vidtune
from vidtune import mainwindow as vt_mainwindow
from vidtune import presets
from vidtune.encoderun import summarize_report
from vidtune.kitmodel import arg_hash, parse_config
from vidtune.mainwindow import MainWindow
from vidtune.settingsmodel import build_arg_vector, effective_settings


def _window(kit, qtbot, num3="001"):
    win = MainWindow(kit)
    qtbot.addWidget(win)
    win.select_clip(num3)
    return win


def _fresh(kit, qtbot):
    """Every .vid fresh, so only an edit queues a clip."""
    win = MainWindow(kit)
    qtbot.addWidget(win)
    win.stamp = "sp3"
    for clip in win.clips:
        clip.vid.write_bytes(b"FAKEVID")
        clip.sidecar.write_text(arg_hash("sp3", build_arg_vector(win.cfg, clip.num3)))
    win._populate_clip_list()
    return win


def _status(win, num3):
    for i in range(win.clip_list.count()):
        item = win.clip_list.item(i)
        if item.data(vt_mainwindow.Qt.UserRole) == num3:
            return item.data(vt_mainwindow._ClipDelegate.STATUS_ROLE)
    return None


def test_version():
    assert vidtune.__version__ == "0.15"


def test_untouched_clip_opens_on_auto(fixture_kit, qtbot):
    win = _window(fixture_kit, qtbot)
    s = win.settings_panel.get_settings()
    assert s == effective_settings(win.cfg, "001")
    assert s["direct"] is False and s["compressed"] is False
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")
    assert "compressed" in win.settings_panel.size_label.text()
    want = build_arg_vector(win.cfg, "001")
    assert win.full_argv("001") == want and win.preview_argv("001") == want
    assert _status(win, "001") != "edited"
    assert not hasattr(presets, "OPENING_ROUTE")


def test_auto_follows_vidroute(fixture_kit, qtbot):
    with open(fixture_kit / "CONFIG.BAT", "a", newline="") as f:
        f.write("SET VIDROUTE=uncompressed\r\n")
    win = _window(fixture_kit, qtbot)
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): uncompressed")
    assert win.full_argv("001")[-2:] == ["--default-route", "uncompressed"]


def test_accept_in_auto_leaves_the_build_vector(fixture_kit, qtbot):
    win = _fresh(fixture_kit, qtbot)
    before = build_arg_vector(win.cfg, "001")
    win.select_clip("001")
    win.full_ok["001"] = win.full_argv("001")
    (win.scratch_dir / "full_001.vid").write_bytes(b"FAKEVID")
    win.on_accept()
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    assert build_arg_vector(cfg, "001") == before
    assert "001" not in cfg.per_clip and cfg.routes == {"001": "quiet"}   # the Auto marker
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")


def test_picking_full_rate_is_that_preset(fixture_kit, qtbot):
    win = _fresh(fixture_kit, qtbot)
    win.select_clip("001")
    win.settings_panel._on_route_chosen("fullrate")
    s = win.settings_panel.get_settings()
    assert s["direct"] is True and s["shape"] == "256x192"
    assert win.settings_panel.size_label.text() == "uncompressed, stereo: 1.27 MB a second"
    assert _status(win, "001") == "edited"
    win.full_ok["001"] = win.full_argv("001")
    (win.scratch_dir / "full_001.vid").write_bytes(b"FAKEVID")
    win.on_accept()
    saved = parse_config(fixture_kit / "CONFIG.BAT").per_clip["001"].split()
    assert "--direct" in saved and saved[saved.index("--shape") + 1] == "256x192"


def test_configs_from_older_vidtune_load_and_build_unchanged(fixture_kit, qtbot):
    for n in ("003", "004"):
        (fixture_kit / "VIDEO" / f"{n}.mp4").write_bytes(b"x")
    (fixture_kit / "CONFIG.local.BAT").write_bytes(
        b"@echo off\r\nSET VIDOPTS_001=--shape 256x192 --direct\r\n"
        b"SET VIDOPTS_003=\r\nSET VIDROUTE_003=quiet\r\n")
    files = {p: p.read_bytes() for p in fixture_kit.rglob("*") if p.suffix.upper() in (".BAT", ".CFG")}
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    want = {"001": ["--shape", "256x192", "--direct"], "002": ["--shape", "16:9"],
            "003": [], "004": []}
    assert {n: build_arg_vector(cfg, n) for n in want} == want
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    for n in ("001", "002", "003", "004"):
        win.select_clip(n)
        assert win.settings_panel.get_settings() == effective_settings(win.cfg, n), n
        assert win.full_argv(n) == want[n], n
        assert _status(win, n) != "edited", n
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")
    win.select_clip("003")
    assert win.revert_button.isEnabled()                 # the marker can be dropped
    win.close()
    assert {p: p.read_bytes() for p in files} == files


def _report(**over):
    r = dict(mode="raw", fps=19.29, frames=10, total_bytes=1000, route="raw",
             route_fallback=True, uncompressed_fps=19.29)
    r.update(over)
    return summarize_report(r)


def test_auto_line_says_which_route_the_encode_took(fixture_kit, qtbot, monkeypatch):
    win = _window(fixture_kit, qtbot)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    argv = win.full_argv("001")
    win._on_full_success("001", None, argv, _report())
    label = win.settings_panel.size_label
    assert label.text() == ("Auto (kit default): this encode came out uncompressed, "
                            "19.29 frames a second")
    win._on_full_success("001", None, argv, _report(
        mode="sparse", sparse_avg_fps=21.43, route="sparse", route_fallback=False))
    assert label.text() == ("Auto (kit default): this encode came out compressed, "
                            "21.4 frames a second on average")
    win.settings_panel._on_apply_values({"dither": "0.3"})   # an edit: the result is old
    assert "came out" not in label.text()


def test_segment_preview_in_auto_says_the_clip_decides(fixture_kit, qtbot, monkeypatch):
    win = _window(fixture_kit, qtbot)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    win.segments["001"] = (0.0, 1.0)
    win._on_preview_success("001", None, win.preview_argv("001"), _report())
    assert win.metrics_bar.status_text() == (
        "segment preview: the whole clip's route is decided on the whole clip")
    win.segments.pop("001")
    win._on_preview_success("001", None, win.preview_argv("001"), _report())
    assert win.metrics_bar.status_text() == ""
    win.settings_panel._on_route_chosen("fullrate")
    win.segments["001"] = (0.0, 1.0)
    win._on_preview_success("001", None, win.preview_argv("001"), _report())
    assert "segment preview" not in win.metrics_bar.status_text()


class _WarnJob(QObject):
    line = Signal(str)
    progress = Signal(dict)
    finished = Signal(int, dict)

    def __init__(self, encoder_argv, ffmpeg, parent=None):
        super().__init__(parent)

    def start(self, input_path, output_path, args):
        Path(output_path).write_bytes(b"FAKEVID")
        self.line.emit("  warning: first clip warned")
        QTimer.singleShot(0, lambda: self.finished.emit(0, {}))

    def cancel(self):
        pass


def test_batch_config_error_keeps_notes_and_buttons(fixture_kit, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _WarnJob)
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = ["fake-encoder"]
    win.stamp = "sp3"
    real = win._argv_for_settings

    def second_fails(settings):
        if settings.get("boom"):
            raise ValueError("VIDASPECT 'wide' not understood")
        return real(settings)
    monkeypatch.setattr(win, "_argv_for_settings", second_fails)
    first, second = win.clips
    win._all_notes = []
    win._all_cancelled = False
    win._all_queue = [(first, effective_settings(win.cfg, first.num3)),
                      (second, dict(effective_settings(win.cfg, second.num3), boom=True))]
    win._advance_all_queue()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=5000)
    box = win.metrics_bar._failure_box
    assert not box.isHidden() and "001: warning: first clip warned" in box.toPlainText()
    assert win.encode_button.isEnabled() and win.encode_all_button.isEnabled()
