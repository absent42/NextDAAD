"""Host tests for the sparse frame reference (tests/sparse_proto.py).

Run its test_* functions with pytest: python -m pytest tests/sparse_proto_test.py
"""
import numpy as np

PAGE = 8192


def _sp():
    import sparse_proto
    return sparse_proto


def _surfaces():
    return np.zeros((320, 256), np.uint8), np.zeros((320, 256), np.uint8)


def _set(surface, addr, value):
    surface.reshape(-1)[addr] = value


def _ops_of(plan):
    for ch in plan.chunks:
        yield ch, [op for op in ch.ops]


FORMS = ("abs", "rel", "relq")
LIST_CAP = {"abs": 170, "rel": 256, "relq": 256}
READ_MAX = {"abs": 255, "rel": 255, "relq": 127}


def _round(sp, prev, tgt, form, **kw):
    plan = sp.plan_frame(prev, tgt, form=form, **kw)
    return plan, sp.apply_frame(prev, sp.frame_bytes(plan), form=form)


def test_round_trip():
    sp = _sp()
    for form in FORMS:
        for kind in ("tiny", "big"):
            prev, tgt = sp.synthetic(kind)
            assert not np.array_equal(prev, tgt), kind
            _, out = _round(sp, prev, tgt, form)
            assert np.array_equal(out, tgt), (form, kind)
    # rel: skips of 256 and more, a page end met exactly, the last page's last byte
    prev, tgt = _surfaces()
    for a in (3, 3 + 256, 65000, PAGE - 4, PAGE, 10 * PAGE - 1):
        _set(tgt, a, 1)
    flat = tgt.reshape(-1)
    flat[2 * PAGE - 300:2 * PAGE + 300] = 2      # a run split at the page end
    for form in ("rel", "relq"):
        plan, out = _round(sp, prev, tgt, form)
        assert np.array_equal(out, tgt), form
        assert any(op[0] == "skip256" for ch in plan.chunks for op in ch.ops)


def test_layout():
    sp = _sp()
    for form in FORMS:
        for kind in ("tiny", "big"):
            prev, tgt = sp.synthetic(kind)
            plan = sp.plan_frame(prev, tgt, form=form)
            assert plan.form == form and plan.list_sectors == len(plan.chunks)
            last = len(plan.chunks) - 1
            dst = 0
            for i, (ch, ops) in enumerate(_ops_of(plan)):
                assert len(ops) <= LIST_CAP[form], (form, kind, i, len(ops))
                assert len(sp.encode_chunk(ops, form)) == 512
                assert len(ch.pixels) % 512 == 0 and ch.pixels
                assert ops[-1] == (("end",) if i == last else ("chunk",))
                total = 0
                for op in ops:
                    if op[0] == "read" and form == "abs":
                        _, off, n = op
                        assert 1 <= n <= 255 and 0 <= off and off + n <= PAGE, op
                        total += n
                    elif op[0] == "read":
                        _, skip, n = op
                        assert 1 <= n <= READ_MAX[form] and 0 <= skip <= 255, op
                        dst += skip
                        assert dst % PAGE + n <= PAGE and dst + n <= PAGE * 10, op
                        dst += n
                        total += n
                    elif op[0] == "skip256":
                        assert form != "abs" and 1 <= op[1] <= 252, op
                        dst += op[1] * 256
                if i != last:
                    assert total == len(ch.pixels), (form, kind, i)
                else:
                    assert total <= len(ch.pixels)
            fb = sp.frame_bytes(plan)
            assert len(fb) == 512 * (plan.list_sectors + plan.pixel_sectors)


def test_gap():
    sp = _sp()
    for form in FORMS:
        for dist, want in ((8, 1), (9, 2)):
            prev, tgt = _surfaces()
            _set(tgt, 1000, 7)
            _set(tgt, 1000 + dist, 9)
            plan, out = _round(sp, prev, tgt, form, gap=8)
            assert plan.entries == want, (form, dist, plan.entries)
            assert np.array_equal(out, tgt)


def test_cap():
    sp = _sp()
    prev, tgt = _surfaces()
    flat = tgt.reshape(-1)
    base = 3 * PAGE                      # columns 96..127
    flat[base:base + PAGE:3] = 0xA5
    for form in FORMS:
        plan, out = _round(sp, prev, tgt, form, gap=0)
        assert plan.widened > 0, form
        for ch in plan.chunks:
            assert len(ch.ops) <= LIST_CAP[form]
        assert np.array_equal(out, tgt)


def _list(ops_bytes):
    b = bytes(ops_bytes)
    return b + bytes(512 - len(b))


def test_reference_refuses():
    sp = _sp()
    prev, _ = _surfaces()
    pix = bytes(512)
    cases = {
        ("abs", "page end"): _list([5, 8190 & 255, 8190 >> 8, 0, 0, 0]) + pix,
        ("abs", "11th page"): _list([0, 1, 0] * 10 + [0, 0, 0]) + pix,
        ("abs", "no terminator"): bytes([3, 0, 0] * 170 + [0xFF, 0xFF]) + pix,
        # rel: 31 x 256 + 254 + 5 crosses a page end; 2 x 252 x 256 is past page 9; 256 reads
        ("rel", "page end"): _list([34, 0, 254, 5, 0, 0]) + pix,
        ("rel", "past the last page"): _list([255, 0, 255, 0, 0, 1, 0, 0]) + pix,
        ("rel", "no terminator"): bytes([0, 2] * 256) + pix,
        # relq: the same with j bytes, an odd j, j = 0 is a control op
        ("relq", "page end"): _list([34, 0, 254, 256 - 10, 0, 0]) + pix,
        ("relq", "past the last page"): _list([255, 0, 255, 0, 0, 254, 0, 0]) + pix,
        ("relq", "no terminator"): bytes([0, 252] * 256) + pix,
        ("relq", "odd j"): _list([0, 0x81, 0, 0]) + pix,
    }
    for (form, name), fb in cases.items():
        try:
            sp.apply_frame(prev, fb, form=form)
        except ValueError:
            continue
        raise AssertionError(f"{form} {name}: accepted")


