import threading
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QDoubleValidator, QGuiApplication
from PySide6.QtWidgets import QApplication, QSizePolicy, QWidget

import vidtune
from vidtune import mainwindow as vt_mainwindow
from vidtune import theme as vt_theme
from vidtune.mainwindow import MainWindow, PreviewPane, SettingsPanel
from vidtune.encoderun import MetricsSummary
from vidtune.kitmodel import KitConfig, arg_hash, clip_state
from vidtune.previewpane import NEEDS_SOURCE_TOOLTIP, NOT_ENCODED_TOOLTIP, SOURCE_PREVIEW_HINT
from vidtune.settingsmodel import build_arg_vector, effective_settings


def test_window_populates_clip_list(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    texts = [win.clip_list.item(i).text() for i in range(win.clip_list.count())]
    assert len(texts) == 2
    assert texts[0].startswith("001")
    # 001 is open, untouched, on Auto (kit default): browsing is not an edit
    assert "stale" in texts[0]            # no .vid exists yet
    assert "stale" in texts[1]


# -- opening state: Auto (kit default) -------------------------------------

def test_clip_without_settings_opens_on_auto(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    s = win.settings_panel.get_settings()      # 001 opened at start
    assert s == effective_settings(win.cfg, "001") and s["direct"] is False
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")


def test_clip_with_saved_settings_opens_on_them(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("002")
    assert win.settings_panel.get_settings() == effective_settings(win.cfg, "002")
    assert win.settings_panel.size_label.text().startswith("Auto (kit default): ")   # no route saved


def test_open_and_close_without_saving_writes_nothing(fixture_kit, qtbot):
    from vidtune.kitmodel import parse_config
    before = {p.name: p.read_bytes() for p in fixture_kit.rglob("*") if p.is_file()}
    argv_before = build_arg_vector(parse_config(fixture_kit / "CONFIG.BAT"), "001")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("002")
    win.select_clip("001")
    win.close()
    after = {p.name: p.read_bytes() for p in fixture_kit.rglob("*") if p.is_file()}
    assert after == before
    assert "--direct" not in argv_before
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    assert "001" not in cfg.per_clip
    assert build_arg_vector(cfg, "001") == argv_before


def test_revert_from_opening_route_sticks(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.on_revert()
    assert win.settings_panel.get_settings() == effective_settings(win.cfg, "001")
    win.select_clip("002")
    win.select_clip("001")
    assert win.settings_panel.get_settings()["direct"] is False


def test_size_line_uses_source_length(fixture_kit, qtbot, monkeypatch):
    monkeypatch.setattr(MainWindow, "_source_seconds", lambda self, clip: 20.0)
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.settings_panel._on_route_chosen("fullrate")
    assert win.settings_panel.size_label.text() == (
        "uncompressed, stereo: 1.27 MB a second, about 25.3 MB for this 20.0 s clip"
        "; every video plays tear-free through a third screen (80K more memory while it plays)")


def _fresh_kit_window(fixture_kit, qtbot):
    """Window over 001/003/004 without settings and 002 with, every .vid
    fresh, so only an edit can queue a clip."""
    for n in ("003", "004"):
        (fixture_kit / "VIDEO" / f"{n}.mp4").write_bytes(b"x")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.stamp = "pal9k"
    for clip in win.clips:
        clip.vid.write_bytes(b"FAKEVID")
        clip.sidecar.write_text(arg_hash("pal9k", build_arg_vector(win.cfg, clip.num3)))
    win._populate_clip_list()
    return win


def _kit_files(kit):
    return {p.relative_to(kit): p.read_bytes() for p in kit.rglob("*")
            if p.is_file() and p.suffix.lower() in (".bat", ".cfg")}


def test_browsing_auto_is_not_an_edit(fixture_kit, qtbot):
    win = _fresh_kit_window(fixture_kit, qtbot)
    before = _kit_files(fixture_kit)
    for n in ("001", "003", "004"):
        win.select_clip(n)
        assert win.settings_panel.get_settings() == effective_settings(win.cfg, n)
    win.select_clip("003")
    win.settings_panel._on_apply_values({"dither": "0.2"})
    win.select_clip("002")

    assert [c.num3 for c, _ in win._stale_clips()] == ["003"]
    assert _rail_status(win, "001") == "default"
    assert _rail_status(win, "004") == "default"
    assert _rail_status(win, "003") == "edited"
    assert _kit_files(fixture_kit) == before


def test_picking_full_rate_is_a_choice(fixture_kit, qtbot):
    win = _fresh_kit_window(fixture_kit, qtbot)
    win.select_clip("001")
    win.settings_panel._on_route_chosen("fullrate")
    assert _rail_status(win, "001") == "edited"
    assert [c.num3 for c, _ in win._stale_clips()] == ["001"]


def _accept_current(win):
    num3 = win._current_clip
    win.full_ok[num3] = win.full_argv(num3)
    (win.scratch_dir / f"full_{num3}.vid").write_bytes(b"FAKEVID")
    win.on_accept()


def test_accepting_untouched_auto_saves_only_the_marker(fixture_kit, qtbot):
    win = _fresh_kit_window(fixture_kit, qtbot)
    no_settings = build_arg_vector(win.cfg, "001")
    win.select_clip("001")
    _accept_current(win)
    assert "001" not in win.cfg.per_clip
    assert win.cfg.auto_accepted == {"001": "accepted"}
    assert build_arg_vector(win.cfg, "001") == no_settings


def test_accepted_quiet_scene_saves_compressed(fixture_kit, qtbot):
    from vidtune.kitmodel import parse_config
    win = _fresh_kit_window(fixture_kit, qtbot)
    no_settings = build_arg_vector(win.cfg, "001")
    win.select_clip("001")
    win.settings_panel._on_route_chosen("quiet")
    assert _rail_status(win, "001") == "edited"
    _accept_current(win)

    local = (fixture_kit / "CONFIG.local.BAT").read_bytes()
    assert b"SET VIDOPTS_001=--compressed\r\n" in local
    assert b"VIDAUTO" not in local                  # the route is in the options
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    assert cfg.auto_accepted == {} and cfg.per_clip["001"] == "--compressed"
    assert build_arg_vector(cfg, "001") == no_settings + ["--compressed"]

    again = MainWindow(fixture_kit)
    qtbot.addWidget(again)
    again.stamp = "pal9k"
    again._populate_clip_list()
    again.select_clip("001")
    got = again.settings_panel.get_settings()
    assert got == effective_settings(cfg, "001")
    assert got["direct"] is False and got["compressed"] is True
    assert _rail_status(again, "001") == "tuned"
    assert again._stale_clips() == []
    assert not again.revert_button.isEnabled()        # nothing unsaved, no marker


def test_accepted_kit_defaults_are_remembered_and_build_as_no_settings(
        fixture_kit, qtbot):
    # Quiet scene with compressed unticked leaves no options: the marker records the choice
    from vidtune.kitmodel import parse_config
    win = _fresh_kit_window(fixture_kit, qtbot)
    no_settings = build_arg_vector(win.cfg, "001")
    win.select_clip("001")
    win.settings_panel._on_route_chosen("quiet")
    win.settings_panel._rows["compressed"]["widget"].setChecked(False)
    assert _rail_status(win, "001") == "edited"      # choice not yet saved
    _accept_current(win)

    local = (fixture_kit / "CONFIG.local.BAT").read_bytes()
    assert b"SET VIDAUTO_001=accepted\r\n" in local
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    assert cfg.auto_accepted == {"001": "accepted"} and "001" not in cfg.per_clip
    assert build_arg_vector(cfg, "001") == no_settings

    again = MainWindow(fixture_kit)
    qtbot.addWidget(again)
    again.stamp = "pal9k"
    again._populate_clip_list()
    again.select_clip("001")
    assert again.settings_panel.get_settings() == effective_settings(cfg, "001")
    assert again.settings_panel.get_settings()["direct"] is False
    assert _rail_status(again, "001") == "default"
    assert again._stale_clips() == []

    assert again.revert_button.isEnabled()
    again.on_revert()
    assert b"VIDAUTO" not in (fixture_kit / "CONFIG.local.BAT").read_bytes()
    assert "001" not in again.cfg.auto_accepted
    assert build_arg_vector(again.cfg, "001") == no_settings


def test_encode_all_saves_a_chosen_quiet_scene_as_compressed(fixture_kit, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _RecordingEncodeJob)
    _RecordingEncodeJob.runs = []
    win = _fresh_kit_window(fixture_kit, qtbot)
    win.encoder_argv = ["fake-encoder"]
    win.select_clip("001")
    win.settings_panel._on_route_chosen("quiet")
    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=5000)
    assert [name for name, _ in _RecordingEncodeJob.runs] == [win.clips[0].vid.name]
    assert "--compressed" in _RecordingEncodeJob.runs[0][1]
    assert win.cfg.per_clip["001"] == "--compressed" and win.cfg.auto_accepted == {}
    assert _rail_status(win, "001") == "tuned"


def test_encode_all_remembers_chosen_kit_defaults(fixture_kit, qtbot, monkeypatch):
    # the kit defaults marker is written through Encode All too (_quiet_unsaved)
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _RecordingEncodeJob)
    _RecordingEncodeJob.runs = []
    win = _fresh_kit_window(fixture_kit, qtbot)
    no_settings = build_arg_vector(win.cfg, "001")
    win.encoder_argv = ["fake-encoder"]
    win.select_clip("001")
    win.settings_panel._on_route_chosen("quiet")
    win.settings_panel._rows["compressed"]["widget"].setChecked(False)
    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=5000)
    assert [name for name, _ in _RecordingEncodeJob.runs] == [win.clips[0].vid.name]
    assert _RecordingEncodeJob.runs[0][1] == no_settings
    assert win.cfg.auto_accepted == {"001": "accepted"} and "001" not in win.cfg.per_clip
    assert _rail_status(win, "001") == "default"


def test_success_warnings_not_shown_as_failure(fixture_kit, qtbot, monkeypatch):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    monkeypatch.setattr(win, "_on_preview_success", lambda *a: None)
    box = win.metrics_bar._failure_box

    def finish(code):
        win._job_kind, win._job_num3, win._job_output, win._job_argv = "preview", "001", None, []
        win._job_lines = ["  warning: stereo sound at a scene cut", "OK"]
        win._on_job_finished(code, {})

    finish(0)
    assert not box.isHidden() and "warning:" in box.toPlainText()
    assert vt_theme.rgba(vt_theme.FAULT, 0.5) not in box.styleSheet()
    finish(3)
    assert vt_theme.rgba(vt_theme.FAULT, 0.5) in box.styleSheet()


def test_source_seconds_from_banner():
    from vidtune.preview import source_seconds_from_banner
    assert source_seconds_from_banner(
        "  Duration: 00:01:02.50, start: 0.000000, bitrate: 1 kb/s") == 62.5
    assert source_seconds_from_banner("no banner") is None


def test_window_title_version_and_icon(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    assert win.windowTitle() == f"vidtune {vidtune.__version__}"
    assert not win.windowIcon().isNull()
    assert {s.width() for s in win.windowIcon().availableSizes()} >= {16, 32, 256}


def test_settings_panel_roundtrip(fixture_kit, qtbot):
    cfg = KitConfig()
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())
    assert panel.get_settings()["dither"] == "0.5"


def test_clip_switch_preserves_session_edits(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    s = win.settings_panel.get_settings()
    s["dither"] = "0.2"
    win.settings_panel.set_settings(s, win.kit_base)
    win.select_clip("002")
    win.select_clip("001")
    assert win.settings_panel.get_settings()["dither"] == "0.2"


def test_advanced_group_collapses(fixture_kit, qtbot):
    cfg = KitConfig()
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())

    assert panel._advanced_content.isVisibleTo(panel) is False

    panel._advanced_group.setChecked(True)
    assert panel._advanced_content.isVisibleTo(panel) is True

    panel._advanced_group.setChecked(False)
    assert panel._advanced_content.isVisibleTo(panel) is False


def test_float_validator_uses_c_locale(fixture_kit, qtbot):
    cfg = KitConfig()
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())

    validator = panel._rows["dither"]["widget"].validator()
    assert validator.validate("0.5", 3)[0] == QDoubleValidator.Acceptable
    assert validator.locale().decimalPoint() == "."


