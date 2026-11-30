"""Route presets and the prefilter modifier.

Structured around the "Behavioural requirements" - each
requirement has at least one test here, since most of them are
rules about what a preset must NOT disturb, which is exactly the kind of
thing that rots silently.
"""
import pytest
from PySide6.QtWidgets import QMenu

from vidtune import presets
from vidtune.kitmodel import KitConfig
from vidtune.mainwindow import SettingsPanel
from vidtune.presetrow import CHOOSE_TEXT, RouteMenuButton
from vidtune.settingsmodel import (DELTA_ONLY, KNOBS, deviations,
                                   effective_settings, parse_opts)


def _base(**overrides):
    cfg = KitConfig()
    s = effective_settings(cfg, "001")
    s.update(overrides)
    return cfg, s


# -- preset CONTENT matches manualideo.md ----------------------------

EXPECTED = {
    "quiet":          {"compressed": True},
    "quiet-motion":   {"compressed": True, "dither": "0"},
    "action":         {"direct": True, "shape": "320x240", "fps": "16.67"},
    "action-169":     {"direct": True, "shape": "16:9", "fps": "25"},
    "action-narrow":  {"direct": True, "shape": "256x240", "fps": "16.67"},
    "fullrate":       {"direct": True, "shape": "256x192"},
    "fullrate-wide":  {"direct": True, "shape": "320x160"},
    "fullrate-tall":  {"direct": True, "shape": "280x224"},
    "cutscene":       {"compressed": True, "dither": "0", "direct_sound": "mono"},
}

# each route and its framing variants, in menu order
GROUPS = [
    ("fullrate", ["fullrate-wide", "fullrate-tall"]),
    ("action",   ["action-169", "action-narrow"]),
    ("quiet",    ["quiet-motion"]),
    ("cutscene", []),
]


def test_every_route_matches_the_presets_doc():
    assert {r.key for r in presets.all_routes()} == set(EXPECTED)
    for key, values in EXPECTED.items():
        assert presets.route_by_key(key).values == values


def test_routes_group_their_framing_variants_in_menu_order():
    assert [(r.key, [v.key for v in r.variants]) for r in presets.ROUTES] == GROUPS


def test_full_rate_listed_first_and_no_opening_route():
    # a clip without settings opens on Auto (kit default), not on a preset
    assert presets.ROUTES[0].key == "fullrate"
    assert not hasattr(presets, "OPENING_ROUTE")


def _compressed_routes():
    return [r for r in presets.all_routes() if not r.values.get("direct")]


@pytest.mark.parametrize("route", _compressed_routes(), ids=lambda r: r.key)
def test_compressed_route_emits_only_sparse_options(route):
    # full screen (uncompressed plays up to 320x203 at 25 fps), no option
    # of the old compressed format, nothing on the 256 screen
    import nxv2enc
    cfg, settings = _base()
    after = presets.apply_route(settings, settings, route)
    opts = deviations(after, cfg)
    assert not set(opts) & set(DELTA_ONLY), opts
    assert "--direct" not in opts
    assert "--compressed" in opts             # an explicit route: never swapped
    w, h = nxv2enc.sparse_shape(after.get("shape"))
    assert (w, h) == (320, 256)


@pytest.mark.parametrize("route", _compressed_routes(), ids=lambda r: r.key)
def test_compressed_preset_saves_compressed_in_vidopts(route, fixture_kit):
    from vidtune.configwrite import write_vidopts_line
    from vidtune.kitmodel import parse_config
    from vidtune.settingsmodel import split_opts
    cfg = parse_config(fixture_kit / "CONFIG.BAT")
    base = effective_settings(cfg, "001")
    opts = deviations(presets.apply_route(base, base, route), cfg)
    write_vidopts_line(fixture_kit / "CONFIG.BAT", "001", " ".join(opts))
    saved = split_opts(parse_config(fixture_kit / "CONFIG.BAT").per_clip["001"])
    assert "--compressed" in saved and "--direct" not in saved


def test_direct_preset_clears_compressed():
    cfg, settings = _base(compressed=True)
    _cfg, kit_base = _base()
    after = presets.apply_route(settings, kit_base, presets.route_by_key("fullrate"))
    assert after["compressed"] is False
    assert "--compressed" not in deviations(after, cfg)


def test_256x192_plays_on_an_uncompressed_route():
    assert presets.route_by_key("cutscene-43") is None
    assert presets.route_by_key("fullrate").values == {"direct": True, "shape": "256x192"}


