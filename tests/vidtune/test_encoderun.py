import json
import sys

from vidtune.encoderun import (encoder_warnings, parse_progress_line, read_report,
                               resolve_encoder, summarize_report)


def test_encoder_warnings_kept_verbatim():
    lines = ["  raw direct: 320 surface, stereo sound",
             "  warning: stereo sound cannot keep up with this clip at 280x224, 25 fps: x.",
             "wrote out.vid - OK"]
    assert encoder_warnings(lines) == [lines[1].strip()]
    assert encoder_warnings(["note: y", "OK"]) == []


def test_encoder_warnings_show_the_even_rate_advice():
    # an uncompressed clip at another rate: the encoder's advice reaches the warning box
    import nxv2enc
    advice = nxv2enc.cadence_note(18.92)
    lines = ["  note: uncompressed: 18.92 frames a second, the fastest rate up to 25 at which "
             "320x256 keeps up", f"  {advice}",
             "  note: stereo sound does not keep 280x224 on time at 25 fps; encoding mono sound. "
             "--direct-sound stereo forces stereo.",
             "wrote out.vid - OK"]
    assert advice == ("note: this clip plays at 18.92 frames a second; at 25, 16.67 and 12.5 "
                      "frames a second nearly every frame shows for the same time, so steady "
                      "motion is smoothest at those rates.")
    assert encoder_warnings(lines) == [advice]
    assert nxv2enc.cadence_note(25) is None
    import vidtune.encoderun as er
    assert not hasattr(er, "CADENCE_ADVICE")           # matched through the encoder, not copied
    assert encoder_warnings(["  " + nxv2enc.cadence_note(20.64)]) == [nxv2enc.cadence_note(20.64)]


def _big_exe(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0" * (2 * 1024 * 1024))
    return path


def test_resolve_prefers_big_exe(tmp_path):
    exe = _big_exe(tmp_path / "tools" / "vidtools" / "videnc.exe")
    got = resolve_encoder(tmp_path, "tools")
    assert got == [str(exe)]


def test_resolve_vidtoolsdir_wins_over_toolsdir(tmp_path):
    _big_exe(tmp_path / "tools" / "vidtools" / "videnc.exe")
    own = _big_exe(tmp_path / "elsewhere" / "videnc.exe")
    assert resolve_encoder(tmp_path, "tools", "elsewhere") == [str(own)]


def test_resolve_frozen_prefers_sibling(tmp_path, monkeypatch):
    _big_exe(tmp_path / "tools" / "vidtools" / "videnc.exe")
    sib = _big_exe(tmp_path / "bundle" / "videnc.exe")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "bundle" / "vidtune.exe"))
    assert resolve_encoder(tmp_path, "tools") == [str(sib)]


def test_resolve_skips_lfs_pointer(tmp_path):
    exe = tmp_path / "tools" / "vidtools" / "videnc.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"version https://git-lfs...")     # tiny pointer file
    got = resolve_encoder(tmp_path, "tools")
    # falls through to a Python candidate (present on the dev box) or None
    assert got is None or got[-1].endswith("videnc.py")


def test_parse_auto_budget_line():
    d = parse_progress_line(
        "  auto-budget: --stream-budget 0.72 -> util 0.90 (target 0.90)"
        " - 3 probes, 41.2 s")
    assert d == {"kind": "auto-budget", "budget": 0.72, "util": 0.90}


def test_parse_delta_stats_line():
    d = parse_progress_line(
        "  delta stats: budget-bound 42.4% (106/250 frames), peak 12-frame"
        " window 100% @f88, delta-frame PSNR p10 23.37 dB")
    assert d["kind"] == "delta-stats"
    assert d["bound_pct"] == 42.4
    assert d["peak_frame"] == 88


def test_parse_unknown_line_is_none():
    assert parse_progress_line("encoding frame 12") is None


def test_read_report_missing(tmp_path):
    assert read_report(tmp_path / "nope.json") == {}


def test_summarize_report_tolerant(tmp_path):
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"stream_budget": 0.72, "bound_fraction": 0.42, "mean_psnr": 26.7, "total_bytes": 1047552}))
    s = summarize_report(read_report(p))
    assert s.stream_budget == 0.72
    assert s.bound_fraction == 0.42
    assert s.psnr_mean == 26.7
    assert s.wire_bytes == 1047552
    assert s.auto_budget is None            # absent key -> None, no KeyError


def test_parse_auto_budget_malformed_numbers_does_not_raise():
    # Bare dot should not match due to strict regex
    d = parse_progress_line("  auto-budget: --stream-budget . -> util 0.90")
    assert d is None


def test_parse_delta_stats_malformed_numbers_does_not_raise():
    # Malformed bound percentage should not match
    d = parse_progress_line("  delta stats: budget-bound .% (106/250 frames), peak 12-frame window 100% @f88")
    assert d is None


