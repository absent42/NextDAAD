"""The compressed (sparse) route in vidtune: its knobs and its meters."""
from vidtune import theme
from vidtune.encoderun import summarize_report
from vidtune.kitmodel import KitConfig, parse_config
from vidtune.mainwindow import MainWindow, MetricsBar, SettingsPanel
from vidtune.settingsmodel import deviations, effective_settings, split_opts


def _panel(qtbot, **over):
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    s = effective_settings(KitConfig(), "001")
    base = s.copy()
    s.update(over)
    panel.set_settings(s, base)
    return panel


def _shown(panel, name):
    row = panel._rows[name]
    return not row["label"].isHidden() and not row["container"].isHidden()


def test_knobs_shown_on_each_route(qtbot):
    panel = _panel(qtbot)
    for gone in ("tile_slack", "stream_budget", "budget_target", "byte_cap", "kf_cadence"):
        assert gone not in panel._rows
    assert _shown(panel, "direct_sound") and _shown(panel, "sparse_hold")
    assert _shown(panel, "dither")
    panel._rows["direct"]["widget"].setChecked(True)
    assert _shown(panel, "direct_sound") and not _shown(panel, "sparse_hold")
    panel._on_route_chosen("cutscene")
    assert _shown(panel, "direct_sound") and _shown(panel, "sparse_hold")
    assert panel.get_settings()["direct_sound"] == "mono"


def test_compressed_knob_and_its_exclusion_with_direct(qtbot):
    from vidtune.settingsmodel import KNOBS, normalize_args, parse_opts
    knob = next(k for k in KNOBS if k.name == "compressed")
    assert (knob.flag, knob.kind, knob.default, knob.level) == \
        ("--compressed", "flag", False, "advanced")
    cfg = KitConfig()
    s = effective_settings(cfg, "001")
    assert s["compressed"] is False
    assert deviations(dict(s, compressed=True), cfg) == ["--compressed"]
    assert deviations(dict(s, compressed=True, direct=True), cfg) == ["--direct"]
    assert parse_opts(["--compressed"])[0] == {"compressed": True}
    # an explicit compressed route on the 256 screen is not rewritten to --direct
    for tokens in (["--shape", "classic", "--compressed"],
                   ["--shape", "256x192", "--sparse-hold", "previous"]):
        assert normalize_args(tokens) == tokens
    assert normalize_args(["--shape", "classic"]) == ["--shape", "classic", "--direct"]
    held = effective_settings(KitConfig(per_clip={"001": "--shape classic --compressed"}), "001")
    assert held["direct"] is False and held["compressed"] is True
    panel = _panel(qtbot)
    assert "compressed" in panel._rows


def test_hold_knob_labels_tooltip_and_saved_token(qtbot):
    panel = _panel(qtbot)
    row = panel._rows["sparse_hold"]
    combo = row["widget"]
    assert row["label"].text() == "colour hold"
    assert [combo.itemText(i) for i in range(combo.count())] == ["steadier", "previous frame"]
    assert "shimmer" in row["label"].toolTip()
    cfg = KitConfig()
    assert panel.get_settings()["sparse_hold"] == "hidden"
    assert deviations(panel.get_settings(), cfg) == []
    combo.setCurrentText("previous frame")
    assert panel.get_settings()["sparse_hold"] == "previous"
    assert deviations(panel.get_settings(), cfg) == ["--sparse-hold", "previous"]
    panel.set_settings(dict(panel.get_settings(), sparse_hold="hidden"),
                       effective_settings(cfg, "001"))
    assert combo.currentText() == "steadier"