def _frames(n, h=8, w=8):
    # (i * 10) % 256, not i * 10: numpy 2.x raises OverflowError building
    # a uint8 array from a Python int fill value outside 0..255, and the
    # segment-marker test below needs n=50 (i * 10 reaches 490 unmodded).
    return [np.full((h, w, 3), (i * 10) % 256, np.uint8) for i in range(n)]


def test_preview_modes_and_transport(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(5), source=_frames(5), fps=25,
                    column_major=False)
    assert pane.frame_index == 0
    pane.step(+1)
    assert pane.frame_index == 1
    pane.set_mode("Flicker")
    shown_before = pane.showing_source
    pane.toggle_flicker()
    assert pane.showing_source != shown_before
    pane.set_mode("Heatmap")          # both sides present: allowed
    assert pane.mode == "Heatmap"


def test_preview_segment_markers(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(50), source=None, fps=25,
                    column_major=False)
    pane.seek(10); pane.set_in()
    pane.seek(30); pane.set_out()
    assert pane.segment_times(25.0) == (0.4, 0.8)   # (start_s, duration_s)


def test_heatmap_disabled_without_source(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(3), source=None, fps=25,
                    column_major=False)
    pane.set_mode("Heatmap")
    assert pane.mode == "Encoded"     # refused, falls back


def test_load_generation_guard_ignores_stale_decode(qtbot):
    # Simulates a second load() starting before a first decode lands:
    # _load_gen has moved on by the time the stale worker's result
    # arrives, so _on_decode_done/_on_decode_failed must drop it
    # instead of clobbering the current frames.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(2), source=None, fps=25,
                    column_major=False)
    stale_gen = pane._load_gen  # snapshot before a newer load() starts
    pane._load_gen += 1         # a newer load() has since begun

    pane._on_decode_done({"fps_x10": 250, "column_major": False},
                         _frames(9), stale_gen)
    assert pane.encoded is not None and len(pane.encoded) == 2

    pane._on_decode_failed("boom", stale_gen)
    assert pane._error_label.text() == ""
    assert pane._error_label.isVisibleTo(pane) is False


