"""authoring-kit/lib/nxv2dec.py - NXV v2 reference decoder (SP15 T1).

This is the EXECUTABLE SPEC for the eventual Z80 player: Task 2's
silicon bench and Task 3's hand-traces cite this module's behaviour as
ground truth. It is also the encoder's own verification decoder (used
by nxv2enc.py's selftest and BuildReport PSNR pass). No hardware, no
emulators - pure Python/numpy over the wire format nxv2enc.py writes.

Two entry points:
  decode(path)   -> iterator of (palette (256,3) uint8, indexed_frame
                     (H,W) ndarray uint8) pairs, one per VISIBLE frame
                     (delta frames and the KFLIP frame of a keyframe
                     span; kf-hold chunks are not separate visible
                     frames from the player's perspective, but decode()
                     still yields one entry per source frame with the
                     held content repeated, matching the container's
                     own frame count / audio pacing).
  validate(path) -> list of issue strings (structural: op bounds,
                     cursor overruns, cap violations, KSTART/KFLIP
                     pairing). Never raises on a malformed file - it
                     reports issues instead, so a caller can decide.

Both read the raw layout (flags bit 4) as well as the delta layout: a raw
clip decodes at its own width x height (picture_shape), sound sectors
skipped, a palette sector applied from its tagged frame on. A sparse clip
(flags $73, nxv2sparse) decodes as a raw clip of its shape, one frame per
section after the opening one; flags $33 is refused.

Header/opcode constants are imported from nxv2enc (the single source of
truth for both sides, per the format reference)."""
from pathlib import Path

import numpy as np

from nxv2enc import (
    HEADER_SIZE, unpack_header,
    OP_FEND, OP_SKIP16, OP_RUN8, OP_RUN16, OP_COPY8, OP_COPY16, OP_PAL,
    OP_SKIP8, OP_KFLIP, OP_KSTART, TERMINAL_OPS,
    unflatten_frame,
    FLAG_DELTA_STREAM, FLAG_DIRECT_SERVE, FLAG_RAW, FLAG_SPARSE, RAW_W_STEP, WIDTH_BY_CODE,
    RAW_TAG_PIXELS, RAW_TAG_PALETTE, PAL_BLOCK_SIZE, raw_layout, audio_pad_bytes,
    MAX_HEIGHT_BY_WIDTH, RATE_STEREO, PLAYER_MAX_FRAMES, AUD_FRAME_MAX, BLOCK_B,
)
import nxv2sparse as sps

RAW_FLAGS = FLAG_DELTA_STREAM | FLAG_DIRECT_SERVE | FLAG_RAW   # exactly $13
SPARSE_FLAGS = sps.SPARSE_FLAGS                                # exactly $73
OLD_SPARSE_MSG = (f"sparse clip from an older encoder (flags ${sps.OLD_SPARSE_FLAGS:02X}): "
                  f"re-encode it")


class Nxv2FormatError(Exception):
    """Raised by decode() on a structural violation. validate() catches
    these itself and reports them as issue strings instead."""


def _decode_palette_block(block):
    """Inverse of nxv2enc.build_palette_block: NR $44 order (byte0 =
    RRRGGGBB, byte1 bit0 = the 9th/extended blue bit) -> (256,3) uint8
    RGB, reconstructing the Next's own 3-bit blue channel (matches the
    hardware 8-bit->9-bit expansion rule the encoder's own comment
    cites) rather than a naive 2-bit blue expansion."""
    pal = np.empty((256, 3), dtype=np.uint8)
    for i in range(256):
        byte0 = block[i * 2]
        byte1 = block[i * 2 + 1]
        r3 = (byte0 >> 5) & 7
        g3 = (byte0 >> 2) & 7
        b2 = byte0 & 3
        b3 = (b2 << 1) | (byte1 & 1)
        pal[i, 0] = (r3 << 5) | (r3 << 2) | (r3 >> 1)
        pal[i, 1] = (g3 << 5) | (g3 << 2) | (g3 >> 1)
        pal[i, 2] = (b3 << 5) | (b3 << 2) | (b3 >> 1)
    return pal


