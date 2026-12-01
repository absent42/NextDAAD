import pytest

from vidtune.configwrite import (ConfigConflict, config_stamp, write_sidecar,
                                 write_vidopts_line)
from vidtune.kitmodel import arg_hash, parse_config

CFG, LOC = "CONFIG.BAT", "CONFIG.local.BAT"


def test_creates_local_and_leaves_config_untouched(fixture_kit):
    before = (fixture_kit / CFG).read_bytes()
    write_vidopts_line(fixture_kit / CFG, "005", "--direct")
    assert (fixture_kit / CFG).read_bytes() == before
    loc = (fixture_kit / LOC).read_bytes()
    assert loc.endswith(b"SET VIDOPTS_005=--direct\r\n") and b"\r\n\r\n" not in loc
    assert parse_config(fixture_kit / CFG).per_clip["005"] == "--direct"
    assert not (fixture_kit / "CONFIG.local.BAT.bak").exists()


def test_override_of_config_line_goes_local(fixture_kit):
    write_vidopts_line(fixture_kit / CFG, "002", "--shape scope")
    assert b"--shape 16:9" in (fixture_kit / CFG).read_bytes()
    assert parse_config(fixture_kit / CFG).per_clip["002"] == "--shape scope"


def test_reset_of_config_value_writes_empty_mask(fixture_kit):
    write_vidopts_line(fixture_kit / CFG, "002", "")
    assert b"SET VIDOPTS_002=\r\n" in (fixture_kit / LOC).read_bytes()
    assert "002" not in parse_config(fixture_kit / CFG).per_clip


def test_reset_of_local_only_value_deletes_line(fixture_kit):
    write_vidopts_line(fixture_kit / CFG, "005", "--direct")
    write_vidopts_line(fixture_kit / CFG, "005", "")
    assert b"VIDOPTS_005" not in (fixture_kit / LOC).read_bytes()


def test_value_equal_to_config_writes_no_duplicate(fixture_kit):
    # Revert of an Auto-marked clip whose VIDOPTS comes from CONFIG.BAT
    (fixture_kit / LOC).write_bytes(b"SET VIDAUTO_002=accepted\r\n")
    write_vidopts_line(fixture_kit / CFG, "002", "--shape 16:9")
    assert (fixture_kit / LOC).read_bytes() == b""
    cfg = parse_config(fixture_kit / CFG)
    assert cfg.per_clip["002"] == "--shape 16:9" and "002" not in cfg.auto_accepted


def test_reset_with_nothing_anywhere_creates_no_file(fixture_kit):
    write_vidopts_line(fixture_kit / CFG, "009", "")
    assert not (fixture_kit / LOC).exists()


def test_existing_local_preserved_lf_no_trailing_newline(fixture_kit):
    (fixture_kit / LOC).write_bytes(b"SET RUN=0\nSET TOOLSDIR=..\\tools")
    write_vidopts_line(fixture_kit / CFG, "005", "--direct")
    got = (fixture_kit / LOC).read_bytes()
    assert got.startswith(b"SET RUN=0\nSET TOOLSDIR=..\\tools\n")
    assert b"SET VIDOPTS_005=--direct" in got and b"\r" not in got
    assert (fixture_kit / "CONFIG.local.BAT.bak").read_bytes() == b"SET RUN=0\nSET TOOLSDIR=..\\tools"


def test_stamp_conflict_refused_on_either_file(fixture_kit):
    stamp = config_stamp(fixture_kit / CFG)
    (fixture_kit / LOC).write_bytes(b"SET RUN=0\r\n")   # appears after load
    with pytest.raises(ConfigConflict):
        write_vidopts_line(fixture_kit / CFG, "005", "--direct", expected_stamp=stamp)
    assert b"VIDOPTS_005" not in (fixture_kit / LOC).read_bytes()


def test_write_sidecar(tmp_path):
    sc = tmp_path / "003.vid.args"
    write_sidecar(sc, "pal9k", ["--direct"])
    assert sc.read_bytes() == arg_hash("pal9k", ["--direct"]).encode()  # no newline
    src = tmp_path / "003.mp4"
    src.write_bytes(b"12345")
    write_sidecar(sc, "pal9k", ["--direct"], src)
    assert sc.read_bytes() == (arg_hash("pal9k", ["--direct"]) + " 5").encode()


