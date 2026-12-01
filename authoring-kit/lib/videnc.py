#!/usr/bin/env python3
"""
authoring-kit/lib/videnc.py - CLI for NextDAAD's native NXV v2 video
format (the only format this tool produces or reads). The format
constraint is authoring-kit/docs/reference/video-format.html;
nxv2enc.py and nxv2dec.py are the encoder pipeline and reference
decoder - this file is a thin CLI shell around nxv2enc.encode().

The one canonical copy: it ships in the authoring kit, and the repo's
own test harness (build-tests.ps1 -Vid) consumes it from here. The
default ffmpeg path resolves relative to this file (authoring-kit/
tools/ffmpeg/); repo callers pass --ffmpeg explicitly.

Shape: --shape picks one of five presets (full/16:9/scope/classic/
classic-wide, see nxv2enc.PRESETS) or an explicit WIDTHxHEIGHT, width
4-320 in steps of 4 and height 1-256, centred on the 320 surface; a
256-wide picture of 192 lines or fewer plays only uncompressed
(--direct). --aspect derives a FREE height for a given width from a
target displayed aspect ratio (e.g. --width 320 --aspect 2.35 for true
cinema scope), correcting for the Layer 2 pixel shape, 16:15 at both
widths (nxv2enc.derive_free_height). --fps is independent of shape - default
25 compressed; uncompressed (--direct, or the fallback) with no --fps,
the fastest rate up to 25 the shape keeps on time
(nxv2enc.uncompressed_best_fit). A given --fps is never changed: the
fallback writes uncompressed only at it, and warns where, with no rate
given, the clip would have gone uncompressed.

Audio: 15625 Hz, chosen so the CTC time constant divides cleanly on
every video mode (nxv2enc.RATE_STEREO); stereo or mono on either route
(--direct-sound). A mono SOURCE is duplicated into both channels of a
stereo clip. Samples/frame = round(rate/fps) - the achieved rate
drifts a few Hz from nominal on some fps values.

Cropping: the source's own pixel dimensions are always probed (ffmpeg
-i stderr) and, as displayed (its sample aspect, [SAR a:b], applied),
compared against the target shape as displayed (16:15 pixels). If they
differ, the source is CENTER-CROPPED to that ratio before scaling - never
stretched/squashed. See compute_center_crop's own docstring for the
exact arithmetic.

Retiming: the Next composites at 50 Hz, so 25 fps is the only
cadence-clean playback rate, and almost no source material is 25p.
Whenever the probed source rate differs from --fps, the frames are
BLENDED to the target rate by default (retime_plan below has the
filter strings). A source already at the target is left completely
alone. --retime drop uses nearest-frame selection instead; --retime
mci opts into motion-compensated interpolation for slow global motion
(pans/zooms).

Routes: compressed (full pictures at scene changes, changed bytes
after, walked on the player's three-screen timeline) or uncompressed
(--direct: full pictures at a steady rate). With no route given the
clip is compressed, or uncompressed where that plays better
(resolve_route, nxv2enc._encode_sparse_route). --report writes the
BuildReport (rates, on-time share, PSNR, bytes) as JSON. The old
compressed format's options are parsed only to be refused (RETIRED).

The clip is written to OUTPUT.part beside OUTPUT and renamed on success,
so a refused or interrupted encode leaves no partial file.

Requires: Python 3, Pillow, numpy. An ffmpeg binary is required at run
time (default: the project's own tools/ffmpeg/bin/ffmpeg,
override with --ffmpeg).
"""

import argparse
import errno
import os
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

try:
    from PIL import Image   # noqa: F401 - import-guard only; nxv2enc.py does the real Pillow work
except ImportError:
    print("error: Pillow is required (pip install Pillow)", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FFMPEG = ROOT / "tools" / "ffmpeg" / "bin" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")

# Source-rate retiming. See retime_plan for the filter strings.
RETIME_MODES = ("blend", "drop", "mci")
RETIME_MODE_DEFAULT = "blend"
# Source/target rates closer together than this (in fps) count as the
# SAME rate and no retiming filter is inserted at all. It only has to
# absorb ffmpeg's own banner rounding - the banner prints two decimals
# ("29.97 fps" for 30000/1001 = 29.970030), so 0.02 covers that with
# room to spare while still separating every pair of real broadcast
# rates (the closest are 23.976 and 24, 0.024 apart).
RETIME_FPS_TOLERANCE = 0.02
# Blended retiming runs at an INTERMEDIATE resolution, this multiple of
# the target shape on each axis, then scales down to the target -
# blending before the downscale keeps detail whose displacement carries
# the motion, which blending straight at the target resolution loses.
RETIME_INTERMEDIATE_SCALE = 4

# Route of a clip given no route option (resolve_route).
DEFAULT_ROUTE = "compressed"    # with the fallback to uncompressed (nxv2enc._encode_sparse_route)


def fps_arg(fps: Fraction) -> str:
    """ffmpeg -r argument string for an exact rational frame rate."""
    if fps.denominator == 1:
        return str(fps.numerator)
    return f"{fps.numerator}/{fps.denominator}"


def run_ffmpeg(ffmpeg, args, what):
    cmd = [str(ffmpeg), "-y", "-v", "error"] + args
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode("utf-8", "replace"))
        raise SystemExit(f"error: ffmpeg failed extracting {what} "
                          f"(exit {proc.returncode})")
    return proc.stdout