def run_payload(buf, pos, surface, cursor_len, palette_out=None, issues=None,
                start_cursor=0, geom=None, covered=None):
    """Execute ops from buf[pos:] into `surface` (a mutable 1D uint8
    ndarray of length cursor_len, paint order) until a terminal op
    (FEND/KFLIP) or KSTART. Returns (new_pos, cursor, opcode).

    start_cursor: the cursor position to resume at. Ordinary (non-
    keyframe) payloads always start fresh at 0 (the default) - each is
    an independent full-surface composition. A multi-chunk keyframe
    span's cursor instead CONTINUES across the chunk-frame payloads
    (only KSTART itself resets it to 0 - format reference) - callers
    stitching a span together pass the previous chunk's returned
    cursor back in here.

      geom            (width, height, gapped) - accepted and ignored
                      by the live op set; kept so span callers need no
                      signature special-casing.
      covered         optional bool ndarray(cursor_len) - every byte
                      WRITTEN (RUN/COPY) is marked, for the span
                      full-coverage validation (the KF-inherit caveat:
                      the real player performs NO inherit copy, so a
                      coverage hole that looks fine here is garbage on
                      silicon).

    If `issues` is a list, structural problems are appended to it and
    decoding continues on a best-effort basis (validate() mode);
    otherwise Nxv2FormatError is raised immediately (decode() mode)."""
    def fail(msg):
        if issues is not None:
            issues.append(msg)
        else:
            raise Nxv2FormatError(msg)

    def mark(a, b):
        if covered is not None:
            covered[a:b] = True

    cursor = start_cursor
    n = len(buf)
    while True:
        if pos >= n:
            fail(f"payload ran past end of file at byte {pos} without FEND/KFLIP")
            return pos, cursor, OP_FEND
        op = buf[pos]
        pos += 1
        if op in TERMINAL_OPS:
            return pos, cursor, op
        if op == OP_KSTART:
            return pos, cursor, op
        if op == OP_SKIP8:
            if pos >= n:
                fail("truncated SKIP8"); return pos, cursor, OP_FEND
            cnt = buf[pos]; pos += 1
            if cnt == 0:
                fail(f"SKIP8 with n=0 at byte {pos - 2} (spec requires 1-255)")
            cursor += cnt
        elif op == OP_SKIP16:
            if pos + 2 > n:
                fail("truncated SKIP16"); return pos, cursor, OP_FEND
            cnt = int.from_bytes(buf[pos:pos + 2], "little"); pos += 2
            cursor += cnt
        elif op == OP_RUN8:
            if pos + 2 > n:
                fail("truncated RUN8"); return pos, cursor, OP_FEND
            cnt, colour = buf[pos], buf[pos + 1]; pos += 2
            if cnt == 0:
                fail(f"RUN8 with n=0 at byte {pos - 3} (spec requires 1-255)")
            if cursor + cnt > cursor_len:
                fail(f"RUN8 cursor overrun: {cursor}+{cnt} > {cursor_len}")
                cnt = max(0, cursor_len - cursor)
            surface[cursor:cursor + cnt] = colour
            mark(cursor, cursor + cnt)
            cursor += cnt
        elif op == OP_RUN16:
            if pos + 3 > n:
                fail("truncated RUN16"); return pos, cursor, OP_FEND
            cnt = int.from_bytes(buf[pos:pos + 2], "little"); colour = buf[pos + 2]; pos += 3
            if cursor + cnt > cursor_len:
                fail(f"RUN16 cursor overrun: {cursor}+{cnt} > {cursor_len}")
                cnt = max(0, cursor_len - cursor)
            surface[cursor:cursor + cnt] = colour
            mark(cursor, cursor + cnt)
            cursor += cnt
        elif op == OP_COPY8:
            if pos >= n:
                fail("truncated COPY8"); return pos, cursor, OP_FEND
            cnt = buf[pos]; pos += 1
            if cnt == 0:
                fail(f"COPY8 with n=0 at byte {pos - 2} (spec requires 1-255)")
            if pos + cnt > n:
                fail(f"COPY8 payload runs past end of file ({pos}+{cnt} > {n})")
                cnt = max(0, n - pos)
            if cursor + cnt > cursor_len:
                fail(f"COPY8 cursor overrun: {cursor}+{cnt} > {cursor_len}")
                cnt = max(0, cursor_len - cursor)
            surface[cursor:cursor + cnt] = np.frombuffer(buf, dtype=np.uint8, count=cnt, offset=pos)
            mark(cursor, cursor + cnt)
            pos += cnt
            cursor += cnt
        elif op == OP_COPY16:
            if pos + 2 > n:
                fail("truncated COPY16"); return pos, cursor, OP_FEND
            cnt = int.from_bytes(buf[pos:pos + 2], "little"); pos += 2
            if pos + cnt > n:
                fail(f"COPY16 payload runs past end of file ({pos}+{cnt} > {n})")
                cnt = max(0, n - pos)
            if cursor + cnt > cursor_len:
                fail(f"COPY16 cursor overrun: {cursor}+{cnt} > {cursor_len}")
                cnt = max(0, cursor_len - cursor)
            surface[cursor:cursor + cnt] = np.frombuffer(buf, dtype=np.uint8, count=cnt, offset=pos)
            mark(cursor, cursor + cnt)
            pos += cnt
            cursor += cnt
        elif op == OP_PAL:
            if pos + 512 > n:
                fail("truncated PAL block"); return pos, cursor, OP_FEND
            if palette_out is not None:
                palette_out[:] = _decode_palette_block(buf[pos:pos + 512])
            pos += 512
        else:
            fail(f"reserved/unimplemented opcode ${op:02X} at byte {pos - 1}")
            # Cannot safely continue - no length is known for a
            # reserved opcode. Treat as an implicit frame end.
            return pos, cursor, OP_FEND


