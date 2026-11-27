import pytest

from vidtune.kitmodel import KitConfig
from vidtune.settingsmodel import (VidprofileUnsupported, build_arg_vector,
                                   deviations, effective_settings, parse_opts,
                                   retired_options, split_opts)


def cfg(**kw):
    return KitConfig(**kw)


# --- build_arg_vector: fixture table lifted from video.ps1's rules ---

def test_argvec_all_blank_is_empty():
    assert build_arg_vector(cfg(), "001") == []


def test_argvec_preset_shape():
    assert build_arg_vector(cfg(vid_aspect="16:9"), "001") == ["--shape", "16:9"]


def test_argvec_explicit_wxh():
    assert build_arg_vector(cfg(vid_aspect="320x150"), "001") == ["--shape", "320x150"]


def test_argvec_bare_aspect_comma_locale():
    assert build_arg_vector(cfg(vid_aspect="2,35"), "001") == ["--aspect", "2.35"]


def test_argvec_fps_and_opts_order():
    c = cfg(vid_aspect="scope", vid_fps="20", vid_opts="--direct",
            per_clip={"003": "--dither 0.3"})
    assert build_arg_vector(c, "003") == [
        "--shape", "scope", "--fps", "20", "--direct", "--dither", "0.3"]


# --- options of the old compressed format, and the 256 screen ---

def test_argvec_drops_old_compressed_options():
    c = cfg(vid_opts="--kf-cadence 2 --no-merge",
            per_clip={"003": "--tile-slack 0.5 --dither 0 --byte-cap 0.5 "
                             "--stream-budget 0.7 --budget-target 0.8"})
    assert build_arg_vector(c, "003") == ["--dither", "0"]
    assert retired_options(c, "003") == [
        "--kf-cadence 2", "--no-merge", "--tile-slack 0.5", "--byte-cap 0.5",
        "--stream-budget 0.7", "--budget-target 0.8"]
    assert retired_options(cfg(), "003") == []


def test_argvec_256_screen_compressed_shape_goes_uncompressed():
    for shape in ("classic", "classic-wide", "256x192", "256x100"):
        c = cfg(per_clip={"003": f"--shape {shape} --tile-slack 0.5"})
        assert build_arg_vector(c, "003") == ["--shape", shape, "--direct"], shape
    # already uncompressed, or on the 320 screen, or an --aspect: untouched
    assert build_arg_vector(cfg(per_clip={"003": "--direct --shape classic"}), "003") \
        == ["--direct", "--shape", "classic"]
    assert build_arg_vector(cfg(per_clip={"003": "--shape 256x240"}), "003") \
        == ["--shape", "256x240"]
    assert build_arg_vector(cfg(vid_aspect="classic", per_clip={"003": "--aspect 2.35"}),
                            "003") == ["--aspect", "2.35"]
    # a kit-wide classic shape is translated for every clip
    assert build_arg_vector(cfg(vid_aspect="classic"), "001") \
        == ["--shape", "classic", "--direct"]


def test_effective_settings_carry_the_translation():
    c = cfg(per_clip={"003": "--shape classic --tile-slack 0.5 --no-merge"})
    s = effective_settings(c, "003")
    assert s["direct"] is True and s["extra"] == []
    assert "tile_slack" not in s
    assert deviations(s, c) == ["--shape", "classic", "--direct"] == build_arg_vector(c, "003")


def test_sparse_hold_saved_only_on_the_compressed_route():
    c = cfg()
    s = effective_settings(c, "001")
    assert s["sparse_hold"] == "hidden" and deviations(s, c) == []
    s["sparse_hold"] = "previous"
    assert deviations(s, c) == ["--sparse-hold", "previous"]
    s["direct"] = True
    assert deviations(s, c) == ["--direct"]
    known, extra = parse_opts(split_opts("--sparse-hold previous"))
    assert known == {"sparse_hold": "previous"} and extra == []


def test_sound_saved_on_both_routes():
    c = cfg()
    s = effective_settings(c, "001")
    s["direct_sound"] = "mono"
    assert deviations(s, c) == ["--direct-sound", "mono"]
    s["direct"] = True
    assert deviations(s, c) == ["--direct", "--direct-sound", "mono"]


def test_argvec_per_clip_shape_suppresses_global():
    c = cfg(vid_aspect="full", per_clip={"002": "--shape 16:9"})
    assert build_arg_vector(c, "002") == ["--shape", "16:9"]
    # --width and --aspect trigger the same suppression
    c2 = cfg(vid_aspect="full", per_clip={"002": "--aspect 2.35 --width 320"})
    assert build_arg_vector(c2, "002") == ["--aspect", "2.35", "--width", "320"]


def test_argvec_vidprofile_unsupported():
    with pytest.raises(VidprofileUnsupported):
        build_arg_vector(cfg(vidprofile="n1"), "001")


