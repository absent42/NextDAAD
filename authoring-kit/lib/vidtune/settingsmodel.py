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
    # None: no rate typed; the encoder chooses (25, or uncompressed its fastest steady rate)
    Knob("fps",           "--fps",           "float",  None,     "basic"),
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


def _name(t):
    """An option's name: --opt=value reads as --opt (video.ps1 Get-OptName)."""
    return t.split("=", 1)[0] if t.startswith("--") and "=" in t else t


def _has(tokens, flag):
    return any(_name(t) == flag for t in tokens)


def _last_unit(tokens, flag):
    """The last unit of an option as written: --opt, --opt=value or --opt value."""
    unit = None
    for i, t in enumerate(tokens):
        if _name(t) != flag:
            continue
        unit = t
        if t == flag and i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
            unit = f"{t} {tokens[i + 1]}"
    return unit


def _drop(tokens, table):
    """(tokens without the options in table, dropped units as text). A value
    (table 1) is the next token unless it starts with "--"."""
    kept, dropped = [], []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if _name(t) in table:
            unit = [t]
            if t in table and table[t] and i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
                unit.append(tokens[i + 1])
            dropped.append(" ".join(unit))
            i += len(unit)
            continue
        kept.append(t)
        i += 1
    return kept, dropped


def drop_delta_only(tokens):
    """(tokens without DELTA_ONLY options, dropped units as text)."""
    return _drop(tokens, DELTA_ONLY)


# The clip's own options win over the global ones (video.ps1 Set-AsideGlobal).
ROUTE_OPTS = {"--direct": 0, "--compressed": 0, "--sparse-hold": 1}
DIRECT_ONLY = {"--direct-surface": 1, "--stall-budget": 1}


def _last_value(tokens, flag):
    v = None
    for i, t in enumerate(tokens):
        if t == flag and i + 1 < len(tokens):
            v = tokens[i + 1]
        elif t.startswith(flag + "="):
            v = t[len(flag) + 1:]
    return v


def shape_256(tokens):
    """A 256-wide picture of 192 lines or fewer as the shape options name it
    (video.ps1 Get-Shape256): --aspect with --width 256, else --shape, else a
    bare --width 256 ("256 wide"); None otherwise."""
    width = _last_value(tokens, "--width")
    if _has(tokens, "--aspect"):
        return "256 wide" if width == "256" else None
    if _has(tokens, "--shape"):
        shape = _last_value(tokens, "--shape")
        return shape if on_256_screen(shape) else None
    return "256 wide" if width == "256" else None


def _own_route(per):
    """(route, the clip's option that names it), or None when it names none."""
    if _has(per, "--direct"):
        return "uncompressed", "--direct"
    if _has(per, "--compressed"):
        return "compressed", "--compressed"
    if _has(per, "--sparse-hold"):
        value = _last_value(per, "--sparse-hold")
        return "compressed", "--sparse-hold" + (f" {value}" if value else "")
    if any(_has(per, f) for f in ("--aspect", "--shape", "--width")):
        s256 = shape_256(per)
        if s256:
            return "uncompressed", _last_unit(per, "--width" if s256 == "256 wide" else "--shape")
    return None


def two_routes(per):
    """The units of a clip line naming both routes (--direct beside --compressed
    or --sparse-hold), which the encoder refuses; None otherwise."""
    if not _has(per, "--direct"):
        return None
    other = [_last_unit(per, f) for f in ("--compressed", "--sparse-hold") if _has(per, f)]
    return ["--direct", *other] if other else None


def set_aside(glob, per, vid_fps=""):
    """(global tokens without those the clip's own overrule, notes). Set aside
    only on a conflict, so a vector without one is unchanged: a global --aspect
    against the clip's --shape; a global route against the clip's route (a
    256-wide shape is uncompressed), with direct-only options for compressed.
    Any other option in both is named; both stay (the clip's, later, is used)."""
    notes = []
    per_aspect = _has(per, "--aspect")
    if _has(per, "--shape") and not per_aspect and _has(glob, "--aspect"):
        glob, gone = _drop(glob, {"--aspect": 1, "--width": 1})
        notes.append(f"{_last_unit(per, '--shape')} replaces the global {' '.join(gone)}")
    if per_aspect and _has(glob, "--shape"):
        notes.append(f"{_last_unit(per, '--aspect')} replaces the global {_last_unit(glob, '--shape')}")
    own = _own_route(per)
    if own:
        named = {"uncompressed" if _name(t) == "--direct" else "compressed"
                 for t in glob if _name(t) in ROUTE_OPTS}
        if named - {own[0]}:
            table = dict(ROUTE_OPTS, **(DIRECT_ONLY if own[0] == "compressed" else {}))
            glob, gone = _drop(glob, table)
            notes.append(f"{own[1]} replaces the global {' '.join(gone)}")
    seen = set()
    for t in per:
        n = _name(t)
        if not n.startswith("--") or n in seen or n in DELTA_ONLY:
            continue
        seen.add(n)
        g, p = _last_unit(glob, n), _last_unit(per, n)
        if not g or g == p:
            continue
        fps_count = sum(1 for x in glob if _name(x) == "--fps")
        label = f"VIDFPS={vid_fps}" if n == "--fps" and vid_fps and fps_count == 1 \
            else f"the global {g}"
        notes.append(f"{p} replaces {label}")
    return glob, notes


