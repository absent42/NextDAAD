"""A bare --width in the panel: any width the encoder takes, the derived shape
shown from the encoder's own derivation with the source probed, the encoder's
and the build's lines in the notes, an invalid width named in the encoder's words."""
import pytest

import nxv2enc
import videnc
from test_encoder_notices import _run
from vidtune import mainwindow as vt_mainwindow
from vidtune.kitmodel import KitConfig, parse_config
from vidtune.mainwindow import MainWindow
from vidtune.settingsmodel import build_arg_vector

S256 = "shape 256 wide is not offered compressed - encoding it uncompressed (--direct)"


def _cfg(kit, *lines):
    text = (kit / "CONFIG.BAT").read_text()
    (kit / "CONFIG.BAT").write_text(text + "".join(l + "\r\n" for l in lines), newline="")


def _notes(win):
    t = win.settings_panel.notes_label.text()
    return t.split("\n") if t else []


def _win(kit, qtbot, monkeypatch, ratio):
    monkeypatch.setattr(vt_mainwindow, "probe_source_aspect", lambda *a, **k: ratio)
    win = MainWindow(kit)
    qtbot.addWidget(win)
    win.select_clip("001")
    return win


def _width(win, text):
    win.settings_panel._rows["width"]["widget"].setCurrentText(text)


TALL256 = ("note: the source asks for a picture taller than 192 lines, the most a 256-wide shape "
           "takes from a ratio; the height is limited to 192 lines, so the picture is not at the "
           "source's ratio - a taller 256-wide picture needs an explicit 256xHEIGHT shape")


# 256 * 1.067 / ratio: 16:9 -> 154; 4:3 -> 205, limited to 192
@pytest.mark.parametrize("ratio, height, extra", [((16 / 9, "16:9"), 154, []),
                                                  ((4 / 3, "4:3"), 192, [TALL256])])
def test_bare_width_derives_from_the_source(fixture_kit, qtbot, monkeypatch, ratio, height, extra):
    win = _win(fixture_kit, qtbot, monkeypatch, ratio)
    _width(win, "256")
    panel = win.settings_panel
    assert panel.shape_note.text() == f"picture 256x{height}"
    assert panel.size_label.text().startswith("uncompressed, ")
    line = f"note: --width 256: source is {ratio[1]} -> 256x{height}"
    assert _notes(win) == [S256, line] + extra
    assert win._save_vidopts("001", panel.get_settings(), "Accept") is not None
    assert parse_config(fixture_kit / "CONFIG.BAT").per_clip["001"] == "--width 256"

    again = _win(fixture_kit, qtbot, monkeypatch, ratio)
    assert again.settings_panel._rows["width"]["getter"]() == "256"
    assert again.settings_panel.shape_note.text() == f"picture 256x{height}"
    assert _notes(again) == [S256, line] + extra
    assert not again._has_unsaved_edits("001")
    assert parse_config(fixture_kit / "CONFIG.BAT").per_clip["001"] == "--width 256"


def test_panel_lines_are_the_encoders(monkeypatch, tmp_path):
    # the panel's derivation against videnc.main's own output
    from vidtune.settingsmodel import picture_shape
    _rc, lines = _run(monkeypatch, tmp_path, ["--width", "256", "--direct"])
    shape = picture_shape(["--width", "256", "--direct"], (16 / 9, "16:9"))
    assert shape["dims"] == (256, 154) and set(shape["notes"]) <= set(lines), lines
    _rc, lines = _run(monkeypatch, tmp_path, ["--aspect", "scope", "--width", "256", "--direct"])
    shape = picture_shape(["--aspect", "scope", "--width", "256", "--direct"], None)
    assert shape["notes"] and set(shape["notes"]) <= set(lines), lines
    assert f"encoding {shape['dims'][0]}x{shape['dims'][1]}" in " ".join(lines)


