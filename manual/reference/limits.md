# Limits

## At a glance

| Limit | Value | What happens past it | Explained in |
|---|---|---|---|
| Game logic (DDB part A) | 65535 bytes | The compiler stops with its own message | [DDB size](#ddb-size-two-64k-budgets) |
| Text region | 65535 bytes | The compiler stops with its own message | [DDB size](#ddb-size-two-64k-budgets) |
| Whole `GAME.DDB` | 131070 bytes (a format 1 game: 65535) | The build stops; a format 1 file over 64K stops the game with E2 | [DDB size](#ddb-size-two-64k-budgets) |
| Texts per table | 255 objects, messages, system messages and locations each | The compiler stops | [DDB size](#ddb-size-two-64k-budgets) |
| `0.XMB` external text | 64K compiled, for the whole game; no per-call limit | The compiler stops | [XMESSAGE / XMES](#xmessage-xmes) |
| Parts | Part 1 plus `PART2\` to `PART9\` | A switch to a missing part does nothing | [Multi-part games](../multi-part-games.md) |
| Location picture | 320 wide up to 256 rows, or 256 wide up to 192 rows; 255 colours (index 255 is transparent) | The build stops | [Graphics](../pictures.md#what-the-art-must-be) |
| Live ink/paper combinations | 128 on screen at once | The oldest is reclaimed and its text changes colour | [Porting](../porting.md#only-128-inkpaper-combinations-can-be-on-screen-at-once) |
| `FONT.CHR` | Exactly 2048 bytes (a `.ch8` source: 768); fonts 0-9 | The built-in font plays | [Fonts](../fonts.md) |
| `POINTER.SPR` | Exactly 256 bytes; shapes 0-9 | The default arrow plays | [Mouse](../mouse.md#the-format) |
| Sprite sets running at once | 8; set numbers 0-254 | A further start is ignored | [Animated sprites](../sprites.md#budgets) |
| Sprite cells, all running sets | 63 8-bit or 126 4-bit cells; 127 hardware sprites; 16 palette blocks less the pointer's | The start is ignored | [Animated sprites](../sprites.md#budgets) |
| One sprite set | Frames 16 to 128 pixels in steps of 16; 1 to 255 frames; frame table 1024 bytes | The build refuses it | [Animated sprites](../sprites.md#budgets) |
| Song slot (`GAME.AKY`, `NNN.AKY`) | 10208 bytes, three PSGs | The build stops; stream it as `STREAM_NNN.aks` | [Audio](../audio.md#music) |
| Effects bank (`<GAME>_FX.aks`) | 2048 bytes | The build warns and leaves the bank out | [Audio](../audio.md#ay-sound-effects) |
| Sample (`NNN.WAV`) | 8-bit unsigned PCM, mono or stereo, 3500 to 20000 Hz; any length | The sample does not play | [Audio](../audio.md#digital-samples) |
| Sample held in memory | 24K per channel; larger samples stream from the card | - | [Audio](../audio.md#length-and-streaming) |
| File pieces on the card | 8, for a sample or a cutscene read as it plays | It is refused; defragment the card | [Audio](../audio.md#length-and-streaming), [Video](../video.md#8-if-it-will-not-play) |
| Video file | 256 MB (268,431,360 bytes) and 65535 frames | The encoder refuses it | [Video](../video.md#clip-length-limit) |
| Video sound | 3072 bytes a frame, so stereo needs 10.17 fps or more | The encoder refuses it | [Video](../video.md#5-frame-rate-and-matching-your-source) |
| Video frame rate | 25 frames a second tested | Encoded with a warning | [Video](../video.md#5-frame-rate-and-matching-your-source) |
| Video memory | A 2MB Next; 80K more while a clip plays | The clip is skipped | [Video](../video.md#memory) |
| `GAME.XBN` | 16384 bytes, header included; one per game | Externs are off | [GAME.XBN](#gamexbn) |
| `SVC_GETMSG` result | 256 bytes | Truncated | [GAME.XBN](#gamexbn) |
| Extern state area | 128 bytes | - | [Externs](../externs.md#the-extern-state-area) |
| Hint file (`GAME.HNT`) | 256 topics, 255 levels per topic, 64KB of text | The build stops | [Hint files](#hint-files-gamehnt) |
| Loader intro | 64 slides; 224 `LINE`s per scroll; 255 `TEXT` and `LINE` items; 3500 bytes of caption text; 128 ink/paper combinations | The build stops | [Loader intro](../intro.md#limits) |
| Intro music | AKY 16K, STREAM 384K, NDR 64K | The build stops | [Loader intro](../intro.md#music) |

## DDB size: two 64K budgets

The kit compiles every game with NextDAAD text format 2 (NDRC's
`-nxtext`). A format 2 `GAME.DDB` is two parts, each with its own
65535-byte budget:

| Budget | Limit | Holds |
|---|---|---|
| Game logic | 65535 bytes | header, objects, vocabulary, connections, processes, and the text lookup tables |
| Text region | 65535 bytes | the token dictionary and every compressed text: objects, system messages, messages and locations |
| Whole file | 131070 bytes | both |
| Texts per table | 255 | objects, messages, system messages and locations each - format 2 does not change these |

The compiler reports both sizes after each build
(`Part A is <n> bytes, text region is <n> bytes.`) and stops with its
own message when either budget is exceeded: `DDB file goes <n> bytes
over the 65535 memory address boundary` for the game logic, `Text
region goes <n> bytes over the 65535 limit` for the text. The build then
checks the file itself against 131070 bytes.

A game with no repeated text at all is compiled as text format 1
instead, one image that must fit in 65535 bytes. NextDAAD refuses a
format 1 file larger than that at boot with
`NextDAAD: DDB oversize - E2`, and a format 2 file whose text region is
damaged with `NextDAAD: DDB text format - E5`.

The 64K figure is a property of the format rather than a budget someone
chose: a DDB pointer is 16 bits, so 65536 is every distinct position one
can name. Format 2 points at its texts from inside the game logic with
offsets into the text region, which is how the text gets a 64K of its
own.

A file over 64K takes up to four extra 16K memory banks while it runs;
a multi-part game switches between parts of any size - see
[Multi-part games](../multi-part-games.md).

Databases for the classic ZX targets carry pointers counted from $8400,
the address a Spectrum loads them at, which leaves only 31744 bytes
below the top of a 64K address space. NextDAAD compiles for its own
target, whose pointers are plain offsets into the file, so the whole
64K is usable.

The relief valve is XMESSAGE, below: moving text out of the DDB and into
`0.XMB` frees the same bytes inside the text region (inside the one 64K
image, for a format 1 game), at the cost of the separate external-text
budget instead. A game approaching the text limit
should move its largest or least-frequently-seen text (long room
descriptions, help text, endgame text) to XMESSAGE first.

## XMESSAGE / XMES

XMESSAGE (adds a trailing newline) and XMES (does not) print text
stored externally in `0.XMB`, a file ndrc writes during compilation
whenever your DSF uses either condact (staged into `RELEASE\<GAME>\DATA\`
automatically - see below). Two limits to know:

- **No per-call length limit on this target.** The DAAD manual gives
  511 characters per call. That figure belongs to the +3 and 128K
  interpreters, which swap each message through a 512-byte buffer, and
  the compiler applies it only when you build for one of those targets.
  Building for the Next, a single call is bounded only by the 64K total
  below. Keep to 511 anyway if the same source may also be built for a
  +3 or 128K release. For readability rather than for any limit, long
  passages still read better chained - use XMES (no added newline) for
  the earlier calls so the text runs as one continuous block, and
  XMESSAGE (or a trailing newline token) only for the last one.
- **64K total, compiled.** `0.XMB` holds the compiled (token-compressed)
  bytes of every XMESSAGE/XMES call in your whole game, back to back,
  with no gap or padding between entries on this target. That 64K is a
  budget shared across the WHOLE game, not per call - a game that
  leans heavily on XMESSAGE should watch its total external-text
  volume, not just individual message length.

`0.XMB` is staged into `RELEASE\<GAME>\DATA\` automatically, right after
`GAME.DDB`, whenever your DSF uses XMESSAGE or XMES. ndrc writes `0.XMB`
into your game folder during the DDB compile step; `lib\build.ps1`
then moves it to `RELEASE\<GAME>\DATA\0.XMB` (or
`RELEASE\<GAME>\DATA\PART<n>\0.XMB` for a
part - see [Multi-part games](../multi-part-games.md)), where it must
sit alongside `GAME.DDB` on the SD card - without it, XMESSAGE/XMES
would silently no-op at runtime rather than failing loudly. A DSF with
no XMESSAGE/XMES calls produces no `0.XMB`, and the build stages none.

## GAME.XBN

An [extern](../externs.md) binary is capped at **16384 bytes (16K)**,
header included - a size larger than that on disk is rejected at boot
and the game plays with externs off. **One `GAME.XBN` per game**: there
is no per-part extern file, and the same binary stays loaded across
every part switch. A single `SVC_GETMSG` call is capped at **256
bytes**; a longer database message is truncated, not rejected, and the
returned length always matches what actually landed in the buffer. See
[XBN format](xbn-format.md) for the full header and validation rules.

## Hint files (GAME.HNT)

The [hints extern](../extern-collection.md#hints-a-hint-book-on-the-card)'s packed hint file holds up to **256
topics** (numbered 0-255), up to **255 levels per topic**, and up to
**64KB of hint text** in total across the whole file - `hintpack.ps1`
enforces all three at build time. The progress file `GAME.HPR` is a
fixed 256 bytes, one per topic. These are the hints module's own caps,
separate from the DDB and XMESSAGE budgets above; hint text costs the
database nothing.
