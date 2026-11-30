"""Encoder resolution (video.ps1's order), stdout status parsing and
BuildReport reading. The QProcess job is added in a later task."""
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

_MB = 1024 * 1024

_AUTO_RE = re.compile(
    r"auto-budget:\s+--stream-budget\s+(\d+(?:\.\d+)?)\s+->\s+util\s+(\d+(?:\.\d+)?)")
_DELTA_RE = re.compile(
    r"delta stats:\s+budget-bound\s+(\d+(?:\.\d+)?)%.*@f(\d+)")
_RETIME_RE = re.compile(r"retime:\s+(.*)")
_SLACK_RE = re.compile(r"tile-slack:\s+(.*)")


def videnc_names():
    return ["videnc.exe"] if sys.platform == "win32" else ["videnc"]


def python_candidates():
    # vidtune's own interpreter first (never a frozen exe), then kitplatform.ps1's order.
    cands = []
    if sys.executable and not getattr(sys, "frozen", False):
        cands.append([sys.executable])
    if sys.platform == "win32":
        return cands + [["py", "-3"], ["python"]]
    return cands + [["python3"], ["python"], [str(Path.home() / "nextdaad-venv" / "bin" / "python3")]]


def resolve_encoder(kit_root, toolsdir, vidtoolsdir=""):
    kit_root = Path(kit_root)
    name = videnc_names()[0]
    cands = [Path(vidtoolsdir or Path(toolsdir, "vidtools"), name),
             kit_root / "tools" / "vidtools" / name]
    if getattr(sys, "frozen", False):
        # the videnc built in the same bundle: previews and encodes agree
        cands.insert(0, Path(sys.executable).with_name(name))
    for exe in cands:
        if not exe.is_absolute():
            exe = kit_root / exe
        if exe.is_file() and exe.stat().st_size > _MB:
            return [str(exe)]
    for cand in python_candidates():
        try:
            r = subprocess.run(cand + ["-c", "import PIL, numpy"],
                               capture_output=True, timeout=30)
            if r.returncode == 0:
                return cand + [str(kit_root / "lib" / "videnc.py")]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def parse_progress_line(line):
    m = _AUTO_RE.search(line)
    if m:
        try:
            return {"kind": "auto-budget", "budget": float(m.group(1)),
                    "util": float(m.group(2))}
        except ValueError:
            return None
    m = _DELTA_RE.search(line)
    if m:
        try:
            return {"kind": "delta-stats", "bound_pct": float(m.group(1)),
                    "peak_frame": int(m.group(2))}
        except ValueError:
            return None
    m = _RETIME_RE.search(line)
    if m:
        return {"kind": "retime", "text": m.group(1)}
    m = _SLACK_RE.search(line)
    if m:
        return {"kind": "tile-slack", "text": m.group(1)}
    return None


_CADENCE_RE = re.compile(r"note: this clip plays at (\d+(?:\.\d+)?) frames a second")


def _is_cadence_note(line):
    """The encoder's even-rate advice, matched against nxv2enc.cadence_note itself."""
    import nxv2enc
    m = _CADENCE_RE.match(line)
    return bool(m) and line == nxv2enc.cadence_note(float(m.group(1)))


def encoder_warnings(lines):
    """The encoder's "warning:" lines, its even-rate advice note and its
    automatic route notes (nxv2enc.ROUTE_NOTES, ROUTE_NOTE_CUTS), verbatim, from a successful
    encode; other notes stay out."""
    from nxv2enc import ROUTE_NOTE_CUTS, ROUTE_NOTES
    out = [l.strip() for l in lines]
    return [l for l in out if l.startswith("warning:")
            or (l.startswith("note:") and (_is_cadence_note(l)
                                           or l.endswith(ROUTE_NOTES + (ROUTE_NOTE_CUTS,))))]