def test_argvec_bad_aspect_raises():
    with pytest.raises(ValueError):
        build_arg_vector(cfg(vid_aspect="wide"), "001")


# --- parse_opts / effective_settings / deviations round-trip ---

def test_parse_opts_known_and_unknown():
    known, extra = parse_opts(split_opts(
        "--dither 0.3 --direct --no-merge --dither 0.4"))
    assert known["dither"] == "0.4"      # last occurrence wins
    assert known["direct"] is True
    assert extra == ["--no-merge"]


def test_effective_settings_layering():
    c = cfg(vid_opts="--dither 0.3", per_clip={"003": "--dither 0.6 --direct"})
    s = effective_settings(c, "003")
    assert s["dither"] == "0.6"
    assert s["direct"] is True
    assert s["retime"] == "blend"        # untouched default


def test_deviations_only_deltas():
    c = cfg(vid_opts="--dither 0.3")
    s = effective_settings(c, "003")
    s["fps"] = "12.5"
    assert deviations(s, c) == ["--fps", "12.5"]


def test_deviations_shape_included_when_changed():
    c = cfg(vid_aspect="full")
    s = effective_settings(c, "004")
    s["shape"] = "16:9"
    assert deviations(s, c) == ["--shape", "16:9"]


def test_deviations_empty_when_untouched():
    c = cfg(vid_aspect="scope", vid_opts="--direct")
    assert deviations(effective_settings(c, "001"), c) == []


# --- prefilter ---------------------------------------------------------

def test_parse_opts_prefilter_bare():
    known, extra = parse_opts(split_opts("--prefilter"))
    assert known["prefilter"] is True
    assert extra == []


def test_parse_opts_prefilter_with_value():
    known, extra = parse_opts(split_opts("--prefilter myfilter=1:2:3"))
    assert known["prefilter"] == "myfilter=1:2:3"
    assert extra == []


def test_parse_opts_prefilter_followed_by_another_flag():
    # The next token is a value only if it does NOT start with "--" -
    # "--prefilter --direct" is bare --prefilter (const default) then
    # --direct, not --prefilter with value "--direct".
    known, extra = parse_opts(split_opts("--prefilter --direct"))
    assert known["prefilter"] is True
    assert known["direct"] is True
    assert extra == []


def test_deviations_prefilter_three_states():
    c = cfg()
    base = effective_settings(c, "001")

    off = dict(base)
    assert deviations(off, c) == []                  # untouched: nothing

    on_default = dict(base); on_default["prefilter"] = True
    assert deviations(on_default, c) == ["--prefilter"]

    on_explicit = dict(base); on_explicit["prefilter"] = "myfilter=1:2:3"
    assert deviations(on_explicit, c) == ["--prefilter", "myfilter=1:2:3"]


def test_direct_transport_factor_stays_unmapped():
    # expert gate override: round-trips through the extra passthrough
    known2, extra2 = parse_opts(split_opts("--direct-transport-factor 1.1"))
    assert "direct_transport_factor" not in known2
    assert extra2 == ["--direct-transport-factor", "1.1"]


def test_approx_cuts_and_ocopy_removed_fall_back_to_extra():
    # --approx-cuts and --ocopy are not Knob rows: they fall back to the
    # extra passthrough, preserved verbatim, like any unmapped flag.
    known, extra = parse_opts(split_opts("--ocopy --approx-cuts"))
    assert "ocopy" not in known and "approx_cuts" not in known
    assert extra == ["--ocopy", "--approx-cuts"]

    c = cfg(per_clip={"003": "--ocopy --approx-cuts"})
    s = effective_settings(c, "003")
    assert deviations(s, c) == ["--ocopy", "--approx-cuts"]


def test_mono_removed_falls_back_to_extra():
    # --mono is not a Knob row: videnc is stereo-only now, so --mono
    # falls back to the extra passthrough like any unmapped flag.
    known, extra = parse_opts(split_opts("--mono"))
    assert "mono" not in known
    assert extra == ["--mono"]

    c = cfg(per_clip={"003": "--mono"})
    s = effective_settings(c, "003")
    assert deviations(s, c) == ["--mono"]


def test_deviations_extra_pairwise_no_orphaned_value():
    # Ledgered minor, now fixed: a global "--foo A" plus a per-clip
    # "--foo B" used to filter token-by-token, keeping the orphaned "B"
    # (its flag "--foo" was in base's extra, so excluded) and corrupting
    # the arg vector. Whole (flag, value) UNITS must be diffed instead.
    c = cfg(vid_opts="--foo A", per_clip={"003": "--foo B"})
    s = effective_settings(c, "003")
    assert s["extra"] == ["--foo", "A", "--foo", "B"]
    assert deviations(s, c) == ["--foo", "B"]


def test_deviations_extra_pairwise_unchanged_value_not_reemitted():
    c = cfg(vid_opts="--foo A", per_clip={"003": "--foo A"})
    s = effective_settings(c, "003")
    assert deviations(s, c) == []