def test_no_banding_ladder_left():
    for name in ("ladder_steps", "SHAPE_LADDER", "next_shape", "ladder_blocked_reason"):
        assert not hasattr(presets, name), name


# -- card space ---------------------------------------------------------

THIRD = "; every video plays tear-free through a third screen (80K more memory while it plays)"


def _route(key):
    _cfg, settings = _base()
    return presets.apply_route(settings, settings, presets.route_by_key(key))


def test_uncompressed_rate_of_the_opening_route_matches_the_manual_table():
    # 256x192 at 25 fps stereo: 1536 B sound + 96 pixel sectors.
    rate = presets.uncompressed_rate(_route("fullrate"))
    assert (rate["width"], rate["height"], rate["fps"], rate["form"]) == (256, 192, 25.0, "stereo")
    assert rate["frame_bytes"] == 50_688
    assert rate["per_second"] == 1_267_200
    assert not hasattr(presets, "raw_rate")


def test_uncompressed_rate_follows_the_all_full_gate():
    import nxv2enc
    # no fps: the best fit up to 25; fullrate-tall plays 25 with mono sound
    tall = presets.uncompressed_rate(_route("fullrate-tall"))
    assert (tall["fps"], tall["form"]) == (25.0, "mono")
    assert tall["frame_bytes"] == nxv2enc.audio_layout(25.0, 1, raw=True)[3] + 123 * 512
    _cfg, full = _base(direct=True, shape="full")
    rate = presets.uncompressed_rate(full)
    assert (rate["fps"], rate["form"]) == (18.92, "stereo")
    # an author's rate: allfull_pick_sound, refused when nothing keeps it on time
    action = presets.uncompressed_rate(_route("action"))
    assert (action["fps"], action["form"]) == (16.67, "stereo")
    assert presets.uncompressed_rate(dict(full, fps="22"))["form"] is None
    assert presets.size_text(dict(full, fps="22")) == \
        "uncompressed: too much for the card at this shape and rate"
    # no rate typed writes no --fps token: the best fit, as the encoder; a typed 25 is held
    assert presets.uncompressed_rate(dict(full, fps=None))["fps"] == 18.92
    assert presets.uncompressed_rate(dict(full, fps="25"))["form"] is None
    # the build's vector decides: --fps 25 there (VIDFPS=25) is the author's rate, refused
    assert presets.uncompressed_rate(dict(full, fps="25"), fps_given=True)["form"] is None
    assert presets.size_text(dict(full, fps="25"), fps_given=True) == \
        "uncompressed: too much for the card at this shape and rate"
    assert presets.uncompressed_rate(dict(full, fps="22"), fps_given=False)["fps"] == 18.92


def test_auto_text_with_a_typed_rate_never_promises_another():
    _cfg, auto = _base()
    plain = presets.auto_text()
    assert presets.auto_text(dict(auto, fps="25"), fps_given=False) == plain
    assert presets.auto_text(dict(auto, fps="25"), fps_given=True) == (
        "Auto (kit default): compressed at 25 frames a second; the uncompressed route cannot "
        "hold this shape at 25, so a clip that cannot keep that rate gets a warning - Encode "
        "Full shows it")
    assert presets.auto_text(dict(auto, fps="16.67"), fps_given=True) == (
        "Auto (kit default): compressed at 16.67 frames a second, or uncompressed at 16.67 "
        "where compressed plays fewer frames a second or few on time - Encode Full shows which")
    assert presets.auto_text(dict(auto, fps="25", shape="16:9"), fps_given=True).startswith(
        "Auto (kit default): compressed at 25 frames a second, or uncompressed at 25 ")


def test_uncompressed_rate_reads_the_gate_options_in_extra():
    _cfg, full = _base(direct=True, shape="full")
    plain = presets.uncompressed_rate(full)["fps"]
    full["extra"] = ["--direct-transport-factor", "1.05"]
    assert presets.uncompressed_rate(full)["fps"] == 18.06 < plain


def test_size_text_states_rate_and_clip_total():
    after = _route("fullrate")
    assert presets.size_text(after) == "uncompressed, stereo: 1.27 MB a second" + THIRD
    assert presets.size_text(after, 30.0) == (
        "uncompressed, stereo: 1.27 MB a second, about 38.0 MB for this 30.0 s clip" + THIRD)
    assert presets.size_text(after, 240.0).endswith(" - over the 256 MB file limit" + THIRD)