def test_parse_tolerant_never_raises_on_edge_cases():
    # Ensure function never raises ValueError on malformed numeric input
    test_inputs = [
        "auto-budget: --stream-budget . -> util 0.90",
        "auto-budget: --stream-budget .. -> util ..",
        "delta stats: budget-bound .% peak @f.",
        "delta stats: budget-bound 100% peak @fabc",
        "",
    ]
    for inp in test_inputs:
        # Should never raise, should return None for unparseable
        result = parse_progress_line(inp)
        assert result is None or isinstance(result, dict)


import sys
import textwrap

from vidtune.encoderun import EncodeJob


def _fake_encoder(tmp_path, exit_code=0):
    """A stand-in 'videnc': prints one status line, writes its output and
    report args, exits with the given code."""
    script = tmp_path / "fake_videnc.py"
    script.write_text(textwrap.dedent(f"""
        import json, sys
        argv = sys.argv[1:]
        out = argv[1]
        rep = argv[argv.index("--report") + 1]
        print("  auto-budget: --stream-budget 0.72 -> util 0.90 (target 0.90) - 1 probes, 0.1 s")
        if {exit_code} == 0:
            open(out, "wb").write(b"VID")
            json.dump({{"stream_budget": 0.72}}, open(rep, "w"))
        sys.exit({exit_code})
    """))
    return [sys.executable, str(script)]


def test_encode_job_success(tmp_path, qtbot):
    out = tmp_path / "001.vid"
    out.write_bytes(b"OLD")
    job = EncodeJob(_fake_encoder(tmp_path), ffmpeg="ffmpeg-unused")
    events = []
    job.progress.connect(events.append)
    with qtbot.waitSignal(job.finished, timeout=15000) as blocker:
        job.start(tmp_path / "in.mp4", out, ["--shape", "classic"])
    code, report = blocker.args
    assert code == 0
    assert report["stream_budget"] == 0.72
    assert out.read_bytes() == b"VID"                  # moved into place
    assert not out.with_suffix(".vid.tmp").exists()
    assert {"kind": "auto-budget", "budget": 0.72, "util": 0.90} in events


def test_encode_job_failure_keeps_previous(tmp_path, qtbot):
    out = tmp_path / "001.vid"
    out.write_bytes(b"OLD")
    job = EncodeJob(_fake_encoder(tmp_path, exit_code=3), ffmpeg="x")
    with qtbot.waitSignal(job.finished, timeout=15000) as blocker:
        job.start(tmp_path / "in.mp4", out, [])
    code, report = blocker.args
    assert code == 3
    assert report == {}
    assert out.read_bytes() == b"OLD"                  # untouched
    assert not out.with_suffix(".vid.tmp").exists()


ROUTE_WARNING = ("warning: compressed plays this clip at 14.29 frames a second on average, "
                 "below the 16.67 the uncompressed route gives it at 320x256.")


def _argv_recorder(tmp_path):
    """A stand-in 'videnc' that records its options and prints the route warning."""
    script = tmp_path / "rec_videnc.py"
    script.write_text(textwrap.dedent(f"""
        import json, sys
        argv = sys.argv[1:]
        open(argv[1], "wb").write(b"VID")
        json.dump({{"mode": "sparse"}}, open(argv[argv.index("--report") + 1], "w"))
        open(argv[1] + ".argv.json", "w").write(json.dumps(argv[4:]))
        print("  " + {ROUTE_WARNING!r})
        print("wrote x - OK")
    """))
    return [sys.executable, str(script)]


def test_encode_job_passes_the_options_unchanged(tmp_path, qtbot):
    # vidtune encodes with the build's vector: no route option of its own
    import vidtune.encoderun as er
    assert not hasattr(er, "vidtune_encode_args")
    out = tmp_path / "001.vid"
    job = EncodeJob(_argv_recorder(tmp_path), ffmpeg="x")
    lines = []
    job.line.connect(lines.append)
    with qtbot.waitSignal(job.finished, timeout=15000):
        job.start(tmp_path / "in.mp4", out, ["--compressed"])
    got = json.loads(out.with_suffix(".vid.tmp.argv.json").read_text())
    assert got[:1] == ["--compressed"] and "--no-route-fallback" not in got
    assert encoder_warnings(lines) == [ROUTE_WARNING]


