"""A clip without saved settings is encoded by vidtune as the build encodes it:
the same vector, the same bytes, the build's hash, and the encoder's route
note shown; a clip with the compressed knob stays compressed with the warning
shown. Single (Encode Full + Accept) and batch (Encode Stale + Edited) paths."""
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from vidtune.kitmodel import arg_hash, parse_config, read_generation_stamp
from vidtune.mainwindow import MainWindow
from vidtune.settingsmodel import build_arg_vector, effective_settings

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / "authoring-kit" / "lib"
VT = Path(__file__).resolve().parent
PS = shutil.which("pwsh") or shutil.which("powershell")

pytestmark = pytest.mark.skipif(PS is None or sys.platform != "win32",
                                reason="video.ps1 needs Windows PowerShell")

# A 16:9 source as ffmpeg's banner shows it (a bare --width takes its ratio).
BANNER = "  Stream #0:0: Video: h264, yuv420p, 320x256 [SAR 9:5 DAR 16:9], 25 fps\n"

# The real encoder over a synthetic busy clip (no ffmpeg): every frame changes
# everywhere, so compressed averages below the fastest uncompressed rate.
WRAPPER = textwrap.dedent(f"""
    import json, sys
    sys.path.insert(0, {str(VT)!r})
    sys.path.insert(0, {str(LIB)!r})
    import nxv2enc, videnc
    from vidbuild import raw_source_ex

    def fake(src, w, h, fps, start, dur, ffmpeg, dither, **kw):
        return raw_source_ex(14, w, h, fps=float(fps), channels=kw.get("channels", 2), seed=4)
    nxv2enc._extract_source = fake
    nxv2enc.detect_scene_cuts = lambda chg: []
    videnc.probe_dimensions = lambda *a, **k: (320, 256)
    videnc._probe_stderr = lambda *a, **k: {BANNER!r}
    _allfull = nxv2enc._encode_allfull_route
    def allfull(*a, **k):
        report = _allfull(*a, **k)
        open(sys.argv[2] + ".allfull", "w").close()      # written only when all-full wrote
        return report
    nxv2enc._encode_allfull_route = allfull
    open(sys.argv[2] + ".argv.json", "w").write(json.dumps(sys.argv[1:]))
    sys.exit(videnc.main(["videnc"] + sys.argv[1:]))
""")