def repeats(tokens, where):
    """Notes for an option given more than once in one line (video.ps1 Get-Repeats):
    the encoder uses the last; the earlier ones that differ are named."""
    units, order = {}, []
    for i, t in enumerate(tokens):
        n = _name(t)
        if not n.startswith("--") or n in DELTA_ONLY:
            continue
        if n != t:
            unit, key = t, t[len(n) + 1:]
        elif i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
            unit, key = f"{t} {tokens[i + 1]}", tokens[i + 1]
        else:
            unit, key = t, None
        if n not in units:
            units[n] = []
            order.append(n)
        units[n].append((unit, key))
    notes = []
    for n in order:
        last = units[n][-1]
        earlier = []
        for unit, key in units[n][:-1]:
            if key != last[1] and unit not in earlier:
                earlier.append(unit)
        if earlier:
            notes.append(f"{last[0]} replaces the earlier {', '.join(earlier)} in {where}")
    return notes


# VIDPROFILE (deprecated v1 name), honoured by video.ps1 without VIDASPECT: shape and own rate.
PROFILE_SHAPES = {"n0": "full", "n1": "classic", "n2": "classic-wide", "n3": "16:9",
                  "n4": "scope", "auto": ""}
PROFILE_FPS = {"n0": 12.5, "n1": 20, "n2": 25, "n3": 16.67, "n4": 20}


def profile_notes(vid_aspect, vid_fps, vid_profile):
    """video.ps1's lines for a VIDPROFILE without VIDASPECT: the deprecation note,
    or its refusal of an unknown name (the build stops there)."""
    if vid_aspect or not vid_profile:
        return []
    prof = vid_profile.lower()
    if prof not in PROFILE_SHAPES:
        return [f"ERROR: VIDPROFILE '{vid_profile}' unknown (and deprecated) - set VIDASPECT "
                f"instead (see CONFIG.BAT)"]
    shape = f"shape '{PROFILE_SHAPES[prof] or 'full'}'"
    if not vid_fps and prof in PROFILE_FPS:
        # every v1 rate is above the 10.17 sound floor: never raised
        return [f"note: VIDPROFILE is deprecated (v1 profiles are gone) - using {shape} and fps "
                f"{PROFILE_FPS[prof]:g} (v1 {prof}'s own rate); set VIDASPECT/VIDFPS instead"]
    return [f"note: VIDPROFILE is deprecated (v1 profiles are gone) - using {shape}; set "
            f"VIDASPECT instead"]


def fps_arg(vid_fps):
    """VIDFPS as video.ps1 passes it to --fps: a comma decimal (12,5) with a dot."""
    return vid_fps.replace(",", ".") if re.fullmatch(r"\d+,\d+", vid_fps) else vid_fps


def global_conflicts(vid_aspect, vid_fps, vid_opts, vid_profile=""):
    """The build's notes for VIDASPECT (or VIDPROFILE) or VIDFPS (or VIDPROFILE's
    rate) against VIDOPTS, and for an option repeated in VIDOPTS (video.ps1, before
    the clip loop). --aspect wins over --shape whatever the order; otherwise the
    later (VIDOPTS) one is used. VIDFPS is compared as passed (fps_arg), as video.ps1 does."""
    opts = split_opts(vid_opts)
    notes = []
    prof = "" if vid_aspect else (vid_profile or "").lower()
    aspect = vid_aspect or PROFILE_SHAPES.get(prof, "")
    try:
        shape = _shape_args(aspect) if aspect else []
    except ValueError:
        shape = []
    va = f"VIDASPECT={vid_aspect}" if vid_aspect else f"VIDPROFILE={vid_profile or ''}"
    fps_from = f"VIDFPS={vid_fps}"
    if not vid_fps and prof in PROFILE_FPS:
        vid_fps = f"{PROFILE_FPS[prof]:g}"
        fps_from = f"the rate of VIDPROFILE={vid_profile}"
    if shape and shape[0] == "--shape":
        if _has(opts, "--aspect"):
            notes.append(f"{_last_unit(opts, '--aspect')} in VIDOPTS replaces {va}")
        elif _has(opts, "--shape") and _last_value(opts, "--shape") != shape[1]:
            notes.append(f"{_last_unit(opts, '--shape')} in VIDOPTS replaces {va}")
    elif shape:
        if _has(opts, "--aspect"):
            if _last_value(opts, "--aspect") != shape[1]:
                notes.append(f"{_last_unit(opts, '--aspect')} in VIDOPTS replaces {va}")
        elif _has(opts, "--shape"):
            notes.append(f"{va} replaces {_last_unit(opts, '--shape')} in VIDOPTS")
    if vid_fps and _has(opts, "--fps") and _last_value(opts, "--fps") != fps_arg(vid_fps):
        notes.append(f"{_last_unit(opts, '--fps')} in VIDOPTS replaces {fps_from}")
    return notes + repeats(opts, "VIDOPTS")


