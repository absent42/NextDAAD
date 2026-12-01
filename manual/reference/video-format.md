# Video format - NXV and the encoder

`lib/videnc.py`, in the authoring kit, encodes any video ffmpeg can
read into NextDAAD's native NXV v2 `.VID` format. It writes one layout,
the *sparse* layout (header flags $73), on both routes:

- **Compressed** (the default): a full picture at the clip's start and
  at each scene change, and after that only the bytes that changed
  against the screen being painted, at a nominal rate (25 fps by
  default). A picture the player cannot finish by its due time is shown
  late, or is left out.
- **Uncompressed** (`--direct`): every picture whole, at a steady rate
  the shape keeps up with.

The player paints each picture on one of three Layer 2 screens that is
not showing and switches to it when it is complete, so both routes play
tear-free. Older NXV v2 files - the delta layout of earlier kits, the
old direct layout, and the raw layout (flags $13) - still play; the
encoder no longer writes them. NXV v1 files do not play - re-encode
from the original source.

The CLI front-end is `videnc.py`; the pipeline lives beside it in
`nxv2enc.py` (encoder), `nxv2sparse.py` (the sparse layout: section
kinds and sparse pictures) and `nxv2dec.py` (the reference decoder -
the executable specification of the player, used by the encoder's own
verification pass).

This file is the reference for what every option means and how a file
is laid out. For deciding which settings a particular clip wants, see
[Video](../video.md).

## Requirements

- Python 3
- Pillow (`pip install Pillow`) - quantization and image plumbing.
- numpy (`pip install numpy`) - the encoder's arithmetic.
- ffmpeg. Default: `tools\ffmpeg\bin\ffmpeg.exe` relative to the kit
  root (see `tools\README.txt` for the download). Override with
  `--ffmpeg PATH`.

The standalone `videnc.exe` (shipped in the kit at
`tools\vidtools\videnc.exe`, built from this script with PyInstaller)
needs none of the Python stack - only ffmpeg.

## Usage