def test_bare_width_with_a_global_ratio(fixture_kit, qtbot, monkeypatch):
    _cfg(fixture_kit, "SET VIDASPECT=2.35")
    win = _win(fixture_kit, qtbot, monkeypatch, (16 / 9, "16:9"))
    _width(win, "288")
    h = nxv2enc.free_height(288, 2.35)[0]
    assert win.settings_panel.shape_note.text() == f"picture 288x{h}"
    assert _notes(win) == ["its own --width 288 takes its height from VIDASPECT=2.35",
                           f"note: --aspect 2.35: width 288 -> free height {h}"]
    assert win.full_argv("001") == build_arg_vector(
        KitConfig(vid_aspect="2.35", per_clip={"001": "--width 288"}), "001")


def test_bare_width_with_a_global_named_shape(fixture_kit, qtbot, monkeypatch):
    _cfg(fixture_kit, "SET VIDASPECT=scope")
    win = _win(fixture_kit, qtbot, monkeypatch, (16 / 9, "16:9"))
    _width(win, "256")
    h = nxv2enc.free_height(256, videnc.aspect_ratio("scope"))[0]
    assert win.settings_panel.shape_note.text() == f"picture 256x{h}"
    assert _notes(win) == ["its own --width 256 takes its height from the ratio of VIDASPECT=scope",
                           S256, f"note: --aspect scope: width 256 -> free height {h}"]
    assert win.full_argv("001") == ["--aspect", "scope", "--width", "256", "--direct"]


# 16:9 source at 256: 256 * 1.067 * 9 / 16 = 153.6 -> 154; scope shows 320 * 1.067 / 144 = 2.371,
# at 256: 256 * 1.067 / 2.371 = 115.2 -> 115; 2.35 at 288: 288 * 1.067 / 2.35 = 130.8 -> 131
@pytest.mark.parametrize("lines, width, dims", [
    ((), "256", (256, 154)),
    (("SET VIDASPECT=scope",), "256", (256, 115)),
    (("SET VIDASPECT=2.35",), "288", (288, 131)),
    (("SET VIDOPTS=--aspect scope",), "256", (256, 115)),
])
def test_source_pane_shape_is_the_encoders(fixture_kit, qtbot, monkeypatch, lines, width, dims):
    # the source preview, Flicker and Heatmap extract at the picture the panel shows
    _cfg(fixture_kit, *lines)
    win = _win(fixture_kit, qtbot, monkeypatch, (16 / 9, "16:9"))
    _width(win, width)
    assert win.settings_panel.shape_note.text() == f"picture {dims[0]}x{dims[1]}"
    settings = win.settings_panel.get_settings()
    assert win._resolve_dims(settings, win._clip_by_num3("001")) == dims


@pytest.mark.parametrize("text, said", [
    ("250", "--width 250: the width is 4-320 in steps of 4"),
    ("400", "--width 400: the width is 4-320 in steps of 4"),
    ("abc", "argument --width: invalid int value: 'abc'"),
])
def test_invalid_width_named_in_the_encoders_words(fixture_kit, qtbot, monkeypatch, text, said):
    win = _win(fixture_kit, qtbot, monkeypatch, (16 / 9, "16:9"))
    _width(win, text)
    panel = win.settings_panel
    assert panel.width_note.text() == said and not panel.width_note.isHidden()
    assert panel.get_settings()["width"] == text           # kept as typed, not snapped
    _width(win, "200")
    assert panel.width_note.isHidden()


def test_compressed_refusal_names_the_option_typed(monkeypatch, tmp_path):
    tail = (": the compressed route plays only on the 320 wide screen; 256x154 plays at full rate "
            "uncompressed with --direct")
    rc, _lines = _run(monkeypatch, tmp_path, ["--width", "256"])
    assert rc == "error: --width 256" + tail
    rc, _lines = _run(monkeypatch, tmp_path, ["--width", "256", "--aspect", "16:9"])
    assert rc == "error: --width 256 --aspect 16:9" + tail
    rc, _lines = _run(monkeypatch, tmp_path, ["--width", "256", "--shape", "256x154"])
    assert rc == "error: --shape 256x154" + tail
