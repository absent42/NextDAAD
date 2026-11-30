"""vidtune's notes: the build's set-aside lines for the open clip, a saved line
naming two routes, and the build's warnings about the config loaded."""
from vidtune.mainwindow import MainWindow


def _cfg(kit, *lines):
    text = (kit / "CONFIG.BAT").read_text()
    (kit / "CONFIG.BAT").write_text(text + "".join(l + "\r\n" for l in lines), newline="")


def _notes(win):
    return win.settings_panel.notes_label.text().split("\n") \
        if win.settings_panel.notes_label.text() else []


def test_set_aside_lines_show_before_encoding_and_follow_edits(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDASPECT=scope", "SET VIDFPS=16.67")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("002")          # VIDOPTS_002=--shape 16:9
    assert _notes(win) == ["its own --shape 16:9 replaces VIDASPECT=scope"]
    win.settings_panel._rows["fps"]["setter"]("20")
    win.settings_panel._on_edit()
    assert _notes(win) == ["its own --shape 16:9 replaces VIDASPECT=scope",
                           "its own --fps 20 replaces VIDFPS=16.67"]
    win.select_clip("001")
    assert _notes(win) == []


def test_two_routes_named_on_open_and_what_saving_removes(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDOPTS_001=--direct --sparse-hold previous")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    assert _notes(win)[0] == (
        "VIDOPTS_001 names two routes, --direct and --sparse-hold previous: the build refuses "
        "it. The panel shows the uncompressed route (--direct); saving removes "
        "--sparse-hold previous.")
    assert win.full_argv("001") == ["--direct"]


def _set(win, name, value):
    win.settings_panel._rows[name]["setter"](value)
    win.settings_panel._on_edit()


def test_cleared_kit_shape_saves_shape_full(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDASPECT=scope")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    _set(win, "shape", None)
    assert win.full_argv("001") == ["--shape", "full"]
    assert _notes(win) == ["its own --shape full replaces VIDASPECT=scope"]


def test_unticked_kit_direct_saves_compressed(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDOPTS=--direct")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.settings_panel._rows["direct"]["widget"].setChecked(False)
    assert win.settings_panel._rows["compressed"]["getter"]() is True
    assert win.full_argv("001") == ["--compressed"]
    assert _notes(win) == ["its own --compressed replaces the global --direct"]


def test_kit_value_a_clip_cannot_turn_off_is_marked_and_not_an_edit(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDFPS=16.67", "SET VIDOPTS=--prefilter --duration 8")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    before = win.full_argv("001")
    _set(win, "fps", None)
    _set(win, "prefilter", False)
    _set(win, "duration", None)
    assert _notes(win) == [
        "VIDFPS=16.67 is kit-wide and still applies to this clip: a clip's line cannot turn it off",
        "--duration 8 in VIDOPTS is kit-wide and still applies to this clip: a clip's line "
        "cannot turn it off",
        "--prefilter in VIDOPTS is kit-wide and still applies to this clip: a clip's line "
        "cannot turn it off",
    ]
    assert win.full_argv("001") == before
    assert not win._has_unsaved_edits("001")
    assert "line-through" in win.settings_panel._rows["fps"]["label"].styleSheet()


def test_config_gone_bad_between_loads_shows_the_error(fixture_kit, qtbot):
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    _cfg(fixture_kit, "SET VIDASPECT=wide")
    win._reload_config()
    assert "VIDASPECT 'wide' not understood" in win._banner.text()
    assert not win._banner.isHidden()


def test_config_warnings_shown_for_the_config_loaded(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDOPTS_007=--direct", "SET VIDFPS_001=20")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    assert win._config_notes.text().split("\n") == [
        "warning: VIDOPTS_007 (in CONFIG.BAT) is for clip 007, but VIDEO has no 007.mp4 or .mkv; "
        "it is ignored",
        "warning: VIDFPS_001 (in CONFIG.BAT) is not a video setting the build reads; it is "
        "ignored - options for one clip go in VIDOPTS_NNN, NNN its three-digit number",
    ]
    assert not win._config_notes.isHidden()