def test_heatmap_handles_length_mismatch(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(5), source=_frames(3), fps=25,
                    column_major=False)
    pane.set_mode("Heatmap")
    pane.seek(4)                      # beyond the 3-frame source
    assert pane.mode == "Heatmap"
    assert not pane._image_label.pixmap().isNull()


class _ThreadRecordingPane(PreviewPane):
    """Test-only subclass recording which thread _on_decode_done runs
    on. worker.done must connect to a bound method (not a lambda) so
    Qt auto-promotes the connection to Queued and the slot runs on the
    GUI thread even though the signal is emitted from the decode
    thread."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.decode_done_idents = []
        self.decode_done_on_gui_thread = []

    def _on_decode_done(self, hdr, frames, gen):
        self.decode_done_idents.append(threading.get_ident())
        self.decode_done_on_gui_thread.append(
            QThread.currentThread() is QApplication.instance().thread())
        super()._on_decode_done(hdr, frames, gen)


def test_load_decode_callback_runs_on_gui_thread(qtbot, tmp_path):
    from vidbuild import build_solid_vid   # helper, task 7

    vid = tmp_path / "t.vid"
    build_solid_vid(vid, width=256, height=1, colours=[5, 9])

    pane = _ThreadRecordingPane()
    qtbot.addWidget(pane)
    gui_ident = threading.get_ident()

    pane.load(vid, source_frames=None, column_major=False)
    qtbot.waitUntil(lambda: pane.encoded is not None, timeout=5000)

    assert pane.decode_done_idents == [gui_ident]
    assert pane.decode_done_on_gui_thread == [True]


def test_preview_argv_pins_budget_and_segment(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.pinned_budgets["001"] = 0.72
    win.preview.set_frames(encoded=_frames(50), source=None, fps=25,
                           column_major=False)
    win.preview.seek(10); win.preview.set_in()
    win.preview.seek(35); win.preview.set_out()
    argv = win.preview_argv("001")
    assert "--stream-budget" in argv and "0.72" in argv
    assert "--start" in argv and "0.4" in argv
    assert "--duration" in argv and "1.0" in argv


def test_full_argv_never_pins(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.pinned_budgets["001"] = 0.72
    assert "--stream-budget" not in win.full_argv("001")


def test_accept_requires_full_encode(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    assert not win.accept_button.isEnabled()


def test_preview_success_labels_provisional_budget_until_full_encode(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")

    summary = MetricsSummary(stream_budget=0.5, auto_budget=True)
    win._on_preview_success("001", None, [], summary)
    assert win.metrics_bar.status_text() == "budget provisional (derived on segment)"

    # Switching clips must not carry clip 001's provisional label onto
    # clip 002 - nothing has run a job for 002 yet.
    win.select_clip("002")
    assert win.metrics_bar.status_text() == ""

    win.select_clip("001")
    win._on_preview_success("001", None, [], summary)
    win._on_full_success("001", None, [], summary)
    assert win.metrics_bar.status_text() == ""


# -- Finding 1: segment markers self-destruct / leak across clips ---------

def test_segment_persists_across_preview_argv_calls(fixture_kit, qtbot):
    """previewpane.set_frames wipes the pane's live seg_in/seg_out at
    the end of every load() - including the preview load a Preview
    Segment click itself triggers. Without the self.segments store, a
    second preview_argv() call (as a re-click of Preview Segment would
    make) sees no live markers and silently falls back to a full-clip
    encode."""
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.preview.set_frames(encoded=_frames(50), source=None, fps=25,
                           column_major=False)
    win.preview.seek(10); win.preview.set_in()
    win.preview.seek(35); win.preview.set_out()

    argv1 = win.preview_argv("001")
    assert "--start" in argv1 and "0.4" in argv1
    assert "--duration" in argv1 and "1.0" in argv1

    # Simulate what a real Preview Segment success does: the pane
    # reloads and its own markers are gone.
    win.preview.set_frames(encoded=_frames(50), source=None, fps=25,
                           column_major=False)
    assert win.preview.seg_in is None and win.preview.seg_out is None

    argv2 = win.preview_argv("001")
    assert "--start" in argv2 and "0.4" in argv2
    assert "--duration" in argv2 and "1.0" in argv2


def test_select_clip_clears_pane_markers_and_does_not_leak_segment(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.preview.set_frames(encoded=_frames(50), source=None, fps=25,
                           column_major=False)
    win.preview.seek(10); win.preview.set_in()
    win.preview.seek(35); win.preview.set_out()

    win.select_clip("002")
    assert win.preview.seg_in is None and win.preview.seg_out is None
    # clip 002 has never had a segment marked - it must not inherit
    # clip 001's stored segment either.
    assert "--start" not in win.preview_argv("002")

    # Re-marking clip 001's segment overwrites the stored one.
    win.select_clip("001")
    win.preview.set_frames(encoded=_frames(50), source=None, fps=25,
                           column_major=False)
    win.preview.seek(5); win.preview.set_in()
    win.preview.seek(15); win.preview.set_out()
    argv3 = win.preview_argv("001")
    assert "--start" in argv3 and "0.2" in argv3
    assert "--duration" in argv3 and "0.4" in argv3


# -- Finding 2: select_clip never loads the preview / clears+tags metrics --

def test_select_clip_shows_hint_when_no_fresh_preview(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    assert win.preview.encoded is None
    assert win.preview._hint_label.isVisibleTo(win.preview) is True


def test_select_clip_loads_fresh_vid_preview(fixture_kit, qtbot):
    from vidbuild import build_solid_vid   # helper, task 7

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)

    clip = win._clip_by_num3("001")
    build_solid_vid(clip.vid, width=320, height=256, colours=[3])
    win.stamp = "pal9k"
    clip.sidecar.write_text(arg_hash("pal9k", build_arg_vector(win.cfg, "001")))

    win.select_clip("001")
    qtbot.waitUntil(lambda: win.preview.encoded is not None, timeout=5000)
    assert len(win.preview.encoded) == 1
    assert win.preview._hint_label.isVisibleTo(win.preview) is False


def test_select_clip_clears_and_tags_metrics(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")

    summary = MetricsSummary(psnr_mean=30.0, bound_fraction=0.4,
                             util=0.8, wire_bytes=1234)
    win.metrics_bar.update_from(summary, False, "001")
    assert win.metrics_bar.clip_tag() == "clip 001"
    # Each reading is now a caption plus a figure, so the value labels
    # carry the figure alone and the name of the reading lives on the
    # meter's caption.
    assert win.metrics_bar._psnr_label.text() == "30.00 dB"
    assert win.metrics_bar._psnr_meter.caption.text() == "psnr"
    assert win.metrics_bar._wire_label.text() == "1,234 B"

    # A job finishing after a mid-job clip switch must not be mistaken
    # for the newly-selected clip's numbers: switching clears the
    # figures and re-tags immediately.
    win.select_clip("002")
    assert win.metrics_bar.clip_tag() == "clip 002"
    assert win.metrics_bar._psnr_label.text() == "-"
    assert win.metrics_bar._bound_label.text() == "-"
    assert win.metrics_bar._util_label.text() == "-"
    assert win.metrics_bar._wire_label.text() == "-"
    # Captions survive the clear - the strip still says what the empty
    # slots are for.
    assert win.metrics_bar._util_meter.caption.text() == "utilisation"


# -- Finding 3: a bad VIDASPECT must not crash the window -----------------

def test_bad_vidaspect_shows_banner_instead_of_crashing(tmp_path, qtbot):
    # A .vid + fresh-looking sidecar + generation stamp is needed so
    # clip_state reaches build_arg_vector (it short-circuits to "stale"
    # without calling it when no .vid exists), which is what makes
    # _populate_clip_list hit the ValueError during MainWindow.__init__.
    (tmp_path / "VIDEO").mkdir()
    (tmp_path / "lib").mkdir()
    (tmp_path / "VIDEO" / "1.mp4").write_bytes(b"x")
    (tmp_path / "VIDEO" / "1.vid").write_bytes(b"x")
    (tmp_path / "VIDEO" / "1.vid.args").write_text("stale-hash")
    (tmp_path / "lib" / "video.ps1").write_text("$encoderGeneration = 'pal9k'\n")
    (tmp_path / "CONFIG.BAT").write_text(
        "@echo off\r\n"
        "SET TOOLSDIR=tools\r\n"
        "SET VIDASPECT=wide\r\n"     # not a preset/WxH/decimal - malformed
        "SET VIDFPS=\r\n"
        "SET VIDOPTS=\r\n",
        newline="")

    win = MainWindow(tmp_path)      # must not raise
    qtbot.addWidget(win)

    assert win._banner.isVisibleTo(win) is True
    assert "VIDASPECT" in win._banner.text()
    assert win.clip_list.count() == 0
    assert win.preview_button.isEnabled() is False
    assert win.encode_button.isEnabled() is False
    assert win.encode_all_button.isEnabled() is False


def test_full_argv_guarded_after_bad_config_edit(fixture_kit, qtbot):
    """A VIDASPECT typo introduced after construction (e.g. CONFIG.BAT
    hand-edited and reloaded) must be caught at every argv-building
    entry point reachable from the UI, not just __init__."""
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")

    win.cfg.vid_aspect = "wide"
    win._update_accept_enabled()    # must not raise
    assert win._banner.isVisibleTo(win) is True
    assert win.accept_button.isEnabled() is False

    win._banner.setVisible(False)
    assert win._guarded(win.preview_argv, "001") is None
    assert win._banner.isVisibleTo(win) is True

    win._banner.setVisible(False)
    assert win._guarded(win.full_argv, "001") is None
    assert win._banner.isVisibleTo(win) is True


# -- Finding 4: HH:MM:SS --start must not silently drop source compare ----

def test_parse_start_duration_accepts_hhmmss(fixture_kit, qtbot):
    start, duration = vt_mainwindow._parse_start_duration(
        ["--shape", "full", "--start", "00:01:30", "--duration", "5"])
    assert start == 90.0
    assert duration == 5.0


def test_extract_matching_source_failure_logs_to_pane_not_silence(fixture_kit, qtbot, monkeypatch):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")

    # Pretend ffmpeg is available so _extract_matching_source doesn't
    # bail out on the "no ffmpeg" early return before reaching the part
    # under test.
    fake_ffmpeg = fixture_kit / "fake_ffmpeg.exe"
    fake_ffmpeg.write_bytes(b"x")
    win.ffmpeg = fake_ffmpeg

    def boom(*a, **kw):
        raise RuntimeError("ffmpeg probe failed: boom")
    monkeypatch.setattr(vt_mainwindow, "extract_source", boom)

    win._load_preview("001", None, [])
    assert win.preview._error_label.isVisibleTo(win.preview) is True
    assert "boom" in win.preview._error_label.text()


# -- Finding 5: encode-all-stale queue coverage ----------------------------

class _FakeEncodeJob(QObject):
    """Stand-in for encoderun.EncodeJob: synchronously "succeeds",
    writing a fake .vid straight to output_path and deferring its
    finished signal by one event-loop tick (QTimer.singleShot(0, ...))
    so MainWindow's normal async job-completion plumbing (job.finished
    -> _on_job_finished -> _advance_all_queue) runs exactly as it would
    against the real QProcess-backed EncodeJob."""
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


def test_encode_all_stale_runs_serially_and_writes_sidecars(fixture_kit, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _FakeEncodeJob)

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    win.stamp = "pal9k"   # fixture_kit has no lib/video.ps1; a None stamp
                          # makes clip_state always-stale regardless of
                          # sidecar contents, which would make the
                          # post-queue freshness check below meaningless

    clip1, clip2 = win.clips
    assert clip_state(clip1, win.cfg, win.stamp)[1]   # both start stale
    assert clip_state(clip2, win.cfg, win.stamp)[1]

    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: clip2.vid.is_file(), timeout=5000)
    qtbot.waitUntil(lambda: win._job is None, timeout=5000)

    for clip in (clip1, clip2):
        assert clip.vid.read_bytes() == b"FAKEVID"
        want = arg_hash(win.stamp or "", build_arg_vector(win.cfg, clip.num3))
        assert clip.sidecar.read_text().split()[0] == want
        assert not clip_state(clip, win.cfg, win.stamp)[1]   # fresh now


def test_encode_all_stale_cancel_after_current_stops_queue(fixture_kit, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _FakeEncodeJob)

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")

    clip1, clip2 = win.clips

    win.on_encode_all_stale()
    # clip1's job writes its output synchronously inside start(); its
    # finished signal is deferred one event-loop tick, so cancelling
    # here (before any qtbot.wait spins the loop) is guaranteed to land
    # before _advance_all_queue would otherwise start clip2. Batch encodes
    # land in scratch and are copied over clip.vid on success.
    aside = win.scratch_dir / "all"
    assert (aside / clip1.vid.name).is_file()
    assert not (aside / clip2.vid.name).is_file()
    win._on_cancel_requested()

    qtbot.waitUntil(lambda: win._job is None, timeout=5000)
    qtbot.wait(50)   # give a stray second job a chance to prove it wrong

    assert clip1.vid.read_bytes() == b"FAKEVID"
    want = arg_hash(win.stamp or "", build_arg_vector(win.cfg, clip1.num3))
    assert clip1.sidecar.read_text().split()[0] == want
    assert not clip2.vid.is_file()


class _RecordingEncodeJob(_FakeEncodeJob):
    """_FakeEncodeJob that records each job's (output name, argv)."""
    runs = []

    def start(self, input_path, output_path, args):
        _RecordingEncodeJob.runs.append((Path(output_path).name, list(args)))
        super().start(input_path, output_path, args)