@pytest.fixture
def route_kit(tmp_path):
    (tmp_path / "lib").mkdir()
    (tmp_path / "VIDEO").mkdir()
    (tmp_path / "tools" / "ffmpeg" / "bin").mkdir(parents=True)
    (tmp_path / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe").write_bytes(b"x")
    for f in ("video.ps1", "kitplatform.ps1"):
        shutil.copy(LIB / f, tmp_path / "lib" / f)
    (tmp_path / "lib" / "videnc.py").write_text(WRAPPER)
    (tmp_path / "VIDEO" / "001.mp4").write_bytes(b"x")
    (tmp_path / "CONFIG.BAT").write_text(
        "SET TOOLSDIR=tools\r\nSET VIDASPECT=\r\nSET VIDFPS=\r\nSET VIDOPTS=\r\n",
        newline="")
    return tmp_path


def _build(kit):
    """video.ps1 as BUILD.BAT runs it; per-clip options and VIDFPS from the saved config."""
    cfg = parse_config(kit / "CONFIG.BAT")
    per = cfg.per_clip.get("001", "")
    ffmpeg = kit / "tools" / "ffmpeg" / "bin" / "ffmpeg.exe"
    cmd = (f"$env:TOOLSDIR='tools'; $env:VIDASPECT=''; $env:VIDFPS='{cfg.vid_fps}'; $env:VIDOPTS='';"
           f"$env:VIDPROFILE=''; $env:FFMPEG='{ffmpeg}';"
           f"$env:VIDOPTS_001='{per}'; & '{kit / 'lib' / 'video.ps1'}'; exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=kit, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def _window(kit, qtbot, monkeypatch):
    win = MainWindow(kit)
    qtbot.addWidget(win)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    win.select_clip("001")
    return win


def _wait(win, qtbot):
    qtbot.waitUntil(lambda: win._job is None and not win._all_queue, timeout=120000)


def _box(win):
    box = win.metrics_bar._failure_box
    return "" if box.isHidden() else box.toPlainText()


def _flags(path):
    return path.read_bytes()[12]


FALLBACK = "; encoding uncompressed. --compressed keeps it compressed."


def test_no_route_clip_encodes_as_the_build(route_kit, qtbot, monkeypatch):
    kit = route_kit
    vid, side = kit / "VIDEO" / "001.vid", kit / "VIDEO" / "001.vid.args"
    stamp = read_generation_stamp(kit)
    want_args = build_arg_vector(parse_config(kit / "CONFIG.BAT"), "001")
    out = _build(kit)
    ref, ref_hash = vid.read_bytes(), side.read_text().split()[0]
    assert ref_hash == arg_hash(stamp, want_args)
    # the build fell back to uncompressed: all-full, a sparse-format file
    assert ref[12] == 0x73 and Path(str(vid) + ".allfull").is_file(), out
    vid.unlink()
    side.unlink()

    # batch: the untouched clip encodes with its saved settings (none)
    win = _window(kit, qtbot, monkeypatch)
    win.on_encode_all_stale()
    _wait(win, qtbot)
    assert vid.read_bytes() == ref and side.read_text().split()[0] == ref_hash
    notes = [l for l in _box(win).splitlines() if l.endswith(FALLBACK)]
    assert len(notes) == 1 and notes[0].startswith("001: note: compressed plays this clip at")
    assert "encoding 001.mp4" not in _build(kit)       # the build takes vidtune's clip
    assert vid.read_bytes() == ref

    # single: Encode Full on the kit defaults, then Accept
    vid.unlink()
    side.unlink()
    win = _window(kit, qtbot, monkeypatch)
    win.settings_panel.set_settings(effective_settings(win.cfg, "001"), win.kit_base)
    win.on_encode_full()
    _wait(win, qtbot)
    assert (win.scratch_dir / "full_001.vid").read_bytes() == ref
    assert win.full_ok["001"] == want_args
    shown = _box(win).splitlines()
    assert any(l.startswith("note: compressed plays this clip at") and l.endswith(FALLBACK)
               for l in shown), shown
    win.stamp = stamp
    win.on_accept()
    assert vid.read_bytes() == ref and side.read_text().split()[0] == ref_hash
    assert "encoding 001.mp4" not in _build(kit)


def test_untouched_clip_encodes_as_the_build(route_kit, qtbot, monkeypatch):
    # opened and encoded with no edit: the Auto state runs the build's vector
    kit = route_kit
    vid, side = kit / "VIDEO" / "001.vid", kit / "VIDEO" / "001.vid.args"
    stamp = read_generation_stamp(kit)
    want_args = build_arg_vector(parse_config(kit / "CONFIG.BAT"), "001")
    _build(kit)
    ref, ref_hash = vid.read_bytes(), side.read_text().split()[0]
    vid.unlink()
    side.unlink()
    win = _window(kit, qtbot, monkeypatch)
    assert win.full_argv("001") == want_args
    win.on_encode_full()
    _wait(win, qtbot)
    assert (win.scratch_dir / "full_001.vid").read_bytes() == ref
    assert any(l.endswith(FALLBACK) for l in _box(win).splitlines())
    assert win.settings_panel.size_label.text() == (
        "Auto (kit default): this encode came out uncompressed, 18.92 frames a second, "
        "stereo sound")
    win.stamp = stamp
    win.on_accept()
    assert vid.read_bytes() == ref and side.read_text().split()[0] == ref_hash
    assert build_arg_vector(parse_config(kit / "CONFIG.BAT"), "001") == want_args
    assert "encoding 001.mp4" not in _build(kit)


def test_compressed_knob_stays_compressed_with_the_warning(route_kit, qtbot, monkeypatch):
    kit = route_kit
    vid = kit / "VIDEO" / "001.vid"
    win = _window(kit, qtbot, monkeypatch)
    win.settings_panel.set_settings(dict(effective_settings(win.cfg, "001"), compressed=True),
                                    win.kit_base)
    win.on_encode_full()
    _wait(win, qtbot)
    full = win.scratch_dir / "full_001.vid"
    # flags $73 on both routes: the compressed route wrote it, not the all-full fallback
    assert _flags(full) == 0x73 and not Path(str(full) + ".allfull").exists()
    assert any(l.startswith("warning: compressed plays this clip at") for l in _box(win).splitlines())

    box = win.settings_panel._rows["compressed"]["widget"]
    box.setChecked(False)
    box.setChecked(True)                                # an edit: queued and saved
    win.on_encode_all_stale()
    _wait(win, qtbot)
    assert _flags(vid) == 0x73 and not Path(str(vid) + ".allfull").exists()
    assert parse_config(kit / "CONFIG.BAT").per_clip["001"] == "--compressed"
    assert any(l.startswith("001: warning: compressed plays this clip at")
               for l in _box(win).splitlines()), _box(win)


TYPED = "warning: this clip cannot keep the 25 frames a second asked for: "


def test_typed_rate_kept_and_warned_as_the_build(route_kit, qtbot, monkeypatch):
    # VIDFPS=25 on an untouched clip: the rate is kept, compressed, with the warning
    kit = route_kit
    (kit / "CONFIG.BAT").write_text(
        "SET TOOLSDIR=tools\r\nSET VIDASPECT=\r\nSET VIDFPS=25\r\nSET VIDOPTS=\r\n", newline="")
    vid, side = kit / "VIDEO" / "001.vid", kit / "VIDEO" / "001.vid.args"
    stamp = read_generation_stamp(kit)
    want_args = build_arg_vector(parse_config(kit / "CONFIG.BAT"), "001")
    assert want_args == ["--fps", "25"]
    out = _build(kit)
    ref, ref_hash = vid.read_bytes(), side.read_text().split()[0]
    assert ref_hash == arg_hash(stamp, want_args)
    assert _flags(vid) == 0x73 and not Path(str(vid) + ".allfull").exists(), out
    assert sum(l.strip().startswith(TYPED) for l in out.splitlines()) == 1, out
    vid.unlink()
    side.unlink()
    win = _window(kit, qtbot, monkeypatch)
    assert win.full_argv("001") == want_args
    assert win.settings_panel.size_label.text().startswith(
        "Auto (kit default): compressed at 25 frames a second; the uncompressed route cannot")
    win.on_encode_full()
    _wait(win, qtbot)
    full = win.scratch_dir / "full_001.vid"
    assert full.read_bytes() == ref and not Path(str(full) + ".allfull").exists()
    assert sum(l.startswith(TYPED) for l in _box(win).splitlines()) == 1, _box(win)
    assert win.settings_panel.size_label.text().startswith(
        "Auto (kit default): this encode came out compressed, ")
    win.stamp = stamp
    win.on_accept()
    assert vid.read_bytes() == ref and side.read_text().split()[0] == ref_hash
    assert "encoding 001.mp4" not in _build(kit)


def test_bare_width_clip_encodes_as_the_build(route_kit, qtbot, monkeypatch):
    # a bare --width: the same derived shape, vector and bytes as the build
    import videnc
    kit = route_kit
    (kit / "CONFIG.BAT").write_text(
        "SET TOOLSDIR=tools\r\nSET VIDASPECT=\r\nSET VIDFPS=\r\nSET VIDOPTS=\r\n"
        "SET VIDOPTS_001=--width 256\r\n", newline="")
    vid, side = kit / "VIDEO" / "001.vid", kit / "VIDEO" / "001.vid.args"
    stamp = read_generation_stamp(kit)
    want_args = build_arg_vector(parse_config(kit / "CONFIG.BAT"), "001")
    assert want_args == ["--width", "256", "--direct"]
    out = _build(kit)
    assert "note: --width 256: source is 16:9 -> 256x144" in out, out
    ref, ref_hash = vid.read_bytes(), side.read_text().split()[0]
    vid.unlink()
    side.unlink()
    monkeypatch.setattr(videnc, "_probe_stderr", lambda *a, **k: BANNER)
    monkeypatch.setattr(videnc, "probe_dimensions", lambda *a, **k: (320, 256))
    win = _window(kit, qtbot, monkeypatch)
    assert win.settings_panel.shape_note.text() == "picture 256x144"
    assert "note: --width 256: source is 16:9 -> 256x144" in win.settings_panel.notes_label.text()
    assert win.full_argv("001") == want_args
    win.on_encode_full()
    _wait(win, qtbot)
    assert (win.scratch_dir / "full_001.vid").read_bytes() == ref
    win.stamp = stamp
    win.on_accept()
    assert vid.read_bytes() == ref and side.read_text().split()[0] == ref_hash
    assert "encoding 001.mp4" not in _build(kit)