def test_insert_with_no_vidopts_anchor(tmp_path):
    """Existing local without VIDOPTS lines gains the new line at the end."""
    cfg = tmp_path / CFG
    cfg.write_bytes(b"@echo off\r\n")
    loc = tmp_path / LOC
    original = b"@echo off\r\nSET RUN=0\r\n"
    loc.write_bytes(original)

    write_vidopts_line(cfg, "005", "--direct")

    assert loc.read_bytes() == original + b"SET VIDOPTS_005=--direct\r\n"
    assert parse_config(cfg).per_clip["005"] == "--direct"


def test_noop_reset_verifies_readback(fixture_kit, monkeypatch):
    import vidtune.configwrite as cw
    monkeypatch.setattr(cw, "parse_config", _lying_parse(cw.parse_config))
    with pytest.raises(RuntimeError):
        write_vidopts_line(fixture_kit / CFG, "009", "")


def _lying_parse(real):
    def parse(*a, **k):
        cfg = real(*a, **k)
        if k.get("local_path") is None:
            cfg.per_clip["009"] = "--ghost"
        return cfg
    return parse


def test_quoted_local_line_replaced(fixture_kit):
    (fixture_kit / LOC).write_bytes(b'SET "VIDOPTS_005=--old"\r\n')
    write_vidopts_line(fixture_kit / CFG, "005", "--direct")
    assert (fixture_kit / LOC).read_bytes() == b"SET VIDOPTS_005=--direct\r\n"
    assert parse_config(fixture_kit / CFG).per_clip["005"] == "--direct"


def test_quoted_local_only_reset_removes_it(fixture_kit):
    (fixture_kit / LOC).write_bytes(b'@echo off\r\nSET "VIDOPTS_005=--old"\r\n')
    write_vidopts_line(fixture_kit / CFG, "005", "")
    assert b"VIDOPTS_005" not in (fixture_kit / LOC).read_bytes()
    assert "005" not in parse_config(fixture_kit / CFG).per_clip


def test_mixed_eol_reset_and_replace(fixture_kit):
    (fixture_kit / LOC).write_bytes(b"SET RUN=0\nSET VIDOPTS_005=--direct\r\n")
    write_vidopts_line(fixture_kit / CFG, "005", "--shape scope")
    assert (fixture_kit / LOC).read_bytes() == \
        b"SET RUN=0\nSET VIDOPTS_005=--shape scope\r\n"
    write_vidopts_line(fixture_kit / CFG, "005", "")
    assert (fixture_kit / LOC).read_bytes() == b"SET RUN=0\n"
    assert "005" not in parse_config(fixture_kit / CFG).per_clip


def test_stamp_conflict_when_config_changes(fixture_kit):
    import os
    stamp = config_stamp(fixture_kit / CFG)
    st = (fixture_kit / CFG).stat()
    os.utime(fixture_kit / CFG, (st.st_atime, st.st_mtime + 10))
    with pytest.raises(ConfigConflict):
        write_vidopts_line(fixture_kit / CFG, "005", "--direct", expected_stamp=stamp)
    assert not (fixture_kit / LOC).exists()


def test_atomic_write_failure_keeps_original(fixture_kit, monkeypatch):
    import os
    import vidtune.configwrite as cw
    loc = fixture_kit / LOC
    original = b"@echo off\r\nSET VIDOPTS_005=--old\r\n"
    loc.write_bytes(original)

    def boom(*a, **k):
        raise OSError("replace failed")
    monkeypatch.setattr(cw.os, "replace", boom)
    with pytest.raises(OSError):
        write_vidopts_line(fixture_kit / CFG, "005", "--direct")
    assert loc.read_bytes() == original
    assert not list(fixture_kit.glob("*.tmp"))


def test_zero_byte_local_gets_crlf_and_no_header(fixture_kit):
    before = (fixture_kit / CFG).read_bytes()
    (fixture_kit / LOC).write_bytes(b"")
    write_vidopts_line(fixture_kit / CFG, "005", "--direct")
    assert (fixture_kit / LOC).read_bytes() == b"SET VIDOPTS_005=--direct\r\n"
    assert (fixture_kit / CFG).read_bytes() == before


def _wrong_read(real):
    def parse(*a, **k):
        cfg = real(*a, **k)
        if k.get("local_path") is None:
            cfg.per_clip["005"] = "--ghost"
        return cfg
    return parse


def test_verify_error_created_this_call(fixture_kit, monkeypatch):
    import vidtune.configwrite as cw
    monkeypatch.setattr(cw, "parse_config", _wrong_read(cw.parse_config))
    with pytest.raises(RuntimeError) as ei:
        write_vidopts_line(fixture_kit / CFG, "005", "--direct")
    msg = str(ei.value)
    assert "delete the new CONFIG.local.BAT" in msg and ".bak" not in msg