def _edit_dither(win, value):
    win.settings_panel._on_apply_values({"dither": value})   # emits changed


def test_encode_all_stale_uses_and_saves_session_edits(fixture_kit, qtbot, monkeypatch):
    # Unaccepted per-clip edits (one parked in session_edits, one live in
    # the panel) must drive the encode AND land in CONFIG.BAT, or the
    # next BUILD.BAT re-encodes the clip at the saved settings.
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _RecordingEncodeJob)
    _RecordingEncodeJob.runs = []

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    win.stamp = "pal9k"

    win.select_clip("001")
    _edit_dither(win, "0.2")
    win.select_clip("002")
    _edit_dither(win, "0.3")

    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: len(_RecordingEncodeJob.runs) == 2, timeout=5000)
    qtbot.waitUntil(lambda: win._job is None, timeout=5000)

    runs = dict(_RecordingEncodeJob.runs)
    a1, a2 = (runs[c.vid.name] for c in win.clips)
    assert a1[a1.index("--dither") + 1] == "0.2"
    assert a2[a2.index("--dither") + 1] == "0.3"
    assert "--shape" in a2                        # saved per-clip opts kept

    assert "--dither 0.2" in win.cfg.per_clip.get("001", "")
    assert "--dither 0.3" in win.cfg.per_clip.get("002", "")
    assert "--shape 16:9" in win.cfg.per_clip.get("002", "")
    for clip in win.clips:
        assert not clip_state(clip, win.cfg, win.stamp)[1]


