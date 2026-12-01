"""Encoder lines for author settings that are set aside, limited or ignored:
--width and its height, --shape with --aspect, clamped heights, a --duration
past the source, rates above 25, retired options with --direct, no option
abbreviations. videnc.main runs in-process on a synthetic source."""
import contextlib
import io

import pytest

import nxv2enc
import videnc
from vidbuild import raw_source_ex

BANNER = ("Input #0, mov,mp4, from 'x.mp4':\n"
          "  Stream #0:0(und): Video: h264, yuv420p, {w}x{h}{sar}, 1000 kb/s, 25 fps, 25 tbr\n")


def _run(monkeypatch, tmp_path, args, w=1920, h=1080, sar=" [SAR 1:1 DAR 16:9]"):
    src, ff = tmp_path / "s.mp4", tmp_path / "ffmpeg.exe"
    src.write_bytes(b"x")
    ff.write_bytes(b"x")
    banner = BANNER.format(w=w, h=h, sar=sar)
    monkeypatch.setattr(videnc, "_probe_stderr", lambda *a, **k: banner)

    def fake(src, w, h, fps, start, dur, ffmpeg, dither, **kw):
        ex = raw_source_ex(3, w, h, fps=float(fps), channels=kw.get("channels", 2), seed=4)
        if dur:
            nxv2enc._duration_note(dur, ex["nframes"], fps)
        return ex
    monkeypatch.setattr(nxv2enc, "_extract_source", fake)
    monkeypatch.setattr(nxv2enc, "detect_scene_cuts", lambda chg: [])
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            rc = videnc.main(["videnc", str(src), str(tmp_path / "o.vid"), "--ffmpeg", str(ff), *args])
        except SystemExit as e:
            rc = str(e)
    return rc, [l.strip() for l in out.getvalue().splitlines()]


# 256 * 1.067 / ratio: 16:9 -> 154; 4:3 -> 205, limited to 192
@pytest.mark.parametrize("w, h, sar, ratio, height", [
    (1920, 1080, " [SAR 1:1 DAR 16:9]", "16:9", 154),
    (640, 480, "", "4:3", 192),
    (720, 576, " [SAR 16:15 DAR 4:3]", "4:3", 192),
])
def test_bare_width_takes_the_source_ratio(monkeypatch, tmp_path, w, h, sar, ratio, height):
    rc, lines = _run(monkeypatch, tmp_path, ["--width", "256", "--direct"], w, h, sar)
    assert rc == 0, lines
    assert f"note: --width 256: source is {ratio} -> 256x{height}" in lines


def test_portrait_source_is_clamped_with_a_note(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--width", "320", "--direct"], 1080, 1920, "")
    assert rc == 0, lines
    assert "note: --width 320: source is 9:16 -> 320x256" in lines
    assert ("note: the source is too tall for 320 wide; the height is limited to 256 lines, so "
            "the picture is not at the source's ratio") in lines


def test_width_with_a_named_ratio(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--width", "256", "--aspect", "scope", "--direct"])
    # scope shows 320 * 1.067 / 144; at 256 wide: round(256 * 144 / 320) = 115
    assert rc == 0 and "note: --aspect scope: width 256 -> free height 115" in lines, lines


def test_width_with_a_shape_is_set_aside(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--width", "256", "--shape", "320x200", "--direct"])
    assert rc == 0, lines
    assert "note: --shape 320x200 sets both width and height; --width 256 is set aside" in lines


def test_width_outside_the_steps_is_refused(monkeypatch, tmp_path):
    rc, _ = _run(monkeypatch, tmp_path, ["--width", "255"])
    assert rc == "error: --width 255: the width is 4-320 in steps of 4"


def test_shape_with_aspect_names_both(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--shape", "320x200", "--aspect", "2.35", "--direct"])
    assert rc == 0, lines
    assert "note: --aspect 2.35 sets the shape; --shape 320x200 is set aside" in lines
    assert "note: --aspect 2.35: width 320 -> free height 145" in lines


def test_aspect_clamp_note(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--aspect", "1.0", "--direct"])
    assert rc == 0 and ("note: --aspect 1.0 asks for a picture taller than the screen; the height "
                        "is limited to 256 lines, so the picture is not at the asked ratio") in lines


def test_aspect_clamp_note_at_256(monkeypatch, tmp_path):
    # 256 * 1.067 / 1.0 = 273 lines asked; a 256-wide shape from a ratio stops at 192
    rc, lines = _run(monkeypatch, tmp_path, ["--aspect", "1.0", "--width", "256", "--direct"])
    assert rc == 0 and ("note: --aspect 1.0 asks for a picture taller than 192 lines, the most a "
                        "256-wide shape takes from a ratio; the height is limited to 192 lines, so "
                        "the picture is not at the asked ratio - a taller 256-wide picture needs an "
                        "explicit 256xHEIGHT shape") in lines, lines


def test_tall_source_note_at_256(monkeypatch, tmp_path):
    # a 4:3 source at 256 wide: 256 * 1.067 * 3 / 4 = 205 lines asked, 192 given
    rc, lines = _run(monkeypatch, tmp_path, ["--width", "256", "--direct"], 640, 480, "")
    assert rc == 0 and ("note: the source asks for a picture taller than 192 lines, the most a "
                        "256-wide shape takes from a ratio; the height is limited to 192 lines, so "
                        "the picture is not at the source's ratio - a taller 256-wide picture needs "
                        "an explicit 256xHEIGHT shape") in lines, lines


def test_duration_past_the_source(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--direct", "--shape", "320x32", "--fps", "12.5",
                                             "--duration", "999"])
    assert rc == 0
    assert "note: --duration 999 runs past the end of the source; the clip is 0.24 seconds long" in lines


def test_rate_above_25_is_a_warning_line(monkeypatch, tmp_path, recwarn):
    rc, lines = _run(monkeypatch, tmp_path, ["--direct", "--shape", "320x32", "--fps", "30"])
    assert rc == 0, lines
    assert "warning: 30 frames a second is above 25, which is not a tested rate on the Next" in lines
    assert not [w for w in recwarn if issubclass(w.category, UserWarning)]


def test_retired_options_with_direct_are_named(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--direct", "--shape", "320x32", "--byte-cap", "0.5",
                                             "--kf-cadence", "3"])
    assert rc == 0
    assert ("note: --byte-cap, --kf-cadence have no effect with --direct - options of the old "
            "compressed format do nothing on the uncompressed route") in lines


@pytest.mark.parametrize("abbrev", [["--dur", "1"], ["--comp"], ["--asp", "2"]])
def test_no_abbreviations(abbrev):
    with contextlib.redirect_stderr(io.StringIO()), pytest.raises(SystemExit):
        videnc.build_parser().parse_args(["i", "o", *abbrev])


def test_typed_rate_start_line_names_the_rate(monkeypatch, tmp_path):
    rc, lines = _run(monkeypatch, tmp_path, ["--fps", "25", "--shape", "320x32"])
    assert any(l.startswith("encoding 320x32 @ 25 fps -> ") for l in lines), lines