def test_encoder_warnings_show_the_route_notes():
    # the encoder's own phrases (nxv2enc.ROUTE_NOTES) pick its automatic route notes
    import nxv2enc
    body = ("note: compressed plays this clip at 17.86 frames a second on average, below the "
            "19.29 the uncompressed route gives it at 320x256")
    raw = body + nxv2enc.ROUTE_NOTE_RAW
    kept = body + ", but this clip is too long for the uncompressed route" + nxv2enc.ROUTE_NOTE_KEPT
    to_sparse = "note: this clip is too long for the uncompressed route" + nxv2enc.ROUTE_NOTE_SPARSE
    none = nxv2enc.route_none_note("320x256", 12)
    on_time = ("note: compressed shows 2 in 100 frames of this clip on time, under the 10 the "
               "kit's default route accepts; the uncompressed route gives it 18.92 frames a "
               "second at 320x256; encoding uncompressed. --compressed keeps it compressed.")
    on_time_warn = ("warning: compressed shows 2 in 100 frames of this clip on time, under the "
                    "10 the kit's default route accepts; the uncompressed route gives it 18.92 "
                    "frames a second at 320x256.")
    cuts = f"note: uncompressed leaves out 2{nxv2enc.ROUTE_NOTE_CUTS}"
    assert cuts == "note: uncompressed leaves out 2 frames where scene cuts come on consecutive frames."
    mono_retry = ("note: stereo sound cannot keep up with this clip's scene cuts at 320x256 "
                  "and 18.89 frames a second; encoding mono sound at 20.24.")
    assert not hasattr(nxv2enc, "ROUTE_NOTE_MONO") and not hasattr(nxv2enc, "route_mono_note")
    assert none.endswith(nxv2enc.ROUTE_NOTE_NONE)
    assert on_time.endswith(nxv2enc.ROUTE_NOTE_RAW)
    assert raw.endswith("; encoding uncompressed. --compressed keeps it compressed.")
    assert kept.endswith("; keeping it compressed.")
    shown = (raw, kept, to_sparse, none, on_time, on_time_warn, cuts)
    lines = ["  " + l for l in shown + (mono_retry,)] + ["  note: other", "OK"]
    assert encoder_warnings(lines) == list(shown)


def test_vidtune_encode_carries_the_kit_route_and_shows_the_warning(fixture_kit, qtbot,
                                                                    monkeypatch):
    from vidtune.kitmodel import parse_config
    from vidtune.mainwindow import MainWindow
    from vidtune.settingsmodel import split_opts
    with open(fixture_kit / "CONFIG.BAT", "a", newline="") as f:
        f.write("SET VIDROUTE=uncompressed\r\n")
    win = MainWindow(fixture_kit)
    qtbot.addWidget(win)
    win.encoder_argv = _argv_recorder(fixture_kit)
    monkeypatch.setattr(win, "_load_preview", lambda *a: None)
    win.select_clip("002")
    win.settings_panel._rows["compressed"]["widget"].setChecked(True)
    win.on_encode_full()
    qtbot.waitUntil(lambda: win._job is None, timeout=15000)
    got = json.loads((win.scratch_dir / "full_002.vid.tmp.argv.json").read_text())
    assert "--no-route-fallback" not in got
    assert got[got.index("--default-route") + 1] == "uncompressed"
    assert "--compressed" in got
    box = win.metrics_bar._failure_box
    assert not box.isHidden() and box.toPlainText() == ROUTE_WARNING
    win.stamp = "sp3"
    win.on_accept()
    saved = split_opts(parse_config(fixture_kit / "CONFIG.BAT").per_clip["002"])
    assert "--compressed" in saved and "--default-route" not in saved


def test_encode_job_partial_line_buffering(qtbot):
    """Partial lines split across chunks must be buffered and emitted complete."""
    import pytest
    job = EncodeJob(["python"], ffmpeg="x")
    lines = []
    job.line.connect(lines.append)

    class MockProc:
        def __init__(self):
            self.data = b""
        def readAllStandardOutput(self):
            return self.data

    job._proc = MockProc()
    job._proc.data = b"  auto-budget: --stream"
    job._on_output()
    assert lines == []
    job._proc.data = b"-budget 0.72 -> util 0.90 (target 0.90) - 1 probes, 0.1 s\n"
    job._on_output()
    assert len(lines) == 1
    assert "auto-budget" in lines[0]


def test_encode_job_double_start_raises(tmp_path, qtbot):
    """Calling start() while a process is running must raise RuntimeError."""
    import pytest
    job = EncodeJob(_fake_encoder(tmp_path), ffmpeg="x")
    job.start(tmp_path / "in.mp4", tmp_path / "001.vid", [])
    with pytest.raises(RuntimeError, match="already running"):
        job.start(tmp_path / "in.mp4", tmp_path / "002.vid", [])
    with qtbot.waitSignal(job.finished, timeout=15000):
        pass


def test_encode_job_failed_to_start(tmp_path, qtbot):
    """Encoder that doesn't exist must emit finished(-1, {}) with error line
    and clean up any pre-existing tmp files."""
    out = tmp_path / "001.vid"
    tmp_out = out.with_suffix(".vid.tmp")
    tmp_rep = out.with_suffix(".report.tmp")
    tmp_out.write_bytes(b"STALE")
    tmp_rep.write_text("stale")
    job = EncodeJob(["Z:/definitely/missing.exe"], ffmpeg="x")
    lines = []
    job.line.connect(lines.append)
    with qtbot.waitSignal(job.finished, timeout=15000) as blocker:
        job.start(tmp_path / "in.mp4", out, [])
    code, report = blocker.args
    assert code == -1
    assert report == {}
    assert any("ERROR" in line and "failed to start" in line for line in lines)
    assert not tmp_out.exists()
    assert not tmp_rep.exists()