def test_encode_all_stale_includes_fresh_clip_with_unsaved_edits(fixture_kit, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _RecordingEncodeJob)
    _RecordingEncodeJob.runs = []

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    win.stamp = "pal9k"

    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=5000)
    qtbot.waitUntil(lambda: len(_RecordingEncodeJob.runs) == 2, timeout=5000)
    assert not any(clip_state(c, win.cfg, win.stamp)[1] for c in win.clips)

    _RecordingEncodeJob.runs = []
    win.select_clip("001")
    _edit_dither(win, "0.2")
    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: len(_RecordingEncodeJob.runs) == 1, timeout=5000)
    qtbot.waitUntil(lambda: win._job is None, timeout=5000)
    qtbot.wait(50)

    assert [name for name, _ in _RecordingEncodeJob.runs] == [win.clips[0].vid.name]
    assert "--dither 0.2" in win.cfg.per_clip.get("001", "")
    assert not clip_state(win.clips[0], win.cfg, win.stamp)[1]


def _rail_status(win, num3):
    for i in range(win.clip_list.count()):
        item = win.clip_list.item(i)
        if item.data(Qt.UserRole) == num3:
            return item.data(vt_mainwindow._ClipDelegate.STATUS_ROLE)
    return None


def test_rail_marks_unsaved_edits_and_clears_after_encode_all(fixture_kit, qtbot, monkeypatch):
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _RecordingEncodeJob)
    _RecordingEncodeJob.runs = []

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = Path("fake-ffmpeg.exe")
    win.stamp = "pal9k"
    win.on_revert()                       # Auto, to saved
    win._populate_clip_list()
    assert _rail_status(win, "001") == "stale"

    win.select_clip("001")
    win.settings_panel._on_apply_values({"dither": "0.2"})   # emits changed
    assert _rail_status(win, "001") == "edited"
    assert _rail_status(win, "002") == "stale"

    win.settings_panel._on_apply_values({"dither": "0.5"})   # back to saved
    assert _rail_status(win, "001") == "stale"

    win.settings_panel._on_apply_values({"dither": "0.2"})
    win.select_clip("002")                                    # parked edit
    win._populate_clip_list()
    assert _rail_status(win, "001") == "edited"

    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: len(_RecordingEncodeJob.runs) == 2, timeout=5000)
    qtbot.waitUntil(lambda: win._job is None, timeout=5000)
    assert _rail_status(win, "001") == "tuned"
    assert _rail_status(win, "002") == "tuned"


def test_revert_restores_saved_settings(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = ["fake-encoder"]
    win.stamp = "pal9k"
    cfg_before = (fixture_kit / "CONFIG.BAT").read_bytes()

    win.select_clip("002")
    saved = win.settings_panel.get_settings()
    assert win.revert_button.isEnabled() is False

    win.settings_panel._on_apply_values({"dither": "0.2", "shape": "full"})
    assert win.revert_button.isEnabled() is True
    assert _rail_status(win, "002") == "edited"

    # parked edits revert too, once the clip is reopened
    win.select_clip("001")
    win.select_clip("002")
    assert win.settings_panel.get_settings()["dither"] == "0.2"

    win.revert_button.click()
    assert win.settings_panel.get_settings() == saved
    assert win.settings_panel.get_settings()["shape"] == "16:9"
    assert "002" not in win.session_edits
    assert _rail_status(win, "002") == "stale"
    assert win.revert_button.isEnabled() is False
    assert (fixture_kit / "CONFIG.BAT").read_bytes() == cfg_before

    win.select_clip("001")
    win.select_clip("002")
    assert win.settings_panel.get_settings() == saved


# -- Preview pane mode/focus/segment behaviour ------------------------------

def test_flicker_and_heatmap_disabled_without_source(qtbot):
    # Flicker and Heatmap must start disabled with an explanatory
    # tooltip until a source is available (never fall back silently).
    pane = PreviewPane()
    qtbot.addWidget(pane)
    assert pane._mode_buttons["Flicker"].isEnabled() is False
    assert pane._mode_buttons["Heatmap"].isEnabled() is False
    assert pane._mode_buttons["Flicker"].toolTip() == NEEDS_SOURCE_TOOLTIP
    assert pane._mode_buttons["Heatmap"].toolTip() == NEEDS_SOURCE_TOOLTIP

    # Encoded-only: Flicker still needs a source, Heatmap needs both.
    pane.set_frames(encoded=_frames(3), source=None, fps=25, column_major=False)
    assert pane._mode_buttons["Flicker"].isEnabled() is False
    assert pane._mode_buttons["Heatmap"].isEnabled() is False

    # Source arrives (a Preview Segment / Encode completed): both usable.
    pane.set_frames(encoded=_frames(3), source=_frames(3), fps=25, column_major=False)
    assert pane._mode_buttons["Flicker"].isEnabled() is True
    assert pane._mode_buttons["Heatmap"].isEnabled() is True


def test_flicker_disabled_source_only_heatmap_needs_both(qtbot):
    # Source-only frames (nothing encoded yet) must disable all three
    # mode buttons, with the not-encoded tooltip on each.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=None, source=_frames(3), fps=25, column_major=False)
    assert pane._mode_buttons["Encoded"].isEnabled() is False
    assert pane._mode_buttons["Flicker"].isEnabled() is False
    assert pane._mode_buttons["Heatmap"].isEnabled() is False
    for name in ("Encoded", "Flicker", "Heatmap"):
        assert pane._mode_buttons[name].toolTip() == NOT_ENCODED_TOOLTIP


def test_all_pane_buttons_have_no_focus_policy(qtbot):
    # Every clickable control must have NoFocus so a click never steals
    # keyboard focus from the pane's own Space handling.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    buttons = list(pane._mode_buttons.values()) + [
        pane._play_btn, pane._stop_btn, pane._step_back_btn, pane._step_fwd_btn,
        pane._loop_checkbox, pane._set_in_btn, pane._set_out_btn, pane._clear_btn,
        pane._scrub_slider, pane._view, pane._view.horizontalScrollBar(),
        pane._view.verticalScrollBar(),
    ] + list(pane._zoom_buttons.values())
    assert buttons  # sanity: the loop below must not be vacuous
    for btn in buttons:
        assert btn.focusPolicy() == Qt.NoFocus


def test_space_reaches_pane_flicker_toggle_after_button_click(qtbot):
    # Clicking a transport button must not steal keyboard focus from the
    # pane, so Space still reaches keyPressEvent and toggles Flicker.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(5), source=_frames(5), fps=25, column_major=False)
    pane.set_mode("Flicker")
    pane.show()
    pane._stop_btn.click()
    pane.setFocus()
    shown_before = pane.showing_source
    qtbot.keyClick(pane, Qt.Key_Space)
    assert pane.showing_source != shown_before


