"""Decoded-preview computation: nxv2dec frames to RGB, source frames via
videnc's own extraction path (parity by reuse), diff heatmap and
stale-band overlay. Pure functions; the GUI thread wrapper lives in
mainwindow.py."""
import re
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

import nxv2dec
import nxv2enc
import videnc


def decode_vid(vid_path):
    """Decodes an NXV v2 file. Returns (header dict, RGB frames list) -
    header from nxv2enc.unpack_header, frames (H, W, 3) uint8 with the
    frame's own palette already applied.

    The returned header carries two DERIVED keys the raw header does not
    have, for the wire trace (see wiretrace.py):

      frame_costs  - per-frame wire cost in bytes, block-rounded, i.e.
                     what the player actually fetches for that frame
      cap_bytes    - the per-frame cap those costs are judged against
                     (per_frame_cap_blocks * 512), or None when the
                     stream declares no cap
      frame_terms  - the terminal opcode per frame, so a keyframe span
                     (legitimately expensive) can be told apart from a
                     delta frame that simply overran

    A raw clip's frames are its own width x height (nxv2dec.picture_shape;
    header "width" stays the surface), each a whole picture with term
    KFLIP and the palette and pixel sectors as its cost.

    This walks nxv2dec._iter_frames rather than its public decode(): the
    costs are a by-product the walker already yields and decode() drops,
    and the alternative - decode() for pixels plus a second walk for
    costs - would decode every big clip twice on the pane's worker
    thread."""
    buf = Path(vid_path).read_bytes()
    hdr = nxv2enc.unpack_header(buf)
    width, height, colmajor = nxv2dec.picture_shape(hdr)

    frames, costs, terms = [], [], []
    for pal, surf, term, _start, used in nxv2dec._iter_frames(buf, hdr,
                                                              issues=None):
        frames.append(pal[nxv2dec.unflatten_frame(surf, height, width, colmajor)])
        costs.append(int(used))
        terms.append(term)

    cap_blocks = hdr.get("per_frame_cap_blocks", 0)
    hdr = dict(hdr)
    hdr["frame_costs"] = costs
    hdr["frame_terms"] = terms
    hdr["cap_bytes"] = cap_blocks * 512 if cap_blocks else None
    return hdr, frames


def sound_form(vid_path, argv):
    """Readout text for the sound in an encoded file, from its header's
    channel count: "stereo"/"mono", plus " (auto)" for an uncompressed
    clip whose argv left --direct-sound on auto. None when unreadable."""
    try:
        with open(vid_path, "rb") as f:
            hdr = nxv2enc.unpack_header(f.read(nxv2enc.HEADER_SIZE))
    except (OSError, ValueError, TypeError):
        return None
    form = {1: "mono", 2: "stereo"}.get(hdr["channels"])
    if form is None:
        return None
    argv = list(argv or [])
    want = "auto"
    for i, tok in enumerate(argv[:-1]):
        if tok == "--direct-sound":
            want = argv[i + 1]
    if hdr["raw"] and want == "auto":
        form += " (auto)"
    return form