@pytest.mark.parametrize("key", ["fullrate", "action", "fullrate-tall"])
def test_size_text_of_the_direct_presets(key):
    import nxv2enc
    after = _route(key)
    r = presets.uncompressed_rate(after)
    w, h = r["width"], r["height"]
    frame = (nxv2enc.audio_layout(r["fps"], 2 if r["form"] == "stereo" else 1, raw=True)[3]
             + nxv2enc.raw_layout(w, h, 320)["sectors"] * 512)
    assert r["frame_bytes"] == frame
    assert presets.size_text(after) == (
        f"uncompressed, {r['form']}: {frame * r['fps'] / 1e6:.2f} MB a second" + THIRD)


def test_fullrate_tall_description_says_mono_at_25():
    blurb = presets.route_by_key("fullrate-tall").blurb
    assert "25 fps" in blurb and "mono" in blurb and "280x224" in blurb


def test_size_text_for_a_compressed_route_points_at_the_encode():
    cfg, settings = _base()
    assert presets.uncompressed_rate(settings) is None
    assert presets.size_text(settings, 30.0) == (
        "compressed: size depends on the footage - Encode Full shows it" + THIRD)


def test_applied_route_round_trips_through_deviations():
    """A preset must reach the encoder through the ordinary deviation
    path - no preset name in CONFIG.BAT, no bypass. Applying one and
    parsing the resulting option string back must give the same values.

    Compared as parsed VALUES, not as the doc's literal option string:
    deviations() emits in KNOBS order and correctly omits any value that
    already equals the kit default (preset 2's `--shape full` on a kit
    that is already `full`), so the strings differ while the meaning does
    not."""
    for key, expected in EXPECTED.items():
        cfg, settings = _base()
        after = presets.apply_route(settings, settings, presets.route_by_key(key))
        opts = deviations(after, cfg)
        known, extra = parse_opts(opts)
        assert extra == [], f"{key} produced unmapped tokens: {extra}"
        for name, value in expected.items():
            base_value = settings.get(name)
            if value == base_value:
                continue          # already the kit default; nothing to emit
            assert known.get(name) == value, f"{key}: {name}"


# -- requirement 1: reset the other route knobs first -------------------

def test_route_resets_stale_route_knobs():
    # A leftover --fps 12.5 from a previous route must not survive into a
    # preset that never mentions fps, or the preset does not mean what
    # it says.
    cfg, settings = _base(fps="12.5", direct=True, dither="0.9", shape="scope",
                          sparse_hold="previous")
    _cfg, kit_base = _base()

    after = presets.apply_route(settings, kit_base, presets.route_by_key("cutscene"))
    assert after["fps"] == kit_base["fps"]      # reset, not carried over
    assert after["direct"] == kit_base["direct"]
    assert after["shape"] == kit_base["shape"]
    assert after["sparse_hold"] == kit_base["sparse_hold"]
    assert after["dither"] == "0"               # stamped over the stale 0.9


def test_quiet_route_is_the_reset_plus_compressed():
    cfg, settings = _base(fps="12.5", direct=True, shape="scope",
                          dither="0", sparse_hold="previous")
    _cfg, kit_base = _base()
    after = presets.apply_route(settings, kit_base, presets.route_by_key("quiet"))
    assert "compressed" in presets.ROUTE_KNOBS and after["compressed"] is True
    for name in presets.ROUTE_KNOBS:
        if name != "compressed":
            assert after[name] == kit_base[name], name


# -- requirement 1/2: modifier and trim are orthogonal ------------------

@pytest.mark.parametrize("key", list(EXPECTED))
def test_route_never_touches_modifier_or_trim(key):
    cfg, settings = _base(prefilter=True, start="00:00:10", duration="4.5")
    _cfg, kit_base = _base()
    after = presets.apply_route(settings, kit_base, presets.route_by_key(key))
    assert after["prefilter"] is True
    assert after["start"] == "00:00:10"
    assert after["duration"] == "4.5"


def test_route_never_touches_extra_passthrough():
    cfg, settings = _base()
    settings["extra"] = ["--direct-transport-factor", "1.1"]
    _cfg, kit_base = _base()
    after = presets.apply_route(settings, kit_base, presets.route_by_key("action"))
    assert after["extra"] == ["--direct-transport-factor", "1.1"]


def test_shape_stamping_clears_the_other_shape_spellings():
    # shape/width/aspect are three ways to say the same thing and
    # build_arg_vector treats any of them as "the clip carries a shape";
    # leaving a stale aspect behind would emit both at once.
    cfg, settings = _base(aspect="2.35", width="320")
    _cfg, kit_base = _base()
    after = presets.apply_route(settings, kit_base, presets.route_by_key("fullrate"))
    assert after["shape"] == "256x192"
    assert after["aspect"] is None
    assert after["width"] is None