def test_click_image_does_not_toggle_flicker(qtbot):
    # A click on the picture starts a pan; only Space toggles Flicker.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(5), source=_frames(5), fps=25, column_major=False)
    pane.set_mode("Flicker")
    pane.show()
    shown_before = pane.showing_source
    qtbot.mouseClick(pane._view.viewport(), Qt.LeftButton)
    assert pane.showing_source == shown_before


def test_segment_readout_lifecycle(qtbot):
    # The segment readout label must track set_in/set_out/clear.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(50), source=None, fps=25, column_major=False)
    assert pane._segment_label.text() == "segment: -"

    pane.seek(10); pane.set_in()
    assert pane._segment_label.text() == "in: f10 (0.40s)  out: -"

    pane.seek(35); pane.set_out()
    assert pane._segment_label.text() == "segment: 0.40s - 1.40s (f10-f35)"

    pane.clear()
    assert pane._segment_label.text() == "segment: -"


def test_segment_readout_reset_by_set_frames(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(50), source=None, fps=25, column_major=False)
    pane.seek(10); pane.set_in()
    assert pane._segment_label.text() != "segment: -"

    pane.set_frames(encoded=_frames(50), source=None, fps=25, column_major=False)
    assert pane._segment_label.text() == "segment: -"


def test_clear_button_pops_stored_segment(fixture_kit, qtbot):
    # A user-initiated Clear must forget the clip's stored segment in
    # MainWindow.segments, or it silently re-applies next time.
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.segments["001"] = (0.4, 1.0)   # simulate a captured Preview Segment

    win.preview._clear_btn.click()     # the real user-facing Clear path

    assert "001" not in win.segments
    assert win.preview.seg_in is None and win.preview.seg_out is None


def test_select_clip_programmatic_clear_does_not_pop_segment(fixture_kit, qtbot):
    # select_clip's own self.preview.clear() call (resetting the pane's
    # live markers on a clip switch) must NOT pop the just-marked clip's
    # stored segment - only a user-initiated Clear does that.
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    win.segments["001"] = (0.4, 1.0)

    win.select_clip("002")

    assert win.segments.get("001") == (0.4, 1.0)


def test_clear_to_empty_bumps_load_generation(qtbot, tmp_path):
    # clear_to_empty()/set_frames() must bump _load_gen so a stale
    # in-flight decode cannot paint over the empty-pane hint.
    from vidbuild import build_solid_vid   # helper, task 7

    vid = tmp_path / "t.vid"
    build_solid_vid(vid, width=256, height=1, colours=[5, 9])

    pane = PreviewPane()
    qtbot.addWidget(pane)

    pane.load(vid, source_frames=None, column_major=False)   # start a load
    stale_gen = pane._load_gen

    pane.clear_to_empty(hint="switched to a preview-less clip")
    assert pane._load_gen != stale_gen

    # The now-stale decode "arrives late" - must be dropped, not applied
    # over the hint.
    pane._on_decode_done({"fps_x10": 250, "column_major": False},
                         _frames(9), stale_gen)
    assert pane.encoded is None
    assert pane._hint_label.text() == "switched to a preview-less clip"
    assert pane._hint_label.isVisibleTo(pane) is True


def test_set_frames_direct_injection_bumps_load_generation(qtbot, tmp_path):
    from vidbuild import build_solid_vid   # helper, task 7

    vid = tmp_path / "t.vid"
    build_solid_vid(vid, width=256, height=1, colours=[5, 9])

    pane = PreviewPane()
    qtbot.addWidget(pane)

    pane.load(vid, source_frames=None, column_major=False)
    stale_gen = pane._load_gen

    pane.set_frames(encoded=_frames(2), source=None, fps=25, column_major=False)
    assert pane._load_gen != stale_gen

    pane._on_decode_done({"fps_x10": 250, "column_major": False},
                         _frames(9), stale_gen)
    assert pane.encoded is not None and len(pane.encoded) == 2


# -- 2026-08-01 follow-up: 2x default scale + no-scrollbar launch size ------

def test_preview_pane_defaults_to_2x_scale(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    assert pane.scale == 2
    assert [n for n, b in pane._zoom_buttons.items() if b.isChecked()] == [2]

    # The initial render (once frames arrive) must honour it too.
    pane.set_frames(encoded=_frames(3), source=None, fps=25, column_major=False)
    pixmap = pane._image_label.pixmap()
    assert not pixmap.isNull()
    assert pixmap.width() == 17 and pixmap.height() == 8 * 2     # pixels 16:15 wide


# -- zoom 1x-5x, drag pan, wheel and key zoom -------------------------------

def _shown_pane(qtbot, h=100, w=320):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(3, h, w), source=_frames(3, h, w),
                    fps=25, column_major=False)
    pane.resize(500, 500)
    pane.show()
    qtbot.waitExposed(pane)
    QApplication.processEvents()
    return pane


def test_zoom_buttons_scale_pixmap_one_to_five(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(3), source=None, fps=25, column_major=False)
    assert list(pane._zoom_buttons) == [1, 2, 3, 4, 5]
    widths = {1: 9, 2: 17, 3: 26, 4: 34, 5: 43}          # 8 * n * 16 / 15, rounded
    for n, btn in pane._zoom_buttons.items():
        btn.click()
        assert pane.scale == n
        assert pane._image_label.pixmap().size().toTuple() == (widths[n], 8 * n)
        assert [z for z, b in pane._zoom_buttons.items() if b.isChecked()] == [n]
    pane.set_scale(9)
    assert pane.scale == 5
    pane.set_scale(0)
    assert pane.scale == 1


@pytest.mark.parametrize("w, h, scale, size", [
    (320, 256, 1, (341, 256)),       # 4:3 as the Next shows it
    (320, 256, 2, (683, 512)),
    (256, 192, 2, (546, 384)),       # about 1.42:1
])
def test_picture_drawn_with_next_pixel_shape(qtbot, w, h, scale, size):
    from vidtune.previewpane import display_size
    assert display_size(w, h, scale) == size
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=_frames(2, h, w), source=_frames(2, h, w), fps=25,
                    column_major=False)
    pane.set_scale(scale)
    assert pane._image_label.pixmap().size().toTuple() == size
    # the source frame in Flicker and the heatmap are drawn on the same grid
    pane.set_mode("Flicker")
    pane.toggle_flicker()
    assert pane._image_label.pixmap().size().toTuple() == size
    pane.set_mode("Heatmap")
    assert pane._image_label.pixmap().size().toTuple() == size
    # display only: the frames themselves keep their stored size
    assert pane.encoded[0].shape[:2] == (h, w) and pane.source[0].shape[:2] == (h, w)


def test_zoom_buttons_sit_in_mode_row(qtbot):
    pane = _shown_pane(qtbot)
    mode_y = pane._mode_buttons["Encoded"].y()
    for btn in pane._zoom_buttons.values():
        assert abs(btn.y() - mode_y) <= 2
        assert btn.x() > pane._mode_buttons["Heatmap"].x()