def extract_source(ffmpeg, mp4, width, height, fps, retime, start, duration):
    """Source frames shaped/retimed exactly as the encoder would see
    them, built on videnc's own probe/crop/retime/extract functions
    (read-only imports - parity by reuse, not reimplementation).

    start/duration are seconds as plain Python floats; stringify them
    HERE, not in videnc.py - videnc.extract_video's own CLI only ever
    sees argparse strings for these and does not stringify internally,
    so a raw float `start` reaching subprocess.run() there raises
    TypeError. This is the seam between vidtune and the pinned videnc
    module."""
    ffmpeg = Path(ffmpeg)
    mp4 = Path(mp4)
    stderr = videnc._probe_stderr(ffmpeg, mp4)
    src_w, src_h = videnc.probe_dimensions(ffmpeg, mp4, stderr=stderr)
    crop = videnc.compute_center_crop(src_w, src_h, width, height,
                                      videnc.probe_sample_aspect(ffmpeg, mp4, stderr=stderr))
    fps_frac = fps if isinstance(fps, Fraction) else Fraction(fps).limit_denominator(1000)
    src_fps = videnc.probe_source_fps(ffmpeg, mp4, stderr=stderr)
    stages, _retime_line = videnc.retime_plan(src_fps, fps_frac, width, height,
                                               mode=retime)
    # Falsy (None or 0.0) stays None rather than becoming the string
    # "0.0" (itself truthy) - extract_video's own `if start:`/
    # `if duration:` checks must see the same "omit the flag" case they
    # did before this fix, not gain a redundant "-ss 0.0"/"-t 0.0".
    start_arg = str(float(start)) if start else None
    duration_arg = str(float(duration)) if duration else None
    raw, n = videnc.extract_video(ffmpeg, mp4, start_arg, duration_arg,
                                  width, height, fps_frac, crop=crop,
                                  stages=stages)
    arr = np.frombuffer(raw, np.uint8).reshape(n, height, width, 3)
    return list(arr)


def source_seconds_from_banner(stderr):
    """Seconds from ffmpeg's "Duration: HH:MM:SS.ss" banner line, or None."""
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr or "")
    if not m:
        return None
    seconds = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return seconds if seconds > 0 else None


# A missing or unreadable source must not hold the window: the probe gives up after this.
PROBE_TIMEOUT_S = 15
_PROBE = object()


def probe_banner(ffmpeg, mp4):
    """ffmpeg's banner for a source (videnc's probe); None without ffmpeg or the
    source, or when the probe fails or runs past PROBE_TIMEOUT_S."""
    if ffmpeg is None or not Path(ffmpeg).is_file() or not Path(mp4).is_file():
        return None
    try:
        return videnc._probe_stderr(Path(ffmpeg), Path(mp4), timeout=PROBE_TIMEOUT_S)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def probe_source_seconds(ffmpeg, mp4, banner=_PROBE):
    """Source length from the banner (probed when not given); None on any failure."""
    if banner is _PROBE:
        banner = probe_banner(ffmpeg, mp4)
    return source_seconds_from_banner(banner) if banner else None


def probe_source_aspect(ffmpeg, mp4, banner=_PROBE):
    """(ratio, text) of the source as shown, videnc.probe_display_aspect on the
    banner (probed when not given); None on any failure."""
    if banner is _PROBE:
        banner = probe_banner(ffmpeg, mp4)
    if not banner:
        return None
    try:
        return videnc.probe_display_aspect(Path(ffmpeg), Path(mp4), stderr=banner)
    except (OSError, ValueError, SystemExit):
        return None


def diff_heatmap(src, enc):
    """(H, W, 3) uint8 red-scaled per-pixel mean abs error, gain 4x,
    clipped."""
    err = np.abs(src.astype(np.int16) - enc.astype(np.int16)).mean(axis=2)
    r = np.clip(err * 4, 0, 255).astype(np.uint8)
    out = np.zeros_like(src)
    out[..., 0] = r
    return out


def stale_bands(prev_src, src, prev_enc, enc, column_major, thresh=12):
    """bool mask, one entry per paint-order band (4 rows, or 4 columns
    when column_major): True where the source band changed beyond
    thresh but the decoded band is byte-identical to the previous
    decoded frame (content the encoder deferred)."""
    axis = 1 if column_major else 0
    n = src.shape[axis] // 4
    mask = np.zeros(n, dtype=bool)
    for b in range(n):
        sl = (slice(None), slice(b * 4, b * 4 + 4)) if column_major \
            else (slice(b * 4, b * 4 + 4),)
        band_src = src[sl]
        src_changed = bool(band_src.size and
                           (np.abs(band_src.astype(np.int16)
                                   - prev_src[sl].astype(np.int16)).max()
                            > thresh))
        enc_static = np.array_equal(enc[sl], prev_enc[sl])
        mask[b] = src_changed and enc_static
    return mask
