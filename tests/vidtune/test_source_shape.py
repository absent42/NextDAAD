"""The crop follows the source as displayed (its sample aspect), square-pixel
sources unchanged; every width takes the one Layer 2 pixel shape; the source
probe runs once per file and is bounded."""
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

import nxv2enc
import videnc
from vidtune import preview

REPO = Path(__file__).resolve().parents[2]
FFMPEG = next((p for p in (REPO / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe",
                           REPO / "authoring-kit" / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe")
               if p.is_file()), None)


def _square_crop(src_w, src_h, target_w, target_h):
    """compute_center_crop before the sample aspect was taken into account."""
    src_aspect, target_aspect = Fraction(src_w, src_h), Fraction(target_w, target_h)
    if src_aspect == target_aspect:
        return None
    if src_aspect > target_aspect:
        crop_h, crop_w = src_h, round(Fraction(src_h) * target_aspect)
        crop_w -= crop_w % 2
    else:
        crop_w, crop_h = src_w, round(Fraction(src_w) / target_aspect)
        crop_h -= crop_h % 2
    return crop_w, crop_h, (src_w - crop_w) // 2, (src_h - crop_h) // 2


def test_square_pixel_crop_unchanged():
    sources = [(1920, 1080), (1440, 1080), (854, 476), (320, 192), (320, 256), (3840, 2160),
               (2880, 2160), (256, 240), (720, 576), (640, 360)]
    targets = [(320, 256), (320, 192), (320, 144), (256, 192), (256, 144), (256, 240),
               (280, 224), (200, 113), (4, 1), (320, 1)]
    for s in sources:
        for t in targets:
            assert videnc.compute_center_crop(*s, *t) == _square_crop(*s, *t), (s, t)
            assert videnc.compute_center_crop(*s, *t, Fraction(1)) == _square_crop(*s, *t), (s, t)


def test_anamorphic_crop_as_displayed():
    # 720x576 at 64:45 shows as 1024x576 (16:9): cropped to 4:3-ish 1.25 by width
    assert videnc.compute_center_crop(720, 576, 320, 256) is None
    assert videnc.compute_center_crop(720, 576, 320, 256, Fraction(64, 45)) == (506, 576, 107, 0)
    # 16:15 (4:3 shown) into 16:9: top and bottom go
    assert videnc.compute_center_crop(720, 576, 320, 180, Fraction(16, 15)) == (720, 432, 0, 72)


def _make(path, vf):
    subprocess.run([str(FFMPEG), "-y", "-v", "error", "-f", "lavfi",
                    "-i", "testsrc2=size=1024x576:rate=25", "-t", "0.2", "-vf", vf,
                    "-pix_fmt", "yuv420p", str(path)], check=True)


@pytest.mark.skipif(FFMPEG is None, reason="needs the repo's ffmpeg")
def test_anamorphic_source_shows_its_displayed_proportions(tmp_path):
    square, ana = tmp_path / "square.mp4", tmp_path / "ana.mp4"
    _make(square, "setsar=1")
    _make(ana, "scale=720:576,setsar=64/45")
    assert videnc.probe_sample_aspect(FFMPEG, square) == 1
    assert videnc.probe_sample_aspect(FFMPEG, ana) == Fraction(64, 45)
    a = np.asarray(preview.extract_source(FFMPEG, square, 320, 256, 25, "drop", None, None),
                   dtype=np.int16)
    b = np.asarray(preview.extract_source(FFMPEG, ana, 320, 256, 25, "drop", None, None),
                   dtype=np.int16)
    assert np.abs(a - b).mean() < 12, np.abs(a - b).mean()


def test_one_pixel_shape_at_every_width():
    corr = nxv2enc.PIXEL_ASPECT_CORRECTION
    assert corr == 1.067
    assert nxv2enc.display_aspect(256, 240) == pytest.approx(256 * corr / 240)
    assert nxv2enc.display_aspect(256, 193) == pytest.approx(256 * corr / 193)
    assert videnc.aspect_ratio("256x240") == pytest.approx(256 * corr / 240)
    # 256 x 1-192 too: classic 256 * 1.067 / 192 = 1.4227, classic-wide 1.8969
    assert nxv2enc.display_aspect(256, 192) == pytest.approx(256 * corr / 192)
    assert videnc.aspect_ratio("classic") == pytest.approx(1.4227, abs=1e-4)
    assert videnc.aspect_ratio("classic-wide") == pytest.approx(1.8969, abs=1e-4)
    assert nxv2enc.display_aspect(320, 256) == pytest.approx(320 * corr / 256)
    assert nxv2enc.display_aspect(280, 224) == pytest.approx(280 * corr / 224)


def test_probe_bounded_and_failure_is_none(tmp_path, monkeypatch):
    src = tmp_path / "001.mp4"
    src.write_bytes(b"x")
    ff = tmp_path / "ffmpeg.exe"
    ff.write_bytes(b"x")
    seen = {}

    def slow(ffmpeg, mp4, timeout=None):
        seen["timeout"] = timeout
        raise subprocess.TimeoutExpired("ffmpeg", timeout)
    monkeypatch.setattr(videnc, "_probe_stderr", slow)
    assert preview.probe_banner(ff, src) is None
    assert seen["timeout"] == preview.PROBE_TIMEOUT_S
    assert preview.probe_source_seconds(ff, src) is None
    assert preview.probe_source_aspect(ff, src) is None


def test_one_probe_per_source_file(fixture_kit, qtbot, monkeypatch):
    from vidtune import mainwindow as vt_mainwindow
    calls = []
    banner = ("  Duration: 00:00:04.00, start: 0.000000, bitrate: 1 kb/s\n"
              "  Stream #0:0: Video: h264, yuv420p, 720x576 [SAR 64:45 DAR 16:9], 25 fps, 25 tbr\n")
    monkeypatch.setattr(vt_mainwindow, "probe_banner", lambda ff, mp4: calls.append(mp4) or banner)
    win = vt_mainwindow.MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.ffmpeg = Path("fake-ffmpeg.exe")
    win.source_banners.clear()
    calls.clear()
    win.select_clip("002")
    win.select_clip("001")
    win.select_clip("002")
    assert len(calls) == 2
    clip = win._clip_by_num3("002")
    assert win._source_seconds(clip) == 4.0
    assert win._source_aspect(clip) == (16 / 9, "16:9")
    assert len(calls) == 2