def on_256_screen(shape):
    """True for a shape the encoder places on the 256-wide screen."""
    if shape in ("classic", "classic-wide"):
        return True
    m = re.fullmatch(r"256x(\d+)", str(shape or ""))
    return bool(m) and 1 <= int(m.group(1)) <= 192


COMPRESSED_ONLY = ("--compressed", "--sparse-hold")


def needs_direct(tokens):
    """The shape that makes a compressed arg vector play uncompressed (the
    sparse route refuses the 256-wide screen), else None. An explicit
    compressed route is left alone: video.ps1 refuses it, naming it."""
    if _has(tokens, "--direct"):
        return None
    if any(_has(tokens, f) for f in COMPRESSED_ONLY):
        return None
    return shape_256(tokens)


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


def same_meaning(a, b):
    """True when two clip vectors encode alike: videnc parses them to the same
    arguments (token order aside); a vector the encoder refuses only equals itself."""
    import contextlib
    import io
    if list(a) == list(b):
        return True
    _parse_vector([])
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            pa = _PARSER[0].parse_known_args(["input", "output", *a])
            pb = _PARSER[0].parse_known_args(["input", "output", *b])
    except SystemExit:
        return False
    return vars(pa[0]) == vars(pb[0]) and pa[1] == pb[1]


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


def width_error(text):
    """The encoder's refusal of a --width value in its own words, or None when it takes it."""
    import contextlib
    import io
    import videnc
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            videnc.main(["videnc", "<no input>", "<no output>", "--width", str(text)])
    except SystemExit as e:
        said = err.getvalue().strip().splitlines()[-1] if e.code == 2 else str(e)
        said = said.split("error: ", 1)[-1]
        return said if "--width" in said else None
    return None


def picture_shape(tokens, source_aspect=None):
    """The picture a vector with --width gets, as videnc.main derives it:
    dict(dims=(w, h) or None, notes=[its note lines]); h None when the height
    follows the source and source_aspect ((ratio, text) as
    videnc.probe_display_aspect, or None) is unknown. None without --width or
    when the encoder refuses the width or the ratio."""
    import videnc
    try:
        a = _parse_vector(tokens)
        if a.width is None or width_error(a.width):
            return None
        ratio = None if a.aspect is None else videnc.aspect_ratio(a.aspect)
        shape, notes = videnc.requested_shape(a, ratio, lambda: source_aspect)
    except SystemExit:
        return None
    if a.aspect is None and a.shape is not None:
        return dict(dims=None, notes=notes)     # the shape sets the picture, not --width
    return dict(dims=shape, notes=notes)


def picture_dims(tokens, source_aspect=None):
    """(width, height) the encoder gives a vector (videnc.requested_shape, then a
    preset's size); height None when it follows the source and source_aspect is
    None; None when the encoder refuses the vector."""
    import nxv2enc
    import videnc
    try:
        a = _parse_vector(tokens)
        if a.width is not None and width_error(a.width):
            return None
        ratio = None if a.aspect is None else videnc.aspect_ratio(a.aspect)
        shape, _ = videnc.requested_shape(a, ratio, lambda: source_aspect)
    except SystemExit:
        return None
    if isinstance(shape, tuple):
        return shape
    try:
        return nxv2enc.resolve_shape(shape)
    except ValueError:
        return None


def is_auto(tokens):
    """True when a clip vector chooses no route: the encoder's default applies."""
    route = vector_route(tokens)
    return route is not None and not route[1]


def clip_args(tokens):
    """A clip's full vector from its raw tokens, as video.ps1 builds it."""
    return normalize_args(tokens)