```
python lib\videnc.py INPUT OUTPUT.VID [options]

  --shape S          shape preset (full/16:9/scope/classic/classic-wide,
                     default: full) or an explicit WIDTHxHEIGHT (width
                     4-320 in steps of 4, height 1-256). A 256-wide
                     picture of 1-192 lines, classic and classic-wide
                     need --direct
  --aspect A         derive a free height from a displayed aspect ratio:
                     a number (e.g. 2.35 for cinema scope), or a shape
                     preset or WIDTHxHEIGHT for that shape's ratio as
                     shown; pairs with --width (default 320); overrides
                     --shape (with a note)
  --width W          picture width, 4-320 in steps of 4. The height
                     follows --aspect, or without it the source's own
                     displayed ratio (note: --width 256: source is 16:9
                     -> 256x154); set aside, with a note, by --shape
  --fps N            frames per second. Compressed: the nominal rate,
                     default 25. Uncompressed: default the fastest
                     steady rate up to 25 the shape keeps up with;
                     given, that rate, refused when the shape does not
                     keep up at it. A given rate is never changed (see
                     "Route choice"); above 25 a warning, as untested
  --compressed       the compressed route, carried out even where the
                     uncompressed route plays more frames a second (a
                     warning then). Not with --direct
  --direct           the uncompressed route. With neither --compressed
                     nor --direct: compressed, falling back to
                     uncompressed (see "Route choice")
  --direct-sound M   sound: auto (default), stereo or mono, on either
                     route. Uncompressed auto: stereo where it keeps the
                     rate, else mono with a note. Compressed auto:
                     stereo when 90 in 100 frames arrive on time with
                     it, else mono with a message
  --sparse-hold M    compressed only: what the quantiser keeps colours
                     steady against - hidden (default: the picture on
                     the screen being painted, fewer changed bytes) or
                     previous (the picture shown before). Giving it
                     chooses the compressed route
  --direct-surface S auto (default) or 320; uncompressed clips play on
                     the 320-wide screen and 256 is refused
  --retime M         how to resample a source whose own frame rate is
                     not --fps: blend (default), drop or mci. See
                     "Frame rate and retiming"
  --dither AMP       dither strength, 0.0-1.0 (default 0.5). In the
                     default offset mode: the blue-noise offset depth
                     as a fraction of one lattice quantization step
                     (0 = pure nearest-colour snap, 1 = a full step -
                     deepest gradients, most visible pattern noise).
                     In --dither-mode mixture: the fraction of each
                     pixel's quantization error the dither is asked to
                     correct (0 = no dither, 1 = the local mean
                     reproduces the source)
  --dither-mode M    dithering algorithm: offset (default) or mixture.
                     offset = one global blue-noise offset per pixel,
                     then nearest-colour; mixture = Yliluoma positional
                     mixture dithering (opt-in, see below)
  --prefilter [F]    OPT-IN, default off: light temporal denoise before
                     scaling, given as an ffmpeg filter string. Bare
                     --prefilter means hqdn3d=2:1.5:3:2.25 (half the
                     hqdn3d defaults - conservative). Source grain
                     changes pixels on every frame, so on the
                     compressed route denoising trades a little texture
                     for fewer changed bytes; uncompressed, a picture
                     costs the same whatever is in it
  --stall-budget M   uncompressed only: off (default) or measured, which
                     adds the bench card's longest block wait to every
                     picture's time
  --direct-transport-factor F
                     EXPERT override of the uncompressed timing's
                     per-byte term (default 1.00; the per-sector, sound
                     and per-frame terms are not scaled by this flag).
                     For a card slower or faster than the bench card,
                     or probe encodes against a hypothesised SD rate.
                     Only meaningful with --direct
  --start HH:MM:SS   clip start time (ffmpeg -ss)
  --duration S       clip duration in seconds; past the end of the
                     source, a note gives the clip's real length
  --report PATH      write the encode's BuildReport as JSON
  --ffmpeg PATH      ffmpeg binary override
```

Option names are not abbreviated: a shortened name (`--dith 0.3`) is an
unrecognized argument.