def test_hold_choice_round_trips_through_save(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("002")                      # 16:9, compressed
    win.settings_panel._rows["sparse_hold"]["widget"].setCurrentText("previous frame")
    win.full_ok["002"] = win.full_argv("002")
    (win.scratch_dir / "full_002.vid").write_bytes(b"FAKEVID")
    win.stamp = "sp1"
    win.on_accept()
    line = split_opts(parse_config(fixture_kit / "CONFIG.BAT").per_clip["002"])
    assert line[line.index("--sparse-hold") + 1] == "previous"
    again = MainWindow(fixture_kit)
    qtbot.addWidget(again)
    again.select_clip("002")
    assert again.settings_panel._rows["sparse_hold"]["widget"].currentText() == "previous frame"


def _report(**over):
    r = dict(mode="sparse", frames=164, total_bytes=2_097_152, mean_psnr=31.0,
             sparse_avg_fps=24.06, sparse_on_time=0.9, sparse_left_out=0,
             sparse_sound="stereo", stream_budget=1.0, auto_budget=False)
    r.update(over)
    return r


def _bar(qtbot):
    bar = MetricsBar()
    qtbot.addWidget(bar)
    return bar


def _colour(meter):
    return meter.value.styleSheet()


def test_sparse_meters_text_and_plain_colour(qtbot):
    bar = _bar(qtbot)
    bar.update_from(summarize_report(_report()), False, "001")
    assert bar._fps_meter.value.text() == "24.1 fps average"
    assert bar._ontime_meter.value.text() == "90 in 100 on time"
    assert bar._leftout_meter.value.text() == "0 of 164 left out"
    assert bar._wire_label.text() == "2,097,152 B"
    for meter in (bar._fps_meter, bar._ontime_meter, bar._leftout_meter):
        assert not meter.isHidden() and theme.PHOSPHOR not in _colour(meter)
    for meter in (bar._psnr_meter, bar._bound_meter, bar._util_meter):
        assert meter.isHidden()
    assert bar._goto_burst_btn.isHidden()


def test_sparse_meters_amber_cases(qtbot):
    bar = _bar(qtbot)
    bar.update_from(summarize_report(_report(sparse_on_time=0.37, sparse_left_out=6)),
                    False, "001")
    assert bar._ontime_meter.value.text() == "37 in 100 on time"
    assert bar._leftout_meter.value.text() == "6 of 164 left out"
    assert theme.PHOSPHOR in _colour(bar._ontime_meter)
    assert theme.PHOSPHOR in _colour(bar._leftout_meter)
    bar.update_from(summarize_report(_report(sparse_on_time=0.5, sparse_left_out=1)),
                    False, "001")
    assert theme.PHOSPHOR not in _colour(bar._ontime_meter)   # one half is not under it
    assert theme.PHOSPHOR in _colour(bar._leftout_meter)


def test_uncompressed_meters_unchanged(qtbot):
    bar = _bar(qtbot)
    bar.update_from(summarize_report(_report()), False, "001")
    raw = dict(mode="raw", mean_psnr=30.0, stream_utilization=0.8, total_bytes=1234,
               frames=10, stream_budget=1.0)
    bar.update_from(summarize_report(raw), False, "001")
    assert bar._psnr_label.text() == "30.00 dB" and not bar._psnr_meter.isHidden()
    assert bar._util_label.text() == "0.80" and not bar._util_meter.isHidden()
    for meter in (bar._fps_meter, bar._ontime_meter, bar._leftout_meter):
        assert meter.isHidden()


def test_allfull_shows_the_uncompressed_meters(qtbot):
    # all-full is the uncompressed route: no compressed meters, no utilisation reading
    bar = _bar(qtbot)
    s = summarize_report(_report(mode="allfull", route="allfull", fps=18.92, mean_psnr=30.0,
                                 stream_utilization=0.0, bound_fraction=0.0))
    assert (s.mode, s.fps, s.util, s.bound_fraction, s.avg_fps) == ("allfull", 18.92, None, None, None)
    bar.update_from(s, False, "001")
    assert bar._psnr_label.text() == "30.00 dB" and not bar._psnr_meter.isHidden()
    assert bar._util_label.text() == "-"
    for meter in (bar._fps_meter, bar._ontime_meter, bar._leftout_meter):
        assert meter.isHidden()


def test_meters_follow_the_route_of_the_selected_clip(fixture_kit, qtbot):
    with open(fixture_kit / "CONFIG.BAT", "a", newline="") as f:
        f.write("SET VIDOPTS_001=--shape 256x192 --direct\r\n")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("002")                      # no route: Auto, compressed by default
    assert not win.metrics_bar._fps_meter.isHidden()
    win.select_clip("001")                      # uncompressed, saved
    assert win.metrics_bar._fps_meter.isHidden()
    assert not win.metrics_bar._psnr_meter.isHidden()


def test_meters_follow_vidroute_for_a_clip_without_a_route(fixture_kit, qtbot):
    with open(fixture_kit / "CONFIG.BAT", "a", newline="") as f:
        f.write("SET VIDROUTE=uncompressed\r\n")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("002")                      # Auto under VIDROUTE=uncompressed
    assert win.metrics_bar._fps_meter.isHidden()
    assert not win.metrics_bar._psnr_meter.isHidden()


def test_size_line_refuses_the_rate_the_build_gives(fixture_kit, qtbot):
    # VIDFPS=25 puts --fps 25 in the vector: 320x256 uncompressed is refused at it
    with open(fixture_kit / "CONFIG.BAT", "a", newline="") as f:
        f.write("SET VIDFPS=25\r\nSET VIDOPTS_001=--shape full --direct\r\n")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    assert "--fps" in win.full_argv("001")
    assert win.settings_panel.size_label.text() == \
        "uncompressed: too much for the card at this shape and rate"


def test_ontime_meter_agrees_with_the_route_warning(qtbot):
    bar = _bar(qtbot)
    bar.update_from(summarize_report(_report(sparse_on_time=0.096)), False, "001")
    assert bar._ontime_meter.value.text() == "9.6 in 100 on time"


def test_sparse_encode_pins_no_budget(fixture_kit, qtbot, monkeypatch):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    win.select_clip("002")
    win._on_full_success("002", None, win.full_argv("002"), summarize_report(_report()))
    assert "002" not in win.pinned_budgets
    assert "--stream-budget" not in win.preview_argv("002")
    win._on_preview_success("002", None, [], summarize_report(_report()))
    assert win.metrics_bar.status_text() == ""
