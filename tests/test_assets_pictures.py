"""assets.ps1 -Stage Pictures with two files for one picture number: two names of one
form (001.NX2 and 1.NX2) or two PNGs are refused; several forms stage the one the
interpreter loads first, and a PNG wins over a ready-made picture, each with a note
naming the files set aside."""
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LIB = REPO / "authoring-kit" / "lib"
GFX = REPO / "tools" / "gfx2next" / "gfx2next.exe"
PS = shutil.which("pwsh") or shutil.which("powershell")
pytestmark = pytest.mark.skipif(PS is None or sys.platform != "win32",
                                reason="assets.ps1 needs Windows PowerShell")


def _png(path, w, h):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\0" + bytes(w) for _ in range(h))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
                     + chunk(b"PLTE", bytes(768)) + chunk(b"IDAT", zlib.compress(raw))
                     + chunk(b"IEND", b""))


def _stage(tmp, files, gfx=None):
    """(exit code, the ERROR and note lines, all output) of assets.ps1 -Stage Pictures
    over tmp\\IMAGES holding files (name -> bytes, or (w, h) for a PNG)."""
    (tmp / "lib").mkdir()
    for f in ("assets.ps1", "kitplatform.ps1", "palcheck.ps1"):
        shutil.copy(LIB / f, tmp / "lib" / f)
    (tmp / "IMAGES").mkdir()
    (tmp / "DATA").mkdir()
    for name, data in files.items():
        if isinstance(data, tuple):
            _png(tmp / "IMAGES" / name, *data)
        else:
            (tmp / "IMAGES" / name).write_bytes(data)
    if gfx is None:
        gfx = tmp / "gfx.exe"            # never run: no PNG to convert
        gfx.write_bytes(b"x")
    cmd = (f"& '{tmp / 'lib' / 'assets.ps1'}' -Stage Pictures -Gfx '{gfx}' -Src '{tmp}' "
           f"-Data '{tmp / 'DATA'}'; exit $LASTEXITCODE")
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       cwd=tmp, capture_output=True, text=True, timeout=300)
    lines = [l.strip() for l in r.stdout.splitlines()]
    return r.returncode, [l for l in lines if l.startswith(("ERROR", "note:"))], r.stdout + r.stderr


@pytest.mark.parametrize("files, line", [
    ({"001.NX2": b"A", "1.NX2": b"B"},
     "ERROR: picture 001 has more than one source in IMAGES (001.NX2 and 1.NX2) - keep one of them"),
    ({"001.NXI.ZX0": b"A", "01.NXI.ZX0": b"B", "002.NXI": b"C"},
     "ERROR: picture 001 has more than one source in IMAGES (001.NXI.ZX0 and 01.NXI.ZX0) - keep "
     "one of them"),
])
def test_two_names_of_one_form_are_refused(tmp_path, files, line):
    code, out, text = _stage(tmp_path, files)
    assert code == 1 and out == [line], text
    assert not list((tmp_path / "DATA").iterdir())


def test_two_pngs_for_one_number_are_refused(tmp_path):
    files = {"001.png": (320, 8), "room1.png": (320, 8)}
    code, out, text = _stage(tmp_path, files)
    assert code == 1 and out == ["ERROR: picture 001 has more than one source in IMAGES "
                                 "(001.png and room1.png) - keep one of them"], text
    assert not list((tmp_path / "DATA").iterdir())


def test_several_forms_stage_the_first_with_a_note(tmp_path):
    code, out, text = _stage(tmp_path, {"001.NXI": b"I", "1.NX2": b"X", "002.N2Z": b"Z"})
    assert code == 0, text
    assert out == ["note: picture 001: 1.NX2 is used and 001.NXI is set aside - the interpreter "
                   "loads that form first"], text
    assert (tmp_path / "DATA" / "001.NX2").read_bytes() == b"X"
    assert not (tmp_path / "DATA" / "001.NXI").exists()
    assert (tmp_path / "DATA" / "002.N2Z").read_bytes() == b"Z"


@pytest.mark.skipif(not GFX.is_file(), reason="needs the repo's gfx2next")
def test_png_wins_over_a_ready_made_picture_with_a_note(tmp_path):
    files = {"001.png": (320, 8), "001.NX2": b"MINE", "1.NXI": b"MINE2"}
    code, out, text = _stage(tmp_path, files, gfx=GFX)
    assert code == 0, text
    assert out == ["note: picture 001: 001.png is used and 001.NX2 and 1.NXI are set aside - "
                   "a PNG wins over a ready-made picture"], text
    assert (tmp_path / "DATA" / "001.NX2").read_bytes() != b"MINE"      # the PNG's conversion
    assert not (tmp_path / "DATA" / "001.NXI").exists()
