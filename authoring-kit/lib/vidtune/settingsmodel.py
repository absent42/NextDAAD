"""Knob schema and video.ps1-faithful argument vectors.

The arg vector built here must be IDENTICAL to lib/video.ps1's - it is
both the encode argv and the sidecar hash input. video.ps1 is the
authority; tests/vidtune/test_settingsmodel.py carries its rule table."""
import re
from dataclasses import dataclass

SHAPE_PRESETS = ("full", "16:9", "scope", "classic", "classic-wide")


class VidprofileUnsupported(Exception):
    """VIDPROFILE is a deprecated video.ps1-only shim; tell the user to
    set VIDASPECT instead."""


@dataclass
class Knob:
    name: str
    flag: str
    kind: str        # choice | select | float | flag | str | flagstr
    default: object  # None = encoder-derived / unset
    level: str       # basic | advanced
    # flagstr only: the encoder's own bare-flag CONST value, shown as a
    # GUI placeholder hint (e.g. "checked + empty" reads as "the
    # conservative default") - never itself emitted; the encoder applies
    # its own const when vidtune sends the bare flag. Optional/keyword
    # so every pre-existing Knob(...) row (5 positional args) is
    # untouched.
    const: object = None
    # Short explanation shown as the row label's tooltip - optional
    # (most existing rows have none; the panel is largely self-
    # explanatory from the flag name + videnc's own --help for detail).
    tooltip: str = ""
    # Row label text; empty = name. name stays the settings/preset key.
    label: str = ""


KNOBS = [
    Knob("shape",         "--shape",         "choice", "full",   "basic"),
    Knob("fps",           "--fps",           "float",  "25",     "basic"),
    Knob("dither",        "--dither",        "float",  "0.5",    "basic",
         tooltip="0 to 1: lower keeps more frames on time on the compressed "
                 "route, higher smooths gradients"),
    # prefilter is basic: the manual's Video page makes it a preset of its own.
    Knob("prefilter",     "--prefilter",     "flagstr", False,   "basic",
         const="hqdn3d=2:1.5:3:2.25",
         tooltip="light temporal denoise before scaling - trades a little "
                 "texture for fewer changed bytes on grainy sources"),
    Knob("start",         "--start",         "str",    None,     "basic"),
    Knob("duration",      "--duration",      "str",    None,     "basic"),
    Knob("retime",        "--retime",        "choice", "blend",  "advanced"),
    Knob("dither_mode",   "--dither-mode",   "choice", "offset", "advanced",
         label="dither mode"),
    Knob("aspect",        "--aspect",        "float",  None,     "advanced"),
    Knob("width",         "--width",         "choice", None,     "advanced"),
    Knob("direct",        "--direct",        "flag",   False,    "advanced"),
    # Explicit compressed route; --direct wins when both are set.
    Knob("compressed",    "--compressed",    "flag",   False,    "advanced",
         tooltip="always the compressed route, even where uncompressed "
                 "plays more frames a second"),
    # Both routes; "auto" = no token. Sits under fps in the form.
    Knob("direct_sound",  "--direct-sound",  "select", "auto",   "basic",
         tooltip="auto picks stereo, or mono when stereo cannot keep up",
         label="sound"),
    # Compressed route only; "hidden" = no token.
    Knob("sparse_hold",   "--sparse-hold",   "select", "hidden", "basic",
         tooltip="steadier keeps more frames on time; try previous frame "
                 "if still areas shimmer",
         label="colour hold"),
    # Not mapped: --direct-transport-factor (expert gate override) and
    # unknown flags ride the extra passthrough, preserved on Accept.
]

# Options of the old compressed format (value-taking 1, flag 0): the
# encoder refuses them, so the arg vector drops them, as video.ps1 does.
DELTA_ONLY = {"--byte-cap": 1, "--stream-budget": 1, "--budget-target": 1,
              "--tile-slack": 1, "--kf-cadence": 1, "--no-merge": 0}

# Display text of a select knob's values; a value not listed shows as itself.
SELECT_TEXT = {"sparse_hold": (("hidden", "steadier"), ("previous", "previous frame"))}
_BY_FLAG = {k.flag: k for k in KNOBS}
_BY_NAME = {k.name: k for k in KNOBS}


def split_opts(opt_str):
    return [t for t in re.split(r"\s+", opt_str or "") if t]