def _probe_stderr(ffmpeg, input_path, timeout=None):
    """Runs ffmpeg -i <input_path> with no output and returns its stderr
    banner text (source info: dimensions, stream list) - the single
    shared probe invocation behind probe_dimensions and probe_has_audio,
    so a caller needing both only pays for one ffmpeg process."""
    probe = subprocess.run(
        [str(ffmpeg), "-i", str(input_path)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    return probe.stderr.decode("utf-8", "replace")


def probe_dimensions(ffmpeg, input_path, stderr=None):
    """Returns (width, height) of the source's own first video stream,
    read from ffmpeg's own stderr banner (no ffprobe dependency - the
    same probe the center-crop math below and nxv2enc's --shape auto
    picker both need, shared so there is only one implementation). Pass
    stderr= to reuse an already-fetched _probe_stderr() banner."""
    if stderr is None:
        stderr = _probe_stderr(ffmpeg, input_path)
    m = re.search(r",\s*(\d{2,5})x(\d{2,5})[,\s]", stderr)
    if not m:
        raise SystemExit(
            "error: could not detect the source's own dimensions from "
            "ffmpeg's own output")
    return int(m.group(1)), int(m.group(2))


def probe_has_audio(ffmpeg, input_path, stderr=None):
    """True if ffmpeg's own stderr banner for input_path lists an audio
    stream (a "Stream #n:n(...): Audio: ..." line). Used by nxv2enc's
    _extract_source to skip a doomed audio extraction (and the scary raw
    ffmpeg stderr it prints on the way down) when the source is
    video-only, e.g. both SP15 research demo clips. Pass stderr= to
    reuse an already-fetched _probe_stderr() banner."""
    if stderr is None:
        stderr = _probe_stderr(ffmpeg, input_path)
    return re.search(r"Stream #\d+:\d+.*:\s*Audio:", stderr) is not None


def probe_source_fps(ffmpeg, input_path, stderr=None):
    """Returns the source's own nominal frame rate as a float, read from
    the SAME ffmpeg stderr banner probe_dimensions() already parses (the
    "..., 1920x1080 [SAR 1:1 DAR 16:9], 25137 kb/s, 29.97 fps, 29.97
    tbr, ..." video-stream line), or None if the banner carries no fps
    field at all - some containers report only tbr, and an unknown rate
    must not be guessed at. Detection therefore costs no extra probe:
    pass stderr= to reuse an already-fetched _probe_stderr() banner, as
    nxv2enc._extract_source does.

    The banner value is ROUNDED to two decimals by ffmpeg itself, so
    29.97 here is really 30000/1001 - which is exactly why the
    same-rate test below is a tolerance and not an equality."""
    if stderr is None:
        stderr = _probe_stderr(ffmpeg, input_path)
    m = re.search(r",\s*(\d+(?:\.\d+)?)\s+fps[,\s]", stderr)
    if not m:
        return None
    return float(m.group(1))


def aspect_ratio(text):
    """The displayed ratio of an --aspect value: a number, a shape preset or
    WIDTHxHEIGHT (that shape as the Next shows it). SystemExit otherwise."""
    import nxv2enc
    t = str(text)
    try:
        r = float(t)
    except ValueError:
        r = None
        m = re.fullmatch(r"(\d+)x(\d+)", t.lower())
        dims = nxv2enc.PRESETS.get(t) or (m and (int(m.group(1)), int(m.group(2))))
        if dims and dims[1]:
            r = nxv2enc.display_aspect(*dims)
        if r is None:
            raise SystemExit(f"error: --aspect {t}: give a number (e.g. 2.35), a shape preset "
                             f"or WIDTHxHEIGHT") from None
    if not r > 0:
        raise SystemExit(f"error: --aspect must be above 0, got {t}")
    return r


def probe_display_aspect(ffmpeg, input_path, stderr=None):
    """(ratio, text) of the source as displayed: its DAR when the banner gives
    one (a non-square sample aspect), else width/height."""
    if stderr is None:
        stderr = _probe_stderr(ffmpeg, input_path)
    w, h = probe_dimensions(ffmpeg, input_path, stderr=stderr)
    m = _banner_sar(stderr, w, h)
    if m and int(m[3]):
        return int(m[2]) / int(m[3]), f"{m[2]}:{m[3]}"
    g = __import__("math").gcd(w, h)
    return w / h, f"{w // g}:{h // g}"


def limit_note(width, height, aspect=None):
    """The note for a height derived from a ratio and limited to `height` lines;
    aspect: the --aspect text, None for the source's own ratio."""
    asked, ratio = (f"--aspect {aspect} asks for", "the asked ratio") if aspect is not None \
        else ("the source asks for", "the source's ratio")
    if width == 256:
        return (f"note: {asked} a picture taller than 192 lines, the most a 256-wide shape "
                f"takes from a ratio; the height is limited to {height} lines, so the picture is "
                f"not at {ratio} - a taller 256-wide picture needs an explicit 256xHEIGHT shape")
    if aspect is not None:
        return (f"note: {asked} a picture taller than the screen; the height is limited to "
                f"{height} lines, so the picture is not at {ratio}")
    return (f"note: the source is too tall for {width} wide; the height is limited to "
            f"{height} lines, so the picture is not at {ratio}")


def requested_shape(args, ratio, source_aspect):
    """(shape, notes) of parsed args as main resolves them: shape a preset name, None
    (full) or (width, height), height None when it follows the source and
    source_aspect() gives None. source_aspect: called for a bare --width only,
    returns (ratio, text) as probe_display_aspect. SystemExit on a malformed --shape."""
    import nxv2enc
    notes = []
    shape = None
    if args.width is not None and args.aspect is None and args.shape is not None:
        notes.append(f"note: --shape {args.shape} sets both width and height; --width "
                     f"{args.width} is set aside")
    elif args.width is not None and args.aspect is None:
        # no ratio given: the source's own displayed ratio at this width
        width, src = args.width, source_aspect()
        shape = (width, None)
        if src is not None:
            height, clamped = nxv2enc.free_height(width, src[0])
            shape = (width, height)
            notes.append(f"note: --width {width}: source is {src[1]} -> {width}x{height}")
            if clamped:
                notes.append(limit_note(width, height))
    if args.aspect is not None:
        width = args.width or 320
        height, clamped = nxv2enc.free_height(width, ratio)
        shape = (width, height)
        if args.shape is not None:
            notes.append(f"note: --aspect {args.aspect} sets the shape; --shape {args.shape} "
                         f"is set aside")
        notes.append(f"note: --aspect {args.aspect}: width {width} -> free height {height}")
        if clamped:
            notes.append(limit_note(width, height, args.aspect))
    elif args.width is not None and args.shape is None:
        pass
    elif args.shape is not None and "x" in args.shape.lower() and args.shape not in nxv2enc.PRESETS:
        w_str, h_str = args.shape.lower().split("x", 1)
        try:
            shape = (int(w_str), int(h_str))
        except ValueError:
            raise SystemExit(f"error: --shape {args.shape}: not a preset name or "
                             f"WIDTHxHEIGHT") from None
    else:
        shape = args.shape   # a preset name, or None (default: "full")
    return shape, notes


def retime_plan(src_fps, target_fps, width, height, mode=RETIME_MODE_DEFAULT):
    """Returns (stages, report_line): the ffmpeg -vf stages that carry
    the frames from the (already-applied) crop to the target surface,
    and the one-line report of what was decided.

    The target rate is FIXED by the hardware, not chosen here: the Next
    composites at 50 Hz, so 25 fps is the only cadence-clean rate, and
    every source not already at it is resampled in TIME on the way in.
    blend is the default because it gives the lowest judder for the
    least byte cost across ordinary content; mci is opt-in - best on
    slow global motion, but optical flow tears on non-rigid motion and
    costs far more encode time.

    mode "mci" uses the TARGET-resolution preset (minterpolate after
    the downscale, not before it): the intermediate-resolution presets
    score somewhat better but cost an order of magnitude more encode
    time, not a defensible default for an opt-in flag.

    Passing src_fps=None (rate not detectable from the banner) falls
    back to nearest-frame selection rather than blending against a
    guessed rate."""
    if mode is None:
        mode = RETIME_MODE_DEFAULT
    if mode not in RETIME_MODES:
        raise SystemExit(f"error: --retime must be one of "
                          f"{'/'.join(RETIME_MODES)}, got {mode!r}")
    target = float(target_fps)
    plain = [f"scale={width}:{height}"]
    tgt_str = f"{target:g}"
    if src_fps is None:
        return plain, (f"  retime: source rate not detected - target "
                       f"{tgt_str} fps, drop (nearest source frame)")
    src_str = f"{float(src_fps):g}"
    if abs(float(src_fps) - target) <= RETIME_FPS_TOLERANCE:
        return plain, (f"  retime: source {src_str} fps already at "
                       f"{tgt_str} fps target - not retimed")
    if mode == "drop":
        return plain, (f"  retime: source {src_str} fps -> target "
                       f"{tgt_str} fps, drop (nearest source frame)")
    # Exact rational for the filter's own fps option - the same
    # limit_denominator(1000) nxv2enc uses for the encode rate, so
    # e.g. --fps 16.67 becomes 50/3 here too, not a truncated decimal.
    fps_frac = (target_fps if isinstance(target_fps, Fraction)
                else Fraction(target_fps).limit_denominator(1000))
    tgt_arg = fps_arg(fps_frac)
    if mode == "mci":
        stages = [f"scale={width}:{height}",
                  f"minterpolate=fps={tgt_arg}:mi_mode=mci:"
                  f"mc_mode=obmc:me_mode=bilat"]
        return stages, (f"  retime: source {src_str} fps -> target "
                        f"{tgt_str} fps, mci (minterpolate obmc/bilat "
                        f"at {width}x{height})")
    inter_w = width * RETIME_INTERMEDIATE_SCALE
    inter_h = height * RETIME_INTERMEDIATE_SCALE
    stages = [f"scale={inter_w}:{inter_h}",
              f"framerate=fps={tgt_arg}",
              f"scale={width}:{height}"]
    return stages, (f"  retime: source {src_str} fps -> target "
                    f"{tgt_str} fps, blend (framerate filter at "
                    f"{inter_w}x{inter_h})")


def probe_sample_aspect(ffmpeg, input_path, stderr=None):
    """The source's sample (pixel) aspect as a Fraction from the banner's
    [SAR a:b ...]; 1 when the banner gives none."""
    if stderr is None:
        stderr = _probe_stderr(ffmpeg, input_path)
    w, h = probe_dimensions(ffmpeg, input_path, stderr=stderr)
    m = _banner_sar(stderr, w, h)
    if m and int(m[0]) and int(m[1]):
        return Fraction(int(m[0]), int(m[1]))
    return Fraction(1)


def _banner_sar(stderr, w, h):
    """(sar_n, sar_d, dar_n, dar_d) strings from the WxH stream line, or None.
    ffmpeg prints the codec's "[SAR a:b DAR c:d]" and, when the container
    differs (Matroska), a later ", SAR a:b DAR c:d"; the last one is used."""
    line = re.search(rf"{w}x{h}\b[^\n]*", stderr)
    found = re.findall(r"SAR (\d+):(\d+) DAR (\d+):(\d+)", line.group(0)) if line else []
    return found[-1] if found else None


def compute_center_crop(src_w, src_h, target_w, target_h, sar=1):
    """Returns (crop_w, crop_h, crop_x, crop_y) that center-crops a
    src_w x src_h source down to the DISPLAYED ratio of a target_w x
    target_h picture (target_w/target_h times nxv2enc.PIXEL_ASPECT, the
    16:15 Layer 2 pixel; source pixels sar wide to 1 tall, as displayed),
    or None if the aspect already matches
    exactly (no crop needed). Never upsamples/stretches - only trims the
    dimension that makes the source relatively too wide or too tall:
    src wider than target (src_aspect > target_aspect) crops the sides
    (crop_w < src_w, crop_h = src_h); src narrower/taller than target
    crops top/bottom (crop_h < src_h, crop_w = src_w). The result is
    then a straight aspect-preserving scale to target_w x target_h -
    see extract_video's own caller."""
    import nxv2enc
    sar = Fraction(sar)
    src_aspect = Fraction(src_w, src_h) * sar
    target_aspect = Fraction(target_w, target_h) * nxv2enc.PIXEL_ASPECT
    if src_aspect == target_aspect:
        return None
    # an extreme shape (320x1) rounds to 0: at least 2, never past the source
    if src_aspect > target_aspect:
        crop_h = src_h
        crop_w = round(Fraction(src_h) * target_aspect / sar)
        crop_w = min(max(crop_w - crop_w % 2, 2), src_w)
    else:
        crop_w = src_w
        crop_h = round(Fraction(src_w) * sar / target_aspect)
        crop_h = min(max(crop_h - crop_h % 2, 2), src_h)
    crop_x = (src_w - crop_w) // 2
    crop_y = (src_h - crop_h) // 2
    return crop_w, crop_h, crop_x, crop_y


def extract_video(ffmpeg, input_path, start, duration, width, height, fps,
                   crop=None, stages=None):
    """stages: the -vf stages from the crop to the target surface, as
    built by retime_plan. None means the plain "scale=W:H" that was the
    only thing here before retiming existed - so an unretimed call is
    byte-identical to the pre-SP17 one, output "-r" included (the -r
    stays in every case: with a retiming filter already at the target
    rate it is a no-op, and without one it IS the retiming)."""
    args = []
    if start:
        args += ["-ss", start]
    args += ["-i", str(input_path)]
    if duration:
        args += ["-t", str(duration)]
    vf = []
    if crop:
        crop_w, crop_h, crop_x, crop_y = crop
        vf.append(f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y}")
    vf += list(stages) if stages else [f"scale={width}:{height}"]
    args += ["-vf", ",".join(vf),
              "-r", fps_arg(fps),
              "-pix_fmt", "rgb24", "-f", "rawvideo", "-an", "pipe:1"]
    raw = run_ffmpeg(ffmpeg, args, "video")
    frame_stride = width * height * 3
    nframes = len(raw) // frame_stride
    return raw[:nframes * frame_stride], nframes


def extract_audio(ffmpeg, input_path, start, duration, channels, rate):
    """Decode the source audio to 8-bit unsigned PCM at `rate`.

    channels 2 (every layout but raw): -ac 2, so a MONO source is
    upmixed transparently (duplicated into both channels). channels 1
    (raw layout only): -ac 1 for every source, ffmpeg's own downmix.
    Anything else is asserted, so a caller that drifted fails here
    rather than writing a file the player refuses at open."""
    assert channels in (1, 2), f"NXV audio is 1 (raw only) or 2 channels, got {channels}"
    args = []
    if start:
        args += ["-ss", start]
    args += ["-i", str(input_path)]
    if duration:
        args += ["-t", str(duration)]
    args += ["-vn", "-ac", str(channels), "-ar", str(rate),
              "-f", "u8", "pipe:1"]
    return run_ffmpeg(ffmpeg, args, "audio")


# Options of the old compressed format, kept parseable for the refusal.
RETIRED = "retired: the build drops it and the compressed route refuses it"


def build_parser():
    import nxv2enc

    # allow_abbrev off: the build reads options by their full names
    ap = argparse.ArgumentParser(
        description="Encode a video file into NextDAAD's native NXV v2 "
                    "format (see docs/reference/video-format.html).", allow_abbrev=False)
    ap.add_argument("input", help="any video file ffmpeg can read")
    ap.add_argument("output", help="destination .VID file")
    ap.add_argument("--shape", default=None,
                     help="shape preset (full/16:9/scope/classic/"
                          "classic-wide, default: full) or an explicit "
                          "WIDTHxHEIGHT (width 4-320 in steps of 4, height "
                          "1-256; without --direct the picture plays on "
                          "the 320 wide screen, so 256x1-192, classic and "
                          "classic-wide need --direct)")
    ap.add_argument("--width", type=int, default=None,
                     help="picture width, 4-320 in steps of 4; the height follows "
                          "from --aspect, or without it from the source's own "
                          "displayed shape (a --shape sets both and wins)")
    ap.add_argument("--aspect", default=None,
                     help="derive a free height for --width (default 320) from a "
                          "displayed aspect ratio: a number (w/h, e.g. 2.35 for "
                          "cinema scope), or a shape preset or WIDTHxHEIGHT for "
                          "that shape's ratio - see nxv2enc.free_height; "
                          "overrides --shape")
    ap.add_argument("--fps", type=float, default=None,
                     help="frames per second (default: 25; with --direct, the "
                          "fastest rate up to 25 at which the shape keeps up). "
                          "A rate given here is never changed: with no route "
                          "given, a clip that would have gone uncompressed "
                          "with no rate gets a warning")
    ap.add_argument("--retime", choices=list(RETIME_MODES),
                     default=RETIME_MODE_DEFAULT,
                     help="how to resample the source in TIME when its "
                          "own frame rate differs from --fps (default: "
                          "blend). 'blend' = linear-blend the two "
                          "neighbouring source frames (lowest judder, "
                          "near-zero byte cost). 'drop' = nearest source "
                          "frame (freezes/drops to match --fps). 'mci' = "
                          "motion-compensated interpolation, opt-in, "
                          "best on slow global motion. A source already "
                          "at --fps is never retimed")
    ap.add_argument("--dither", type=float, default=None, metavar="AMP",
                     help="dither strength, 0.0-1.0 (default: 0.5). In "
                          "the default offset mode it is the blue-noise "
                          "offset depth as a fraction of one lattice "
                          "quantization step (0 = pure nearest-colour "
                          "snap, 1 = a full step). In --dither-mode "
                          "mixture it is the fraction of each pixel's "
                          "quantization error the dither is asked to "
                          "correct (0 = no dither, 1 = the local mean "
                          "reproduces the source)")
    ap.add_argument("--dither-mode", dest="dither_mode",
                     choices=list(nxv2enc.DITHER_MODES),
                     default=nxv2enc.DITHER_MODE_DEFAULT,
                     help="dithering algorithm (default: offset). "
                          "'offset' = one global blue-noise offset per "
                          "pixel, then nearest-colour. 'mixture' = "
                          "Yliluoma positional mixture dithering "
                          "(32-slot luminance-sorted candidate list "
                          "indexed by the same blue-noise tile), opt-in: "
                          "recovers gradients better on some content but "
                          "loses per-pixel PSNR and carries a per-channel "
                          "mean bias")
    ap.add_argument("--no-merge", dest="no_merge", action="store_true",
                     help=f"{RETIRED} (it turned off gap merging)")
    ap.add_argument("--byte-cap", dest="byte_cap", type=float, default=None,
                     help=f"{RETIRED} (a per-frame byte cap)")
    ap.add_argument("--stream-budget", dest="stream_budget", type=float,
                     default=None,
                     help=f"{RETIRED} (a streaming budget)")
    ap.add_argument("--budget-target", dest="budget_target", type=float,
                     default=None, metavar="UTIL",
                     help=f"{RETIRED} (a target supply use)")
    ap.add_argument("--tile-slack", dest="tile_slack", type=float,
                     default=None, metavar="FRAC",
                     help=f"{RETIRED} (finer tiles bought from the supply "
                          f"headroom, CAP {nxv2enc.TILE_SLACK_MAX:.1f})")
    ap.add_argument("--direct", action="store_true",
                     help="uncompressed route: every frame stored as a "
                          "full picture (a palette on each scene's first "
                          "picture) and shown tear-free through a third "
                          "screen (80K more memory while it plays). "
                          "--shape WxH may be any width 4-320 in steps of "
                          "4 and any height 1-256, centred on the 320 wide "
                          "screen. Without --fps: the fastest steady rate "
                          "up to 25 at which the shape keeps up (320x256: "
                          "18.92 stereo, 20.27 mono; 320x192 and smaller "
                          "at 25). With --fps: that rate, refused when the "
                          "shape cannot keep up at it, naming the rates "
                          "and the tallest picture that can. A frame at "
                          "back-to-back scene cuts may be left out")
    ap.add_argument("--compressed", action="store_true",
                     help=f"compressed route (full screen, variable "
                          f"frame rate), carried out even when it plays fewer "
                          f"frames a second than the uncompressed route, with "
                          f"a warning then. Not with --direct. With neither "
                          f"(the default): compressed, uncompressed at the "
                          f"fastest rate the shape keeps when that plays "
                          f"more frames a second or compressed shows under "
                          f"{round(100 * nxv2enc.ROUTE_ON_TIME_MIN)} in 100 "
                          f"frames on time; with --fps, uncompressed only at "
                          f"that rate, else compressed with a warning")
    ap.add_argument("--direct-surface", dest="direct_surface",
                     choices=("auto", "256", "320"), default=None,
                     help="Layer 2 surface of a --direct picture (default: "
                          "auto). Uncompressed clips play on the 320 wide "
                          "screen, so auto and 320 are the same and 256 is "
                          "refused. Only with --direct")
    ap.add_argument("--direct-sound", dest="direct_sound",
                     choices=("auto", "stereo", "mono"), default=None,
                     help="sound of the clip (default: auto). "
                          "Uncompressed: stereo when it keeps the rate at "
                          "this shape, else mono with a note, else "
                          "refused; stereo or mono forces the form and "
                          "refuses a shape and rate it does not keep. "
                          "Compressed: stereo when nine frames in ten "
                          "arrive on time with it, else mono with a "
                          "message; stereo or mono forces the form")
    ap.add_argument("--sparse-hold", dest="sparse_hold",
                     choices=nxv2enc.SPARSE_HOLDS, default=None,
                     help="what the quantiser keeps colours steady "
                          "against (default: hidden - the picture on the "
                          "screen being painted, which changes fewer "
                          "bytes; previous - the picture shown before). "
                          "Only without --direct")
    ap.add_argument("--stall-budget", dest="stall_budget",
                     choices=("off", "measured"), default=None,
                     help="measured allows for the bench card's longest "
                          "pause on every uncompressed frame, which lowers "
                          "the rates a shape keeps; default: off. With "
                          "--direct, or with no route given (the "
                          "uncompressed fallback)")
    ap.add_argument("--direct-transport-factor", dest="direct_transport_factor",
                     type=float, default=None, metavar="F",
                     help="moves the uncompressed limits for a card "
                          "slower (above 1) or faster (below 1) than the "
                          "one they were measured on: scales the card's "
                          "time per byte (default 1.00, 0.5 to 2.0). With "
                          "--direct, or with no route given (the "
                          "uncompressed fallback)")
    ap.add_argument("--prefilter", nargs="?", const="hqdn3d=2:1.5:3:2.25",
                     default=None, metavar="FILTER",
                     help="light temporal denoise before scaling, off "
                          "unless given: an ffmpeg filter string, or bare "
                          "--prefilter for hqdn3d=2:1.5:3:2.25 (half the "
                          "hqdn3d defaults). Source grain changes pixels "
                          "on every frame; denoising trades a little "
                          "texture for fewer changed pixels")
    ap.add_argument("--kf-cadence", dest="kf_cadence", type=float,
                     default=None, metavar="SECONDS",
                     help=f"{RETIRED} (a refresh cadence in seconds)")
    ap.add_argument("--start", help="ffmpeg -ss start time (HH:MM:SS)")
    ap.add_argument("--duration", help="clip duration in seconds")
    ap.add_argument("--report", help="write the BuildReport as JSON to "
                                      "this path (default: none)")
    ap.add_argument("--ffmpeg", default=str(DEFAULT_FFMPEG),
                     help=f"ffmpeg binary (default: {DEFAULT_FFMPEG})")
    return ap


def resolve_route(args):
    """(route, explicit, fallback) of an argument vector (list, without the
    input and output) or parsed arguments. Explicit: --direct (uncompressed),
    --compressed or --sparse-hold (compressed). Otherwise DEFAULT_ROUTE with
    the fallback."""
    if not isinstance(args, argparse.Namespace):
        args = build_parser().parse_args(["input", "output", *args])
    if args.compressed and args.direct:
        raise SystemExit("error: --compressed and --direct choose different routes; give one of them")
    if args.direct:
        return "uncompressed", True, False
    if args.compressed or args.sparse_hold is not None:
        return "compressed", True, False
    return DEFAULT_ROUTE, False, True


def _route_why(args, explicit):
    """The start line's reason for the route."""
    if explicit:
        flag = "--direct" if args.direct else "--compressed" if args.compressed else "--sparse-hold"
        return f"{flag} asks for it"
    return ("no route given, the kit default; uncompressed instead when that plays more frames "
            "a second or compressed shows too few on time")


def _check_writable(path, what, probe):
    """SystemExit in one line when `path` cannot be written; `probe`, a file
    beside it, is created and removed to test the folder."""
    if path.is_dir():
        raise SystemExit(f"error: {what} {path} is a folder; give a file name")
    if not path.parent.is_dir():
        raise SystemExit(f"error: {what} {path}: the folder {path.parent} does not exist")
    try:
        open(probe, "wb").close()
        probe.unlink()
    except OSError as e:
        raise SystemExit(f"error: cannot write {what} {path}: {e.strerror or e}") from None


_WRITE_ERRNOS = {errno.ENOSPC, errno.EFBIG, errno.EROFS, getattr(errno, "EDQUOT", errno.ENOSPC)}


def _os_error_line(e, temps, input_path):
    """The one-line error of an OSError from the encode: a write failure names the
    file being written (temps: temporary name -> final name); any other names its file."""
    name = None if e.filename is None else Path(e.filename)
    final = next((dst for src, dst in temps.items() if src is not None and name == src), None)
    if final is None and name is not None and name in temps.values():
        final = name
    if final is None and name is None and e.errno in _WRITE_ERRNOS:
        final = next(iter(temps.values()))
    if final is not None:
        return f"error: cannot write {final}: {e.strerror or e}"
    return f"error: {name if name is not None else input_path}: {e.strerror or e}"


def main(argv):
    import nxv2enc

    args = build_parser().parse_args(argv[1:])
    route, explicit, fallback = resolve_route(args)
    sparse = not args.direct and nxv2enc.COMPRESSED_LAYOUT == "sparse"
    given = [name for name, v in (("--direct-surface", args.direct_surface),
                                  ("--direct-sound", None if sparse else args.direct_sound),
                                  ("--stall-budget", None if sparse and fallback
                                   else args.stall_budget)) if v is not None]
    if given and not args.direct:
        raise SystemExit(f"error: {', '.join(given)} needs --direct")
    if args.fps is not None and not args.fps > 0:
        raise SystemExit(f"error: --fps must be above 0, got {args.fps:g}")
    ratio = None if args.aspect is None else aspect_ratio(args.aspect)
    if args.width is not None and not (4 <= args.width <= 320 and args.width % 4 == 0):
        raise SystemExit(f"error: --width {args.width}: the width is 4-320 in steps of 4")
    if args.sparse_hold is not None and not sparse:
        raise SystemExit("error: --sparse-hold applies only without --direct")
    if given and nxv2enc.DIRECT_LAYOUT == "old":
        raise SystemExit(f"error: {', '.join(given)}: raw layout only; the old "
                         f"direct layout takes none of these options")
    allfull = args.direct and nxv2enc.DIRECT_LAYOUT == "allfull"
    if allfull and args.direct_surface == "256":
        raise SystemExit(nxv2enc.ALLFULL_SURFACE_REFUSAL)

    input_path = Path(args.input)
    if not input_path.exists():
        raise SystemExit(f"error: input not found: {input_path}")
    ffmpeg = Path(args.ffmpeg)
    if not ffmpeg.exists():
        raise SystemExit(f"error: ffmpeg not found at {ffmpeg}")

    # Both scale the per-frame decode-T/byte caps (nxv2enc.encode_clip's
    # cap_bytes_frac and budget_scale), which must stay in (0, 1].
    if args.byte_cap is not None and not (0 < args.byte_cap <= 1.0):
        raise SystemExit(f"error: --byte-cap must be in (0, 1], got {args.byte_cap}")
    if args.stream_budget is not None and not (0 < args.stream_budget <= 1.0):
        raise SystemExit(f"error: --stream-budget must be in (0, 1], got {args.stream_budget}")
    if args.budget_target is not None and not (0 < args.budget_target <= 1.0):
        raise SystemExit(f"error: --budget-target must be in (0, 1], got {args.budget_target}")
    if args.dither is not None and not (0.0 <= args.dither <= 1.0):
        raise SystemExit(f"error: --dither must be in [0, 1], got {args.dither}")
    if args.kf_cadence is not None and args.kf_cadence < 0:
        raise SystemExit(f"error: --kf-cadence must be >= 0 seconds "
                         f"(0 disables), got {args.kf_cadence}")
    # Expert override, bounded to reject an obvious typo rather than a
    # real probe value.
    if args.direct_transport_factor is not None and not (
            0.5 <= args.direct_transport_factor <= 2.0):
        raise SystemExit(f"error: --direct-transport-factor must be in "
                         f"[0.5, 2.0], got {args.direct_transport_factor}")
    # Capped at the auto-budget margin (see nxv2enc's SUPPLY-SLACK KNOB
    # block) - there is no margin past it to spend.
    if args.tile_slack is not None and not (
            0.0 <= args.tile_slack <= nxv2enc.TILE_SLACK_MAX):
        raise SystemExit(
            f"error: --tile-slack must be in [0.0, "
            f"{nxv2enc.TILE_SLACK_MAX:.1f}], got {args.tile_slack} - it is "
            f"quoted in fractions of the utilisation headroom between the "
            f"budget target and the 1.00 refusal line, so "
            f"{nxv2enc.TILE_SLACK_MAX:.1f} already spends all of it")
    delta_only = [name for name, on in (
        ("--byte-cap", args.byte_cap is not None), ("--stream-budget", args.stream_budget is not None),
        ("--budget-target", args.budget_target is not None),
        ("--tile-slack", args.tile_slack is not None), ("--kf-cadence", args.kf_cadence is not None),
        ("--no-merge", args.no_merge)) if on]
    if sparse and delta_only:
        raise SystemExit(f"error: {', '.join(delta_only)}: these belong to the old compressed "
                         f"format, which this encoder no longer writes; remove them")
    # --tile-slack names itself in nxv2enc
    quiet = [n for n in delta_only if n != "--tile-slack"]
    if args.direct and quiet:
        print(f"  note: {', '.join(quiet)} {'has' if len(quiet) == 1 else 'have'} no effect with "
              f"--direct - options of the old compressed format do nothing on the uncompressed route")
    if args.fps is not None and args.fps > 25:
        print(f"  warning: {args.fps:g} frames a second is above 25, which is not a tested rate "
              f"on the Next")
        import warnings
        warnings.filterwarnings("ignore", message=r"fps\*10", category=UserWarning)

    # vidtune's picture shape calls the same function
    shape, notes = requested_shape(args, ratio, lambda: probe_display_aspect(ffmpeg, input_path))
    for line in notes:
        print(f"  {line}")

    raw_direct = args.direct and nxv2enc.DIRECT_LAYOUT in ("raw", "allfull")
    if raw_direct and isinstance(shape, tuple):
        width, height = shape
        nxv2enc.raw_surface(width, height, args.direct_surface or "auto")
    elif sparse:
        try:
            # the option that set the shape, when it was not --shape
            typed = None
            if args.aspect is not None or (args.width is not None and args.shape is None):
                typed = " ".join(f"{n} {v}" for n, v in (("--width", args.width),
                                                         ("--aspect", args.aspect)) if v is not None)
            width, height = nxv2enc.sparse_shape(shape, typed)
        except ValueError as e:
            raise SystemExit(f"error: --shape {args.shape}: {e}") from None
    else:
        try:
            width, height = nxv2enc.resolve_shape(shape)
        except ValueError as e:
            if args.direct or not isinstance(shape, tuple):
                raise SystemExit(f"error: --shape {args.shape}: {e}") from None
            raise SystemExit(
                f"error: --shape {args.shape}: the compressed route takes width 256 "
                f"(height 1-192) or 320 (height 1-256); any other shape needs --direct "
                f"(width 4-320 in steps of 4, height 1-256)") from None

    out = Path(args.output)
    part = out.with_name(out.name + ".part")
    _check_writable(out, "output", part)
    rp = rpart = None
    if args.report:
        rp = Path(args.report)
        rpart = rp.with_name(rp.name + ".part")
        _check_writable(rp, "--report", rpart)

    try:
        banner = _probe_stderr(ffmpeg, input_path)
    except OSError:
        banner = None       # probe_dimensions probes again and reports it
    src_w, src_h = probe_dimensions(ffmpeg, input_path, stderr=banner)
    sar = probe_sample_aspect(ffmpeg, input_path, stderr=banner) if banner else 1
    crop = compute_center_crop(src_w, src_h, width, height, sar)
    if crop:
        crop_w, crop_h, crop_x, crop_y = crop
        print(f"  source {src_w}x{src_h} -> center-crop {crop_w}x{crop_h} "
              f"+{crop_x}+{crop_y} -> scale {width}x{height} (undistorted)")
    else:
        print(f"  source {src_w}x{src_h} aspect already matches "
              f"{width}x{height} - no crop, straight scale")

    label = ("uncompressed" if allfull else "raw direct" if raw_direct else "stereo" if not sparse
             else "compressed")
    why = (f" - {route} route: {_route_why(args, explicit)}"
           if sparse or raw_direct else "")
    rate = 25.0 if args.fps is None else args.fps
    if allfull and args.fps is None:
        kw = {k: v for k, v in (("transport_factor", args.direct_transport_factor),
                                ("stall_budget", args.stall_budget)) if v not in (None, "off")}
        best = nxv2enc.uncompressed_best_fit(width, height, 25, args.direct_sound or "auto", **kw)
        rate = best[0] if best else rate
    # with the fallback the route (and an untyped rate) are decided after the compressed walk
    at = f" @ {rate:g} fps ({label})"
    if sparse and fallback:
        at = "" if args.fps is None else f" @ {rate:g} fps"
    print(f"encoding {width}x{height}{at} -> {args.output}{why}")
    try:
        report = nxv2enc.encode(
            str(input_path), str(part), shape=(width, height), fps=args.fps,
            quality_profile="max", report_path=None if rpart is None else str(rpart),
            start=args.start, duration=args.duration, ffmpeg=str(ffmpeg),
            dither=args.dither, dither_mode=args.dither_mode,
            merge_gaps=not args.no_merge,
            cap_bytes_frac=0.65 if args.byte_cap is None else args.byte_cap,
            stream_budget=args.stream_budget,
            budget_target=args.budget_target, direct=args.direct,
            retime=args.retime, tile_slack=args.tile_slack,
            direct_transport_factor=args.direct_transport_factor,
            kf_cadence=args.kf_cadence, prefilter=args.prefilter,
            direct_surface=args.direct_surface or "auto",
            direct_sound=args.direct_sound or "auto",
            stall_budget=args.stall_budget or "off",
            sparse_hold=args.sparse_hold or "hidden",
            route=route if sparse else None, fallback=fallback)
        # the report lands only after the clip has
        os.replace(part, out)
        if rpart is not None:
            os.replace(rpart, rp)
    except OSError as e:
        raise SystemExit(_os_error_line(e, {part: out, rpart: rp}, input_path)) from None
    finally:
        for f in (part, rpart):
            try:
                if f is not None:
                    f.unlink()
            except OSError:
                pass

    stream_line = ""
    if report.mode == "allfull":
        stream_line = (f", uncompressed {report.sparse_sound}, {report.fps:g} fps, "
                       f"{report.sparse_left_out} frames left out")
    elif report.mode == "sparse":
        stream_line = (f", compressed {report.sparse_sound}, {report.sparse_avg_fps:.1f} fps "
                       f"average, {report.sparse_on_time:.0%} on time")
    elif report.mode == "raw":
        stream_line = (f", RAW direct util {report.stream_utilization:.2f} "
                       f"(frame without a palette)")
    elif report.mode == "direct":
        stream_line = (f", DIRECT-SERVE wire util "
                       f"{report.stream_utilization:.2f} "
                       f"(SD {report.stream_sd_ms:.1f} ms/frame, "
                       f"{report.stream_demand_kbs:.0f} KB/s)")
    elif report.stream_checked:
        stream_line = (f", stream util {report.stream_utilization:.2f} "
                       f"(decode {report.stream_busy_ms:.1f} + SD "
                       f"{report.stream_sd_ms:.1f} ms, "
                       f"{report.stream_demand_kbs:.0f} KB/s)")
    fulls = (f"{report.keyframes} full pictures" if report.mode in ("sparse", "allfull")
             else f"{report.keyframes} keyframe event(s)")
    print(f"wrote {args.output}: {report.total_bytes} B, "
          f"{report.total_bytes // 512} sectors, {report.frames} frames, {fulls}, "
          f"PSNR mean/worst {report.mean_psnr:.2f}/{report.worst_psnr:.2f} dB, "
          f"{report.seconds_per_mb:.2f} s/MB{stream_line} - OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