def _round_up_block(n):
    return ((n + 511) // 512) * 512


def picture_shape(hdr):
    """(width, height, column_major) of a decoded frame: a raw or sparse
    clip's own picture width, else the surface width."""
    width = hdr["raw_width"] if hdr["flags"] & FLAG_RAW else hdr["width"]
    return width, hdr["height"], hdr["column_major"]


def _raw_open_checks(buf, hdr, fail, flags, label):
    """The player's open refusals (VID FMT?) for a raw or sparse clip, in its
    order. Returns raw_layout of the clip's own picture."""
    surface_w, width, height = hdr["width"], hdr["raw_width"], hdr["height"]
    if height > MAX_HEIGHT_BY_WIDTH[surface_w]:
        fail(f"{label}: height {height} on the {surface_w} surface, must be "
             f"1-{MAX_HEIGHT_BY_WIDTH[surface_w]}")
    if hdr["flags"] != flags:
        fail(f"{label}: flags must be exactly ${flags:02X}, got ${hdr['flags']:02X}")
    if hdr["channels"] not in (1, 2):
        fail(f"{label}: channels must be 1 or 2, got {hdr['channels']}")
    if hdr["arate"] != RATE_STEREO:
        fail(f"{label}: sample rate {hdr['arate']} Hz, must be {RATE_STEREO}")
    if not 1 <= hdr["frame_count"] <= PLAYER_MAX_FRAMES:
        fail(f"{label}: frame count {hdr['frame_count']}, must be 1-{PLAYER_MAX_FRAMES}")
    if not 1 <= hdr["audio_bytes_per_frame"] <= AUD_FRAME_MAX:
        fail(f"{label}: sound bytes a frame {hdr['audio_bytes_per_frame']}, must be "
             f"1-{AUD_FRAME_MAX}")
    if surface_w == WIDTH_BY_CODE[1] and not (
            RAW_W_STEP <= width <= surface_w and width % RAW_W_STEP == 0):
        fail(f"{label}: raw width must be {RAW_W_STEP}-{surface_w} and a multiple "
             f"of {RAW_W_STEP} on the {surface_w} surface, got {width}")
    if len(buf) % BLOCK_B:
        fail(f"{label}: file size {len(buf)} B is not a whole number of "
             f"{BLOCK_B}-byte blocks")
    if hdr["ring_start_margin_blocks"] > len(buf) // BLOCK_B:
        fail(f"{label}: ring start margin {hdr['ring_start_margin_blocks']} blocks "
             f"is past the file's {len(buf) // BLOCK_B} blocks")
    geo = raw_layout(width, height, surface_w)
    if hdr["per_frame_cap_blocks"] != geo["cap_blocks"]:
        fail(f"{label}: frame cap {hdr['per_frame_cap_blocks']} blocks, the "
             f"{width}x{height} picture needs exactly {geo['cap_blocks']} "
             f"(pixel sectors + 1)")
    return geo


def _iter_sparse_frames(buf, hdr, issues=None, screens=sps.SCREENS):
    """Sparse clip sections (layout in nxv2sparse), one yield per section,
    the opening one included: (palette, picture area shown in surface order
    as the raw walker yields it, switched, picture start, picture bytes).
    `screens` 320 x 256 memory screens as the player keeps them: picture j
    is applied to the one that showed picture j - screens, then shown; kind
    3 changes nothing. A sparse read outside the picture area is refused.
    screens=2 serves only the transitional two-screen tests."""
    def fail(msg):
        if issues is not None:
            issues.append(msg)
        else:
            raise Nxv2FormatError(msg)

    if hdr["flags"] == sps.OLD_SPARSE_FLAGS:
        fail(OLD_SPARSE_MSG)
        return
    geo = _raw_open_checks(buf, hdr, fail, SPARSE_FLAGS, "sparse layout")
    if hdr["width"] != sps.SURFACE_W:
        fail(f"sparse layout: the {hdr['width']} surface, must be {sps.SURFACE_W}")
        return
    width, height = hdr["raw_width"], hdr["height"]
    if not (RAW_W_STEP <= width <= sps.SURFACE_W and width % RAW_W_STEP == 0):
        return                                  # reported by the open checks
    full_sectors = geo["sectors"]
    apad = audio_pad_bytes(hdr["audio_bytes_per_frame"], raw=True)
    ring = [np.zeros((sps.SURFACE_W, sps.SURFACE_H), dtype=np.uint8) for _ in range(screens)]
    palette = np.zeros((256, 3), dtype=np.uint8)
    nsec = hdr["frame_count"] + 1
    pos, n = HEADER_SIZE, len(buf)
    pictures = 0
    for si in range(nsec):
        where = f"sparse section {si} of {nsec}"
        if pos + apad > n:
            fail(f"{where}: sound sectors run past end of file")
            return
        count, kind = buf[pos + apad - 2], buf[pos + apad - 1]
        pos += apad
        start = pos
        if si == 0 and kind != sps.KIND_NONE:
            fail(f"{where}: kind {kind}, the opening section must be kind 3")
            return
        if kind > sps.KIND_NONE:
            fail(f"{where}: kind {kind} at byte {pos - 1}, must be 0-3")
            return
        if kind != sps.KIND_NONE and pictures == 0 and kind != sps.KIND_FULL_PAL:
            fail(f"{where}: kind {kind}, the first picture must be kind 1")
            return
        want = {sps.KIND_FULL: full_sectors, sps.KIND_FULL_PAL: full_sectors + 1,
                sps.KIND_NONE: 0}.get(kind)
        if want is not None and count != want:
            fail(f"{where}: kind {kind} sector count {count}, must be {want}")
            return
        if kind == sps.KIND_SPARSE and count < 2:
            fail(f"{where}: kind 2 sector count {count}, must be at least 2")
            return
        if pos + count * 512 > n:
            fail(f"{where}: picture sectors run past end of file")
            return
        hidden = ring[pictures % screens]       # showed picture `pictures` - screens
        if kind == sps.KIND_SPARSE:
            try:
                new, used = sps.walk_picture(hidden, buf[pos:pos + count * 512],
                                             area=(width, height))
            except ValueError as exc:
                fail(f"{where}: sparse picture of {count} sectors: {exc}")
                return
            if used != count * 512:
                fail(f"{where}: sparse picture uses {used // 512} sectors, its count is {count}")
                return
            hidden[:] = new
        elif kind != sps.KIND_NONE:
            p = pos
            if kind == sps.KIND_FULL_PAL:
                palette[:] = _decode_palette_block(buf[p:p + PAL_BLOCK_SIZE])
                p += PAL_BLOCK_SIZE
            px = np.frombuffer(buf, dtype=np.uint8, count=geo["pixel_bytes"], offset=p)
            hidden[:] = sps.to_memory(px, width, height, base=hidden)
        switched = kind != sps.KIND_NONE
        if switched:
            pictures += 1
        shown = ring[(pictures - 1) % screens]
        pos += count * 512
        yield (palette.copy(), sps.from_memory(shown, width, height).reshape(-1), switched,
               start, count * 512)


def _iter_raw_frames(buf, hdr, issues=None):
    """_iter_frames for the raw layout: per frame, sound sectors (tag in
    the last byte), a palette sector after tag 1, then the pixels in
    surface order, zero-padded to 512. Yields as _iter_frames does: term
    is OP_KFLIP (a whole picture, as the old direct layout's frames) and
    the payload is the palette and pixel sectors."""
    def fail(msg):
        if issues is not None:
            issues.append(msg)
        else:
            raise Nxv2FormatError(msg)

    geo = _raw_open_checks(buf, hdr, fail, RAW_FLAGS, "raw layout")
    apad = audio_pad_bytes(hdr["audio_bytes_per_frame"], raw=True)
    px_bytes, px_span = geo["pixel_bytes"], geo["sectors"] * 512
    surface = np.zeros(px_bytes, dtype=np.uint8)
    palette = np.zeros((256, 3), dtype=np.uint8)
    nframes = hdr["frame_count"]
    pos, n = HEADER_SIZE, len(buf)
    for fi in range(nframes):
        where = f"raw frame {fi} of {nframes}"
        if pos + apad > n:
            fail(f"{where}: sound sectors run past end of file")
            return
        tag = buf[pos + apad - 1]
        pos += apad
        start = pos
        if tag == RAW_TAG_PALETTE:
            if pos + PAL_BLOCK_SIZE > n:
                fail(f"{where}: palette sector runs past end of file")
                return
            palette[:] = _decode_palette_block(buf[pos:pos + PAL_BLOCK_SIZE])
            pos += PAL_BLOCK_SIZE
        elif tag != RAW_TAG_PIXELS:
            fail(f"{where}: tag byte {tag} at byte {pos - 1} (0 pixels follow, "
                 f"1 a palette sector follows)")
            return
        if pos + px_span > n:
            fail(f"{where}: pixel sectors run past end of file")
            return
        surface[:] = np.frombuffer(buf, dtype=np.uint8, count=px_bytes, offset=pos)
        pos += px_span
        yield palette.copy(), surface.copy(), OP_KFLIP, start, pos - start


def _iter_frames(buf, hdr, issues=None):
    """Internal frame walker shared by decode()/validate(). Yields, per
    SOURCE frame (a multi-chunk keyframe span contributes one entry per
    chunk-frame, matching the container's own per-frame audio pacing):
    (visible_palette_copy, visible_surface_copy, span_terminal_opcode,
    payload_start_offset, payload_len_used).

    validate() mode (issues is a list): problems are recorded and
    walking continues best-effort. decode() mode (issues is None):
    the same problems raise Nxv2FormatError immediately.

    A raw clip (flags bit 4) walks through _iter_raw_frames: the surface
    is then the picture in surface order, picture_shape(hdr) long. A sparse
    clip (bits 4 and 5) walks through _iter_sparse_frames, the opening
    section dropped; term is OP_KFLIP after a switch, OP_FEND for a hold."""
    if hdr["flags"] & FLAG_RAW and hdr["flags"] & FLAG_SPARSE:
        for i, (pal, surf, switched, start, used) in enumerate(
                _iter_sparse_frames(buf, hdr, issues)):
            if i:
                yield pal, surf, OP_KFLIP if switched else OP_FEND, start, used
        return
    if hdr["flags"] & FLAG_RAW:
        yield from _iter_raw_frames(buf, hdr, issues)
        return

    def fail(msg):
        if issues is not None:
            issues.append(msg)
        else:
            raise Nxv2FormatError(msg)

    width, height = hdr["width"], hdr["height"]
    raw = width * height
    abytes_pad = _round_up_block(hdr["audio_bytes_per_frame"])
    geom = (width, height,
            hdr["column_major"] and height != 256)   # mode-1 letterbox

    visible_surface = np.zeros(raw, dtype=np.uint8)
    visible_palette = np.zeros((256, 3), dtype=np.uint8)
    hidden_surface = np.zeros(raw, dtype=np.uint8)
    hidden_palette = np.zeros((256, 3), dtype=np.uint8)
    in_span = False
    span_frame_idx = None
    span_cursor = 0   # persists across a span's chunk-frame payloads; only
                       # KSTART resets it to 0 (format reference) - ordinary
                       # (non-span) payloads always start fresh at 0.
    # Span full-coverage tracker (validate mode): the real player does
    # NO visible->hidden inherit copy at KSTART (KF-inherit caveat) -
    # keyframe/pan spans are encoder-guaranteed FULL repaints, so a
    # coverage hole is invisible in this decoder's inherit model and
    # GARBAGE on silicon. validate() therefore flags any span that
    # reaches KFLIP without writing every cursor byte.
    span_cover = np.zeros(raw, dtype=bool) if issues is not None else None

    pos = HEADER_SIZE
    n = len(buf)
    for fi in range(hdr["frame_count"]):
        pos += abytes_pad
        if pos > n:
            fail(f"frame {fi}: audio block runs past end of file")
            break
        payload_start = pos

        target = hidden_surface if in_span else visible_surface
        pal_out = hidden_palette if in_span else visible_palette
        start_cursor = span_cursor if in_span else 0
        pos, cursor, term = run_payload(buf, pos, target, raw,
                                         palette_out=pal_out, issues=issues,
                                         start_cursor=start_cursor,
                                         geom=geom,
                                         covered=(span_cover if in_span
                                                  else None))

        if term == OP_KSTART:
            if in_span:
                fail(f"frame {fi}: KSTART while already inside a keyframe span")
            in_span = True
            span_frame_idx = fi
            hidden_surface[:] = visible_surface   # span starts from current visible content
            if span_cover is not None:
                span_cover[:] = False
            # KSTART is not itself terminal for the payload - the rest
            # of this frame's ops (PAL, COPY, .., FEND/KFLIP) continue
            # right after it, now targeting the hidden surface, cursor
            # reset to 0 (KSTART's own effect).
            pos, cursor, term2 = run_payload(buf, pos, hidden_surface, raw,
                                              palette_out=hidden_palette, issues=issues,
                                              start_cursor=0,
                                              geom=geom, covered=span_cover)
            term = term2
            if term == OP_KSTART:
                fail(f"frame {fi}: duplicate KSTART inside one payload")

        span_cursor = cursor if (in_span and term == OP_FEND) else 0

        block_end = payload_start + _round_up_block(pos - payload_start)
        if hdr.get("per_frame_cap_blocks", 0):
            cap_bytes = hdr["per_frame_cap_blocks"] * 512
            used = pos - payload_start
            if used > cap_bytes:
                fail(f"frame {fi}: payload {used}B exceeds header cap "
                     f"{cap_bytes}B ({hdr['per_frame_cap_blocks']} blocks)")
        pos = block_end
        if pos > n:
            fail(f"frame {fi}: payload block runs past end of file")

        if term == OP_KFLIP:
            if not in_span:
                fail(f"frame {fi}: KFLIP with no preceding KSTART")
            elif span_cover is not None and not bool(span_cover.all()):
                missing = int((~span_cover).sum())
                fail(f"frame {fi}: keyframe span reached KFLIP with "
                     f"{missing}/{raw} cursor bytes never written - "
                     f"spans must cover every byte (the player performs "
                     f"no inherit copy; a hole is garbage on silicon)")
            visible_surface[:] = hidden_surface
            visible_palette[:] = hidden_palette
            in_span = False
            span_frame_idx = None
        elif term == OP_FEND:
            pass  # in_span unchanged: mid-span hold, or an ordinary delta frame
        yield visible_palette.copy(), visible_surface.copy(), term, payload_start, pos - payload_start

    if in_span:
        fail(f"unterminated keyframe span: KSTART at frame {span_frame_idx} "
             f"never reached KFLIP")


def decode(vid_path):
    """Decode an NXV v2 file. Yields (palette (256,3) uint8, indexed
    frame (H,W) uint8) pairs, one per source frame (container frame
    count), in display order; W is a raw clip's own width. Raises
    Nxv2FormatError on the first structural violation encountered."""
    path = Path(vid_path)
    buf = path.read_bytes()
    hdr = unpack_header(buf)
    width, height, colmajor = picture_shape(hdr)
    for pal, surf, term, _, _ in _iter_frames(buf, hdr, issues=None):
        img = unflatten_frame(surf, height, width, colmajor)
        yield pal, img


def validate(vid_path):
    """Structural validation pass: op bounds, cursor overruns, cap
    violations, KSTART/KFLIP pairing, frame-count consistency. Returns
    a list of issue strings (empty = clean). Never raises."""
    issues = []
    path = Path(vid_path)
    try:
        buf = path.read_bytes()
    except OSError as exc:
        return [f"could not read file: {exc}"]
    if len(buf) < HEADER_SIZE:
        return ["file shorter than the 512-byte header"]
    try:
        hdr = unpack_header(buf)
    except ValueError as exc:
        return [f"header: {exc}"]
    if hdr["flags"] == sps.OLD_SPARSE_FLAGS:
        return [OLD_SPARSE_MSG]
    if len(buf) % 512 != 0 and not hdr["raw"]:   # the raw walker reports it
        issues.append(f"file size {len(buf)} is not a 512-byte block multiple")
    count = 0
    for _ in _iter_frames(buf, hdr, issues=issues):
        count += 1
    if count != hdr["frame_count"]:
        issues.append(f"decoded {count} frames, header declares {hdr['frame_count']}")
    return issues