def _shape_args(vid_aspect):
    a = vid_aspect
    if re.fullmatch(r"full|16:9|scope|classic|classic-wide", a):
        return ["--shape", a]
    if re.fullmatch(r"\d{2,4}x\d{1,4}", a):
        return ["--shape", a]
    if re.fullmatch(r"\d+([.,]\d+)?", a):
        return ["--aspect", a.replace(",", ".")]
    raise ValueError(
        f"VIDASPECT '{a}' not understood - accepted forms: a preset "
        f"({', '.join(SHAPE_PRESETS)}), an explicit WIDTHxHEIGHT "
        f"(e.g. 320x150), or a decimal aspect ratio (e.g. 2.35 or 2,35)")


def drop_delta_only(tokens):
    """(tokens without DELTA_ONLY options, dropped units as text). A value
    is the next token unless it starts with "--"."""
    kept, dropped = [], []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t in DELTA_ONLY:
            unit = [t]
            if DELTA_ONLY[t] and i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
                unit.append(tokens[i + 1])
            dropped.append(" ".join(unit))
            i += len(unit)
            continue
        kept.append(t)
        i += 1
    return kept, dropped


def on_256_screen(shape):
    """True for a shape the encoder places on the 256-wide screen."""
    if shape in ("classic", "classic-wide"):
        return True
    m = re.fullmatch(r"256x(\d+)", str(shape or ""))
    return bool(m) and 1 <= int(m.group(1)) <= 192


ROUTES = ("compressed", "uncompressed")
COMPRESSED_ONLY = ("--compressed", "--sparse-hold")


def needs_direct(tokens):
    """The shape that makes a compressed arg vector play uncompressed (the
    sparse route refuses the 256-wide screen), else None. An explicit
    compressed route is left alone: video.ps1 refuses it, naming it."""
    if "--direct" in tokens or "--aspect" in tokens:
        return None
    if any(t in COMPRESSED_ONLY for t in tokens):
        return None
    shapes = [tokens[i + 1] for i, t in enumerate(tokens[:-1]) if t == "--shape"]
    return shapes[-1] if shapes and on_256_screen(shapes[-1]) else None


def normalize_args(tokens):
    """video.ps1's rewrite of a clip's vector: DELTA_ONLY dropped, then
    --direct appended for a compressed 256-wide shape."""
    kept, _ = drop_delta_only(tokens)
    return kept + (["--direct"] if needs_direct(kept) else [])


_PARSER = []      # videnc's parser, built once: parsing does not change it


def _parse_vector(tokens):
    """videnc's parsed arguments of a clip vector; SystemExit when it refuses them."""
    import contextlib
    import io
    import videnc
    if not _PARSER:
        _PARSER.append(videnc.build_parser())
    with contextlib.redirect_stderr(io.StringIO()):
        return _PARSER[0].parse_known_args(["input", "output", *tokens])[0]


def vector_route(tokens):
    """videnc.resolve_route of a clip vector: (route, explicit, fallback), or
    None when the encoder would refuse the vector."""
    import videnc
    try:
        return videnc.resolve_route(_parse_vector(tokens))
    except SystemExit:
        return None


def vector_fps_given(tokens):
    """True when a clip vector gives --fps (the encoder holds the clip to it),
    None when the encoder would refuse the vector."""
    try:
        return _parse_vector(tokens).fps is not None
    except SystemExit:
        return None


def is_auto(tokens):
    """True when a clip vector chooses no route: the encoder's default applies."""
    route = vector_route(tokens)
    return route is not None and not route[1]


def route_args(cfg):
    """VIDROUTE as video.ps1 passes it: --default-route, or nothing when blank."""
    value = (cfg.vid_route or "").strip()
    if not value:
        return []
    if value.lower() not in ROUTES:
        raise ValueError(
            f"VIDROUTE '{value}' not understood - set compressed or uncompressed, "
            f"or leave it blank for the kit default (see CONFIG.BAT)")
    return ["--default-route", value.lower()]


def clip_args(cfg, tokens):
    """A clip's full vector from its raw tokens, as video.ps1 builds it."""
    return normalize_args(tokens) + route_args(cfg)


def _raw_vector(cfg, num3):
    if cfg.vidprofile and not cfg.vid_aspect:
        raise VidprofileUnsupported(
            "VIDPROFILE is deprecated and not supported by vidtune - "
            "set VIDASPECT in CONFIG.BAT instead")
    per = split_opts(cfg.per_clip.get(num3, ""))
    per_has_shape = any(t in ("--shape", "--width", "--aspect") for t in per)
    shape = [] if (per_has_shape or not cfg.vid_aspect) \
        else _shape_args(cfg.vid_aspect)
    fps = ["--fps", cfg.vid_fps] if cfg.vid_fps else []
    return shape + fps + split_opts(cfg.vid_opts) + per


def build_arg_vector(cfg, num3):
    return clip_args(cfg, _raw_vector(cfg, num3))


