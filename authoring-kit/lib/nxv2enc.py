"""authoring-kit/lib/nxv2enc.py - NXV v2 encoder pipeline (SP15 T1).

NXV v2 replaces the v1 fixed-container format with a FLIC-lineage delta
opcode stream over the Layer 2 surface, content-triggered keyframes, and
a dual-budget (bytes + modeled decode-T) rate control. This module is
the OFFLINE encoder: header layout, opcode emission, scene segmentation,
scene-scoped palettes, and the rate controller. This module is the
format authority; the constants below are the wire format's literal
transcription (byte-identical to the header offset table; src/nextdaad.
inc carries its own equates for the player side).

nxv2dec.py is the reference decoder (also this encoder's own
verification decoder) and imports the header/opcode constants from this
module - one source of truth for both sides.

Ported from the SP15 research prototypes (flic2.py's tuned triggers/
threshold ladder, tmodel.py's T-state coefficients, extract2.py's
extraction method) and PRODUCTIONIZED against the real wire opcodes
($00-$0B) rather than the prototype's own alternating-skip byte scheme -
the prototype measured feasibility in the abstract; this module emits
the actual bytes a Z80 decoder will parse.

Playback model: PATCH-IN-PLACE on a single Layer 2 surface for delta
frames (the shadow-compose variant is priced out at 320x256@25).
Keyframes paint the HIDDEN surface across a KSTART..KFLIP span and
flip+palette-swap atomically on KFLIP.
"""
import functools
import hashlib
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np

import nxv2path
import nxv2sparse
import nxv2switch

try:
    from PIL import Image
except ImportError as exc:  # pragma: no cover - environment guard
    raise ImportError("nxv2enc requires Pillow (pip install Pillow)") from exc

# ---------------------------------------------------------------------
# Header layout (512 bytes) - literal transcription of the format
# reference's byte-offset table. Every offset/width here MUST match
# that table exactly; the roundtrip selftest (tests/nxv2_selftest.py)
# asserts every one of them.
# ---------------------------------------------------------------------
MAGIC = b"NXVID"
VERSION = 2
HEADER_SIZE = 512

HDR_OFF_MAGIC = 0          # 5  magic "NXVID"
HDR_OFF_VERSION = 5        # 1  version = 2
HDR_OFF_WIDTHCODE = 6      # 1  width code: 0 = 256 (mode-0), 1 = 320 (mode-1)
HDR_OFF_HEIGHT = 7         # 1  height: 1-255 lines, 0 = 256 (free heights)
HDR_OFF_FPSX10 = 8         # 1  fps*10 low byte, informational only
HDR_OFF_ACHAN = 9          # 1  audio channels - ALWAYS 2. Frozen wire
                           #    field: mono (1) was withdrawn
                           #    2026-08-03 and the player refuses it
HDR_OFF_ARATE = 10         # 2  audio rate Hz LE
HDR_OFF_FLAGS = 12         # 1  flags (see FLAG_* below)
HDR_OFF_KFPOLICY = 13      # 1  keyframe policy byte (encoder bookkeeping)
HDR_OFF_FRAMES = 14        # 3  frame count LE24
HDR_OFF_ABYTES = 17        # 2  audio bytes/frame LE (pre-pad, as v1)
HDR_OFF_RINGMARGIN = 19    # 2  ring start-margin in 512B blocks LE
HDR_OFF_FRAMECAP = 21      # 2  per-frame payload cap in blocks LE
HDR_RESERVED_START = 23    # .. reserved 0 to 512

WIDTH_BY_CODE = {0: 256, 1: 320}
CODE_BY_WIDTH = {256: 0, 320: 1}

# Layer 2 line counts differ by width: mode-0 (256-wide) has 192 lines,
# mode-1 (320-wide) has 256 lines - height must never exceed the mode's
# actual hardware line count (review finding: all three height-cap call
# sites below used to cap at 256 unconditionally, which let a 256-wide
# shape claim up to 256 lines - 64 lines past what mode-0 can display).
MAX_HEIGHT_BY_WIDTH = {256: 192, 320: 256}

FLAG_DELTA_STREAM = 1 << 0   # always 1 in v2
FLAG_DIRECT_SERVE = 1 << 1   # direct-serve hint
FLAG_BAND_PALETTE = 1 << 2   # RESERVED band-palette experiment
FLAG_OCOPY = 1 << 3          # RETIRED SP17 T5a offset-copy capability
                             # (withdrawn on owner ruling 2026-08-02 -
                             # both silicon arms judged worse than plain
                             # delta). NEVER SET by this encoder any
                             # more. The bit is kept named and kept
                             # RESERVED because the shipping player
                             # validates the whole flags byte and
                             # refuses it (VID FMT?) - a legacy T5a file
                             # must fail at open, not mis-decode. Do not
                             # re-use bit3 for anything else
FLAG_RAW = 1 << 4            # raw frame layout; a raw clip's flags are $13
FLAG_SPARSE = nxv2sparse.FLAG_SPARSE   # bit 5: sparse sections (nxv2sparse)
FLAG_SP3 = nxv2sparse.FLAG_SP3         # bit 6: three screens, page ops; a sparse clip's flags are $73
HDR_OFF_RAWW = 23            # 2  raw picture width in columns, LE
RAW_W_STEP = 4               # raw width on the 320 surface: multiple of 4
RAW_TAG_PIXELS = 0           # raw frame tag (last sound byte): pixels follow
RAW_TAG_PALETTE = 1          # a palette sector follows, then the pixels

# "allfull" writes a sparse clip of full pictures only; "raw" the raw layout and
# "old" the SP15 direct layout (test scripts).
DIRECT_LAYOUT = "allfull"
# The compressed route (direct=False): "sparse" (_encode_sparse); "delta" is
# the old delta writer, set by test scripts only.
COMPRESSED_LAYOUT = "sparse"

RATE_STEREO = 15625   # 28,000,000/16/112 - matches v1's NXV_RATE_STEREO
                      # and is the ONLY rate the player accepts. Mono
                      # (23325 Hz, one ISR per sample) was withdrawn
                      # 2026-08-03: its only advantage was a higher
                      # sample rate for fewer bytes, but both modes are
                      # 8-bit so quantisation sets the quality floor,
                      # and it charged 49% more interrupts plus a 128 B
                      # DMA burst cap against DECODE - the binding
                      # constraint for picture. A mono SOURCE is still
                      # accepted and is upmixed to stereo by ffmpeg
                      # (videnc.extract_audio passes -ac 2)

KF_POLICY_V2 = 1   # encoder bookkeeping only - the player ignores this byte

# ---------------------------------------------------------------------
# PLAYER FILE-SIZE CEILING - the single source of truth for the largest
# .VID this player can address. The encoder priced RATE and never TOTAL
# SIZE, so it happily emitted files the player refused at open; the
# admission check below (total_size_check) closes that.
#
# The player's file-level cursors count 512-BYTE BLOCKS since the
# 2026-08-02 ceiling lift (src/video.asm: vidTotalBlk,
# vidStrmRemainBlk, vidFileEnd and the streaming vidFramePos - 3 bytes
# each; vid_file_blocks is the one conversion point). Before the lift
# they were 24-bit BYTE quantities and the open path refused any file
# >= 16,777,216 B outright - streamed with VID SIZE?, direct folded
# into VID FMT?. At 24 bits of BLOCKS those same cells reach 8 GiB, so
# the cursors are no longer what binds. Three structural limits sit
# above the format, and the smallest governs:
#
#   * the 24-bit block cursors                       8 GiB
#   * F_FSTAT hands the player a 32-bit byte size    4 GiB
#   * the HOT FILEMAP holds VID_STRM_HOT_ENT = 8 extents, and esxDOS's
#     DISK_FILEMAP entry carries a 16-bit block count, so a file needs
#     at most 8 * 65535 blocks to be describable - above that even a
#     perfectly contiguous file is refused VID FRAG? at open.
#
# The filemap ceiling governs. Bump PLAYER_MAX_BLOCKS only together
# with VID_STRM_HOT_ENT in src/nextdaad.inc.
PLAYER_HOT_FILEMAP_ENTRIES = 8      # VID_STRM_HOT_ENT
PLAYER_FILEMAP_BLOCKS_PER_ENTRY = 65535   # esxDOS 16-bit extent count
PLAYER_MAX_BLOCKS = (PLAYER_HOT_FILEMAP_ENTRIES
                     * PLAYER_FILEMAP_BLOCKS_PER_ENTRY)
PLAYER_MAX_BYTES = PLAYER_MAX_BLOCKS * 512      # 268,431,360 B

# The OTHER limit the lift exposed: the header carries a 24-bit frame
# count but the player validates the top byte as zero and runs 16-bit
# frame counters (vidFrames / vidFramesLeft), so 65535 frames is the
# hard bound - VID FMT? above it. It was unreachable while the file
# ceiling was 16 MB (16384 frames at the 1024 B/frame floor); with the
# ceiling at 256 MB a cheap compressed clip reaches it first, so it is
# priced alongside the size.
PLAYER_MAX_FRAMES = 65535

# header per-frame payload cap bound, in 512 B blocks (NXV2_STRM_CAP_MAX)
NXV2_STRM_CAP_MAX = 240


def _clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


class ClipTooLong(SystemExit):
    """total_size_check's refusal: over a whole-file player bound."""


def total_size_check(total_bytes, frames, mode, width, height, fps,
                     channels):
    """Admission check on the WHOLE FILE, run before a byte is written.

    The rate gates upstream price one FRAME against the wire; nothing
    priced the total, so a long clip at a legal rate could still be
    unplayable - and was (SP17 W5 emitted 18 MB files against a 16 MB
    player ceiling). Refuses on either whole-file bound the player
    carries, naming the limit and the longest clip this shape/rate can
    reach, so the remedy is arithmetic rather than trial and error.
    total_bytes is the projected size (the writer's own arithmetic,
    computed ahead of the write)."""
    seconds = frames / float(fps) if fps else 0.0
    chan = "mono" if channels == 1 else "stereo"
    if frames > PLAYER_MAX_FRAMES:
        max_seconds = PLAYER_MAX_FRAMES / float(fps)
        raise ClipTooLong(
            f"error: this {mode} encode is {frames:,} frames - over the "
            f"NXV player's {PLAYER_MAX_FRAMES:,} frame ceiling (its "
            f"frame counters are 16-bit), so the player would refuse it "
            f"at open with VID FMT?. At {float(fps):g} fps the longest "
            f"playable clip is {max_seconds:.1f} s ({_clock(max_seconds)}); "
            f"this one is {seconds:.1f} s. Remedy: shorten the clip "
            f"(--duration {max_seconds:.1f} or less), lower --fps, or "
            f"split it across several .VID files and play them back to "
            f"back.")
    if total_bytes <= PLAYER_MAX_BYTES:
        return
    rate_bps = total_bytes / seconds if seconds else 0.0
    max_seconds = (PLAYER_MAX_BYTES / rate_bps) if rate_bps else 0.0
    raise ClipTooLong(
        f"error: this {mode} encode is {total_bytes:,} B - over the NXV "
        f"player's {PLAYER_MAX_BYTES:,} B "
        f"({PLAYER_MAX_BYTES / (1024 * 1024):.1f} MiB) file ceiling, so "
        f"the player would refuse it at open with VID FRAG? even on a "
        f"perfectly unfragmented card (the ceiling is the hot filemap: "
        f"{PLAYER_HOT_FILEMAP_ENTRIES} extents of at most "
        f"{PLAYER_FILEMAP_BLOCKS_PER_ENTRY:,} 512-byte blocks). At this "
        f"shape and rate ({width}x{height} @ {float(fps):g} fps {chan}, "
        f"{rate_bps / 1024:.0f} KB/s) the longest playable clip is "
        f"{max_seconds:.1f} s ({_clock(max_seconds)}); this one is "
        f"{seconds:.1f} s. Remedy: shorten the clip (--duration "
        f"{max_seconds:.1f} or less), use a smaller shape or a lower "
        f"--fps, or split it across several .VID files and play them "
        f"back to back.")


def pack_header(*, width, height, fps, channels, arate, frame_count,
                 audio_bytes_per_frame, ring_start_margin_blocks,
                 per_frame_cap_blocks, flags=FLAG_DELTA_STREAM,
                 kf_policy=KF_POLICY_V2, raw_width=None, sparse=False):
    """Build the 512-byte NXV v2 header. width must be 256 or 320
    (the only two Layer 2 shapes); height is 1-192 for width 256
    (mode-0, 192 lines) or 1-256 for width 320 (mode-1, 256 lines) -
    256 encodes as the sentinel byte 0, see HDR_OFF_HEIGHT.

    raw_width (bytes 23-24, picture width in columns) is required with
    FLAG_RAW, which needs flags exactly $13 and allows 1 or 2 channels,
    and refused without it. sparse=True takes a raw header on the 320
    surface and writes flags $73 (FLAG_SPARSE | FLAG_SP3)."""
    if sparse:
        if flags != (FLAG_DELTA_STREAM | FLAG_DIRECT_SERVE | FLAG_RAW):
            raise ValueError(f"a sparse clip takes the raw flags $13, got {flags:#x}")
        if width != 320:
            raise ValueError(f"a sparse clip needs the 320 surface, got {width}")
    if width not in CODE_BY_WIDTH:
        raise ValueError(f"width must be 256 or 320, got {width}")
    max_height = MAX_HEIGHT_BY_WIDTH[width]
    if not (1 <= height <= max_height):
        raise ValueError(f"height must be 1-{max_height} for width {width} "
                          f"(Layer 2 mode-{CODE_BY_WIDTH[width]} has {max_height} lines), got {height}")
    raw = bool(flags & FLAG_RAW)
    if raw:
        # raw layout: mono allowed; needs the delta + direct-serve bits
        # (flags $13) and the picture width in columns
        if flags != (FLAG_DELTA_STREAM | FLAG_DIRECT_SERVE | FLAG_RAW):
            raise ValueError(f"a raw clip's flags must be exactly $13, got {flags:#x}")
        if channels not in (1, 2):
            raise ValueError(f"channels must be 1 or 2, got {channels}")
        if raw_width is None:
            raise ValueError("raw_width is required when FLAG_RAW is set")
        if width == 320:
            if not (RAW_W_STEP <= raw_width <= 320 and raw_width % RAW_W_STEP == 0):
                raise ValueError(f"raw_width must be 4-320 and a multiple of "
                                 f"{RAW_W_STEP} on the 320 surface, got {raw_width}")
        elif raw_width != 256:
            raise ValueError(f"raw_width must be 256 on the 256 surface, got {raw_width}")
    elif raw_width is not None:
        raise ValueError("raw_width is only valid with FLAG_RAW")
    elif channels != 2:
        # Mono withdrawn 2026-08-03 (owner ruling). The FIELD stays -
        # it is frozen wire format at offset 9 - and the player still
        # validates it, refusing anything but 2 with VID FMT? at open.
        # This is the encoder half of that contract.
        raise ValueError(f"channels must be 2, got {channels}")
    if not (0 <= frame_count < (1 << 24)):
        raise ValueError("frame_count out of the header's 24-bit range")
    if frame_count > PLAYER_MAX_FRAMES:
        # PLAYER BOUND defence-in-depth, same idiom as the audio bound
        # below: the player validates the header's top frame-count byte
        # as zero and refuses anything above (VID FMT?), because its own
        # frame counters are 16-bit. total_size_check() enforces this
        # upstream for every real encode path with an author-facing
        # remedy; this guard catches any future caller that bypasses it.
        # Unreachable until the 2026-08-02 ceiling lift: the old 16 MB
        # file ceiling capped a clip at 16384 frames.
        raise ValueError(
            f"frame_count {frame_count} exceeds the NXV player bound of "
            f"{PLAYER_MAX_FRAMES} frames (the player's frame counters "
            f"are 16-bit and it refuses a bigger count at open with "
            f"VID FMT?)")
    if not (0 <= audio_bytes_per_frame < (1 << 16)):
        raise ValueError("audio_bytes_per_frame out of 16-bit range")
    if audio_bytes_per_frame > AUD_FRAME_MAX:
        # PLAYER BOUND defence-in-depth (3b review minor -> 3c; bound
        # moved by SP17 T10's circular feed, and again 2026-08-02 when
        # the ring took the whole audio bank): the player rejects such
        # a header at open (VID FMT?), so no writer may build one.
        # audio_layout() enforces this upstream for every real encode
        # path; this guard catches any future caller that bypasses it.
        raise ValueError(
            f"audio_bytes_per_frame {audio_bytes_per_frame} exceeds the "
            f"NXV player bound of {AUD_FRAME_MAX} bytes "
            f"(NXV_AUD_FRAME_MAX - the player refuses the file at open "
            f"with VID FMT?)")
    if not (0 <= ring_start_margin_blocks < (1 << 16)):
        raise ValueError("ring_start_margin_blocks out of 16-bit range")
    if not (0 <= per_frame_cap_blocks < (1 << 16)):
        raise ValueError("per_frame_cap_blocks out of 16-bit range")
    if per_frame_cap_blocks > NXV2_STRM_CAP_MAX:
        # the player's open validates the cap in 1..NXV2_STRM_CAP_MAX
        # (src/nextdaad.inc) and refuses a larger one with VID FMT?
        raise ValueError(
            f"per_frame_cap_blocks {per_frame_cap_blocks} exceeds the NXV "
            f"player bound of {NXV2_STRM_CAP_MAX} blocks (NXV2_STRM_CAP_MAX - "
            f"the player refuses the file at open with VID FMT?)")

    fps_x10 = int(round(float(fps) * 10))
    if fps_x10 > 255:
        import warnings
        warnings.warn(f"fps*10 ({fps_x10}, fps={fps}) exceeds the header's "
                       f"8-bit fps_x10 field - clamping to 255 (25.5fps); "
                       f"this field is informational only and does not "
                       f"affect playback rate")
        fps_x10 = 255
    elif fps_x10 < 0:
        fps_x10 = 0

    hdr = bytearray(HEADER_SIZE)
    hdr[HDR_OFF_MAGIC:HDR_OFF_MAGIC + 5] = MAGIC
    hdr[HDR_OFF_VERSION] = VERSION
    hdr[HDR_OFF_WIDTHCODE] = CODE_BY_WIDTH[width]
    hdr[HDR_OFF_HEIGHT] = 0 if height == 256 else height
    hdr[HDR_OFF_FPSX10] = fps_x10
    hdr[HDR_OFF_ACHAN] = channels
    hdr[HDR_OFF_ARATE:HDR_OFF_ARATE + 2] = int(arate).to_bytes(2, "little")
    hdr[HDR_OFF_FLAGS] = (flags | FLAG_SPARSE | FLAG_SP3 if sparse else flags) & 0xFF
    hdr[HDR_OFF_KFPOLICY] = kf_policy & 0xFF
    hdr[HDR_OFF_FRAMES:HDR_OFF_FRAMES + 3] = int(frame_count).to_bytes(3, "little")
    hdr[HDR_OFF_ABYTES:HDR_OFF_ABYTES + 2] = int(audio_bytes_per_frame).to_bytes(2, "little")
    hdr[HDR_OFF_RINGMARGIN:HDR_OFF_RINGMARGIN + 2] = int(ring_start_margin_blocks).to_bytes(2, "little")
    hdr[HDR_OFF_FRAMECAP:HDR_OFF_FRAMECAP + 2] = int(per_frame_cap_blocks).to_bytes(2, "little")
    if raw:
        hdr[HDR_OFF_RAWW:HDR_OFF_RAWW + 2] = int(raw_width).to_bytes(2, "little")
    return bytes(hdr)


def unpack_header(buf):
    """Inverse of pack_header. Raises ValueError on bad magic/version/
    width code. Returns a dict with the decoded fields plus
    column_major (True for width==320, Layer 2 mode-1 addressing), raw
    (flags bit 4) and raw_width: a raw clip's picture columns (the header
    word on the 320 surface, 256 on the 256 surface, where the player does
    not read it), None when not raw. width stays the surface width.
    sparse: flags bit 5 (a sparse clip also reports raw)."""
    if len(buf) < HEADER_SIZE:
        raise ValueError(f"header buffer too short ({len(buf)} < {HEADER_SIZE})")
    if bytes(buf[HDR_OFF_MAGIC:HDR_OFF_MAGIC + 5]) != MAGIC:
        raise ValueError("bad magic - not an NXVID file")
    version = buf[HDR_OFF_VERSION]
    if version != VERSION:
        raise ValueError(f"unsupported NXV version {version} (this module reads v{VERSION})")
    widthcode = buf[HDR_OFF_WIDTHCODE]
    width = WIDTH_BY_CODE.get(widthcode)
    if width is None:
        raise ValueError(f"bad width code {widthcode} (must be 0 or 1)")
    height_b = buf[HDR_OFF_HEIGHT]
    height = 256 if height_b == 0 else height_b
    raw = bool(buf[HDR_OFF_FLAGS] & FLAG_RAW)
    raw_width = None
    if raw:
        raw_width = (int.from_bytes(buf[HDR_OFF_RAWW:HDR_OFF_RAWW + 2], "little")
                     if width == 320 else 256)
    return dict(
        width=width, height=height, column_major=(width == 320),
        raw=raw, raw_width=raw_width,
        sparse=bool(buf[HDR_OFF_FLAGS] & FLAG_SPARSE),
        fps_x10=buf[HDR_OFF_FPSX10],
        channels=buf[HDR_OFF_ACHAN],
        arate=int.from_bytes(buf[HDR_OFF_ARATE:HDR_OFF_ARATE + 2], "little"),
        flags=buf[HDR_OFF_FLAGS],
        ocopy=bool(buf[HDR_OFF_FLAGS] & FLAG_OCOPY),
        kf_policy=buf[HDR_OFF_KFPOLICY],
        frame_count=int.from_bytes(buf[HDR_OFF_FRAMES:HDR_OFF_FRAMES + 3], "little"),
        audio_bytes_per_frame=int.from_bytes(buf[HDR_OFF_ABYTES:HDR_OFF_ABYTES + 2], "little"),
        ring_start_margin_blocks=int.from_bytes(buf[HDR_OFF_RINGMARGIN:HDR_OFF_RINGMARGIN + 2], "little"),
        per_frame_cap_blocks=int.from_bytes(buf[HDR_OFF_FRAMECAP:HDR_OFF_FRAMECAP + 2], "little"),
    )


# ---------------------------------------------------------------------
# Opcodes - literal transcription of the format reference. PRE-SCALED
# BY 4 (SP15 optimization wave, owner-authorized re-encoding): the wire
# byte IS the Z80 player's dispatch offset into a 256-aligned page of
# 4-byte jump stubs (opcode -> stub -> handler with zero multiply, zero
# bounds check - every non-stub offset lands on an error slide). Only
# the VALUES changed; the semantics, operand layouts and ordering are
# the original $00-$0B set times 4. Reserved slots keep their positions
# ($24 = old $09, $2C = old SCROLL $0B). Any byte outside the set below
# (including non-multiples of 4) is reserved and rejected by the
# reference decoder.
# ---------------------------------------------------------------------
OP_FEND = 0x00     # frame end - rest of block is padding
OP_SKIP16 = 0x04   # cursor += nn (LE, 2 bytes)
OP_RUN8 = 0x08     # n (1-255) bytes of colour c
OP_RUN16 = 0x0C    # nn (LE) bytes of colour c
OP_COPY8 = 0x10    # n (1-255) literal bytes follow
OP_COPY16 = 0x14   # nn (LE) literal bytes follow
OP_PAL = 0x18      # full 512-byte palette block, NR $44 order
OP_SKIP8 = 0x1C    # cursor += n (1-255)
OP_KFLIP = 0x20    # end of final keyframe chunk: atomic flip + palette swap
OP_OCOPY8 = 0x24   # RESERVED - the retired SP17 T5a offset-copy op.
                   # Decode was withdrawn from the player on 2026-08-02;
                   # the slot is listed here so it stays reserved and is
                   # never re-used, and it is deliberately OUT of
                   # VALID_OPS so the reference decoder rejects it
OP_KSTART = 0x28   # begin keyframe span: target = hidden surface; cursor = 0
OP_SCROLL = 0x2C   # RESERVED, unimplemented in v2.0 - encoder never emits
                   # (kept for T5b hardware scroll)
OP_OCOPY16 = 0x30  # RESERVED - as OP_OCOPY8, the 16-bit-length form

VALID_OPS = frozenset({OP_FEND, OP_SKIP16, OP_RUN8, OP_RUN16, OP_COPY8,
                        OP_COPY16, OP_PAL, OP_SKIP8, OP_KFLIP, OP_KSTART})
TERMINAL_OPS = frozenset({OP_FEND, OP_KFLIP})

PAL_BLOCK_SIZE = 512

# Layer 2 global transparency colour (NR $14 = $E3, the hardware reset
# value; L2_TRANSP_COLOUR in src/nextdaad.inc). SYNC-CHECKED VALUES -
# src/nextdaad.inc is canonical; if any value moves, all its copies
# move. tests/build-tests.ps1 (Assert-TranspConstantsInSync) parses
# every site and fails on drift:
#   colour: nextdaad.inc L2_TRANSP_COLOUR / L2_TRANSPARENT_BYTE0
#     (here) / palcheck.ps1 $TRANSP / externs/fade/fade.asm TRANSP
#   index:  nextdaad.inc L2_TRANSP_INDEX / palcheck.ps1 $RESERVED
#   dodge:  nextdaad.inc L2_TRANSP_DODGE / fade.asm TRANSP_DODGE /
#     L2_DODGE_BYTE0 (here) / palcheck.ps1 $DODGE /
#     tests/art/mkpalcard.py TRANSP_DODGE
L2_TRANSPARENT_BYTE0 = 0xE3

# Substitute byte0 for a colliding entry: +4 = one step up byte0's
# 3-bit green field (bits 4-2; green 000 -> 001, displayed 0 -> 36),
# hue and blue kept. Matches the interpreter's l2_palette_load dodge
# (L2_TRANSP_DODGE, src/nextdaad.inc) so a net-caught colour renders
# identically in video and stills. Only a green step while
# L2_TRANSPARENT_BYTE0's green field is 000 - asserted.
L2_DODGE_BYTE0 = L2_TRANSPARENT_BYTE0 + 4
assert L2_TRANSPARENT_BYTE0 & 0x1C == 0

# ---------------------------------------------------------------------
# TMODEL_COEFFS - unarmed Z80N T-states per player event, sitting 5 (core
# 3.02.04, +3 timing, 28 MHz), ruled by tests/fit_gap_bench.py; standalone
# rows are read less the bench's per-rep harness, 717.8 T / O.
# ---------------------------------------------------------------------
TMODEL_COEFFS = {
    # kernels and fast-handler envelopes
    "fetch_short": 19.1,       # T/B LDI copy [NXBC C001-C038, NXBV NC16, NXBX
                                #   L048-L080 joint fit 19.0046]
    "fetch_long": 19.1,        # = fetch_short: one rate, no L >= 64 selector
                                #   [NXBX L064/L072/L080 max 19.0059]
    "copy_ldi_pass_t": 13.1,   # per 16-LDI block (jp pe) of every LDI call
                                #   [NXBC/NXBX joint fit 13.0884]
    "fill_cpu": 15.1,          # T/B CPU fill [NXBO RU01/RU17, NXBK F063/F070,
                                #   NXBV NR16, NXBF FC56-FC76 fit 15.0128]
    "fill_cpu_pass_t": 15.0,   # per 16-store pass (djnz) of every CPU fill
                                #   call [the same fit 14.9306]
    "t_op_copy": 291.2,        # COPY8 fast-handler envelope [the fetch_short
                                #   fit's intercept 291.15]
    "t_op_run": 350.2,         # RUN8 fast-handler envelope [the fill_cpu fit's
                                #   intercept 350.17]
    "t_skip": 139.1,           # SKIP8 envelope [NXBO SK00]
    "t_skip16": 208.2,         # SKIP16 envelope, no pass [NXBO S160]
    "copy16_entry_t": -86.2,   # COPY16 entry over t_op_copy [NXBE Q240/C240,
                                #   S4]
    "run16_entry_t": -114.2,   # RUN16 entry over t_op_run [NXBE W240/R240, S4]
    "header_rate": 0.0,        # the count byte parse is folded into every
                                #   envelope
    # chunked bodies
    "copy_dma_min": 53,        # the PLAYER's copy kernel select
                                #   (NXV2_COPY_DMA_MIN): sitting-5 crossovers
                                #   53.75 B flat, 67.88 / 68.61 B gapped
    "run_dma_min": 71,         # the PLAYER's fill kernel select
                                #   (NXV2_RUN_DMA_MIN) [NXBF crossovers 65.41 flat,
                                #   77.90 gapped; S7 modelled tie keeps 71]
    "copy_dma_chunk": 240,     # NXV2_DMA_CHUNK, the burst cap on every copy
                                #   and fill chunk (vid_chunk_dst_flat/_gap)
    "fill_dma_min": 240,       # = copy_dma_chunk (historic name: a chunk size)
    "copy_dma_setup": 818.3,   # per DMA copy chunk [NXBC C256, NXBK K256, NXBL,
                                #   NXBT T298-T320, SYN C4K/K rows; S4]
    "copy_dma_path_t": -19.7,  # COPY8 bail to the body over t_op_copy [NXBC
                                #   C081/C103, NXBX D048-D081; S4]
    "copy_dma_per_b": 5.1,     # T/B DMA copy [(NXBC C103 - C081) / 22]
    "copy_body_ldi_t": 498.1,  # per LDI chunk of a chunked COPY body, any
                                #   position [NXBE C250, NXBT T298, NXBH; S4]
    "fill_dma_setup": 792.3,   # per DMA fill chunk [NXBK F256, NXBE R240/W240,
                                #   NXBF FD56-FD76; S4]
    "fill_dma_path_t": -71.3,  # RUN8 bail to the body over t_op_run [NXBK F071,
                                #   NXBE P071/P200; S4]
    "fill_dma_per_b": 5.1,     # T/B DMA fill [(NXBE P200 - P071) / 129]
    "fill_body_cpu_t": 505.8,  # per CPU chunk of a chunked RUN body, any
                                #   position [NXBE R250; S4]
    "t_skip_pass": 345.9,      # flat SKIP body pass [NXBV S256/S2D0/SDS1, S4]
    "gap_skip_pass_t": 312.6,  # gapped SKIP body pass [NXBV JS72/JK72/GS3C, S4]
    "cap_arm_t": 18.0,         # chunk cap test falling through at 241-255
                                #   (HAND COUNT: ret c, ld bc,240, ret)
    "dst_exact_t": 164.0,      # flat chunk sized at D = $5F (HAND COUNT:
                                #   .exact over the cap arm)
    "src_exact_t": 156.0,      # COPY chunk clipped at the source window end
                                #   (HAND COUNT: vid_chunk_src)
    # dest edges, seams and gapped columns
    "edge_skip_t": 229.6,      # SKIP8 bail at D >= $5F [NXBV ES16/NS16, S4]
    "edge_run_t": 221.7,       # RUN8 bail at D >= $5F [NXBV ER16/NR16, S4]
    "edge_copy_t": 206.3,      # COPY8 bail at D >= $5F [NXBV EC16/NC16, S4,
                                #   raised 11.77 T for EC16]
    "dst_seam_t": 145.7,       # vid_dst_next [NXBV SDS1, NXBL LFDS/LGDS, SYN
                                #   C4KD; S4, raised 6.28 T for SDS1]
    "col_hop_t": 30.4,         # body column hop [NXBV JC72/JD72/JR72/JS72,
                                #   GS3C, NXBG, NXBH; S4]
    "gap_chunk_t": 22.2,       # gapped body chunk surcharge, height <= 240
                                #   [NXBH HK56; S4, raised 6.19 T for HK56]
    "gap_chunk_hi_t": 47.0,    # gapped body chunk surcharge, height 241-255
                                #   (HAND COUNT)
    "gap_fast_t": 28.0,        # gapped fast-handler op (HAND COUNT: the 9-bit
                                #   column compare)
    "gap_bail_t": 73.0,        # gapped RUN8/COPY8 bail over 2+ columns (HAND
                                #   COUNT)
    "gap_bail_skip_t": 50.0,   # gapped SKIP8 bail over 2+ columns (HAND COUNT)
    "fast_hop_skip_t": 61.3,   # gapped SKIP8 inline column hop [NXBV JN72, S4]
    "fast_hop_run_t": 313.5,   # gapped RUN8 inline hop [NXBF VC60/VC68/VC76, S4]
    "fast_hop_copy_t": 232.1,  # gapped COPY8 inline hop [NXBH HL56-HL96, NXBG;
                                #   S4, raised 6.56 T for HL88]
    # source window
    "src_parity_seam_t": 220.4,  # vid_src_next into an odd page [SYN C4KP, S4]
    "src_bank_seam_t": 346.2,    # vid_src_next into the next bank [SYN C4KB, S4]
    "src_seam_strm_t": 67.7,     # streamed ring walk over a seam [SYS 007 C4KP
                                  #   - C4K0 less SYN 001's]
    "src_edge_t": 55.7,          # opcode at $DF00-$DFFB detour [SYN SE01, S4]
    "src_slow_hdr_t": 212.4,     # opcode at $DFFC-$DFFF, vid_slow_op [SYN SE02, S4]
    "src_wrap_t": 17.0,          # header walk at H = $E0 (HAND COUNT)
    "srcedge_t": 38.0,           # COPY8 L + n refine at $DFxx (HAND COUNT)
    "slow_fetch_t": 99.0,        # vid_slow_op operand fetch (HAND COUNT)
    "slow_cmp_t": 18.0,          # COPY16 at the slow parser's 6th compare
                                  #   (HAND COUNT)
    # frame types, palette and frame-loop glue
    "frame_delta_t": 1996.8,   # delta frame [SYS 007 FE00 - NUL0]
    "frame_first_t": 2353.1,   # first keyframe chunk [SYS 007 KS02 - NUL0]
    "frame_middle_t": 2158.9,  # middle keyframe chunk [SYS 007 FE01 - NUL0]
    "frame_last_t": 2137.5,    # last keyframe chunk [SYS 007 KF01 - NUL0]
    "frame_single_t": 2331.7,  # one-frame keyframe span [SYS 007 KS01 - NUL0]
    "t_palette": 11252.2,      # PAL op [SYN 002 PAL1 - FE00]
    "pal_straddle_t": 15717.8,  # PAL op straddling a window end, over t_palette
                                 #   [SYN 001/003/004 PAL2 - PAL1]
    "glue_t": 979.3,           # frame-loop work outside decode, resident
                                #   [REAL 004 LOOP/WL16/AUD1/PACE]
    "glue_strm_t": 1034.3,     # the same, streamed [REAL 008]
    "clock_khz": 28000.0,      # T per ms at 28 MHz, the slowest core 3.02.04 clock
    "audio_factor": 0.86,      # unarmed over armed T [min ratio 0.8631, REAL 008
                                #   AUD1/AAUD; S5]
}


# ---------------------------------------------------------------------
# TMODEL_COMPOSITION_FACTOR - margin on the usable per-frame budget, per
# class ceil(100 x max(1.12 x R_max, R_max x P / (P - T(AAUD)))) / 100 with
# R = silicon frame T / (model T / audio_factor) (sitting 5, rule S8).
# ---------------------------------------------------------------------
TMODEL_COMPOSITION_FACTOR = {
    "flat":   1.10,   # R_max 0.9780 [REAL 008 XB65 frame 6] x 1.12
    "gapped": 1.09,   # R_max 0.9701 [REAL 009 XC65 frame 16] x 1.12
}


def is_gapped(width, height):
    """True for a mode-1 (320-wide) LETTERBOX surface, whose columns are
    256-aligned so a sub-256 content height leaves a gap after every
    column. Mirrors the player's own vidP_GapFlag derivation
    (src/video.asm: mode-1 and height byte != 0/256). Mode-0 (256-wide)
    is row-linear and never gapped, whatever the height."""
    return int(width) == 320 and int(height) != 256


def composition_factor(width=None, height=None):
    """Composed-player de-rating for this surface shape. Shape unknown ->
    the larger class factor: an unset shape fails safe toward the smaller
    budget."""
    if width is None or height is None:
        return max(TMODEL_COMPOSITION_FACTOR.values())
    return TMODEL_COMPOSITION_FACTOR["gapped" if is_gapped(width, height) else "flat"]


def frame_period_t(fps):
    return 1000.0 / float(fps) * TMODEL_COEFFS["clock_khz"]


def usable_budget_t(fps, width=None, height=None, streamed=True):
    """Usable decode T per frame: the armed period less the frame-loop glue
    (glue_strm_t streamed, glue_t resident; glue is unarmed T), over the
    composition factor for this shape. streamed defaults to the dearer glue."""
    tc = TMODEL_COEFFS
    glue = tc["glue_strm_t" if streamed else "glue_t"]
    return (frame_period_t(fps) * tc["audio_factor"] - glue) / composition_factor(width, height)


# ---------------------------------------------------------------------
# STREAMING SUPPLY MODEL
#
# A ring-streamed file must be PRODUCIBLE, not just decodable: the SD
# producer runs only in the pace slack a frame leaves, so the mean
# demand (audio pad + padded payload per frame) must fit
#
#   busy_ms + audio_ms + demand_bytes / (wire * audio_factor)
#                                                   <=  frame period
#
# The dual budget (bytes + decode-T) bounds PER-FRAME peaks only and
# happily emits every frame at the decode-T cap, leaving ~zero pace
# slack; on silicon that collapses into a chronic gate-driven regime
# (frame time = busy + demand/wire, with the ring pinned at minimum
# depth and an underrun most frames). This check catches that before
# encode:
#
#   - wire: the measured unarmed producer rate (SD_WIRE_BYTES_PER_MS).
#   - the ISR audio tax (audio_factor) applies to the pace-window
#     reads as well - the producer's ini loops are CPU-driven.
#   - busy uses TMODEL_SILICON_R, the MEASURED composed-player ratios
#     from the fixture table below - NOT the margined COMPOSITION
#     factor, which de-rates the encode budget and would reject
#     silicon-healthy encodes here (feasibility wants the honest
#     estimate, budget de-rating wants the margin) - converted to true
#     decode wall time (see stream_supply_check).
#   - the AUDIO phase is serial with both, so it is subtracted too.
#
# Silicon-calibrated against streamed fixtures spanning a healthy
# at-capacity file (zero underruns), a collapsed one (chronic
# underrun, ring pinned at minimum depth) and boundary cases bracketing
# the true ceiling from both sides. STREAM_WARN_UTIL warns above 0.90
# (at-capacity encodes have no burst margin beyond the ring); the
# infeasibility line is utilization > 1.0. Files at or below
# STREAM_RESIDENT_POOL_B load RESIDENT on the reference fresh-boot 2MB
# machine and skip the check (smaller pools stream them too, and are
# underrun-prone there).
# ---------------------------------------------------------------------
# TMODEL_SILICON_R - silicon decode T / (model T / audio_factor) per shape
# class, keyed by DENSITY (mean model T over the usable budget), from each
# REAL session's A065 sweep (sitting 5, rule S9).
TMODEL_SILICON_R = {
    "flat_256": ((0.42, 0.976), (0.485, 0.979), (0.512, 0.976)),  # REAL 005, 007, 002
    "flat_320": ((0.309, 0.981), (0.807, 0.976)),                 # REAL 008, 001
    "gapped":   ((0.4, 0.974), (0.696, 0.963), (0.867, 0.965)),   # REAL 009, 004, 003
}

# SD producer rate, UNARMED: every use multiplies by audio_factor
# [floor of REAL 007/008/009 512 x 28000 / (PROD + PACE - 104 + 161), S11]
SD_WIRE_BYTES_PER_MS = 1314.0

# AUDIO phase T per padded audio byte, serial with decode and the pace
# window [max T(AAUD) / 1536 over REAL sessions, 24.938 at REAL 008, S10]
AUDIO_COPY_T_PER_B = 25.0

# ---------------------------------------------------------------------
# AUD_PUMP_CALL_T - per-produced-block pump overhead the streamed ring's
# low-fps pace contention term (trickle_frac) charges when the audio
# feed is ROOM-LIMITED (src/video.asm's `.pace` spin has to pay a full
# vid_aud_pump per produced 512 B block instead of a cheap poll).
#
# RESOLVED AT SOURCE: the player's ring is now the whole 8 KB audio
# bank and the declarable per-frame bound is pinned well inside its
# usable span, so the room condition holds for every legal file and
# trickle_frac is identically zero at every encodable fps. The term and
# this constant are kept only as the record of the pre-fix defect and
# the guard that re-prices it should the ring size or bound ever move
# again - they do not currently affect any encode.
#
# Hand-counted from src/video.asm's pump path (armed audio tax
# included, since the gate's other terms are true wall time) and
# bracketed against silicon rows that isolated the low-fps contention
# on otherwise-identical 25 fps / 12.5 fps streams of the same source.
# ---------------------------------------------------------------------
AUD_PUMP_CALL_T = 1950.0

# RING D= 80 at open + the DEBUG bench bank - the audio bank - five
# snapshot banks [every sitting-5 resident session, S12], less the bank the
# sparse staging page took from the interpreter's pool
STREAM_RESIDENT_POOL_B = 74 * 16384
STREAM_WARN_UTIL = 0.90
STREAM_TARGET_UTIL = 0.90                       # suggestion target


# ---------------------------------------------------------------------
# AUTO-BUDGET - the encoder derives --stream-budget itself
# ---------------------------------------------------------------------
# WHY. --stream-budget is a SUPPLY CEILING, not a quality dial: a lower
# budget only starves the picture (measured across a budget ladder on
# one clip - utilization, PSNR and bound-frame fraction all move the
# same way). There is exactly one right answer per clip (the highest
# budget the wire can carry), no author can guess it, and the default
# 1.0 is refused outright on ordinary content. So the encoder searches
# for it by default; the author sets a budget only to override that
# search.
#
# TARGET POINT (AUTO_BUDGET_TARGET_UTIL). "Highest accepted" is wrong:
# the gate is a whole-clip MEAN (see its own limitation block below),
# and a mean at the ceiling still lets individual frames run well over
# budget - measured p95/mean = 1.09 on a representative fixture, with
# owner-silicon-confirmed band-and-judder at the ceiling. Holding the
# p95 frame at or under 1.00 wants a mean at or under 1/1.09 = 0.917;
# 0.90 is the round figure below it, and it is already this module's
# own STREAM_TARGET_UTIL, so the automatic search and the gate's own
# advice name the same operating point, and an auto-derived encode
# never trips STREAM_WARN_UTIL either. Overridable per encode (videnc
# --budget-target) for anyone re-deriving it against fresh silicon.
AUTO_BUDGET_TARGET_UTIL = STREAM_TARGET_UTIL

# Accept band. A probe landing in [target - TOL, target] stops the
# search: closing further costs a full encode pass and buys under half a
# dB. The band is one-sided on purpose - the search never accepts a
# probe ABOVE the target while it still has probes left.
AUTO_BUDGET_TOL = 0.02

# Cap on encode passes per clip, INCLUDING the first (budget 1.00) probe
# and the pass whose payloads are ultimately written - the accepted
# probe's stream is reused verbatim, so a converged search costs exactly
# this many encode_clip passes and not one more. Measured range: 2
# passes when the answer is the ceiling or the clip is content-limited,
# up to 5 on the hardest case tried; 6 leaves one pass of headroom
# without ever letting a kit BUILD run away.
AUTO_BUDGET_MAX_PROBES = 6

# Floor for a derived budget - matches stream_supply_check's own
# suggested_budget clamp. Below this the picture is gone anyway and the
# right answer is a smaller shape or a lower fps, which the gate's
# refusal message already names.
AUTO_BUDGET_MIN = 0.05

# PLATEAU cut-off, in utilization per unit of budget, measured
# CUMULATIVELY from the first (budget 1.00) probe - see the guard's own
# comment in auto_stream_budget for why a single step is not evidence.
# Above the point where the per-frame caps actually bind, utilization is
# set by the CONTENT and a budget cut moves it barely at all; below that
# point the measured ladder slope is near 0.7-1.0. Anything under 0.10
# is the flat region, where a further cut is pure picture loss for no
# supply relief - the search stops there rather than paying it.
AUTO_BUDGET_MIN_SLOPE = 0.10

# Largest single UNBRACKETED downward step. The secant's slope early in
# a search is read off points that may both sit on the plateau, which
# understates how fast utilization falls once the cap bites; without a
# leash one blind step lands deep in starvation and the probe budget is
# spent climbing back out.
AUTO_BUDGET_MAX_STEP = 0.20

# Step taken when two consecutive probes measure the SAME utilization
# and there is nothing feasible yet to stop on - the cut was too small
# to bite, so take a real one.
AUTO_BUDGET_STEP = 0.10


# ---------------------------------------------------------------------
# DELTA-STARVATION DIAGNOSTICS (report-only; thresholds RETIRED)
# ---------------------------------------------------------------------
# The supply gate above is a whole-clip MEAN over the transport and is
# blind to picture damage: a clip can pass it with a clean transport
# (zero underruns, zero depth clips) while still carrying sustained
# banding, because when a frame's deltas do not fit the per-frame caps,
# encode_delta spends the budget on whole paint-order tiles and the
# deferred tiles read as stale strips of content. starvation_stats()
# counts those budget-bound frames, their worst concentrated run, and
# the delta-frame PSNR tail - sound measurements, reported on every
# streaming encode.
#
# The two threshold constants below and starvation_warns() are RETIRED
# and UNCALIBRATED: the bound-frame-fraction warning they drove was
# withdrawn (owner ruling) once the metric was shown not to separate a
# visually clean fixture from a visibly banded one. Kept in place,
# unreferenced by encode(), only so re-derivation has a starting point
# - do not re-enable a warning on these numbers without new ground
# truth. The likely correct axis is deferral SEVERITY (how much of a
# bound frame went unpainted, and how long a band is held stale), not
# deferral COUNT; starvation_stats()'s per-frame records are the raw
# material for building that measure.
STARVE_WARN_BOUND_FRAC = 0.08
STARVE_WARN_BURST_FRAC = 0.60

# LIVE measurement parameter (not a threshold): the sliding-window
# LENGTH used by starvation_stats() to report the worst concentrated
# run. A fixed DURATION converted to frames per clip fps - an
# fps-invariant window is the only one that means the same thing to a
# viewer (a fixed frame count would be 0.5 s at 25 fps and 1.25 s at
# 10 fps). 0.5 s is the perceptually relevant scale: below roughly a
# quarter-second a stale band reads as a transient flicker the eye
# forgives, while half a second of held-stale strips reads
# unambiguously as broken picture.
STARVE_BURST_WINDOW_S = 0.5


def silicon_r(width, height, density=None):
    """Measured composed-player decode ratio for this shape class at this
    DENSITY (mean modeled decode T over the shape's usable budget): R =
    silicon T/frame / (model T/frame / audio_factor), so R x model_T is af x
    the true silicon decode T (a caller wanting true decode time divides by
    af again).

    Any number of anchors per class: sorted by density, linear between
    neighbours, clamped outside them. density None returns the class's
    largest R, the conservative value for a caller that cannot know its
    stream's density; a dense-by-construction frame (a keyframe chunk)
    passes density=1.0. Every gapped height reads the one gapped class."""
    if not is_gapped(width, height):
        key = "flat_320" if int(width) == 320 else "flat_256"
    else:
        key = "gapped"
    pts = sorted(TMODEL_SILICON_R[key])
    if density is None:
        return max(r for _d, r in pts)
    d = float(density)
    if d <= pts[0][0]:
        return pts[0][1]
    for (d0, r0), (d1, r1) in zip(pts, pts[1:]):
        if d <= d1:
            return r0 + (r1 - r0) * (d - d0) / (d1 - d0)
    return pts[-1][1]


def pace_trickle_frac(audio_real_bytes):
    """Fraction of a frame's audio feed that is ROOM-LIMITED and must
    trickle from the player's `.pace` spin (see AUD_PUMP_CALL_T). 0.0
    whenever 2 x aBytes fits the ring's usable span - which, since the
    ring became the whole audio bank, is EVERY encodable fps:
    AUD_FRAME_MAX 3072 caps 2 x aBytes at 6144 against a span of 8176.
    The function is kept as the live guard on that inequality rather
    than hard-wired to zero, so that moving either constant re-prices
    the gate instead of silently under-charging it.

    NOTE the span is AUD_RING-AUD_GUARD, not AUD_FRAME_MAX - the two
    happen to be equal today. The player's room test is against the
    ring."""
    a = float(audio_real_bytes or 0)
    if a <= 0.0:
        return 0.0
    span = AUD_RING - AUD_GUARD
    return max(0.0, min(1.0, (2.0 * a - span) / a))


def stream_supply_check(mean_t, mean_demand_bytes, audio_pad_bytes, fps,
                         width, height, audio_real_bytes=None):
    """Mean-rate streaming feasibility for an emitted stream. mean_t =
    mean modeled decode T/frame (TMODEL prices), mean_demand_bytes =
    mean (audio pad + 512-padded payload) per frame. Returns a dict:
    utilization (busy + audio copy + SD time + pace-pump contention
    over the frame period; > 1.0 is unstreamable), busy_ms, audio_ms,
    sd_ms, pump_ms, period_ms, demand_kbs, and suggested_budget (the
    --stream-budget scale that lands the mean at STREAM_TARGET_UTIL,
    from the audio-demand-invariant solve). audio_real_bytes: the
    encode's REAL (pre-pad) audio bytes/frame - the quantity the
    player's ring room test uses; None (legacy callers) prices no pace
    contention, which is correct at every encodable fps now that the
    ring is the whole audio bank (see pace_trickle_frac).

    busy_ms recovers TRUE silicon decode wall time via silicon_r()/af
    (R already carries its own /af - see the silicon_r docstring); the
    naive mean_t * silicon_r / clock double-counts af and under-prices
    busy. wire_eff (SD_WIRE_BYTES_PER_MS * af) is the measured producer
    rate, armed. density is the stream's mean T over the streamed usable
    budget, the key TMODEL_SILICON_R was measured at."""
    af = TMODEL_COEFFS["audio_factor"]
    clock = TMODEL_COEFFS["clock_khz"]
    period_ms = 1000.0 / float(fps)
    wire_eff = SD_WIRE_BYTES_PER_MS * af
    # density-keyed R: the gate knows its stream's density exactly, so
    # busy reads the density-keyed R rather than the shape-only worst
    density = mean_t / usable_budget_t(fps, width, height)
    busy_ms = mean_t * silicon_r(width, height, density) / af / clock
    # AUDIO phase: serial with decode and the pace window, so it is
    # period the producer never gets (see AUDIO_COPY_T_PER_B)
    audio_ms = audio_pad_bytes * AUDIO_COPY_T_PER_B / clock
    sd_ms = mean_demand_bytes / wire_eff
    # pace contention (see AUD_PUMP_CALL_T): exactly zero at every
    # encodable fps since the ring became the whole audio bank - a
    # guard, not a live charge
    pump_ms = (pace_trickle_frac(audio_real_bytes)
               * (mean_demand_bytes / 512.0) * AUD_PUMP_CALL_T / clock)
    util = (busy_ms + audio_ms + sd_ms + pump_ms) / period_ms
    # scaling the operating point scales busy and the payload part of
    # demand; the audio pad and its copy cost are invariant. pump_ms is
    # proportional to produced blocks, so it scales too - which is what
    # makes a contended clip RE-BUDGET rather than merely fail
    stats = dict(utilization=util, busy_ms=busy_ms, audio_ms=audio_ms,
                 sd_ms=sd_ms, pump_ms=pump_ms,
                 period_ms=period_ms, audio_sd_ms=audio_pad_bytes / wire_eff,
                 demand_kbs=mean_demand_bytes * float(fps) / 1024.0)
    suggested = supply_scale(stats, STREAM_TARGET_UTIL)
    stats["suggested_budget"] = max(0.05, min(1.0, 1.0 if suggested is None else suggested))
    return stats


def supply_scale(stats, target):
    """Operating-point scale (from stream_supply_check stats) that lands mean
    utilization at target: busy, the payload part of the SD fetch and the pump
    scale; the audio pad's fetch and its copy do not. None if nothing scales."""
    fixed = stats["audio_sd_ms"] + stats["audio_ms"]
    scalable = stats["busy_ms"] + (stats["sd_ms"] - stats["audio_sd_ms"]) + stats["pump_ms"]
    return (stats["period_ms"] * target - fixed) / scalable if scalable > 0 else None
# ---------------------------------------------------------------------
# LIMITATION (documented, not implemented - review closure Important 3;
# future work, SP15 3c/T4 candidate): stream_supply_check() above is a
# WHOLE-CLIP MEAN criterion. encode()'s gate divides total projected
# demand and total modeled decode-T by the frame count and compares that
# single mean against one frame period - it has no notion of WHEN in the
# clip the demand lands, only how much of it there is on average.
#
# Two consequences, both currently invisible to the gate:
#   - A sustained high-demand run SHORTER than roughly one ring-depth's
#     worth of frames is absorbed by the ring's own buffering and never
#     underruns, even while its INSTANTANEOUS utilization is well over
#     1.0 - only an excursion that outlasts the ring's absorption
#     capacity actually starves playback. At 008-class heavy demand
#     (~85 blocks/frame) a ring holding ~2495 blocks (Card #3) absorbs
#     roughly 2495/85 =~ 29 frames of such an excursion before it would
#     underrun. A clip whose MEAN is comfortably admissible can still
#     contain a shorter high-demand run the mean never sees.
#   - Keyframe span chunks are deliberately NOT scaled by
#     --stream-budget (encode_clip: rare, ring-amortized on average) -
#     which also means cut-heavy content (frequent keyframes) clusters
#     its highest-demand frames together rather than spreading them out,
#     exactly the excursion shape the whole-clip mean cannot see.
#
# suggested_budget above is ADVISORY, not exact: it is one linear solve
# against the mean-rate invariant (scale busy_ms and the payload part of
# sd_ms, hold the audio pad fixed). Payload size does not respond to
# --stream-budget linearly in practice (a smaller byte/T cap changes
# which frames fall back to fewer changed pixels, coarser fill choices,
# etc.), so a second encode-and-recheck iteration may be needed to land
# inside the target utilization band, particularly after a large
# suggested change.
#
# A WINDOWED/BURST criterion - checking utilization over a sliding
# window sized to the ring depth, not just the whole-clip mean - would
# close both gaps. Out of scope here. (3c note, carried per the stage
# queue: this limitation is DOCUMENTED-ACCEPTED for v2.0 - the direct-
# serve gate below deliberately uses the WORST frame instead, because
# direct delivery has no ring to absorb excursions at all.)
# ---------------------------------------------------------------------


# ---------------------------------------------------------------------
# DIRECT-SERVE TRANSPORT - armed T per frame section (audio pad + padded
# payload), least squares over DS1 T(ADSW)/16 on 010/012/013/014 (S15).
# Re-fit all three whenever vid_ds_xfer/vid_ds_pad/vid_ds_copy_body change.
# Old layout only (DIRECT_LAYOUT "old"); the raw layout uses RAW_K below.
# ---------------------------------------------------------------------
DIRECT_T_PER_B = 24.2       # per section byte, SD wire included
DIRECT_COL_T = 674.6        # per column of a gapped surface
DIRECT_FRAME_T = 28061.3    # per frame [raised 1307.3 T]

# expert multiplier on the per-byte term only (videnc --direct-transport-factor)
DIRECT_TRANSPORT_FACTOR = 1.00

# Direct-serve is on-rate or refused - there is no accept-slow override.
# A utilization > 1.0 always raises SystemExit; see _encode_direct.


def direct_frame_terms(section_bytes, width, height, transport_factor=None):
    """(byte_ms, col_ms, frame_ms) to serve one direct frame section at
    28 MHz: the armed DS1 terms, with the frame-loop glue the sweep does not
    time (glue_t, unarmed) over audio_factor in frame_ms. transport_factor
    scales byte_ms only; None = DIRECT_TRANSPORT_FACTOR."""
    tf = (DIRECT_TRANSPORT_FACTOR if transport_factor is None
          else float(transport_factor))
    tc = TMODEL_COEFFS
    clock = tc["clock_khz"]
    cols = 320 if is_gapped(width, height) else 0
    return (section_bytes * DIRECT_T_PER_B * tf / clock,
            cols * DIRECT_COL_T / clock,
            (DIRECT_FRAME_T + tc["glue_t"] / tc["audio_factor"]) / clock)


def direct_frame_ms(section_bytes, width, height, transport_factor=None):
    """Wall ms to serve one direct frame section (see direct_frame_terms)."""
    return sum(direct_frame_terms(section_bytes, width, height, transport_factor))


def direct_supply_check(worst_frame_bytes, fps, width, height,
                        transport_factor=None):
    """Direct-serve wire feasibility. Every byte of a frame section (audio
    blocks + payload blocks, padding included) crosses the SD wire inside
    that frame's period with no ring to absorb a burst, so the criterion is
    the WORST frame, not the clip mean. utilization = direct_frame_ms over
    the period; > 1.0 refuses. transport_factor as in direct_frame_terms."""
    period_ms = 1000.0 / float(fps)
    byte_ms, col_ms, frame_ms = direct_frame_terms(
        worst_frame_bytes, width, height, transport_factor)
    sd_ms = byte_ms + col_ms + frame_ms
    return dict(utilization=sd_ms / period_ms, sd_ms=sd_ms,
                byte_ms=byte_ms, col_ms=col_ms, frame_ms=frame_ms,
                period_ms=period_ms,
                demand_kbs=worst_frame_bytes * float(fps) / 1024.0)


def direct_worst_section_bytes(fps, width, height):
    """Section bytes of a direct frame carrying PAL, the dearest frame:
    audio pad + 512-padded KSTART + PAL + COPY ops over width x height +
    KFLIP (emit_direct_frame_payload's composition)."""
    raw = int(width) * int(height)
    payload = (1 + 1 + PAL_BLOCK_SIZE
               + sum(L + (2 if L <= 255 else 3) for L in _chunk_lengths(raw)) + 1)
    return audio_layout(fps)[3] + -(-payload // 512) * 512


def direct_max_raw_bytes(fps, width, height, util=1.0, transport_factor=None):
    """Largest width x h, h <= height, whose worst direct frame passes
    direct_supply_check at util; 0 if none. Every height is priced: at 320
    wide only 256 is flat, so admission is not monotone in height."""
    for h in range(int(height), 0, -1):
        worst = direct_worst_section_bytes(fps, width, h)
        if direct_supply_check(worst, fps, width, h,
                               transport_factor)["utilization"] <= util:
            return int(width) * h
    return 0


# ---------------------------------------------------------------------
# RAW DIRECT GATE - armed T of one raw frame (raw_model_t terms), fitted by
# tests/raw_fit.py (model 1c) to the KS3 bench 2026-11-25 NXBW and NXBM rows
# (tests/core303/results/2026-11-25-ks3-legRAW1C). "mono" is the zxnDMA form.
# ---------------------------------------------------------------------
RAW_K = {
    "stereo": dict(
        a=1.06181,       # armed factor [ARSE, RSEC] 8 clips
        tb=16.9890,      # 16 x a
        tsnd=9069.23,    # sound sector [ARSW, RSWP, counted overhead] 8 clips
        tf=1438.24,      # frame remainder, same points
        tp=13270.26),    # palette sector [RFR0, RSWP, ARSW] 8 clips
    "mono": dict(
        a=1.00784,       # armed factor [MHST, RHST] 8 clips
        tb=16.1254,      # 16 x a
        tsnd=9412.87,    # sound sector [MRSW, counted overhead] 8 clips
        tf=579.51,       # frame remainder, same points
        tp=12322.48),    # palette sector [RFR0, RSWP, MRSW] 8 clips
}
RAW_STALL_T = 23.38            # AHST bin 1 upper edge x ARSE/RSEC
RAW_PERIOD_FIELD_T = 567264    # one field, 311 x 1824 T (+3 timing): reference only
# Frames are paced by sound consumption: period = samples x one sample's T.
# Stereo: CTC 0 at 16 x 112 T. Mono: the zxnDMA's prescaled burst, measured.
RAW_SAMPLE_T = {"stereo": 1792.0, "mono": 1799.64}
RAW_RATES = (25, 16.67, 12.5)  # even-cadence rates: a raw refusal offers them, cadence_note names them

# Unarmed base T of the player's frame program, equal to tests/nxv2_bench_rows.py
# (VR_*), pinned there to the emitted bytes: open, slide call and ret, column hop,
# page end, fast program frame cost, first sector, vid_raw_frame, last-sector pad
# read; the train's pass, pre-open pad, page check not taken / taken, partial patch.
RAW_OPEN_T = 86
RAW_READ_T = 27
RAW_HOP_T = 11
RAW_PAGE_T = 32
RAW_FAST_T = 110
RAW_FIRST_T = 152
RAW_FRAME_OV_T = 401
RAW_PAD_T = 37
RAW_PASS_T = 27
RAW_TPAD_T = 4
RAW_CHK_T = 18
RAW_CHK_PAGE_T = 67
RAW_PATCH_T = 40
RAW_OPEN_BUDGET = 24           # bytes the train rule counts an open at
RAW_TRAIN_ROOM = 8156          # bytes for period and driver in page B


def _raw_x0(width, surface_width):
    """Left margin in columns the player stages: centred on the 320 surface."""
    return (320 - int(width)) // 2 if surface_width == 320 else 0


def _raw_train(width, height, surface_width):
    """The column train's numbers (tests/nxv2_bench_rows.py raw_train), or None
    on a flat surface (256 surface, or height 256): no train there."""
    w, h = int(width), int(height) & 0xFF or 256
    if surface_width != 320 or h == 256:
        return None
    total, c0 = w * h, -_raw_x0(w, surface_width) & 31
    g = h & -h
    big, cp = 512 * h // g, 512 // g
    lp = min(big, total)
    passes = -(-total // lp)
    partial = total % lp != 0 and passes > 1
    m = min(32, cp)
    checks = 0 if passes == 1 else sum((j - c0) % m == 0 for j in range(1, cp))
    cols = lp // h
    starts = -(-lp // 512)
    if passes == 1:
        pe = sum((u - c0) % 32 == 0 for u in range(1, w))
    else:
        pe = sum((p * cp - c0) % 32 == 0 for p in range(1, passes))
    nbytes = (2 * lp + 3 * cols + RAW_OPEN_BUDGET * starts + (starts - 1) + 5 * checks + 1
              + 6 + 3 * (passes - 1) + 7 * pe + (10 if partial else 0) + 3)
    return dict(Cp=cp, passes=passes, partial=partial, c0=c0, m=m, pe=pe, bytes=nbytes)


def raw_variant(width, height, surface_width):
    """The frame program the player builds: "train" when the column train fits
    page B, else "inline"."""
    t = _raw_train(width, height, surface_width)
    return "train" if t and t["bytes"] <= RAW_TRAIN_ROOM else "inline"


def raw_frame_overhead(width, height, surface_width):
    """Unarmed T of a pixels-only frame beyond 16 T a data byte (pad included),
    on the program raw_variant names (tests/nxv2_bench_rows.py raw_frame_overhead)."""
    w, h = int(width), int(height) & 0xFF or 256
    x0 = _raw_x0(w, surface_width)
    total, c0 = w * h, -x0 & 31
    gapped = surface_width == 320 and h < 256
    unit = h if gapped else 256
    nsec = -(-total // 512)
    pages = sum((u - c0) % 32 == 0 for u in range(1, total // unit))
    t = RAW_FRAME_OV_T + RAW_FAST_T + RAW_FIRST_T + (nsec - 1) * RAW_OPEN_T
    t += RAW_PAD_T if total % 512 else 0
    if raw_variant(w, h, surface_width) == "inline":
        cuts = set(range(512, total, 512))
        if gapped:
            cuts |= set(range(h, total, h))
        else:
            cuts |= set(range((32 - (x0 & 31)) * 256, total, 8192))
        return float(t + (len(cuts) + 1) * RAW_READ_T + (w - 1 if gapped else 0) * RAW_HOP_T
                     + pages * RAW_PAGE_T)
    r = _raw_train(w, h, surface_width)
    t += r["passes"] * RAW_PASS_T + (nsec - r["passes"]) * RAW_TPAD_T
    if r["partial"]:
        t += RAW_PATCH_T
    t += (w - 1 if r["partial"] else w) * RAW_HOP_T
    if r["passes"] == 1:
        return float(t + pages * RAW_PAGE_T)
    k = w % r["Cp"] or r["Cp"]
    pos = [j for j in range(1, r["Cp"]) if (j - r["c0"]) % r["m"] == 0]
    run = (r["passes"] - 1) * len(pos) + sum(j < k for j in pos)
    taken = pages - r["pe"]
    return float(t + run * RAW_CHK_T + taken * (RAW_CHK_PAGE_T - RAW_CHK_T)
                 + r["pe"] * RAW_PAGE_T)


def _util_txt(u):
    """u to 2 places, more when 2 would not read over 1.00."""
    if u <= 1.0:
        return f"{u:.2f}"
    return next((f"{u:.{d}f}" for d in range(2, 7) if float(f"{u:.{d}f}") > 1.0),
                f"{math.ceil(u * 1e6) / 1e6:.6f}")


def raw_frame_t(width, height, surface_width, fps, form, *, palette=True,
                transport_factor=None, stall_budget="off"):
    """raw_model_t terms of one raw frame of this shape, rate and sound form
    (RAW_K[form]), plus glue_t, the frame-loop glue the sweeps do not time.
    transport_factor scales the per-byte term (None = 1.0); stall_budget
    "measured" adds RAW_STALL_T."""
    if form not in RAW_K:
        raise ValueError(f"sound form must be stereo or mono, got {form!r}")
    if stall_budget not in ("off", "measured"):
        raise ValueError(f"stall budget must be off or measured, got {stall_budget!r}")
    geo = raw_layout(width, height, surface_width)
    padded = audio_layout(fps, 2 if form == "stereo" else 1, raw=True)[3]
    t = raw_model_t(geo["sectors"], padded // 512,
                    raw_frame_overhead(width, height, surface_width), palette, RAW_K[form],
                    1.0 if transport_factor is None else float(transport_factor),
                    RAW_STALL_T if stall_budget == "measured" else 0.0)
    t["glue_t"] = TMODEL_COEFFS["glue_t"] / TMODEL_COEFFS["audio_factor"]
    t["total_t"] += t["glue_t"]
    t["variant"] = raw_variant(width, height, surface_width)
    return t


def raw_supply_check(width, height, surface_width, fps, form, **kw):
    """The raw gate's figure: a frame without a palette over the sound period.
    kw: transport_factor, stall_budget (raw_frame_t)."""
    t = raw_frame_t(width, height, surface_width, fps, form, palette=False, **kw)
    samples = audio_layout(fps, 2 if form == "stereo" else 1, raw=True)[1]
    period = samples * RAW_SAMPLE_T[form]
    return dict(utilization=t["total_t"] / period, period_t=period, total_t=t["total_t"],
                terms=t, form=form, ref_period_t=RAW_PERIOD_FIELD_T * 50 / float(fps))


def raw_max_height(width, surface_width, fps, form, util=1.0, **kw):
    """Tallest raw picture this wide (256 down to 1) whose frame without a
    palette is within util; 0 if none. surface_width: 256, 320 or "auto"."""
    for h in range(256, 0, -1):
        try:
            sw, _ = raw_surface(width, h, surface_width)
        except SystemExit:
            continue
        if raw_supply_check(width, h, sw, fps, form, **kw)["utilization"] <= util:
            return h
    return 0


def _raw_factor_txt(kw):
    """'; --direct-transport-factor F' when F is not the default 1.00."""
    f = kw.get("transport_factor")
    return "" if f is None or float(f) == 1.0 else f"; --direct-transport-factor {float(f):g}"


def _raw_refusal(width, height, surface_width, fps, checks, **kw):
    """SystemExit text for a raw shape over 1.00 in each form of checks."""
    over = ", ".join(f"{f} {_util_txt(c['utilization'])}" for f, c in checks.items())
    tall = ", ".join(f"{width}x{h} {f}" if h else f"no height in {f}"
                     for f in RAW_K for h in [raw_max_height(width, surface_width, fps, f, **kw)])
    for r in RAW_RATES:
        if r >= float(fps) - 1e-9:
            continue
        us = {f: raw_supply_check(width, height, surface_width, r, f, **kw)["utilization"]
              for f in RAW_K}
        if min(us.values()) <= 1.0:
            lower = (f"{width}x{height} plays at {r:g} fps ("
                     + ", ".join(f"{f} {_util_txt(u)}" for f, u in us.items()) + "). ")
            break
    else:
        lower = (f"{width}x{height} plays at no lower rate of "
                 + ", ".join(f"{r:g}" for r in RAW_RATES) + " fps. ")
    return (f"error: raw --direct cannot play {width}x{height} at {float(fps):g} fps: "
            f"utilization {over} on a frame without a palette (over 1.00"
            f"{_raw_factor_txt(kw)}). Tallest at "
            f"{width} wide and {float(fps):g} fps: {tall}. {lower}Use a smaller shape or "
            f"a lower --fps.")


def raw_pick_sound(width, height, surface_width, fps, want="auto", **kw):
    """(form, raw_supply_check) for want "auto": stereo when it holds rate,
    else mono with a note, else SystemExit; "stereo"/"mono" force the form
    and refuse over 1.00. Shape and rate only: runs before extraction."""
    if want not in ("auto", "stereo", "mono"):
        raise ValueError(f"sound must be auto, stereo or mono, got {want!r}")
    checks = {}
    for form in (("stereo", "mono") if want == "auto" else (want,)):
        checks[form] = raw_supply_check(width, height, surface_width, fps, form, **kw)
        if checks[form]["utilization"] <= 1.0:
            if form == "mono" and want == "auto":
                print(f"  note: stereo does not hold rate at this shape (utilization "
                      f"{_util_txt(checks['stereo']['utilization'])} on a frame without a "
                      f"palette); encoding mono sound "
                      f"({_util_txt(checks['mono']['utilization'])}). --direct-sound "
                      f"stereo forces stereo.")
            return form, checks[form]
    raise SystemExit(_raw_refusal(width, height, surface_width, fps, checks, **kw))


def raw_debt_check(palette_flags, width, height, surface_width, fps, form, **kw):
    """Lateness walk over a clip's frames (palette_flags: one bool a frame):
    debt = max(0, debt + frame T - period). ok while the peak is within
    limit_t, the form's tp (one palette frame at exactly 1.00). frame is
    the peak's 0-based index, None when no debt accrues."""
    period = raw_supply_check(width, height, surface_width, fps, form, **kw)["period_t"]
    t_pal = raw_frame_t(width, height, surface_width, fps, form, palette=True, **kw)["total_t"]
    t_px = raw_frame_t(width, height, surface_width, fps, form, palette=False, **kw)["total_t"]
    debt = peak = 0.0
    frame = None
    for i, pal in enumerate(palette_flags):
        debt = max(0.0, debt + (t_pal if pal else t_px) - period)
        if debt > peak:
            peak, frame = debt, i
    limit = RAW_K[form]["tp"]
    return dict(peak_t=peak, limit_t=limit, frame=frame, ok=peak <= limit)


def raw_palette_flags(ex):
    """(cuts, flags) of an extracted clip: scene cuts inside it, and one bool
    a frame, True on each scene's first frame (frame 0 included)."""
    n = ex["nframes"]
    cuts = [c for c in detect_scene_cuts(ex["chg"]) if 0 < c < n]
    flags = [False] * n
    for s in [0] + cuts:
        if s < n:
            flags[s] = True
    return cuts, flags


def _raw_cut_ok(flags, width, h, surface, fps, form, **kw):
    hs, _ = raw_surface(width, h, surface)
    return (raw_supply_check(width, h, hs, fps, form, **kw)["utilization"] <= 1.0
            and raw_debt_check(flags, width, h, hs, fps, form, **kw)["ok"])


def _raw_cut_lower(flags, width, height, surface, fps, forms, **kw):
    """Tallest height under height at which one of forms plays these cuts; 0 if none."""
    for h in range(height - 1, 0, -1):
        if any(_raw_cut_ok(flags, width, h, surface, fps, f, **kw) for f in forms):
            return h
    return 0


def _raw_cut_text(kind, debt, flags, width, height, surface, fps, form, forms=None, **kw):
    """The scene-cut message: kind "refuse", "auto" (mono used) or "stereo"
    (encoded anyway). debt is the walk of form; forms are the sound forms a
    lower height may use (default: form)."""
    sw, _ = raw_surface(width, height, surface)
    period = raw_supply_check(width, height, sw, fps, form, **kw)["period_t"]
    frac = debt["peak_t"] / period
    f = kw.get("transport_factor")
    factor = "" if f is None or float(f) == 1.0 else f" (--direct-transport-factor {float(f):g})"
    where = (f"at frame {debt['frame'] + 1} (counting from 1) the picture "
             f"{'would fall' if kind == 'auto' else 'falls'} furthest behind, by about "
             f"{1000.0 * frac / float(fps):.1f} ms ({100.0 * frac:.1f} percent of a frame)")
    why = "each scene cut costs extra loading time, and this clip's cuts come too close together"
    at = f"{width}x{height}, {float(fps):g} fps"
    if kind == "auto":
        return (f"warning: stereo sound cannot keep up with this clip at {at}{factor}: {why} "
                f"for stereo at a picture this size - {where}. Encoding with mono sound "
                f"instead; --direct-sound stereo forces stereo.")
    forms = forms or (form,)
    lower = _raw_cut_lower(flags, width, height, surface, fps, forms, **kw)
    if kind == "stereo":
        smaller = f"{width}x{lower} or smaller" if lower else "a smaller picture"
        if _raw_cut_ok(flags, width, height, surface, fps, "mono", **kw):
            fix = f"--direct-sound auto or mono, or {smaller}, avoids it"
        else:
            fix = f"{smaller[0].upper()}{smaller[1:]} avoids it"
        return (f"warning: the picture may stutter briefly after closely spaced scene cuts "
                f"at {at} with stereo sound{factor}: {why} for a picture this size - "
                f"{where}. {fix}.")
    label = "stereo or mono" if len(forms) > 1 and form == "mono" else form
    use = (f"The tallest picture at this width that plays these cuts is {width}x{lower}."
           if lower else "Use a smaller picture.")
    return (f"error: raw --direct cannot play this clip at {at} with {label} sound{factor}: "
            f"{why} for a picture this size - {where}. {use}")


class RawCutRefusal(SystemExit):
    """raw_cut_sound's refusal: the clip's scene cuts outrun the raw route."""


def raw_cut_sound(flags, width, height, surface, fps, want, form, **kw):
    """(form, debt, warning) for a clip's palette flags; form is the one the
    supply check picked. Cuts that outrun stereo: want "auto" falls to mono
    with a warning when mono plays them, want "stereo" keeps stereo with a
    warning; anything else is RawCutRefusal. warning is None when the cuts pass."""
    sw, _ = raw_surface(width, height, surface)
    debt = raw_debt_check(flags, width, height, sw, fps, form, **kw)
    if debt["ok"]:
        return form, debt, None
    args = (flags, width, height, surface, fps)
    if form == "stereo" and want == "stereo":
        return form, debt, _raw_cut_text("stereo", debt, *args, "stereo", **kw)
    forms = tuple(RAW_K) if want == "auto" else (form,)
    if form == "stereo" and want == "auto":
        if raw_supply_check(width, height, sw, fps, "mono", **kw)["utilization"] <= 1.0:
            mono = raw_debt_check(flags, width, height, sw, fps, "mono", **kw)
            if mono["ok"]:
                return "mono", mono, _raw_cut_text("auto", debt, *args, "stereo", **kw)
            raise RawCutRefusal(_raw_cut_text("refuse", mono, *args, "mono", forms, **kw))
    raise RawCutRefusal(_raw_cut_text("refuse", debt, *args, form, forms, **kw))


def uncompressed_best_fit(width, height, fps, sound="auto", **kw):
    """(rate, form) of the uncompressed route for this shape: the all-full rate
    (allfull_fastest) up to fps in sound. auto: at fps itself stereo, else mono;
    below fps the fastest stereo rate, else the fastest mono. None when nothing
    fits or the player refuses the shape. kw: transport_factor, stall_budget."""
    if sound not in ("auto", "stereo", "mono"):
        raise ValueError(f"sound must be auto, stereo or mono, got {sound!r}")
    try:
        raw_surface(width, height, 320)
    except SystemExit:
        return None
    forms = ("stereo", "mono") if sound == "auto" else (sound,)
    rates = {f: allfull_fastest(width, height, fps, f, **kw) for f in forms}
    if sound == "auto":
        for form in forms:
            if rates[form] == float(fps):
                return float(fps), form
    for form in forms:
        if rates[form] is not None:
            return rates[form], form
    return None


def cadence_note(fps):
    """The advice line for an uncompressed clip at a rate other than RAW_RATES; None at those."""
    if min(abs(float(fps) - r) for r in RAW_RATES) < 0.005:
        return None
    rates = ", ".join(f"{r:g}" for r in RAW_RATES[:-1]) + f" and {RAW_RATES[-1]:g}"
    return (f"note: this clip plays at {float(fps):.2f} frames a second; at {rates} frames a "
            f"second nearly every frame shows for the same time, so steady motion is smoothest "
            f"at those rates.")


# ---------------------------------------------------------------------
# Low-level op emission + costing. Any run/skip/copy segment longer than
# a single op's count field is CHUNKED into consecutive ops of the same
# kind (matches _chunk_lengths below) - correctness never depends on
# the 64-byte DMA threshold, only on the count-field width.
#
# Split rule: a sub-threshold remainder after full DMA chunks is NOT split
# into its own op - an emission choice that never under-prices a frame
# (measured ceiling +0.207% of decode net of wire, 2026-09-15).
# ---------------------------------------------------------------------

def _chunk_lengths(n):
    """Split n into a list of op-sized chunks: the terminal chunk uses
    the 8-bit count field (<=255) whenever what remains already fits;
    every earlier chunk is a 16-bit count field chunk (<=65535)."""
    out = []
    n = int(n)
    while n > 0:
        if n <= 255:
            out.append(n)
            n = 0
        else:
            c = min(n, 65535)
            out.append(c)
            n -= c
    return out


def op_skip(n):
    parts = []
    for L in _chunk_lengths(n):
        if L <= 255:
            parts.append(bytes([OP_SKIP8, L]))
        else:
            parts.append(bytes([OP_SKIP16]) + L.to_bytes(2, "little"))
    return b"".join(parts)


def op_run(n, colour):
    parts = []
    for L in _chunk_lengths(n):
        if L <= 255:
            parts.append(bytes([OP_RUN8, L, colour & 0xFF]))
        else:
            parts.append(bytes([OP_RUN16]) + L.to_bytes(2, "little") + bytes([colour & 0xFF]))
    return b"".join(parts)


def op_copy(payload):
    """payload: bytes-like literal data (arbitrary length)."""
    payload = bytes(payload)
    n = len(payload)
    parts = []
    pos = 0
    while pos < n:
        remaining = n - pos
        if remaining <= 255:
            parts.append(bytes([OP_COPY8, remaining]) + payload[pos:pos + remaining])
            pos += remaining
        else:
            c = min(remaining, 65535)
            parts.append(bytes([OP_COPY16]) + c.to_bytes(2, "little") + payload[pos:pos + c])
            pos += c
    return b"".join(parts)


# ---------------------------------------------------------------------
# Event pricing: nxv2path walks each op at the payload's file offset, and
# EVENT_TERMS maps its counters to terms (the sitting-5 rules' S4 map).
# ---------------------------------------------------------------------
assert (nxv2path.OP_FEND, nxv2path.OP_SKIP16, nxv2path.OP_RUN8, nxv2path.OP_RUN16,
        nxv2path.OP_COPY8, nxv2path.OP_COPY16, nxv2path.OP_PAL, nxv2path.OP_SKIP8,
        nxv2path.OP_KFLIP, nxv2path.OP_KSTART) == (
    OP_FEND, OP_SKIP16, OP_RUN8, OP_RUN16, OP_COPY8, OP_COPY16, OP_PAL, OP_SKIP8,
    OP_KFLIP, OP_KSTART)
assert nxv2path.DMA_CHUNK == TMODEL_COEFFS["copy_dma_chunk"] == TMODEL_COEFFS["fill_dma_min"]
assert nxv2path.PAL_BYTES == PAL_BLOCK_SIZE

# counter -> terms; "gap:" on a gapped surface, "gaplo:" on gapped heights up
# to the DMA chunk, "strm:" on a streamed clip; () is zero-cost
EVENT_TERMS = {
    "fast_skip8": ("t_skip", "gap:gap_fast_t"),
    "fast_run8": ("t_op_run", "gap:gap_fast_t"),
    "fast_copy8": ("t_op_copy", "gap:gap_fast_t"),
    "thr_run8": ("t_op_run", "fill_dma_path_t"),
    "thr_copy8": ("t_op_copy", "copy_dma_path_t"),
    "edge_skip8": ("edge_skip_t",),
    "edge_run8": ("edge_run_t",),
    "edge_copy8": ("edge_copy_t",),
    "gap_skip8": ("edge_skip_t", "gap_bail_skip_t"),
    "gap_run8": ("edge_run_t", "gap_bail_t"),
    "gap_copy8": ("edge_copy_t", "gap_bail_t"),
    "src_copy8": ("edge_copy_t",),
    "op_skip16": ("t_skip16",),
    "op_run16": ("t_op_run", "run16_entry_t"),
    "op_copy16": ("t_op_copy", "copy16_entry_t"),
    "slow_skip8": ("t_skip",),
    "slow_skip16": ("t_skip16", "slow_fetch_t"),
    "slow_run8": ("t_op_run", "slow_fetch_t"),
    "slow_run16": ("t_op_run", "run16_entry_t", "slow_fetch_t", "slow_fetch_t"),
    "slow_copy8": ("t_op_copy",),
    "slow_copy16": ("t_op_copy", "copy16_entry_t", "slow_fetch_t", "slow_cmp_t"),
    "fast_hop_skip8": ("fast_hop_skip_t",),
    "fast_hop_run8": ("fast_hop_run_t",),
    "fast_hop_copy8": ("fast_hop_copy_t",),
    "fast_hop0_run8": (),              # a subset of fast_hop_run8, priced there
    "fast_hop0_copy8": (),             # a subset of fast_hop_copy8, priced there
    "fast_dst_seams": ("dst_seam_t",),
    "copy8_srcedge": ("srcedge_t",),
    "run_fast_b": ("fill_cpu",),
    "copy_fast_b": ("fetch_short",),
    "copy_ldi_passes": ("copy_ldi_pass_t",),
    "run_cpu_passes": ("fill_cpu_pass_t",),
    "skip_passes": ("t_skip_pass",),
    "gap_skip_passes": ("gap_skip_pass_t",),
    "run_cpu_chunks8": ("fill_body_cpu_t", "gaplo:gap_chunk_t"),
    "run_cpu_chunks16": ("fill_body_cpu_t", "gaplo:gap_chunk_t"),
    "run_dma_chunks8": ("fill_dma_setup", "gaplo:gap_chunk_t"),
    "run_dma_chunks16": ("fill_dma_setup", "gaplo:gap_chunk_t"),
    "copy_ldi_chunks8": ("copy_body_ldi_t", "gaplo:gap_chunk_t"),
    "copy_ldi_chunks16": ("copy_body_ldi_t", "gaplo:gap_chunk_t"),
    "copy_dma_chunks8": ("copy_dma_setup", "gaplo:gap_chunk_t"),
    "copy_dma_chunks16": ("copy_dma_setup", "gaplo:gap_chunk_t"),
    "run_cpu_b": ("fill_cpu",),
    "run_dma_b": ("fill_dma_per_b",),
    "copy_ldi_b": ("fetch_short",),
    "copy_dma_b": ("copy_dma_per_b",),
    "dst_exact_chunks": ("dst_exact_t",),
    "cap_arm_chunks": ("cap_arm_t",),
    "gap_hi_chunks": ("gap_chunk_hi_t",),
    "copy_src_chunks": ("src_exact_t",),
    "col_hops": ("col_hop_t",),
    "dst_seams": ("dst_seam_t",),
    "src_parity_seams": ("src_parity_seam_t", "strm:src_seam_strm_t"),
    "src_bank_seams": ("src_bank_seam_t", "strm:src_seam_strm_t"),
    "src_edge_hdr": ("src_edge_t",),
    "src_slow_hdr": ("src_slow_hdr_t",),
    "src_wrap_hdr": ("src_edge_t", "src_wrap_t"),
    "pal_ops": ("t_palette",),
    "pal_straddles": ("t_palette", "pal_straddle_t"),
    "pal_chunks": (),                  # 1 or 2; pal_straddle_t measures 2
    "kstart": (),                      # kstart..fend_span: in the frame-type terms
    "kflip": (),
    "fend": (),
    "fend_span": (),
}
assert set(EVENT_TERMS) | nxv2path.DIAGNOSTIC == set(nxv2path.Events.__dataclass_fields__)

FRAME_TYPES = ("delta", "first", "middle", "last", "single")
BLOCK_B = 512               # the container's alignment: audio pad and payload blocks
# payload starts with no known offset: the 16 512-aligned window phases on an
# odd page, whose first seam is the dearer bank seam
SRC_PHASES = tuple(nxv2path.WIN_BYTES + k * BLOCK_B
                   for k in range(nxv2path.WIN_BYTES // BLOCK_B))
_UNBOUNDED_PAGES = 1 << 16  # dest pages of an unknown-shape (flat) surface


def event_coeffs(width=None, height=None, streamed=True):
    """{counter: T} for nxv2path.Events.price on this surface, every counter
    but the diagnostics. Shape None prices a flat surface."""
    tc = TMODEL_COEFFS
    gapped = width is not None and is_gapped(width, height)
    low = gapped and int(height) <= tc["copy_dma_chunk"]
    out = {}
    for name, terms in EVENT_TERMS.items():
        t = 0.0
        for term in terms:
            cond, _sep, key = term.rpartition(":")
            if ((cond == "gap" and not gapped) or (cond == "gaplo" and not low)
                    or (cond == "strm" and not streamed)):
                continue
            t += tc[key]
        out[name] = t
    return out


def frame_events(ops, width=None, height=None, dst=None, in_span=False,
                 copy_thr=None, run_thr=None, src_offset=None):
    """(nxv2path.Events, nxv2path.State) of one payload's (opcode, n) ops with
    the payload at file offset src_offset (None: the source window clear), at
    the model's kernel selects unless given. dst (page, DE) defaults to the
    fresh cursor. Shape None walks a flat surface with no page limit."""
    if width is None:
        surface, pages = (256, 192, False), _UNBOUNDED_PAGES
    else:
        surface, pages = (int(width), int(height), is_gapped(width, height)), None
    tc = TMODEL_COEFFS
    return nxv2path.simulate(
        ops, surface, src_offset, dst=(0, nxv2path.DST_WIN) if dst is None else tuple(dst),
        in_span=in_span, copy_thr=tc["copy_dma_min"] if copy_thr is None else copy_thr,
        run_thr=tc["run_dma_min"] if run_thr is None else run_thr, dst_pages=pages)


def frame_price(ops, ftype="delta", width=None, height=None, dst=None,
                in_span=False, streamed=True, src_offset=None):
    """(payload bytes, T, nxv2path.State) of one frame's ops through its
    terminal: its frame-type term and its events, source and dest, with the
    payload at file offset src_offset. None prices the dearest of SRC_PHASES
    (bytes and the dest end State do not depend on the offset)."""
    if ftype not in FRAME_TYPES:
        raise ValueError(f"frame type {ftype!r} is not one of {FRAME_TYPES}")
    coeffs = event_coeffs(width, height, streamed)
    nbytes = sum(nxv2path.op_bytes(op, n) for op, n in ops)
    t = state = None
    for offset in (SRC_PHASES if src_offset is None else (int(src_offset),)):
        ev, state = frame_events(ops, width, height, dst, in_span, src_offset=offset)
        priced = ev.price(coeffs)
        t = priced if t is None else max(t, priced)
    return nbytes, TMODEL_COEFFS[f"frame_{ftype}_t"] + t, state


_SEG_OPS = ((OP_SKIP8, OP_SKIP16), (OP_COPY8, OP_COPY16), (OP_RUN8, OP_RUN16))
_KIND_BY_CLS = ("skip", "copy", "run")   # cls 0/1/2, matches segment below
_CLS_BY_KIND = {k: c for c, k in enumerate(_KIND_BY_CLS)}


def _segment_ops(cls, length, out):
    """Append one segment's ops, as the emitters chunk it, to out."""
    op8, op16 = _SEG_OPS[cls]
    for L in _chunk_lengths(length):
        out.append((op8 if L <= 255 else op16, L))


def _op_alone(op, n):
    """(bytes, T) of one op alone at a fresh flat cursor: its envelope,
    entry, kernel passes and chunks; no frame-type or source-window term."""
    ev, _state = frame_events([(op, n), (OP_FEND, 0)])
    return nxv2path.op_bytes(op, n), ev.price(event_coeffs())


def _cost_skip_chunk(L):
    return _op_alone(OP_SKIP8 if L <= 255 else OP_SKIP16, L)


def _cost_run_chunk(L):
    return _op_alone(OP_RUN8 if L <= 255 else OP_RUN16, L)


def _cost_copy_chunk(L):
    return _op_alone(OP_COPY8 if L <= 255 else OP_COPY16, L)


def _fill_t(L):
    """Fill body T of one L B op at a fresh flat cursor, its envelope
    t_op_run excluded (entry, chunks, passes and cap arms included)."""
    return _cost_run_chunk(L)[1] - TMODEL_COEFFS["t_op_run"]


def _copy_t(L):
    """Copy body T of one L B op at a fresh flat cursor, its envelope
    t_op_copy excluded (entry, chunks, passes and cap arms included)."""
    return _cost_copy_chunk(L)[1] - TMODEL_COEFFS["t_op_copy"]


def op_cost(kind, length):
    """kind: 'skip' | 'run' | 'copy'. (bytes, T) of the op(s) one segment
    of length emits, each alone at a fresh flat cursor (see _op_alone)."""
    if kind not in _CLS_BY_KIND:
        raise ValueError(f"unknown op kind {kind!r}")
    ops = []
    _segment_ops(_CLS_BY_KIND[kind], length, ops)
    total_b, total_t = 0, 0.0
    for op, n in ops:
        b, t = _op_alone(op, n)
        total_b += b
        total_t += t
    return total_b, total_t


def stream_cost(gcls, glens, width=None, height=None, streamed=True,
                src_offset=None):
    """(bytes, T) of a delta frame's segment list as emit_delta_ops writes
    it: bytes exclude the FEND byte, T is the whole frame priced at file
    offset src_offset (frame_price)."""
    ops = []
    for c, L in zip(np.asarray(gcls).tolist(), np.asarray(glens).tolist()):
        if L > 0:
            _segment_ops(int(c), int(L), ops)
    ops.append((OP_FEND, 0))
    nbytes, t, _state = frame_price(ops, "delta", width, height, streamed=streamed,
                                    src_offset=src_offset)
    return nbytes - 1, t


# ---------------------------------------------------------------------
# Segmentation - ported from the research prototype (flic2.py's
# close_gaps + build_ops), operating on a "paint order" flat array
# (mode-1 column-major, mode-0 row-major - see flatten_frame below).
# Unlike the prototype's alternating-skip wire scheme, the real v2
# format needs NO skip=0 separators between adjacent non-skip ops, so
# segmentation here is simpler than the prototype's own emission step.
# ---------------------------------------------------------------------
# minimum uniform-run length emitted as RUN inside a changed span: the smallest L
# where RUN plus two COPY splits beats one COPY at the merge exchange rate
# [sitting 5, rule S12, lam = supply_exchange_t_per_byte(320, 256)]
FILLMIN = 30

# Content-triggered keyframe thresholds - ported VERBATIM from the
# research prototype's tuned values (flic2.py / research-realfootage-
# results.md "Method deltas" #3).
THRESHOLDS = [2, 4, 6, 8, 12, 16, 24, 32, 48, 64]
CUT_T, CUT_T_REFRACT = 0.45, 0.60
DRIFT_T, DRIFT_T_REFRACT = 1.5, 3.0
IMPULSE_MULT = 1.7
IMPULSE_MEDIAN_WINDOW = 3

# Anti-drift / staleness controls (SP15 task-2b - the conditional-
# replenishment DEATH SPIRAL fix). On whole-frame slow-drift content
# (Jellyfish gradients) every frame carries thousands of tiny deltas the
# silicon-priced budget cannot afford; importance coarsening drops the
# smallest EVERY frame, so the same pixels starve indefinitely and the
# decoded-vs-source error grows unbounded (the drift trigger only sees
# palette FIT vs the frame's own ceiling, not accumulated decoded error).
# Three encoder-only remedies, all keyed off the fact that err2 below is
# already decoded-surface-vs-target error, i.e. how wrong the screen is:
STALE_DB = 3.0             # (1) staleness-bounded refresh: the decoded screen
                           #     may fall at most this far below the frame's own
                           #     quantize ceiling (po_ceil) before a forced
                           #     keyframe - the hard staleness bound.
                           #     RETIRED AS A TRIGGER (SP17 W4, 2026-08-01):
                           #     measured on the owner's own pan clip the
                           #     PER-PIXEL decoded deficit runs NEGATIVE
                           #     (-1.21 dB mean - the dither displacement
                           #     penalty puts achieved per-pixel PSNR at or
                           #     above po_ceil), so a +3.0 dB bar was
                           #     structurally uncrossable on whole-frame
                           #     slow drift. The staleness guard now
                           #     compares in 4x4 LOCAL-MEAN space (see
                           #     STALE_LM_DB below); this constant is kept
                           #     for the per-frame diagnostics only.

# ---------------------------------------------------------------------
# LOCAL-MEAN (4x4) TRIGGER RE-BASE (SP17 W4, 2026-08-01). The palette-
# lifecycle wave measured why the whole-frame staleness guard and the
# drift trigger could not fire on slow whole-frame decay: both compared
# PER-PIXEL PSNR against po_ceil, and per-pixel PSNR is dominated by
# the deliberate dither displacement, which tracks the ceiling by
# construction (001 pan: decoded deficit MEAN -1.21 dB against a +3.0
# bar). The 4x4 local-mean metric cancels the dither grain and exposes
# the accumulated structural error the triggers exist to bound - it is
# also the metric every SP17 quality claim reads (palette-wave rule:
# LOCAL-MEAN, never per-pixel).
#
# Thresholds DERIVED FROM THE CORPUS (W4 trigger-rebase measurement,
# 2026-08-02: 12-clip C0 subset + the owner's two pan clips at their
# shipped full-shape operating points, triggers silenced, per-frame
# lm-deficit / lm-drift traces; full table in the W4 report):
#
#   lm DEFICIT (decoded screen vs the frame's own lm ceiling):
#     clean/static      church 0.64 max, owner-002 0.69, bunny 2.13
#     at-capacity       boat 5.88, owner-001 pan 5.61, dracula 7.24,
#     equilibria        12 Monkeys 12.55, Miami Vice talk 13.75,
#     (eyes accept)     jellyfish 14.91 - plateaus that OSCILLATE or
#                       hold; the aging/phase machinery plus the 5 s
#                       cadence refresh bound them
#     broken screens    Caprica bomb p50 12.3 max 24.5, car chase
#     (C0 problem list) p50 16.6 max 23.5, sintel p50 16.8 max 27.6,
#                       police car p90 22.7 max 26.3, From diner
#                       p99 19.0 (the one straddler - it fired the old
#                       px staleness twice as well)
#
# STALE_LM_DB = 15.0 sits ABOVE every visually-accepted plateau
# measured (worst: jellyfish 14.91) and INSIDE every problem clip's
# operating band - the triggers fire where the screen is genuinely
# broken and cannot thrash the accepted equilibria. Slow decay below
# the bar belongs to the cadence path (KF_CADENCE_S_DEFAULT - since W5
# a rolling refresh, see the ROLLING REFRESH block), which the palette
# wave measured FREE at 5 s.
#
#   lm DRIFT (held-palette fit loss on a fresh quantize):
#     palette-stable content maxes 0.00-0.15 dB (10x under the bar);
#     missed-transition spikes read 1.50 (police car), 1.89 (car
#     chase), 3.09 (sintel).
# DRIFT_LM_T = 1.5 / 3.0 (refractory) keeps the old pair's shape in
# the space where it can actually be crossed: silent on every stable
# clip, fires exactly on the non-impulse palette breaks the cut
# trigger misses.
# ---------------------------------------------------------------------
STALE_LM_DB = 15.0         # whole-frame staleness bar, 4x4 local-mean dB
DRIFT_LM_T, DRIFT_LM_T_REFRACT = 1.5, 3.0   # held-palette lm drift bar

# ---------------------------------------------------------------------
# KEYFRAME CADENCE. A forced keyframe on a stale-content clip is cheap
# in bytes and buys real quality; on a busier clip it costs real bytes
# for a smaller quality gain - measured across owner clips. The default
# (5 s) is the measured free point; 0 disables. The cadence engages
# only when no NATURAL keyframe (cut / dissolve / staleness / drift)
# has occurred within the window, and never when the remaining clip
# cannot hold a nominal refresh window (a prophylactic refresh must not
# buy tail-of-clip degradation).
#
# ROLLING REFRESH. A full KEYFRAME SPAN reads on silicon as a paused
# frame in the middle of the clip: a span's paced repaint targets the
# HIDDEN surface, so the visible picture HOLDS for the whole span (2-8
# frame periods) until KFLIP - a real, measured cost even with the
# transport clean (exact rate, zero ring underruns).
#
# The cadence path therefore no longer emits a keyframe at all. It
# schedules forced-clean coverage of the whole surface across N
# consecutive ORDINARY delta frames (wire format untouched - the
# refresh is plain RUN/COPY/SKIP traffic): each roll frame force-cleans
# the next paint-order slice of pending positions to the FRESH
# non-hysteresis quantize under the HELD palette, which removes exactly
# what the cadence keyframe removed short of a palette change:
# accumulated paint drift and hysteresis index stickiness. Palette
# renewal remains the business of the REAL triggers - cut/dissolve/
# staleness/drift still emit true keyframe spans, because a genuinely
# broken screen needs the atomic repaint.
#
# BUDGET HONESTY: the forced slice is substituted into the frame's
# target and boosted to PHASE_FLOOR importance, then priced by the SAME
# per-frame byte/decode-T caps and band scheduler as all other delta
# traffic - no side budget. Positions the caps could not afford CARRY
# OVER to the next frame, so contention lengthens the refresh window;
# it never degrades the rate and never holds a frame.
#
# KF_ROLL_SHARE sizes the per-frame quota CEILING: the slice's
# worst-case literal bytes may claim at most this fraction of the
# frame's own delta byte cap. 0.5 is a stated margin, not a fitted
# value - at least half of every roll frame's byte cap is always left
# to normal motion updates.
#
# The roll is STRICTLY OPPORTUNISTIC: each armed frame is scheduled
# WITHOUT the roll first, and its quota is min(KF_ROLL_SHARE ceiling,
# cap_bytes - motion bytes) - a saturated frame emits the motion-only
# schedule byte for byte and pending positions carry over until slack
# appears, so the roll can only spend bytes the motion schedule did not
# want. Discharge is on "the frame's own paint mask actually touched
# this position", not exact-value equality (an equality check could
# strand a position forever if content moved between scheduling and
# emission, disabling all future refresh for the clip - fixed).
#
# Silicon-swept against real footage: a net win on most clips, though a
# refresh window can cost visible motion coverage on an already-
# saturated frame - both effects are priced into the same per-frame
# cap, not tuned away.
# ---------------------------------------------------------------------
KF_CADENCE_S_DEFAULT = 5.0
KF_ROLL_SHARE = 0.5

# ---------------------------------------------------------------------
# KEYFRAME-SPAN PEAK PACING. Keyframe chunks were once sized by decode-T
# alone, so the byte peak was identical at every budget rung - a
# guaranteed hitch, the SD wire alone approaching a full frame period.
# The fix bounds the PER-FRAME SUPPLY TIME of every span chunk frame
# (decode busy + audio copy + SD wire, the supply gate's own prices) to
# this fraction of the frame period, splitting oversized spans across
# more frames instead of hitching. 0.95 is the stated margin: 5% under
# the 1.00 infeasibility line, on wire terms that are themselves
# conservative. Chosen over scaling spans with the budget (multiplies
# span length on low-budget encodes that never had a wire problem) or a
# bare block-count cap (ignores the decode side); bounding the modeled
# supply time bounds both with one stated number.
# ---------------------------------------------------------------------
KF_SPAN_PEAK_UTIL = 0.95
AGE_GAIN = 0.5             # (2) importance aging: a persistently-wrong, un-
                           #     updated pixel's importance grows by this per
                           #     frame (XDC precedent) so it eventually wins
                           #     budget - no pixel starves forever
STALE_ERR2_FLOOR = 16.0    #     squared error above which a pixel counts as
                           #     "wrong" and accrues age (below it: correct)
PHASE_REFRESH_K = 32       # (3) phase-staggered forced refresh: a rotating
                           #     1/K paint-order slice of the WRONG pixels is
                           #     forced into the mask each frame, so worst-case
                           #     staleness is bounded ~K frames by design
PHASE_FLOOR = 3.0 * THRESHOLDS[-1] ** 2 + 1.0   # just above the coarsest mask

# Region-coherent budget-bound scheduling (SP15 task-2b owner exhibit fix):
# when a frame's deltas exceed budget the encoder spends on whole contiguous
# paint-order BANDS (TILE_BAND rows in mode-0 / columns in mode-1) rather
# than scattered per-pixel/per-region picks, so shortfall reads as soft
# regional lag not hard-edged stale patchwork. Tunable granularity.
TILE_BAND = 4

# ADAPTIVE TILE LADDER. TILE_BAND alone is too coarse for concentrated
# motion: a bound frame buys whole 4-row/4-column bands, so a small
# fast-moving region drags in its whole band and the byte budget buys
# far less picture than it could. A FIXED fine tile is not the fix
# either - it fragments the op stream, decode-T saturates before the
# byte budget does, and the encode strands wire it was allowed to
# spend.
#
# CURRENT RULE, two parts, both required (silicon-approved):
#   (a) THE LADDER WALKS WHOLE LINES. Rungs are TILE_LADDER_QUARTERS
#       quarter-bands, and a quarter band IS one paint-order line on
#       every shape, so the finest rung is one whole row (mode-0) /
#       column (mode-1) and no rung can ever split one - a sub-line
#       rung reads as displacement/tearing on moving edges.
#   (b) THE RUNG MUST BE FREE, AND MUST PAY. A finer rung is
#       admissible only if it spends AT LEAST the coarsest rung's
#       bytes, costs NO MORE than the coarsest rung's modelled SUPPLY
#       (the supply gate's own busy + wire arithmetic, see
#       supply_price()), and leaves NO MORE residual err2 on the
#       surface. Finer tiling is then taken only where it is free in
#       the currency that sets the budget AND actually improves the
#       picture, so the derived budget cannot move and a rung cannot
#       win on granularity alone.
#
# Per budget-bound frame, walk the ladder fine -> coarse and keep the
# finest rung passing both rules. TILE_SPEND_FRAC (0.99) is the spend
# tolerance on rule (b)'s byte side, silicon-verified against a narrow
# band around 1.0. TILE_SUPPLY_SLACK is the tolerance on rule (b)'s
# supply side, DEFAULT 0.0 ("free" means free) - see the SUPPLY-SLACK
# KNOB block below for the opt-in per-clip override.
TILE_SPEND_FRAC = 0.99
TILE_LADDER_QUARTERS = (1, 2, 4)
TILE_SUPPLY_SLACK = 0.0


# ---------------------------------------------------------------------
# THE SUPPLY-SLACK KNOB (--tile-slack) - OPT-IN, DEFAULT OFF
# ---------------------------------------------------------------------
# WHY IT EXISTS. At TILE_SUPPLY_SLACK = 0.0 the ladder engages rarely -
# a near no-op on most footage. Real content can still benefit from
# finer granularity bought with a small amount of supply margin
# (silicon-confirmed real gain on wide pans), but the right value is
# CONTENT-DEPENDENT - a granularity that helps a wide pan can hurt a
# narrower fixture - so the gain ships behind an opt-in per-clip knob
# rather than a global default.
#
# WHAT IT RELAXES, AND WHAT IT CANNOT REACH. The knob moves rule (b)
# ONLY. Rule (a), the whole-line floor, is not a tunable - encode_delta
# re-asserts it on the rungs it is handed, at every knob value (see t19
# in the selftest).
#
# PARAMETERISATION: FRACTIONS OF THE AUTO-BUDGET UTILISATION HEADROOM.
# The raw quantity rule (b) compares is a per-frame RELATIVE supply
# allowance (ceil_ms = coarse_ms * (1 + s)), and a raw s is meaningless
# to an author. What an author can reason about is the margin the
# encoder is holding back on his behalf: the auto-budget search targets
# AUTO_BUDGET_TARGET_UTIL and the gate refuses above STREAM_CEILING_UTIL,
# so there is exactly one pot of utilisation the ladder could spend, and
# the knob is quoted as a FRACTION OF THAT POT. --tile-slack 0.15 means
# "let the ladder spend up to 15% of the margin between the target and
# the refusal line". 0.0 spends none of it (the default); 1.0 spends
# all of it and the knob cannot express more.
#
# THE CAP, AND WHERE IT COMES FROM. frame_supply_ms() IS the supply
# gate's own per-frame busy + wire arithmetic, so the sum of it over the
# clip is precisely the utilisation numerator the gate divides (less the
# invariant audio pad, which no rung moves). A per-frame relative
# allowance s therefore raises the clip's mean utilisation by AT MOST
# s x u, where u is the utilisation the ladder's frames contribute -
# bounded above by the clip's whole u. At the operating point the search
# aims at, u = AUTO_BUDGET_TARGET_UTIL, so the worst case a knob value k
# can land on is
#
#     u_max = AUTO_BUDGET_TARGET_UTIL x (1 + k x HEADROOM)
#
# and setting u_max = STREAM_CEILING_UTIL gives
#
#     HEADROOM = (STREAM_CEILING_UTIL - target) / target = 0.1111...
#
# i.e. k = TILE_SLACK_MAX = 1.0 spends the entire margin the target
# holds back and NOT ONE PART MORE - the reason the knob is expressed
# in headroom units rather than in raw relative supply: the cap is then
# 1.0 by construction and stays correct if the target is ever
# re-derived (or overridden per encode with --budget-target, which
# tile_slack_rel honours).
#
# The bound is loose in three independent directions - only BOUND
# frames reach the ladder at all, only frames where a finer rung both
# wins and actually costs more pay any of it, and with the default
# automatic search the budget is re-derived so the realised utilisation
# comes back to the target anyway (the knob's cost then shows up as
# BYTES, which is what the report line makes visible). What the cap has
# to survive is an explicit --stream-budget, where nothing re-derives
# and the utilisation simply rises - there the existing supply gate is
# the backstop and it is unchanged: over 1.00 it REFUSES, it does not
# emit a file that will not play. The knob can make an encode be
# refused; it cannot make an unplayable file be written.
STREAM_CEILING_UTIL = 1.0        # the gate's own refusal line
TILE_SLACK_DEFAULT = 0.0         # OFF - today's supply-neutral ladder
TILE_SLACK_MAX = 1.0             # the whole auto-budget margin, no more


def tile_slack_headroom(target_util=None):
    """The utilisation margin one unit of --tile-slack buys, as a
    RELATIVE supply allowance: (ceiling - target) / target.

    target_util defaults to AUTO_BUDGET_TARGET_UTIL - the point the
    automatic search aims at and the point stream_supply_check's own
    suggested_budget solves for. An explicit --budget-target moves it,
    and the knob's meaning moves with it: raise the target and there is
    less margin in the pot, so one unit of slack is worth less."""
    tgt = AUTO_BUDGET_TARGET_UTIL if target_util is None else float(target_util)
    if not (0.0 < tgt <= STREAM_CEILING_UTIL):
        raise ValueError(f"budget target must be in (0, {STREAM_CEILING_UTIL}], "
                          f"got {tgt}")
    return (STREAM_CEILING_UTIL - tgt) / tgt


def tile_slack_rel(knob, target_util=None):
    """Resolve a --tile-slack knob value (in HEADROOM units, see the
    block above) to the per-frame RELATIVE supply allowance rule (b)
    charges - the number encode_delta actually compares against.

    knob None means TILE_SLACK_DEFAULT, which is 0.0, which resolves to
    0.0 exactly: the default path is bit-for-bit the supply-neutral
    ladder and no arithmetic happens on it at all. Out-of-range values
    RAISE rather than clamp - a mis-set knob is an author error worth a
    message, and silently clamping 5.0 to 1.0 would hide the fact that
    the request was nonsense."""
    k = TILE_SLACK_DEFAULT if knob is None else float(knob)
    if not (0.0 <= k <= TILE_SLACK_MAX):
        raise ValueError(
            f"tile slack must be in [0.0, {TILE_SLACK_MAX}], got {k} - the "
            f"knob is quoted in fractions of the auto-budget utilisation "
            f"headroom, and {TILE_SLACK_MAX} already spends ALL of the "
            f"margin between the {AUTO_BUDGET_TARGET_UTIL:.2f} target and "
            f"the {STREAM_CEILING_UTIL:.2f} refusal line")
    if k == 0.0:
        return 0.0
    return k * tile_slack_headroom(target_util)

# Dissolve/pan detection (SP15 task-2b owner exhibit fix): a slow crossfade
# or pan is a SUSTAINED elevated change fraction WITHOUT an impulse - the cut
# trigger misses it and incremental visible repair ghosts/seams. Route it
# through the KEYFRAME SPAN (atomic hidden-surface flip) instead. The
# palette-drift component is REQUIRED to distinguish a dissolve (held palette
# losing fit) from whole-frame drift with a stable histogram (Jellyfish) -
# change fraction alone would thrash keyframes on the latter.
DISSOLVE_WINDOW = 4        # frames of sustained elevation to confirm
DISSOLVE_CHG_T = 0.30      # sustained change-fraction floor
DISSOLVE_DRIFT_T = 1.0     # palette-drift floor (the structure-trend gate)
WHOLE_FRAME_FRAC = 0.60    # decoded-error area above which a staleness refresh
                           # is treated as WHOLE-FRAME -> keyframe span, not
                           # incremental in-place repair


def close_gaps(mask, max_gap=2):
    """Fill short (<=max_gap) False runs between True runs - reduces
    op-count fragmentation from isolated single-byte non-changes.
    Ported verbatim from the research prototype."""
    m = mask
    n = m.size
    b = np.flatnonzero(m[1:] != m[:-1]) + 1
    starts = np.concatenate(([0], b))
    ends = np.concatenate((b, [n]))
    vals = m[starts]
    fr = (~vals) & (starts > 0) & (ends < n) & (ends - starts <= max_gap)
    if not fr.any():
        return m
    add = np.zeros(n + 1, dtype=np.int32)
    np.add.at(add, starts[fr], 1)
    np.add.at(add, ends[fr], -1)
    return m | (np.cumsum(add[:-1]) > 0)


def segment(flat_val, mask, fillmin=FILLMIN):
    """Segment a frame (paint order) into classified spans given a
    changed-byte mask. Returns (cls, starts, lens) with cls in
    {0: skip, 1: copy/literal, 2: run/fill}. Adjacent literal spans
    merge into a single COPY op (reduces op-count overhead)."""
    n = flat_val.size
    if not mask.any():
        return (np.array([0]), np.array([0]), np.array([n], dtype=np.int64))
    vm = mask[1:] & (flat_val[1:] != flat_val[:-1])
    mb = mask[1:] != mask[:-1]
    bnd = vm | mb
    starts = np.concatenate(([0], np.flatnonzero(bnd) + 1))
    lens = np.diff(np.concatenate((starts, [n]))).astype(np.int64)
    smask = mask[starts]
    cls = np.where(~smask, 0, np.where(lens >= fillmin, 2, 1))
    is_lit = cls == 1
    new_group = np.ones(len(cls), dtype=bool)
    new_group[1:] = ~(is_lit[1:] & is_lit[:-1])
    gid = np.cumsum(new_group) - 1
    gstarts = starts[new_group]
    glens = np.bincount(gid, weights=lens).astype(np.int64)
    gcls = cls[new_group]
    return gcls, gstarts, glens


def emit_delta_ops(target_flat, gcls, gstarts, glens):
    """Serialize a segmented delta frame into an opcode payload,
    terminated with FEND."""
    parts = []
    for c, s, L in zip(gcls, gstarts, glens):
        c = int(c)
        s = int(s)
        L = int(L)
        if L == 0:
            continue
        if c == 0:
            parts.append(op_skip(L))
        elif c == 1:
            parts.append(op_copy(target_flat[s:s + L].tobytes()))
        elif c == 2:
            parts.append(op_run(L, int(target_flat[s])))
        else:
            raise ValueError(f"bad segment class {c}")
    parts.append(bytes([OP_FEND]))
    return b"".join(parts)


# ---------------------------------------------------------------------
# Optimal gap-merge (encoder-only, decoded-output-identical). Per-frame
# greedy pass over the emitted op sequence that (a) bridges interior
# skips shorter than K* by re-copying the unchanged surface bytes, (b)
# absorbs sub-threshold runs into a contiguous copy, (c) drops the
# trailing skip. K* and the run-absorb threshold derive from
# TMODEL_COEFFS at encode time, so the merge self-retunes whenever the
# coefficients change. Proved byte-identical to the un-merged decode;
# the selftest asserts it by decoding both streams. Empirically the
# greedy pass approaches the DP upper bound measured against it.
# ---------------------------------------------------------------------

# THE SUPPLY EXCHANGE RATE - decode T one wire byte is worth at the gate:
# 1 B = 1 / (SD_WIRE x af) ms and 1 T = R / af / clock ms. An opportunity
# cost, deliberately keyed to no kernel.
def supply_exchange_t_per_byte(width, height):
    """clock_khz / (SD_WIRE_BYTES_PER_MS x silicon_r(width, height, 1.0)):
    21.83 T/B flat and 22.08 T/B gapped at the sitting-5 values."""
    return TMODEL_COEFFS["clock_khz"] / (SD_WIRE_BYTES_PER_MS * silicon_r(width, height, 1.0))


def merge_kstar(lam=None):
    """Interior-skip bridge crossover K* (bytes). Bridging a SKIP that
    sits between two data ops merges SKIP+COPY into a single COPY: it
    saves the skip dispatch AND one copy dispatch, and costs K EXTRA
    WIRE BYTES.

        K* = (t_skip + header_rate + t_op_copy) / lam

    The denominator prices a bridged byte at its OPPORTUNITY COST, the
    supply exchange rate lam, not at a kernel's execution rate: coupling
    the threshold to a kernel would let an unrelated kernel change move a
    merge threshold that has nothing to do with it.

    lam=None means supply_exchange_t_per_byte(320, 256), the flat rate;
    merge_delta_stream passes its frame's shape."""
    tc = TMODEL_COEFFS
    if lam is None:
        lam = supply_exchange_t_per_byte(320, 256)
    skip_disp = tc["t_skip"] + tc["header_rate"]      # SKIP8 op envelope
    copy_disp = tc["t_op_copy"]
    return (skip_disp + copy_disp) / lam


def merge_run_absorb_max():
    """Max RUN length (bytes) worth absorbing into a contiguous COPY.
    Absorbing drops the run's own dispatch but re-prices its body at the
    copy rate instead of the (cheaper) fill rate, so it wins while
    L < D / (copy_rate - fill_cpu_rate).

    Wired into merge_delta_stream's region assembly (review finding, fix):
    this function used to be computed but never consulted, so every run
    touching a copy (no interior skip) got absorbed UNCONDITIONALLY and a
    run longer than this threshold LOST decode-T instead of saving it. A
    run segment longer than this value is now kept as its own standalone
    RUN op regardless of adjacency; only runs at or under it still fold
    into a neighbouring copy region.

    VALUE HELD, NOT RE-DERIVED - RUN is 0.00-0.08% of corpus decode-T,
    so moving this threshold churns encoder output on a class that
    cannot pay for the regression it would need. Known faults, kept as
    a record: (1) it prices neither kernel's per-16-byte pass term; (2) it assumes
    the absorbing copy takes the CPU path - if it is already on the DMA
    path (marginal rate BELOW the fill rate) the denominator goes
    negative and absorption always wins, at any length, which this
    function cannot express; (3) the denominator is a difference of two
    close coefficients, so a small re-bench swings the threshold hard.
    A proper fix is regime-aware (it has to know which kernel the
    absorbing copy will run), not a coefficient swap."""
    tc = TMODEL_COEFFS
    denom = tc["fetch_short"] - tc["fill_cpu"]
    if denom <= 0:
        return float("inf")
    return tc["t_op_run"] / denom


def merge_delta_stream(gcls, gstarts, glens, target_flat, surface_flat,
                        cap_bytes, width=None, height=None, streamed=True,
                        src_offset=None):
    """Gap-merge one delta frame's segment list into a re-expressed opcode
    payload whose DECODE is byte-identical to emit_delta_ops on the same
    segments. Returns (payload_bytes, modeled_bytes, modeled_T).

    Byte-identity mechanism: build a value buffer that holds the current
    SURFACE bytes everywhere and the TARGET bytes on the changed spans.
    Any copy region emitted from that buffer therefore writes surface
    values across bridged skips (== what was already on screen, a no-op
    change) and target values across real changes - so the decoded surface
    is exactly what the un-merged stream produced. The changed-segment list
    itself is unchanged, so encode_clip's _apply_segments still tracks the
    surface correctly.

    cap_bytes bounds the byte inflation a bridge/absorb may add (each
    bridged skip re-sends K literal bytes); a bridge that would push the
    stream past the cap is declined and the skip is kept. The frame is
    priced as stream_cost prices it, on this shape (None: flat) at file
    offset src_offset, and K* reads the shape's supply exchange rate."""
    kstar = merge_kstar(None if width is None else supply_exchange_t_per_byte(width, height))

    valbuf = np.array(surface_flat, dtype=np.uint8, copy=True)
    segs = []
    for c, s, L in zip(gcls, gstarts, glens):
        c, s, L = int(c), int(s), int(L)
        if L <= 0:
            continue
        segs.append((c, s, L))
        if c != 0:
            valbuf[s:s + L] = target_flat[s:s + L]
    # (c) drop the trailing skip(s) - pure loss, cursor need not reach the
    # frame end. After this the last segment is always a change, so every
    # remaining skip is interior (has a change before and after it).
    while segs and segs[-1][0] == 0:
        segs.pop()

    # Group segments into copy-through REGIONS separated by KEPT skips. A
    # region accumulates contiguous data segments plus any BRIDGED interior
    # skips (skip L < K*, budget permitting); the whole region emits as one
    # COPY from valbuf (surface bytes on bridged skips, target bytes on the
    # changes) EXCEPT a region that is exactly one lone RUN segment - that
    # stays a RUN (fill is cheaper than copy for an un-bridged run). A copy
    # directly touching a run (no skip between) folds it in (run-absorb) -
    # but ONLY while the run is <= merge_run_absorb_max() bytes (review
    # finding, fix): past that length, absorbing re-prices the run's body
    # at the copy rate instead of the cheaper fill rate and LOSES decode-T,
    # so a longer run is emitted as its own standalone RUN op instead,
    # breaking the region on both sides of it.
    ops = []            # primitive ops: ('skip', L) | ('run', L, col) | ('copy', a, b)
    est_bytes = 1       # FEND byte - soft running estimate for the cap guard
    region = None       # [start, end, members] ; members = list of (cls, L)/('bridge', L)
    absorb_max = merge_run_absorb_max()

    def flush():
        nonlocal region
        if region is None:
            return
        rs, re_, members = region
        if len(members) == 1 and members[0][0] == 2:
            ops.append(("run", re_ - rs, int(target_flat[rs])))
        else:
            ops.append(("copy", rs, re_))
        region = None

    for c, s, L in segs:
        if c == 0:                      # skip (interior by construction)
            if (region is not None and L < kstar
                    and est_bytes + L <= cap_bytes):
                # bridge: the skip's surface bytes join the region as
                # copy-through; the region will emit as one COPY.
                region[1] = s + L
                region[2].append(("bridge", L))
                est_bytes += L
                continue
            flush()
            ops.append(("skip", L))
            est_bytes += 2 * max(1, math.ceil(L / 65535))
        elif c == 2 and L > absorb_max:
            # Long run: flush whatever region was accumulating (unaffected
            # by this run) and emit the run as its OWN standalone RUN op,
            # regardless of adjacency to neighbouring data segments - the
            # next data segment starts a fresh region rather than folding
            # this run in.
            flush()
            ops.append(("run", L, int(target_flat[s])))
            est_bytes += L
        elif c in (1, 2):               # data (copy or short run <= absorb_max)
            if region is None:
                region = [s, s + L, [(c, L)]]
            else:
                region[1] = s + L
                region[2].append((c, L))
            est_bytes += L
        else:
            raise ValueError(f"bad segment class {c}")
    flush()

    parts = []
    wire_ops = []
    for op in ops:
        if op[0] == "skip":
            parts.append(op_skip(op[1]))
            _segment_ops(0, op[1], wire_ops)
        elif op[0] == "run":
            parts.append(op_run(op[1], op[2]))
            _segment_ops(2, op[1], wire_ops)
        else:
            data = valbuf[op[1]:op[2]].tobytes()
            parts.append(op_copy(data))
            _segment_ops(1, len(data), wire_ops)
    parts.append(bytes([OP_FEND]))
    wire_ops.append((OP_FEND, 0))
    b_total, t_total, _state = frame_price(wire_ops, "delta", width, height, streamed=streamed,
                                           src_offset=src_offset)
    return b"".join(parts), b_total, t_total


def default_tile_px(n, width=None, height=None, column_major=False):
    """Single source of truth for the region-tile size (bytes) used by
    encode_delta's budget-bound tile schedule when the caller doesn't pass
    tile_px explicitly (review finding, fix: encode_delta's own inline
    default and encode_clip's inline TILE_BAND expression used to be two
    independently-hardcoded formulas that could silently diverge; both now
    go through this one function).

    Shape-aware form (width/height/column_major given, as encode_clip
    always supplies): TILE_BAND rows (mode-0) or columns (mode-1) worth of
    paint-order bytes - a contiguous band in display terms.

    Shape-agnostic fallback (width omitted - direct/standalone callers,
    e.g. tests and tooling, that don't know the frame's geometry): a size
    heuristic scaled to the flat length."""
    if width is not None:
        return TILE_BAND * (height if column_major else width)
    return max(256, n // 48)


def tile_ladder_for(coarsest):
    """The adaptive tile ladder to walk for a clip whose COARSEST rung is
    `coarsest` bytes (i.e. default_tile_px for that shape - today's fixed
    scheduler, which the ladder must never spend less wire than).

    The rungs are TILE_LADDER_QUARTERS QUARTER-BANDS, fine -> coarse, and a
    quarter band is exactly one paint-order LINE on every shape, because
    default_tile_px is TILE_BAND (= 4) lines: 001-full 320x256 and
    002-classic 256x192 both give a band of 1024 and a ladder of
    (256, 512, 1024) - one, two and four lines; 003-16:9 320x192 gives
    (192, 384, 768) and 004-scope 320x144 gives (144, 288, 576). So the
    finest rung is one whole row (mode-0) / column (mode-1) on every shape,
    the coarsest is always today's fixed scheduler, and NO rung can ever
    split a line (a sub-line rung is what owner silicon read as
    displacement and tearing, and it also inflates decode-T out of the
    byte supply)."""
    coarsest = int(coarsest)
    line = max(1, coarsest // TILE_BAND)
    lad = tuple(sorted({min(q * line, coarsest)
                        for q in TILE_LADDER_QUARTERS} | {coarsest}))
    # The whole-line floor is a property of THIS function and of nothing
    # else - no argument, and in particular no --tile-slack value, is an
    # input to it. Asserted rather than merely arranged, so a future edit
    # to TILE_LADDER_QUARTERS cannot re-introduce a sub-line rung quietly.
    assert all(g >= line and g % line == 0 for g in lad), \
        f"tile ladder {lad} splits a paint-order line ({line} B)"
    return lad


def supply_price(width, height):
    """(ms per modelled decode T, ms per SD byte) for this surface - the
    SAME two prices stream_supply_check charges, factored out so the tile
    ladder's admissibility test and the supply gate cannot drift apart.

    A ladder rung that raises a frame's supply cost raises the clip's
    measured utilization, and the auto-budget search pays for that with
    BUDGET - i.e. with wire bytes. Charging the rung the gate's own prices
    is what makes "the ladder must not cost byte supply" an invariant of
    the rule rather than an observation about one fixture."""
    af = TMODEL_COEFFS["audio_factor"]
    # density unknown at ladder-planning time -> silicon_r fails safe to
    # the sparse-end (largest) R: a finer rung must justify itself at
    # the dearest measured decode price (W4 density re-key)
    return (silicon_r(width, height) / af / TMODEL_COEFFS["clock_khz"],
            1.0 / (SD_WIRE_BYTES_PER_MS * af))


def frame_supply_ms(nbytes, t, price):
    """A frame's modelled supply cost in ms at `price` (supply_price()):
    decode busy time plus the SD time for its 512-padded payload. The
    invariant audio pad is the same on every rung and is left out - only
    DIFFERENCES between rungs are ever compared."""
    return t * price[0] + (((int(nbytes) + 511) // 512) * 512) * price[1]


def _fit_candidate(gcls, gstarts, glens, target_flat, surface_flat,
                   cap_bytes, cap_t, merge_gaps, width=None, height=None,
                   streamed=True, src_offset=None):
    """Cost a changed-segment list. Returns (bytes, T, payload, suffix) for
    the cheapest variant that fits BOTH caps (gap-merged preferred - it kills
    the dominant per-op dispatch), or None if neither variant fits. The
    un-merged stream is priced only when the merged one does not fit."""
    if merge_gaps and surface_flat is not None:
        payload_m, b_m, t_m = merge_delta_stream(
            gcls, gstarts, glens, target_flat, surface_flat, cap_bytes,
            width, height, streamed, src_offset)
        if b_m <= cap_bytes and (cap_t is None or t_m <= cap_t):
            return b_m, t_m, payload_m, "+merge"
    b_un, t_un = stream_cost(gcls, glens, width, height, streamed, src_offset)
    b_un += 1  # FEND byte
    if b_un <= cap_bytes and (cap_t is None or t_un <= cap_t):
        return b_un, t_un, emit_delta_ops(target_flat, gcls, gstarts, glens), ""
    return None


def encode_delta(target_flat, err2_flat, cap_bytes, cap_t,
                 surface_flat=None, merge_gaps=True, tile_px=None,
                 tile_ladder=None, supply_px=None, supply_slack=None,
                 width=None, height=None, streamed=True, src_offset=None):
    """Region-coherent budget-bound delta encoder. Returns
    (gcls, gstarts, glens, bytes, T, mode, binding, payload).

    FAST PATH: the full changed mask (finest de-noise - drop only sub-noise
    pixels) is tried whole; if it fits both caps the frame keeps ALL its real
    changes, gap-merged (mode 'full[+merge]'). This is the common quiet/mild
    case at silicon prices.

    BUDGET-BOUND PATH (region-coherent, SP15 task-2b owner exhibit fix):
    when the full frame does not fit, the budget is spent on CONTIGUOUS TILES
    (paint-order bands) chosen by aggregate importance - a kept tile is
    updated IN FULL, a deferred tile is left intact. Shortfall then reads as
    coherent regional LAG (soft, motion-masked) instead of the scattered
    per-pixel PATCHWORK that error-blind threshold coarsening / per-region
    truncation produced (hard-edged stale islands on motion bursts). The
    caller's importance AGING keeps deferred tiles from starving: their err2
    grows each frame until a later tile schedule admits them. An all-skip
    frame always fits, so the dual-budget guarantee holds by construction.
    mode 'region:<kept>/<total>[+merge]'.

    ADAPTIVE TILE LADDER (tile_ladder given, as encode_clip always supplies -
    see tile_ladder_for() and the ADAPTIVE TILE LADDER block): the tile GRANULARITY
    is chosen per bound frame instead of being fixed. Every rung is scheduled
    in full and the FINEST ADMISSIBLE rung wins; mode gains an '@<rung>'
    suffix naming the granularity that was used. A rung is admissible when it
    passes BOTH preservation tests:

      WIRE   its bytes are >= the COARSEST rung's (never less wire than the
             fixed band scheduler it refines) AND >= TILE_SPEND_FRAC of the
             best rung's, so a finer rung can never strand budget the frame
             was allowed to spend (the decode-T inversion).
      SUPPLY its modelled supply cost - the gate's own busy + wire prices,
             frame_supply_ms() at `supply_px` - is within `supply_slack`
             (default TILE_SUPPLY_SLACK = 0.0) of the COARSEST rung's, so by
             default a finer rung can never cost the clip utilization, which
             is what the auto-budget search pays for in BYTES. Requires
             supply_px; passing tile_ladder without it is a programming error
             and raises, because a silently-unpriced ladder is exactly the
             defect owner silicon caught on 2026-07-30. supply_slack is the
             OPT-IN --tile-slack knob, already resolved from headroom units
             to a relative allowance by tile_slack_rel(); it relaxes THIS
             test and nothing else - see THE SUPPLY-SLACK KNOB block.

      PICTURE the err2 it LEAVES on the surface is no higher than the
             coarsest rung's. Wire and supply preservation say a rung costs
             nothing; neither says it BUYS anything, and a rung that spends
             the same wire on a worse-chosen set of tiles is a pure loss that
             then propagates through the surface into later frames.

    The three together are the owner's own acceptance test made a per-frame
    invariant: NEVER FEWER BYTES, NEVER MORE SUPPLY, NEVER A WORSE PICTURE
    THAN TODAY. Nothing in the rule needs tuning to hold it.

    The returned (gcls, gstarts, glens) is always the CHANGED-segment list
    (un-merged) the caller walks to track the surface; payload is the chosen
    (possibly merged) stream. width/height/streamed/src_offset: the surface,
    delivery and payload file offset every candidate is priced at (width
    None: a flat surface; src_offset None: the dearest phase)."""
    n = int(err2_flat.size)
    denoise = 3.0 * THRESHOLDS[0] * THRESHOLDS[0]
    mask_full = close_gaps(err2_flat > denoise)
    gcls, gstarts, glens = segment(target_flat, mask_full)
    res = _fit_candidate(gcls, gstarts, glens, target_flat, surface_flat,
                         cap_bytes, cap_t, merge_gaps, width, height, streamed,
                         src_offset)
    if res is not None:
        b, t, payload, sfx = res
        return gcls, gstarts, glens, b, t, "full" + sfx, "none", payload

    # ---- region-coherent tile schedule ----
    # Keep the largest importance-ordered PREFIX of whole bands that fits both
    # caps under the EXACT gap-merged cost. Cost is monotone in the prefix
    # length (adding a band only adds changes), so a binary search finds the
    # cut in ~log2(ntiles) exact merges - fast AND budget-accurate (a plain
    # per-tile greedy re-merges the whole growing mask every step; a
    # conservative estimate badly under-fills because the merge frees far more
    # T than it can predict).
    if tile_px is None:
        tile_px = default_tile_px(n)
    if tile_ladder:
        # ---- adaptive tile ladder ----
        # Schedule the frame at every rung, then keep the finest rung that
        # preserves the wire spend, the supply cost AND the picture (see
        # the docstring and the ADAPTIVE TILE LADDER block). Cost: one
        # full schedule per rung on BOUND frames only (the fast path
        # above already returned for everything else).
        if supply_px is None:
            raise ValueError(
                "encode_delta: tile_ladder needs supply_px - an unpriced "
                "ladder can trade decode-T for granularity and the "
                "auto-budget search silently pays for it in wire bytes "
                "(the pal9j regression); pass supply_price(width, height)")
        # RULE (a), RE-ASSERTED HERE, AND DELIBERATELY NOT A FUNCTION OF
        # supply_slack. The coarsest rung is the shape's TILE_BAND band, so
        # one paint-order line is band // TILE_BAND and every rung must be a
        # whole number of them. This is checked on the rungs encode_delta is
        # actually handed rather than trusted from tile_ladder_for(), because
        # the whole-line floor is the invariant the OPT-IN knob below must
        # never be able to reach past: sub-line rungs are what owner silicon
        # read as displacement and tearing, and no setting of any knob may
        # produce one.
        line_px = max(1, int(tile_ladder[-1]) // TILE_BAND)
        if any(int(g) < line_px or int(g) % line_px for g in tile_ladder):
            raise ValueError(
                f"encode_delta: every ladder rung must be a WHOLE number of "
                f"paint-order lines ({line_px} B each on this shape), got "
                f"{tuple(tile_ladder)} - a sub-line rung splits a row/column "
                f"into independently-aged fragments (displacement and tearing "
                f"on owner silicon, 2026-07-30) and no --tile-slack value may "
                f"produce one")
        slack = TILE_SUPPLY_SLACK if supply_slack is None else float(supply_slack)
        cands = [(rung, encode_delta(target_flat, err2_flat, cap_bytes, cap_t,
                                     surface_flat=surface_flat,
                                     merge_gaps=merge_gaps, tile_px=rung,
                                     width=width, height=height, streamed=streamed,
                                     src_offset=src_offset))
                 for rung in tile_ladder]
        best_b = max(r[3] for _, r in cands)
        coarse_b = cands[-1][1][3]
        coarse_ms = frame_supply_ms(coarse_b, cands[-1][1][4], supply_px)
        ceil_ms = coarse_ms * (1.0 + slack)
        # NEVER FEWER BYTES THAN TODAY - the coarsest rung IS today's fixed
        # band scheduler - and never strand wire against the best rung either.
        floor_b = max(coarse_b, TILE_SPEND_FRAC * best_b)

        def _residual(r):
            """err2 this candidate LEAVES on the surface."""
            m = _mask_from_segments(r[0], r[1], r[2], n)
            return float(err2_flat[~m].sum())

        # ... AND NEVER A WORSE PICTURE. Wire and supply preservation say the
        # rung costs nothing; they do not say it BUYS anything, and a rung
        # that spends the same wire on a worse-chosen set of tiles is a pure
        # loss whose damage then propagates (the next frame inherits the
        # surface). Requiring the residual to fall too makes every rung the
        # ladder takes a strict Pareto improvement on today's schedule -
        # more picture, no more supply, no less wire.
        coarse_res = _residual(cands[-1][1])
        for rung, r in cands:            # tile_ladder is fine -> coarse
            if r[3] >= floor_b and \
                    frame_supply_ms(r[3], r[4], supply_px) <= ceil_ms and \
                    _residual(r) <= coarse_res:
                gc, gs, gl, b, t, mode, binding, payload = r
                return (gc, gs, gl, b, t, f"{mode}@{rung}", binding, payload)
        # Unreachable in practice - the coarsest rung passes all three tests
        # by construction (it IS the wire, supply and picture reference) -
        # but the ladder must never fall out
        # without an answer, and the answer is the fixed band scheduler it
        # is allowed to refine and never to undercut.
        rung, r = cands[-1]
        gc, gs, gl, b, t, mode, binding, payload = r
        return (gc, gs, gl, b, t, f"{mode}@{rung}", binding, payload)
    ntiles = (n + tile_px - 1) // tile_px
    # Band importance is sqrt(err2) - the pal9i weight, RESTORED 2026-07-30.
    # The pal9j wave switched it to raw err2 on the argument that sqrt
    # flattens the ranking towards area. Isolated afterwards (the ladder
    # collapsed to its band rung so ONLY the weight varied, three streamed
    # fixtures pinned at their pal9i budgets), raw err2 measured:
    #   007  resid 18.59 -> 17.75%, +0.16 dB px, +0.19 dB 4x4, util 0.892 ->
    #        0.894 - a real gain.
    #   009  resid 30.96 -> 28.28%, +0.28 dB px, +0.70 dB 4x4, but line CV
    #        1.345 -> 1.418 and util 0.895 -> 0.906.
    #   008  resid 52.87 -> 52.80% (nothing), line CV 0.853 -> 0.867, and
    #        util 0.899 -> 0.902 - which is OVER the auto-budget target, so
    #        008's derived budget falls 0.44 -> 0.43 and it loses 2.3% of its
    #        wire for no quality at all.
    # 008 is the silicon-validated control and it sits one THOUSANDTH of
    # utilization under the target, so a weight that reorders bands into more
    # decode-T is a budget cut on that fixture however well it reads
    # elsewhere - the same currency error as the ladder's, in a different
    # place. Re-propose it only with evidence that it does not raise
    # utilization.
    w_e = np.where(mask_full, np.sqrt(err2_flat), 0.0)
    pad = ntiles * tile_px - n
    band_imp = (np.concatenate([w_e, np.zeros(pad, dtype=w_e.dtype)])
                if pad else w_e).reshape(ntiles, tile_px).sum(axis=1)
    order = [int(ti) for ti in np.argsort(-band_imp) if band_imp[ti] > 0.0]

    # Rank per pixel, so _prefix_fit's selection mask is one vectorised
    # compare instead of a Python loop over the kept bands (the ladder runs
    # the binary search once per rung, so this inner cost now multiplies).
    _rank = np.full(ntiles, len(order), dtype=np.int32)
    for _p, _ti in enumerate(order):
        _rank[_ti] = _p
    _rank_px = np.repeat(_rank, tile_px)[:n]

    def _prefix_fit(k):
        """Exact (b, t, payload, sfx) for the top-k importance bands, or None."""
        selmask = mask_full & (_rank_px < k)
        gc, gs, gl = segment(target_flat, selmask)
        r = _fit_candidate(gc, gs, gl, target_flat, surface_flat,
                           cap_bytes, cap_t, merge_gaps, width, height, streamed,
                           src_offset)
        if r is None:
            return None
        return (gc, gs, gl) + r

    lo, hi = 0, len(order)
    best_k, best = 0, _prefix_fit(0)     # k=0 (all-skip) always fits
    while lo <= hi:
        mid = (lo + hi) // 2
        res = _prefix_fit(mid)
        if res is not None:
            best_k, best = mid, res
            lo = mid + 1
        else:
            hi = mid - 1
    gc, gs, gl, b, t, payload, sfx = best
    return (gc, gs, gl, b, t,
            f"region:{best_k}/{ntiles}{sfx}", "budget", payload)


# ---------------------------------------------------------------------
# Paint-order flatten/unflatten (mode-1 column-major, mode-0 row-major)
# ---------------------------------------------------------------------

def flatten_frame(idx_hw, column_major):
    """idx_hw: (H,W) uint8 index frame -> 1D paint-order array."""
    if column_major:
        return np.ascontiguousarray(idx_hw.T).ravel()
    return idx_hw.ravel()


def unflatten_frame(flat, height, width, column_major):
    """Inverse of flatten_frame. Accepts either a 1D index array (raw,)
    or an already palette-applied RGB array (raw,3) - the trailing
    channel axis, if present, rides along unchanged."""
    if flat.ndim == 1:
        if column_major:
            return flat.reshape(width, height).T
        return flat.reshape(height, width)
    c = flat.shape[-1]
    if column_major:
        return flat.reshape(width, height, c).transpose(1, 0, 2)
    return flat.reshape(height, width, c)


# ---------------------------------------------------------------------
# Palette helpers (Pillow ADAPTIVE quantize, NR $44 packing)
# ---------------------------------------------------------------------

def adaptive_palette(rgb, colors=256):
    """Pillow ADAPTIVE palette of an (H,W,3) or (rows,W,3) frame stack.
    Returns (colors,3) uint8."""
    im = Image.fromarray(rgb).convert("P", palette=Image.Palette.ADAPTIVE,
                                       colors=colors, dither=Image.Dither.NONE)
    pal = list(im.getpalette() or [])
    pal += [0] * (colors * 3 - len(pal))
    return np.array(pal[:colors * 3], dtype=np.uint8).reshape(colors, 3)


# ---------------------------------------------------------------------
# Hardware display lattice (palette-collapse fix).
#
# ROOT CAUSE this block exists for: the NR $44 palette is 9-bit RGB333
# (512 displayable colours). The encoder used to generate/assign
# palettes in 24-bit space and only truncate at build_palette_block
# time - AND synthesized the 9th blue bit with the hardware's 8-bit
# auto-expand OR rule (4 effective blue levels: 0/109/182/255). On real
# footage the 256 ADAPTIVE entries collapsed onto a few dozen distinct
# displayed colours, while every quality number (BuildReport PSNR,
# panels, drift triggers) was computed against the UN-truncated 8-bit
# palette, reporting quality badly optimistic against what the
# hardware actually showed.
#
# Fix, encoder-side only (wire format untouched - byte1 bit0 was
# always spec'd as the 9th blue bit and the player forwards the whole
# 512-byte block to NR $44):
#   1. palettes are generated IN lattice space (display_palette):
#      median-cut, snap to lattice, dedupe, refill freed entries with
#      the most-frequent unused lattice colours of the dithered scene
#      composite - all 256 entries are distinct displayable colours,
#      stored in decoder-expanded 8-bit form so the encoder's internal
#      decode is byte-identical to the wire decode (PSNR is wire-true);
#   2. build_palette_block writes the TRUE 9th blue bit (b>>5 & 1),
#      doubling blue resolution (exact round-trip for lattice values);
#   3. quantization targets are ordered-dithered (32x32 blue-noise
#      threshold tile, amplitude a settable fraction of one lattice
#      bin - see BLUENOISE32/DITHER_AMP_DEFAULT below): position-
#      deterministic, so temporally STABLE (no frame-to-frame dither
#      churn feeding the delta coder), recovering the gradient depth
#      the 512-colour gamut cannot carry flat (foggy/skin gradients: a
#      frame often CONTAINS only ~36 distinct lattice colours
#      undithered).
# ---------------------------------------------------------------------

# 3-bit -> 8-bit expansion, the reference decoder's own rule
# (nxv2dec._decode_palette_block): value v -> (v<<5)|(v<<2)|(v>>1).
LATTICE_EXP3 = np.array([(v << 5) | (v << 2) | (v >> 1) for v in range(8)],
                        dtype=np.uint8)

# Lattice bin spacing (255/7): the 8 reconstruction levels 0/36/73/109/
# 146/182/219/255 are not quite evenly spaced (36/37 alternating), so
# this is the mean/nominal bin width used for the dither amplitude below.
LATTICE_BIN = 255.0 / 7.0   # 36.42857...


def _nearest_lattice_lut():
    """256-entry LUT, uint8 -> nearest LATTICE_EXP3 level (decoder-
    expanded). Review MAJOR 1 fix (2026-07-27): the old snap was a
    truncating >>5 (floor to the level BELOW x), a worst-case error of
    one full bin (~36/255) with a systematic downward bias. Nearest-
    level rounding halves the worst case to <=18/255 (half a bin) and
    is bias-free (ties split evenly, not always down)."""
    levels = LATTICE_EXP3.astype(np.int32)
    x = np.arange(256, dtype=np.int32)[:, None]
    d = np.abs(x - levels[None, :])
    idx = np.argmin(d, axis=1)
    return LATTICE_EXP3[idx]


LATTICE_NEAREST = _nearest_lattice_lut()

# Transparency-collision exclusion. The player keeps Layer 2
# transparency ACTIVE during video with the global transparency colour
# NR $14 (L2_TRANSP_COLOUR, src/nextdaad.inc). Hardware transparency is
# a colour compare on the palette entry's FIRST byte only (RRRGGGBB) -
# the 9th blue bit is not compared - so any palette entry whose byte0
# packs to that reserved value renders as transparent holes over the
# blanked layer below (black punch-through in bright regions, seen on
# real hardware). Re-derive this block's excluded pair whenever
# L2_TRANSP_COLOUR moves.
#
# CURRENT STATE: transparent colour $E3 has two 9th-bit-blue variants
# that pack to it - (255,0,219) and (255,0,255) (R=111, G=000, Bhi=11;
# verify by packing (r & 0xE0) | ((g >> 3) & 0x1C) | (b >> 6) == $E3) -
# and both are excluded from the representable lattice and remapped.
#
# REMAP TARGETS differ by axis because (255,0,255) is already at the
# top of the blue axis with no upward neighbour: (255,0,219) moves one
# lattice step down the blue axis to (255,0,182); (255,0,255) moves on
# the GREEN axis instead, to (255,36,255) - the only axis with headroom
# - rather than collapsing both source colours onto the same output.
#
# The resident location-graphics path dodges this separately
# (src/overlay2.asm writes L2_TRANSP_DODGE = $E7); the video player has
# no such dodge, so build_palette_block (below) applies a matching +4
# byte0 nudge as a final safety net on emission. THIS exclusion is the
# earlier, upstream defence: it makes the two points not representable
# at the lattice level at all, so every quantization target and quality
# metric measures what is actually displayed - build_palette_block's
# safety net alone would let the encoder pick, and score, a colour it
# never actually emits.
#
# TEST GOTCHA: the lattice remap and build_palette_block's +4 nudge can
# produce the SAME output byte for an entry whose true blue bit is set,
# so emitted wire bytes cannot prove which mechanism handled a colour -
# the net scrubs $E3 from the wire unconditionally, so an assertion on
# emitted wire bytes passes even with TRANSP_REMAP emptied. Assert at
# the PRE-DODGE RGB layer (what the encoder chose) instead.
TRANSP_COLLISION = ((255, 0, 219), (255, 0, 255))
TRANSP_REMAP = {(255, 0, 219): (255, 0, 182),
                (255, 0, 255): (255, 36, 255)}


def snap_to_lattice(rgb):
    """Snap uint8 RGB (any shape, last axis 3) to the 9-bit display
    lattice, returning decoder-expanded 8-bit values (the colours the
    hardware will actually show). NEAREST-level snap (LATTICE_NEAREST),
    not truncation - see _nearest_lattice_lut. The two NR $14 = $E3
    transparency-collision points are excluded from the representable
    lattice and remapped (TRANSP_REMAP) - see the header comment above
    TRANSP_COLLISION for why the two targets take different axes."""
    out = np.empty_like(rgb)
    out[..., 0] = LATTICE_NEAREST[rgb[..., 0]]
    out[..., 1] = LATTICE_NEAREST[rgb[..., 1]]
    out[..., 2] = LATTICE_NEAREST[rgb[..., 2]]
    for src, dst in TRANSP_REMAP.items():
        hit = ((out[..., 0] == src[0]) & (out[..., 1] == src[1])
               & (out[..., 2] == src[2]))
        out[hit] = np.array(dst, dtype=out.dtype)
    return out


# Ordered-dither threshold tile: 32x32 BLUE-NOISE rank matrix
# (replaces the original 8x8 Bayer matrix, owner-approved 2026-07-28:
# Bayer's regular crosshatch was visibly objectionable on smooth
# content - Big Buck Bunny/jellyfish - on real hardware; blue noise
# carries the same mean offset with no low-frequency structure).
#
# PROVENANCE: generated OFFLINE by the void-and-cluster algorithm
# (Ulichney 1993) with a toroidally-wrapped Gaussian energy filter,
# sigma 1.5, on a 32x32 tile; numpy default_rng seed 20260728;
# generated 2026-07-28 by a scratchpad script (gen_bluenoise.py - the
# generator is NOT shipped; this literal table is the single source of
# truth). The table is a permutation of 0..1023 (every rank exactly
# once - tests/nxv2_selftest.py asserts it); spectral check of the
# half-threshold slice: low/high frequency energy ratio 0.021 (no
# low-frequency clumping). NO RUNTIME RANDOMNESS: the dither stays a
# pure position-deterministic function of (y mod 32, x mod 32) and the
# amplitude - identical source pixels dither identically every frame,
# a hard format requirement (zero delta churn on quiet content).
BLUENOISE32 = np.array([
     635,  488,  267,  695,   19,  746,  602,  447,  715,  922,  197,  827,   45,  675,  131,  339,  634,  171,  399,  537,  742,  920,  786,  205,  355,  730,  921,  271,   37,  908,  734,   67,
     800,  137,  844,  994,  326,  899,  145, 1005,   51,  517,  632,  283,  574,  937,  436,  767,  907,  277, 1015,  673,   86,  299,  629,  477,  880,  132,  416,  507,  665,  368,  456,  216,
     970,  378,  603,  187,  458,  539,  243,  648,  311,  761,  373,  989,  160,  796,  234,   92,  563,  472,   41,  820,  431,  168,  985,   58,  577,  688,  233, 1000,  166,  873,  770,  566,
     260,  514,   80,  669,  781,   98,  864,  409,  823,  134,  872,   11,  408,  528,  324,  982,  712,  209,  601,  334,  905,  541,  719,  398,  285,  837,   22,  784,  551,  104,  313,   12,
     855,  721,  895,  349,  946,  278,  708,   34,  576,  229,  473,  622,  737,  892,  660,   25,  383,  798,  962,  122,  661,  235,  860,  143,  955,  469,  637,  341,  438,  709,  956,  652,
     164,  448,  223,   27,  429,  555,  977,  482,  912,  677,  958,  303,  108,  199,  459,  841,  154,  508,  288,  754,  484,    2,  347,  614,  758,   81,  931,  254,  897,  210,  494,  365,
     105,  984,  597,  808,  656,  113,  208,  335,  146,  388,   63,  769,  567, 1020,  268,  591,  934,  674,   46,  885,  377,  973,  797,  509,  207,  369,  568,  135,  814,   40,  612,  828,
     760,  530,  298,  926,  376,  753,  843,  611,  722,  865,  244,  497,  819,  402,   59,  743,  351,  228,  427,  570,  196,  647,  273,   96, 1019,  697,  446,  750,  641,  412, 1008,  284,
     396,  679,   64,  162,  498,  261, 1013,   83,  433,  553,  971,  356,  136,  685,  863,  524,  115,  816, 1007,  733,  121,  840,  439,  582,  869,  290,   52,  961,  328,  167,  560,   78,
     201,  963,  444,  884,  705,    7,  534,  310,  807,  190,   21,  633,  929,  218,  315,  975,  455,  608,   66,  314,  520,  952,   26,  773,  161,  500,  806,  236,  531,  915,  731,  881,
     624,  812,  251,  583,  353,  943,  649,  144,  898,  682,  282,  762,  478,  588,   38,  662,  192,  275,  701,  903,  400,  237,  680,  323,  414,  900,  604,  129,  692,    5,  466,  346,
     515,   29,  716,  123,  852,  220,  419,  757,  348,  483, 1003,  395,   88,  891,  795,  410,  933,  845,  496,  159,  803,  592,  114,  992,  723,   42,  371,  979,  428,  259,  804,  138,
     308, 1022,  386,  489,  778,   87,  573,  964,   39,  594,  120,  861,  239,  340,  532,  127,  741,   20,  370,  643,   54,  932,  453,  533,  194,  645,  280,  756,  847,  593,  954,  671,
     879,  578,  186,  928,  320,  670,  468,  265,  830,  206,  644,  510,  681,  988,  184,  631,  309,  569,  996,  249,  745,  337,  854,  266,  793,  927,  559,   77,  176,  385,   47,  227,
     763,   70,  818,  623,   36, 1002,  148,  726,  390,  925,  301,  787,   14,  403,  752,  949,  463,  102,  874,  430,  543,  163,  693,   10,  422,  142,  475,  342,  997,  513,  725,  450,
     367,  526,  270,  432,  747,  221,  878,  505,   65,  702,  440,  169,  848,  587,   72,  272,  825,  700,  204,  775,   93,  959,  389,  579, 1012,  713,  889,  606,  691,  256,  935,  153,
     651,  993,   95,  916,  547,  380,  609,  312,  976,  556,  103,  957,  487,  217,  890,  523,  155,  391,  610,  319,  887,  626,  222,  832,   82,  305,  215,   30,  824,  109,  580,  839,
     304,  213,  720,  332,  124,  829,    0,  764,  181,  822,  252,  627,  316,  727,  366,  654,  930,    3, 1018,  519,   60,  460,  736,  352,  525,  666,  789,  437,  322,  902,  405,    9,
     950,  557,  859,  464,  696,  953,  262,  653,  471,  359,  689,  856,   28, 1006,  110,  777,  295,  457,  706,  250,  811,  173,  978,  107,  871,  150,  945,  538,  646,  180,  503,  782,
     442,  156,   68,  615,  198,  415,  529,  911,  106,  995,   69,  516,  413,  607,  479,  202,  562,  851,  157,  919,  379,  659,  274,  600,  476,  382,  248,   44,  740, 1017,  258,  699,
     358,  906,  774,  296,  987,   50,  776,  165,  397,  561,  771,  191,  913,  257,  813,  942,   97,  407,  616,   43,  765,  540,  909,   18,  759,  986,  620,  882,  362,  133,  599,   49,
     522,  238,  664,  501,  834,  585,  333,  875,  711,  279,  888,  330,  663,   84,  375,  638,  732,  287,  966,  495,  321,  119,  421,  672,  318,  189,  493,   85,  801,  435,  936,  833,
     724, 1004,   15,  384,  140,  245,  650,  474,   16,  625,  125,  490,  738,  981,  178,  499,   23,  794,  219,  684,  831,  983,  231,  790,  101,  850,  717,  281,  550,  678,  297,  193,
     572,  126,  462,  886,  735,  938,   89, 1014,  226,  805,  968,  418,   33,  558,  849,  317, 1011,  565,  451,   73,  175,  595,  502,  894,  449,  584,  374,  998,  147,  893,   79,  424,
     338,  817,  630,  289,  552,  345,  426,  749,  518,  372,  589,  188,  783,  263,  443,  676,  130,  867,  302,  940,  401,  739,   35,  344,  170,  948,    8,  640,  230,  491,  772,  960,
     690,  174,  972,   55,  183,  821,  668,  158,  918,   62,  291,  901,  642,  941,   53,  768,  387,  203,  714,  619,  846,  255, 1021,  554,  704,  269,  779,  434,  835,  350,  618,   32,
     276,  521,  417,  703,  917,  485,   24,  307,  617,  836,  707,  116,  357,  511,  225,  605,  904,  480,    6,  512,  128,  360,  667,   91,  876,  492,  141,  910,   74,  542,  182,  862,
     944,  100,  788,  354,  575,  224,  868,  991,  461,  232,  420,  548,  866,   94,  990,  329,  112,  810,  999,  240,  785,  914,  452,  214,  766,  325,  590,  698,  293, 1009,  744,  445,
     581,  658,  241, 1023,   75,  729,  393,  544,   99,  780,  947,  200,  748,  441,  799,  686,  549,  286,  657,  406,  546,   48,  598,  967,  404,   31,  951,  212,  423,  628,  117,  364,
       1,  883,  465,  151,  636,  294,  792,  177,  683,  336,    4,  639,  292,  596,   61,  394,  185,  924,   71,  755,  179,  858,  306,  139,  655,  853,  527,  751,   57,  870,  247,  826,
     195,  718,  331,  809,  939,  504,   56,  965,  586,  857,  506, 1016,  149,  896,  246,  974,  710,  467,  327,  613,  980,  481,  694,  815,  264,  454,  172,  343,  969,  470,  687,  536,
     392,  923,   90,  564,  411,  211,  842,  361,  253,  111,  425,  728,  363,  486,  838,  535,   17,  791,  877,  118,  242,  381,   13,  545, 1010,   76,  621,  802,  571,  152,  300, 1001,
], dtype=np.int32).reshape(32, 32)

# Dither amplitude knob. Meaning depends on DITHER_MODE (see the block
# below):
#
#   mode "offset" (DEFAULT, unchanged behaviour):
#       the per-pixel offset is (threshold_norm - 0.5) * DITHER_STEP *
#       amplitude - one full lattice quantization step at 1.0, 0.0 is
#       a pure nearest-colour snap.
#   mode "mixture" (OPT-IN, Yliluoma positional mixture dithering):
#       amplitude is the FRACTION OF THE PIXEL'S QUANTIZATION ERROR the
#       dither is asked to correct. The mixture target is the gamma-
#       correct mix of the pixel's nearest palette colour (amplitude 0)
#       and the true source colour (amplitude 1); the mixture planner
#       then reproduces THAT target. 0.0 = pure nearest-colour, no
#       dither; 1.0 = full Yliluoma (local mean reproduces the source).
#       There is no single "offset" any more - a mixture plan has no
#       amplitude - so this is the amplitude analogue that keeps the
#       knob monotone, keeps 0.0 meaning "off", and keeps author control.
#
# DEFAULT 0.5 (owner-ratified "0.5 looks best"); the mixture meaning was
# chosen so both modes measure comparable GRAIN at the same number.
# CLI: videnc --dither / --dither-mode; kit config: VIDOPTS/VIDOPTS_NNN.
DITHER_STEP = LATTICE_BIN
DITHER_AMP_DEFAULT = 0.5

# WHICH DITHER IS DEFAULT. OFFSET, with the Yliluoma mixture path
# shipped OPT-IN. Mixture is a genuine improvement on some content, but
# measured against this project's real footage it loses on per-pixel
# wire PSNR on every fixture tried, carries a systematic per-channel
# colour-cast bias (the plan minimizes RGBL distance of the mean to the
# target, and RGBL deliberately discounts chroma against luma, so it
# trades a per-channel mean error for a luma match - a structural
# property of the algorithm, not a bug), costs meaningfully more wire
# bytes on colourful moving content, and weakens the drift/staleness
# keyframe triggers (display_ceiling measures a fully-dithered frame
# while the achieved surface tracks the source more closely, and
# mixture's per-pixel penalty is large enough to push the achieved-vs-
# ceiling margin negative on most frames, where it can never cross the
# trigger). Local-mean fidelity is a genuine split - wins on some
# content, loses on other - not a clean case either way.
#
# Both modes stay positionally deterministic, both honour --dither, and
# the two unconditional halves of the implementation - gamma-correct
# mixing and the luminance-weighted RGBL distance metric - apply in
# BOTH modes and stand on their own. Flip with videnc --dither-mode
# mixture; promoting mixture to default needs the keyframe-trigger
# rebasing addressed first.
DITHER_MODE_MIXTURE = "mixture"
DITHER_MODE_OFFSET = "offset"
DITHER_MODE_DEFAULT = DITHER_MODE_OFFSET
DITHER_MODES = (DITHER_MODE_MIXTURE, DITHER_MODE_OFFSET)


def _dither_amp(amplitude):
    """Normalize a dither-amplitude argument: None - and the legacy
    boolean --dither flag, EITHER value (it was an accepted-for-
    compatibility no-op) - mean DITHER_AMP_DEFAULT; anything else is a
    float validated into 0.0-1.0."""
    if amplitude is None or isinstance(amplitude, bool):
        return DITHER_AMP_DEFAULT
    a = float(amplitude)
    if not (0.0 <= a <= 1.0):
        raise ValueError(f"dither amplitude must be 0.0-1.0, got {amplitude}")
    return a


def _dither_mode(mode):
    if mode is None:
        return DITHER_MODE_DEFAULT
    m = str(mode)
    if m not in DITHER_MODES:
        raise ValueError(f"dither mode must be one of {DITHER_MODES}, got {mode!r}")
    return m


def _bluenoise_tile(H, W, phase=None):
    """The (H,W) blue-noise threshold tile, its origin displaced by
    `phase` = (px, py) pixels so the matrix travels WITH content
    (SP17 T5a motion-locked dither: value previously at (y, x) appears
    at (y+py, x+px)). phase None/(0,0) indexes exactly as the shipped
    expression - byte-identical, asserted by the selftest - so
    non-shifted content is bit-unchanged."""
    if phase:
        px, py = int(phase[0]) % 32, int(phase[1]) % 32
    else:
        px = py = 0
    return BLUENOISE32[(np.arange(H)[:, None] - py) % 32,
                       (np.arange(W)[None, :] - px) % 32]


def ordered_dither(frame, amplitude=None, phase=None):
    """LEGACY (mode "offset") blue-noise ordered dither of an (H,W,3)
    uint8 frame: per-pixel offset (threshold_norm - 0.5) * DITHER_STEP *
    amplitude, the same offset on all three channels (no hue noise).
    Position-deterministic (a pure function of y%32, x%32 and the
    amplitude): identical source pixels dither identically every frame,
    so quiet content produces ZERO index churn. amplitude None ->
    DITHER_AMP_DEFAULT; 0.0 returns the frame unchanged (pure nearest
    snap happens downstream). phase (SP17 T5a): displaces the threshold
    tile origin so the matrix travels with panning content - None/(0,0)
    is byte-identical to the pre-T5a function.

    This is the DEFAULT dither path (see the DITHER_MODE_DEFAULT block
    above for why the Yliluoma mixture path ships opt-in), and it also
    drives the palette-refill spread probe (PALETTE_SPREAD_AMP)."""
    amp = _dither_amp(amplitude)
    H, W, _ = frame.shape
    t = ((_bluenoise_tile(H, W, phase).astype(np.float32) + 0.5)
         / 1024.0 - 0.5)
    f = frame.astype(np.float32) + (t * (DITHER_STEP * amp))[..., None]
    return np.clip(f, 0.0, 255.0).astype(np.uint8)


# ---------------------------------------------------------------------
# GAMMA-CORRECT MIXING + LUMINANCE-WEIGHTED COLOUR DISTANCE
# (SP17 Yliluoma wave, 2026-07-28 - Joel Yliluoma, "Arbitrary-palette
# positional dithering algorithm", https://bisqwit.iki.fi/story/howto/
# dither/jy/).
#
# WHY. Two of the article's points apply to this encoder verbatim:
#
#  1. MIXING MUST BE GAMMA-AWARE. Light adds LINEARLY; sRGB-ish 8-bit
#     values do not. Averaging 8-bit values directly ("a + (b-a)*ratio")
#     produces a mix that misrepresents what the eye will see when the
#     two colours alternate spatially - a 50/50 black/white dither reads
#     as ~186, not 128. Every place this encoder MIXES or AVERAGES
#     colours uses gamma_mix()'s formula with gamma 2.2. (The DEFAULT
#     offset dither mixes nothing - it displaces one pixel and snaps -
#     so in practice this governs the mixture path; it is stated and
#     tested here so no future mixing site gets it wrong.)
#         a' = a^g,  b' = b^g,  r' = a' + (b'-a')*ratio,  r = r'^(1/g)
#     WHERE GAMMA DOES NOT APPLY (deliberately, all verified below):
#       - snap_to_lattice / LATTICE_NEAREST: a nearest-ENTRY lookup, no
#         mixing happens, and the lattice levels are hardware
#         reconstruction values - snapping in linear space would bias
#         the choice away from the hardware's own spacing.
#       - _nearest / colour distance: a comparison, not a mix.
#       - psnr(): a WIRE-TRUE error metric against the displayed 8-bit
#         values - re-basing it would silently change every reported
#         number and every drift trigger threshold.
#       - build_palette_block / the 3-bit lattice packing: bit layout.
#
#  2. COLOUR DISTANCE, LUMINANCE-WEIGHTED. Plain Euclidean RGB treats a
#     blue error as it treats a green one; the eye does not. The
#     article's cheap "RGBL" metric (its own CIEDE2000 section reports
#     that metric "works better for some pictures than for others" and
#     can scatter yellow pixels, so the cheap metric is the right
#     target) is:
#         lumadiff = (r1-r2)*.299 + (g1-g2)*.587 + (b1-b2)*.114, /255
#         D = (dR^2*.299 + dG^2*.587 + dB^2*.114)*0.75 + lumadiff^2
#     with dR/dG/dB normalized to 0..1. D expands to a plain SQUARED
#     EUCLIDEAN distance in a 4-D embedding (_rgbl_embed): three axes
#     c*sqrt(0.75*w_c) plus one luma axis - so the same matmul
#     nearest-neighbour solver carries it, at 4/3 the width
#     (_nearest_rgbl).
#
#     WHERE IT IS USED: the mixture dither, everywhere - every plan
#     decision and its nearest-colour anchor. WHERE IT IS NOT: the
#     DEFAULT (offset) path's nearest-palette search and hysteresis,
#     which stay on plain squared-RGB. That is a MEASURED decision, not
#     an oversight. Swapping the shipped nearest-colour search to RGBL
#     was tried and re-encoded across all eleven leg fixtures: it lost
#     0.36-1.85 dB of per-pixel wire PSNR AND 0.9-3.0 dB of 4x4
#     local-mean PSNR - every fixture worse on both metrics - and it
#     made the per-channel mean bias worse, not better (001 red -4.99
#     -> -6.16, blue -3.82 -> +1.08: a visible cast). The cause is the
#     palette: these are sparse subsets of a 510-colour hardware
#     lattice, so "perceptually nearest" routinely means a chroma jump
#     the eye does see, and there is no denser entry to fall back on.
#     Nothing in the article claims otherwise - it assumes a palette
#     you can actually mix within.
#
#     PALETTE DERIVATION is Pillow's own median-cut (adaptive_palette),
#     which exposes no distance hook, so no metric applies to the cut
#     itself; the lattice snap + frequency refill that follow it are
#     exact-match operations with no distance in them.
# ---------------------------------------------------------------------

GAMMA = 2.2
_GAMMA_LIN = ((np.arange(256, dtype=np.float64) / 255.0) ** GAMMA).astype(np.float32)
_GAMMA_SRGB_N = 4096
_GAMMA_SRGB = ((np.linspace(0.0, 1.0, _GAMMA_SRGB_N) ** (1.0 / GAMMA))
               * 255.0).astype(np.float32)
RGBL_W = np.array([0.299, 0.587, 0.114], dtype=np.float32)


def to_linear(rgb8):
    """uint8 sRGB-ish value(s) -> linear light 0..1 (LUT, exact)."""
    return _GAMMA_LIN[np.asarray(rgb8, dtype=np.uint8)]


def from_linear(lin):
    """Linear light 0..1 -> 0..255 float. LUT-interpolated at
    _GAMMA_SRGB_N steps: a pow() per element costs ~50x more and the
    step (1/4096 of full scale) is 1/580 of one lattice bin."""
    i = np.clip(np.asarray(lin, dtype=np.float32) * (_GAMMA_SRGB_N - 1),
                0, _GAMMA_SRGB_N - 1).astype(np.int32)
    return _GAMMA_SRGB[i]


def gamma_mix(a, b, ratio):
    """Yliluoma's gamma-aware mix of two uint8 colours: a'=a^g, b'=b^g,
    r'=a'+(b'-a')*ratio, r=r'^(1/g). ratio 0 -> a, 1 -> b. Returns
    uint8 (rounded). `ratio` must be a scalar or already broadcastable
    against the (...,3) colour arrays (pass (...,1), not (...,)) - no
    axis is guessed, because a length-3 ratio vector would be
    indistinguishable from a per-channel one.

    The encoder's own two mixing sites work in unrounded float on the
    same formula rather than calling this (MixturePlanner._solve
    accumulates the candidate list in linear light; MixturePlanner.plan
    pulls the dither target from the nearest palette colour toward the
    source) - rounding to uint8 mid-pipeline would cost precision for
    nothing. This is the shared, testable statement of the formula."""
    la = (np.asarray(a, dtype=np.float64) / 255.0) ** GAMMA
    lb = (np.asarray(b, dtype=np.float64) / 255.0) ** GAMMA
    r = np.asarray(ratio, dtype=np.float64)
    m = np.clip(la + (lb - la) * r, 0.0, 1.0)
    # exact pow, not from_linear()'s LUT: this is the reference
    # statement of the formula and must round-trip its endpoints
    # exactly (ratio 0 -> a, ratio 1 -> b), not to within a code
    return np.clip(np.rint((m ** (1.0 / GAMMA)) * 255.0), 0, 255).astype(np.uint8)


def color_compare(a, b):
    """Yliluoma's RGBL colour difference (see the block comment above).
    a/b are float/uint8 arrays (...,3) on the 0..255 scale; returns the
    squared perceptual distance (0 .. ~1.75)."""
    d = (np.asarray(a, dtype=np.float32) - np.asarray(b, dtype=np.float32)) / 255.0
    return ((d[..., 0] ** 2 * 0.299 + d[..., 1] ** 2 * 0.587
             + d[..., 2] ** 2 * 0.114) * 0.75 + (d @ RGBL_W) ** 2)


def _rgbl_embed(rgb):
    """(...,3) 0..255 -> (...,4) float32 whose SQUARED EUCLIDEAN
    distance is exactly color_compare(): three colour axes scaled by
    sqrt(0.75*w_c) plus a luma axis. Lets the matmul nearest-neighbour
    solver carry the perceptual metric with no change of shape."""
    v = np.asarray(rgb, dtype=np.float32) / 255.0
    return np.concatenate([v * np.sqrt(0.75 * RGBL_W), (v @ RGBL_W)[..., None]],
                          axis=-1).astype(np.float32)


# ---------------------------------------------------------------------
# YLILUOMA POSITIONAL MIXTURE DITHERING - Algorithm 2 (the N-way
# iterative mixing plan), SP17 wave 2026-07-28.
#
# WHICH VARIANT, AND WHY. The article offers algorithm 1 (best PAIR of
# palette entries + a mixing ratio; "refined" solves that ratio
# analytically instead of scanning it), and algorithm 2 (greedily builds
# an N-COLOUR candidate list). Measured here, on this encoder's own
# palettes, algorithm 1 is structurally too weak: our palettes are
# subsets of a 512-colour hardware lattice and a scene often carries
# only 45-190 DISTINCT entries with ~36/255 gaps, so the best two-colour
# mixture cannot land near the target. On the 001 Sintel leg frame the
# best algorithm-1 plan still sat 6.8 RMS from the source and its
# realized 16x16 local mean was 5.4 RMS off, WORSE than the offset
# dither it replaces (1.8); algorithm 2, which may spend its 32 list
# slots over several entries, reaches 0.66. The analytic-ratio
# refinement only accelerates algorithm 1's ratio scan, so it inherits
# that ceiling and buys nothing here. Algorithm 2 it is.
#
# PSYCHOVISUAL PENALTY: NOT INCLUDED, on measurement (the article makes
# it optional - "if your measurements support it"). Algorithm 1's
# penalty term (component difference x 0.1 x mixing evenness) was ported
# to algorithm 2 as a per-component "distance from target x share of the
# list" term and swept at weights 0.25/0.5/1/2/4/8 on all three leg
# sources. It reduces grain, but strictly WORSE than simply lowering the
# amplitude does: at matched grain it cost 15-80% more local-mean error
# on every clip (e.g. Sintel at grain .32: penalty 6.97 RMS vs amplitude
# 3.82 RMS). The article's OTHER stated pruning - restrict the mixable
# set - is kept instead, as MIX_NEIGHBOURS: it is self-normalizing
# against palette density, which is the whole point of the exercise.
#
# HARD INVARIANTS (all pinned by tests/nxv2_selftest.py step 13):
#   - POSITIONAL DETERMINISM. The emitted index is a pure function of
#     (x mod 32, y mod 32, source colour, palette, amplitude). No frame
#     index, no randomness, no error diffusion, no dependence on any
#     neighbouring pixel's RESULT. Delta compression depends on it.
#   - The threshold matrix stays BLUENOISE32 (owner-ratified on silicon
#     over Bayer). The article's index formula generalises to any
#     matrix: list[ matrix_value * list_size / matrix_max ]; here that
#     is BLUENOISE32 (0..1023) * MIX_LEVELS // 1024.
#   - Only palette indices are ever emitted, so the $FE transparency
#     exclusion baked into display_palette/snap_to_lattice still holds
#     by construction.
# ---------------------------------------------------------------------

# Candidate-list length: the mixing plan is MIX_LEVELS palette slots,
# luminance-sorted, indexed by the blue-noise rank. 32 measured better
# than 16 (finer ratios: Sintel local-mean RMS 0.66 vs 0.83 at full
# amplitude) for ~1.3x the plan cost; 64 added <0.1 RMS for 2x.
MIX_LEVELS = 32

# Mixable set per target: the MIX_NEIGHBOURS nearest DISTINCT palette
# entries under RGBL. This is the article's "prune implausible mixes"
# step, and it is what makes the dither adapt to palette DENSITY (the
# defect that started this wave): where the palette is dense the 8
# nearest entries are all close, so mixtures stay subtle; where it is
# sparse they are the only material available. 8 measured better than 4
# on local-mean fidelity at equal grain and better than 16/32 on
# per-pixel PSNR (16+ starts reaching for far colours - the article's
# "scattered pixels" hazard).
MIX_NEIGHBOURS = 8

# Mixture targets are cached on a 6-bit-per-channel grid (step 4/255,
# i.e. 1/9 of a lattice bin; the resulting noise floor sits at ~47 dB,
# ~20 dB below anything this codec reports). The grid is what makes the
# plan cache hit across frames of a scene - without it every frame pays
# the full solve. 6 vs 7 bits measured 1.8x faster for 0.05-0.09 dB of
# per-frame ceiling; 5 bits was 0.4 dB and too coarse.
MIX_QBITS = 6

# display_ceiling() subsamples by this stride on both axes before
# solving, IN MIXTURE MODE ONLY (the palette is still derived from the
# whole frame). The ceiling is a per-frame PSNR yardstick, not an
# emitted picture, and a stride-4 sample of a 320x256 frame is still
# 5120 pixels covering 64 distinct blue-noise threshold cells -
# measured within 0.06 dB of the full-frame ceiling on both leg
# sources, for 3-5x the speed. It is needed because a fresh palette per
# frame means a cold mixture plan cache every time, which made this the
# single hottest call in the encoder. The DEFAULT path is cheap and
# takes no stride, so its po_ceil - and therefore every drift and
# staleness trigger, and therefore every emitted byte - is bit-for-bit
# what it was before this wave.
CEILING_STRIDE = 4

# Plan-cache ceiling (distinct quantized targets held per palette).
# Reached only by very long, very colourful scenes; overflow simply
# resets the cache, which is exact (a cache miss recomputes the same
# plan) and costs time, never bytes.
MIX_CACHE_MAX = 600_000

# Palette-refill spread probe. display_palette fills slots left over
# after the median cut with the most-frequent lattice colours an
# ORDERED-DITHERED composite asks for. In offset mode that probe is the
# encode's own dither, unchanged. In MIXTURE mode --dither no longer
# maps onto a spread at all, so the probe is pinned to a FIXED 0.5 -
# which also makes mixture-mode palettes identical to the offset-mode
# ones at the default amplitude, so a mode A/B measures the DITHER and
# nothing else.
PALETTE_SPREAD_AMP = 0.5


class MixturePlanner:
    """Yliluoma algorithm-2 mixing plans for one (palette, amplitude).

    Holds a target-colour -> candidate-list cache that persists across
    the frames of a scene (the palette is held for a whole scene, so the
    hit rate after the first frame is high). Purely functional: the
    cache never changes an answer, only the time to get it."""

    def __init__(self, pal, amplitude=None, levels=MIX_LEVELS,
                 neighbours=MIX_NEIGHBOURS, qbits=MIX_QBITS):
        self.pal = np.ascontiguousarray(pal, dtype=np.uint8)
        self.amp = _dither_amp(amplitude)
        self.levels = int(levels)
        self.qbits = int(qbits)
        # Distinct palette colours only: display_palette pads unused
        # slots with a copy of entry 0, and mixing a colour with itself
        # is a wasted candidate slot.
        uniq, inv = np.unique(self.pal.reshape(-1, 3), axis=0, return_inverse=True)
        self.uniq = uniq
        self.neighbours = int(min(neighbours, uniq.shape[0]))
        # distinct -> a palette index that carries that colour (lowest
        # index wins, so plans stay stable against slot duplication)
        dmap = np.zeros(uniq.shape[0], dtype=np.uint8)
        for i in range(self.pal.shape[0] - 1, -1, -1):
            dmap[inv[i]] = i
        self.dmap = dmap
        self._uniq_lin = to_linear(uniq)
        self._uniq_emb = _rgbl_embed(uniq)
        self._uniq_lum = (uniq.astype(np.float32) @ RGBL_W)
        self._keys = np.zeros(0, dtype=np.int32)
        self._lists = np.zeros((0, self.levels), dtype=np.uint8)
        self._plan_rgb = np.zeros((0, 3), dtype=np.uint8)

    # -- Algorithm 2 proper -------------------------------------------
    def _solve(self, targets, chunk=4096):
        """targets (U,3) float 0..255 -> (lists (U,L) uint8 index into
        self.uniq, plan_rgb (U,3) uint8 the plan's achieved colour).

        The article's loop: repeatedly pick the palette colour (and a
        power-of-two repeat count) whose addition brings the running
        MEAN closest to the target, until the list is full; then sort
        the list by luminance."""
        L = self.levels
        U = targets.shape[0]
        lists = np.zeros((U, L), dtype=np.uint8)
        plan_rgb = np.zeros((U, 3), dtype=np.uint8)
        for s in range(0, U, chunk):
            tg = np.ascontiguousarray(targets[s:s + chunk], dtype=np.float32)
            n = tg.shape[0]
            te = _rgbl_embed(tg)
            pe = self._uniq_emb
            d = (np.sum(te * te, 1)[:, None] - 2.0 * (te @ pe.T)
                 + np.sum(pe * pe, 1)[None, :])
            k = self.neighbours
            nb = (np.argpartition(d, k - 1, axis=1)[:, :k] if k < d.shape[1]
                  else np.tile(np.arange(d.shape[1]), (n, 1)))
            cand = self._uniq_lin[nb]                  # (n,k,3) linear light
            so_far = np.zeros((n, 3), dtype=np.float32)
            total = np.zeros(n, dtype=np.int32)
            lst = np.zeros((n, L), dtype=np.uint8)
            tgn = tg / 255.0
            pos = np.arange(L)[None, :]
            scale = np.float32(_GAMMA_SRGB_N - 1)
            # ACTIVE SET. A target's plan is finished as soon as its list
            # is full, and the greedy step often adds only one slot, so a
            # naive loop would keep re-evaluating long-finished rows for
            # up to L passes. Compacting to the still-unfinished rows each
            # pass is the difference between ~8x and ~1x the necessary
            # work on real footage; it changes no result.
            act = np.arange(n)
            while act.size:
                a_tot = total[act]
                a_so = so_far[act]
                a_cand = cand[act]
                a_tgn = tgn[act]
                m = act.size
                best_pen = np.full(m, np.inf, dtype=np.float32)
                best_c = np.zeros(m, dtype=np.int32)
                best_p = np.ones(m, dtype=np.int32)
                maxp = np.maximum(1, a_tot)
                p = 1
                while p <= L:
                    ok = p <= maxp
                    if bool(ok.any()):
                        t = (a_tot + p).astype(np.float32)[:, None, None]
                        # linear mean of the candidate list if `p` copies
                        # of each candidate were appended; the convex
                        # combination is in [0,1] by construction, so the
                        # sRGB LUT index needs no clip
                        lin = (a_so[:, None, :] + a_cand * p) / t
                        test = _GAMMA_SRGB[(lin * scale).astype(np.int32)] * np.float32(1.0 / 255.0)
                        dd = a_tgn[:, None, :] - test
                        pen = ((dd[..., 0] ** 2 * 0.299 + dd[..., 1] ** 2 * 0.587
                                + dd[..., 2] ** 2 * 0.114) * 0.75 + (dd @ RGBL_W) ** 2)
                        bi = np.argmin(pen, axis=1)
                        bv = pen[np.arange(m), bi]
                        take = ok & (bv < best_pen)
                        best_pen = np.where(take, bv, best_pen)
                        best_c = np.where(take, bi, best_c)
                        best_p = np.where(take, p, best_p)
                    p *= 2
                cnt = np.minimum(best_p, L - a_tot)
                gi = nb[act, best_c]                   # index into self.uniq
                mask = (pos >= a_tot[:, None]) & (pos < (a_tot + cnt)[:, None])
                lst[act] = np.where(mask, gi[:, None].astype(np.uint8), lst[act])
                so_far[act] = a_so + self._uniq_lin[gi] * cnt[:, None]
                total[act] = a_tot + cnt
                act = act[total[act] < L]
            # luminance sort: the article's candidate list is ordered so
            # the threshold matrix walks it from dark to light
            order = np.argsort(self._uniq_lum[lst], axis=1, kind="stable")
            lists[s:s + n] = np.take_along_axis(lst, order, axis=1)
            plan_rgb[s:s + n] = np.clip(
                np.rint(from_linear(so_far / float(L))), 0, 255).astype(np.uint8)
        return lists, plan_rgb

    def _lookup(self, codes):
        """Plan ids for packed quantized target codes, solving+caching
        any that are new."""
        uc = np.unique(codes)
        if self._keys.size:
            new = uc[~np.isin(uc, self._keys, assume_unique=True)]
        else:
            new = uc
        if new.size:
            if self._keys.size + new.size > MIX_CACHE_MAX:
                self._keys = np.zeros(0, dtype=np.int32)
                self._lists = np.zeros((0, self.levels), dtype=np.uint8)
                self._plan_rgb = np.zeros((0, 3), dtype=np.uint8)
                new = uc
            ut = np.stack([(new >> 16) & 255, (new >> 8) & 255, new & 255],
                          axis=1).astype(np.float32)
            nl, nrgb = self._solve(ut)
            allk = np.concatenate([self._keys, new])
            o = np.argsort(allk)
            self._keys = allk[o]
            self._lists = np.concatenate([self._lists, nl])[o]
            self._plan_rgb = np.concatenate([self._plan_rgb, nrgb])[o]
        return np.searchsorted(self._keys, codes)

    def plan(self, frame, phase=None):
        """(H,W,3) uint8 source -> (idx (H,W) uint8 palette indices,
        target (H,W,3) uint8 the mixture target each pixel aimed at).
        phase: threshold-tile origin displacement (SP17 T5a motion
        lock) - None/(0,0) is byte-identical to the pre-T5a plan."""
        H, W, _ = frame.shape
        f = frame.reshape(-1, 3)
        if self.amp >= 1.0:
            tgt = f.astype(np.float32)
        elif self.amp <= 0.0:
            tgt = self.pal[_nearest_rgbl(f, self.pal)].astype(np.float32)
        else:
            # amplitude: gamma_mix()'s formula, in unrounded float -
            # pull the dither target from the pixel's nearest palette
            # colour toward its true source colour
            near_lin = to_linear(self.pal[_nearest_rgbl(f, self.pal)])
            tgt = from_linear(near_lin + (to_linear(f) - near_lin) * self.amp)
        step = 1 << (8 - self.qbits)
        q = np.clip(np.rint(tgt / step) * step, 0, 255).astype(np.int32)
        codes = (q[:, 0] << 16) | (q[:, 1] << 8) | q[:, 2]
        pid = self._lookup(codes)
        # the article's indexing formula, generalised to our matrix:
        #   list[ matrix_value * list_size / matrix_max ]
        t = (_bluenoise_tile(H, W, phase)
             * self.levels // 1024).reshape(-1)
        idx = self.dmap[self._lists[pid, t]]
        return idx.reshape(H, W), self._plan_rgb[pid].reshape(H, W, 3)


# Planner cache: encode_clip alternates between a held palette and a
# fresh keyframe palette, and the auto-budget search replays the same
# clip several times, so a handful of live planners covers everything.
_MIX_PLANNERS = {}
_MIX_PLANNER_MAX = 4


def mixture_planner(pal, amplitude=None):
    key = (hashlib.blake2b(np.ascontiguousarray(pal, dtype=np.uint8).tobytes(),
                           digest_size=16).digest(), _dither_amp(amplitude))
    p = _MIX_PLANNERS.get(key)
    if p is None:
        if len(_MIX_PLANNERS) >= _MIX_PLANNER_MAX:
            _MIX_PLANNERS.pop(next(iter(_MIX_PLANNERS)))
        p = MixturePlanner(pal, amplitude)
        _MIX_PLANNERS[key] = p
    return p


def _lattice_codes(rgb_flat):
    v = rgb_flat.astype(np.int32)
    return (v[:, 0] << 16) | (v[:, 1] << 8) | v[:, 2]


def display_palette(composite, colors=256, amplitude=None, mode=None):
    """Palette of `colors` DISTINCT displayable lattice colours for an
    (rows,W,3) composite: Pillow median-cut (keeps rare-but-salient
    colours), snapped to the lattice and deduped, then freed slots
    refilled with the most-frequent unused lattice colours of the
    ordered-dithered composite (what the dithered pixels will actually
    ask for). Entries are decoder-expanded 8-bit values; if the scene
    holds fewer distinct lattice colours than `colors`, the tail
    duplicates entry 0 (never selected by nearest-match).

    The refill SPREAD probe follows the encode's own dither in offset
    mode; in mixture mode it is pinned to PALETTE_SPREAD_AMP (see that
    constant - it keeps palettes identical to the pre-Yliluoma encoder
    so the wave's numbers measure the dither alone)."""
    spread = (amplitude if _dither_mode(mode) == DITHER_MODE_OFFSET
              else PALETTE_SPREAD_AMP)
    snapped = snap_to_lattice(adaptive_palette(composite, colors=colors))
    codes = _lattice_codes(snapped)
    seen = set()
    kept = []
    for c in codes.tolist():
        if c not in seen:
            seen.add(c)
            kept.append(c)
    if len(kept) < colors:
        dpost = snap_to_lattice(ordered_dither(composite, spread)).reshape(-1, 3)
        uniq, counts = np.unique(_lattice_codes(dpost), return_counts=True)
        for c in uniq[np.argsort(-counts)].tolist():
            if len(kept) >= colors:
                break
            if c not in seen:
                seen.add(c)
                kept.append(c)
    pal = np.zeros((colors, 3), dtype=np.uint8)
    n = len(kept)
    arr = np.array(kept, dtype=np.int64)
    pal[:n, 0] = (arr >> 16) & 0xFF
    pal[:n, 1] = (arr >> 8) & 0xFF
    pal[:n, 2] = arr & 0xFF
    if n < colors:
        pal[n:] = pal[0]
    return pal


def display_ceiling(frame, amplitude=None, mode=None):
    """Per-frame quality ceiling in DISPLAY space: the PSNR of the
    frame's own best display_palette applied to its dithered self - the
    wire-true analogue of the old 24-bit ADAPTIVE po_ceil (drift
    triggers compare achieved PSNR against this, so both sides of that
    comparison must live in the same space, at the SAME dither amplitude
    AND MODE as the encode itself)."""
    return display_ceilings(frame, amplitude=amplitude, mode=mode)[0]


def display_ceilings(frame, amplitude=None, mode=None):
    """(per-pixel ceiling, 4x4 local-mean ceiling) for one frame - the
    same fresh-palette dithered decode scored in both spaces at once
    (one palette solve, one quantize). The lm ceiling is the reference
    the W4 re-based drift/staleness triggers compare against; both
    sides of each comparison must live in the same space at the same
    dither amplitude and mode."""
    m = _dither_mode(mode)
    pal = display_palette(frame, amplitude=amplitude, mode=m)
    sub = (frame if m == DITHER_MODE_OFFSET
           else frame[::CEILING_STRIDE, ::CEILING_STRIDE])
    _, dec = dither_quantize(sub, pal, amplitude=amplitude, mode=m)
    return psnr(sub, dec), psnr_lm(sub, dec)


# Quantizer index-hysteresis deadzone: when re-quantizing to a HELD
# palette, a pixel keeps its previous-frame index whenever that index's
# colour is within HYSTERESIS_EPS (squared RGB distance) of the best
# match. This kills per-frame nearest-neighbour index churn - most
# delta-written bytes sit at visually-STABLE pixels - at near-zero
# perceptual cost. Default tuned so a genuine colour move (well outside
# the deadzone) still re-quantizes freely while sub-quantization-step
# flicker sticks. The existing drift-triggered keyframe (encode_clip
# DRIFT_T) bounds any slow freeze-drift accumulation.
#
# 150 (squared RGB distance): a pixel keeps its old index while the old
# colour stays within ~sqrt(150) of the best match, aligning the
# deadzone with "visually stable" (source moved by no more than ~10 on
# any channel). On a stable-scene-with-noise clip this cuts index churn
# by >10x for <0.5 dB PSNR (per-pixel error is bounded eps above the
# best match - it does NOT accumulate, since prev_d is re-measured
# against the CURRENT source each frame). On budget-bound content the
# effect can be a wash - the byte/T rate control already coarsens the
# churn away before hysteresis can act; hysteresis pays off on quiet
# content where the budget is not the binding constraint.
HYSTERESIS_EPS = 150.0

# The same deadzone expressed in RGBL units, for the opt-in mixture path
# (which compares in RGBL throughout). RGBL is ANISOTROPIC - it weights
# a luma error ~1.75x and a pure-chroma one 0.75x - so no single scalar
# reproduces the Euclidean deadzone in every direction. This takes the
# SMALLEST ratio (a blue-only error, 0.0985/1) so the mixture path's
# deadzone is never LARGER than the default path's in any direction;
# scaling on the grey axis instead measured as a visible blue/red cast
# (frozen chroma), which is exactly what an over-wide deadzone does.
HYSTERESIS_EPS_RGBL = 150.0 * 0.0985 / (255.0 * 255.0)


# rows a solve step: a 2048 x 256 float32 distance block stays in cache;
# indices and distances measured bit-identical at every chunk size
NEAREST_CHUNK = 2048


def _nearest(vecs, cb, chunk=NEAREST_CHUNK, want_dist=False):
    """Nearest-colour solve, PLAIN squared-Euclidean RGB. This is the
    shipped default path and it is deliberately NOT the RGBL metric -
    see the RGBL block above for the measurement that kept it that
    way; _nearest_rgbl() below carries the perceptual metric for the
    opt-in mixture dither."""
    vecs = vecs.astype(np.float32)
    cb = cb.astype(np.float32)
    cbn = np.sum(cb * cb, axis=1)
    out = np.empty(vecs.shape[0], dtype=np.int32)
    dout = np.empty(vecs.shape[0], dtype=np.float32) if want_dist else None
    for s in range(0, vecs.shape[0], chunk):
        v = vecs[s:s + chunk]
        d = v @ cb.T
        d = np.sum(v * v, axis=1)[:, None] - 2 * d + cbn[None, :]
        bi = np.argmin(d, axis=1)
        out[s:s + chunk] = bi
        if want_dist:
            dout[s:s + chunk] = d[np.arange(bi.size), bi]
    if want_dist:
        return out, dout
    return out


def _nearest_rgbl(vecs, cb, chunk=NEAREST_CHUNK):
    """Nearest-colour solve under the RGBL metric: both sides are
    embedded into the 4-D space whose squared Euclidean distance IS
    color_compare(), so this is the same matmul + argmin at 4/3 the
    width. Used by the mixture dither only."""
    return _nearest(_rgbl_embed(vecs), _rgbl_embed(cb), chunk=chunk)


# ---------------------------------------------------------------------
# QUANTIZATION MEMO (SP17 T1 auto-budget). _nearest() is 85% of
# encode_clip's wall time, and its result is a pure function of (frame
# pixels, palette) - NOT of --stream-budget. The auto-budget search runs
# encode_clip several times over the same extracted frame stack at
# different budgets, and the (frame, palette) pairs it presents are
# identical every pass (measured 147/147 reuse across budgets 1.00/0.85/
# 0.70/0.55 on Sintel classic): scene palettes come from the cut
# detector, which reads `chg` - budget-independent. So the search
# memoizes the nearest-colour solve and pays for it once.
#
# EXACTNESS. This is a cache, not an approximation: a hit returns the
# bytes _nearest() would have computed, so a searched encode is
# byte-identical to the same budget encoded straight. The memo is OFF
# (None) outside auto_stream_budget - an explicit --stream-budget runs
# the untouched path, which is what the wire-byte identity check pins.
_QUANT_MEMO = None            # None = disabled; else {key: (idx, dist)}
_QUANT_MEMO_BYTES = 0
QUANT_MEMO_MAX_BYTES = 320 * 1024 * 1024   # stop caching past this;
# a 15 s 320x256 clip (375 frames x ~410 KB/entry) fits inside it, and
# a longer one degrades to plain recomputation rather than to swapping


def _quant_memo_enable():
    global _QUANT_MEMO, _QUANT_MEMO_BYTES
    _QUANT_MEMO, _QUANT_MEMO_BYTES = {}, 0


def _quant_memo_disable():
    global _QUANT_MEMO, _QUANT_MEMO_BYTES
    _QUANT_MEMO, _QUANT_MEMO_BYTES = None, 0


# Look-ahead store: sparse_timeline solves the next QUANT_AHEAD frames
# on QUANT_WORKERS threads (numpy releases the GIL in the matmul); more
# workers measured slower, competing with numpy's own BLAS threads.
QUANT_AHEAD = 32
QUANT_WORKERS = 4
_QUANT_AHEAD = {}             # keyed as _QUANT_MEMO; {key: (idx uint8, dist)}


def _quant_key(rgb, pal):
    return (hashlib.blake2b(rgb.tobytes(), digest_size=16).digest(),
            hashlib.blake2b(pal.tobytes(), digest_size=16).digest())


def _quant_solve_one(rgb, pal):
    idx, dist = _nearest(rgb.reshape(-1, 3).astype(np.float32), pal.astype(np.float32),
                         want_dist=True)
    return idx.astype(np.uint8), dist


def _quant_ahead_fill(targets, pals):
    """Replace the look-ahead store with the solves of (target, palette)
    pairs the memo does not hold. Threads only compute; this thread writes
    the store once every solve is done."""
    _QUANT_AHEAD.clear()
    workers = min(QUANT_WORKERS, os.cpu_count() or 1)
    if workers < 2:
        return
    todo = {}
    for rgb, pal in zip(targets, pals):
        key = _quant_key(rgb, pal)
        if key not in todo and (_QUANT_MEMO is None or key not in _QUANT_MEMO):
            todo[key] = (rgb, pal)
    if not todo:
        return
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {key: ex.submit(_quant_solve_one, rgb, pal) for key, (rgb, pal) in todo.items()}
        done = {key: f.result() for key, f in futs.items()}
    _QUANT_AHEAD.update(done)


def _quant_memo_solve(v, palf, rgb, pal):
    """_nearest(v, palf, want_dist=True) through the look-ahead store and
    the memo when either is in use. Always solves WITH distances so one
    entry serves both the hysteresis (delta) and plain (keyframe) call
    sites."""
    global _QUANT_MEMO_BYTES
    if _QUANT_MEMO is None and not _QUANT_AHEAD:
        idx, dist = _nearest(v, palf, want_dist=True)
        return idx, dist
    key = _quant_key(rgb, pal)
    hit = _QUANT_AHEAD.get(key)
    if hit is not None:
        if _QUANT_MEMO is not None and key not in _QUANT_MEMO:
            cost = hit[0].nbytes + hit[1].nbytes
            if _QUANT_MEMO_BYTES + cost <= QUANT_MEMO_MAX_BYTES:
                _QUANT_MEMO[key] = hit
                _QUANT_MEMO_BYTES += cost
        return hit
    if _QUANT_MEMO is None:
        idx, dist = _nearest(v, palf, want_dist=True)
        return idx, dist
    hit = _QUANT_MEMO.get(key)
    if hit is not None:
        return hit
    idx, dist = _nearest(v, palf, want_dist=True)
    idx = idx.astype(np.uint8)      # palettes are 256 entries - lossless
    entry = (idx, dist)
    cost = idx.nbytes + dist.nbytes
    if _QUANT_MEMO_BYTES + cost <= QUANT_MEMO_MAX_BYTES:
        _QUANT_MEMO[key] = entry
        _QUANT_MEMO_BYTES += cost
    return entry


def quantize_to_palette(rgb, pal, prev_idx=None, hysteresis_eps=None):
    """Quantize (H,W,3) uint8 RGB to a fixed 256-entry palette. Returns
    (idx (H,W) uint8, decoded rgb (H,W,3) uint8). Nearest-colour.

    prev_idx (H,W): previous-frame index map. When given together with a
    hysteresis_eps deadzone, a pixel keeps prev_idx whenever that index's
    colour distance is within eps of the best match - index hysteresis
    (see HYSTERESIS_EPS). Used only against a HELD palette (delta frames);
    keyframe re-quantization to a fresh palette passes prev_idx=None."""
    H, W, _ = rgb.shape
    palf = pal.astype(np.float32)
    v = rgb.reshape(-1, 3).astype(np.float32)
    if prev_idx is not None and hysteresis_eps is not None:
        idx, best_d = _quant_memo_solve(v, palf, rgb, pal)
        pv = prev_idx.reshape(-1).astype(np.int64)
        diff = v - palf[pv]
        prev_d = np.sum(diff * diff, axis=1)
        keep = prev_d <= best_d + hysteresis_eps
        idx = np.where(keep, pv, idx).astype(np.uint8)
    elif _QUANT_MEMO is not None or _QUANT_AHEAD:
        idx = _quant_memo_solve(v, palf, rgb, pal)[0].astype(np.uint8)
    else:
        idx = _nearest(v, palf).astype(np.uint8)
    dec = pal[idx].reshape(H, W, 3)
    return idx.reshape(H, W), dec


# Dither-plan memo: same contract and same store as the quantization
# memo above (enabled only inside auto_stream_budget, exact on hit).
# Keyed on (frame bytes, palette bytes, amplitude, mode) - everything
# the plan is a function of.
# Small ALWAYS-ON plan cache. encode_clip asks for the same (frame,
# palette) plan two or three times per frame - the drift probe, the
# hysteresis re-quantize, and the keyframe-chunk quantize - and a plan
# is by far the most expensive thing in the encoder, so a couple of
# live entries removes most of the repeat work. Exact (a hit returns
# what the solve would have returned), bounded, and independent of the
# auto-budget memo below, which covers the whole-clip replay.
_PLAN_LRU = {}
_PLAN_LRU_MAX = 3


def _norm_phase(phase):
    """Normalize a dither-phase argument to a hashable (px, py) mod-32
    pair; None and (0,0) both mean the un-displaced tile."""
    if not phase:
        return (0, 0)
    return (int(phase[0]) % 32, int(phase[1]) % 32)


def _dither_plan_memo(frame, pal, amp, mode, phase=(0, 0)):
    key = ("plan", hashlib.blake2b(frame.tobytes(), digest_size=16).digest(),
           hashlib.blake2b(pal.tobytes(), digest_size=16).digest(), amp, mode,
           phase)
    if _QUANT_MEMO is not None:
        hit = _QUANT_MEMO.get(key)
        if hit is not None:
            return key, hit
    return key, _PLAN_LRU.get(key)


def dither_plan(frame, pal, amplitude=None, mode=None, phase=None):
    """The dither decision for one (frame, palette): returns
    (idx (H,W) uint8 palette indices, target (H,W,3) uint8), where
    `target` is the colour the dither was AIMING at for that pixel -
    the offset-displaced source in offset mode, the mixture plan's own
    achieved colour in mixture mode. Callers that need hysteresis
    compare against `target`, so both modes share one rule.

    Positionally deterministic in both modes: a pure function of
    (x mod 32, y mod 32, source colour, palette, amplitude, mode, and
    the SP17 T5a motion-lock phase - None/(0,0) is the shipped
    un-displaced tile, byte-identical to the pre-T5a plan)."""
    global _QUANT_MEMO_BYTES
    amp = _dither_amp(amplitude)
    m = _dither_mode(mode)
    ph = _norm_phase(phase)
    key, hit = _dither_plan_memo(frame, pal, amp, m, ph)
    if hit is not None:
        return hit
    if m == DITHER_MODE_OFFSET:
        tgt = (ordered_dither(frame, amp) if ph == (0, 0)
               else ordered_dither(frame, amp, phase=ph))
        idx, _ = quantize_to_palette(tgt, pal)   # plain-RGB nearest
    else:
        idx, tgt = (mixture_planner(pal, amp).plan(frame) if ph == (0, 0)
                    else mixture_planner(pal, amp).plan(frame, phase=ph))
    out = (idx.astype(np.uint8), tgt)
    if _QUANT_MEMO is not None:
        cost = out[0].nbytes + out[1].nbytes
        if _QUANT_MEMO_BYTES + cost <= QUANT_MEMO_MAX_BYTES:
            _QUANT_MEMO[key] = out
            _QUANT_MEMO_BYTES += cost
    if len(_PLAN_LRU) >= _PLAN_LRU_MAX:
        _PLAN_LRU.pop(next(iter(_PLAN_LRU)))
    _PLAN_LRU[key] = out
    return out


def dither_quantize(frame, pal, amplitude=None, mode=None, prev_idx=None,
                    hysteresis_eps=None, phase=None):
    """Dither + quantize (H,W,3) uint8 source to a 256-entry palette:
    the single entry point every encode path uses. Returns (idx (H,W)
    uint8, decoded rgb (H,W,3) uint8).

    prev_idx + hysteresis_eps: index hysteresis (see HYSTERESIS_EPS) -
    a pixel keeps its previous index whenever that index's colour is
    within eps of the dither TARGET, i.e. whenever holding still costs
    almost nothing against what this frame was aiming at. Used only
    against a HELD palette (delta frames).

    phase (SP17 T5a): the motion-locked dither phase - threshold tile
    displaced with the content. None/(0,0) leaves every byte of the
    pipeline exactly as it was.

    In OFFSET mode this is exactly the pre-2026-07-28 call chain
    (ordered_dither -> quantize_to_palette), byte for byte."""
    m = _dither_mode(mode)
    ph = _norm_phase(phase)
    if m == DITHER_MODE_OFFSET:
        # phase (0,0) takes the LEGACY call shape exactly - byte-for-
        # byte the pre-T5a chain, and monkeypatch-compatible with
        # two-argument ordered_dither doubles (the selftest's own
        # negative controls)
        dithered = (ordered_dither(frame, amplitude) if ph == (0, 0)
                    else ordered_dither(frame, amplitude, phase=ph))
        return quantize_to_palette(dithered, pal,
                                    prev_idx=prev_idx,
                                    hysteresis_eps=hysteresis_eps)
    idx, tgt = dither_plan(frame, pal, amplitude, m, phase=ph)
    if prev_idx is not None and hysteresis_eps is not None:
        # the mixture path compares in RGBL throughout, so its deadzone
        # is the RGBL-scaled one (see HYSTERESIS_EPS_RGBL)
        eps = (HYSTERESIS_EPS_RGBL if hysteresis_eps == HYSTERESIS_EPS
               else hysteresis_eps)
        t = tgt.reshape(-1, 3).astype(np.float32)
        palf = pal.astype(np.float32)
        cur = idx.reshape(-1).astype(np.int64)
        pv = prev_idx.reshape(-1).astype(np.int64)
        keep = color_compare(t, palf[pv]) <= color_compare(t, palf[cur]) + eps
        idx = np.where(keep, pv, cur).astype(np.uint8).reshape(idx.shape)
    return idx, pal[idx].reshape(frame.shape)


def psnr(a, b):
    d = a.astype(np.float64) - b.astype(np.float64)
    mse = np.mean(d * d)
    if mse == 0:
        return 99.0
    return 10.0 * np.log10(255.0 * 255.0 / mse)


def _boxmean4(a):
    """4x4 block means of an (H,W[,C]) array (trailing rows/cols beyond
    a multiple of 4 are cropped - every Layer 2 shape is a multiple of 4
    on both axes, so nothing is cropped in practice)."""
    a = np.asarray(a, dtype=np.float64)
    H = a.shape[0] & ~3
    W = a.shape[1] & ~3
    a = a[:H, :W]
    if a.ndim == 2:
        a = a[..., None]
    return a.reshape(H // 4, 4, W // 4, 4, a.shape[-1]).mean(axis=(1, 3))


def psnr_lm(a, b):
    """4x4 LOCAL-MEAN PSNR - the palette-wave metric every SP17 quality
    claim reads. Averaging 4x4 blocks before the PSNR cancels the
    deliberate dither grain (which the per-pixel metric charges as
    error), so this is the space where accumulated STRUCTURAL error is
    visible - the drift/staleness triggers compare here (W4 re-base)."""
    return psnr(_boxmean4(a), _boxmean4(b))


def build_palette_block(pal_256x3):
    """256 entries x 2 bytes, NR $44 order: byte0 = RRRGGGBB (top
    bits), byte1 bit0 = the 9th (extended) blue bit, taken from the
    TRUE source blue bit 5 (palette-collapse fix 2026-07-27: the old
    packing synthesized it with the hardware's 8-bit auto-expand OR
    rule, quietly halving blue to 4 effective levels). For palettes in
    decoder-expanded lattice form (display_palette) this packing
    round-trips exactly through nxv2dec._decode_palette_block."""
    out = bytearray(PAL_BLOCK_SIZE)
    for i in range(256):
        r, g, b = (int(pal_256x3[i, 0]), int(pal_256x3[i, 1]), int(pal_256x3[i, 2]))
        byte0 = (r & 0xE0) | ((g >> 3) & 0x1C) | (b >> 6)
        byte1 = (b >> 5) & 1
        if byte0 == L2_TRANSPARENT_BYTE0:
            # This entry would be TRANSPARENT on hardware: NR $14
            # compares against byte0 only, so both 9-bit colours
            # sharing it punch through mid-clip. The video player has
            # no dodge of its own - unlike pictures, whose
            # l2_palette_load catches this - so it must be fixed here.
            # +4 is one step of byte0's 3-bit green field (displayed
            # green 0 -> 36), hue and blue kept - the same substitute
            # the interpreter writes, so the colour renders
            # identically in video and stills. With the true blue bit
            # the outputs are (255,36,219) or (255,36,255); the latter
            # coincides with TRANSP_REMAP's target for pure magenta
            # (see the TRANSP_COLLISION header on what that means for
            # tests).
            byte0 = L2_DODGE_BYTE0
        out[i * 2] = byte0
        out[i * 2 + 1] = byte1
    return bytes(out)


def op_pal(pal_256x3):
    return bytes([OP_PAL]) + build_palette_block(pal_256x3)


# ---------------------------------------------------------------------
# Scene segmentation + cut lookahead (T1 step 4)
# ---------------------------------------------------------------------

def detect_scene_cuts(chg):
    """Batch pre-pass over a clip's per-frame source change-fraction
    array using the SAME impulse test as the live cut trigger (non-
    refractory thresholds), producing an independent scene-boundary
    map used both for keyframe-span cut lookahead and for scene-scoped
    palette sampling spans."""
    cuts = []
    N = len(chg)
    for i in range(1, N):
        med3 = float(np.median(chg[max(1, i - IMPULSE_MEDIAN_WINDOW):i])) if i > 1 else 0.0
        impulse = med3 <= 0.0 or chg[i] >= IMPULSE_MULT * med3
        if chg[i] > CUT_T and impulse:
            cuts.append(i)
    return cuts


def _is_cut_at(chg, i, cut_t):
    if i <= 0 or i >= len(chg):
        return False
    med3 = float(np.median(chg[max(1, i - IMPULSE_MEDIAN_WINDOW):i])) if i > 1 else 0.0
    impulse = med3 <= 0.0 or chg[i] >= IMPULSE_MULT * med3
    return chg[i] > cut_t and impulse


# ---------------------------------------------------------------------
# Scene-scoped palette (T1 step 5) - samples multiple frames across the
# upcoming scene span (to the next detected cut, or clip end) instead
# of the research prototype's single-frame kf_pal, reducing in-scene
# drift-trigger frequency.
# ---------------------------------------------------------------------

def scene_palette(orig_frames, start_idx, scene_end_idx, max_samples=6, colors=256,
                  amplitude=None, mode=None):
    n = scene_end_idx - start_idx
    if n <= 1:
        idxs = [start_idx]
    else:
        k = min(max_samples, n)
        idxs = sorted({int(round(start_idx + j * (n - 1) / (k - 1))) for j in range(k)})
    composite = np.concatenate([orig_frames[i] for i in idxs], axis=0)
    # palette-collapse fix: palettes live in DISPLAY lattice space (256
    # distinct displayable colours, decoder-expanded) - see the
    # display_palette block for the mechanism.
    return display_palette(composite, colors=colors, amplitude=amplitude, mode=mode)


# ---------------------------------------------------------------------
# Keyframe span planning + chunk emission (T1 step 3, chunk sizing T1
# step 6). A span is N consecutive frames: KSTART+PAL+COPY(...) on the
# first, COPY(...) continuing on the middle ones, COPY(...)+KFLIP on
# the last. All chunks paint the HIDDEN surface; only KFLIP exposes it.
# ---------------------------------------------------------------------

def _default_abytes_pad(fps):
    """Conservative (largest-layout) padded audio bytes/frame for
    callers that do not thread the encode's real audio layout - the
    layout at this fps (a larger pad shrinks the chunk, which is the
    safe direction for a peak bound)."""
    try:
        from fractions import Fraction
        f = fps if isinstance(fps, Fraction) else Fraction(float(fps)).limit_denominator(1000)
        return audio_layout(f, 2)[3]
    except SystemExit:
        # out-of-contract fps (the audio guard refuses it) - estimate
        real = int(round(RATE_STEREO / float(fps))) * 2
        return ((real + 511) // 512) * 512


def _kf_chunk_ops(length, first, is_last):
    """The (opcode, n) ops emit_kf_chunk_payload writes for one chunk."""
    ops = [(OP_KSTART, 0), (OP_PAL, PAL_BLOCK_SIZE)] if first else []
    _segment_ops(1, length, ops)
    ops.append((OP_KFLIP if is_last else OP_FEND, 0))
    return ops


def kf_chunk_price(length, first, is_last=False, width=None, height=None,
                   dst=None, streamed=True, src_offset=None):
    """(payload bytes, T, nxv2path.State) of one keyframe-span chunk frame
    painting length literal bytes: its frame type (first, middle, last or
    single) and its events from the chunk's start dst (the previous chunk's
    end state; a first chunk's KSTART starts the fresh cursor), the payload
    at file offset src_offset (None: the dearest phase)."""
    if first:
        ftype = "single" if is_last else "first"
    else:
        ftype = "last" if is_last else "middle"
    return frame_price(_kf_chunk_ops(length, first, is_last), ftype, width, height,
                       dst=None if first else dst, in_span=not first, streamed=streamed,
                       src_offset=src_offset)


def kf_chunk_cost(length, first, is_last=False, width=None, height=None,
                  dst=None, streamed=True, src_offset=None):
    """(bytes, T) of kf_chunk_price."""
    b, t, _state = kf_chunk_price(length, first, is_last, width, height, dst, streamed,
                                  src_offset)
    return b, t


def _kf_sizing_price(length, first, width, height, dst, streamed, src_offset):
    """(bytes, T) of a chunk being sized, at the dearer of the two frame
    types it can take (the ops differ only in the zero-cost terminal)."""
    tc = TMODEL_COEFFS
    b, t, _state = kf_chunk_price(length, first, False, width, height, dst, streamed,
                                  src_offset)
    own, other = (("frame_first_t", "frame_single_t") if first
                  else ("frame_middle_t", "frame_last_t"))
    return b, t + max(0.0, tc[other] - tc[own])


def _kf_room(width, height, dst):
    """Literal bytes the surface holds from dst ((0, $4000) for None); None
    for an unknown shape, which walks with no page limit."""
    if width is None:
        return None
    surface = (int(width), int(height), is_gapped(width, height))
    per_page = 32 * surface[1] if surface[2] else nxv2path.WIN_BYTES
    start = 0 if dst is None else nxv2path.dst_linear(dst[0], dst[1], surface)
    return nxv2path.surface_pages(width) * per_page - start


def _largest_fit(measure, estimate, step, room=None):
    """Largest length whose measure (priced load over its limit) is at most
    1: a step grid from the estimate, then every length up to two steps past
    the last fitting grid point priced exactly. 1 at least, room at most."""
    L = max(1, int(estimate))
    if room is not None:
        L = max(1, min(L, room))
    while L > 1:
        over = measure(L)
        if over <= 1.0:
            break
        L = max(1, min(L - step, int(L / over)))
    else:
        return 1
    while (room is None or L + step <= room) and measure(L + step) <= 1.0:
        L += step
    best, top = L, L + 2 * step - 1
    for c in range(L + 1, top + 1 if room is None else min(top, room) + 1):
        if measure(c) <= 1.0:
            best = c
    return best


def _kf_supply(fps, width, height, abytes_pad):
    """(limit ms, ms(bytes, T), bytes estimate rate) of the T2 peak bound for
    a keyframe chunk frame: decode busy at the dense R, the audio copy and SD
    wire for the audio pad and the 512-padded payload; None if the fixed
    part alone is over the limit."""
    tc = TMODEL_COEFFS
    af = tc["audio_factor"]
    clock = tc["clock_khz"]
    wire_eff = SD_WIRE_BYTES_PER_MS * af
    if abytes_pad is None:
        abytes_pad = _default_abytes_pad(fps)
    # an unknown shape reads the dearest class
    if width is None:
        r = max(silicon_r(w, h, 1.0) for w, h in ((256, 192), (320, 256), (320, 192)))
    else:
        r = silicon_r(width, height, density=1.0)
    limit = KF_SPAN_PEAK_UTIL * 1000.0 / float(fps)
    fixed_ms = abytes_pad * AUDIO_COPY_T_PER_B / clock + abytes_pad / wire_eff
    if limit <= fixed_ms:
        return None

    def supply_ms(nbytes, t):
        return t * r / af / clock + fixed_ms + ((nbytes + 511) // 512) * 512 / wire_eff

    rate = ((tc["copy_dma_setup"] / tc["copy_dma_chunk"] + tc["copy_dma_per_b"])
            * r / af / clock + 1.0 / wire_eff)
    return limit, supply_ms, (limit - fixed_ms) / rate


def kf_chunk_wire_cap_bytes(fps, width=None, height=None, abytes_pad=None,
                            first=False, dst=None, streamed=True, src_offset=None):
    """Max literal bytes a keyframe chunk frame may paint so its whole
    modeled supply time - decode busy (the chunk's price x R at the dense
    anchor / af), the per-frame audio copy, and SD wire for the audio pad
    and the 512-padded payload - stays within KF_SPAN_PEAK_UTIL of the
    frame period (the T2/E5 peak pacing bound; see the constant's block).
    The payload is counted exactly: KSTART and PAL on a first chunk, each
    COPY header (3 B for COPY16) and the terminal; it is priced at file
    offset src_offset (None: the dearest phase)."""
    supply = _kf_supply(fps, width, height, abytes_pad)
    if supply is None:
        return 1
    limit, supply_ms, estimate = supply

    def measure(L):
        return supply_ms(*_kf_sizing_price(L, first, width, height, dst, streamed,
                                           src_offset)) / limit

    return _largest_fit(measure, estimate, 512, _kf_room(width, height, None if first else dst))


def frame_wire_cap_bytes(fps, abytes_pad=None):
    """Max unpadded PAYLOAD bytes whose 512-padded wire fetch, together
    with the audio pad and the serial audio copy, fits KF_SPAN_PEAK_UTIL
    of the frame period on SD wire time alone - the T2 peak bound in its
    wire-only form, applied to the delta byte cap (delta decode-T is
    separately capped by usable_budget_t)."""
    tc = TMODEL_COEFFS
    wire_eff = SD_WIRE_BYTES_PER_MS * tc["audio_factor"]
    period_ms = 1000.0 / float(fps)
    if abytes_pad is None:
        abytes_pad = _default_abytes_pad(fps)
    avail_ms = (KF_SPAN_PEAK_UTIL * period_ms
                - abytes_pad * AUDIO_COPY_T_PER_B / tc["clock_khz"]
                - abytes_pad / wire_eff)
    if avail_ms <= 0:
        return 1
    padded = int(avail_ms * wire_eff) // 512 * 512
    return max(padded, 1)


def kf_chunk_budget_bytes(fps, first, width=None, height=None,
                          abytes_pad=None, dst=None, streamed=True, src_offset=None):
    """Max keyframe literal bytes this frame's chunk may hold - the
    tighter of two bounds:

    DECODE-T: the chunk frame's price (kf_chunk_price from its dest start
    dst, at the dearer of its two frame types) stays inside the usable
    per-frame T budget less a 2% reserve. A keyframe chunk crosses every
    column boundary a gapped surface has; its events price them.

    WIRE/SUPPLY: kf_chunk_wire_cap_bytes' bound - the frame's whole modeled
    supply time stays within KF_SPAN_PEAK_UTIL of the frame period, so a
    keyframe event can never demand more wire than a frame buys. The
    result is the largest length meeting both at once.

    abytes_pad: the encode's padded audio bytes/frame (None = the
    conservative stereo layout for this fps). src_offset: the chunk
    payload's file offset (None: the dearest phase). Neither bound exceeds
    the bytes the surface holds from the chunk's start."""
    tc = TMODEL_COEFFS
    budget_t = usable_budget_t(fps, width, height, streamed) * 0.98
    supply = _kf_supply(fps, width, height, abytes_pad)
    if supply is None or budget_t <= 0:
        return 1
    limit, supply_ms, wire_estimate = supply

    def measure(L):
        nbytes, t = _kf_sizing_price(L, first, width, height, dst, streamed, src_offset)
        return max(t / budget_t, supply_ms(nbytes, t) / limit)

    dma_rate = tc["copy_dma_setup"] / tc["copy_dma_chunk"] + tc["copy_dma_per_b"]
    return _largest_fit(measure, min(budget_t / dma_rate, wire_estimate), tc["copy_dma_chunk"],
                        _kf_room(width, height, None if first else dst))


def plan_kf_chunks(raw_len, fps, width=None, height=None, abytes_pad=None,
                   streamed=True, src_offset=None):
    """Returns a list of (start, length, first) chunks covering raw_len
    bytes, each sized to kf_chunk_budget_bytes from its own dest start (the
    previous chunk's end state) and file offset: src_offset is the first
    chunk payload's, and each next payload follows the previous one's
    512-padded bytes and the audio pad (None: every chunk at the dearest
    phase)."""
    if abytes_pad is None:
        abytes_pad = _default_abytes_pad(fps)
    chunks = []
    remaining, pos, first, dst, offset = raw_len, 0, True, None, src_offset
    while remaining:
        c = min(remaining, kf_chunk_budget_bytes(fps, first, width, height,
                                                 abytes_pad, dst=dst,
                                                 streamed=streamed, src_offset=offset))
        chunks.append((pos, c, first))
        nbytes, _t, state = kf_chunk_price(c, first, c == remaining, width, height, dst,
                                           streamed, offset)
        dst = (state.page, state.de)
        if offset is not None:
            offset += -(-nbytes // BLOCK_B) * BLOCK_B + abytes_pad
        pos += c
        remaining -= c
        first = False
    return chunks


def _clamp_kf_chunks_to_frames(raw_len, n_chunks):
    """Re-partition raw_len bytes into exactly n_chunks (start, length,
    first) chunks, evenly sized (remainder spread across the earliest
    chunks). Used by encode_clip's start_kf guard when plan_kf_chunks's
    T-budget-sized plan needs more chunks than there are source frames
    left before the clip ends - a content-triggered keyframe firing
    close to the end must still complete its KSTART..KFLIP span by the
    clip's final frame, or decode() raises "unterminated keyframe span"
    (review finding). This intentionally trades a modeled T-budget
    overrun on the affected final frame(s) for a span that actually
    terminates; encode_clip records each such frame as a degradation
    event in the BuildReport."""
    n_chunks = max(1, int(n_chunks))
    base, extra = divmod(int(raw_len), n_chunks)
    chunks = []
    pos = 0
    for k in range(n_chunks):
        length = base + (1 if k < extra else 0)
        chunks.append((pos, length, k == 0))
        pos += length
    return chunks


def emit_kf_chunk_payload(target_flat, start, length, first, is_last, kf_pal=None):
    """Serialize one keyframe-span chunk's payload."""
    parts = []
    if first:
        parts.append(bytes([OP_KSTART]))
        parts.append(op_pal(kf_pal))
    parts.append(op_copy(target_flat[start:start + length].tobytes()))
    parts.append(bytes([OP_KFLIP if is_last else OP_FEND]))
    return b"".join(parts)


def emit_direct_frame_payload(target_flat, pal=None):
    """One DIRECT-SERVE frame (SP15 3c): a single-frame keyframe span -
    KSTART [+ PAL on scene starts] + COPY literals of the whole content
    surface + KFLIP. All-literal by construction (op_copy chunks into
    COPY16/COPY8), so the player's direct path can ini the body bytes
    straight from the SD wire to the hidden surface. The frozen wire
    format is untouched - this is just a composition the direct-serve
    header hint (flags bit1) promises."""
    parts = [bytes([OP_KSTART])]
    if pal is not None:
        parts.append(op_pal(pal))
    parts.append(op_copy(np.asarray(target_flat, dtype=np.uint8).tobytes()))
    parts.append(bytes([OP_KFLIP]))
    return b"".join(parts)


# ---------------------------------------------------------------------
# Raw frame layout: sound sectors (tag byte last), optional palette
# sector, pixels in surface order zero-padded to 512.
# ---------------------------------------------------------------------

def raw_surface(width, height, surface="auto"):
    """(surface_width, column_major) for a raw picture. SystemExit on a
    shape the player would refuse (VID FMT?)."""
    width, height = int(width), int(height)
    if not (RAW_W_STEP <= width <= 320) or width % RAW_W_STEP:
        raise SystemExit(f"error: raw width must be 4-320 and a multiple of "
                         f"{RAW_W_STEP}, got {width}")
    if not (1 <= height <= 256):
        raise SystemExit(f"error: raw height must be 1-256, got {height}")
    if surface == "auto":
        sw = 256 if (width == 256 and height <= 192) else 320
    elif str(surface) in ("256", "320"):
        sw = int(surface)
    else:
        raise SystemExit(f"error: raw surface must be auto, 256 or 320, got {surface!r}")
    if sw == 256 and (width != 256 or height > 192):
        raise SystemExit(f"error: the 256 surface carries 256 x 1-192, got {width}x{height}")
    return sw, sw == 320


def raw_layout(width, height, surface_width):
    """Pixel geometry of a raw frame: bytes, 512 B sectors, pad bytes,
    column ends (gapped 320 surface), and the header frame cap."""
    pixel_bytes = int(width) * int(height)
    sectors = (pixel_bytes + 511) // 512
    columns = int(width) if (surface_width == 320 and int(height) != 256) else 0
    return dict(pixel_bytes=pixel_bytes, sectors=sectors,
                pad=sectors * 512 - pixel_bytes, columns=columns,
                cap_blocks=sectors + 1)


def raw_model_t(s_pix, s_snd, overhead_t, palette, k, transport_factor=1.0, stall=0.0):
    """Gate equation for one raw frame, in T, term by term (no frame-loop
    glue). k holds one form's constants: a, tb, tsnd, tf, tp; overhead_t is
    raw_frame_overhead (unarmed), priced at a. A k without "a" is the
    sitting 1b form (tb, ts, tsnd, tc, tf, tp; overhead_t = column ends) that
    tests/raw_fit.py still fits."""
    if "a" not in k:
        t = dict(byte_t=s_pix * 512 * k["tb"] * transport_factor, sector_t=s_pix * k["ts"],
                 snd_t=s_snd * k["tsnd"], col_t=overhead_t * k["tc"], frame_t=k["tf"],
                 pal_t=k["tp"] if palette else 0, stall_t=stall)
        return dict(total_t=sum(t.values()), **t)
    t = dict(
        byte_t=s_pix * 512 * k["tb"] * transport_factor,
        overhead_t=k["a"] * overhead_t,
        snd_t=s_snd * k["tsnd"],
        frame_t=k["tf"],
        pal_t=k["tp"] if palette else 0,
        stall_t=stall)
    return dict(total_t=sum(t.values()), **t)


def emit_raw_frame(sound_real, padded, flat_pixels, pal):
    """One raw frame: sound, $80 pad, tag byte (0 pixels only, 1 palette
    sector follows), optional 512 B palette, pixels zero-padded to 512."""
    if padded % 512 or len(sound_real) > padded - 1:
        raise ValueError(f"sound of {len(sound_real)} B does not fit {padded} B "
                         f"with a tag byte")
    if pal is not None and len(pal) != PAL_BLOCK_SIZE:
        raise ValueError(f"palette sector must be {PAL_BLOCK_SIZE} B, got {len(pal)}")
    out = bytearray(sound_real)
    out += bytes([SILENCE_U8]) * (padded - 1 - len(sound_real))
    out.append(RAW_TAG_PIXELS if pal is None else RAW_TAG_PALETTE)
    if pal is not None:
        out += pal
    px = (bytes(flat_pixels) if isinstance(flat_pixels, (bytes, bytearray))
          else np.asarray(flat_pixels, dtype=np.uint8).tobytes())
    out += px + bytes((-len(px)) % 512)
    return bytes(out)


def emit_sparse_section(sound_real, padded, kind, picture=b"", pal=None):
    """One sparse clip section (layout in nxv2sparse): sound, $80 pad, sector
    count, kind, then the palette sector (kind 1 only) and the picture, raw
    pixels or a sparse picture, zero-padded to 512."""
    sp = nxv2sparse
    if padded % 512 or padded - len(sound_real) < 3:
        raise ValueError(f"sound of {len(sound_real)} B leaves fewer than 3 pad bytes "
                         f"in {padded} B")
    if kind not in (sp.KIND_FULL, sp.KIND_FULL_PAL, sp.KIND_SPARSE, sp.KIND_NONE):
        raise ValueError(f"section kind must be 0-3, got {kind}")
    if (pal is not None) != (kind == sp.KIND_FULL_PAL):
        raise ValueError(f"a palette sector goes with kind 1 only (kind {kind})")
    if pal is not None and len(pal) != PAL_BLOCK_SIZE:
        raise ValueError(f"palette sector must be {PAL_BLOCK_SIZE} B, got {len(pal)}")
    px = (bytes(picture) if isinstance(picture, (bytes, bytearray))
          else np.asarray(picture, dtype=np.uint8).tobytes())
    if (len(px) == 0) != (kind == sp.KIND_NONE):
        raise ValueError(f"kind {kind} with a picture of {len(px)} B")
    px += bytes((-len(px)) % 512)
    count = len(px) // 512 + (pal is not None)
    if count > 255:
        raise ValueError(f"picture of {count} sectors, at most 255")
    out = bytearray(sound_real)
    out += bytes([SILENCE_U8]) * (padded - 2 - len(sound_real))
    out += bytes((count, kind))
    if pal is not None:
        out += pal
    out += px
    return bytes(out)


# ---------------------------------------------------------------------
# BuildReport (T1 step 7)
# ---------------------------------------------------------------------

@dataclass
class BuildReport:
    mode: str
    shape: tuple
    fps: float
    frames: int
    mean_psnr: float
    worst_psnr: float
    total_bytes: int
    seconds_per_mb: float
    keyframes: int
    degradation_events: int
    staleness_events: int = 0
    binding_budget_histogram: dict = field(default_factory=dict)
    stream_checked: bool = False        # True when the supply gate applied
    stream_utilization: float = 0.0     # (busy + SD)/period, mean-rate
    stream_busy_ms: float = 0.0
    stream_sd_ms: float = 0.0
    stream_pump_ms: float = 0.0
    stream_demand_kbs: float = 0.0
    # Delta-starvation diagnostics (report-only, see starvation_stats).
    # Streaming encodes only - the direct-serve preset is all-literal,
    # it has no deltas to starve, and leaves these at their zero
    # defaults so both modes carry the same key set.
    delta_frames: int = 0
    budget_bound_frames: int = 0
    bound_fraction: float = 0.0
    burst_window_frames: int = 0        # sliding window length, frames
    burst_peak_fraction: float = 0.0    # peak window's bound fraction
    burst_peak_frame: int = None        # that window's first frame index
    delta_psnr_p10: float = 0.0
    starvation_warned: bool = False     # RETIRED verdict, NOT a quality
                                        # judgement - see starvation_warns()
    # SP17 T1 auto-budget: the budget this encode actually ran at, and
    # how it was arrived at. stream_budget is authoritative whether it
    # came from the author or from the search; auto_budget_probes is 0
    # for an explicit budget (no search ran).
    stream_budget: float = 1.0
    auto_budget: bool = False           # True = derived, not author-set
    auto_budget_target: float = 0.0     # the target the search aimed at
    auto_budget_probes: int = 0         # encode passes the search spent
    # Sparse clips (sparse_timeline); zero in every other mode.
    sparse_avg_fps: float = 0.0         # pictures shown a second of clip
    sparse_on_time: float = 0.0         # share of shown, not forced, pictures painted by their due time
    sparse_left_out: int = 0            # source frames left out (kind 3)
    sparse_forced_full: int = 0         # full pictures at the clip start and after cuts
    sparse_worst_late: float = 0.0      # worst switch lateness, periods
    sparse_sound: str = ""              # "stereo" or "mono"
    sparse_hold: str = ""               # "hidden" or "previous"
    sparse_direct: int = 0              # switches by CPU write
    sparse_copper: int = 0              # switches by copper at the next window
    sparse_next_window: int = 0         # switches by copper a window later (same window)
    sparse_screen_waits: int = 0        # pictures that waited for the previous switch
    sparse_palette_waits: int = 0       # paints that waited for a palette switch
    sparse_late: int = 0                # pictures painted past their due point, every picture
    # Route choice (encode route=): written route, whether the encoder changed
    # the resolved route, the uncompressed best-fit rate it compared with.
    route: str = ""                     # "sparse", "allfull" or "raw"
    route_fallback: bool = False
    uncompressed_fps: float = None
    route_reason: str = None            # fallback written on "rate" or "on_time"; "fps": kept, warned


def _sparse_report_keys(report):
    """The sparse and route report keys, for the modes whose JSON is written by hand."""
    return {k: getattr(report, k) for k in (
        "sparse_avg_fps", "sparse_on_time", "sparse_left_out", "sparse_forced_full",
        "sparse_worst_late", "sparse_sound", "sparse_hold", "sparse_direct", "sparse_copper",
        "sparse_next_window", "sparse_screen_waits", "sparse_palette_waits", "sparse_late",
        "route", "route_fallback", "uncompressed_fps", "route_reason")}


# ---------------------------------------------------------------------
# Shape presets + free-height (--aspect) derivation (T1 step 8)
# ---------------------------------------------------------------------

# Fixed shipped presets (literal, per the plan doc's own table).
PRESETS = {
    "full": (320, 256),
    "16:9": (320, 192),
    "scope": (320, 144),
    "classic": (256, 192),
    "classic-wide": (256, 144),
}

# Pixel-aspect correction: both Layer 2 modes (256 and 320 wide) share one
# pixel shape, 16:15 on a 4:3 display - displayed aspect = (w/h) * this.
# 256x192 shows about 1.42:1, 256x144 about 1.90:1.
PIXEL_ASPECT_CORRECTION = 1.067
# The exact pixel shape; the crop uses it (1.067 above sets stored heights only).
PIXEL_ASPECT = Fraction(16, 15)


def derive_free_height(width, display_aspect):
    """Free-height derivation for --aspect: given a Layer 2 width (256
    or 320) and a desired DISPLAYED aspect ratio (w/h, standard square-
    pixel notation, e.g. 2.35 for cinema scope), returns the integer
    pixel height whose corrected aspect matches. width must be 256 or
    320 (the only two Layer 2 shapes); the result is clamped to that
    width's actual Layer 2 line count (192 for 256-wide mode-0, 256 for
    320-wide mode-1 - see MAX_HEIGHT_BY_WIDTH)."""
    if width not in CODE_BY_WIDTH:
        raise ValueError(f"width must be 256 or 320, got {width}")
    h = int(round(width * PIXEL_ASPECT_CORRECTION / float(display_aspect)))
    max_height = MAX_HEIGHT_BY_WIDTH[width]
    return max(1, min(max_height, h))


def display_aspect(width, height):
    """Displayed w/h of a width x height picture (one pixel shape at every width)."""
    return width * PIXEL_ASPECT_CORRECTION / height


def free_height(width, display_aspect):
    """(height, clamped) for a picture `width` wide (4-320) shown at
    display_aspect: derive_free_height at 256 and 320, 256 lines at any other
    width. clamped: the ratio asked for a taller picture than fits."""
    limit = MAX_HEIGHT_BY_WIDTH.get(width, 256)
    h = int(round(width * PIXEL_ASPECT_CORRECTION / float(display_aspect)))
    return max(1, min(limit, h)), h > limit


def resolve_shape(shape):
    """shape: a preset name, an explicit (width, height) tuple, or
    None (default: 'full', 320x256)."""
    if shape is None:
        return PRESETS["full"]
    if isinstance(shape, str):
        if shape not in PRESETS:
            raise ValueError(f"unknown shape preset {shape!r} - choose one of "
                              f"{sorted(PRESETS)} or an explicit (width, height)")
        return PRESETS[shape]
    width, height = shape
    if width not in CODE_BY_WIDTH:
        raise ValueError(f"width must be 256 or 320, got {width}")
    max_height = MAX_HEIGHT_BY_WIDTH[width]
    if not (1 <= height <= max_height):
        raise ValueError(f"height must be 1-{max_height} for width {width} "
                          f"(Layer 2 mode-{CODE_BY_WIDTH[width]} has {max_height} lines), got {height}")
    return int(width), int(height)


# ---------------------------------------------------------------------
# Audio layout (unchanged from v1's own derivation - same rates, same
# round(rate/fps) samples-per-frame rule) + the NXV PLAYER BOUND
# (SP17 T10, circular feed): the player's audio feed is ONE circular
# ring in the session's audio bank (NXV_AUD_RING, src/nextdaad.inc) -
# the ISR's read pointer free-runs around it and the frame loop writes
# behind it, so capacity per frame is the WHOLE ring minus a small
# writer guard, not one fixed half. The open path rejects any header
# declaring more than AUD_FRAME_MAX real audio bytes/frame
# ("VID FMT?"). The wire format itself allows more - this is a player
# capability bound, enforced HERE so a doomed encode fails at encode
# time with a named remedy instead of building a file that refuses to
# play.
#
# Derivation of the bound and the fps floors:
#   AUD_RING      = 8192  - the WHOLE audio bank (2026-08-02). It sat
#                           at 2560 (what the pre-T10 double buffer
#                           had occupied) while the bank had always
#                           been an exclusive 8 KB pool page, so 5632
#                           bytes were allocated and idle. See the
#                           LOW-FPS PACE CONTENTION block: the
#                           room-limited feed it prices is exactly
#                           what those bytes now buy back.
#   AUD_GUARD     = 16    - the writer keeps 16 bytes clear of the
#                           read pointer. REQUIRED minimum is one
#                           stereo pair (2 bytes): the player ISR's
#                           (ix+0)/(ix+1) pair fetch is not atomic
#                           against the writer's byte stores. The
#                           room computation's read-pointer snapshot
#                           only goes stale in the SAFE direction
#                           (the reader advances, so true room only
#                           grows), so 16 is a deliberate 8x safety
#                           margin, stated conservative.
#   AUD_FRAME_MAX = 3072  - NOT ring-guard (which is 8176). The bound
#                           stopped being what the RING limits and
#                           became what the player's streaming and
#                           direct gates admit: both compute the
#                           per-frame block need as an 8-bit
#                           `cap + apad + 1`, and the streaming
#                           ring-fit test adds `apad + 2` on top of
#                           that, so with the header's own cap at its
#                           documented maximum (NXV2_STRM_CAP_MAX =
#                           240) they stay inside a byte if and only
#                           if apad <= 6 blocks - i.e. iff the PADDED
#                           audio section is <= 3072 B. Those adds
#                           carry "<= 247: no carry possible" in
#                           video.asm and have exactly zero headroom,
#                           so the declarable bound is pinned to them
#                           rather than widened: at 8176 a legal
#                           header would give apad 16 and wrap the
#                           byte (240 + 16 + 1 = 257).
# CONTENTION-FREE BY CONSTRUCTION: 2 x 3072 = 6144 <= 8176, so every
# legal file's next-frame feed completes in the player's single
# post-present pump with 2032 bytes to spare - see pace_trickle_frac,
# which is now identically zero for anything that can be encoded.
# Floor (min_fps_for, same formula as before): samples <= smax
# requires rate/fps < smax + 0.5, i.e. fps > rate/(smax + 0.5) with
# smax = AUD_FRAME_MAX // 2:
#   15625 / 1536.5 = 10.1692... -> fps >= 10.17
# (pre-T10: 1280 -> 24.40; at the 2560-byte ring: 2544 -> 12.28.)
# 320x256@12.5 (2500 B/frame) and native 24 fps (1302 B/frame) stay
# legal.
# LEGALITY ONLY changes: any previously legal fps lays out
# byte-identically (same rate/samples/real/padded - the bound is a
# comparison, not an operand of the layout arithmetic), so the AUDIO
# PAYLOAD of every existing encode is bit-for-bit unaffected.
# ---------------------------------------------------------------------

AUD_RING = 8192       # matches NXV_AUD_RING - the circular feed ring
AUD_GUARD = 16        # matches NXV_AUD_GUARD - writer guard bytes
AUD_FRAME_MAX = 3072  # matches NXV_AUD_FRAME_MAX - pinned by the
                      # player's 8-bit block arithmetic, NOT by the
                      # ring (see the derivation above)
assert 2 * AUD_FRAME_MAX <= AUD_RING - AUD_GUARD


def min_fps_for():
    """Lowest fps whose round(RATE_STEREO/fps)*2 fits AUD_FRAME_MAX:
    samples <= smax requires rate/fps < smax + 0.5, i.e.
    fps > rate/(smax + 0.5), with smax = AUD_FRAME_MAX // 2. ~10.17
    (T10 circular feed at the whole-bank ring; the 2560-byte ring gave
    12.28 and the pre-T10 half-buffers 24.40). Took a `channels`
    argument until 2026-08-03 - mono's floor was 7.60."""
    return RATE_STEREO / (AUD_FRAME_MAX // 2 + 0.5)


def audio_layout(fps, channels=2, raw=False):
    """Audio layout for one frame: (rate, samples, real, padded).

    channels is retained because the layout arithmetic genuinely uses
    it (real = samples * channels) and because it is a frozen header
    field - 2 unless raw, where 1 is also carried. raw pads to
    (real // 512 + 1) * 512 so a tag byte always follows the sound."""
    from fractions import Fraction
    if channels != 2 and not (raw and channels == 1):
        raise ValueError(f"channels must be 2 (1 only for raw), got {channels}")
    rate = RATE_STEREO
    exact = Fraction(rate) / Fraction(fps).limit_denominator(1000)
    samples = int(exact + Fraction(1, 2))
    real = samples * channels
    if real > AUD_FRAME_MAX:
        import math as _math
        raise SystemExit(
            f"error: {float(fps):g} fps is below the lowest rate the player can play: a "
            f"frame's sound would take {real} bytes, over the player's per-frame audio bound "
            f"of {AUD_FRAME_MAX} bytes. The lowest playable rate is "
            f"{_math.ceil(min_fps_for() * 100) / 100:.2f} fps; raise --fps.")
    return rate, samples, real, audio_pad_bytes(real, raw)


def audio_pad_bytes(real, raw=False):
    """Padded sound section for real bytes a frame: the next 512 multiple,
    or for raw (real // 512 + 1) * 512 so the tag byte always fits."""
    return (real // 512 + 1) * 512 if raw else ((real + 511) // 512) * 512


SILENCE_U8 = 128


# ---------------------------------------------------------------------
# Encoder pipeline (T1 steps 4-7 wired together) + top-level encode()
# entry point (T1 step 8).
# ---------------------------------------------------------------------

def _duration_note(duration, nframes, fps):
    """A note when the source ends before --duration (ffmpeg -t stops at the end)."""
    try:
        parts = [float(p) for p in str(duration).split(":")]
    except ValueError:
        return
    asked = sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
    got = nframes / float(fps)
    if got < asked - 1.0 / float(fps):
        print(f"  note: --duration {duration} runs past the end of the source; the clip is "
              f"{got:.2f} seconds long")


def _extract_source(src_path, width, height, fps, start, duration, ffmpeg, dither,
                    dither_mode=None, retime=None, prefilter=None,
                    raw=False, channels=2, ceilings=None, reuse=None):
    """ceilings: compute po_ceil/po_ceil_lm (None = not raw).
    reuse: an earlier result for the same source and picture settings; only
    the sound is extracted again and the frames and ceilings are shared.
    Extracts (orig (N,H,W,3) uint8 RGB frames, po_ceil, chg,
    audio_bytes, channels, rate) from a source file, reusing videnc.py's
    own ffmpeg plumbing (probe/crop/extract) - the canonical location
    for that logic per the kit's own docstring. Imported lazily to
    avoid a module-load cycle (videnc.py imports nxv2enc at top level).
    dither: the dither amplitude (0.0-1.0, None/legacy-bool ->
    DITHER_AMP_DEFAULT); dither_mode: "mixture" or "offset" - po_ceil
    must be measured at the encode's own amplitude AND mode or the
    drift triggers compare across spaces. retime: how to resample the
    source in TIME when its own rate differs from fps (videnc.
    RETIME_MODES, None = the blended default) - the source rate comes
    off the SAME banner probe as the dimensions, so detection is free."""
    import videnc as _videnc

    dither_amp = _dither_amp(dither)
    dither_mode = _dither_mode(dither_mode)

    input_path = Path(src_path)
    if not input_path.exists():
        raise SystemExit(f"error: input not found: {input_path}")
    ffmpeg_path = Path(ffmpeg) if ffmpeg else _videnc.DEFAULT_FFMPEG
    if not ffmpeg_path.exists():
        raise SystemExit(f"error: ffmpeg not found at {ffmpeg_path}")

    probe_stderr = _videnc._probe_stderr(ffmpeg_path, input_path)
    src_w, src_h = _videnc.probe_dimensions(ffmpeg_path, input_path, stderr=probe_stderr)
    has_audio = _videnc.probe_has_audio(ffmpeg_path, input_path, stderr=probe_stderr)
    crop = _videnc.compute_center_crop(src_w, src_h, width, height,
                                       _videnc.probe_sample_aspect(ffmpeg_path, input_path,
                                                                   stderr=probe_stderr))
    from fractions import Fraction
    fps_frac = fps if isinstance(fps, Fraction) else Fraction(fps).limit_denominator(1000)
    # channels is 2 except a raw clip, which may carry 1; at 2 a mono
    # SOURCE is upmixed by ffmpeg's -ac 2 in videnc.extract_audio
    # Lay out the audio FIRST: the player-bound guard (real
    # bytes/frame <= AUD_FRAME_MAX) rejects a doomed fps
    # before the slow ffmpeg extraction, not after.
    rate, samples_per_frame, abytes_real, abytes_pad = audio_layout(
        fps_frac, channels, raw=raw)
    # SP17 T0: resample in TIME to the target rate when the source is not
    # already at it. Free to detect (same banner as the dimensions above),
    # and a source already at the target takes no filter at all - so a 25p
    # source encodes to exactly the bytes it did before retiming existed.
    if reuse is None:
        src_fps = _videnc.probe_source_fps(ffmpeg_path, input_path, stderr=probe_stderr)
        stages, retime_line = _videnc.retime_plan(src_fps, fps_frac, width, height,
                                                   mode=retime)
        print(retime_line)
        # W4 --prefilter (opt-in, default OFF = filter chain untouched):
        # light temporal denoise at SOURCE resolution, before any scaling,
        # so grain is removed while its full-resolution structure is still
        # separable from content. A measured option for the sitting, not a
        # default (see videnc --prefilter's own help text).
        if prefilter:
            stages = [prefilter] + list(stages)
            print(f"  prefilter: {prefilter} (before scale/retime)")
        video_bytes, nframes = _videnc.extract_video(
            ffmpeg_path, input_path, start, duration, width, height, fps_frac,
            crop=crop, stages=stages)
        if nframes == 0:
            raise SystemExit("error: no frames decoded - check input/--start/--duration")
        if duration:
            _duration_note(duration, nframes, fps_frac)
    else:
        nframes = reuse["nframes"]
    needed = nframes * abytes_real
    if not has_audio:
        # Source has no audio stream at all (both SP15 research demo
        # clips, Sintel_1080_10s_30MB.mp4 and Big_Buck_Bunny_1080_10s_
        # 30MB.mp4, are video-only) - skip the doomed extraction (and
        # the raw ffmpeg stderr it would print on the way down) and go
        # straight to silence.
        print("note: source has no audio stream - encoding with silence",
              file=sys.stderr)
        audio_bytes = b""
    else:
        try:
            audio_bytes = _videnc.extract_audio(ffmpeg_path, input_path, start, duration,
                                                 channels, rate)
        except SystemExit:
            # Extraction failed even though a stream was reported -
            # genuinely anomalous; let the raw ffmpeg stderr through
            # and still fall back to silence rather than failing the
            # encode outright.
            audio_bytes = b""
    if len(audio_bytes) < needed:
        audio_bytes = audio_bytes + bytes([SILENCE_U8]) * (needed - len(audio_bytes))
    elif len(audio_bytes) > needed:
        audio_bytes = audio_bytes[:needed]

    if reuse is not None:
        out = dict(reuse, audio_bytes=audio_bytes, channels=channels, rate=rate,
                   abytes_real=abytes_real, abytes_pad=abytes_pad)
        return out
    orig = np.frombuffer(video_bytes, dtype=np.uint8).reshape(nframes, height, width, 3)
    # po_ceil: per-frame quality ceiling in DISPLAY space (palette-
    # collapse fix - the old 24-bit ADAPTIVE reference over-stated the
    # ceiling by the whole lattice truncation, so drift never saw it;
    # the legacy --dither/FS reference flag is subsumed: ordered
    # dithering into the lattice is now integral to the pipeline, and
    # --dither instead sets its amplitude - see _dither_amp).
    # Only the delta route reads the ceilings (drift and deficit triggers).
    if ceilings is None:
        ceilings = not raw
    chg = np.zeros(nframes)
    if ceilings:
        po_ceil = np.empty(nframes)
        po_ceil_lm = np.empty(nframes)   # 4x4 local-mean ceiling (W4 trigger
    for i in range(nframes):             # re-base) - same decode, second space
        if ceilings:
            po_ceil[i], po_ceil_lm[i] = display_ceilings(
                orig[i], amplitude=dither_amp, mode=dither_mode)
        if i:
            d = np.abs(orig[i].astype(np.int16) - orig[i - 1].astype(np.int16)).max(axis=2)
            chg[i] = float((d > 10).mean())
    out = dict(orig=orig, chg=chg, audio_bytes=audio_bytes, channels=channels, rate=rate,
               abytes_real=abytes_real, abytes_pad=abytes_pad, nframes=nframes)
    if ceilings:
        out.update(po_ceil=po_ceil, po_ceil_lm=po_ceil_lm)
    return out


# ---------------------------------------------------------------------
# Motion-locked dither phase helper (SP17 T5a residue, KEPT). The
# offset-copy coding it was built for was withdrawn on 2026-08-02,
# but the phase-locked dither identity it pins is a property of
# ordered_dither/dither_plan and stays selftest-pinned: phase (0,0)
# is byte-identical to the shipped dither, which is what makes the
# default path provably unmoved.
# ---------------------------------------------------------------------

def _shift_clamp2d(a, dy, dx):
    """Edge-clamped integer shift of an (H,W[,C]) array: content moves
    by (+dy, +dx). The Wave 0 shift_clamp, ported."""
    if dy == 0 and dx == 0:
        return a
    h, w = a.shape[:2]
    ys = np.clip(np.arange(h) - dy, 0, h - 1)
    xs = np.clip(np.arange(w) - dx, 0, w - 1)
    return a[ys][:, xs]


def predicted_streamed(nframes, raw, cap_bytes, fps, abytes_pad=None):
    """False only when the clip provably loads resident: every frame at its
    largest payload (a delta frame at cap_bytes, or a keyframe chunk
    painting the whole surface with KSTART and PAL) still fits
    STREAM_RESIDENT_POOL_B. Pricing a resident clip as streamed over-prices
    it by the glue difference and the streamed seam term."""
    if abytes_pad is None:
        abytes_pad = _default_abytes_pad(fps)
    largest = max(int(cap_bytes) + 1, sum(nxv2path.op_bytes(op, n)
                                          for op, n in _kf_chunk_ops(int(raw), True, True)))
    total = HEADER_SIZE + int(nframes) * (int(abytes_pad) + (largest + 511) // 512 * 512)
    return total > STREAM_RESIDENT_POOL_B


def encode_clip(orig, chg, po_ceil, width, height, fps, cap_bytes_frac=0.65,
                budget_scale=1.0, merge_gaps=True, hysteresis=True,
                staleness_refresh=True, return_surfaces=False,
                dither_amp=None, dither_mode=None, tile_slack=None,
                po_ceil_lm=None, abytes_pad=None,
                kf_cadence_s=None, streamed=None):
    """Runs the full content-triggered-keyframe + dual-budget delta
    encoder over an already-extracted frame stack. Returns a dict:
    payloads (list[bytes], one per emitted frame - a multi-chunk
    keyframe contributes multiple entries), kf_span_ranges (list of
    (start_frame, end_frame_inclusive) for validation), decoded (list
    of (H,W,3) uint8 arrays, the encoder's own verification decode),
    per_frame stats (bytes/psnr/mode/binding), scene_cuts.

    This is the pure numpy/PIL pipeline stage (T1 steps 3-6) - no file
    I/O, no header. encode() below wraps this with header/container
    writing and the BuildReport.

    streamed: the delivery every frame is priced for (glue and the
    streamed seam term). None derives it: streamed unless every frame at
    its largest payload still fits STREAM_RESIDENT_POOL_B (a file's size is
    unknown until it is encoded). The result carries the value used."""
    N, H, W, _ = orig.shape
    assert (H, W) == (height, width)
    raw = H * W
    column_major = (width == 320)
    dither_amp = _dither_amp(dither_amp)   # caller's po_ceil must be
    dither_mode = _dither_mode(dither_mode)   # measured at this same
    # amplitude AND mode (encode() threads one pair to both
    # _extract_source and here)
    # W4 trigger re-base: the drift/staleness comparisons live in 4x4
    # local-mean space. A caller that did not thread po_ceil_lm (tests,
    # standalone tooling) gets it derived here from the same per-frame
    # fresh-palette decode _extract_source uses.
    if po_ceil_lm is None:
        po_ceil_lm = np.empty(N)
        for _i in range(N):
            po_ceil_lm[_i] = display_ceilings(
                orig[_i], amplitude=dither_amp, mode=dither_mode)[1]
    # budget_scale (--stream-budget) scales BOTH delta caps - the
    # streaming-supply operating-point lever. Keyframe span chunks are
    # deliberately NOT budget-scaled (shrinking them with the budget
    # just multiplies span length on encodes that never had a wire
    # problem) - instead every chunk frame is bounded by the T2 peak
    # pacing rule (KF_SPAN_PEAK_UTIL), which is budget-independent.
    refract = max(1, int(round(fps / 2)))
    cap_bytes = int(cap_bytes_frac * budget_scale * raw)
    # The T2 peak WIRE bound applies to DELTA frames as well: a byte cap
    # above the per-frame wire ceiling could emit a delta frame that no
    # budget rung can fetch inside the period (reachable at budget ~1.0
    # on the 320x256 shape, where 0.65 x raw = 53 KB of payload against
    # a ~41 KB wire period). Delta decode-T is already capped by
    # `usable`, so only the wire term is bounded here - the kf chunks
    # above carry the full supply bound instead because their decode is
    # not otherwise capped per frame.
    cap_bytes = min(cap_bytes, frame_wire_cap_bytes(fps, abytes_pad))
    if streamed is None:
        streamed = predicted_streamed(N, raw, cap_bytes, fps, abytes_pad)
    streamed = bool(streamed)
    usable = usable_budget_t(fps, width, height, streamed) * budget_scale
    # payload file offsets as encode() packs them (header, then audio pad and
    # 512-padded payload per frame); a streamed loop pass shifts the seam
    # phase by an amount known only at run time, which is not priced
    apad = _default_abytes_pad(fps) if abytes_pad is None else int(abytes_pad)
    file_pos = HEADER_SIZE
    # keyframe cadence (W4 item 2): frames per window; 0/None disables
    kf_cadence_s = KF_CADENCE_S_DEFAULT if kf_cadence_s is None else float(kf_cadence_s)
    cadence_frames = int(round(kf_cadence_s * fps)) if kf_cadence_s > 0 else 0
    hyst_eps = HYSTERESIS_EPS if hysteresis else None
    # Region-coherent tile size: a band of TILE_BAND rows (mode-0) / columns
    # (mode-1) is contiguous in paint order, so shortfall lags coherent
    # horizontal/vertical strips. That band is the COARSEST rung of the
    # adaptive ladder - encode_delta picks a finer granularity per bound
    # frame whenever a finer one is free in bytes AND in supply, and
    # actually improves the picture (see the ADAPTIVE TILE LADDER block).
    tile_px = default_tile_px(raw, width=width, height=height, column_major=column_major)
    tile_ladder = tile_ladder_for(tile_px)
    # The ladder is priced with the SUPPLY GATE's own prices, so a finer
    # rung can never buy granularity with the decode time the auto-budget
    # search would otherwise have spent on wire bytes.
    supply_px = supply_price(width, height)
    # tile_slack is the ALREADY-RESOLVED relative supply allowance (the
    # opt-in --tile-slack knob, converted out of headroom units by
    # tile_slack_rel() at the one place that knows the budget target -
    # encode()). None/0.0 is the default and is the supply-neutral rule.
    tile_slack = TILE_SUPPLY_SLACK if tile_slack is None else float(tile_slack)

    scene_cuts = detect_scene_cuts(chg)
    # W5 rolling refresh (the cadence path - see the ROLLING REFRESH
    # block): per-frame forced-clean quota sized so the slice's
    # worst-case literal bytes claim at most KF_ROLL_SHARE of the
    # frame's own delta byte cap - the roll is priced INSIDE the
    # existing caps, so a lower budget stretches the window (longer
    # nominal N), never the rate.
    roll_quota = max(1, int(KF_ROLL_SHARE * cap_bytes))
    roll_nominal = -(-raw // roll_quota)   # ceil(raw / quota) frames

    # Palette-collapse fix: all quantization TARGETS are DITHERED
    # (position-deterministic - quiet content dithers identically every
    # frame, so this feeds no churn to the delta coder); PSNR/staleness
    # are still measured against the true source. Dithered PER-FRAME
    # inside the loop below, through dither_quantize (review minor,
    # 2026-07-27: a precomputed (N,H,W,3) stack doubled encode_clip's
    # peak RAM against the already-resident `orig` stack). SP17
    # Yliluoma wave: the mixture plan depends on the PALETTE as well as
    # the frame, so the drift probe (held palette), the emission
    # (held palette) and the keyframe chunk (fresh palette) each ask
    # dither_quantize for their own - _PLAN_LRU keeps the repeats free.

    payloads = []
    kf_span_ranges = []
    per_frame = {"bytes": [], "psnr": [], "mode": [], "binding": [], "drift": [],
                 "drift_lm": [], "deficit_lm": [],   # W4 lm trigger diagnostics
                 "t": [],   # modeled decode T/frame (streaming supply check)
                 "offset": []}   # payload file offset each frame was priced at
    decoded = []
    surfaces = []   # (return_surfaces) per-frame index surface the encoder
                     # believes is on screen - for the decode-vs-bookkeeping
                     # byte-identity invariant (stride/merge-bug guard)

    held_pal = None
    prev_flat = None
    kf_chunks = []       # remaining (start, len, first) chunks of the active span
    kf_pal = None
    staging = None
    last_kf_end = -10_000
    # W5 rolling-refresh state (the cadence path)
    last_roll_end = -10_000
    roll_pending = None   # bool[raw]: positions still owed a forced clean
    roll_start_frame = None
    roll_events = 0
    roll_frames = 0
    roll_windows = []     # completed (start_frame, end_frame) windows
    span_start_frame = None
    kf_events = 0
    staleness_events = 0
    kf_triggers = {}
    age = np.zeros(raw, dtype=np.float32)   # per-pixel un-updated-wrong age
    kf_span_clamped = False   # True while the active span's chunk plan was
                               # clamped to fit the clip's remaining frames
                               # (finding 2) - marks its chunk-frames' mode

    for i in range(N):
        payload_at = file_pos + apad
        start_kf = False
        trigger = None
        drift_for_stats = None   # T1 step 5: recorded for plain delta frames
        drift_lm_stats = None    # W4: lm-space trigger diagnostics for
        deficit_lm_stats = None  # plain delta frames
        if kf_chunks:
            pass  # mid-span: keep painting the hidden surface
        elif held_pal is None:
            start_kf, trigger = True, "start"
        else:
            # Drift measures HELD-PALETTE STALENESS (best achievable vs the
            # frame's own ideal), so it must use the non-sticky nearest-
            # colour quantize - applying hysteresis here would conflate
            # index stickiness with palette drift and thrash the keyframe
            # trigger (freeze-drift). Emission below re-quantizes with
            # hysteresis; the trigger stays clean.
            fresh_idx, target_dec = dither_quantize(orig[i], held_pal,
                                                    dither_amp, dither_mode)
            drift = po_ceil[i] - psnr(orig[i], target_dec)
            drift_for_stats = drift
            # W4 re-base: held-palette fit loss in 4x4 local-mean space
            # - the metric the dither grain cannot mask (the per-pixel
            # drift above stays for the dissolve gate and diagnostics).
            drift_lm = po_ceil_lm[i] - psnr_lm(orig[i], target_dec)
            drift_lm_stats = drift_lm
            in_refract = (i - last_kf_end) <= refract
            ct = CUT_T_REFRACT if in_refract else CUT_T
            dt = DRIFT_LM_T_REFRACT if in_refract else DRIFT_LM_T
            # Staleness of the ACTUAL decoded screen (held_pal[prev_flat]) vs
            # this source - the accumulated decoded error the drift trigger is
            # blind to (it only sees palette FIT). dec_now = current screen;
            # decoded_deficit = how far below the frame's own ceiling it sits;
            # wrong_frac = the AREA that is wrong (whole-frame vs local).
            # wrong_frac compares the screen against the ACHIEVABLE target
            # (both lattice-decoded) rather than the raw source - against the
            # source, deliberate dither displacement would count as wrong and
            # saturate the area gate (palette-collapse fix).
            dec_now = unflatten_frame(held_pal[prev_flat], height, width, column_major)
            decoded_deficit = po_ceil[i] - psnr(orig[i], dec_now)
            # W4 re-base: the ACCUMULATED decoded error in local-mean
            # space. The per-pixel deficit above is structurally pinned
            # at/below zero by the dither displacement (measured -1.21
            # dB mean on the owner's pan) and could never cross a +3 dB
            # bar; the lm deficit is the error that actually grows.
            deficit_lm = po_ceil_lm[i] - psnr_lm(orig[i], dec_now)
            deficit_lm_stats = deficit_lm
            d_now = np.abs(target_dec.astype(np.int16) - dec_now.astype(np.int16)).max(axis=2)
            wrong_frac = float((d_now > 12).mean())
            # Dissolve/pan: sustained elevated change WITHOUT an impulse, WITH
            # the held palette losing fit (drift up) - a scene transition. The
            # palette-drift gate excludes palette-stable whole-frame drift
            # (Jellyfish) so it does not thrash keyframes. Route through the
            # keyframe span (atomic flip) so a transition never shows a
            # half-repaired seam/ghost.
            w0 = max(1, i - DISSOLVE_WINDOW + 1)
            sustained_chg = float(np.mean(chg[w0:i + 1]))
            if _is_cut_at(chg, i, ct):
                start_kf, trigger = True, "cut"
            elif (staleness_refresh and not in_refract
                  and sustained_chg > DISSOLVE_CHG_T and drift > DISSOLVE_DRIFT_T):
                start_kf, trigger = True, "dissolve"
            elif (staleness_refresh and not in_refract
                  and deficit_lm > STALE_LM_DB and wrong_frac > WHOLE_FRAME_FRAC):
                # WHOLE-FRAME accumulated error -> atomic keyframe, not the
                # incremental in-place repair (which would seam). Local
                # staleness (small wrong_frac) is left to the aging + tile
                # schedule to refresh coherently in the delta path.
                start_kf, trigger = True, "staleness"
                staleness_events += 1
            elif drift_lm > dt:
                start_kf, trigger = True, "drift"
            elif (cadence_frames and roll_pending is None
                  and (i - max(last_kf_end, last_roll_end)) >= cadence_frames
                  and roll_nominal <= N - i):
                # W5 cadence ROLLING REFRESH (owner-ruled 2026-08-02):
                # no natural keyframe inside the window -> forced-clean
                # coverage spread across ordinary delta frames instead
                # of the W4 keyframe span, whose paced repaint HELD the
                # visible picture (the mid-clip pause owner silicon
                # saw). Trigger-forced keyframes above stay real
                # keyframes. Suppressed when the remaining clip cannot
                # hold a nominal window (the span's own tail guard).
                roll_pending = np.ones(raw, dtype=bool)
                roll_start_frame = i
                roll_events += 1

        if start_kf:
            scene_end = next((c for c in scene_cuts if c > i), N)
            kf_pal = scene_palette(orig, i, scene_end, amplitude=dither_amp,
                                   mode=dither_mode)
            planned = plan_kf_chunks(raw, fps, width, height, apad, streamed, payload_at)
            # Cut lookahead: if this span would take >1 chunk AND the
            # very next frame independently looks like a hard cut too,
            # defer starting the span to i+1 instead - avoids composing
            # a mixed-scene frame on the hidden surface.
            if len(planned) > 1 and prev_flat is not None and _is_cut_at(chg, i + 1, CUT_T):
                prev_idx = unflatten_frame(prev_flat, height, width, column_major)
                target_idx, target_dec = dither_quantize(
                    orig[i], held_pal, dither_amp, dither_mode,
                    prev_idx=prev_idx, hysteresis_eps=hyst_eps)
                tflat = flatten_frame(target_idx, column_major)
                prev_dec_flat = held_pal[prev_flat].astype(np.float32)
                targ_dec_flat = held_pal[tflat].astype(np.float32)
                err2 = np.sum((targ_dec_flat - prev_dec_flat) ** 2, axis=1)
                gcls, gstarts, glens, b, t, mode, binding, payload = encode_delta(
                    tflat, err2, cap_bytes, usable,
                    surface_flat=prev_flat, merge_gaps=merge_gaps,
                    tile_px=tile_px, tile_ladder=tile_ladder,
                    supply_px=supply_px, supply_slack=tile_slack,
                    width=width, height=height, streamed=streamed, src_offset=payload_at)
                prev_flat = np.where(_mask_from_segments(gcls, gstarts, glens, raw), tflat, prev_flat)
                dec_img = unflatten_frame(held_pal[prev_flat], height, width, column_major).astype(np.uint8)
                payloads.append(payload)
                per_frame["offset"].append(payload_at)
                file_pos = payload_at + -(-len(payload) // BLOCK_B) * BLOCK_B
                per_frame["bytes"].append(b)
                per_frame["psnr"].append(psnr(orig[i], dec_img))
                per_frame["mode"].append(mode + ":deferred_kf")
                per_frame["binding"].append(binding)
                per_frame["drift"].append(float("nan"))
                per_frame["drift_lm"].append(float("nan"))
                per_frame["deficit_lm"].append(float("nan"))
                per_frame["t"].append(t)
                decoded.append(dec_img)
                if return_surfaces:
                    surfaces.append(unflatten_frame(prev_flat, height, width, column_major).copy())
                continue

            # Finding 2: a content-triggered keyframe firing too close
            # to the clip's end must not plan more chunks than there
            # are source frames left to hold them - the KFLIP chunk
            # would never emit, leaving an unterminated KSTART span
            # (validate() flags it, decode() raises). Clamp the plan to
            # fit the remaining frames by raising the per-chunk budget
            # so the span completes on the clip's final frame (the
            # T-budget cap may be exceeded on those final frames -
            # recorded below as a degradation event); if even a single-
            # frame span cannot fit (no frames remain), suppress the
            # trigger instead and ride the held palette to the end.
            remaining_frames = N - i
            kf_span_clamped = False
            if len(planned) > remaining_frames:
                if remaining_frames >= 1:
                    planned = _clamp_kf_chunks_to_frames(raw, remaining_frames)
                    kf_span_clamped = True
                else:
                    planned = []
                if not planned:
                    start_kf = False

        if start_kf:
            kf_chunks = planned
            kf_events += 1
            kf_triggers[trigger] = kf_triggers.get(trigger, 0) + 1
            span_start_frame = i
            if roll_pending is not None:
                # a real keyframe repaints the whole surface - the
                # in-flight roll is moot and the cadence clock restarts
                # from this span's KFLIP
                roll_pending = None
            if prev_flat is None:
                prev_flat = np.zeros(raw, dtype=np.uint8)
                held_pal = kf_pal
            staging = prev_flat.copy()
            kf_dst = None        # a first chunk's KSTART starts the fresh cursor

        if kf_chunks:
            s, L, first = kf_chunks.pop(0)
            tidx, _ = dither_quantize(orig[i], kf_pal, dither_amp, dither_mode)
            tflat = flatten_frame(tidx, column_major)
            staging[s:s + L] = tflat[s:s + L]
            is_last = not kf_chunks
            payload = emit_kf_chunk_payload(tflat, s, L, first, is_last, kf_pal=kf_pal)
            payloads.append(payload)
            per_frame["offset"].append(payload_at)
            file_pos = payload_at + -(-len(payload) // BLOCK_B) * BLOCK_B
            per_frame["bytes"].append(len(payload))   # actual, not kf_chunk_cost's modeled estimate
            per_frame["binding"].append("kf")
            per_frame["drift"].append(float("nan"))
            per_frame["drift_lm"].append(float("nan"))
            per_frame["deficit_lm"].append(float("nan"))
            _kb, kf_t, kf_state = kf_chunk_price(L, first, is_last, width, height,
                                                 kf_dst, streamed, payload_at)
            kf_dst = (kf_state.page, kf_state.de)
            per_frame["t"].append(kf_t)
            if is_last:
                prev_flat = staging
                staging = None
                held_pal = kf_pal
                last_kf_end = i
                age[:] = 0.0   # KFLIP repaints the whole surface -> all fresh
                kf_span_ranges.append((span_start_frame, i))
                mode = "kf" if first else "kfflip"
            else:
                mode = "kfhold"
            if kf_span_clamped:
                # Finding 2 disclosure: this chunk belongs to a span
                # whose plan was clamped to fit the clip's remaining
                # frames - its T-budget cap may have been exceeded.
                # encode()'s degradation_events count picks this up.
                mode += ":clamped"
            per_frame["mode"].append(mode)
            # Display shows the flipped (hidden->visible) surface only
            # once KFLIP fires on the last chunk; every earlier chunk
            # in the span is a "hold" frame - prev_flat/held_pal are
            # still the PRE-SPAN visible content at this point (both
            # are only reassigned in the is_last branch above), so
            # held_pal[prev_flat] is exactly the correct hold image.
            dec_img = unflatten_frame(held_pal[prev_flat], height, width, column_major).astype(np.uint8)
            decoded.append(dec_img)
            if return_surfaces:
                surfaces.append(unflatten_frame(prev_flat, height, width, column_major).copy())
            per_frame["psnr"].append(psnr(orig[i], dec_img))
        else:
            prev_idx = unflatten_frame(prev_flat, height, width, column_major)
            target_idx, target_dec = dither_quantize(
                orig[i], held_pal, dither_amp, dither_mode,
                prev_idx=prev_idx, hysteresis_eps=hyst_eps)
            tflat = flatten_frame(target_idx, column_major)

            def _schedule(tf, forced):
                """err2 + the band schedule for one candidate target.
                `forced` (or None) are roll positions boosted into the
                mask. Called ONCE on a plain frame - the arithmetic and
                its order are exactly what shipped - and a second time
                only when the roll actually engages."""
                pdec = held_pal[prev_flat].astype(np.float32)
                tdec = held_pal[tf].astype(np.float32)
                e2 = np.sum((tdec - pdec) ** 2, axis=1)
                # err2 IS the decoded-surface-vs-target error, so importance
                # already tracks accumulated wrongness; the death spiral is that
                # a pixel persistently below the coarsest threshold never enters
                # the mask.
                # (2) AGING: boost a wrong pixel's err2 by its age so persistent
                # small errors eventually cross the threshold / win the fallback.
                # (3) PHASE-STAGGER: force a rotating 1/K slice of the wrong
                # pixels over the coarsest mask floor so worst-case staleness
                # ~K frames.
                if staleness_refresh:
                    ee = e2 * (1.0 + AGE_GAIN * age)
                    bi = i % PHASE_REFRESH_K
                    b0 = bi * raw // PHASE_REFRESH_K
                    b1 = (bi + 1) * raw // PHASE_REFRESH_K
                    band = np.zeros(raw, dtype=bool)
                    band[b0:b1] = True
                    force = band & (e2 > STALE_ERR2_FLOOR)
                    ee = np.where(force, np.maximum(ee, PHASE_FLOOR), ee)
                else:
                    ee = e2
                if forced is not None:
                    # roll slice positions that still differ from their
                    # fresh target must enter the mask this frame -
                    # already-clean positions (err2 0) cost nothing
                    rmask = np.zeros(raw, dtype=bool)
                    rmask[forced] = True
                    ee = np.where(rmask & (e2 > 0.0),
                                  np.maximum(ee, PHASE_FLOOR), ee)
                return e2, encode_delta(
                    tf, ee, cap_bytes, usable,
                    surface_flat=prev_flat, merge_gaps=merge_gaps,
                    tile_px=tile_px, tile_ladder=tile_ladder,
                    supply_px=supply_px, supply_slack=tile_slack,
                    width=width, height=height, streamed=streamed, src_offset=payload_at)

            err2, sched = _schedule(tflat, None)
            roll_idx = roll_clean = None
            if roll_pending is not None:
                # GUARD (a) STRICTLY OPPORTUNISTIC (ROLLING REFRESH
                # block): the roll gets only the byte budget the motion
                # schedule above left unspent. On a saturated frame that
                # is nothing, the motion-only schedule stands byte for
                # byte, and the pending positions wait for slack.
                free_bytes = cap_bytes - int(sched[3])
                quota_i = min(roll_quota, max(0, free_bytes))
                if quota_i:
                    # force-clean the next paint-order slice of pending
                    # positions to the FRESH non-sticky quantize under
                    # the HELD palette (fresh_idx - the drift probe's own
                    # decode, so this costs no extra quantize). The
                    # substitution makes the slice's whole residual
                    # (paint drift AND hysteresis stickiness) visible to
                    # err2; the PHASE_FLOOR boost puts it in the mask;
                    # the ordinary caps and band scheduler then price it
                    # like any other delta traffic.
                    roll_idx = np.flatnonzero(roll_pending)[:quota_i]
                    fresh_flat = flatten_frame(fresh_idx, column_major)
                    roll_clean = prev_flat[roll_idx] == fresh_flat[roll_idx]
                    tflat = tflat.copy()
                    tflat[roll_idx] = fresh_flat[roll_idx]
                    err2, sched = _schedule(tflat, roll_idx)
                    roll_frames += 1
            gcls, gstarts, glens, b, t, mode, binding, payload = sched

            new_flat = _apply_segments(prev_flat, tflat, gcls, gstarts, glens)
            prev_flat = new_flat
            updated = None
            if staleness_refresh:
                updated = _mask_from_segments(gcls, gstarts, glens, raw)
                wrong = err2 > STALE_ERR2_FLOOR
                age = np.where(updated, 0.0, np.where(wrong, age + 1.0, 0.0))
            if roll_idx is not None:
                # GUARD (b) DISCHARGE ON "WAS UPDATED": a forced position
                # retires when this frame PAINTED it (whatever value it
                # landed on) or when it already held its fresh target
                # when the slice was cut. The rest CARRY OVER -
                # contention lengthens the window, never the rate - and
                # nothing can strand, so the cadence always re-arms.
                if updated is None:
                    updated = _mask_from_segments(gcls, gstarts, glens, raw)
                roll_pending[roll_idx[updated[roll_idx] | roll_clean]] = False
                if not roll_pending.any():
                    roll_pending = None
                    roll_windows.append((roll_start_frame, i))
                    last_roll_end = i
            payloads.append(payload)
            per_frame["offset"].append(payload_at)
            file_pos = payload_at + -(-len(payload) // BLOCK_B) * BLOCK_B
            per_frame["bytes"].append(b)
            per_frame["mode"].append(
                mode + (":roll" if roll_idx is not None else ""))
            per_frame["binding"].append(binding)
            per_frame["drift"].append(drift_for_stats if drift_for_stats is not None else float("nan"))
            per_frame["drift_lm"].append(drift_lm_stats if drift_lm_stats is not None else float("nan"))
            per_frame["deficit_lm"].append(deficit_lm_stats if deficit_lm_stats is not None else float("nan"))
            per_frame["t"].append(t)
            dec_img = unflatten_frame(held_pal[prev_flat], height, width, column_major).astype(np.uint8)
            decoded.append(dec_img)
            if return_surfaces:
                surfaces.append(unflatten_frame(prev_flat, height, width, column_major).copy())
            per_frame["psnr"].append(psnr(orig[i], dec_img))

    starve = starvation_stats(per_frame, fps)
    return dict(payloads=payloads, kf_span_ranges=kf_span_ranges, decoded=decoded,
                per_frame=per_frame, scene_cuts=scene_cuts, kf_events=kf_events,
                staleness_events=staleness_events, kf_triggers=kf_triggers,
                kf_roll_events=roll_events, kf_roll_frames=roll_frames,
                kf_roll_windows=roll_windows,
                kf_roll_pending=(int(roll_pending.sum())
                                 if roll_pending is not None else 0),
                kf_roll_nominal_frames=roll_nominal,
                surfaces=surfaces, starvation=starve,
                held_pal_final=held_pal, usable_budget_ms=usable / TMODEL_COEFFS["clock_khz"],
                streamed=streamed)


def starvation_stats(per_frame, fps=25.0):
    """Delta-starvation instrumentation for one streaming encode (see
    the DELTA-STARVATION DIAGNOSTICS block above). Pure measurement over
    encode_clip's own per-frame records - it changes no wire byte, and
    it carries no verdict: the warning these stats once fed is RETIRED
    (the bound-fraction axis is refuted; see that block).

    fps is the clip's frame rate, used ONLY to size the burst window in
    frames so the window means a fixed DURATION (STARVE_BURST_WINDOW_S).

    Returns dict:
      frames              emitted frames
      delta_frames        frames outside a keyframe span
      budget_bound        frames whose deltas did not fit the per-frame
                          caps, so encode_delta fell back to the region
                          (tile-band) schedule - binding == "budget"
      bound_fraction      budget_bound / frames (0.0 for an empty encode)
      burst_window_frames sliding-window length in frames (0 if empty)
      burst_peak_fraction worst bound fraction over any window (0.0 if
                          empty) - the CONCENTRATED-starvation measure
      burst_peak_frame    first frame index of that worst window (None
                          if empty)
      delta_psnr_p10      10th-percentile PSNR over delta frames

    Definitions match the 2026-07-28 007 diagnosis measurements, so
    reported numbers stay comparable with the recorded points:
      - bound_fraction's denominator is ALL emitted frames (not just
        delta frames) - keyframe-span frames cannot be budget-bound, so
        including them prices a starved clip against its whole length.
      - the burst window uses the same denominator convention (every
        emitted frame in the window), for the same reason: a run of
        keyframe-span frames genuinely is not a run of banded ones.
      - delta_psnr_p10 excludes keyframe-span frames (mode "kf*"), which
        carry the format-intrinsic dips: the startup repaint, the
        one-frame stale hold before a cut's KFLIP, and the KFLIP frame
        itself at a hard cut. Cut-adjacent DEFERRED-keyframe frames
        (mode "...:deferred_kf") are ordinary delta frames and stay in,
        exactly as the diagnosis measured them.

    Window sizing: round(STARVE_BURST_WINDOW_S * fps), floored at 2
    frames (a 1-frame window would report a boolean, not a burst) and
    clamped to the clip length - a clip shorter than one window gets a
    single window over the whole clip, so its burst_peak_fraction equals
    its bound_fraction. Peak is taken over every window start,
    running-sum, O(n).
    """
    modes = per_frame["mode"]
    n = len(modes)
    delta_mask = [not m.startswith("kf") for m in modes]
    bound_flags = [1 if bd == "budget" else 0 for bd in per_frame["binding"]]
    bound = sum(bound_flags)
    dpsnr = [p for p, d in zip(per_frame["psnr"], delta_mask) if d]

    win = 0
    peak_frac = 0.0
    peak_at = None
    if n:
        win = min(n, max(2, int(round(STARVE_BURST_WINDOW_S * float(fps)))))
        run = sum(bound_flags[:win])
        peak_run, peak_at = run, 0
        for s in range(1, n - win + 1):
            run += bound_flags[s + win - 1] - bound_flags[s - 1]
            if run > peak_run:
                peak_run, peak_at = run, s
        peak_frac = peak_run / win

    return dict(
        frames=n,
        delta_frames=sum(1 for d in delta_mask if d),
        budget_bound=bound,
        bound_fraction=(bound / n) if n else 0.0,
        burst_window_frames=win,
        burst_peak_fraction=peak_frac,
        burst_peak_frame=peak_at,
        delta_psnr_p10=float(np.percentile(np.array(dpsnr), 10)) if dpsnr else 0.0,
    )


def starvation_warns(starve):
    """RETIRED / UNCALIBRATED verdict - kept for re-derivation only.

    The withdrawn gate's decision: EITHER the whole-clip bound fraction
    or the worst-window (burst) fraction over its threshold. The
    bound-fraction axis is refuted (008 reads 99.2% bound and is
    visually clean; 007 reads 36.4% and bands) - see the
    DELTA-STARVATION DIAGNOSTICS block. encode() no longer prints
    anything on the strength of this; the value is still recorded in
    BuildReport/--report as starvation_warned so the re-derivation has
    the old verdict alongside the stats. It is NOT a quality verdict."""
    return (starve["bound_fraction"] > STARVE_WARN_BOUND_FRAC
            or starve["burst_peak_fraction"] > STARVE_WARN_BURST_FRAC)


def _mask_from_segments(gcls, gstarts, glens, n):
    mask = np.zeros(n, dtype=bool)
    for c, s, L in zip(gcls, gstarts, glens):
        if int(c) != 0:
            mask[int(s):int(s) + int(L)] = True
    return mask


def _apply_segments(prev_flat, target_flat, gcls, gstarts, glens):
    out = prev_flat.copy()
    for c, s, L in zip(gcls, gstarts, glens):
        c = int(c)
        if c != 0:
            s, L = int(s), int(L)
            out[s:s + L] = target_flat[s:s + L]
    return out


def _encode_direct(ex, width, height, fps_val, out_path, report_path=None,
                   dither_amp=None, dither_mode=None,
                   direct_transport_factor=None):
    """SP15 3c DIRECT-SERVE encode (the raw-equivalent all-literal
    preset): every frame is a single-frame keyframe span (KSTART
    [+ PAL] + COPY + KFLIP) and the header sets the direct-serve hint
    (flags bit1), so the player serves the literal bytes straight from
    the SD wire to the hidden surface - no ring, no RAM pass. Scene-
    scoped palettes reuse the delta pipeline's cut detection + sampled
    full-span quantize; there is no delta and no rate control - the
    stream is raw-equivalent by design, gated by WIRE feasibility
    (direct_supply_check: worst frame, no ring absorber). The gate is
    UNCONDITIONAL - a worst-frame utilization above 1.00 always
    refuses, there is no slow-playback opt-out."""
    orig = ex["orig"]
    N = ex["nframes"]
    column_major = (width == 320)
    dither_amp = _dither_amp(dither_amp)
    dither_mode = _dither_mode(dither_mode)
    cuts = [c for c in detect_scene_cuts(ex["chg"]) if 0 < c < N]
    bounds = [0] + cuts + [N]
    payloads = []
    psnrs = []
    for s_i, e_i in zip(bounds[:-1], bounds[1:]):
        if s_i == e_i:
            continue
        pal = scene_palette(orig, s_i, e_i, amplitude=dither_amp, mode=dither_mode)
        for i in range(s_i, e_i):
            # palette-collapse fix: dithered target, source-true PSNR
            idx, dec = dither_quantize(orig[i], pal, dither_amp, dither_mode)
            flat = flatten_frame(idx, column_major)
            payloads.append(emit_direct_frame_payload(
                flat, pal if i == s_i else None))
            psnrs.append(psnr(orig[i], dec))
    nframes_out = len(payloads)
    max_payload = max((len(p) for p in payloads), default=0)
    per_frame_cap_blocks = (max_payload + 511) // 512
    abytes_pad = ex["abytes_pad"]

    # --- DIRECT-SERVE WIRE GATE: the worst frame section must cross the SD
    # wire inside one frame period (no ring absorber). UNCONDITIONAL -
    # utilization > 1.00 always refuses, no accept-slow override exists. ---
    worst_frame = abytes_pad + per_frame_cap_blocks * 512
    tf = direct_transport_factor  # None = shipping DIRECT_TRANSPORT_FACTOR
    if tf is not None:
        # expert override, said out loud on every use: probe encodes
        # are diagnostic
        print(f"  note: --direct-transport-factor {float(tf):g} overrides "
              f"the silicon-settled {DIRECT_TRANSPORT_FACTOR:.2f} factor on "
              f"the per-byte term for this encode (the gapped column and "
              f"per-frame terms still apply)")
    ds = direct_supply_check(worst_frame, fps_val, width, height,
                             transport_factor=tf)
    if ds["utilization"] > 1.0:
        # Full menu (at this fps AND at the audio floor fps) so an
        # expert sees every at-rate option in one refusal, not just
        # the shape they happened to try.
        s_at = direct_max_raw_bytes(fps_val, width, height, 1.0,
                                    transport_factor=tf)
        s_90 = direct_max_raw_bytes(fps_val, width, height, 0.90,
                                    transport_factor=tf)
        fps_floor = min_fps_for()
        # menu-only hardening: fps_floor sits within a Fraction-
        # rounding tick of audio_layout's AUD_FRAME_MAX boundary by
        # construction (it IS the floor where real bytes/frame lands
        # at exactly AUD_FRAME_MAX), so feeding the exact float back through
        # direct_max_raw_bytes -> audio_layout can trip its strict
        # SystemExit depending on which way the rounding falls - a
        # refusal-message computation must never itself raise. Round
        # the floor UP to the nearest 0.01 fps first (the same ceiling
        # idiom audio_layout's own "fits" floor uses, and the precision
        # already shown to the user below) to land safely inside the
        # AUD_FRAME_MAX bucket instead of on its edge.
        fps_floor_safe = math.ceil(fps_floor * 100) / 100
        floor_at = direct_max_raw_bytes(fps_floor_safe, width, height, 1.0,
                                        transport_factor=tf)
        eff_tf = DIRECT_TRANSPORT_FACTOR if tf is None else float(tf)
        # the menu is capped at the asked height; flat 320x256 can still fit
        full_note = ""
        if (is_gapped(width, height)
                and direct_max_raw_bytes(fps_val, 320, 256, 1.0,
                                         transport_factor=tf) == 320 * 256):
            full_note = (f"Full-screen 320x256 has no gapped column cost "
                         f"and plays at-rate at {fps_val:g}fps. ")
        # enough decimals that a refused utilization reads over 1
        u = ds["utilization"]
        u_txt = next((f"{u:.{d}f}" for d in range(2, 7) if float(f"{u:.{d}f}") > 1.0),
                     f"{math.ceil(u * 1e6) / 1e6:.6f}")
        raise SystemExit(
            f"error: this direct-serve encode cannot play at rate - "
            f"worst-frame wire utilization {u_txt} > "
            f"1.00 ({worst_frame} B/frame needs {ds['sd_ms']:.1f} ms per "
            f"{ds['period_ms']:.0f} ms frame: {ds['byte_ms']:.1f} ms at "
            f"{DIRECT_T_PER_B * eff_tf:.1f} T/B, {ds['col_ms']:.1f} ms of "
            f"gapped columns, {ds['frame_ms']:.1f} ms per frame; "
            f"{ds['demand_kbs']:.0f} KB/s). "
            f"Direct-serve has NO ring "
            f"to absorb bursts: it plays at rate or is refused, with no "
            f"slow-playback override. The envelope at "
            f"{fps_val:g}fps, {width}-wide, up to {height} lines: it tops out at "
            f"{width}x{s_at // width} at-rate ({width}x{s_90 // width} "
            f"with the 0.90 burst margin every other gate carries). "
            f"Dropping to the {fps_floor:.2f}fps audio floor opens the "
            f"envelope to {width}x{floor_at // width}. {full_note}Use a smaller "
            f"shape, lower --fps, or drop --direct and let the "
            f"delta encoder compress it.")
    elif ds["utilization"] > STREAM_WARN_UTIL:
        print(f"  warning: direct-serve wire utilization "
              f"{ds['utilization']:.2f} (> {STREAM_WARN_UTIL:.2f}) - "
              f"at-capacity encode; slow cards may pace-hold")

    # --- TOTAL-SIZE ADMISSION: the wire gate above prices ONE frame;
    # nothing priced the whole file, and direct-serve is the shape that
    # gets there fastest (a full-screen clip runs ~1 MB/s). Projected
    # from the writer's own arithmetic, checked before a byte is
    # written. ---
    projected_total = HEADER_SIZE + sum(
        abytes_pad + len(p) + (-len(p)) % 512 for p in payloads)
    total_size_check(projected_total, nframes_out, "direct-serve",
                     width, height, fps_val, ex["channels"])

    header = pack_header(
        width=width, height=height, fps=fps_val, channels=ex["channels"],
        arate=ex["rate"], frame_count=nframes_out,
        audio_bytes_per_frame=ex["abytes_real"],
        ring_start_margin_blocks=per_frame_cap_blocks,
        per_frame_cap_blocks=per_frame_cap_blocks,
        flags=FLAG_DELTA_STREAM | FLAG_DIRECT_SERVE)

    audio_pad = bytes([SILENCE_U8]) * (abytes_pad - ex["abytes_real"])
    total_bytes = HEADER_SIZE
    out_path = Path(out_path)
    with open(out_path, "wb") as f:
        f.write(header)
        audio_bytes = ex["audio_bytes"]
        abr = ex["abytes_real"]
        for i, payload in enumerate(payloads):
            f.write(audio_bytes[i * abr:(i + 1) * abr])
            f.write(audio_pad)
            f.write(payload)
            pad = (-len(payload)) % 512
            if pad:
                f.write(bytes(pad))
            total_bytes += abytes_pad + len(payload) + pad

    psnr_arr = np.array(psnrs)
    seconds = nframes_out / fps_val
    seconds_per_mb = seconds / (total_bytes / (1024 * 1024)) if total_bytes else 0.0
    report = BuildReport(
        mode="direct", shape=(width, height), fps=fps_val, frames=nframes_out,
        mean_psnr=float(psnr_arr.mean()) if len(psnr_arr) else 0.0,
        worst_psnr=float(psnr_arr.min()) if len(psnr_arr) else 0.0,
        total_bytes=total_bytes, seconds_per_mb=seconds_per_mb,
        keyframes=nframes_out, degradation_events=0,
        binding_budget_histogram={"direct": nframes_out},
        stream_checked=True,
        stream_utilization=ds["utilization"],
        stream_busy_ms=0.0, stream_sd_ms=ds["sd_ms"],
        stream_demand_kbs=ds["demand_kbs"])
    if report_path:
        import json
        with open(report_path, "w") as f:
            json.dump(dict(
                mode=report.mode, shape=list(report.shape), fps=report.fps,
                frames=report.frames, mean_psnr=report.mean_psnr,
                worst_psnr=report.worst_psnr, total_bytes=report.total_bytes,
                seconds_per_mb=report.seconds_per_mb, keyframes=report.keyframes,
                degradation_events=0, staleness_events=0,
                binding_budget_histogram=report.binding_budget_histogram,
                stream_checked=True,
                stream_utilization=report.stream_utilization,
                stream_busy_ms=0.0, stream_sd_ms=report.stream_sd_ms,
                stream_pump_ms=0.0,
                stream_demand_kbs=report.stream_demand_kbs,
                # Direct-serve is all-literal: no deltas, nothing to
                # starve. The keys are emitted at their zero/None
                # defaults anyway (as staleness_events already is) so a
                # consumer can parse both modes' reports uniformly
                # without missing-key handling.
                delta_frames=report.delta_frames,
                budget_bound_frames=report.budget_bound_frames,
                bound_fraction=report.bound_fraction,
                burst_window_frames=report.burst_window_frames,
                burst_peak_fraction=report.burst_peak_fraction,
                burst_peak_frame=report.burst_peak_frame,
                delta_psnr_p10=report.delta_psnr_p10,
                starvation_warned=report.starvation_warned,
                # Direct-serve has no delta budget to scale, so the
                # auto-budget keys are emitted at their defaults for the
                # same uniform-parse reason as the starvation ones.
                stream_budget=report.stream_budget,
                auto_budget=report.auto_budget,
                auto_budget_target=report.auto_budget_target,
                auto_budget_probes=report.auto_budget_probes,
                auto_budget_ladder=[],
                scene_cuts=cuts, kf_span_ranges=[[i, i] for i in range(nframes_out)],
                # every direct frame is a full repaint - no trigger
                # machinery runs, empty map for uniform parse (W4)
                kf_triggers={},
                # W5 rolling refresh never runs on the direct preset
                # (no delta path) - zero defaults for uniform parse
                kf_roll_events=0, kf_roll_frames=0,
                kf_roll_windows=[], kf_roll_pending=0,
                **_sparse_report_keys(report),
            ), f, indent=1)
    return report


def _encode_raw(ex, width, height, fps_val, out_path, *, surface="auto",
                channels=2, gate=True, report_path=None, dither_amp=None,
                dither_mode=None, direct_transport_factor=None,
                stall_budget="off", sound=None, route_info=None):
    """Raw-layout encode: same scene palette and quantise pipeline as
    _encode_direct, frames written by emit_raw_frame. ex must come from
    _extract_source(raw=True, channels=channels). gate=True refuses a shape
    whose frame without a palette is over 1.00 (raw_pick_sound) and judges
    the clip's scene cuts by raw_cut_sound with want sound (None: the form
    of channels, given explicitly); gate=False skips admission. A mono
    fallback needs a mono ex: encode() re-extracts for it. route_info:
    report route fields (route, route_fallback, uncompressed_fps)."""
    surface_width, column_major = raw_surface(width, height, surface)
    geo = raw_layout(width, height, surface_width)
    if ex["channels"] != channels:
        raise ValueError(f"ex carries {ex['channels']} channel(s), asked for {channels}")
    form = "stereo" if channels == 2 else "mono"
    kw = dict(transport_factor=direct_transport_factor, stall_budget=stall_budget)
    chk = debt = None
    if gate:
        if direct_transport_factor is not None:
            print(f"  note: --direct-transport-factor {float(direct_transport_factor):g} "
                  f"scales the raw gate's per-byte term for this encode")
        form, chk = raw_pick_sound(width, height, surface_width, fps_val, form, **kw)
        if chk["utilization"] > STREAM_WARN_UTIL:
            print(f"  warning: raw direct utilization {_util_txt(chk['utilization'])} on a "
                  f"frame without a palette (> {STREAM_WARN_UTIL:.2f}) - at the edge of rate")
    orig = ex["orig"]
    N = ex["nframes"]
    dither_amp = _dither_amp(dither_amp)
    dither_mode = _dither_mode(dither_mode)
    cuts, flags = raw_palette_flags(ex)
    bounds = [0] + cuts + [N]
    if gate:
        cut_form, debt, warn = raw_cut_sound(flags, width, height, surface, fps_val,
                                             sound or form, form, **kw)
        if cut_form != form:
            raise ValueError(f"sound {sound!r} needs {cut_form} for these cuts: "
                             f"extract with channels=1 and pass sound='mono'")
        if warn:
            print(f"  {warn}")
    abytes_real, abytes_pad = ex["abytes_real"], ex["abytes_pad"]
    audio_bytes = ex["audio_bytes"]

    frames = []
    psnrs = []
    for s_i, e_i in zip(bounds[:-1], bounds[1:]):
        if s_i == e_i:
            continue
        pal = scene_palette(orig, s_i, e_i, amplitude=dither_amp, mode=dither_mode)
        pal_sector = build_palette_block(pal)
        for i in range(s_i, e_i):
            idx, dec = dither_quantize(orig[i], pal, dither_amp, dither_mode)
            frames.append(emit_raw_frame(
                audio_bytes[i * abytes_real:(i + 1) * abytes_real], abytes_pad,
                flatten_frame(idx, column_major),
                pal_sector if i == s_i else None))
            psnrs.append(psnr(orig[i], dec))
    nframes_out = len(frames)
    projected_total = HEADER_SIZE + sum(len(f) for f in frames)
    total_size_check(projected_total, nframes_out, "raw", width, height,
                     fps_val, channels)

    header = pack_header(
        width=surface_width, height=height, fps=fps_val, channels=channels,
        arate=ex["rate"], frame_count=nframes_out,
        audio_bytes_per_frame=abytes_real,
        ring_start_margin_blocks=geo["cap_blocks"],
        per_frame_cap_blocks=geo["cap_blocks"],
        flags=FLAG_DELTA_STREAM | FLAG_DIRECT_SERVE | FLAG_RAW,
        raw_width=width if surface_width == 320 else 256)
    out_path = Path(out_path)
    with open(out_path, "wb") as f:
        f.write(header)
        for fr in frames:
            f.write(fr)

    psnr_arr = np.array(psnrs)
    seconds = nframes_out / fps_val
    seconds_per_mb = seconds / (projected_total / (1024 * 1024)) if projected_total else 0.0
    report = BuildReport(
        mode="raw", shape=(width, height), fps=fps_val, frames=nframes_out,
        mean_psnr=float(psnr_arr.mean()) if len(psnr_arr) else 0.0,
        worst_psnr=float(psnr_arr.min()) if len(psnr_arr) else 0.0,
        total_bytes=projected_total, seconds_per_mb=seconds_per_mb,
        keyframes=nframes_out, degradation_events=0,
        binding_budget_histogram={"raw": nframes_out},
        stream_checked=gate,
        stream_utilization=chk["utilization"] if chk else 0.0,
        **{"route": "raw", **(route_info or {})})
    if report_path:
        import dataclasses
        import json
        # the other modes' key set, delta and keyframe keys at their defaults
        with open(report_path, "w") as f:
            json.dump(dict(dataclasses.asdict(report), shape=list(report.shape),
                           scene_cuts=cuts, auto_budget_ladder=[],
                           kf_span_ranges=[[i, i] for i in range(nframes_out)],
                           kf_triggers={}, kf_roll_events=0, kf_roll_frames=0,
                           kf_roll_windows=[], kf_roll_pending=0),
                      f, indent=1)
    return report


# ---------------------------------------------------------------------
# SPARSE TIMELINE. KQ decoder terms fitted at the KS3 bench sitting SPC1
# 2026-11-30 (tests/core303/results/2026-11-30-ks3-legSPC1/fit.json, model
# QA); section terms from the sparse frame routine's listing (src/video.asm
# vid_spa_frame, spa_sec). Full pictures, sound reading, the per-frame
# remainder and glue are the raw model's (raw_frame_t, RAW_K).
# ---------------------------------------------------------------------
SPARSE_K = dict(
    te=70.50,            # T a list entry
    tb=16.665,           # T a card byte, the bench's sector open included
    tf=25293.0,          # T a picture, fixed: the fit's 28218 less its 9 page ops at page_t
    fast_open=104.0,     # T less a sector: the player's open (VR_ENT_FAST)
    open_t=50.0,         # T more a sector: spa_sec counts spaLeft
    armed={"stereo": 1.06182, "mono": 1.00767},
    play=1.03,           # kind 2 work over these terms: KS3 playback 2026-11-28 slips
    # the DEBUG player's section and switch path, unarmed CPU T measured on the clocked
    # machine (tests/sparse_contract.py, "sparse costs - pinned to the player")
    sec_sparse=366.0,    # vid_spa_go a kind 2 section, outside the decoder
    sec_full=102.0,      # vid_spa_go a kind 0 or 1 section, outside vid_raw_frame
    sec_none=483.0,      # a kind 3 section, vid_spa_frame to the frame loop
    page_t=325.0,        # one next-page op: dispatch, spa_ctlr, spa_pgc
    pre_t=453.0,         # vid_spa_frame and spa_pre to vid_spa_go
    post_t=426.0,        # spa_post to step 2
    pend_t=103.0,        # more when spa_confirm finds the copper switch made
    scr_t=221.0,         # a screen wait: the copper switch to step 2
    w2_t=422.03,         # one step 2 pass
    poll_t=514.03,       # one step 3 pass
    # to the frame loop: from the write (direct), from the deciding read (programs A, B)
    arm_t={"direct": 612.0, "copper": 1520.0, "next": 1431.0},
    # nxv2switch.PATH_KEYS, from the play position read (HL') or NR $1F's
    path={"w2_s": 207.0, "w2_x": 444.0, "cvc": 205.0, "due_cvc": 210.0, "due_rr": 464.0,
          "due_wr": 686.0, "topm_rr": 188.0, "topm_wr": 410.0, "cu_a": 1011.0, "wrap": 26.0,
          "stale": 24.0, "back": 411.0},
    # mono reads the play position from the zxnDMA (vid_dma_rd_hl, 91 T more a read): the
    # terms holding a read, and the offsets after one
    by_form={"mono": dict(
        post_t=517.0, w2_t=513.03, poll_t=605.04,
        arm_t={"copper": 1548.0, "next": 1458.0},
        path={"w2_s": 271.0, "w2_x": 535.0, "cvc": 232.0, "due_cvc": 237.0, "due_rr": 491.0,
              "due_wr": 713.0, "cu_a": 1038.0, "back": 475.0})})
SPARSE_LATE_MARGIN = 0.1        # periods: paint must end by (f + 1) P less this
SPARSE_AUTO_STEREO = 0.90       # auto sound: stereo when this share is on time
SPARSE_HOLDS = ("hidden", "previous")
_SPARSE_EPS = 1e-6


SPARSE_LEAVE_RULES = ("return", "switch")    # the first is the default


def sparse_form_k(k, form):
    """k with its by_form entries for the sound form merged in (arm_t and path entry by
    entry), by_form dropped."""
    over = (k.get("by_form") or {}).get(form, {})
    out = {n: v for n, v in k.items() if n != "by_form"}
    for n, v in over.items():
        out[n] = dict(out[n], **v) if isinstance(v, dict) and isinstance(out.get(n), dict) else v
    return out


def _sparse_k(costs=None, form="stereo"):
    k = sparse_form_k(SPARSE_K, form)
    return dict(k, **costs) if costs else k


def sparse_switch_model(height, form, raster=nxv2switch.BENCH, k=None, cpu=1.0):
    """nxv2switch.SwitchModel with the player's switch path terms of k (SPARSE_K; its by_form
    entries for the form), each CPU T scaled by cpu (elapsed T a T of switch code)."""
    k = sparse_form_k(k or SPARSE_K, form)
    arm = k["arm_t"]
    arm = {n: v * cpu for n, v in arm.items()} if isinstance(arm, dict) else arm * cpu
    w2 = k.get("w2_t")
    return nxv2switch.SwitchModel(height, form, raster, poll_t=max(k["poll_t"], 1.0) * cpu,
                                  arm_t=arm, w2_t=None if w2 is None else max(w2, 1.0) * cpu,
                                  path={n: v * cpu for n, v in (k.get("path") or {}).items()})


def sparse_kq_t(entries, sectors, fast=True, task4=True, page_ops=0, k=None):
    """Unarmed T of one sparse picture: fitted KQ terms; fast takes the
    player's sector open, task4 adds the sector count's cost; k overrides SPARSE_K."""
    k = k or SPARSE_K
    per_sector = 512 * k["tb"] - (k["fast_open"] if fast else 0.0) + (k["open_t"] if task4 else 0.0)
    return entries * k["te"] + page_ops * k.get("page_t", 0.0) + sectors * per_sector + k["tf"]


def _sparse_glue_t():
    return TMODEL_COEFFS["glue_t"] / TMODEL_COEFFS["audio_factor"]


def sparse_picture_t(plan, form, k=None):
    """Armed T of a kind 2 section without its sound term: the picture and
    the frame routines at the armed ratio, the raw per-frame remainder and glue."""
    k = k or SPARSE_K
    a = k["armed"][form]
    kq = sparse_kq_t(plan.entries, plan.sectors, page_ops=getattr(plan, "page_ops", 0), k=k)
    return k["play"] * (a * (kq + RAW_FRAME_OV_T + k["sec_sparse"])
                        + RAW_K[form]["tf"] + _sparse_glue_t())


# Plain DEBUG build T at each sector open: the play-clock divider (video.asm vr_sector_n,
# vid_ds_blkopen) and vid_rl_poll once per VID_RL_DIV arms. Mirrors RAW_DBG_T in
# tests/nxv2_bench_rows.py; prediction tooling only, never the encoder's own plan.
SPARSE_DBG_T = dict(sector=86, rl_poll=231, rl_div=16)


def sparse_costs(width, height, fps, form, k=None, debug=False, **kw):
    """Per-form timeline constants (T): period, sound share of elapsed time,
    full section (palette or not) and kind 3 section, each without sound.
    debug: full sections priced for the plain DEBUG build (SPARSE_DBG_T at each
    pixel, palette and sound sector; kind 2 costs were measured on it).
    kw: transport_factor, stall_budget (raw_frame_t)."""
    if form not in RAW_K:
        raise ValueError(f"sound form must be stereo or mono, got {form!r}")
    k = k or SPARSE_K
    ch = 2 if form == "stereo" else 1
    period = audio_layout(fps, ch, raw=True)[1] * RAW_SAMPLE_T[form]
    full = {pal: raw_frame_t(width, height, 320, fps, form, palette=pal, **kw)
            for pal in (True, False)}
    snd = full[False]["snd_t"]
    a = k["armed"][form]
    dbg = {pal: 0.0 for pal in full}
    if debug:
        d = SPARSE_DBG_T["sector"] + SPARSE_DBG_T["rl_poll"] / SPARSE_DBG_T["rl_div"]
        secs = raw_layout(width, height, 320)["sectors"] + audio_layout(fps, ch, raw=True)[3] // 512
        dbg = {pal: a * d * (secs + pal) for pal in full}
    return dict(period=period, share=snd / period, snd_t=snd,
                full={pal: full[pal]["total_t"] - snd + a * k["sec_full"] + dbg[pal] for pal in full},
                none=a * k["sec_none"] + RAW_K[form]["tf"] + full[False]["glue_t"])


class SparseClock:
    """The player's three-screen schedule (elapsed T from the clock start):
    paint start and end, D2's screen wait and switch, D3's palette wait,
    the return. picture() prices one picture; commit() or none() plays it."""

    def __init__(self, width, height, fps, form, *, costs=None, palette_wait=True,
                 raster=nxv2switch.BENCH, **kw):
        self.k = _sparse_k(costs, form)
        self.c = sparse_costs(width, height, fps, form, self.k, **kw)
        self.P = self.c["period"]
        self.tax = 1.0 / (1.0 - self.c["share"])
        self.cpu = self.k["armed"][form] * self.tax      # elapsed T a T of switch code
        self.palette_wait = palette_wait
        # a poll pass of 0 T polls every T
        self.model = sparse_switch_model(height, form, raster, self.k, self.cpu)
        self.t_cpu = 0.0
        self.prev = None                                # last switched picture

    def picture(self, kind, work, release, due):
        start = max(release, self.t_cpu)
        wait_pal = 0.0
        pv = self.prev
        if self.palette_wait and kind == nxv2sparse.KIND_FULL_PAL and pv is not None \
                and pv["kind"] == nxv2sparse.KIND_FULL_PAL and pv["s"] > start:
            wait_pal, start = pv["s"] - start, pv["s"]
        end = start + work * self.tax + self.k["pre_t"] * self.cpu
        ready = end + self.k["post_t"] * self.cpu     # step 2 starts
        wait_screen = 0.0
        if pv is not None and pv["how"] != "direct":
            # spa_confirm on a copper switch: made already, or waited for, then the rest
            ready += self.k.get("pend_t", 0.0) * self.cpu
            conf = pv["s"] + self.k.get("scr_t", 0.0) * self.cpu
            if conf > ready:
                wait_screen, ready = conf - ready, conf
        sw = self.model.switch(ready, due, pv["window"] if pv else None,
                               prev_s=pv["s"] if pv else None,
                               pal=kind == nxv2sparse.KIND_FULL_PAL)
        return dict(kind=kind, start=start, end=end, ready=ready, s=sw.s, how=sw.how,
                    decided=sw.decided, window=sw.window, ret=sw.ret,
                    wait_pal=wait_pal, wait_screen=wait_screen)

    def commit(self, r):
        self.prev = r
        self.t_cpu = r["ret"]

    def none(self, release):
        start = max(release, self.t_cpu)
        self.t_cpu = start + self.c["none"] * self.tax
        return start, self.t_cpu


@dataclass
class SparseSection:
    kind: int
    src: int = None             # source frame; None for the opening section
    picture: bytes = b""        # raw pixels (kinds 0, 1) or a sparse picture (kind 2)
    pal: bytes = None           # palette sector, kind 1
    idx: object = None          # the picture painted, (H, W) indices
    start: float = 0.0          # T: paint start, end, switch, decode return
    end: float = 0.0
    switch: float = 0.0
    ret: float = 0.0
    late: float = 0.0           # periods the switch is past the due time fP (may be negative)
    forced: bool = False        # a full picture the screens require
    on_time: bool = False       # paint ended by the due time
    changed: int = 0            # bytes differing from the screen painted over
    psnr: float = 0.0
    how: str = None             # switch: "direct", "copper" or "next" (nxv2switch)
    window: int = None          # safe window of the switch
    wait_screen: float = 0.0    # T waited for the previous switch (D2 step 1)
    wait_pal: float = 0.0       # T the paint waited for a palette switch (D3)


@dataclass
class SparseTimeline:
    sections: list
    form: str
    hold: str
    fps: float
    period_t: float
    frames: int
    shown: int = 0
    on_time: float = 1.0
    avg_fps: float = 0.0
    left_out: int = 0
    forced_full: int = 0
    worst_late: float = 0.0
    left_out_frames: list = field(default_factory=list)
    direct: int = 0             # switches by kind
    copper: int = 0
    next_window: int = 0
    screen_waits: int = 0       # pictures that waited for the previous switch
    palette_waits: int = 0      # paints that waited for a palette switch
    late: int = 0               # pictures painted past their due point, every picture
    all_full: bool = False      # full pictures only (kinds 1 and 0)


def sparse_scenes(ex, dither_amp=None, dither_mode=None):
    """(scene id a frame, palette a scene, cuts) as the raw route finds them."""
    n = ex["nframes"]
    cuts, _flags = raw_palette_flags(ex)
    bounds = [0] + cuts + [n]
    scene_of = np.zeros(n, np.int32)
    pals = []
    for s, (a, b) in enumerate(zip(bounds, bounds[1:])):
        scene_of[a:b] = s
        pals.append(scene_palette(ex["orig"], a, b, amplitude=_dither_amp(dither_amp),
                                  mode=_dither_mode(dither_mode)))
    return scene_of, pals, cuts


def _sparse_guarantee(c, form, field_t=0.0, route="compressed"):
    """A forced full picture always fits after at most one frame left out:
    the kind 3 section ends inside the margin and a full picture with its
    palette, then a field's wait for a safe moment, switches within
    (2 - margin) periods of its release. route names the route refused."""
    tax = 1.0 / (1.0 - c["share"])
    need = c["full"][True] * tax + field_t
    if (c["none"] * tax > SPARSE_LATE_MARGIN * c["period"]
            or need > (2.0 - SPARSE_LATE_MARGIN) * c["period"]):
        raise SystemExit(f"error: the {route} route cannot keep {form} sound fed at this "
                         f"shape and rate: a full picture takes "
                         f"{need / c['period']:.2f} frame periods. "
                         f"Use a smaller picture or a lower --fps.")


# ALL-FULL PRICE: a sparse file of full pictures only (kind 1, then kind 0) at a steady
# rate on SparseClock. The automatic rate prices each picture's work at ALLFULL_SCALE;
# an author's rate is held to 1.00.
ALLFULL_SCALE = 1.01
ALLFULL_PROBE_N = 250           # pictures a steady walk plays
ALLFULL_COARSE = 8              # legal rates a coarse search step skips


def _allfull_pad_ok(fps, form):
    """Sound a frame leaves at least 3 pad bytes (emit_sparse_section; vid_spa_stage2)."""
    return audio_layout(fps, 2 if form == "stereo" else 1, raw=True)[2] % 512 < 510


@functools.lru_cache(maxsize=None)
def _allfull_rates(ceiling, form):
    if form not in RAW_K:
        raise ValueError(f"sound form must be stereo or mono, got {form!r}")
    ch = 2 if form == "stereo" else 1
    try:
        s0 = audio_layout(ceiling, ch, raw=True)[1]
    except SystemExit:
        return ()
    out = [float(ceiling)] if _allfull_pad_ok(ceiling, form) else []
    for s in range(s0 + 1, AUD_FRAME_MAX // ch + 1):
        r = round(RATE_STEREO / s, 2)
        if audio_layout(r, ch, raw=True)[1] == s and (s * ch) % 512 < 510:
            out.append(r)
    return tuple(out)


def allfull_rates(ceiling, form):
    """Legal all-full rates up to ceiling, fastest first: the ceiling, then
    RATE_STEREO / s to 2 places for each whole sample count s above its own,
    less those whose sound leaves fewer than 3 pad bytes."""
    return list(_allfull_rates(float(ceiling), form))


# Cached on its arguments only: a caller that patches pricing constants calls cache_clear().
@functools.lru_cache(maxsize=None)
def _allfull_steady(width, height, fps, form, scale, n, kw):
    sp = nxv2sparse
    clock = SparseClock(width, height, fps, form, **dict(kw))
    c, P = clock.c, clock.P
    bound = (1.0 - SPARSE_LATE_MARGIN) * P + _SPARSE_EPS
    late = left = 0
    worst = None
    first = True
    for i in range(n):
        R, D = i * P, (i + 1) * P
        r = clock.picture(sp.KIND_FULL_PAL if first else sp.KIND_FULL,
                          c["full"][first] * scale, R, D)
        if r["ret"] - D > bound or r["s"] > D + P + _SPARSE_EPS:   # sparse_timeline's leave rule
            clock.none(R)
            left += 1
            continue
        clock.commit(r)
        first = False
        late += r["end"] > D + _SPARSE_EPS
        e = (r["end"] - D) / P
        worst = e if worst is None else max(worst, e)
    return late, left, P, worst


def allfull_steady(width, height, fps, form, scale=1.0, n=ALLFULL_PROBE_N, **kw):
    """Steady all-full play of n frames, each picture's work x scale: pictures
    painted past their due point, frames left out, the period and the worst paint
    end past due (periods; None when none shown). kw: transport_factor, stall_budget."""
    late, left, P, worst = _allfull_steady(int(width), int(height), float(fps), form,
                                           float(scale), int(n), tuple(sorted(kw.items())))
    return dict(late=late, left_out=left, period_t=P, worst_end=worst)


def _allfull_holds(width, height, fps, form, scale, **kw):
    st = allfull_steady(width, height, fps, form, scale=scale, **kw)
    return st["late"] == 0 and st["left_out"] == 0


def allfull_fastest(width, height, ceiling, form, scale=ALLFULL_SCALE, **kw):
    """Fastest legal rate up to ceiling whose steady walk at scale has no late
    picture and none left out; None when none. Coarse steps down, then single
    steps back up."""
    rates = allfull_rates(ceiling, form)
    if not rates:
        return None
    i = 0
    while not _allfull_holds(width, height, rates[i], form, scale, **kw):
        if i == len(rates) - 1:
            return None
        i = min(i + ALLFULL_COARSE, len(rates) - 1)
    lo = max(0, i - ALLFULL_COARSE + 1)
    return next(r for r in rates[lo:i + 1] if _allfull_holds(width, height, r, form, scale, **kw))


def _allfull_near(fps, form):
    """The two legal rates nearest fps for form, faster first."""
    ch = 2 if form == "stereo" else 1
    s0 = audio_layout(fps, ch, raw=True)[1]

    def legal(s):
        r = round(RATE_STEREO / s, 2)
        return r if audio_layout(r, ch, raw=True)[1] == s and (s * ch) % 512 < 510 else None
    up = next(r for s in range(s0 - 1, 0, -1) if (r := legal(s)) is not None)
    down = next((r for s in range(s0 + 1, AUD_FRAME_MAX // ch + 1)
                 if (r := legal(s)) is not None), None)
    return up, down


def _pad_refusal(route, fps, forms):
    """SystemExit text: forms' sound at fps leaves fewer than 3 pad bytes a frame."""
    up, down = _allfull_near(fps, forms[0])
    near = f"{up:g} and {down:g} fps" if down else f"{up:g} fps"
    return (f"error: the {route} route cannot carry {' or '.join(forms)} sound at "
            f"{float(fps):g} fps: a frame's sound leaves no room for its pad bytes. "
            f"The nearest rates that can are {near}.")


def _allfull_refusal(width, height, fps, forms, no_pad=(), **kw):
    # advice at the automatic choice's margin (ALLFULL_SCALE), not the x1.00 edge
    label = " or ".join(forms)
    rates = [allfull_fastest(width, height, fps, f, **kw) for f in forms]
    at = ", ".join(f"{r:.2f} fps {f}" if r else f"no rate in {f}" for r, f in zip(rates, forms))
    tall = []
    for f in forms:
        h = next((h for h in range(int(height) - 1, 0, -1)
                  if _allfull_holds(width, h, fps, f, ALLFULL_SCALE, **kw)), 0)
        tall.append(f"{width}x{h} {f}" if h else f"no height in {f}")
    pad = (f" {' or '.join(no_pad).capitalize()} sound leaves no room for its pad bytes "
           f"at {float(fps):g} fps." if no_pad else "")
    return (f"error: the uncompressed route cannot keep {width}x{height} on time at "
            f"{float(fps):g} fps with {label} sound{_raw_factor_txt(kw)}.{pad} {width}x{height} "
            f"plays at up to {at}; the tallest picture {width} wide at {float(fps):g} fps is "
            f"{', '.join(tall)}. Use a lower --fps or a smaller shape, or leave --fps out "
            f"for the fastest steady rate.")


def allfull_pick_sound(width, height, fps, want="auto", **kw):
    """(form, allfull_steady at x1.00) for an author's rate: auto takes stereo
    when it holds, else mono with a note; stereo or mono force the form.
    SystemExit when none holds. Shape and rate only: runs before extraction."""
    if want not in ("auto", "stereo", "mono"):
        raise ValueError(f"sound must be auto, stereo or mono, got {want!r}")
    forms = ("stereo", "mono") if want == "auto" else (want,)
    walked, no_pad = [], []
    for form in forms:
        if not _allfull_pad_ok(fps, form):
            no_pad.append(form)
            continue
        st = allfull_steady(width, height, fps, form, scale=1.0, **kw)
        if st["late"] == 0 and st["left_out"] == 0:
            if form == "mono" and want == "auto":
                why = ("has no room for its pad bytes" if no_pad else
                       f"does not keep {width}x{height} on time")
                print(f"  note: stereo sound {why} at {float(fps):g} fps; encoding mono "
                      f"sound. --direct-sound stereo forces stereo.")
            return form, st
        walked.append(form)
    if not walked:
        raise SystemExit(_pad_refusal("uncompressed", fps, no_pad))
    raise SystemExit(_allfull_refusal(width, height, fps, tuple(walked), tuple(no_pad), **kw))


def sparse_timeline(frames_rgb, scene_of, form, dither=None, hold="hidden", *, palettes=None,
                    dither_mode=None, fps=25.0, costs=None, palette_wait=True,
                    raster=nxv2switch.BENCH, leave_rule="return", all_full=False, **kw):
    """Walk a clip as the player plays it on three screens. frames_rgb
    (N, H, W, 3); scene_of one non-decreasing scene id a frame; palettes one
    (256, 3) a scene; costs overrides SPARSE_K entries; kw (transport_factor,
    stall_budget) reach the clock's full picture price.

    all_full: every picture full, kind 1 when the previous shown picture's
    scene differs, else kind 0, quantised with no hold reference; on_time
    then counts every picture. A kind 1 the next shown picture would follow
    with another kind 1 (a one-frame scene) is left out (kind 3), so no
    picture waits for a palette switch.

    Section 0 is sound only (kind 3, silent). Frame k belongs to section
    k + 1, released at kP, due at D = (k + 1)P. Picture j is painted over
    screen j mod 3, which showed picture j - 3; it is full when that screen
    holds another scene or nothing (kind 1 when picture j - 1's scene
    differs), else the cheaper of sparse (nxv2sparse.plan_picture, GAP) and
    full. It is quantised hold-steady against that screen's picture, or with
    hold "previous" against picture j - 1. SparseClock gives the paint, the
    switch (nxv2switch) and the return. Left out (kind 3, screens untouched):
    leave_rule "return" (default) when t_ret - D > (1 - SPARSE_LATE_MARGIN) P
    or S lands after the next due point D + P; "switch" (comparison only) when
    max(S, t_ret) - D passes that bound."""
    sp = nxv2sparse
    if hold not in SPARSE_HOLDS:
        raise ValueError(f"hold must be hidden or previous, got {hold!r}")
    if leave_rule not in SPARSE_LEAVE_RULES:
        raise ValueError(f"leave_rule must be switch or return, got {leave_rule!r}")
    frames_rgb = np.asarray(frames_rgb)
    n, h, w = frames_rgb.shape[:3]
    scene_of = np.asarray(scene_of)
    amp, mode = _dither_amp(dither), _dither_mode(dither_mode)
    if palettes is None:
        palettes = {}
        for s in np.unique(scene_of):
            at = np.flatnonzero(scene_of == s)
            palettes[int(s)] = scene_palette(frames_rgb, int(at[0]), int(at[-1]) + 1,
                                             amplitude=amp, mode=mode)
    clock = SparseClock(w, h, fps, form, costs=costs, palette_wait=palette_wait, raster=raster,
                        **kw)
    k_, c = clock.k, clock.c
    _sparse_guarantee(c, form, raster.lines * raster.line_t,
                      "uncompressed" if all_full else "compressed")
    P, bound = clock.P, (1.0 - SPARSE_LATE_MARGIN) * clock.P + _SPARSE_EPS
    full_sectors = raw_layout(w, h, 320)["sectors"]
    nscr = sp.SCREENS
    screens = [np.zeros((sp.SURFACE_W, sp.SURFACE_H), np.uint8) for _ in range(nscr)]
    info = [None] * nscr                        # (scene, idx) of each screen's picture
    j = 0                                       # pictures shown so far
    sections = [SparseSection(sp.KIND_NONE)]
    k = 0
    lone = None         # all-full: state before the last shown picture while it is a kind 1
    ahead = mode == DITHER_MODE_OFFSET and QUANT_AHEAD > 0
    filled = 0          # frames before this one were filled ahead
    try:
        while k < n:
            R, D = k * P, (k + 1) * P
            sc = int(scene_of[k])
            pal = palettes[sc]
            slot = j % nscr
            under = info[slot]
            last = info[(j - 1) % nscr] if j else None
            if all_full and lone is not None and (last is None or last[0] != sc):
                # a kind 1 would follow a kind 1 (a one-frame scene): that one is left out
                k0, t_cpu, prev, ns, j, s0, scr0, info0 = lone
                lone = None
                clock.t_cpu, clock.prev = t_cpu, prev
                del sections[ns:]
                screens[s0], info[s0] = scr0, info0
                st, en = clock.none(k0 * P)
                sections.append(SparseSection(sp.KIND_NONE, src=k0, start=st, end=en, ret=en))
                k = k0 + 1
                continue
            ref = under if hold == "hidden" else last
            prev = ref[1] if ref is not None and ref[0] == sc and not all_full else None
            if ahead and k >= filled:
                # the targets dither_quantize builds, so the keys match
                filled = min(n, k + QUANT_AHEAD)
                _quant_ahead_fill([ordered_dither(frames_rgb[i], amp) for i in range(k, filled)],
                                  [palettes[int(scene_of[i])] for i in range(k, filled)])
            idx, decd = dither_quantize(frames_rgb[k], pal, amp, mode, prev_idx=prev,
                                        hysteresis_eps=HYSTERESIS_EPS if prev is not None else None)
            tgt = sp.to_memory(idx.T, w, h, base=screens[slot])
            forced = under is None or under[0] != sc
            new_pal = last is None or last[0] != sc
            if forced or all_full:
                kind = sp.KIND_FULL_PAL if new_pal else sp.KIND_FULL
                work = c["full"][new_pal]
                picture = None
            else:
                plan = sp.plan_picture(screens[slot], tgt, gap=sp.GAP, height=h)
                ws = sparse_picture_t(plan, form, k_) if plan is not None else None
                if plan is None or c["full"][False] <= ws or plan.sectors > full_sectors:
                    kind, work, picture = sp.KIND_FULL, c["full"][False], None
                else:
                    kind, work, picture = sp.KIND_SPARSE, ws, sp.picture_bytes(plan)
            r = clock.picture(kind, work, R, D)
            if leave_rule == "switch":
                out = max(r["s"], r["ret"]) - D > bound
            else:
                out = r["ret"] - D > bound or r["s"] > D + P + _SPARSE_EPS
            if out:
                st, en = clock.none(R)
                sections.append(SparseSection(sp.KIND_NONE, src=k, start=st, end=en, ret=en))
                k += 1
                continue
            if all_full:
                lone = ((k, clock.t_cpu, clock.prev, len(sections), j, slot, screens[slot], info[slot])
                        if kind == sp.KIND_FULL_PAL else None)
            clock.commit(r)
            if picture is None:
                picture = idx.T.tobytes()
            sections.append(SparseSection(
                kind, src=k, picture=picture,
                pal=build_palette_block(pal) if kind == sp.KIND_FULL_PAL else None,
                idx=idx, start=r["start"], end=r["end"], switch=r["s"], ret=r["ret"],
                late=(r["s"] - D) / P, forced=forced, on_time=r["end"] <= D + _SPARSE_EPS,
                changed=int(np.count_nonzero(screens[slot] != tgt)),
                psnr=psnr(frames_rgb[k], decd), how=r["how"], window=r["window"],
                wait_screen=r["wait_screen"], wait_pal=r["wait_pal"]))
            screens[slot] = tgt
            info[slot] = (sc, idx)
            j += 1
            k += 1
    finally:
        _QUANT_AHEAD.clear()
    tl = SparseTimeline(sections, form, hold, float(fps), P, n, all_full=all_full)
    pics = [s for s in sections if s.kind != sp.KIND_NONE]
    timed = pics if all_full else [s for s in pics if not s.forced]
    tl.late = sum(not s.on_time for s in pics)
    tl.shown = len(pics)
    tl.on_time = sum(s.on_time for s in timed) / len(timed) if timed else 1.0
    tl.avg_fps = float(fps) * len(pics) / n if n else 0.0
    tl.left_out_frames = [s.src for s in sections[1:] if s.kind == sp.KIND_NONE]
    tl.left_out = len(tl.left_out_frames)
    tl.forced_full = sum(s.forced for s in pics)
    tl.worst_late = max((s.late for s in pics), default=0.0)
    tl.direct = sum(s.how == "direct" for s in pics)
    tl.copper = sum(s.how == "copper" for s in pics)
    tl.next_window = sum(s.how == "next" for s in pics)
    tl.screen_waits = sum(s.wait_screen > 0 for s in pics)
    tl.palette_waits = sum(s.wait_pal > 0 for s in pics)
    return tl


def sparse_sections(tl, audio_bytes, abytes_real, abytes_pad):
    """The clip's section bytes: section 0 silent, section k + 1 carrying
    source frame k's sound, whatever its kind."""
    out = []
    for i, s in enumerate(tl.sections):
        snd = (bytes([SILENCE_U8]) * abytes_real if i == 0
               else audio_bytes[(i - 1) * abytes_real:i * abytes_real])
        out.append(emit_sparse_section(snd, abytes_pad, s.kind, s.picture, s.pal))
    return out


def sparse_messages(tl, mono_from=None):
    """Author lines for a timeline; mono_from: the stereo timeline auto
    sound turned down."""
    lines = [f"plays at {tl.avg_fps:.1f} frames a second on average; "
             f"{on_time_txt(tl.on_time)} in 100 frames arrive on time; "
             f"{tl.left_out} of {tl.frames} frames are left out"]
    if mono_from is not None:
        lines.append(f"sound is mono: with stereo sound only {round(100 * mono_from.on_time)} in 100 "
                     f"frames would arrive on time ({round(100 * SPARSE_AUTO_STEREO)} needed for "
                     f"stereo); --direct-sound stereo keeps stereo")
    if tl.on_time < 0.5:
        lines.append("more frames arrive on time with a lower --dither"
                     + (" or mono sound (--direct-sound mono)" if tl.form == "stereo" else ""))
    return lines


def _encode_sparse(ex, width, height, fps_val, out_path, *, sound, hold="hidden",
                   report_path=None, dither_amp=None, dither_mode=None, scenes=None,
                   timeline=None, mono_from=None, route_info=None, all_full=False, **kw):
    """Sparse encode of an extracted clip in one sound form (ex from
    _extract_source(raw=True) with that form's channels). sound "stereo" or
    "mono"; scenes and timeline are reused when given; mono_from is the
    stereo timeline auto sound turned down, for the message; route_info as
    _encode_raw's. all_full (or an all-full timeline): full pictures only,
    any width 4-320 centred on the 320 surface, mode "allfull"; kw
    (transport_factor, stall_budget) as sparse_timeline's."""
    if sound not in RAW_K:
        raise ValueError(f"sound must be stereo or mono, got {sound!r}")
    channels = 2 if sound == "stereo" else 1
    if ex["channels"] != channels:
        raise ValueError(f"ex carries {ex['channels']} channel(s), {sound} needs {channels}")
    all_full = timeline.all_full if timeline is not None else all_full
    sw, _ = raw_surface(width, height, "320" if all_full else "auto")
    if sw != 320:
        raise ValueError(f"a sparse clip needs the 320 surface; {width}x{height} sits on {sw}")
    geo = raw_layout(width, height, 320)
    scene_of, pals, cuts = scenes or sparse_scenes(ex, dither_amp, dither_mode)
    tl = timeline or sparse_timeline(ex["orig"], scene_of, sound, dither_amp, hold, palettes=pals,
                                     dither_mode=dither_mode, fps=fps_val, all_full=all_full, **kw)
    mode = "allfull" if all_full else "sparse"
    secs = sparse_sections(tl, ex["audio_bytes"], ex["abytes_real"], ex["abytes_pad"])
    n = tl.frames
    total = HEADER_SIZE + sum(len(s) for s in secs)
    total_size_check(total, n, "uncompressed" if all_full else "compressed", width, height, fps_val,
                     channels)
    header = pack_header(
        width=320, height=height, fps=fps_val, channels=channels, arate=ex["rate"],
        frame_count=n, audio_bytes_per_frame=ex["abytes_real"],
        ring_start_margin_blocks=geo["cap_blocks"], per_frame_cap_blocks=geo["cap_blocks"],
        flags=FLAG_DELTA_STREAM | FLAG_DIRECT_SERVE | FLAG_RAW, raw_width=width, sparse=True)
    with open(Path(out_path), "wb") as f:
        f.write(header)
        for s in secs:
            f.write(s)
    for line in ([] if all_full else sparse_messages(tl, mono_from)):
        print(f"  {line}")
    pics = [s for s in tl.sections if s.kind != nxv2sparse.KIND_NONE]
    ps = np.array([s.psnr for s in pics])
    hist = {"sparse": sum(s.kind == nxv2sparse.KIND_SPARSE for s in pics),
            "full": sum(s.kind != nxv2sparse.KIND_SPARSE for s in pics), "left_out": tl.left_out}
    report = BuildReport(
        mode=mode, shape=(width, height), fps=fps_val, frames=n,
        mean_psnr=float(ps.mean()) if len(ps) else 0.0,
        worst_psnr=float(ps.min()) if len(ps) else 0.0,
        total_bytes=total, seconds_per_mb=(n / fps_val) / (total / (1024 * 1024)),
        keyframes=hist["full"], degradation_events=0, binding_budget_histogram=hist,
        sparse_avg_fps=tl.avg_fps, sparse_on_time=tl.on_time, sparse_left_out=tl.left_out,
        sparse_forced_full=tl.forced_full, sparse_worst_late=tl.worst_late,
        sparse_sound=sound, sparse_hold=hold, sparse_direct=tl.direct, sparse_copper=tl.copper,
        sparse_next_window=tl.next_window, sparse_screen_waits=tl.screen_waits,
        sparse_palette_waits=tl.palette_waits, sparse_late=tl.late,
        **{"route": mode, **(route_info or {})})
    if report_path:
        import dataclasses
        import json
        with open(report_path, "w") as f:
            json.dump(dict(dataclasses.asdict(report), shape=list(report.shape),
                           scene_cuts=cuts, auto_budget_ladder=[], kf_span_ranges=[],
                           kf_triggers={}, kf_roll_events=0, kf_roll_frames=0,
                           kf_roll_windows=[], kf_roll_pending=0,
                           sparse_left_out_frames=tl.left_out_frames), f, indent=1)
    return report


def sparse_shape(shape, typed=None):
    """(width, height) of a compressed-route shape: a preset or (w, h) that
    sits on the 320 surface. SystemExit, naming --direct, otherwise. typed: the
    option as the author gave it, named in place of --shape WxH."""
    if shape is None or isinstance(shape, str):
        width, height = resolve_shape(shape)
    else:
        width, height = int(shape[0]), int(shape[1])
    txt = f"{width}x{height}"
    named = typed or f"--shape {txt}"
    if not (RAW_W_STEP <= width <= 320 and width % RAW_W_STEP == 0 and 1 <= height <= 256):
        raise SystemExit(f"error: {named}: the compressed route takes width 4-320 in steps "
                         f"of 4 and height 1-256; --direct takes the same shapes uncompressed")
    if raw_surface(width, height, "auto")[0] != 320:
        raise SystemExit(f"error: {named}: the compressed route plays only on the 320 wide "
                         f"screen; {txt} plays at full rate uncompressed with --direct")
    return width, height


# The best fit is written to 2 places (under 0.005 off the rate its whole sample
# count plays, e.g. 810 -> 19.2901 as 19.29; 16.67 -> 937, 16.6756): under 0.01 fps is rounding.
ROUTE_RATE_TOL = 0.01
# The fallback's on-time floor: a compressed plan under this share on time goes uncompressed.
ROUTE_ON_TIME_MIN = 0.10

# Endings of the automatic route notes; vidtune matches them (encoderun.encoder_warnings).
ROUTE_NOTE_RAW = "; encoding uncompressed. --compressed keeps it compressed."
ROUTE_NOTE_KEPT = "; keeping it compressed."
ROUTE_NOTES = (ROUTE_NOTE_RAW, ROUTE_NOTE_KEPT)
# Ending of the all-full note on frames left out (back-to-back scene cuts, or lateness).
ROUTE_NOTE_CUTS = " frames, at scene cuts on consecutive frames or where a frame would be late."


def _route_below(avg, best):
    """True when a sparse plan's average rate is lower than the best-fit uncompressed rate."""
    return avg < best - ROUTE_RATE_TOL


def on_time_txt(share):
    """A plan's on-time share in 100, whole; one decimal (rounded down) where the
    whole figure would read as ROUTE_ON_TIME_MIN's own. Every author line uses it."""
    whole = round(100 * share)
    if whole >= round(100 * ROUTE_ON_TIME_MIN) and share < ROUTE_ON_TIME_MIN:
        return f"{math.floor(1000 * share + 1e-9) / 10:.1f}"
    return f"{whole}"


def _route_fps_txt(avg, best):
    """(avg, best) as text with the same places: at least 1 and best's own,
    more until avg reads below best."""
    d = max(1, len(f"{best:g}".partition(".")[2]))
    while float(f"{avg:.{d}f}") >= float(f"{best:.{d}f}") and d < 6:
        d += 1
    return f"{avg:.{d}f}", f"{best:.{d}f}"


def _typed_allfull(width, height, fps, sound, **kw):
    """(fps, form) when the uncompressed route holds an author's rate at this
    shape (allfull_pick_sound, x1.00, as --direct --fps), else None."""
    import contextlib
    import io
    try:
        raw_surface(width, height, 320)
        with contextlib.redirect_stdout(io.StringIO()):
            return float(fps), allfull_pick_sound(width, height, fps, sound, **kw)[0]
    except SystemExit:
        return None


def typed_rate_warning(avg, on_time, fps, shape_txt, fit):
    """The warning of a clip kept compressed because the uncompressed route
    cannot hold the author's rate; fit is uncompressed_best_fit's rate or None."""
    fps_txt = f"{float(fps):g}"
    if _route_below(avg, fps):
        avg_txt = _route_fps_txt(avg, fps)[0]
    else:
        avg_txt = f"{avg:.{max(1, len(fps_txt.partition('.')[2]))}f}"
    tail = (f" (its fastest steady rate there is {fit:g}). Leave --fps out to let the encoder "
            f"choose, give --fps {fit:g}, or use a smaller shape." if fit else
            f" or at any steady rate below it. Leave --fps out to let the encoder choose, or use "
            f"a smaller shape.")
    return (f"warning: this clip cannot keep the {fps_txt} frames a second asked for: compressed "
            f"plays it at {avg_txt} frames a second on average with {on_time_txt(on_time)} in 100 "
            f"frames on time, and the uncompressed route cannot hold {shape_txt} at {fps_txt}{tail}")


def _try_allfull_route(src_path, out_path, width, height, best, route_info, **kw):
    """The all-full route at an automatic best fit (rate, form): (report, held
    lines) when it writes the clip, (None, reason) when it refuses. Every
    refusal is a SystemExit raised before the write (size, extraction), so the
    file is untouched. Its lines are held for the caller to print after its note;
    its stderr too, dropped on a refusal (the compressed encode prints its own)."""
    import contextlib
    import io
    rate, form = best
    buf, err = io.StringIO(), io.StringIO()
    at = f"{width}x{height} and {rate:g} frames a second"
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            report = _encode_allfull_route(src_path, out_path, width, height, rate,
                                           **dict(kw, direct_sound=form), route_info=route_info,
                                           explicit=False)
    except ClipTooLong:
        return None, f"this clip is too long for the uncompressed route at {at}"
    except SystemExit as e:
        why = str(e).removeprefix("error: ").split(". ")[0].rstrip(".")
        return None, f"the uncompressed route cannot write this clip at {at} ({why})"
    sys.stderr.write(err.getvalue())
    return report, buf.getvalue()


def _encode_raw_route(src_path, out_path, width, height, fps_val, *, start, duration, ffmpeg,
                      dither_amp, dither_mode, retime, prefilter, direct_surface="auto",
                      direct_sound="auto", direct_transport_factor=None, stall_budget="off",
                      report_path=None, route_info=None):
    """The raw route of encode() (DIRECT_LAYOUT "raw", test scripts): sound
    form, extraction, cut check, write. SystemExit on a shape over rate,
    RawCutRefusal on cuts it cannot play."""
    surface_width, _ = raw_surface(width, height, direct_surface)
    kw = dict(transport_factor=direct_transport_factor, stall_budget=stall_budget)
    # the sound form depends on shape and rate only: chosen before extraction
    form, chk = raw_pick_sound(width, height, surface_width, fps_val, direct_sound, **kw)
    channels = 2 if form == "stereo" else 1

    def extract(ch):
        return _extract_source(src_path, width, height, fps_val, start, duration, ffmpeg,
                               dither_amp, dither_mode=dither_mode, retime=retime,
                               prefilter=prefilter, raw=True, channels=ch)

    ex = extract(channels)
    sound = direct_sound
    if direct_sound == "auto" and form == "stereo":
        # cuts that outrun stereo: mono with a warning, re-extracted as an explicit mono encode
        cut_form, _debt, warn = raw_cut_sound(raw_palette_flags(ex)[1], width, height,
                                              direct_surface, fps_val, "auto", "stereo", **kw)
        if cut_form == "mono":
            print(f"  {warn}")
            channels, sound = 1, "mono"
            form, chk = raw_pick_sound(width, height, surface_width, fps_val, "mono", **kw)
            ex = extract(1)
    # printed after the cut decision so it names the form encoded
    print(f"  raw direct: {surface_width} surface, {form} sound, utilization "
          f"{_util_txt(chk['utilization'])} on a frame without a palette")
    report = _encode_raw(ex, width, height, fps_val, out_path, surface=direct_surface,
                         channels=channels, gate=True, report_path=report_path,
                         dither_amp=dither_amp, dither_mode=dither_mode,
                         direct_transport_factor=direct_transport_factor,
                         stall_budget=stall_budget, sound=sound, route_info=route_info)
    advice = cadence_note(fps_val)
    if advice:
        print(f"  {advice}")
    return report


ALLFULL_SURFACE_REFUSAL = ("error: --direct-surface 256: uncompressed clips play on the 320 wide "
                           "screen; a 256 wide picture sits in its middle")


def _encode_allfull_route(src_path, out_path, width, height, fps, *, start, duration, ffmpeg,
                          dither_amp, dither_mode, retime, prefilter, direct_sound="auto",
                          direct_transport_factor=None, stall_budget="off", report_path=None,
                          route_info=None, explicit=True):
    """The uncompressed route, written all-full on the 320 surface. fps None:
    uncompressed_best_fit up to 25; else allfull_pick_sound at fps, refused
    before extraction. explicit False (an automatic choice whose caller names
    the rate): no rate or sound note."""
    raw_surface(width, height, "320")
    kw = {}
    if direct_transport_factor is not None:
        kw["transport_factor"] = float(direct_transport_factor)
    if stall_budget != "off":
        kw["stall_budget"] = stall_budget
    if explicit and "transport_factor" in kw:
        print(f"  note: --direct-transport-factor {kw['transport_factor']:g} scales the "
              f"uncompressed timing's per-byte term for this encode")
    if fps is None:
        best = uncompressed_best_fit(width, height, 25, direct_sound, **kw)
        if best is None:
            label = "stereo or mono" if direct_sound == "auto" else direct_sound
            raise SystemExit(f"error: the uncompressed route cannot keep {width}x{height} on time "
                             f"at any rate up to 25 fps with {label} sound{_raw_factor_txt(kw)}. "
                             f"Use a smaller shape.")
        fps_val, form = best
        if explicit:
            print(f"  note: uncompressed: {fps_val:g} frames a second, the fastest rate up to 25 "
                  f"at which {width}x{height} keeps up")
            if form == "mono" and direct_sound == "auto":
                print(f"  note: stereo sound does not keep {width}x{height} on time at "
                      f"{fps_val:g} fps; encoding mono sound. --direct-sound stereo forces stereo.")
    else:
        fps_val = float(fps)
        if explicit:
            form, _st = allfull_pick_sound(width, height, fps_val, direct_sound, **kw)
        else:
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                form, _st = allfull_pick_sound(width, height, fps_val, direct_sound, **kw)
    ex = _extract_source(src_path, width, height, fps_val, start, duration, ffmpeg, dither_amp,
                         dither_mode=dither_mode, retime=retime, prefilter=prefilter, raw=True,
                         channels=2 if form == "stereo" else 1)
    scenes = sparse_scenes(ex, dither_amp, dither_mode)
    tl = sparse_timeline(ex["orig"], scenes[0], form, dither_amp, palettes=scenes[1],
                         dither_mode=dither_mode, fps=fps_val, all_full=True, **kw)
    if tl.left_out:
        print(f"  note: uncompressed leaves out {tl.left_out}{ROUTE_NOTE_CUTS}")
    advice = cadence_note(fps_val)
    if advice:
        print(f"  {advice}")
    return _encode_sparse(ex, width, height, fps_val, out_path, sound=form,
                          report_path=report_path, dither_amp=dither_amp, dither_mode=dither_mode,
                          scenes=scenes, timeline=tl,
                          route_info={"route": "allfull", **(route_info or {})})


def _encode_sparse_route(*args, **kw):
    """_encode_sparse_route_walks with the nearest-colour memo on for the
    whole encode, so each frame is solved once across the sound walks."""
    _quant_memo_enable()
    try:
        return _encode_sparse_route_walks(*args, **kw)
    finally:
        _quant_memo_disable()


def _encode_sparse_route_walks(src_path, out_path, shape, fps, report_path, start, duration,
                               ffmpeg, dither, dither_mode, retime, prefilter, sound, hold,
                               direct_transport_factor, route=None, fallback=False,
                               stall_budget="off"):
    """encode() without direct: extract, walk, pick the sound, write sparse.
    route None: sparse, no comparison. "compressed": the plan (after auto
    sound) against uncompressed_best_fit: below its rate, or under
    ROUTE_ON_TIME_MIN on time, fallback writes all-full at the best fit instead
    (kept sparse when that refuses, _try_allfull_route), else a warning. With
    fallback and an author's fps the comparison is against fps itself: all-full
    only at fps where it holds (_typed_allfull), else sparse, with
    typed_rate_warning only where the plan would fall back untyped (below the
    best fit up to fps, or under ROUTE_ON_TIME_MIN on time). With fallback, direct_transport_factor and stall_budget
    reach the best fit and the all-full encode, as --direct with them writes."""
    if sound not in ("auto", "stereo", "mono"):
        raise ValueError(f"sound must be auto, stereo or mono, got {sound!r}")
    if route not in (None, "compressed"):
        raise ValueError(f"route must be None or compressed, got {route!r}")
    width, height = sparse_shape(shape)
    fps_val = 25.0 if fps is None else float(fps)
    amp, dmode = _dither_amp(dither), _dither_mode(dither_mode)
    shape_txt = f"{width}x{height}"
    info = dict(route="sparse", route_fallback=False, uncompressed_fps=None, route_reason=None)
    pad = [f for f in (("stereo", "mono") if sound == "auto" else (sound,))
           if not _allfull_pad_ok(fps_val, f)]
    if len(pad) == (2 if sound == "auto" else 1):
        raise SystemExit(_pad_refusal("compressed", fps_val, pad))
    raw_kw = {}
    if fallback and route:
        if direct_transport_factor is not None:
            raw_kw["transport_factor"] = float(direct_transport_factor)
        if stall_budget != "off":
            raw_kw["stall_budget"] = stall_budget
    elif direct_transport_factor is not None or stall_budget != "off":
        print("  note: --direct-transport-factor and --stall-budget have no effect on a clip "
              "kept compressed")
    # an author's rate (fps given, no route): uncompressed only at that rate, else kept and warned
    typed = route == "compressed" and fallback and fps is not None
    fit = None
    if typed:
        best = _typed_allfull(width, height, fps_val, sound, **raw_kw)
        if best is None:
            fit = uncompressed_best_fit(width, height, fps_val, sound, **raw_kw)
    else:
        best = uncompressed_best_fit(width, height, fps_val, sound, **raw_kw) if route else None
    full_kw = dict(start=start, duration=duration, ffmpeg=ffmpeg, dither_amp=amp,
                   dither_mode=dmode, retime=retime, prefilter=prefilter, report_path=report_path,
                   direct_transport_factor=direct_transport_factor if raw_kw else None,
                   stall_budget=raw_kw.get("stall_budget", "off"))

    def extract(channels, **kw):
        return _extract_source(src_path, width, height, fps_val, start, duration, ffmpeg, amp,
                               dither_mode=dmode, retime=retime, prefilter=prefilter, raw=True,
                               channels=channels, **kw)

    # auto sound: mono where stereo leaves no pad bytes, stereo where mono leaves none
    form = "mono" if sound == "mono" or (sound == "auto" and "stereo" in pad) else "stereo"
    if sound == "auto" and form == "mono":
        print(f"  note: stereo sound leaves no room for its pad bytes at {fps_val:g} fps; "
              f"encoding mono sound.")
    ex = extract(2 if form == "stereo" else 1)
    scenes = sparse_scenes(ex, amp, dmode)
    tl = sparse_timeline(ex["orig"], scenes[0], form, amp, hold, palettes=scenes[1],
                         dither_mode=dmode, fps=fps_val)
    mono_from = None
    if sound == "auto" and form == "stereo" and "mono" not in pad \
            and tl.on_time < SPARSE_AUTO_STEREO:
        mono_from, form = tl, "mono"
        ex = extract(1, reuse=ex)
        tl = sparse_timeline(ex["orig"], scenes[0], form, amp, hold, palettes=scenes[1],
                             dither_mode=dmode, fps=fps_val)
    poor = typed and (_route_below(tl.avg_fps, fps_val) or tl.on_time < ROUTE_ON_TIME_MIN)
    if typed and not best:
        info["uncompressed_fps"] = fit[0] if fit else None
        # warned only where no typed rate would have fallen back: below the fit, or rarely on time
        if fit and (_route_below(tl.avg_fps, fit[0]) or tl.on_time < ROUTE_ON_TIME_MIN):
            info["route_reason"] = "fps"
            print(f"  {typed_rate_warning(tl.avg_fps, tl.on_time, fps_val, shape_txt, fit and fit[0])}")
    elif typed:
        info["uncompressed_fps"] = best[0]
        if poor:
            if best[0] != fps_val:
                _quant_memo_disable()   # another rate: no stored solve can hit
            keeps = f"the uncompressed route keeps {shape_txt} at"
            if _route_below(tl.avg_fps, fps_val):
                reason = "rate"
                avg_txt, rate_txt = _route_fps_txt(tl.avg_fps, fps_val)
                body = (f"compressed plays this clip at {avg_txt} frames a second on average, below "
                        f"the {rate_txt} asked for; {keeps} {fps_val:g} frames a second")
            else:
                reason = "on_time"
                body = (f"compressed shows {on_time_txt(tl.on_time)} in 100 frames of this clip on "
                        f"time, under the {round(100 * ROUTE_ON_TIME_MIN)} in 100 the kit's default "
                        f"route accepts; {keeps} the {fps_val:g} frames a second asked for")
            report, held = _try_allfull_route(src_path, out_path, width, height, best,
                                              dict(route_fallback=True, uncompressed_fps=best[0],
                                                   route_reason=reason), **full_kw)
            if report:
                print(f"  note: {body}{ROUTE_NOTE_RAW}")
                sys.stdout.write(held)
                return report
            print(f"  note: {body}, but {held}{ROUTE_NOTE_KEPT}")
    elif route == "compressed" and best:
        info["uncompressed_fps"] = best[0]
        body = None
        if _route_below(tl.avg_fps, best[0]):
            reason = "rate"
            avg_txt, best_txt = _route_fps_txt(tl.avg_fps, best[0])
            body = (f"compressed plays this clip at {avg_txt} frames a second on average, below "
                    f"the {best_txt} the uncompressed route gives it at {shape_txt}")
        elif tl.on_time < ROUTE_ON_TIME_MIN:
            reason = "on_time"
            body = (f"compressed shows {on_time_txt(tl.on_time)} in 100 frames of this clip "
                    f"on time, under the {round(100 * ROUTE_ON_TIME_MIN)} in 100 the kit's default "
                    f"route accepts; the uncompressed route gives it {best[0]:g} frames a second "
                    f"at {shape_txt}")
        if body and not fallback:
            print(f"  warning: {body}.")
        elif body:
            # decided before announced: the all-full attempt's lines are held
            if best[0] != fps_val:
                _quant_memo_disable()   # another rate: no stored solve can hit
            report, held = _try_allfull_route(src_path, out_path, width, height, best,
                                              dict(route_fallback=True, uncompressed_fps=best[0],
                                                   route_reason=reason), **full_kw)
            if report:
                print(f"  note: {body}{ROUTE_NOTE_RAW}")
                sys.stdout.write(held)
                return report
            print(f"  note: {body}, but {held}{ROUTE_NOTE_KEPT}")
    if form in pad:
        raise SystemExit(_pad_refusal("compressed", fps_val, (form,)))
    if raw_kw:
        names = [n for n, k in (("--direct-transport-factor", "transport_factor"),
                                ("--stall-budget", "stall_budget")) if k in raw_kw]
        print(f"  note: {' and '.join(names)} applied only to the uncompressed comparison; the "
              f"clip stays compressed, where {'it has' if len(names) == 1 else 'they have'} "
              f"no effect.")
    print(f"  compressed: {width}x{height}, {form} sound, colours held steady against the "
          f"{'screen being painted' if hold == 'hidden' else 'previous picture'}")
    return _encode_sparse(ex, width, height, fps_val, out_path, sound=form, hold=hold,
                          report_path=report_path, dither_amp=amp, dither_mode=dmode,
                          scenes=scenes, timeline=tl, mono_from=mono_from, route_info=info)


def stream_gate_stats(result, ex, width, height, fps):
    """The shipped supply gate's own arithmetic over an encode_clip()
    result, factored out so the auto-budget search below and encode()'s
    refusal path measure the SAME number (a search that optimised
    against a second, near-copy of the gate is how a converged budget
    ends up refused). Returns (projected_total_bytes, stats-or-None);
    None means the gate does not apply - the file loads resident, or
    there are no frames."""
    payloads = result["payloads"]
    n = len(payloads)
    projected_total = HEADER_SIZE + sum(
        ex["abytes_pad"] + ((len(p) + 511) // 512) * 512 for p in payloads)
    if not n or projected_total <= STREAM_RESIDENT_POOL_B:
        return projected_total, None
    mean_t = sum(result["per_frame"]["t"]) / n
    mean_demand = (projected_total - HEADER_SIZE) / n
    return projected_total, stream_supply_check(
        mean_t, mean_demand, ex["abytes_pad"], fps, width, height,
        audio_real_bytes=ex.get("abytes_real"))


def auto_stream_budget(ex, width, height, fps, *, cap_bytes_frac=0.65,
                        merge_gaps=True, hysteresis=True,
                        staleness_refresh=True, dither_amp=None,
                        dither_mode=None, target_util=None,
                        max_probes=AUTO_BUDGET_MAX_PROBES, tile_slack=None,
                        kf_cadence_s=None):
    """SP17 T1. Derives the --stream-budget for this clip instead of
    making the author guess one, and returns the winning encode with it
    so nothing is encoded twice. Result dict: budget, result (the
    encode_clip() output at that budget), stats (its gate stats, None
    when the file loads resident), projected_total, probes (list of
    (budget, util-or-None) in the order tried), elapsed, resident,
    target.

    SEARCH. Utilization rises smoothly and monotonically with the budget
    (SP17 E2's ladder: 0.40/0.55/0.70/0.85 -> 0.56/0.74/0.89/1.00), so
    the search is an interpolation, not a bisection:

      probe 1   budget 1.00 - the honest ceiling. If the file is
                resident, or already fits at 1.00, that IS the answer
                and the search stops here at one encode pass.
      probe 2   the supply gate's own linear solve from that 1.00
                measurement (scale busy + the payload part of the fetch,
                hold the invariant audio pad). SP17 E3 measured that the
                gate's suggestion OSCILLATES near the ceiling - refused
                at 0.90 it suggests 0.88, refused at 0.88 it suggests
                0.89 - so a suggestion-following loop never converges.
                Only the FIRST suggestion, from the 1.00 refusal, is
                admissible, and that is the only place it is used here.
      probe 3+  secant / regula falsi on MEASURED utilization through
                the last two probes, clamped inside whatever bracket the
                search has established.

    Budgets are quoted to two decimals throughout - the value the report
    line prints is the value that reproduces the file by hand, and the
    finite grid also makes the loop terminate.

    NEVER RETURNS A REFUSED BUDGET. Only a probe that MEASURED at or
    under the target is returned; failing that, the least-loaded probe
    still at or under 1.00 (see the winner block at the end). If every
    probe was over 1.00 the search returns budget None and leaves
    encode() to raise the gate's own refusal message, which names the
    remedies a budget cannot fix (smaller shape, lower fps, shorter
    clip).

    PLATEAU. Utilization is monotone in the budget but not everywhere
    RESPONSIVE to it: above the point where the caps bind, the content
    sets the demand and cutting the budget buys nothing. The search
    detects that flat region and refuses to descend into starvation for
    a margin it cannot reach (AUTO_BUDGET_MIN_SLOPE), reporting the
    outcome as content-limited.

    COST. The nearest-colour palette solve is 85% of an encode pass and
    depends only on (frame pixels, palette), never on the budget, so the
    passes share one memo (see _quant_memo_solve) - after the first pass
    a probe costs about a fifth of a full encode. Measured (SP17 T1): 1
    pass when the ceiling already fits, 2 when the clip is
    content-limited, 4-5 on genuinely over-demanding footage;
    max_probes caps it."""
    import time
    target = AUTO_BUDGET_TARGET_UTIL if target_util is None else float(target_util)
    t0 = time.time()
    probes = []          # (budget, util or None) in probe order
    measured = []        # (budget, util) - the secant's own history
    kept = []            # (budget, util, result, stats, projected_total)
    budget = 1.00
    tried = set()
    plateau = False

    _quant_memo_enable()
    try:
        for k in range(max_probes):
            tried.add(budget)
            res = encode_clip(ex["orig"], ex["chg"], ex["po_ceil"], width,
                               height, fps, cap_bytes_frac=cap_bytes_frac,
                               budget_scale=budget, merge_gaps=merge_gaps,
                               hysteresis=hysteresis,
                               staleness_refresh=staleness_refresh,
                               dither_amp=dither_amp, dither_mode=dither_mode,
                               tile_slack=tile_slack,
                               po_ceil_lm=ex.get("po_ceil_lm"),
                               abytes_pad=ex.get("abytes_pad"),
                               kf_cadence_s=kf_cadence_s)
            proj, stats = stream_gate_stats(res, ex, width, height, fps)
            if stats is None:
                # Resident (or empty): no supply gate applies at all.
                probes.append((budget, None))
                if not kept:
                    # The ceiling itself loads resident - that IS the
                    # answer, at one encode pass.
                    return dict(budget=budget, result=res, stats=None,
                                projected_total=proj, probes=probes,
                                elapsed=time.time() - t0, resident=True,
                                target=target, plateau=False)
                # A LOWER budget shrank the file under the resident pool
                # while the ceiling was over it. That is feasible by
                # definition (nothing to stream), so record it as fully
                # unloaded and stop - descending further can only cost
                # picture. A higher budget that already met the target
                # still outranks it in the winner block below.
                kept.append((budget, 0.0, res, None, proj))
                break
            util = stats["utilization"]
            probes.append((budget, util))
            kept.append((budget, util, res, stats, proj))
            feasible = [p for p in kept if p[1] <= 1.0]
            at_target = [p for p in kept if p[1] <= target]

            # PLATEAU GUARD. Above the point where the cap starts to
            # bind, utilization is set by the CONTENT, not by the budget:
            # cutting the budget there changes nothing until it does bite,
            # and then it bites hard. Descending across that flat region
            # trades a large quality loss for no supply relief at all -
            # measured on Sintel classic 3 s, where budgets 1.00/0.98/0.88
            # all read utilization 0.9135 and 0.60 was the first value to
            # move it (to 0.81, at 61% budget-bound against 1.3%). So once
            # cutting stops paying, stop cutting - provided something
            # feasible is already in hand. When NOTHING is feasible yet, a
            # flat step means the cut was simply too small, and the search
            # must keep going or there is no file at all.
            #
            # The slope is measured CUMULATIVELY, from the highest budget
            # probed down to here, never from the last step alone. Inside
            # the binding region the response is a fine staircase (the
            # region scheduler fits whole bands, so a 0.02 budget step can
            # fit the same band count and read as flat) and a one-step
            # test mistakes a stair tread for the plateau. The plateau is
            # by construction the region at the TOP - once the caps bind
            # they stay bound as the budget falls - so the whole descent
            # is the honest evidence for whether they ever did.
            if feasible and measured:
                b_top, u_top = measured[0]
                if b_top - budget >= 0.01 and \
                        (u_top - util) / (b_top - budget) < AUTO_BUDGET_MIN_SLOPE:
                    plateau = True
            measured.append((budget, util))
            if plateau:
                break
            lo = max(at_target, key=lambda p: p[0]) if at_target else None
            over = [p for p in kept if p[1] > target]
            hi = min(over, key=lambda p: p[0]) if over else None
            lo_b = lo[0] if lo else None
            hi_b = hi[0] if hi else None
            if lo is not None and lo[1] >= target - AUTO_BUDGET_TOL:
                break                          # inside the accept band
            if lo_b is not None and hi_b is not None and hi_b - lo_b <= 0.011:
                break                          # bracket at grid resolution
            if k == max_probes - 1:
                break

            if len(measured) == 1:
                # E3-admissible model step (see the docstring): the gate's
                # own audio-invariant linear solve, used exactly once.
                scale = supply_scale(stats, target)
                nxt = budget * scale if scale is not None else budget * 0.9
            else:
                (b0, u0), (b1, u1) = measured[-2], measured[-1]
                nxt = (b1 - AUTO_BUDGET_STEP if u1 == u0 else
                       b1 + (target - u1) * (b1 - b0) / (u1 - u0))
            if lo_b is not None and hi_b is not None:
                nxt = min(max(nxt, lo_b + 0.005), hi_b - 0.005)
            elif nxt < budget:
                # Unbracketed extrapolation. The secant's slope is read
                # off points that may still sit on the plateau, where it
                # badly UNDER-states how fast utilization falls once the
                # cap bites - left alone it overshoots into starvation.
                # Cap the reach of one blind step.
                nxt = max(nxt, min(tried) - AUTO_BUDGET_MAX_STEP)
            if not feasible and k == max_probes - 2:
                # Last probe available and still nothing the gate would
                # accept: undershoot deliberately rather than spend it on
                # a value that might land over the line again and leave
                # the author with a refusal instead of a file.
                nxt *= 0.85
            nxt = round(min(1.0, max(AUTO_BUDGET_MIN, nxt)), 2)
            if nxt in tried:
                if lo_b is not None and hi_b is not None and hi_b - lo_b > 0.011:
                    nxt = round((lo_b + hi_b) / 2.0, 2)
                if nxt in tried:
                    break                      # nothing new at 0.01 steps
            budget = nxt
    finally:
        _quant_memo_disable()

    # WINNER. First choice: the highest budget that measured at or under
    # the target - the most bytes inside the safety margin. Failing that
    # (a plateau clip whose content demand never falls to the target, or
    # a search stopped by the probe cap), the least-loaded FEASIBLE probe
    # - with ties inside one accept band broken toward the higher budget,
    # since equal utilization at a higher budget is the same wire cost
    # for a better picture (SP17 E2).
    at_target = [p for p in kept if p[1] <= target]
    feasible = [p for p in kept if p[1] <= 1.0]
    if at_target:
        winner = max(at_target, key=lambda p: p[0])
    elif feasible:
        u_min = min(p[1] for p in feasible)
        winner = max((p for p in feasible if p[1] <= u_min + AUTO_BUDGET_TOL),
                     key=lambda p: p[0])
    else:
        return dict(budget=None, result=None, stats=None,
                    projected_total=None, probes=probes,
                    elapsed=time.time() - t0, resident=False, target=target,
                    plateau=plateau,
                    worst=min(kept, key=lambda p: p[1]) if kept else None)
    b, u, res, stats, proj = winner
    return dict(budget=b, result=res, stats=stats, projected_total=proj,
                probes=probes, elapsed=time.time() - t0,
                resident=(stats is None), target=target,
                plateau=(not at_target))


def auto_budget_line(search):
    """The one-line author-facing report for an auto-budget search, in
    the same two-space indented style as the encoder's other progress
    lines. Kept next to the search so the wording and the numbers stay
    together."""
    n = len(search["probes"])
    plural = "" if n == 1 else "s"
    where = ("resident, no supply gate" if search["resident"]
             else f"util {search['stats']['utilization']:.2f}")
    why = (f"target {search['target']:.2f} - content-limited, no lower "
           f"budget relieves the wire" if search.get("plateau")
           else f"target {search['target']:.2f}")
    return (f"  auto-budget: --stream-budget {search['budget']:.2f} -> "
            f"{where} ({why}) - "
            f"{n} probe{plural}, {search['elapsed']:.1f} s")


def tile_slack_line(knob, stats, target_util=None):
    """The one-line author-facing report for a NON-ZERO --tile-slack, in
    the same two-space indented style as auto_budget_line() above.

    The knob spends margin, so the cost has to be VISIBLE - an author
    who cannot see what he paid cannot judge whether he wanted it, and a
    UI cannot surface a number the encoder never printed. Named here:
    the slack as set, the relative supply allowance it resolved to, the
    utilisation the encode actually landed at, and how much of the
    margin to the refusal line is left. stats is stream_supply_check()'s
    dict, or None for a resident file (no gate applies, so there is no
    utilisation to quote and the knob cost nothing)."""
    rel = tile_slack_rel(knob, target_util)
    tgt = AUTO_BUDGET_TARGET_UTIL if target_util is None else float(target_util)
    head = f"  tile-slack: {float(knob):.2f} of headroom (target {tgt:.2f}, " \
           f"per-frame supply allowance {100.0 * rel:.2f}%)"
    if stats is None:
        return head + " - resident, no supply gate: cost nothing"
    util = stats["utilization"]
    return (head + f" - stream util {util:.3f}, margin "
            f"{STREAM_CEILING_UTIL - util:.3f} to the "
            f"{STREAM_CEILING_UTIL:.2f} refusal line")


def encode(src_path, out_path, *, shape=None, fps=None, quality_profile="max",
           report_path=None, start=None, duration=None, ffmpeg=None,
           dither=None, dither_mode=None, merge_gaps=True, hysteresis=True,
           staleness_refresh=True, cap_bytes_frac=0.65, stream_budget=None,
           budget_target=None, direct=False, retime=None, tile_slack=None,
           direct_transport_factor=None, kf_cadence=None,
           prefilter=None, direct_surface="auto", direct_sound="auto",
           stall_budget="off", sparse_hold="hidden", route=None, fallback=False):
    """Top-level NXV v2 encoder entry point. Returns a BuildReport.

    route / fallback (videnc's route resolution; sparse layout, not direct):
    None writes sparse as asked, no comparison. "compressed" compares the
    sparse plan with uncompressed_best_fit: average rate below it, or on-time
    share under ROUTE_ON_TIME_MIN, and fallback True writes all-full at that
    rate instead with a note (sparse kept, second note, when all-full refuses
    the clip); fallback False writes sparse with a warning. fallback True with
    fps given: the rate is never changed (_encode_sparse_route). Report fields
    route, route_fallback, uncompressed_fps, route_reason.

    dither (--dither): dither strength, a float 0.0-1.0. In the default
    OFFSET mode it is the blue-noise offset depth as a fraction of one
    lattice quantization step; in MIXTURE mode (--dither-mode mixture,
    Yliluoma positional mixture dithering) it is the fraction of each
    pixel's quantization error the dither is asked to correct - 0.0 is
    pure nearest-colour, 1.0 full mixture. None (and either legacy boolean value - the old
    --dither flag was an accepted-for-compatibility no-op) means
    DITHER_AMP_DEFAULT (0.5). dither_mode (--dither-mode): "mixture" or
    "offset". One (amplitude, mode) pair threads through extraction
    (po_ceil), the delta pipeline and the direct preset alike - the
    ceiling and the targets
    must live at the same amplitude.

    quality_profile: only "max" is implemented (the dual-budget
    streaming cap point: cap_bytes=0.65x raw AND
    cap_t=usable_budget_t(fps)). A byte-only "resident" profile
    (same streams re-priced without fetch cost) is future work.

    cap_bytes_frac (--byte-cap): delta per-frame byte cap as a fraction
    of the raw surface. stream_budget (--stream-budget): scales both
    delta caps (bytes AND decode-T) - the operating-point lever for the
    streaming supply gate below. A file bigger than the reference
    resident pool (STREAM_RESIDENT_POOL_B) must pass
    stream_supply_check or this function refuses to write it.

    stream_budget=None (the DEFAULT since SP17 T1) means DERIVE IT:
    auto_stream_budget() searches for the highest budget whose measured
    utilization still sits at or under budget_target (default
    AUTO_BUDGET_TARGET_UTIL) and the winning pass's stream is written.
    An explicit stream_budget wins outright and skips the search
    entirely - manual control is unchanged, only the default is.
    budget_target has no effect when stream_budget is explicit.

    retime (--retime, SP17 T0): how a source whose own frame rate is
    not fps gets resampled in TIME - "blend" (the default, a linear
    blend of the two neighbouring source frames at 4x the target
    resolution), "drop" (nearest source frame, the pre-SP17 behaviour)
    or "mci" (motion-compensated interpolation, opt-in). None means the
    default. videnc.retime_plan holds the filter strings and the wave
    measurements they come from. A source ALREADY at fps is untouched
    in every mode, filter chain and bytes alike.

    tile_slack (--tile-slack): the OPT-IN supply-slack knob for the
    adaptive tile ladder, in fractions of the auto-budget utilisation
    headroom - 0.0 (the default) is the supply-neutral ladder and
    byte-for-byte today's output, 1.0 spends the entire margin between
    budget_target and the 1.00 refusal line and is the cap. It relaxes
    the ladder's supply-preservation test ONLY; the whole-line rung
    floor is not reachable from it at any value. See THE SUPPLY-SLACK
    KNOB block for the parameterisation and the cap's derivation. A
    non-zero value prints tile_slack_line().

    direct (--direct): DIRECT_LAYOUT "allfull" (the default) writes a sparse
    clip of full pictures only through _encode_allfull_route: any width 4-320
    in steps of 4, height 1-256, centred on the 320 surface; fps None takes
    uncompressed_best_fit up to 25, a given fps is held to allfull_pick_sound.
    DIRECT_LAYOUT "raw" (test scripts) writes the raw
    layout through _encode_raw(gate=True): shape is any raw_surface shape,
    the sound form is chosen by raw_pick_sound before extraction, and the
    clip's scene cuts are judged by raw_cut_sound (auto stereo falls to
    mono, explicit stereo warns, else refused). DIRECT_LAYOUT "old"
    writes the SP15 all-literal layout through _encode_direct (test
    scripts only). Both gates are unconditional - there is no
    slow-playback opt-out at this or any layer above it.

    direct_surface (--direct-surface, "auto"/"256"/"320"), direct_sound
    (--direct-sound, "auto"/"stereo"/"mono") and stall_budget
    (--stall-budget, "off"/"measured"): all-full and raw layouts, see
    raw_surface, raw_pick_sound and raw_frame_t; all-full refuses surface
    "256". A non-default value without direct is a ValueError, except
    stall_budget with route "compressed" and fallback (the fallback's rate).

    direct_transport_factor (--direct-transport-factor): the direct gate's
    per-byte transport factor - None (the default) is 1.0 for the raw
    gate and DIRECT_TRANSPORT_FACTOR for the old one; a number replaces it
    for this encode only. With direct, or with route "compressed" and
    fallback (the fallback's rate and encode); ignored with a note
    otherwise.

    kf_cadence (--kf-cadence): keyframe cadence window in SECONDS -
    whenever no natural keyframe (cut / dissolve / staleness / drift)
    has occurred within the window, the encoder schedules a ROLLING
    REFRESH: forced-clean coverage of the whole surface spread across
    ordinary delta frames (a full keyframe SPAN held the visible
    picture for the whole paced repaint and read as a mid-clip pause on
    silicon - see the KEYFRAME CADENCE block). Trigger-forced keyframes
    stay real keyframes. None means KF_CADENCE_S_DEFAULT (5 s, the
    measured free point); 0 disables the cadence outright.

    prefilter (--prefilter, W4): OPT-IN ffmpeg filter stage inserted at
    SOURCE resolution before scaling (bare flag = conservative hqdn3d
    temporal denoise). None (the default) leaves the extraction chain
    byte-identical to what it was.

    Without direct, COMPRESSED_LAYOUT "sparse" (the default) writes a
    sparse clip through _encode_sparse on the 320 surface: direct_sound
    picks the sound (auto: stereo when SPARSE_AUTO_STEREO of the pictures
    are on time in stereo, else mono with a message), sparse_hold the
    quantiser's hold reference ("hidden" or "previous"); the delta-only
    arguments are a ValueError. COMPRESSED_LAYOUT "delta" is the old delta
    writer (test scripts only)."""
    if quality_profile != "max":
        raise ValueError(f"quality_profile {quality_profile!r} not implemented - only 'max'")
    sparse = not direct and COMPRESSED_LAYOUT == "sparse"
    stall_fallback = sparse and route == "compressed" and fallback    # reaches the fallback
    if direct_surface != "auto" or (stall_budget != "off" and not stall_fallback) \
            or (direct_sound != "auto" and not sparse):
        if not direct:
            raise ValueError("direct_surface, direct_sound and stall_budget need direct=True")
        if DIRECT_LAYOUT == "old":
            raise ValueError("direct_surface, direct_sound and stall_budget are raw layout "
                             "options; the old direct layout takes none of them")
    if sparse_hold not in SPARSE_HOLDS:
        raise ValueError(f"sparse_hold must be hidden or previous, got {sparse_hold!r}")
    if sparse_hold != "hidden" and not sparse:
        raise ValueError("sparse_hold applies to the sparse compressed route only")
    if route is not None and not sparse:
        raise ValueError("route applies without direct, on the sparse compressed layout only")
    if sparse:
        delta_only = [name for name, on in (
            ("cap_bytes_frac", cap_bytes_frac != 0.65), ("stream_budget", stream_budget is not None),
            ("budget_target", budget_target is not None), ("tile_slack", tile_slack is not None),
            ("kf_cadence", kf_cadence is not None), ("merge_gaps", not merge_gaps),
            ("hysteresis", not hysteresis), ("staleness_refresh", not staleness_refresh)) if on]
        if delta_only:
            raise ValueError(f"{', '.join(delta_only)}: delta layout options; the sparse "
                             f"route takes none of them")
        return _encode_sparse_route(src_path, out_path, shape, fps, report_path, start, duration,
                                    ffmpeg, dither, dither_mode, retime, prefilter, direct_sound,
                                    sparse_hold, direct_transport_factor, route, fallback,
                                    stall_budget=stall_budget)

    raw_direct = direct and DIRECT_LAYOUT in ("raw", "allfull")
    if raw_direct and shape is not None and not isinstance(shape, str):
        width, height = int(shape[0]), int(shape[1])    # raw_surface checks it below
    else:
        width, height = resolve_shape(shape)
    if direct and DIRECT_LAYOUT == "allfull":
        if str(direct_surface) == "256":
            raise SystemExit(ALLFULL_SURFACE_REFUSAL)
        raw_surface(width, height, direct_surface)
        if tile_slack is not None and float(tile_slack):
            print("  note: --tile-slack has no effect with --direct - the "
                  "direct-serve preset repaints every frame in full and "
                  "runs no tile schedule")
        return _encode_allfull_route(src_path, out_path, width, height, fps, start=start,
                                     duration=duration, ffmpeg=ffmpeg, dither_amp=_dither_amp(dither),
                                     dither_mode=_dither_mode(dither_mode), retime=retime,
                                     prefilter=prefilter, direct_sound=direct_sound,
                                     direct_transport_factor=direct_transport_factor,
                                     stall_budget=stall_budget, report_path=report_path)
    fps_val = 25.0 if fps is None else float(fps)
    dither_amp = _dither_amp(dither)   # validate once, up front
    dmode = _dither_mode(dither_mode)
    # The one place that knows BOTH the knob and the budget target, so
    # the headroom-unit -> relative-allowance conversion happens exactly
    # once and everything downstream carries the resolved number.
    slack_knob = TILE_SLACK_DEFAULT if tile_slack is None else float(tile_slack)
    slack_rel = tile_slack_rel(slack_knob, budget_target)

    if raw_direct:
        if slack_knob:
            print("  note: --tile-slack has no effect with --direct - the "
                  "direct-serve preset repaints every frame in full and "
                  "runs no tile schedule")
        return _encode_raw_route(src_path, out_path, width, height, fps_val, start=start,
                                 duration=duration, ffmpeg=ffmpeg, dither_amp=dither_amp,
                                 dither_mode=dmode, retime=retime, prefilter=prefilter,
                                 direct_surface=direct_surface, direct_sound=direct_sound,
                                 direct_transport_factor=direct_transport_factor,
                                 stall_budget=stall_budget, report_path=report_path)

    ex = _extract_source(src_path, width, height, fps_val, start, duration,
                          ffmpeg, dither_amp, dither_mode=dmode,
                          retime=retime, prefilter=prefilter)
    if direct:
        # SP15 3c: the all-literal direct-serve preset - no delta
        # pipeline, no rate control; see _encode_direct.
        if slack_knob:
            # Said out loud rather than ignored: --direct has no delta
            # schedule, so there is no tile ladder for the knob to relax.
            print("  note: --tile-slack has no effect with --direct - the "
                  "direct-serve preset repaints every frame in full and "
                  "runs no tile schedule")
        return _encode_direct(ex, width, height, fps_val, out_path,
                              report_path, dither_amp=dither_amp,
                              dither_mode=dmode,
                              direct_transport_factor=direct_transport_factor)
    if direct_transport_factor is not None:
        # Said out loud rather than ignored, same idiom as --tile-slack
        # above: the streaming gate carries its own wire calibration and
        # the override governs only the direct gate.
        print("  note: --direct-transport-factor has no effect without "
              "--direct - only the direct-serve wire gate reads it")
    # SP17 T1: no explicit budget means DERIVE one (see
    # auto_stream_budget). The search hands back the winning pass, so
    # the accepted budget is never re-encoded.
    auto_search = None
    if stream_budget is None:
        auto_search = auto_stream_budget(
            ex, width, height, fps_val, cap_bytes_frac=cap_bytes_frac,
            merge_gaps=merge_gaps, hysteresis=hysteresis,
            staleness_refresh=staleness_refresh, dither_amp=dither_amp,
            dither_mode=dmode, target_util=budget_target,
            tile_slack=slack_rel, kf_cadence_s=kf_cadence)
        stream_budget = auto_search["budget"]
        if stream_budget is None:
            # Every probe was over the line - fall through to the gate's
            # own refusal on the least infeasible one, which names the
            # remedies no budget can supply.
            worst = auto_search["worst"]
            stream_budget, result = worst[0], worst[2]
        else:
            print(auto_budget_line(auto_search))
            result = auto_search["result"]
    else:
        result = encode_clip(ex["orig"], ex["chg"], ex["po_ceil"], width, height,
                              fps_val, cap_bytes_frac=cap_bytes_frac,
                              budget_scale=stream_budget,
                              merge_gaps=merge_gaps, hysteresis=hysteresis,
                              staleness_refresh=staleness_refresh,
                              dither_amp=dither_amp, dither_mode=dmode,
                              tile_slack=slack_rel,
                              po_ceil_lm=ex.get("po_ceil_lm"),
                              abytes_pad=ex.get("abytes_pad"),
                              kf_cadence_s=kf_cadence)

    payloads = result["payloads"]
    nframes_out = len(payloads)
    max_payload = max((len(p) for p in payloads), default=0)
    per_frame_cap_blocks = (max_payload + 511) // 512
    ring_start_margin_blocks = per_frame_cap_blocks   # conservative T1 placeholder -
    # buffer at least one full max-size frame before starting playback;
    # Task 2/3 (ring sizing against real prefetch cost) may refine this.

    # --- STREAMING SUPPLY GATE (silicon follow-up, Card #3 VSTR1) ---
    # Mean demand/decode-T over the emitted stream vs the SD producer's
    # pace-window supply. Checked BEFORE writing: an unstreamable file
    # is refused, not shipped (it would play at ~(busy + demand/wire)
    # ms/frame with an underrun every frame - correct output, wrong
    # wall time, VSTR1's exact silicon signature).
    abytes_pad = ex["abytes_pad"]
    projected_total, stream_stats = stream_gate_stats(
        result, ex, width, height, fps_val)
    # The opt-in knob's cost, printed BEFORE the gate so it is on record
    # even when the gate then refuses - "you spent margin and this is
    # where it landed" is exactly the context a refusal needs. Silent at
    # the default (0.0), which is every encode that did not ask for it.
    if slack_knob:
        print(tile_slack_line(slack_knob, stream_stats, budget_target))
    if stream_stats is not None:
        if stream_stats["utilization"] > 1.0:
            eq_ms = stream_stats["busy_ms"] + stream_stats["sd_ms"]
            raise SystemExit(
                f"error: this encode cannot stream - mean supply "
                f"utilization {stream_stats['utilization']:.2f} > 1.00 "
                f"(decode {stream_stats['busy_ms']:.1f} ms + SD fetch "
                f"{stream_stats['sd_ms']:.1f} ms"
                + (f" + pace-pump contention {stream_stats['pump_ms']:.1f} ms"
                   if stream_stats.get("pump_ms") else "")
                + f" per {stream_stats['period_ms']:.0f} ms frame; "
                f"{stream_stats['demand_kbs']:.0f} KB/s demand vs the "
                f"~{SD_WIRE_BYTES_PER_MS * TMODEL_COEFFS['audio_factor'] * 1000 / 1024:.0f} KB/s "
                f"pace-window wire rate). It is {projected_total} B - "
                f"bigger than the {STREAM_RESIDENT_POOL_B} B reference "
                f"resident pool, so it MUST stream, and would play at "
                f"~{eq_ms:.0f} ms/frame (target {stream_stats['period_ms']:.0f}) with an "
                f"underrun every frame. Remedy: "
                + (f"drop the explicit --stream-budget and let the "
                   f"encoder derive one (or try --stream-budget "
                   f"{stream_stats['suggested_budget']:.2f}), "
                   if auto_search is None else
                   f"the automatic budget search could not find a "
                   f"feasible operating point in "
                   f"{len(auto_search['probes'])} probes - this content "
                   f"out-demands the wire at this shape/fps, so use ")
                + f"a smaller shape, lower --fps, or a shorter/"
                f"resident-sized clip.")
        elif stream_stats["utilization"] > STREAM_WARN_UTIL:
            # Owner silicon, SP17 E6: an at-capacity MEAN is not a
            # healthy encode that the ring quietly absorbs. Fixture 007
            # at mean 0.981 measures p95 1.071 and runs of up to 19
            # consecutive frames over budget - it bands and judders on
            # real hardware.
            #
            # THREE WAYS TO GET HERE, and the remedy is different for
            # each, so the message names the one that applies. It used
            # to name only the first, on the argument that the automatic
            # search targets AUTO_BUDGET_TARGET_UTIL and never lands
            # above it - which is not true of a CONTENT-LIMITED search
            # (the plateau guard stops rather than starving the picture
            # for a margin it cannot reach), and is less true again now
            # that --tile-slack can deliberately spend into this band.
            # Telling an author to drop a --stream-budget he never set
            # is worse than saying nothing.
            if slack_knob:
                remedy = (f"lower or drop --tile-slack (currently "
                          f"{slack_knob:.2f}) - it is spending exactly this "
                          f"margin by design")
            elif auto_search is None:
                remedy = (f"drop the explicit --stream-budget to let the "
                          f"encoder derive one at "
                          f"~{AUTO_BUDGET_TARGET_UTIL:.2f}")
            else:
                remedy = (f"the automatic search could not reach "
                          f"~{AUTO_BUDGET_TARGET_UTIL:.2f} on this content - "
                          f"a smaller shape, lower --fps, lower --dither or "
                          f"a calmer cut are the levers a budget cannot "
                          f"supply")
            print(f"  warning: stream utilization "
                  f"{stream_stats['utilization']:.2f} (> {STREAM_WARN_UTIL:.2f}) - "
                  f"at-capacity encode: the whole-clip mean hides "
                  f"per-frame excursions well over 1.00, which read as "
                  f"banding and judder on hardware. Remedy: {remedy}")

    # --- TOTAL-SIZE ADMISSION: the supply gate above prices the mean
    # FRAME against the wire; nothing priced the whole file. Projected
    # from the writer's own arithmetic, checked before a byte is
    # written. ---
    projected_size = HEADER_SIZE + sum(
        abytes_pad + len(p) + (-len(p)) % 512 for p in payloads)
    total_size_check(projected_size, nframes_out, "streaming",
                     width, height, fps_val, ex["channels"])

    # FLAG_OCOPY (bit3) is never set: the T5a offset-copy coding was
    # withdrawn on 2026-08-02 and the shipping player refuses a file
    # that declares it. Streamed delta files carry FLAG_DELTA_STREAM
    # alone, exactly as they did before T5a.
    hdr_flags = FLAG_DELTA_STREAM
    header = pack_header(
        width=width, height=height, fps=fps_val, channels=ex["channels"],
        arate=ex["rate"], frame_count=nframes_out,
        audio_bytes_per_frame=ex["abytes_real"],
        ring_start_margin_blocks=ring_start_margin_blocks,
        per_frame_cap_blocks=per_frame_cap_blocks, flags=hdr_flags)

    abytes_pad = ex["abytes_pad"]
    audio_pad = bytes([SILENCE_U8]) * (abytes_pad - ex["abytes_real"])
    total_bytes = HEADER_SIZE

    out_path = Path(out_path)
    with open(out_path, "wb") as f:
        f.write(header)
        # Frame-for-source-frame audio: a multi-chunk keyframe span
        # emits multiple payloads (one per source frame in the span),
        # so payloads and source frames stay 1:1 - audio slices the
        # same way.
        audio_bytes = ex["audio_bytes"]
        abr = ex["abytes_real"]
        for i, payload in enumerate(payloads):
            audio_slice = audio_bytes[i * abr:(i + 1) * abr]
            f.write(audio_slice)
            f.write(audio_pad)
            f.write(payload)
            pad = (-len(payload)) % 512
            if pad:
                f.write(bytes(pad))
            total_bytes += abytes_pad + len(payload) + pad

    per_frame = result["per_frame"]
    psnr_arr = np.array(per_frame["psnr"])
    degradation_events = sum(
        1 for m, bd in zip(per_frame["mode"], per_frame["binding"])
        if (not m.startswith("kf") and bd not in ("none",)) or m.endswith(":clamped"))
    hist = {}
    for bd in per_frame["binding"]:
        hist[bd] = hist.get(bd, 0) + 1

    # --- DELTA-STARVATION DIAGNOSTICS (owner ruling 2026-07-28) ---
    # REPORT-ONLY. The measurements always print for a streaming
    # encode; no warning is emitted and no threshold is consulted on
    # this path - the bound-fraction trigger is RETIRED as refuted (see
    # the DELTA-STARVATION DIAGNOSTICS block by the constants). The
    # retired verdict is still recorded in the report for whoever
    # re-derives the metric, but it is never shown to the author.
    starve = result.get("starvation") or starvation_stats(per_frame, fps_val)
    starvation_warned = starvation_warns(starve)      # RETIRED, not surfaced
    print(f"  delta stats: budget-bound {starve['bound_fraction']:.1%} "
          f"({starve['budget_bound']}/{starve['frames']} frames), "
          f"peak {starve['burst_window_frames']}-frame window "
          f"{starve['burst_peak_fraction']:.0%}"
          + (f" @f{starve['burst_peak_frame']}"
             if starve['burst_peak_frame'] is not None else "")
          + f", delta-frame PSNR p10 {starve['delta_psnr_p10']:.2f} dB")

    seconds = nframes_out / fps_val
    seconds_per_mb = seconds / (total_bytes / (1024 * 1024)) if total_bytes else 0.0

    report = BuildReport(
        mode="streaming", shape=(width, height), fps=fps_val, frames=nframes_out,
        mean_psnr=float(psnr_arr.mean()) if len(psnr_arr) else 0.0,
        worst_psnr=float(psnr_arr.min()) if len(psnr_arr) else 0.0,
        total_bytes=total_bytes, seconds_per_mb=seconds_per_mb,
        keyframes=result["kf_events"], degradation_events=degradation_events,
        staleness_events=result.get("staleness_events", 0),
        binding_budget_histogram=hist,
        stream_checked=stream_stats is not None,
        stream_utilization=stream_stats["utilization"] if stream_stats else 0.0,
        stream_busy_ms=stream_stats["busy_ms"] if stream_stats else 0.0,
        stream_sd_ms=stream_stats["sd_ms"] if stream_stats else 0.0,
        stream_pump_ms=stream_stats["pump_ms"] if stream_stats else 0.0,
        stream_demand_kbs=stream_stats["demand_kbs"] if stream_stats else 0.0,
        delta_frames=starve["delta_frames"],
        budget_bound_frames=starve["budget_bound"],
        bound_fraction=starve["bound_fraction"],
        burst_window_frames=starve["burst_window_frames"],
        burst_peak_fraction=starve["burst_peak_fraction"],
        burst_peak_frame=starve["burst_peak_frame"],
        delta_psnr_p10=starve["delta_psnr_p10"],
        starvation_warned=starvation_warned,
        stream_budget=float(stream_budget),
        auto_budget=auto_search is not None,
        auto_budget_target=(auto_search["target"] if auto_search else 0.0),
        auto_budget_probes=(len(auto_search["probes"]) if auto_search else 0),
    )

    if report_path:
        import json
        with open(report_path, "w") as f:
            json.dump(dict(
                mode=report.mode, shape=list(report.shape), fps=report.fps,
                frames=report.frames, mean_psnr=report.mean_psnr,
                worst_psnr=report.worst_psnr, total_bytes=report.total_bytes,
                seconds_per_mb=report.seconds_per_mb, keyframes=report.keyframes,
                degradation_events=report.degradation_events,
                staleness_events=report.staleness_events,
                binding_budget_histogram=report.binding_budget_histogram,
                stream_checked=report.stream_checked,
                stream_utilization=report.stream_utilization,
                stream_busy_ms=report.stream_busy_ms,
                stream_sd_ms=report.stream_sd_ms,
                stream_pump_ms=report.stream_pump_ms,
                stream_demand_kbs=report.stream_demand_kbs,
                delta_frames=report.delta_frames,
                budget_bound_frames=report.budget_bound_frames,
                bound_fraction=report.bound_fraction,
                burst_window_frames=report.burst_window_frames,
                burst_peak_fraction=report.burst_peak_fraction,
                burst_peak_frame=report.burst_peak_frame,
                delta_psnr_p10=report.delta_psnr_p10,
                starvation_warned=report.starvation_warned,
                stream_budget=report.stream_budget,
                auto_budget=report.auto_budget,
                auto_budget_target=report.auto_budget_target,
                auto_budget_probes=report.auto_budget_probes,
                auto_budget_ladder=(
                    [[b, u] for b, u in auto_search["probes"]] if auto_search else []),
                scene_cuts=result["scene_cuts"], kf_span_ranges=result["kf_span_ranges"],
                kf_triggers=result.get("kf_triggers", {}),
                kf_roll_events=result.get("kf_roll_events", 0),
                kf_roll_frames=result.get("kf_roll_frames", 0),
                kf_roll_windows=result.get("kf_roll_windows", []),
                kf_roll_pending=result.get("kf_roll_pending", 0),
                **_sparse_report_keys(report),
            ), f, indent=1)

    return report


# ---------------------------------------------------------------------
# Bench fixtures (--bench-fixtures). The decode-kernel silicon bench
# (src/video.asm NXBEN verb family, DEBUG builds) measures Z80N decode
# kernels against known payload shapes; the rows feed TMODEL_COEFFS
# above. Every synthetic payload below is a RAW OPCODE STREAM (no
# header, no audio blocks, no 512-byte padding) built from this
# module's own op emitters, then verified against nxv2dec.run_payload -
# the reference decoder stays the single ground truth for what the
# bytes mean.
#
# MERGE BYPASS: the synthetic fixtures (NXB0-NXB7, NXB9) are hand-built
# directly from op_skip/op_run/op_copy and never pass through
# encode_delta / merge_delta_stream - the gap-merge would collapse the
# dispatch-dominated op-soup (NXB0) the bench's dispatch row is
# measuring, defeating the fixture's purpose. NXB8 (the real-stream
# fixture) is likewise cut from a NON-merged encode to keep its
# worst-case op density (build-tests encodes its segment source with
# videnc.py --no-merge).
#
# File set (8.3 names, staged to sd\ by build-tests.ps1 -NxBench):
#
#   file     | payload                                    | bench row
#   ---------|--------------------------------------------|----------------
#   NXB0.BIN | dense [SKIP8 8][RUN8 8][COPY8 8] groups     | dispatch/parse
#   NXB1.BIN | 256 x RUN8 192                              | RUN8 CPU fill
#   NXB2.BIN | 48 x RUN16 1024                             | RUN16 CPU+DMA
#   NXB3.BIN | 256 x COPY8 192                             | COPY8 CPU
#   NXB4.BIN | 48 x COPY16 1024                            | COPY16 CPU+DMA
#   NXB5.BIN | 6144 x SKIP8 8                              | SKIP8
#   NXB6.BIN | 48 x SKIP16 1024                            | SKIP16
#   NXB7.BIN | KSTART + one COPY16 of BENCH_KF_LITERALS    | KSTART/keyframe
#            | literal bytes + KFLIP (~28KB, <= 49152 so   | chunk shape
#            | the file serves both display modes)         |
#   NXB8.BIN | consecutive whole-frame payloads from a     | real-stream mix
#            | real classic 256x192@25 encode, cut at a    |
#            | frame boundary outside any keyframe span,   |
#            | capped at BENCH_SEGMENT_CAP bytes           |
#   NXB9.BIN | KSTART + KFLIP                              | KSTART/KFLIP
#
# All synthetic cursor spans total BENCH_CLASSIC_RAW (256x192 = 49152),
# the classic-shape surface, so mode-0 rows cover the whole surface and
# mode-1 rows cover the first 49152 bytes of the 320x256 surface - the
# payload bytes are identical either way (cursor space is linear paint
# order in both modes).
# ---------------------------------------------------------------------
BENCH_CLASSIC_RAW = 256 * 192       # 49152
BENCH_KF_LITERALS = 28156           # one-COPY16 keyframe chunk: the 25 fps
                                     # middle chunk at its dearest phase,
                                     # kf_chunk_budget_bytes(25.0, False, 256, 192)
BENCH_SEGMENT_CAP = 61440           # NXB8 cap: 60KB = 8 pool pages, and the
                                     # bench's 16-bit length cells stay clean


def _bench_literals(n, seed=0):
    """Deterministic literal filler (no RNG state dependence): a simple
    affine byte sequence, incompressible enough to be honest COPY data."""
    i = np.arange(n, dtype=np.uint32)
    return ((i * 7 + 13 + seed) & 0xFF).astype(np.uint8).tobytes()


def walk_payload_ops(buf):
    """Structural walk of one raw payload (opcode stream): returns a dict
    with per-op counts, cursor coverage, literal byte total, terminal op
    and whether a KSTART appears. Pure length arithmetic - decode
    semantics stay nxv2dec's job; this only knows the wire lengths (the
    same table the format reference publishes). Raises ValueError on a
    reserved op or a truncated stream - bench fixtures must be clean."""
    counts = {}
    pos = 0
    cursor = 0
    literals = 0
    kstart = False
    n = len(buf)

    def need(k):
        if pos + k > n:
            raise ValueError(f"truncated op at byte {pos}")

    while True:
        if pos >= n:
            raise ValueError("payload ended without FEND/KFLIP")
        op = buf[pos]
        pos += 1
        counts[op] = counts.get(op, 0) + 1
        if op in TERMINAL_OPS:
            return dict(counts=counts, bytes=pos, cursor=cursor,
                        literals=literals, terminal=op, kstart=kstart)
        if op == OP_KSTART:
            kstart = True
            cursor = 0
        elif op == OP_SKIP8:
            need(1); cursor += buf[pos]; pos += 1
        elif op == OP_SKIP16:
            need(2); cursor += int.from_bytes(buf[pos:pos + 2], "little"); pos += 2
        elif op == OP_RUN8:
            need(2); cursor += buf[pos]; pos += 2
        elif op == OP_RUN16:
            need(3); cursor += int.from_bytes(buf[pos:pos + 2], "little"); pos += 3
        elif op == OP_COPY8:
            need(1); cnt = buf[pos]; pos += 1
            need(cnt); cursor += cnt; literals += cnt; pos += cnt
        elif op == OP_COPY16:
            need(2); cnt = int.from_bytes(buf[pos:pos + 2], "little"); pos += 2
            need(cnt); cursor += cnt; literals += cnt; pos += cnt
        elif op == OP_PAL:
            need(PAL_BLOCK_SIZE); pos += PAL_BLOCK_SIZE
        else:
            raise ValueError(f"reserved opcode ${op:02X} at byte {pos - 1}")


def _bench_verify(name, payload, expect_cursor=None, expect_terminal=OP_FEND,
                   cursor_len=BENCH_CLASSIC_RAW):
    """Run one synthetic payload through the REFERENCE decoder
    (nxv2dec.run_payload) and assert it decodes clean to the expected
    cursor/terminal. Imported lazily - nxv2dec imports this module at
    top level, so the reverse import must stay inside the function."""
    import nxv2dec as _dec
    surface = np.zeros(cursor_len, dtype=np.uint8)
    pos, cursor, op = _dec.run_payload(payload, 0, surface, cursor_len)
    if op == OP_KSTART:
        pos, cursor, op = _dec.run_payload(payload, pos, surface, cursor_len,
                                            start_cursor=0)
    if op != expect_terminal:
        raise AssertionError(f"{name}: terminal ${op:02X}, expected ${expect_terminal:02X}")
    if pos != len(payload):
        raise AssertionError(f"{name}: decoder consumed {pos} of {len(payload)} bytes")
    if expect_cursor is not None and cursor != expect_cursor:
        raise AssertionError(f"{name}: cursor {cursor}, expected {expect_cursor}")


def _bench_segment(segment_vid, cap=BENCH_SEGMENT_CAP):
    """Extract consecutive whole-frame payloads from a real NXV v2 file
    (header/audio/padding stripped) into one raw concatenated stream,
    cut at a frame boundary that is NOT inside a keyframe span, capped
    at `cap` bytes. Returns (bytes, frame_count)."""
    buf = Path(segment_vid).read_bytes()
    hdr = unpack_header(buf)
    if (hdr["width"], hdr["height"]) != (256, 192):
        raise ValueError(f"segment source must be the classic 256x192 shape, "
                          f"got {hdr['width']}x{hdr['height']}")
    abytes_pad = ((hdr["audio_bytes_per_frame"] + 511) // 512) * 512
    out = bytearray()
    frames = 0
    cut_len, cut_frames = 0, 0    # last clean cut point (outside any span)
    pos = HEADER_SIZE
    in_span = False
    for _ in range(hdr["frame_count"]):
        pos += abytes_pad
        payload_start = pos
        # find this frame's payload length with the structural walker
        info = walk_payload_ops(buf[payload_start:payload_start +
                                     hdr["per_frame_cap_blocks"] * 512 + 512])
        plen = info["bytes"]
        if len(out) + plen > cap:
            break
        out += buf[payload_start:payload_start + plen]
        frames += 1
        if info["kstart"]:
            in_span = True
        if info["terminal"] == OP_KFLIP:
            in_span = False
        if not in_span:
            cut_len, cut_frames = len(out), frames
        pos = payload_start + ((plen + 511) // 512) * 512
    if cut_frames == 0:
        raise ValueError("segment cap too small to hold even one complete "
                          "frame/keyframe span")
    return bytes(out[:cut_len]), cut_frames


def bench_fixtures(out_dir, segment_vid=None):
    """SP15 T2 --bench-fixtures: write the NXB0-NXB9 bench payload set
    into out_dir (created if absent) plus nxbench-manifest.txt. Every
    synthetic payload is verified against nxv2dec.run_payload before it
    is written. segment_vid (a real classic-shape Task-1 encode, e.g.
    build-tests' tests/out/002_classic_cache.vid) feeds NXB8; when None,
    NXB8 is skipped with a manifest note. Returns the manifest dict."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = BENCH_CLASSIC_RAW
    files = {}

    # NXB0 op-soup: 2048 x [SKIP8 8][RUN8 8][COPY8 8] = 49152 cursor
    parts = []
    for g in range(raw // 24):
        parts.append(op_skip(8))
        parts.append(op_run(8, g & 0xFF))
        parts.append(op_copy(_bench_literals(8, seed=g)))
    parts.append(bytes([OP_FEND]))
    files["NXB0.BIN"] = b"".join(parts)

    # NXB1 all-RUN8: 256 x RUN8 192
    parts = [op_run(192, c & 0xFF) for c in range(raw // 192)]
    parts.append(bytes([OP_FEND]))
    files["NXB1.BIN"] = b"".join(parts)

    # NXB2 all-RUN16: 48 x RUN16 1024
    parts = [op_run(1024, c & 0xFF) for c in range(raw // 1024)]
    parts.append(bytes([OP_FEND]))
    files["NXB2.BIN"] = b"".join(parts)

    # NXB3 all-COPY8: 256 x COPY8 192
    parts = [op_copy(_bench_literals(192, seed=c)) for c in range(raw // 192)]
    parts.append(bytes([OP_FEND]))
    files["NXB3.BIN"] = b"".join(parts)

    # NXB4 all-COPY16: 48 x COPY16 1024
    parts = [op_copy(_bench_literals(1024, seed=c)) for c in range(raw // 1024)]
    parts.append(bytes([OP_FEND]))
    files["NXB4.BIN"] = b"".join(parts)

    # NXB5 skip8-soup: 6144 x SKIP8 8
    files["NXB5.BIN"] = op_skip(8) * (raw // 8) + bytes([OP_FEND])

    # NXB6 all-SKIP16: 48 x SKIP16 1024 (op_skip would fold 1024 into one
    # SKIP16 of 1024 - emit each op individually, same as the others)
    files["NXB6.BIN"] = op_skip(1024) * (raw // 1024) + bytes([OP_FEND])

    # NXB7 keyframe chunk: KSTART + one COPY16 of BENCH_KF_LITERALS + KFLIP
    files["NXB7.BIN"] = (bytes([OP_KSTART])
                          + op_copy(_bench_literals(BENCH_KF_LITERALS))
                          + bytes([OP_KFLIP]))

    # NXB9 flip micro-payload
    files["NXB9.BIN"] = bytes([OP_KSTART, OP_KFLIP])

    # verify the synthetic set against the reference decoder
    _bench_verify("NXB0.BIN", files["NXB0.BIN"], expect_cursor=raw)
    _bench_verify("NXB1.BIN", files["NXB1.BIN"], expect_cursor=raw)
    _bench_verify("NXB2.BIN", files["NXB2.BIN"], expect_cursor=raw)
    _bench_verify("NXB3.BIN", files["NXB3.BIN"], expect_cursor=raw)
    _bench_verify("NXB4.BIN", files["NXB4.BIN"], expect_cursor=raw)
    _bench_verify("NXB5.BIN", files["NXB5.BIN"], expect_cursor=raw)
    _bench_verify("NXB6.BIN", files["NXB6.BIN"], expect_cursor=raw)
    _bench_verify("NXB7.BIN", files["NXB7.BIN"], expect_cursor=BENCH_KF_LITERALS,
                   expect_terminal=OP_KFLIP)
    _bench_verify("NXB9.BIN", files["NXB9.BIN"], expect_cursor=0,
                   expect_terminal=OP_KFLIP)

    segment_note = None
    if segment_vid is not None:
        seg, seg_frames = _bench_segment(segment_vid)
        files["NXB8.BIN"] = seg
    else:
        seg_frames = 0
        segment_note = ("NXB8.BIN skipped: no --segment source given "
                        "(build-tests.ps1 -NxBench passes the classic cache)")

    op_names = {OP_FEND: "FEND", OP_SKIP16: "SKIP16", OP_RUN8: "RUN8",
                OP_RUN16: "RUN16", OP_COPY8: "COPY8", OP_COPY16: "COPY16",
                OP_PAL: "PAL", OP_SKIP8: "SKIP8", OP_KFLIP: "KFLIP",
                OP_KSTART: "KSTART"}
    manifest = {}
    lines = ["NXV v2 bench fixtures (SP15 T2 --bench-fixtures)",
             f"classic surface = {raw} bytes; kf literals = {BENCH_KF_LITERALS}; "
             f"segment cap = {BENCH_SEGMENT_CAP}", ""]
    for name in sorted(files):
        payload = files[name]
        if name == "NXB8.BIN":
            # multi-frame stream: summarize per-frame walks
            total_counts = {}
            pos = 0
            while pos < len(payload):
                info = walk_payload_ops(payload[pos:])
                for op, k in info["counts"].items():
                    total_counts[op] = total_counts.get(op, 0) + k
                pos += info["bytes"]
            desc = (f"{len(payload)} bytes, {seg_frames} frames, ops: "
                    + " ".join(f"{op_names[o]}={k}" for o, k in sorted(total_counts.items())))
            manifest[name] = dict(bytes=len(payload), frames=seg_frames,
                                   counts={op_names[o]: k for o, k in total_counts.items()})
        else:
            info = walk_payload_ops(payload)
            desc = (f"{len(payload)} bytes, cursor {info['cursor']}, "
                    f"literals {info['literals']}, terminal {op_names[info['terminal']]}, ops: "
                    + " ".join(f"{op_names[o]}={k}" for o, k in sorted(info["counts"].items())))
            manifest[name] = dict(bytes=len(payload), cursor=info["cursor"],
                                   literals=info["literals"],
                                   terminal=op_names[info["terminal"]],
                                   counts={op_names[o]: k for o, k in info["counts"].items()})
        (out_dir / name).write_bytes(payload)
        lines.append(f"{name}: {desc}")
    if segment_note:
        lines.append(segment_note)
    (out_dir / "nxbench-manifest.txt").write_text("\n".join(lines) + "\n")
    for ln in lines:
        print(ln)
    return manifest


if __name__ == "__main__":
    # The only CLI this module carries is the T2 bench-fixture emitter -
    # everything else goes through videnc.py (the one canonical CLI).
    import argparse
    ap = argparse.ArgumentParser(
        description="NXV v2 encoder module - CLI exposes --bench-fixtures only")
    ap.add_argument("--bench-fixtures", metavar="OUTDIR", required=True,
                    help="write the NXB0-NXB9 bench payload set to OUTDIR")
    ap.add_argument("--segment", metavar="VIDFILE", default=None,
                    help="real classic-shape NXV v2 file for NXB8 (e.g. "
                         "tests/out/002_classic_cache.vid)")
    args = ap.parse_args()
    bench_fixtures(args.bench_fixtures, segment_vid=args.segment)