def test_zoom_beyond_view_scrolls_and_keeps_centre(qtbot):
    pane = _shown_pane(qtbot)
    pane.set_scale(1)
    hbar, vbar = pane._view.horizontalScrollBar(), pane._view.verticalScrollBar()
    assert hbar.maximum() == 0 and vbar.maximum() == 0

    pane.set_scale(5)
    assert hbar.maximum() > 0
    centre_x = (hbar.value() + hbar.pageStep() / 2) / (hbar.maximum() + hbar.pageStep())
    assert abs(centre_x - 0.5) < 0.01

    # Off-centre, then zoom in: the same picture point stays at the centre.
    pane.set_scale(4)
    assert hbar.maximum() > 0
    hbar.setValue(hbar.maximum())
    before = (hbar.value() + hbar.pageStep() / 2) / (hbar.maximum() + hbar.pageStep())
    pane.set_scale(5)
    after = (hbar.value() + hbar.pageStep() / 2) / (hbar.maximum() + hbar.pageStep())
    assert abs(after - before) < 0.01


def test_drag_pans_view(qtbot):
    pane = _shown_pane(qtbot)
    pane.set_scale(5)
    hbar, vbar = pane._view.horizontalScrollBar(), pane._view.verticalScrollBar()
    h0, v0 = hbar.value(), vbar.value()
    vp = pane._view.viewport()
    start = vp.rect().center()
    qtbot.mousePress(vp, Qt.LeftButton, pos=start)
    qtbot.mouseMove(vp, start + type(start)(-40, -20))
    qtbot.mouseRelease(vp, Qt.LeftButton, pos=start + type(start)(-40, -20))
    assert hbar.value() == h0 + 40
    assert vbar.value() == min(vbar.maximum(), v0 + 20)


def test_wheel_steps_zoom(qtbot):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent

    pane = _shown_pane(qtbot)
    vp = pane._view.viewport()

    def wheel(dy):
        pos = QPointF(vp.rect().center())
        ev = QWheelEvent(pos, QPointF(vp.mapToGlobal(vp.rect().center())),
                         QPoint(0, 0), QPoint(0, dy), Qt.NoButton, Qt.NoModifier,
                         Qt.NoScrollPhase, False)
        QApplication.sendEvent(vp, ev)

    assert pane.scale == 2
    wheel(120)
    assert pane.scale == 3
    wheel(-240)
    assert pane.scale == 1
    wheel(60)                          # half a notch: no step yet
    assert pane.scale == 1
    wheel(60)
    assert pane.scale == 2


def test_number_keys_set_zoom(qtbot):
    pane = _shown_pane(qtbot)
    pane.setFocus()
    for key, n in ((Qt.Key_4, 4), (Qt.Key_1, 1), (Qt.Key_5, 5)):
        qtbot.keyClick(pane, key)
        assert pane.scale == n
        assert pane._zoom_buttons[n].isChecked()
    qtbot.keyClick(pane, Qt.Key_2, Qt.ControlModifier)
    assert pane.scale == 5


def test_main_window_sizes_wide_enough_for_settings_panel(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)

    expected = win._compute_initial_width()
    screen = QGuiApplication.primaryScreen()
    if screen is not None:
        expected = min(expected, screen.availableGeometry().width())
    # resize() can be off by a handful of px vs. width() depending on
    # window-manager frame accounting; a small tolerance keeps this from
    # being a flaky pixel-exact check.
    assert win.width() >= expected - 4