def test_pick_pairs():
    sp = _sp()
    counts = [5, 50, 10, 20, 30, 40, 1000, 60, 70, 80, 90, 0, 100]
    cut = [False] * len(counts)
    cut[6] = cut[11] = True
    got = sp.pick_pairs(counts, cut)
    assert got == {"light": 2, "typical": 1, "worst": 12}, got
    assert not any(cut[i] for i in got.values())


def _small_pair(seed, runs):
    rng = np.random.default_rng(seed)
    prev = rng.integers(0, 256, (320, 256), dtype=np.uint8)
    tgt = prev.copy()
    for s in rng.choice(81920 // 64, runs, replace=False) * 64:
        tgt.reshape(-1)[s:s + 9] ^= 0x5A
    return prev, tgt


def test_bench_clip_layout():
    # Every RS1 sum and timed row finds its bytes at its offset in the built clip, walked
    # here from the table alone: a sum row is prev as one raw frame (silent sound, tag 0,
    # 160 pixel sectors) then the frame once; a timed row the frame reps times. The frames
    # are Format lists (page ops), and every frame slot in the clip decodes to its target.
    import pathlib
    import sys
    import tempfile
    import nxv2_bench_rows as bench
    import sparse_bench_clip as sbc
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "authoring-kit" / "lib"))
    import nxv2enc as enc
    import nxv2sparse as sps
    sp = _sp()
    pairs = {"1": _small_pair(1, 40), "2": _small_pair(2, 300), "3": _small_pair(3, 5),
             "4": _small_pair(4, 90), "Y": sp.synthetic("tiny"), "G": sp.synthetic("big")}
    reps = {r[0]: 2 + i % 3 for i, r in enumerate(bench.SESSION_TABLES["RS1"]) if r[1] == "sptim"}
    plans = {s: sps.plan_picture(*pairs[s], page_ops=True) for s in pairs}
    fbs = {s: sps.picture_bytes(p) for s, p in plans.items()}
    last_page = {s: int(np.flatnonzero(pairs[s][0] != pairs[s][1])[-1]) // PAGE for s in pairs}
    assert {s: p.page_ops for s, p in plans.items()} == last_page and last_page["2"] == 9, last_page
    assert {s: sbc.plan(pairs[s]).page_ops for s in pairs} == {s: p.page_ops for s, p in plans.items()}

    def decodes(data, pos, slot, what):
        # The clip's own bytes through the Format decoder: no refusal, the target, its length.
        prev, tgt = pairs[slot]
        try:
            surf, used = sps.walk_picture(prev, data[pos:], page_ops=True)
        except ValueError as e:
            raise AssertionError((what, slot, str(e)))
        assert np.array_equal(surf, tgt) and used == len(fbs[slot]), (what, slot, used)

    for sound, ch in (("stereo", 2), ("mono", 1)):
        _rate, _n, _real, padded = enc.audio_layout(25, ch, raw=True)
        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td) / "b.vid"
            sbc.build_clip(pairs, sound, out, reps=reps)
            data = out.read_bytes()
        hdr = enc.unpack_header(data[:512])
        assert (hdr["channels"], hdr["flags"]) == (ch, enc.FLAG_DELTA_STREAM | enc.FLAG_DIRECT_SERVE
                                                    | enc.FLAG_RAW), hdr
        pos = 512
        for tag, kind, param, _reps, _thr, _strm in bench.SESSION_TABLES["RS1"]:
            if kind not in ("spsum", "sptim"):
                continue
            assert param == 1, tag
            fb = fbs[tag[1]]
            if kind == "spsum":
                prev = pairs[tag[1]][0]
                raw = bytes([128]) * (padded - 1) + b"\0" + prev.tobytes()
                assert data[pos:pos + len(raw)] == raw, (sound, tag, "raw frame")
                pos += len(raw)
                assert data[pos:pos + len(fb)] == fb, (sound, tag, "frame")
                decodes(data, pos, tag[1], (sound, tag))
                pos += len(fb)
            else:
                n = reps[tag]
                for k in range(n):
                    assert data[pos:pos + len(fb)] == fb, (sound, tag, "rep", k)
                    decodes(data, pos, tag[1], (sound, tag, k))
                    pos += len(fb)
        assert len(data) - pos >= bench.NXB_RW_MIN * 512 and len(data) % 512 == 0, (sound, len(data) - pos)
    sums = sbc.sums_of(pairs)
    assert sums == {f"S{s}QU": int(pairs[s][1].sum()) & 0xFFFF for s in pairs}, sums


CASES = [
    (1, "round trip", test_round_trip),
    (2, "layout", test_layout),
    (3, "gap", test_gap),
    (4, "cap", test_cap),
    (5, "reference refuses", test_reference_refuses),
    (6, "pick pairs", test_pick_pairs),
    (7, "bench clip layout", test_bench_clip_layout),
]
