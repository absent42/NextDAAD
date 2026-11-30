"""Route presets and the prefilter modifier.

Pure logic - no Qt - so the semantics below can be tested without a
widget. The Qt surface lives in presetrow.py.

CONTENT AUTHORITY is the manual's Video page, section 4 "The presets" -
`authoring-kit/docs/video.html`. Every option string here is transcribed
from it; if a preset changes there, this file follows. That page is
GENERATED, so edit it at its repo source, not in the kit.

Two kinds of object, kept apart:

  ROUTES    a complete answer for a class of footage, mutually
            exclusive, each with optional framing VARIANTS (the same
            routing decision at other crops)
  MODIFIER  `--prefilter`, added ON TOP of whichever route is in use.
            It is already a real Knob, so there is no separate state for
            it here; MODIFIER_KNOB just names it.

Nothing here writes anything. A preset stamps panel values and stops;
Accept already turns those into `VIDOPTS_NNN` via `deviations()`, so
presets never touch CONFIG.BAT, never introduce a preset name into it,
and never bypass the deviation logic.
"""
from dataclasses import dataclass, field

# Knobs a ROUTE owns, and therefore resets to kit defaults before
# stamping its own values. Without the reset, leftovers from a previous
# route persist (a stale `--fps 12.5` surviving a switch to a preset
# that never mentions fps) and the preset does not mean what it says.
ROUTE_KNOBS = ("shape", "width", "aspect", "fps", "dither", "direct",
               "compressed", "direct_sound", "sparse_hold")

# Explicitly NOT reset by a route: the modifier is orthogonal to routing,
# and trim belongs to the clip, not the route. Listed rather than merely
# omitted so the intent survives someone extending ROUTE_KNOBS.
PRESERVED_KNOBS = ("prefilter", "start", "duration")

MODIFIER_KNOB = "prefilter"

# shape/width/aspect are three ways of saying the same thing, and
# `build_arg_vector` treats any of them as "the per-clip settings carry a
# shape". A route that stamps a shape must therefore clear the other two,
# or a kit whose VIDASPECT is a decimal ends up emitting `--shape 16:9
# --aspect 2.35` together.
_SHAPE_ALIASES = ("width", "aspect")


@dataclass(frozen=True)
class Route:
    key: str
    label: str
    blurb: str                        # what class of footage this is for
    values: dict = field(default_factory=dict)
    variants: tuple = ()              # the same route at other crops


# Transcribed from authoring-kit/docs/video.html section 4. Quiet scene is
# the kit defaults plus compressed: applying it is the reset with the
# route made explicit. Direct shapes, rates and sound forms follow the
# all-full gate (nxv2enc.allfull_pick_sound, uncompressed_best_fit).
# Menu order: Auto (kit default) first (AUTO_ROUTE), then full rate, action, quiet, cutscene.
ROUTES = (
    Route("fullrate", "Action at full rate",
          "the same detailed motion, when smooth movement matters more "
          "than picture size - 256x192 at 25 fps",
          {"direct": True, "shape": "256x192"},
          (Route("fullrate-wide", "Action at full rate, wide",
                 "a cinematic wide framing at full width, 320x160",
                 {"direct": True, "shape": "320x160"}),
           Route("fullrate-tall", "Action at full rate, tall",
                 "a taller picture, 280x224, at 25 fps with mono sound - "
                 "stereo cannot keep this shape on time at 25",
                 {"direct": True, "shape": "280x224"}))),
    Route("action", "Full-screen action",
          "detailed sustained motion filling the frame - sea, weather, "
          "snow, crowds, smoke - at 320x240 and 16.67 fps",
          {"direct": True, "shape": "320x240", "fps": "16.67"},
          (Route("action-169", "Full-screen action, 16:9 source",
                 "the same footage from a 16:9 source at its own shape, "
                 "320x192, which plays at the full 25 fps in stereo",
                 {"direct": True, "shape": "16:9", "fps": "25"}),
           Route("action-narrow", "Full-screen action, narrower",
                 "256x240: the same height, narrower than the screen with "
                 "black at the sides, for a fifth less card space",
                 {"direct": True, "shape": "256x240", "fps": "16.67"}))),
    # Compressed routes: full screen only - uncompressed already plays up
    # to 320x192 stereo and 320x203 mono at 25 fps, every frame on time. They
    # stamp compressed, an explicit route the encoder never swaps.
    Route("quiet", "Quiet scene",
          "held shots, slow zooms and pans, talking heads, title cards - "
          "full screen at up to 25 fps, compressed",
          {"compressed": True},
          (Route("quiet-motion", "Quiet scene, continuous motion",
                 "a zoom or pan that never stops - full screen with no "
                 "dither, so far more frames arrive on time; gradients may "
                 "show steps",
                 {"compressed": True, "dither": "0"}),)),
    Route("cutscene", "Long cutscene",
          "a long scene mixing still and busy shots, too big to store "
          "uncompressed - full screen, no dither and mono sound for the "
          "most frames on time; busy whole-screen movement still drops "
          "below 25 frames a second",
          {"compressed": True, "dither": "0", "direct_sound": "mono"}),
)

