"""Every control shows the value the build uses: a clip's own option shows in its
control even at a default value, and the rate box states the encoder's choice
when no rate is typed; typing one saves it, with the consequence shown."""
import pytest

from test_hand_order import _FakeEncodeJob
from vidtune import mainwindow as vt_mainwindow
from vidtune.kitmodel import parse_config
from vidtune.mainwindow import MainWindow
from vidtune.settingsmodel import _parse_vector


def _cfg(kit, *lines):
    text = (kit / "CONFIG.BAT").read_text()
    (kit / "CONFIG.BAT").write_text(text + "".join(l + "\r\n" for l in lines), newline="")


def _win(kit, qtbot):
    win = MainWindow(kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    return win


def _fps(win):
    return win.settings_panel._rows["fps"]["widget"]


def _extras(win):
    label = win.settings_panel._extra_label
    return "" if label.isHidden() else label.text()


def _type_fps(win, text):
    _fps(win).setText(text)


def test_clip_rate_at_the_default_shows_over_the_global(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDFPS=20", "SET VIDOPTS_001=--fps 25")
    win = _win(fixture_kit, qtbot)
    assert _fps(win).text() == "25" and _extras(win) == ""
    assert _parse_vector(win.full_argv("001")).fps == 25
    assert not win._has_unsaved_edits("001")


def test_clip_hold_at_the_default_shows_over_the_global(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDOPTS=--sparse-hold previous", "SET VIDOPTS_001=--sparse-hold hidden")
    win = _win(fixture_kit, qtbot)
    assert win.settings_panel._rows["sparse_hold"]["getter"]() == "hidden"
    assert _extras(win) == ""
    assert _parse_vector(win.full_argv("001")).sparse_hold == "hidden"


@pytest.mark.parametrize("line", ["--direct --fps 25", "--sparse-hold hidden"])
def test_explicit_default_survives_a_save(fixture_kit, qtbot, line):
    _cfg(fixture_kit, f"SET VIDOPTS_001={line}")
    win = _win(fixture_kit, qtbot)
    assert _extras(win) == ""
    win._save_vidopts("001", win.settings_panel.get_settings(), "Accept")
    saved = parse_config(fixture_kit / "CONFIG.BAT").per_clip["001"].split()
    assert _parse_vector(saved) == _parse_vector(line.split())


def test_direct_without_rate_states_the_encoders_choice(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDOPTS_001=--direct")
    win = _win(fixture_kit, qtbot)
    assert _fps(win).text() == "" and _fps(win).placeholderText() == "fastest steady: 18.92"
    _type_fps(win, "25")
    assert _parse_vector(win.full_argv("001")).fps == 25
    assert win.settings_panel.size_label.text() == \
        "uncompressed: too much for the card at this shape and rate"
    win._save_vidopts("001", win.settings_panel.get_settings(), "Accept")
    assert parse_config(fixture_kit / "CONFIG.BAT").per_clip["001"] == "--fps 25 --direct"


def test_256_shape_without_rate_states_the_encoders_choice(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDOPTS_001=--shape 256x192")
    win = _win(fixture_kit, qtbot)
    assert _fps(win).text() == "" and _fps(win).placeholderText() == "fastest steady: 25"


def test_auto_clip_says_what_applies(fixture_kit, qtbot):
    win = _win(fixture_kit, qtbot)
    assert _fps(win).text() == ""
    assert _fps(win).placeholderText() == "25 compressed, or fastest steady 18.92 uncompressed"
    _type_fps(win, "25")
    assert win.full_argv("001") == ["--fps", "25"]
    assert win.settings_panel.size_label.text().startswith(
        "Auto (kit default): compressed at 25 frames a second; the uncompressed route cannot "
        "hold this shape at 25")


def test_compressed_without_rate_shows_25(fixture_kit, qtbot):
    _cfg(fixture_kit, "SET VIDOPTS_001=--compressed")
    win = _win(fixture_kit, qtbot)
    assert _fps(win).text() == "" and _fps(win).placeholderText() == "25"
    assert win.full_argv("001") == ["--compressed"]


@pytest.mark.parametrize("line", ["--direct --fps 25", "--sparse-hold hidden", "--width 256",
                                  "--direct", "--compressed --fps 25"])
def test_open_change_nothing_save_keeps_the_line(tmp_path, qtbot, monkeypatch, line):
    from test_hand_order import _kit
    monkeypatch.setattr(vt_mainwindow, "EncodeJob", _FakeEncodeJob)
    kit = _kit(tmp_path, line)
    before = {p.name: p.read_bytes() for p in kit.glob("CONFIG*.BAT")}
    win = _win(kit, qtbot)
    win.encoder_argv = ["fake-encoder"]
    win.ffmpeg = kit / "fake-ffmpeg.exe"
    win.stamp = "sp5"
    win.on_encode_all_stale()
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=5000)
    assert {p.name: p.read_bytes() for p in kit.glob("CONFIG*.BAT")} == before