def retired_options(cfg, num3):
    """The DELTA_ONLY units build_arg_vector drops for this clip."""
    return drop_delta_only(_raw_vector(cfg, num3))[1]


def parse_opts(tokens):
    known, extra = {}, []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        k = _BY_FLAG.get(t)
        if k is None:
            extra.append(t)
            # keep an unknown flag's value token with it, if one follows
            if t.startswith("--") and i + 1 < len(tokens) \
                    and not tokens[i + 1].startswith("--"):
                extra.append(tokens[i + 1])
                i += 1
        elif k.name == "sparse_hold" and i + 1 < len(tokens) and tokens[i + 1] == k.default:
            # the knob's default means no token; written out it is an explicit route
            extra += [t, tokens[i + 1]]
            i += 1
        elif k.kind == "flag":
            known[k.name] = True
        elif k.kind == "flagstr":
            # argparse nargs="?": the next token is a VALUE only if one
            # is present and it does not itself look like a flag - bare
            # "--prefilter" (end of list, or immediately followed by
            # another --flag) means "on, encoder's own const default".
            if i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
                known[k.name] = tokens[i + 1]
                i += 1
            else:
                known[k.name] = True
        else:
            if i + 1 >= len(tokens):
                extra.append(t)          # dangling value flag: passthrough
            else:
                known[k.name] = tokens[i + 1]
                i += 1
        i += 1
    return known, extra


def _kit_base(cfg):
    """Settings dict for 'kit defaults': encoder defaults + VIDASPECT/
    VIDFPS/VIDOPTS (per-clip NOT applied)."""
    s = {k.name: k.default for k in KNOBS}
    s["extra"] = []
    if cfg.vid_aspect:
        sh = _shape_args(cfg.vid_aspect)
        if sh[0] == "--shape":
            s["shape"] = sh[1]
        else:
            s["aspect"] = sh[1]
    if cfg.vid_fps:
        s["fps"] = cfg.vid_fps
    known, extra = parse_opts(drop_delta_only(split_opts(cfg.vid_opts))[0])
    s.update(known)
    s["extra"] = extra
    return s


def effective_settings(cfg, num3):
    s = _kit_base(cfg)
    known, extra = parse_opts(drop_delta_only(split_opts(cfg.per_clip.get(num3, "")))[0])
    s.update(known)
    s["extra"] = s["extra"] + extra
    if not s.get("direct") and s.get("aspect") is None and on_256_screen(s.get("shape")) \
            and not s.get("compressed") and s.get("sparse_hold") == "hidden" \
            and "--sparse-hold" not in s["extra"]:
        s["direct"] = True      # as normalize_args
    return s


def _extra_units(tokens):
    """Groups an extra-token list into (flag,)/(flag, value) units - a
    unit is a token starting with "--" plus, if present, the following
    token when that one does NOT itself start with "--" (mirrors
    parse_opts's own "keep an unknown flag's value token with it"
    rule); a bare leftover token (parse_opts's dangling-value
    passthrough) is its own single-token unit. deviations() diffs whole
    units, not individual tokens - see its own docstring note for why a
    per-token diff orphans a changed value."""
    units = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t.startswith("--") and i + 1 < len(tokens) \
                and not tokens[i + 1].startswith("--"):
            units.append((t, tokens[i + 1]))
            i += 2
        else:
            units.append((t,))
            i += 1
    return units


def deviations(settings, cfg):
    base = _kit_base(cfg)
    out = []
    for k in KNOBS:
        cur, ref = settings.get(k.name), base.get(k.name)
        if cur == ref:
            continue
        if k.name in ("sparse_hold", "compressed") and settings.get("direct"):
            continue
        if k.kind == "flag":
            if cur:
                out.append(k.flag)
        elif k.kind == "flagstr":
            # False/None = off (emit nothing, already skipped above when
            # cur == ref); True = on with the encoder's own const
            # default (bare flag); a str = on with an explicit filter
            # (flag + value).
            if cur:
                out.append(k.flag)
                if isinstance(cur, str):
                    out.append(cur)
        elif cur is not None:
            out += [k.flag, str(cur)]
    # Diff whole (flag[, value]) units, not individual tokens - a
    # per-token diff can filter a flag while keeping its value, emitting
    # a bare value with no flag. A unit is emitted only when it has no
    # exact match in base's units.
    base_units = _extra_units(base.get("extra", []))
    for unit in _extra_units(settings.get("extra", [])):
        if unit[0] == "--sparse-hold" and "--sparse-hold" in out:
            continue        # the knob's own value wins
        if unit not in base_units:
            out += list(unit)
    return out
