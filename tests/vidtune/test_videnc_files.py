"""videnc's files: a read or probe failure is not reported as a write failure;
--report goes through a temporary name and lands only after the clip."""
import errno
import json
from types import SimpleNamespace

import pytest

import nxv2enc
import videnc

BANNER = "  Stream #0:0: Video: h264, yuv420p, 320x192, 25 fps, 25 tbr\n"


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    src, ff = tmp_path / "001.mp4", tmp_path / "ffmpeg.exe"
    src.write_bytes(b"x")
    ff.write_bytes(b"x")
    monkeypatch.setattr(videnc, "_probe_stderr", lambda *a, **k: BANNER)

    def go(encode, *extra):
        monkeypatch.setattr(nxv2enc, "encode", encode)
        out = tmp_path / "001.vid"
        argv = ["videnc", str(src), str(out), "--ffmpeg", str(ff), "--direct", "--fps", "25",
                "--shape", "320x192", *extra]
        try:
            videnc.main(argv)
            return None
        except SystemExit as e:
            return str(e)
    return go


def _report():
    return SimpleNamespace(mode="allfull", sparse_sound="stereo", fps=25.0, sparse_left_out=0,
                           keyframes=1, total_bytes=512, frames=1, mean_psnr=30.0,
                           worst_psnr=30.0, seconds_per_mb=1.0)


def test_read_failure_is_not_a_write_failure(run, tmp_path):
    def enc(src, part, **k):
        raise OSError(errno.ENOENT, "No such file or directory", src)
    said = run(enc)
    assert said.startswith("error: ") and "cannot write" not in said and "001.mp4" in said


def test_full_disk_is_a_write_failure(run, tmp_path):
    def enc(src, part, **k):
        raise OSError(errno.ENOSPC, "No space left on device")
    assert run(enc) == f"error: cannot write {tmp_path / '001.vid'}: No space left on device"


def test_report_lands_after_the_clip(run, tmp_path):
    rp = tmp_path / "001.json"
    seen = {}

    def enc(src, part, report_path=None, **k):
        seen["report_path"] = report_path
        open(part, "wb").write(b"VID")
        open(report_path, "w").write(json.dumps({"ok": 1}))
        return _report()
    assert run(enc, "--report", str(rp)) is None
    assert seen["report_path"] == str(rp) + ".part"
    assert json.loads(rp.read_text()) == {"ok": 1}
    assert not (tmp_path / "001.json.part").exists() and (tmp_path / "001.vid").is_file()


def test_no_report_when_the_clip_is_not_written(run, tmp_path, monkeypatch):
    rp = tmp_path / "001.json"

    def enc(src, part, report_path=None, **k):
        open(report_path, "w").write("{}")
        raise OSError(errno.ENOSPC, "No space left on device")
    assert run(enc, "--report", str(rp)).startswith("error: cannot write")
    assert not rp.exists() and not (tmp_path / "001.json.part").exists()