# -- requirement 3: a preset says what it will overwrite ----------------

def test_deltas_name_a_shape_overwrite():
    cfg, settings = _base(shape="full")
    _cfg, kit_base = _base()
    deltas = presets.route_deltas(settings, kit_base,
                                  presets.route_by_key("fullrate"))
    lines = presets.format_deltas(deltas)
    assert any("shape" in line and "256x192" in line for line in lines)


def test_deltas_on_an_unchanged_route_say_no_change():
    cfg, kit_base = _base()
    quiet = presets.route_by_key("quiet")
    settings = presets.apply_route(kit_base, kit_base, quiet)
    assert presets.format_deltas(
        presets.route_deltas(kit_base, kit_base, quiet)) == ["+compressed"]
    assert presets.format_deltas(
        presets.route_deltas(settings, kit_base, quiet)) == ["no change"]


def test_flag_deltas_read_as_plus_and_minus():
    assert presets.format_delta("direct", False, True) == "+direct"
    assert presets.format_delta("direct", True, False) == "-direct"
    assert presets.format_delta("fps", "25", "12.5") == "fps 25 -> 12.5"


def test_deltas_name_knobs_by_their_panel_label():
    assert presets.format_delta("direct_sound", "mono", "auto") == "sound mono -> auto"
    assert presets.format_delta("sparse_hold", "hidden", "previous") == \
        "colour hold hidden -> previous"
    cfg, settings = _base(direct=True, shape="256x192", direct_sound="mono")
    _cfg, kit_base = _base()
    lines = presets.format_deltas(presets.route_deltas(
        settings, kit_base, presets.route_by_key("quiet")))
    assert "sound mono -> auto" in lines and "-direct" in lines


# -- the old compressed format's options are gone ------------------------

def test_no_knob_or_route_carries_an_old_compressed_option():
    names = {k.name for k in KNOBS}
    for gone in ("stream_budget", "budget_target", "byte_cap", "tile_slack", "kf_cadence"):
        assert gone not in names
        assert gone not in presets.ROUTE_KNOBS
        for route in presets.all_routes():
            assert gone not in route.values


# -- the Qt surface -----------------------------------------------------

def test_route_menu_builds_an_item_for_every_route(qtbot):
    cfg, settings = _base()
    button = RouteMenuButton(lambda: (settings, settings))
    qtbot.addWidget(button)
    menu = QMenu()
    for route in presets.ROUTES:
        button._add(menu, route, settings, settings, indent=False)
        for variant in route.variants:
            button._add(menu, variant, settings, settings, indent=True)
    assert len(menu.actions()) == len(presets.all_routes())


def test_route_card_shows_the_clip_size(qtbot):
    cfg, settings = _base()
    button = RouteMenuButton(lambda: (settings, settings),
                             seconds_for=lambda s: 10.0)
    qtbot.addWidget(button)
    menu = QMenu()
    button._add(menu, presets.route_by_key("fullrate"), settings, settings,
                indent=False)
    item = menu.actions()[0].defaultWidget()
    assert item.size_label.text() == (
        "uncompressed, stereo: 1.27 MB a second, about 12.7 MB for this 10.0 s clip" + THIRD)


def test_route_button_never_claims_a_route_is_active(qtbot):
    # Requirement 6: preset state is not sticky. The control is
    # momentary, so its caption must not change to name what was picked.
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    cfg = KitConfig()
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())

    panel._on_route_chosen("cutscene")
    assert panel._route_button.text() == CHOOSE_TEXT


def test_panel_route_stamps_the_knob_widgets(qtbot):
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    cfg = KitConfig()
    s = effective_settings(cfg, "001")
    panel.set_settings(s, s.copy())

    with qtbot.waitSignal(panel.changed):
        panel._on_route_chosen("action")

    out = panel.get_settings()
    assert out["direct"] is True
    assert out["fps"] == "16.67"
    assert out["shape"] == "320x240"


def test_panel_has_no_banding_ladder(qtbot):
    panel = SettingsPanel()
    qtbot.addWidget(panel)
    assert not hasattr(panel, "_ladder_group")
    from vidtune import presetrow
    assert not hasattr(presetrow, "LadderPanel")


def test_preset_row_uses_only_real_knob_names():
    # A typo'd knob name would stamp a key nothing reads, and the preset
    # would silently do nothing.
    names = {k.name for k in KNOBS}
    for route in presets.all_routes():
        assert set(route.values) <= names, route.key
    assert set(presets.ROUTE_KNOBS) <= names
    assert set(presets.PRESERVED_KNOBS) <= names
