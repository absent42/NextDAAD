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
    assert vidtune.__version__ == "0.13"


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


def test_auto_ignores_a_leftover_vidroute_line(fixture_kit, qtbot):
    with open(fixture_kit / "CONFIG.BAT", "a", newline="") as f:
        f.write("SET VIDROUTE=uncompressed\r\n")
    win = _window(fixture_kit, qtbot)
    assert win.settings_panel.size_label.text() == presets.auto_text()
    assert win.full_argv("001") == []


def test_accept_in_auto_leaves_the_build_vector(fixture_kit, qtbot):
    win = _fresh(fixture_kit, qtbot)
    before = build_arg_vector(win.cfg, "001")
    win.select_clip("001")
    win.full_ok["001"] = win.full_argv("001")
    (win.scratch_dir / "full_001.vid").write_bytes(b"FAKEVID")
    win.on_accept()
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    assert build_arg_vector(cfg, "001") == before
    assert "001" not in cfg.per_clip and cfg.auto_accepted == {"001": "accepted"}   # the Auto marker
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")


def test_picking_full_rate_is_that_preset(fixture_kit, qtbot):
    win = _fresh(fixture_kit, qtbot)
    win.select_clip("001")
    win.settings_panel._on_route_chosen("fullrate")
    s = win.settings_panel.get_settings()
    assert s["direct"] is True and s["shape"] == "256x192"
    assert win.settings_panel.size_label.text() == (
        "uncompressed, stereo: 1.27 MB a second; every video plays tear-free through a third "
        "screen (80K more memory while it plays)")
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
        b"SET VIDOPTS_003=\r\nSET VIDAUTO_003=accepted\r\n")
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


def test_beta_route_marker_opens_as_accepted_auto_and_is_replaced(fixture_kit, qtbot):
    local = fixture_kit / "CONFIG.local.BAT"
    local.write_bytes(b"@echo off\r\nSET VIDROUTE_001=quiet\r\n")
    win = _fresh(fixture_kit, qtbot)
    win.select_clip("001")
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")
    assert win.full_argv("001") == [] and _status(win, "001") != "edited"
    assert win.revert_button.isEnabled()                 # as a VIDAUTO_001 marker
    win.full_ok["001"] = win.full_argv("001")
    (win.scratch_dir / "full_001.vid").write_bytes(b"FAKEVID")
    win.on_accept()
    text = local.read_bytes()
    assert b"VIDROUTE_001" not in text and b"SET VIDAUTO_001=accepted" in text
    win.on_revert()
    assert b"VIDAUTO_001" not in local.read_bytes()
    assert parse_config(fixture_kit / "CONFIG.BAT").auto_accepted == {}


def _report(**over):
    r = dict(mode="allfull", fps=18.92, frames=10, total_bytes=1000, route="allfull",
             route_fallback=True, uncompressed_fps=18.92, route_reason="rate")
    r.update(over)
    return summarize_report(r)


def test_auto_line_says_which_route_the_encode_took(fixture_kit, qtbot, monkeypatch):
    win = _window(fixture_kit, qtbot)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    argv = win.full_argv("001")
    win._on_full_success("001", None, argv, _report())
    label = win.settings_panel.size_label
    assert label.text() == ("Auto (kit default): this encode came out uncompressed, "
                            "18.92 frames a second")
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


def test_batch_config_error_keeps_notes_and_the_guarded_state(fixture_kit, qtbot, monkeypatch):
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
    # a bad config leaves the buttons as _guarded puts them, the banner up
    assert not win.encode_button.isEnabled() and not win._banner.isHidden()