**Retired options.** `--byte-cap`, `--stream-budget`, `--budget-target`,
`--tile-slack`, `--kf-cadence` and `--no-merge` tuned the delta layout of
earlier kits. The encoder still lists them in `--help` but refuses them
on the compressed route ("these belong to the old compressed format,
which this encoder no longer writes; remove them"); with `--direct`
they have no effect, and the encoder notes that they do nothing on the
uncompressed route. The kit's build drops them from `VIDOPTS` and
`VIDOPTS_NNN` with a notice before calling the encoder.

Example - a 4-second 16:9 clip starting at 00:00:02:

```
python lib\videnc.py source.mp4 VIDEO\001.vid --shape 16:9 --start 00:00:02 --duration 4
```

In the kit, BUILD.BAT runs this automatically for any numeric-named
`VIDEO\NNN.mp4` (see `lib\build.ps1` / `lib\video.ps1`; configured by
`VIDASPECT`/`VIDFPS`/`VIDOPTS`/`VIDOPTS_NNN` in the game's
`<GAME>\<GAME>.CFG`, or in `CONFIG.local.BAT` for a game in the flat
layout of kits before v0.12.0; `CONFIG.BAT` lists the defaults); run it
by hand for per-file control or clipping. A 256-wide shape of 192 lines or fewer
with no route option gets `--direct` from the build, with a notice.

## Shapes

| Preset | Shape | Displayed aspect |
|---|---|---|
| `full` | 320x256 | 4:3 full screen |
| `16:9` | 320x192 | 16:9 |
| `scope` | 320x144 | ~2.35:1 |
| `classic` | 256x192 | ~1.42:1 |
| `classic-wide` | 256x144 | ~1.90:1 |

Any explicit `WIDTHxHEIGHT` with a width of 4-320 that is a multiple
of 4 and a height of 1-256 is also valid, and `--aspect` derives the
height from a displayed aspect ratio, correcting for the Layer 2 pixel
shape (x1.067, slightly wider than tall), which is the same at every
width: a 256-wide picture's pixels are no more square than a 320-wide
one's. Shapes are worked out for a 50 Hz display at 4:3; on a 60 Hz
display the picture is narrower and the top and bottom lines of a
256-line picture are cut. Sources are centre-cropped to the shape's displayed aspect
(16:15 pixels counted, and a source's own non-square pixels), never
distorted: a 4:3 source in `full` and a 16:9 source in `16:9` keep
every pixel, and a 16:9 source in `full` loses its sides to 4:3.

Every sparse clip plays on the 320x256 Layer 2 screen (mode 1). The
picture is centred both ways, with the clip window trimmed to it so the
margins show black like letterbox bars. A 256-wide picture sits in the
same place the 256x192 screen (mode 0) would show it. The compressed
route takes every shape except 256 wide by 1-192 lines, which only the
uncompressed route offers.

## Frame rate and retiming

The display shows 50 pictures a second. At 25 fps (two display
pictures each), 16.67 (three) and 12.5 (four) every frame is on screen
for the same time. At any other rate a few frames show for one display
picture more than the rest, so steady motion is smoothest at those
three; an uncompressed encode at another rate prints a note saying so.
The compressed route aims at its nominal rate and shows fewer frames
where pictures are left out.

Almost no source material is 25p. `23.976`, `24`, `29.97` and `30` all
have to be resampled in TIME on the way in, and how that is done is
visible:

- **drop** (nearest source frame) is what ffmpeg does by default. A 30
  fps source loses every 6th frame, which lands as a 73 percent motion
  spike on every 5th OUTPUT frame - a 5 Hz stutter. A 24 fps source is
  worse: it gains one DUPLICATED frame per second (measured at a
  dead-regular 25-frame spacing), and a periodic freeze reads worse than
  a periodic jump.
- **blend** (the default) linearly blends the two neighbouring source
  frames, at 4x the target resolution and then scaled down. On a
  cadence-folded judder metric it cuts the periodic component by 91-97
  percent on every genuinely-30 fps source measured, and removes 24 fps
  duplicates entirely.
- **mci** (`--retime mci`, opt-in) motion-compensates instead of
  blending. It is the best method measured on slow global motion -
  pans, zooms, drifting camera - and the worst thing to point at
  non-rigid motion, where optical flow tears and it loses to plain
  blending. Try it on a locked-off pan; do not reach for it by default.
  It costs roughly 5-7 s per clip on top of the extraction.

**A source already at the target rate is not touched at all** - no
filter is inserted and the frames go through exactly as they are. The
rate comes off the same ffmpeg banner probe that reads the source's
dimensions, so detection costs nothing; rates within 0.02 fps of the
target count as the target (ffmpeg prints the banner rate to two
decimals). A source whose banner carries no frame rate at all falls back
to nearest-frame selection rather than blending against a guess.

The encoder reports its decision on one line, e.g.

```
  retime: source 29.97 fps -> target 25 fps, blend (framerate filter at 1280x1024)
  retime: source 25 fps already at 25 fps target - not retimed
```

In the kit, set `VIDOPTS=--retime drop` (or `VIDOPTS_NNN`) to opt a
title out. `--retime` is part of the hashed argument vector the build
caches encodes against, so changing it re-encodes that title
automatically.

## The playback timeline

The encoder walks every clip as the player plays it, on a timeline of
the player's own costs, fitted to measurements of the player on a KS3
(core 3.03.03). Frame k is released at k periods and due one period
later. Each picture is painted over the screen that showed the picture
three before it, then switched to at a raster point the player chooses
(by a CPU write or the copper), and the timeline tracks the sound's
progress so the sound never waits.

- A picture whose paint ends by its due point is **on time**. One that
  ends later is **late**: it is shown when it is ready.
- A picture that would return to the frame loop more than 0.9 of a
  period after its due point, or switch after the next frame's due
  point, is **left out**: its section carries the sound and no
  picture, and the screens are untouched.

**Compressed.** A picture is full (with the scene's palette on a scene
change) when the screen it is painted over holds another scene or
nothing; otherwise it is the cheaper of a sparse picture and a full
one. The encoder reports the average rate (frames shown per second of
clip), the share of frames on time (forced full pictures not counted:
those painted over a screen that holds another scene or nothing, up to
the first three of each scene)
and the frames left out:

```
  plays at 22.1 frames a second on average; 27 in 100 frames arrive on time; 19 of 165 frames are left out
```

With `--direct-sound auto` the clip is stereo when at least 90 in 100
frames are on time with stereo, else mono, with a message giving the
stereo share. Under half on time, the encoder suggests a lower
`--dither` or mono sound.

**Uncompressed.** Every picture is full: with the palette when the
previous shown picture is of another scene, else without. The rate is
the fastest legal rate up to 25 (the `--fps` given, when the build
falls back from compressed, see "Route choice") at which a steady walk of 250 pictures,
each priced 1 percent above the fitted cost, has no late picture and
none left out; legal rates are 15625 / s to 2 places for each whole
sample count s, less those whose sound leaves fewer than 3 pad bytes.
In auto sound the rate is stereo's when stereo reaches the ceiling or
mono does not, else mono's. A rate given with `--fps` is held to the
fitted cost itself, and refused when it does not hold, naming the
fastest rate in each sound form and the tallest picture at that width,
both priced 1 percent above the fitted cost as the automatic rate is.
The figures below are for the fastest steady rate (no `--fps`).
At 25 fps the tallest pictures are 320x192, 280x217 and 256x238 with stereo sound and
320x203, 280x232 and 256x256 with mono; at 16.67 and 12.5 fps every
shape up to 320x256 passes. 320x256 itself plays at 18.92 stereo or
20.27 mono.

A picture of a one-frame scene (a palette picture the next shown
picture would follow with another) is left out, so no picture waits for
a palette switch; so is a picture the leave-out rule above drops. The
encoder prints how many:

```
  note: uncompressed leaves out 3 frames, at scene cuts on consecutive frames or where a frame would be late.
```

`--direct-transport-factor` scales the per-byte term for a card slower
or faster than the bench card; `--stall-budget measured` adds the bench
card's longest block wait to every picture.

## Route choice

A clip given `--direct` is uncompressed; one given `--compressed` or
`--sparse-hold` is compressed. Any other clip takes the default route,
compressed with a fallback: the encoder encodes the compressed timeline
(after its sound choice) and compares it with the uncompressed fastest
steady rate at the same shape, up to 25. With `--fps` given, the rate
is never changed: the comparison is against that rate itself, and
uncompressed is a candidate only when the shape holds that rate (the
same test `--direct --fps` passes). When the
compressed average is lower than that rate (by more than 0.01 fps), or
fewer than 10 in 100 frames are on time, it writes the clip
uncompressed instead and prints a note ending `; encoding uncompressed.
--compressed keeps it compressed.` When the uncompressed route cannot
write the clip (too long for the file limit at that rate, say), the
note ends `; keeping it compressed.` With `--compressed` (or
`--sparse-hold`), the same comparison prints a warning and the clip
stays compressed. With `--fps` given and a shape that does not hold
it, the clip stays compressed at that rate. It prints a warning
beginning `warning: this clip cannot keep the N frames a second asked
for`, naming the uncompressed fastest steady rate, only where the clip
would have fallen back had no rate been given: its compressed average
is below that fastest steady rate, or fewer than 10 in 100 frames are
on time.

`--report` records the outcome: `route` (`sparse` or `allfull`),
`route_fallback`, `route_reason` (`rate` or `on_time` for a fallback;
`fps` for a clip kept compressed with that warning) and
`uncompressed_fps` (the `--fps` given where the shape holds it, else the
fastest steady rate).

## Encode-time refusals

Every refusal names its remedy and is raised before a byte is written.

- **Sound floor.** One frame may carry at most 3072 real sound bytes
  (the player's per-frame sound section bound). Stereo needs fps >=
  10.17. Remedy: raise `--fps`.
- **Pad bytes.** A section's sound must leave at least 3 pad bytes in
  its last sector (the section's count and kind live there). A rate
  whose sound does not is refused, naming the nearest rates that work.
- **Uncompressed rate.** A `--fps` the shape does not keep up with, in
  the sound form asked for (see the timeline above).
- **Sound feed.** A shape and rate at which one full picture takes
  longer than the sound can wait is refused on either route.
- **Whole-file size and length.** A `.VID` may be at most 268,431,360 B
  (just under 256 MiB) and 65535 frames, whichever binds first - the
  player's hot filemap and its 16-bit frame counters. The refusal names
  the one it hit plus the longest clip this shape and rate can reach.
  Remedy: shorten the clip, use a smaller shape or a lower `--fps`, or
  split it across several `.VID` files played back to back.

`--report` writes a BuildReport JSON (shape, fps, frames, PSNR
mean/worst, bytes, seconds-per-MB, and for a sparse clip
`sparse_avg_fps`, `sparse_on_time`, `sparse_left_out` and
`sparse_left_out_frames`, `sparse_late`, `sparse_forced_full`,
`sparse_worst_late`, `sparse_sound`, `sparse_hold`, the switch counts
`sparse_direct`, `sparse_copper` and `sparse_next_window`, and the wait
counts `sparse_screen_waits` and `sparse_palette_waits`) for quality
tracking. `mode` is `sparse` for a compressed clip and `allfull` for an
uncompressed one.

## Format authority

The NXV v2 wire format - the 512-byte header and the byte values of
every layout - is frozen: what a released file means is never revised,
so a tool written against it stays correct. New capabilities arrive as
new header flag bits, which an older player refuses at open rather than
misplaying; the raw layout and the sparse layout below are two. If you
are writing a tool, the kit carries the format's definition, in order
of usefulness: `lib\nxv2dec.py` is the executable specification of the
player for every layout it plays, so what it does with a stream IS the
format's behaviour; `lib\nxv2sparse.py` defines the sparse sections and
pictures; and `lib\nxv2enc.py` carries the matching header layout,
constants and writers. Every section of the file is an exact multiple
of 512-byte SD blocks.

Audio is unsigned 8-bit PCM at 15625 Hz, full rate - no decimation.
Stereo is two bytes a sample; a raw or sparse clip may instead carry
mono: one byte a sample, stored at 15625 Hz and played on both speakers
at about 15559 Hz (about 0.4 percent slow). Palettes are scene-scoped
adaptive 256-colour (NR $44 write order, RRRGGGBB + expanded 9th blue
bit). Quantization targets are blue-noise ordered-dithered into the
9-bit display lattice (position-deterministic 32x32 void-and-cluster
tile - temporally stable, so it adds no change between frames of its
own); `--dither` sets the amplitude, 0.0-1.0 of a quantization step,
default 0.5. On the compressed route each picture is quantised to hold
colours steady against the picture it is painted over (`--sparse-hold
hidden`) or the picture shown before it (`previous`), so a pixel whose
source barely moved keeps its index.

`--dither-mode mixture` switches the dither to YLILUOMA POSITIONAL
MIXTURE DITHERING (Joel Yliluoma, "Arbitrary-palette positional
dithering algorithm", https://bisqwit.iki.fi/story/howto/dither/jy/ -
algorithm 2): per target colour the encoder builds a 32-slot candidate
list of palette entries whose GAMMA-CORRECT mean (gamma 2.2 - light
adds linearly, 8-bit values do not) reproduces that colour, sorts it by
luminance and indexes it with the same blue-noise tile. Every decision
inside it uses the article's luminance-weighted "RGBL" colour metric
(CIEDE2000 was deliberately not used - the article reports it works
better on some pictures than others and can scatter yellow pixels).
In this mode `--dither` means the fraction of each pixel's
quantization error to correct. It is OPT-IN: without `--dither-mode
mixture` nothing about your encode changes. Measured on the earlier
delta layout it lost 0.4-3.6 dB of per-pixel PSNR on every test clip,
was split on local-mean fidelity, carried a per-channel mean bias the
offset dither does not, and changed more bytes on colourful moving
content. Worth trying per title on gradient-heavy material; measure
before shipping it.

Both modes are a pure function of (x mod 32, y mod 32, source colour,
palette, amplitude): no frame index, no randomness, no error diffusion,
no dependence on neighbouring pixels' results.

Encoder emission constraint: palette entries whose RRRGGGBB byte
equals $E3 are reserved - the player keeps Layer 2 transparency
active during video with the global transparency colour NR $14 = $E3,
and hardware transparency compares only that first palette byte (the
9th blue bit is not compared), so such entries render as transparent
holes over the blanked layer below. The encoder therefore
excludes the two colliding lattice points, display colours (255,0,219)
and (255,0,255), from its representable display lattice; palette
derivation, the nearest-level snap and all quantization targets land
on a nearby lattice colour of the encoder's choosing instead, and the
wire-true quality metrics measure the actually-displayed colour.
Nothing is asked of the source material: near-saturated magenta in the
footage (red 238 or above, green 18 or below, blue 201 or above) is
converted like any other value and comes out as a nearby magenta the
encoder substitutes for it.

### Pixel order

A picture on the 320 surface is column-major over its own width and
height: columns of `height` bytes, left to right. No stride or gap
padding is written. In memory the 320x256 surface is column-major too
(address x * 256 + y), and a w x h picture occupies columns
(320 - w) / 2 onward, rows 0 to h - 1; the player's Y scroll and clip
window centre it on screen. A raw picture on the 256 surface (raw
layout only) is row-major.

### Raw layout

The raw layout (flags $13) is the base of the sparse layout. The
encoder no longer writes raw clips, and the player still plays them.

Header (the 512-byte NXV v2 header, little-endian fields):

| Offset | Size | Raw clip |
|---|---|---|
| 6 | 1 | width code: 0 = the 256x192 surface (row-major), 1 = the 320x256 surface (column-major) |
| 7 | 1 | picture height: 1-192 on code 0, 1-255 or 0 (= 256) on code 1 |
| 9 | 1 | channels: 2 (stereo) or 1 (mono) - 1 is accepted only on a raw or sparse clip |
| 10 | 2 | sample rate: 15625 |
| 12 | 1 | flags: exactly $13 (bits 0, 1 and 4). Bit 4 without bit 1 is refused |
| 17 | 2 | real sound bytes a frame: samples x channels, samples = round(15625 / fps); at most 3072 |
| 19 | 2 | ring start margin, blocks: the same value as offset 21 |
| 21 | 2 | per-frame cap, blocks: ceil(width x height / 512) + 1, which the player requires exactly |
| 23 | 2 | picture width in columns: 4-320 and a multiple of 4 on code 1; 256 on code 0 (not read) |

The other header fields are as in every NXV v2 header: the magic
`NXVID` (offset 0, 5 bytes), version 2 (5), fps x 10 (8, for
information only), the keyframe policy byte (13, not read by the
player), the frame count (14, 3 bytes, 1 to 65535), and zeros to the
end of the 512 bytes.

Each frame, in order:

1. **Sound.** The real sound bytes, then `$80` padding up to
   (real div 512 + 1) x 512 bytes, so at least one pad byte always
   follows. The last byte of this section is the frame tag: 0 = the
   pixels follow, 1 = a palette sector follows first. Any other tag
   stops playback.
2. **Palette sector,** only after tag 1: 512 bytes, the 256 colours in
   NR $44 order (byte 0 RRRGGGBB, byte 1 bit 0 the ninth blue bit).
3. **Pixels.** width x height bytes in surface order (see Pixel order),
   zero-padded to a multiple of 512.

A player older than the raw layout refuses the clip at its flag check.

### Sparse layout

What the encoder writes on both routes. A sparse clip is a raw clip on
the 320 surface (width code 1) with flags bits 5 and 6 also set: flags
exactly $73. The header fields are as a raw clip's of the same shape
and sound form, except the frame count, which is the number of
sections after the opening one. Flags $33 (an earlier two-screen
sparse layout from development builds) is refused at open; re-encode.

The file after the header is a run of sections. Section 0 is sound only
and silent; section k + 1 carries source frame k's sound, whatever its
kind. Each section, in order:

1. **Sound.** The real sound bytes, then `$80` padding up to
   (real div 512 + 1) x 512 bytes, with at least 3 pad bytes (a rate
   whose real bytes mod 512 is 510 or 511 is refused at encode and at
   open). The last byte is the section's kind, the one before it the
   picture's sector count, palette sector included.
2. **Palette sector,** kind 1 only, as in the raw layout.
3. **Picture.**

| Kind | Picture | Count |
|---|---|---|
| 0 | full picture: a raw frame's pixels, zero-padded to 512 | the pixel sectors |
| 1 | palette sector, then a full picture | the pixel sectors + 1 |
| 2 | sparse picture, the difference against the screen it is painted over | its list and pixel sectors |
| 3 | none: the screens are left as they are | 0 |

For kinds 0 and 1 the last sound byte means what a raw frame's tag
means.

**Screens.** The player paints over three Layer 2 screens. Picture j
(kind 3 sections are not pictures) is painted over the screen that
showed picture j - 3, so a kind 2 picture is the difference against
that one.

**Sparse picture.** One or more chunks, each a 512-byte list sector,
then the whole pixel sectors its ops consume; the last pixel sector is
zero-padded. Ops are 2 bytes, at most 256 a list sector:

- **read** (skip, j), with j = (256 - 2n) & 255 for 1 <= n <= 127: the
  position advances by skip, then n pixel bytes are written there.
- **control** (code, 0): 0 end of picture; 1 next pixel sector; 2 end
  of chunk; 3 next page; c >= 4 advance by (c - 3) x 256.

The position is (p, HL): p the 8K page (0-9) of the 320x256
column-major surface, HL 16-bit with $4000 the page's first byte, so
the linear address is 8192 p + HL - $4000. It starts at (0, $4000) and
is not reset between chunks. A read: HL += skip, n bytes written from
HL, HL += n. Next page: p += 1, HL -= $2000. Advance: HL += 256 (c - 3),
with no page step. Encoder rules: a read lies within one page and one
pixel sector; no op moves the position across more than one page
boundary (advances are split at page ends); a next-page op immediately
precedes the op whose target lies in the next page, and there is none
at p = 9. Reads stay inside the picture's area in memory.

### Older layouts

The delta layout of earlier kits - SKIP, RUN, COPY and palette opcodes
over the Layer 2 surface, keyframes composed hidden and flipped - and
the old direct layout still play, as they always did. `lib\nxv2dec.py` decodes them. Nothing in the
current encoder writes them.

## Known limitations

- Picture quality has no automatic check. The encoder reports how a
  clip will play (rate, on time, left out) from its model of the
  player, not how it will look. View the clip.
- The timeline is fitted to one KS3 with one SD card. A slower card
  plays late where the model said on time; `--direct-transport-factor`
  moves the uncompressed limits for it.
- Large/long source clips decode the full frame set into memory
  before writing (fine for cutscene-length clips; not optimized for
  feature-length encodes).
