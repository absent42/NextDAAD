"""Host tests for the sparse frame reference (tests/sparse_proto.py).

python .superpowers/run_named.py sparse_proto_test "*"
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


def test_round_trip():
    sp = _sp()
    for kind in ("tiny", "big"):
        prev, tgt = sp.synthetic(kind)
        assert not np.array_equal(prev, tgt), kind
        out = sp.apply_frame(prev, sp.frame_bytes(sp.plan_frame(prev, tgt)))
        assert np.array_equal(out, tgt), kind


def test_layout():
    sp = _sp()
    for kind in ("tiny", "big"):
        prev, tgt = sp.synthetic(kind)
        plan = sp.plan_frame(prev, tgt)
        assert plan.list_sectors == len(plan.chunks)
        last = len(plan.chunks) - 1
        for i, (ch, ops) in enumerate(_ops_of(plan)):
            assert len(ops) <= 170, (kind, i, len(ops))
            assert len(sp.encode_chunk(ops)) == 512
            assert len(ch.pixels) % 512 == 0 and ch.pixels
            assert ops[-1] == (("end",) if i == last else ("chunk",))
            total = 0
            for op in ops:
                if op[0] == "read":
                    _, off, n = op
                    assert 1 <= n <= 255 and 0 <= off and off + n <= PAGE, op
                    total += n
            if i != last:
                assert total == len(ch.pixels), (kind, i)
            else:
                assert total <= len(ch.pixels)
        fb = sp.frame_bytes(plan)
        assert len(fb) == 512 * (plan.list_sectors + plan.pixel_sectors)


def test_gap():
    sp = _sp()
    for dist, want in ((8, 1), (9, 2)):
        prev, tgt = _surfaces()
        _set(tgt, 1000, 7)
        _set(tgt, 1000 + dist, 9)
        plan = sp.plan_frame(prev, tgt, gap=8)
        assert plan.entries == want, (dist, plan.entries)
        assert np.array_equal(sp.apply_frame(prev, sp.frame_bytes(plan)), tgt)


def test_cap():
    sp = _sp()
    prev, tgt = _surfaces()
    flat = tgt.reshape(-1)
    base = 3 * PAGE                      # columns 96..127
    flat[base:base + PAGE:3] = 0xA5
    plan = sp.plan_frame(prev, tgt, gap=0)
    assert plan.widened > 0
    for ch in plan.chunks:
        assert len(ch.ops) <= 170
    assert np.array_equal(sp.apply_frame(prev, sp.frame_bytes(plan)), tgt)


def _list(ops_bytes):
    b = bytes(ops_bytes)
    return b + bytes(512 - len(b))


def test_reference_refuses():
    sp = _sp()
    prev, _ = _surfaces()
    pix = bytes(512)
    cases = {
        "page end": _list([5, 8190 & 255, 8190 >> 8, 0, 0, 0]) + pix,
        "11th page": _list([0, 1, 0] * 10 + [0, 0, 0]) + pix,
        "no terminator": bytes([3, 0, 0] * 170 + [0xFF, 0xFF]) + pix,
    }
    for name, fb in cases.items():
        try:
            sp.apply_frame(prev, fb)
        except ValueError:
            continue
        raise AssertionError(f"{name}: accepted")


def test_pick_pairs():
    sp = _sp()
    counts = [5, 50, 10, 20, 30, 40, 1000, 60, 70, 80, 90, 0, 100]
    cut = [False] * len(counts)
    cut[6] = cut[11] = True
    got = sp.pick_pairs(counts, cut)
    assert got == {"light": 2, "typical": 1, "worst": 12}, got
    assert not any(cut[i] for i in got.values())


CASES = [
    (1, "round trip", test_round_trip),
    (2, "layout", test_layout),
    (3, "gap", test_gap),
    (4, "cap", test_cap),
    (5, "reference refuses", test_reference_refuses),
    (6, "pick pairs", test_pick_pairs),
]