# Raw target shapes the gate refuses in both sound forms at their rate, so
# no route: ("WxH", fps, {"stereo": util, "mono": util}).
REFUSED_TARGETS = ()

AUTO_LABEL = "Auto (kit default)"

# Back to the kit defaults: every knob but the trim, the build's own vector.
AUTO_ROUTE = Route("auto", AUTO_LABEL,
                   "no settings for this clip: it encodes as the build does, with the "
                   "kit's default route")

# Decimal MB, as the manual's card-space table states rates.
_MB = 1_000_000


def _raw_dims(settings):
    """(width, height) the encoder takes from shape/width/aspect."""
    import nxv2enc
    aspect = settings.get("aspect")
    if aspect is not None:
        width = int(settings.get("width")) if settings.get("width") else 320
        return width, nxv2enc.derive_free_height(width, float(aspect))
    shape = settings.get("shape") or "full"
    if shape in nxv2enc.PRESETS:
        return nxv2enc.PRESETS[shape]
    w, h = str(shape).lower().split("x", 1)
    return int(w), int(h)


THIRD_SCREEN = "; every video plays tear-free through a third screen (80K more memory while it plays)"


def uncompressed_rate(settings, fps_given=None):
    """Card cost of an uncompressed (all-full) encode, or None when not --direct:
    dict(width, height, fps, form, frame_bytes, per_second). fps_given: the
    build's vector carries --fps (the author's rate: allfull_pick_sound);
    otherwise uncompressed_best_fit up to 25. None: an fps other than the
    knob's default counts as given. frame_bytes is padded sound plus pixel
    sectors; a scene's palette sector (512 B) is not counted. form None: refused."""
    if not settings.get("direct"):
        return None
    import contextlib
    import io
    import nxv2enc
    from .settingsmodel import KNOBS
    try:
        w, h = _raw_dims(settings)
        nxv2enc.raw_surface(w, h, "320")
        fps_knob = settings.get("fps")
        default = next(k.default for k in KNOBS if k.name == "fps")
        given = fps_knob not in (None, "") and (
            str(fps_knob) != default if fps_given is None else fps_given)
        extra = list(settings.get("extra") or [])

        def opt(name, default):
            return extra[extra.index(name) + 1] if name in extra[:-1] else default

        want = settings.get("direct_sound") or opt("--direct-sound", "auto")
        kw = {}
        tf = opt("--direct-transport-factor", None)
        if tf is not None:
            kw["transport_factor"] = float(tf)
        if opt("--stall-budget", "off") != "off":
            kw["stall_budget"] = opt("--stall-budget", "off")
        fps, form = float(fps_knob) if given else 25.0, None
        with contextlib.redirect_stdout(io.StringIO()):
            if given:
                try:
                    form = nxv2enc.allfull_pick_sound(w, h, fps, want, **kw)[0]
                except SystemExit:
                    pass
            else:
                best = nxv2enc.uncompressed_best_fit(w, h, 25, want, **kw)
                if best is not None:
                    fps, form = best
    except (SystemExit, ValueError, KeyError, TypeError):
        return None
    out = dict(width=w, height=h, fps=fps, form=form,
               frame_bytes=None, per_second=None)
    if form is not None:
        snd = nxv2enc.audio_layout(fps, 2 if form == "stereo" else 1, raw=True)[3]
        frame = snd + nxv2enc.raw_layout(w, h, 320)["sectors"] * 512
        out.update(frame_bytes=frame, per_second=frame * fps)
    return out


def auto_text(route, fallback):
    """The size line of a clip with no route; (route, fallback) as
    videnc.resolve_route gives them for the clip's vector."""
    if route == "uncompressed":
        how = ("uncompressed at the fastest rate the shape holds, compressed where "
               "it holds none - Encode Full shows which")
    elif fallback:
        how = ("compressed, or uncompressed where that plays more frames a second or "
               "compressed shows few frames on time - Encode Full shows which")
    else:
        how = "compressed"
    return f"{AUTO_LABEL}: {how}"