def compose(cfg, per):
    """(global then per-clip tokens as video.ps1 joins them, set-aside notes).
    A clip's --shape/--aspect leaves VIDASPECT out; a bare --width takes its
    height from the global shape's ratio (--shape X passed as --aspect X)."""
    shape = _shape_args(cfg.vid_aspect) if cfg.vid_aspect else []
    fps = ["--fps", fps_arg(cfg.vid_fps)] if cfg.vid_fps else []
    opts = split_opts(cfg.vid_opts)
    glob = shape + fps + opts
    va = f"VIDASPECT={cfg.vid_aspect}"
    notes = []
    if _has(per, "--shape") or _has(per, "--aspect"):
        if shape:
            own = _last_unit(per, "--aspect" if _has(per, "--aspect") else "--shape")
            notes.append(f"{own} replaces {va}")
            glob = fps + opts
    elif _has(per, "--width"):
        w = _last_unit(per, "--width")
        if _has(opts, "--aspect"):
            notes.append(f"{w} takes its height from the global {_last_unit(opts, '--aspect')}")
        elif shape and shape[0] == "--aspect":
            notes.append(f"{w} takes its height from {va}")
        elif _has(opts, "--shape"):
            notes.append(f"{w} takes its height from the ratio of the global "
                         f"{_last_unit(opts, '--shape')}")
        elif shape:
            notes.append(f"{w} takes its height from the ratio of {va}")
        if not _has(glob, "--aspect"):
            glob = ["--aspect" + t[len("--shape"):] if _name(t) == "--shape" else t for t in glob]
    glob, more = set_aside(glob, per, cfg.vid_fps)
    return glob + per, notes + more


def _raw_vector(cfg, num3, notes=False):
    if cfg.vidprofile and not cfg.vid_aspect:
        raise VidprofileUnsupported(
            "VIDPROFILE is deprecated and not supported by vidtune - "
            "set VIDASPECT in CONFIG.BAT instead")
    out = compose(cfg, split_opts(cfg.per_clip.get(num3, "")))
    return out[1] if notes else out[0]


def build_arg_vector(cfg, num3):
    return clip_args(_raw_vector(cfg, num3))


def set_aside_options(cfg, num3):
    """The build's "NNN: its own ..." notes for this clip, without the prefix."""
    return _raw_vector(cfg, num3, notes=True)


def retired_options(cfg, num3):
    """The DELTA_ONLY units build_arg_vector drops for this clip."""
    return drop_delta_only(_raw_vector(cfg, num3))[1]


def parse_opts(tokens):
    # --opt=value reads as --opt value
    tokens = [p for t in tokens for p in (t.split("=", 1) if _name(t) != t else [t])]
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


def _kit_base(cfg, opts=None):
    """Settings dict for 'kit defaults': encoder defaults + VIDASPECT/
    VIDFPS/VIDOPTS (per-clip NOT applied); opts: VIDOPTS tokens instead."""
    s = {k.name: k.default for k in KNOBS}
    s["extra"] = []
    if cfg.vid_aspect:
        sh = _shape_args(cfg.vid_aspect)
        if sh[0] == "--shape":
            s["shape"] = sh[1]
        else:
            s["aspect"] = sh[1]
    if cfg.vid_fps:
        s["fps"] = fps_arg(cfg.vid_fps)
    opts = split_opts(cfg.vid_opts) if opts is None else opts
    known, extra = parse_opts(drop_delta_only(opts)[0])
    s.update(known)
    s["extra"] = extra
    return s


def effective_settings(cfg, num3):
    per = split_opts(cfg.per_clip.get(num3, ""))
    s = _kit_base(cfg, set_aside(split_opts(cfg.vid_opts), per)[0])
    known, extra = parse_opts(drop_delta_only(per)[0])
    # the clip's own options at the kit's value: saved again, so the line keeps its meaning
    base = _kit_base(cfg)
    explicit = [n for n, v in known.items() if v == base.get(n)]
    if explicit:
        s["explicit"] = explicit
    s.update(known)
    s["extra"] = s["extra"] + extra
    if not s.get("direct") and needs_direct(drop_delta_only(compose(cfg, per)[0])[0]):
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
    explicit = set(settings.get("explicit") or ())
    out = []
    for k in KNOBS:
        cur, ref = settings.get(k.name), base.get(k.name)
        if cur == ref and k.name not in explicit:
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
    # a cleared kit-wide shape is the default shape: --shape full sets the global one aside
    if "--shape" not in out and (
            (settings.get("shape") in (None, "full") and base.get("shape") not in (None, "full"))
            or (settings.get("aspect") is None and base.get("aspect") is not None)):
        out += ["--shape", "full"]
    # Diff whole (flag[, value]) units, not individual tokens - a
    # per-token diff can filter a flag while keeping its value, emitting
    # a bare value with no flag. A unit is emitted only when it has no
    # exact match in base's units.
    base_units = _extra_units(base.get("extra", []))
    for unit in _extra_units(settings.get("extra", [])):
        if unit[0] in ("--sparse-hold", "--fps") and unit[0] in out:
            continue        # the knob's own value wins
        if unit not in base_units:
            out += list(unit)
    return out