def test_verify_error_with_bak(fixture_kit, monkeypatch):
    import vidtune.configwrite as cw
    (fixture_kit / LOC).write_bytes(b"SET VIDOPTS_005=--old\r\n")
    monkeypatch.setattr(cw, "parse_config", _wrong_read(cw.parse_config))
    with pytest.raises(RuntimeError, match="restore from CONFIG.local.BAT.bak"):
        write_vidopts_line(fixture_kit / CFG, "005", "--direct")


def test_write_to_game_cfg(game_kit):
    gcfg = game_kit / "MYGAME2" / "MYGAME2.CFG"
    write_vidopts_line(game_kit / CFG, "001", "--direct", target_path=gcfg)
    assert b"SET VIDOPTS_001=--direct\r\n" in gcfg.read_bytes()
    assert not (game_kit / LOC).exists()
    assert parse_config(game_kit / CFG, game_cfg=gcfg).per_clip["001"] == "--direct"


def test_starter_protected(fixture_kit):
    from vidtune.configwrite import StarterProtected
    s = fixture_kit / "STARTER"
    s.mkdir()
    scfg = s / "STARTER.CFG"
    before = b"@echo off\r\nSET VIDFPS=\r\n"
    scfg.write_bytes(before)
    with pytest.raises(StarterProtected):
        write_vidopts_line(fixture_kit / CFG, "001", "--direct", target_path=scfg)
    assert scfg.read_bytes() == before
    assert not (fixture_kit / LOC).exists()
    assert not list(s.glob("*.bak")) and not list(s.glob("*.tmp"))


def test_starter_protected_any_case(fixture_kit):
    from vidtune.configwrite import StarterProtected, check_starter
    s = fixture_kit / "starter"
    s.mkdir()
    scfg = s / "starter.cfg"
    with pytest.raises(StarterProtected):
        write_vidopts_line(fixture_kit / CFG, "001", "--direct", target_path=scfg)
    assert not scfg.exists()
    with pytest.raises(StarterProtected):
        check_starter(fixture_kit / CFG, s / "VIDEO" / "001.vid")
    check_starter(fixture_kit / CFG, fixture_kit / "MYGAME" / "VIDEO" / "001.vid")


def test_stamp_covers_game_cfg(game_kit):
    import os
    gcfg = game_kit / "MYGAME2" / "MYGAME2.CFG"
    stamp = config_stamp(game_kit / CFG, game_cfg=gcfg)
    st = gcfg.stat()
    os.utime(gcfg, (st.st_atime, st.st_mtime + 10))
    assert config_stamp(game_kit / CFG, game_cfg=gcfg) != stamp
    with pytest.raises(ConfigConflict):
        write_vidopts_line(game_kit / CFG, "001", "--direct",
                           expected_stamp=stamp, target_path=gcfg)


def test_local_override_refused(game_kit):
    from vidtune.configwrite import LocalOverride
    gcfg = game_kit / "MYGAME2" / "MYGAME2.CFG"
    loc = game_kit / LOC
    loc.write_bytes(b"@echo off\r\nSET VIDOPTS_001=\r\n")   # empty still masks
    before_g, before_l = gcfg.read_bytes(), loc.read_bytes()
    with pytest.raises(LocalOverride) as ei:
        write_vidopts_line(game_kit / CFG, "001", "--direct", target_path=gcfg)
    assert str(ei.value) == ("VIDOPTS_001 in CONFIG.local.BAT overrides "
                             "MYGAME2.CFG - move that line into MYGAME2.CFG, "
                             "then accept again.")
    assert gcfg.read_bytes() == before_g and loc.read_bytes() == before_l
    for d in (game_kit, game_kit / "MYGAME2"):
        assert not list(d.glob("*.bak")) and not list(d.glob("*.tmp"))


def test_local_other_clip_does_not_block(game_kit):
    gcfg = game_kit / "MYGAME2" / "MYGAME2.CFG"
    (game_kit / LOC).write_bytes(b"SET VIDOPTS_0010=x\r\nSET VIDOPTS_002=--direct\r\n")
    write_vidopts_line(game_kit / CFG, "001", "--direct", target_path=gcfg)
    assert b"SET VIDOPTS_001=--direct" in gcfg.read_bytes()