def test_settings_panel_has_no_horizontal_scrollbar_on_launch(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    # Only show()/waitExposed() - real window-manager interaction, which
    # can be unreliable on a headless/no-window-manager CI box - are
    # allowed to skip this test. The isVisible() assertion below must
    # NEVER sit inside this try: AssertionError is an Exception too, so a
    # genuine scrollbar regression would otherwise be silently swallowed
    # by the same except that's meant only for the headless-flakiness
    # escape hatch.
    try:
        win.show()
        qtbot.waitExposed(win)
    except Exception as exc:
        pytest.skip(f"show()/waitExposed() unreliable in this environment: {exc}")
    QApplication.processEvents()
    assert win.settings_scroll.horizontalScrollBar().isVisible() is False


# -- 2026-08-01 owner iteration: compact mode buttons + two transport rows --

def test_mode_buttons_are_not_expanding(qtbot):
    # Owner feedback: the three mode buttons (Encoded/Flicker/Heatmap)
    # were stretching to fill the row, starving the video preview itself.
    # Maximum (not the QPushButton default) keeps each sized to its own
    # caption + style padding.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    for btn in pane._mode_buttons.values():
        assert btn.sizePolicy().horizontalPolicy() == QSizePolicy.Maximum
        assert btn.sizeHint().width() < 150   # caption + padding, not a stretched fill


def test_transport_controls_split_into_two_compact_rows(qtbot):
    # Row 1 is playback (play/pause, stop, step back/forward, loop); row 2
    # is markers (frame counter, Set In, Set Out, Clear, segment
    # readout). All object names/attributes are unchanged - only the
    # layout containers split - so this checks the resulting geometry
    # rather than any new attribute.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    try:
        pane.show()
        qtbot.waitExposed(pane)
        QApplication.processEvents()
    except Exception as exc:
        pytest.skip(f"show()/waitExposed() unreliable in this environment: {exc}")

    playback_widgets = (pane._play_btn, pane._stop_btn, pane._step_back_btn,
                        pane._step_fwd_btn, pane._loop_checkbox)
    marker_widgets = (pane._frame_label, pane._set_in_btn, pane._set_out_btn,
                      pane._clear_btn, pane._segment_label)
    playback_ys = [w.y() for w in playback_widgets]
    marker_ys = [w.y() for w in marker_widgets]
    # A couple of px of tolerance within a row: QCheckBox is a couple of
    # px shorter than QPushButton, so Qt's row layout can vertically
    # center it 1px off from its row-mates.
    assert max(playback_ys) - min(playback_ys) <= 2    # row 1 is one row
    assert max(marker_ys) - min(marker_ys) <= 2         # row 2 is one row
    assert min(marker_ys) - max(playback_ys) > 5        # and row 2 sits below row 1


def test_preview_pane_minimum_width_shrinks_after_two_row_split(qtbot):
    # The two-row transport layout must keep minimumSizeHint below the
    # single-row floor, so MainWindow's geometry falls back to the
    # smaller 320-wide-at-2x image floor instead. Measured under the
    # theme MainWindow applies: bare native styles floor every button at
    # 75px, which the eight-button mode row does not fit.
    host = QWidget()
    qtbot.addWidget(host)
    host.setStyleSheet(vt_theme.stylesheet())
    pane = PreviewPane(host)
    assert pane.minimumSizeHint().width() < 680   # below PREVIEW_WIDTH's own floor


# -- 2026-08-01 owner iteration: un-encoded source preview + scrubber -------

def test_source_only_set_frames_enables_transport_disables_modes(qtbot):
    # A not-yet-encoded clip loads source-only frames (encoded=None) -
    # stepping/seeking/markers/playback must all still work off
    # _frame_count()'s source fallback, while all three mode buttons
    # disable (nothing encoded to view/compare) with the "not encoded
    # yet" tooltip, and the hint area says so too.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=None, source=_frames(10), fps=25, column_major=False)

    assert pane.encoded is None
    assert len(pane.source) == 10
    for name in ("Encoded", "Flicker", "Heatmap"):
        assert pane._mode_buttons[name].isEnabled() is False
        assert pane._mode_buttons[name].toolTip() == NOT_ENCODED_TOOLTIP
    assert pane._hint_label.text() == SOURCE_PREVIEW_HINT
    assert pane._hint_label.isVisibleTo(pane) is True

    # Stepping/seeking.
    pane.step(+1)
    assert pane.frame_index == 1
    pane.seek(7)
    assert pane.frame_index == 7
    assert not pane._image_label.pixmap().isNull()

    # Segment markers.
    pane.seek(2); pane.set_in()
    pane.seek(6); pane.set_out()
    assert pane.segment_times(25.0) == (0.08, 0.16)

    # Playback.
    pane.play()
    assert pane._playing is True
    pane.pause()
    assert pane._playing is False


def test_scrub_slider_two_way_sync(qtbot):
    pane = PreviewPane()
    qtbot.addWidget(pane)
    assert pane._scrub_slider.focusPolicy() == Qt.NoFocus
    assert pane._scrub_slider.isEnabled() is False   # no frames yet

    pane.set_frames(encoded=_frames(10), source=None, fps=25, column_major=False)
    assert pane._scrub_slider.isEnabled() is True
    assert pane._scrub_slider.minimum() == 0
    assert pane._scrub_slider.maximum() == 9

    # seek() -> slider follows.
    pane.seek(6)
    assert pane._scrub_slider.value() == 6
    pane.step(+1)
    assert pane._scrub_slider.value() == 7

    # slider -> seek() (drag/click - setValue emits valueChanged same as
    # a real user drag would).
    pane._scrub_slider.setValue(2)
    assert pane.frame_index == 2

    # Disables again once frames are cleared.
    pane.clear_to_empty()
    assert pane._scrub_slider.isEnabled() is False


def test_select_clip_loads_source_preview_when_unencoded(fixture_kit, qtbot, monkeypatch):
    # Owner feedback: un-encoded clips must be scrubbable for segment
    # selection - select_clip on a clip with no fresh .vid now loads its
    # SOURCE frames (off the GUI thread) instead of leaving the pane on
    # the empty hint with nothing to act on.
    stub_frames = _frames(5)
    monkeypatch.setattr(vt_mainwindow, "extract_source",
                        lambda *a, **kw: list(stub_frames))

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    fake_ffmpeg = fixture_kit / "fake_ffmpeg.exe"
    fake_ffmpeg.write_bytes(b"x")
    win.ffmpeg = fake_ffmpeg

    win.select_clip("001")   # no .vid exists yet (fixture_kit) -> source-preview path

    qtbot.waitUntil(lambda: win.preview.source is not None, timeout=5000)
    assert win.preview.encoded is None
    assert len(win.preview.source) == 5
    assert win.preview._mode_buttons["Encoded"].isEnabled() is False
    assert SOURCE_PREVIEW_HINT in win.preview._hint_label.text()


def test_select_clip_source_preview_caps_long_duration_and_notes_it(fixture_kit, qtbot, monkeypatch):
    captured = {}

    def fake_extract_source(ffmpeg, mp4, width, height, fps, retime, start, duration):
        captured["start"] = start
        captured["duration"] = duration
        return list(_frames(3))
    monkeypatch.setattr(vt_mainwindow, "extract_source", fake_extract_source)

    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    fake_ffmpeg = fixture_kit / "fake_ffmpeg.exe"
    fake_ffmpeg.write_bytes(b"x")
    win.ffmpeg = fake_ffmpeg

    win.select_clip("001")   # no clip-level duration set -> capped

    qtbot.waitUntil(lambda: win.preview.source is not None, timeout=5000)
    assert captured["duration"] == vt_mainwindow.SOURCE_PREVIEW_CAP_SECONDS
    assert (f"showing first {int(vt_mainwindow.SOURCE_PREVIEW_CAP_SECONDS)}s of source"
            in win.preview._hint_label.text())


def test_load_source_generation_guard_ignores_stale_extract(qtbot):
    # Same guard as test_load_generation_guard_ignores_stale_decode, for
    # the extraction worker.
    pane = PreviewPane()
    qtbot.addWidget(pane)
    pane.set_frames(encoded=None, source=_frames(2), fps=25, column_major=False)
    stale_gen = pane._load_gen   # snapshot before a newer load_source() starts
    pane._load_gen += 1          # a newer load_source() has since begun

    pane._on_extract_done(_frames(9), stale_gen)
    assert pane.source is not None and len(pane.source) == 2

    pane._on_extract_failed("boom", stale_gen)
    assert pane._error_label.text() == ""
    assert pane._error_label.isVisibleTo(pane) is False


# -- prefilter and the colour hold ----------------------------------------

def test_flagstr_widget_round_trip(fixture_kit, qtbot):
    from PySide6.QtWidgets import QCheckBox, QLineEdit

    cfg = KitConfig()
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())

    container = panel._rows["prefilter"]["widget"]
    box = container.findChild(QCheckBox)
    edit = container.findChild(QLineEdit)
    assert box is not None and edit is not None

    # Off by default: unchecked, field disabled, placeholder shows the
    # encoder's own const so "checked and empty" would clearly read as
    # "the conservative default", not "broken".
    assert box.isChecked() is False
    assert edit.isEnabled() is False
    assert edit.placeholderText() == "hqdn3d=2:1.5:3:2.25"
    assert panel.get_settings()["prefilter"] is False

    # Checked + empty -> True (on, encoder's own const default).
    box.setChecked(True)
    assert edit.isEnabled() is True
    assert panel.get_settings()["prefilter"] is True

    # Checked + filled -> the explicit filter string.
    edit.setText("myfilter=1:2:3")
    assert panel.get_settings()["prefilter"] == "myfilter=1:2:3"

    # Unchecked again -> off, regardless of leftover text in the field.
    box.setChecked(False)
    assert edit.isEnabled() is False
    assert panel.get_settings()["prefilter"] is False

    # setter round-trip (set_settings): explicit string.
    s_explicit = dict(s); s_explicit["prefilter"] = "customfilt=9"
    panel.set_settings(s_explicit, s.copy())
    assert box.isChecked() is True
    assert edit.text() == "customfilt=9"
    assert panel.get_settings()["prefilter"] == "customfilt=9"

    # setter round-trip: True (on, default).
    s_default = dict(s); s_default["prefilter"] = True
    panel.set_settings(s_default, s.copy())
    assert box.isChecked() is True
    assert edit.text() == ""
    assert panel.get_settings()["prefilter"] is True


def test_new_knob_tooltips_present(fixture_kit, qtbot):
    cfg = KitConfig()
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())

    assert "denoise" in panel._rows["prefilter"]["label"].toolTip()
    assert "shimmer" in panel._rows["sparse_hold"]["label"].toolTip()


def test_knob_row_labels_are_display_names(fixture_kit, qtbot):
    panel = SettingsPanel()
    qtbot.addWidget(panel)

    for name, row in panel._rows.items():
        assert "_" not in row["label"].text(), name
    assert panel._rows["dither_mode"]["label"].text() == "dither mode"
    assert panel._rows["sparse_hold"]["label"].text() == "colour hold"
    assert panel._rows["fps"]["label"].text() == "fps"


def test_new_knobs_land_in_expected_form_level(fixture_kit, qtbot):
    # prefilter and the colour hold are basic; dither mode is advanced.
    cfg = KitConfig()
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())

    assert panel._rows["prefilter"]["knob"].level == "basic"
    assert panel._rows["sparse_hold"]["knob"].level == "basic"
    assert panel._rows["dither_mode"]["knob"].level == "advanced"
