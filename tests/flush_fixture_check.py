#!/usr/bin/env python3
"""tests/flush_fixture_check.py - compiled-DDB and art checks for the video cache flush pair.

  flush_fixture_check.py DDB ARTDIR

DDB (tests\\test.dsf compiled): verbs FLUSH 137 and KEEP 138 in the vocabulary, and their
process 5 entries (verb, noun _) carry exactly the condacts below: DISPLAY 1, PICTURE 11-28
(FLUSH only), PICTURE 30, LET 140 49, the play-log pair round GFX @140 13, the window on
rows 16-22, DISPLAY 0, MES, ANYKEY, DISPLAY 1, the window back on rows 0-7, DONE.
ARTDIR: 011-028.NX2 full-screen (512 + 320 x 256 bytes, 6 cache banks each) and 030.NX2
320x128 (512 + 320 x 128). Prints one OK line; exits 1 with FAIL: lines.
"""
import sys
from pathlib import Path

FILL = list(range(11, 29))
SHOWN = 30
CLIP = 49
VERBS = {"FLUSH": 137, "KEEP": 138}
# condact numbers (DAAD reference)
DONE, ANYKEY, DISPLAY, CLS, LET, EXTERN, MES, WINDOW, WINAT, PICTURE, GFX, WINSIZE = (
    22, 24, 28, 29, 51, 61, 77, 78, 82, 84, 87, 107)
ANY = None                                     # an argument not pinned (the MES text number)


def expected(fill):
    out = [(DISPLAY, 1)] + [(PICTURE, n) for n in fill] + [(PICTURE, SHOWN), (LET, 140, CLIP)]
    out += [(LET, 250, 17), (EXTERN, 0, 12), (GFX | 0x80, 140, 13), (LET, 250, 16), (EXTERN, 0, 12)]
    out += [(WINDOW, 1), (WINAT, 16, 0), (WINSIZE, 7, 128), (CLS,), (DISPLAY, 0), (MES, ANY),
            (ANYKEY,), (DISPLAY, 1), (WINAT, 0, 0), (WINSIZE, 8, 128), (CLS,), (DONE,)]
    return out


def w16(b, o):
    return b[o] | b[o + 1] << 8


def vocab(b):
    pos, out = w16(b, 0x16), {}
    while b[pos]:
        word = bytes(255 - c for c in b[pos:pos + 5]).decode("latin-1").rstrip()
        out[(word, b[pos + 6])] = b[pos + 5]
        pos += 7
    return out


def entry(b, proc, verb, noun=255):
    tab = w16(b, w16(b, 0x0A) + 2 * proc)
    while b[tab]:
        if b[tab] == verb and b[tab + 1] == noun:
            return w16(b, tab + 2)
        tab += 4
    return None


def main(argv):
    ddb, art = Path(argv[1]).read_bytes(), Path(argv[2])
    fails = []
    voc = vocab(ddb)
    for word, num in VERBS.items():
        if voc.get((word, 0)) != num:
            fails.append(f"vocabulary {word}: verb {voc.get((word, 0))}, expected {num}")
    for word, fill in (("FLUSH", FILL), ("KEEP", [])):
        at = entry(ddb, 5, VERBS[word])
        if at is None:
            fails.append(f"process 5 has no {word} _ entry")
            continue
        want = expected(fill)
        got = list(ddb[at:at + sum(len(c) for c in want)])
        flat = [v for c in want for v in c]   # DRC writes no 0xFF after a closing DONE
        bad = [i for i, (g, x) in enumerate(zip(got, flat)) if x is not ANY and g != x]
        if len(got) != len(flat) or bad:
            i = bad[0] if bad else len(got)
            fails.append(f"{word} condacts differ at byte {i}: {got[max(0, i - 3):i + 4]} "
                         f"expected {flat[max(0, i - 3):i + 4]}")
    for n in FILL + [SHOWN]:
        f = art / f"{n:03d}.NX2"
        want = 512 + 320 * (256 if n in FILL else 128)
        if not f.is_file():
            fails.append(f"{f.name} missing")
        elif f.stat().st_size != want:
            fails.append(f"{f.name} is {f.stat().st_size} bytes, expected {want}")
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print(f"OK flush pair: FLUSH {len(FILL)} fill pictures {FILL[0]:03d}-{FILL[-1]:03d} + "
          f"{SHOWN:03d}, KEEP {SHOWN:03d}, clip {CLIP:03d}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