def auto_result_text(summary, sound=None):
    """The size line of a clip with no route after an encode: the route taken,
    and for an uncompressed clip its sound form when known."""
    if summary.mode == "sparse" and summary.avg_fps is not None:
        return (f"{AUTO_LABEL}: this encode came out compressed, "
                f"{summary.avg_fps:.1f} frames a second on average")
    if summary.mode in ("allfull", "raw") and summary.fps is not None:
        text = f"{AUTO_LABEL}: this encode came out uncompressed, {summary.fps:g} frames a second"
        return text + (f", {sound} sound" if sound else "")
    return None


def size_text(settings, seconds=None, fps_given=None):
    """One plain line on what `settings` costs on the card; `seconds` is
    the clip's length when known; fps_given as uncompressed_rate."""
    if not settings.get("direct"):
        return "compressed: size depends on the footage - Encode Full shows it" + THIRD_SCREEN
    rate = uncompressed_rate(settings, fps_given)
    if rate is None:
        return "uncompressed: size unknown for this shape"
    if rate["form"] is None:
        return "uncompressed: too much for the card at this shape and rate"
    text = (f"uncompressed, {rate['form']}: "
            f"{rate['per_second'] / _MB:.2f} MB a second")
    if seconds:
        import nxv2enc
        total = rate["per_second"] * float(seconds)
        text += f", about {total / _MB:.1f} MB for this {float(seconds):.1f} s clip"
        if total > nxv2enc.PLAYER_MAX_BYTES:
            text += " - over the 256 MB file limit"
    return text + THIRD_SCREEN


def all_routes():
    """Every route and variant, flat - for lookup by key."""
    out = []
    for route in ROUTES:
        out.append(route)
        out.extend(route.variants)
    return out


def route_by_key(key):
    if key == AUTO_ROUTE.key:
        return AUTO_ROUTE
    for route in all_routes():
        if route.key == key:
            return route
    return None


def apply_route(settings, kit_base, route):
    """Settings with `route` applied: route knobs reset to kit defaults,
    then the route's own values stamped over them. Returns a NEW dict -
    the caller decides whether to commit it.

    The modifier and the trim knobs pass through untouched, and segment
    markers are not settings at all, so this cannot disturb them."""
    if route.key == AUTO_ROUTE.key:
        # the trim is the clip, kept as every route keeps it
        out = dict(kit_base)
        out["extra"] = list(kit_base.get("extra") or [])
        for name in ("start", "duration"):
            out[name] = settings.get(name)
        return out
    out = dict(settings)
    for name in ROUTE_KNOBS:
        out[name] = kit_base.get(name)
    if "shape" in route.values:
        for alias in _SHAPE_ALIASES:
            out[alias] = None
    # a route stamped over a kit-wide one of the other kind replaces it
    if route.values.get("direct"):
        out["compressed"], out["sparse_hold"] = False, "hidden"
    if route.values.get("compressed"):
        out["direct"] = False
    out.update(route.values)
    return out


def _fmt(value):
    if value is None or value is False or value == "":
        return "unset"
    if value is True:
        return "on"
    return str(value)


def route_deltas(settings, kit_base, route):
    """[(knob, before, after)] for what applying `route` would change.

    This is what makes the "shape is the user's call" requirement
    structural instead of a special case: rather than warning only when a
    preset would overwrite an explicitly-set shape, every route states
    its whole effect up front, and an overwritten shape is simply one of
    the lines the user reads before choosing."""
    after = apply_route(settings, kit_base, route)
    out = []
    names = ROUTE_KNOBS
    if route.key == AUTO_ROUTE.key:
        from .settingsmodel import KNOBS
        names = [k.name for k in KNOBS]
    for name in names:
        before, now = settings.get(name), after.get(name)
        if before == now:
            continue
        out.append((name, before, now))
    return out


def format_delta(name, before, after):
    """One delta as a short human line. A knob turning on or off reads
    better as "+direct"/"-direct" than as "direct on -> unset". Named by
    the knob's panel label where it has one."""
    from .settingsmodel import KNOBS
    knob = next((k for k in KNOBS if k.name == name), None)
    label = knob.label if knob is not None and knob.label else name.replace("_", "-")
    if after is True:
        return f"+{label}"
    if before is True and not after:
        return f"-{label}"
    if before is None or before is False or before == "":
        return f"{label} {_fmt(after)}"
    return f"{label} {_fmt(before)} -> {_fmt(after)}"


def format_deltas(deltas):
    return [format_delta(*d) for d in deltas] or ["no change"]