def test_auto_menu_entry_returns_a_preset_clip_to_auto(fixture_kit, qtbot):
    from PySide6.QtWidgets import QLabel, QMenu
    from vidtune.presetrow import RouteMenuButton
    (fixture_kit / "CONFIG.local.BAT").write_bytes(
        b"@echo off\r\nSET VIDOPTS_001=--shape 256x192 --direct\r\n")
    win = _fresh(fixture_kit, qtbot)
    win.select_clip("001")
    assert win.settings_panel.get_settings()["direct"] is True
    menu = QMenu()
    button = RouteMenuButton(win.settings_panel._route_context)
    qtbot.addWidget(button)
    button._fill(menu, *win.settings_panel._route_context())
    first = menu.actions()[0].defaultWidget()
    assert first.findChildren(QLabel)[0].text() == "Auto (kit default)"
    assert len(menu.actions()) == 1 + len(presets.all_routes())
    win.settings_panel._on_route_chosen("auto")
    s = win.settings_panel.get_settings()
    assert s == win.kit_base
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")
    assert _status(win, "001") == "edited"
    win.full_ok["001"] = win.full_argv("001")
    (win.scratch_dir / "full_001.vid").write_bytes(b"FAKEVID")
    win.on_accept()
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    assert "001" not in cfg.per_clip and cfg.auto_accepted == {"001": "accepted"}
    assert build_arg_vector(cfg, "001") == []


def test_auto_keeps_the_trim_as_presets_do(fixture_kit, qtbot):
    trim = "--start 00:00:02 --duration 4.5"
    (fixture_kit / "CONFIG.local.BAT").write_bytes(
        f"@echo off\r\nSET VIDOPTS_001={trim} --compressed --dither 0 --prefilter\r\n".encode())
    win = _fresh(fixture_kit, qtbot)
    win.select_clip("001")
    assert presets.apply_route(win.settings_panel.get_settings(), win.kit_base,
                               presets.route_by_key("quiet"))["start"] == "00:00:02"
    win.settings_panel._on_route_chosen("auto")
    s = win.settings_panel.get_settings()
    assert (s["start"], s["duration"]) == ("00:00:02", "4.5")
    assert s["compressed"] is False and s["prefilter"] == win.kit_base["prefilter"]
    assert s["dither"] == win.kit_base["dither"]
    assert win.full_argv("001") == trim.split()
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")
    win.full_ok["001"] = win.full_argv("001")
    (win.scratch_dir / "full_001.vid").write_bytes(b"FAKEVID")
    win.on_accept()
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    assert cfg.per_clip["001"] == trim and "001" not in cfg.auto_accepted   # options saved: no marker
    assert build_arg_vector(cfg, "001") == trim.split() == win.full_argv("001")
    assert (fixture_kit / "VIDEO" / "1.vid.args").read_text().split()[0] == \
        arg_hash("sp3", build_arg_vector(cfg, "001"))


def test_sparse_hold_in_vidopts_decides_auto(fixture_kit, qtbot):
    (fixture_kit / "CONFIG.local.BAT").write_bytes(
        b"@echo off\r\nSET VIDOPTS_002=--shape 16:9 --sparse-hold hidden\r\n")
    win = _fresh(fixture_kit, qtbot)
    win.select_clip("002")                     # --sparse-hold: compressed, explicit
    assert not win.settings_panel.size_label.text().startswith("Auto")
    assert win.full_argv("002") == build_arg_vector(win.cfg, "002")
    assert "--sparse-hold" in win.full_argv("002") and _status(win, "002") != "edited"
    with open(fixture_kit / "CONFIG.BAT", "a", newline="") as f:
        f.write("SET VIDOPTS=--sparse-hold hidden\r\n")
    again = _window(fixture_kit, qtbot)       # kit-wide: every clip explicit
    assert not again.settings_panel.size_label.text().startswith("Auto")


def test_auto_result_names_the_sound_form(fixture_kit, qtbot, monkeypatch, tmp_path):
    from vidbuild import build_raw_vid
    win = _window(fixture_kit, qtbot)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    mono, stereo = tmp_path / "m.vid", tmp_path / "s.vid"
    build_raw_vid(mono, 320, 64, channels=1)
    build_raw_vid(stereo, 320, 64, channels=2)
    argv = win.full_argv("001")
    win._on_full_success("001", mono, argv, _report(fps=20.27))
    assert win.settings_panel.size_label.text() == (
        "Auto (kit default): this encode came out uncompressed, 20.27 frames a second, "
        "mono sound")
    win._on_full_success("001", stereo, argv, _report(fps=18.92))
    assert win.settings_panel.size_label.text().endswith("18.92 frames a second, stereo sound")