def read_report(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


@dataclass
class MetricsSummary:
    psnr_mean: object = None
    bound_fraction: object = None
    burst_peak_frame: object = None
    stream_budget: object = None
    auto_budget: object = None
    util: object = None
    wire_bytes: object = None
    # sparse clips (report mode "sparse")
    mode: object = None
    frames: object = None
    avg_fps: object = None
    on_time: object = None
    left_out: object = None
    fps: object = None       # the clip's rate (an uncompressed clip's own)


def summarize_report(report):
    # Key names verified against real --report output (probe.json).
    sparse = report.get("mode") == "sparse"
    # all-full: uncompressed meters; its report carries no utilisation or bound share
    allfull = report.get("mode") == "allfull"
    return MetricsSummary(
        mode=report.get("mode"),
        fps=report.get("fps"),
        frames=report.get("frames"),
        avg_fps=report.get("sparse_avg_fps") if sparse else None,
        on_time=report.get("sparse_on_time") if sparse else None,
        left_out=report.get("sparse_left_out") if sparse else None,
        psnr_mean=report.get("mean_psnr"),
        bound_fraction=None if allfull else report.get("bound_fraction"),
        burst_peak_frame=report.get("burst_peak_frame"),
        stream_budget=report.get("stream_budget"),
        auto_budget=report.get("auto_budget"),
        util=None if allfull else report.get("stream_utilization"),
        wire_bytes=report.get("total_bytes"),
    )


class EncodeJob(QObject):
    line = Signal(str)
    progress = Signal(dict)
    finished = Signal(int, dict)

    def __init__(self, encoder_argv, ffmpeg, parent=None):
        super().__init__(parent)
        self._argv = list(encoder_argv)
        self._ffmpeg = str(ffmpeg)
        self._proc = None
        self._tmp_out = None
        self._tmp_rep = None
        self._final_out = None
        self._line_buffer = b""
        self._finished_emitted = False

    def start(self, input_path, output_path, args):
        if self._proc is not None:
            raise RuntimeError("EncodeJob already running")
        self._final_out = Path(output_path)
        self._tmp_out = self._final_out.with_suffix(".vid.tmp")
        self._tmp_rep = self._final_out.with_suffix(".report.tmp")
        argv = (self._argv
                + [str(input_path), str(self._tmp_out),
                   "--ffmpeg", self._ffmpeg]
                + list(args) + ["--report", str(self._tmp_rep)])
        self._line_buffer = b""
        self._finished_emitted = False
        self._proc = QProcess(self)
        self._proc.setProcessChannelMode(QProcess.MergedChannels)
        self._proc.readyReadStandardOutput.connect(self._on_output)
        self._proc.finished.connect(self._on_finished)
        self._proc.errorOccurred.connect(self._on_error)
        self._proc.start(argv[0], argv[1:])

    def cancel(self):
        if self._proc is not None:
            self._proc.kill()

    def _on_output(self):
        chunk = bytes(self._proc.readAllStandardOutput())
        self._line_buffer += chunk
        lines = self._line_buffer.split(b"\n")
        for line_bytes in lines[:-1]:
            line_bytes = line_bytes.rstrip(b"\r")
            raw = line_bytes.decode(errors="replace")
            self.line.emit(raw)
            parsed = parse_progress_line(raw)
            if parsed:
                self.progress.emit(parsed)
        self._line_buffer = lines[-1]

    def _on_error(self, error):
        if error == QProcess.FailedToStart:
            program = self._argv[0] if self._argv else "encoder"
            self.line.emit(f"ERROR: encoder failed to start: {program}")
            self._finalize(-1)

    def _on_finished(self, exit_code, _status):
        if self._line_buffer:
            line_bytes = self._line_buffer.rstrip(b"\r")
            raw = line_bytes.decode(errors="replace")
            self.line.emit(raw)
            parsed = parse_progress_line(raw)
            if parsed:
                self.progress.emit(parsed)
        self._finalize(exit_code)

    def _finalize(self, exit_code):
        if self._finished_emitted:
            return
        self._finished_emitted = True
        report = {}
        if exit_code == 0 and self._tmp_out.is_file():
            self._tmp_out.replace(self._final_out)
            report = read_report(self._tmp_rep)
        else:
            self._tmp_out.unlink(missing_ok=True)
        self._tmp_rep.unlink(missing_ok=True)
        self.finished.emit(exit_code, report)
        self._proc = None
