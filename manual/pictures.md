# Pictures

Location pictures and a title screen, drawn on the Next's Layer 2
picture layer. How the pictures sit beside the text is in [Screen and text](screen-and-text.md), and buffered
drawing, palettes and colour cycling are in [Picture effects](picture-effects.md).

## Where pictures go

Put your artwork in your game folder's `IMAGES\`, named by DAAD picture
number: `001.png`, `002.png`, and so on. `BUILD.BAT` converts each one
and stages it in `RELEASE\<GAME>\DATA\` under the same number. Your game shows it with
the ordinary `PICTURE` and `DISPLAY` condacts - nothing about drawing a
picture is Next-specific.

`IMAGES\DAAD.png` is the exception: it is the title screen rather than a
numbered picture. See below.

A numbered PNG with a sidecar text file beside it (`IMAGES\012.txt` for
`IMAGES\012.png`) becomes a positioned picture instead, drawn at a
position of its own - see [Positioned pictures](#positioned-pictures).

## What the art must be

Every source PNG must be an **8-bit paletted (indexed) PNG**. Truecolour
images are rejected - quantize to an indexed palette before exporting,
either in your paint program or with [NextDither](#nextdither), which
does it for this target specifically.

**Quantize to 255 colours, indices 0-254.** Palette slot 255 is
reserved: pixels drawn with it become transparent holes. Leaving it
unused is what keeps a picture fully opaque, and it is the setting you
want unless you are deliberately putting a hole in the art - see
[Transparency](#transparency) below. Most paint programs let you set the
palette size directly when exporting an indexed PNG; a plain 256-colour
export can scatter a few pixels onto slot 255 without your noticing.

The **width decides the shape**, and only two widths are accepted (unless the PNG has a sidecar - see
[Positioned pictures](#positioned-pictures)):

| Width | Becomes | On screen |
|---|---|---|
| **320** pixels | `NNN.NX2` | Full screen, border area included |
| **256** pixels | `NNN.NXI` | The classic paper area, inset by the border on every side |

Without a sidecar, any other width stops the build with `expected a 320
or 256 wide PNG named with a picture number`. The same message covers the other half of
the rule: the file name must contain a number, so `cellar.png` is
refused as surely as a 512-wide image is.

Height is free: up to 256 rows for 320-wide art, up to 192 rows for
256-wide art. An ordinary picture (one without a sidecar) shorter than
the full screen is drawn **top-aligned**, and the screen below it stays
transparent, so a text
window under the art shows through without your having to draw anything.
That is the usual way to combine a picture with a description, and it
needs nothing transparent in the artwork itself.

If you are using 256-wide art, lay your text windows out the classic
way, inside the paper area - the picture occupies the middle of the
screen and leaves the border free.

Setting `COMPRESS=1` in your game's `<GAME>.CFG` ZX0-compresses each converted
picture, which makes for a much smaller SD card image. The interpreter
decompresses on load, so nothing else changes.

## NextDither

Getting a photograph or a painting down to 255 colours that look right
on this hardware is the hard part of location art, and a general-purpose
paint program does it blind - you cannot see the Next's own colours
while you choose them.

**NextDither** is a free converter built for this target. Download it
from <https://absent42.itch.io/nextdither>.

It does the two things this page asks of you, and does them together:
it quantizes to the Next's palette with real dithering and a live
preview of the result, and it reserves palette slot 255 with the
transparency colour so your art comes out ready to use.

### One image

Open the source, pick the **NextDAAD Layer 2** preset, and export an
**indexed PNG** into `IMAGES\` with a numbered name. The build converts
it from there like any other PNG.

That preset frames to 320x256 and letterboxes rather than crops, so
nothing is cut off, and it anchors the picture to the top - padding
collects at the bottom of the screen, which is where a text window
usually sits and where the transparent fill lets your text show through.
Dithering is Floyd-Steinberg with serpentine scanning, which is the
setting that suits most photographic sources.

Choose 256 wide instead if you want [the classic bordered
screen](screen-and-text.md#the-classic-bordered-screen).

### A folder at a time

NextDither converts a whole folder against a saved preset, so a set of
location pictures comes out consistent rather than tuned one by one.
Point it at your source folder, set the output to `IMAGES\`, and name
the outputs from the source filename so `cellar.png` keeps its identity
through the batch.

Remember the kit needs a **number** in each filename - `001.png`,
`002.png` and so on - so either name your sources that way before the
batch or use the naming pattern to add the number on the way out. A file
without one is refused by the build.

### Transparency in NextDither

NextDither writes the reserved colour into slot 255 for you, so a hole
you paint in the source is a hole on screen. The rule is the same one
described under [Transparency](#transparency) below - this is the tool
doing it rather than you arranging a palette by hand.

If you do not want any transparency, keep that colour out of the source
art and slot 255 stays unused.

### Other output

NextDither also writes `.NX2` and `.NXI` files directly, along with
ZX0-compressed variants, and the kit takes those too - see
[Already-converted artwork](#already-converted-artwork). It can also
write a standalone palette file (`.nxp`). The kit has no use for one -
every picture carries its own palette - so do not put palette files in
`IMAGES\`.

Either route works. The indexed PNG is the one to reach for by default,
because the build audits the palette of everything it converts and tells
you what it found. A ready-made file is staged untouched, so it only
gets that check if it is uncompressed, and a compressed one cannot be
checked at all.

## Transparency

**Paint `#FF00FF` into palette slot 255. Those pixels are transparent**,
and the text layer shows through them.

That is what makes a full-screen picture with a hole in it possible: put
the hole where your text window will sit, and the picture frames the
text on all sides instead of sitting above it.

**Where the hole goes.** Text is an 80x32 grid of characters, and a
320-wide picture covers exactly the same area of screen, so one
character cell is **4 picture pixels wide and 8 tall**. To place a hole
for a window opened with `WINAT row column` and `WINSIZE height width`:

```
left   = column x 4        width in pixels  = width  x 4
top    = row    x 8        height in pixels = height x 8
```

So `WINAT 20 4` with `WINSIZE 10 72` wants a hole 288 x 80 pixels with
its top-left corner at pixel (16, 160) of a 320x256 PNG.

| Text width | Picture width | `left` | `top` | Pixels per column |
|---|---|---|---|---|
| 80 columns | 320 | column x 4 | row x 8 | 4 |
| 80 columns | 256 | (column - 8) x 4 | (row - 4) x 8 | 4 |
| 40 columns | 320 | column x 8 | row x 8 | 8 |
| 40 columns | 256 | (column - 4) x 8 | (row - 4) x 8 | 8 |

The hole's width is the window's width times the pixels per column, and
its height the window's height times 8.

256-wide art uses the same cell sizes but sits inset by 32 pixels on
every side, so take 8 off the column and 4 off the row before
converting. That is the arithmetic behind the classic paper area
described above: columns 8 to 71 is 64 cells, 64 x 4 = 256 pixels
across, and rows 4 to 27 is 24 cells, 24 x 8 = 192 pixels down.

A [positioned picture](#positioned-pictures) is placed on the screen at
its own X and Y, so its hole is counted from the picture's own top-left
corner. Work out `left` and `top` as above - for a picture in the
256x192 mode, taking 8 off the column and 4 off the row first - then
subtract the picture's X from `left` and its Y from `top`. A floating
picture has X and Y of 0 in its header and sits at its window's corner,
so subtract the window's corner instead: `left = (column - window
column) x 4`, `top = (row - window row) x 8`. In 40-column mode a
column is 8 pixels, not 4, and the 256x192 inset is 4 columns, not 8.

**The colour has to be in slot 255.** Only that slot is transparent. The
same magenta anywhere else in your palette comes out opaque, with
nothing on screen to tell you why, so if your hole renders as solid
magenta that is the first thing to check. Most editors let you set a
specific palette slot: in Aseprite you can edit the entry directly, and
in an indexed export from other tools you may need to reorder the colour
table so your transparent colour is last.

**The build reports how many transparent pixels a converted picture has,
but only with `COMPRESS=0`.** A compressed picture has no readable
palette, so a `COMPRESS=1` build reports nothing at all - neither that
count nor the palette-collision warning described in
[Picture format](reference/picture-format.md#10-verifying-your-output). If
you ship compressed art, run one build with `COMPRESS=0` and read them
from that.

The report appears on the build that converts the picture, and a picture
is only converted again when you change it. To see the report for every
picture at once, run `CLEAN.BAT` and then build.

The count is the quickest way to confirm the hole is the size you
intended, and to catch one you did not ask for. You can also run the
audit script directly against a converted file, as
[Picture format](reference/picture-format.md#10-verifying-your-output)
describes.

**A picture with no slot-255 pixels is fully opaque**, which is the
normal case - and the case you get by quantizing to 255 colours, indices
0-254, as above. A 256-colour export instead leaves slot 255 in play,
and a handful of pixels landing there become a handful of holes in the
shipped picture.

**Draw hole edges hard.** One flat colour, no anti-aliasing and no
dithering across the boundary. A soft edge leaves a fringe of
near-magenta pixels that are ordinary opaque colours, so the hole gets a
magenta halo instead of a clean edge.

**Near-saturated magenta elsewhere is altered slightly.** Any colour
that converts to the reserved value - red 238 or above, green 18 or
below, and blue 201 or above - is moved one step up the green scale as
the picture loads, so it stays opaque but comes out a very slightly
paler magenta than you painted. This exists so that a stray highlight
cannot punch a hole you did not ask for. If you want a hot magenta
somewhere in the artwork, moving any one channel out of that range is
enough.

### Transparency across the kit

Each kind of artwork marks its transparent pixels its own way:

| Artwork | Transparent pixels are |
|---|---|
| Location pictures and title screens (Layer 2) | palette slot 255, whatever colour it holds; `#FF00FF` by convention |
| Mouse pointer (`POINTER.SPR`) and 8-bit sprite files (`.spr`) | the byte `$E3` (colour 227) |
| Mouse pointer and sprite sheets made from a PNG | the colour `#FF00FF`, in any palette slot |
| 4-bit sprite sets | entry 3 of each palette block; the kit puts your magenta there |
| Loader intro colour fonts | `#FF00FF`, and index 0 of every colour block |
| Text | `PAPER 227` and `INK 227` - see [Text over a picture](screen-and-text.md#text-over-a-picture) |
| Cutscenes | none: the encoder keeps every colour away from the transparent value |

## Positioned pictures

An ordinary picture covers the whole picture area and replaces what was
there. A positioned picture is a rectangle of any size that draws only
its own area and leaves the rest of the screen alone. Use it for a
status frame, an inventory panel, a portrait, a map inset or a HUD.

A positioned picture is either **fixed** at a pixel position, or
**floating**, which places it at the top-left corner of the current text
window. The corner is worked out in window cells: each cell is 8 Layer 2
pixels tall, and 4 wide in an 80-column game or 8 wide in a 40-column
game. A floating picture larger than the window is cut to the window.
In a 256-wide game the window corner can sit outside the picture area
(it is inset by 32 pixels), so a floating picture in a window that
reaches the border loses its top-left strip. An armed position override
(below) turns the cut to the window off.

### Making one

Put a sidecar beside the PNG: `IMAGES\012.txt` for `IMAGES\012.png`.
`BUILD.BAT` then builds `012.NX3` (or `012.NX3.ZX0` with compression on)
instead of an ordinary picture. The sidecar is `key=value` lines, with
`;` starting a comment, and takes three keys:

```
; 012.txt - inventory frame
at=8,16          ; fixed, X and Y in pixels. at=window = floating
palette=128-255  ; optional, default 0-255. palette=none = change no colours
mode=256         ; optional, 256 or 320
```

- `at` is required.
- The PNG may be any width and height that fits the screen. A fixed
  picture must fit with its position; the build fails otherwise.
- `palette=F-L` limits the picture to palette entries F to L. Only those
  entries are changed when it draws. `none` changes no colours at all and
  the picture uses whatever the palette already holds.
- `mode` is 256 (the 256x192 area, positions counted inside the classic
  picture area) or 320 (the full 320x256 screen). Leave it out and the
  kit decides from your other pictures: a 320-wide ordinary picture
  (or a ready-made NX2) makes the game 320, a 256-wide one (or NXI)
  makes it 256, and sidecar `mode=` keys and ready-made NX3 files vote
  too. The title screen does not vote. With no vote the game is 256.
- Any other key in the sidecar fails the build, as does a `.txt` with a
  digit in its name and no PNG of the same name. A `.txt` with no digit
  in its name is ignored.
- A game that uses positioned pictures has one Layer 2 mode. Two
  votes that disagree fail the build, naming both files. A game with no
  positioned pictures is not checked: it can still mix 320 and 256
  plain pictures and titles, as before.

A picture you have already converted can be dropped in as `NNN.NX3`
(or `NNN.NX3.ZX0` / `NNN.N3Z`). The kit stages it as it is after
checking the header (magic, version 1, mode 0 or 1, raw length 16 + 512 +
width x height) and that its mode matches the game's. See
[Picture format](reference/picture-format.md) for the file layout.

### How it draws

`PICTURE` and `DISPLAY 0` work as before. The difference is what
`DISPLAY 0` does with a positioned picture: it adds the rectangle to
what is on screen and does not clear anything else. Three consequences:

- **Transparent pixels overwrite.** Index 255 is written like any other
  pixel, so a hole in the picture clears the art underneath it to
  transparent in that rectangle. Positioned pictures do not blend.
- **A plain picture still clears everything.** `DISPLAY 0` of an ordinary
  picture clears and replaces the whole picture, so positioned art on
  screen goes away. In a game that uses frames, panels or an inventory
  display, convert the location pictures to positioned pictures too (a
  sidecar with `at=0,0`, with `mode=` set if no ordinary picture fixes the
  mode) so showing a new location leaves the frame
  alone.
- `GFX n 2` swaps the surfaces and shows the other one whole, so it also
  reveals anything else the back surface holds.

### Splitting the palette

A Layer 2 picture is 256 colours and every positioned picture shares the
one palette. Each picture changes only its own `palette=F-L` entries, so
give each kind of picture its own slice and they can coexist.

Keep the art inside its slice when you convert it. In NextDither, use a
preset for each kind of picture. For example, location art takes entries
0 to 100: Auto on 0-100, Blocked on 101-255, and `palette=0-100` in the
sidecar. A HUD or frame that sits over it takes the rest: Blocked on
0-100, Auto on 101-150, Blocked on 151-255, and `palette=101-150`.
Pixels that use an entry outside the declared range draw in whatever
colour that entry holds from earlier, and the kit's picture check warns
about them when it converts (only for uncompressed builds, `COMPRESS=0`).

Colour cycling (`GFX n 11`) and the fade extern change the live palette.
Stop a cycle with `GFX n 12` before a positioned `DISPLAY` whose range
overlaps the cycled entries, or the picture's colours and the cycle will
fight.

### Drawing at a different place

`GFX x 8` and `GFX y 15` move the next `DISPLAY 0` without touching the
picture file:

- `GFX x 8` sets the X position to `x * 8` pixels, from 0 to 31 in a 256
  game or 0 to 39 in a 320 game. For finer X, put the position in the
  sidecar.
- `GFX y 15` sets the Y position to `y` pixels.
- Either one arms the override and an axis you did not set is 0.
  Both apply to the next `DISPLAY 0` only, then clear. They apply to
  fixed pictures, floating pictures and ordinary pictures alike, and an
  ordinary picture drawn this way is drawn at its full size and takes
  the whole palette.
- A position that runs off the screen is clipped to the screen, not
  refused.
- `GFX n 27` cancels an armed override without drawing. Any `DISPLAY` of
  a number other than 0 cancels it too. `RESTART`, `LOAD` and a move to
  another part do NOT cancel it, so cancel with `GFX n 27` if a game could
  get that far with one armed.
- The parameter takes indirection like any other, so a flag can hold the
  position: `GFX @10 8`.

`GFX n 7` clears both Layer 2 surfaces, the front and the back, in one
call. It is the same as `GFX n 5` followed by `GFX n 6`, and `n` is
ignored. Use it to clear positioned art before a screen with no frame.

### Corners and limits

- A positioned picture of the other mode switches the Layer 2 mode. The
  screen is cleared and the mode changes first. A game with positioned
  pictures is built to one mode, so do not plan on mixing modes in one,
  but a picture of the wrong mode does not leave a half-drawn screen. While drawing into the buffer
  (`GFX n 4`), a picture of the other mode is skipped, since the hidden
  surface cannot change mode.
- In buffer mode (`GFX n 4`), a positioned `DISPLAY 0` draws to the
  hidden surface, and its palette range changes only the hidden palette,
  so nothing shows until `GFX n 0` or `GFX n 2`.
- A tall positioned picture may tear for one frame, with its upper part
  showing before the lower part. The colours of its palette range also
  change at the moment it starts drawing. Both are cosmetic and brief;
  draw it in buffer mode and reveal it if a game cannot tolerate that.
- A height of 0 in a header means 256 rows.

Known limitations:

- Switching mode drops a pending buffered reveal.
- When the picture memory is full, only uncompressed picture files can
  still be shown. A positioned picture is then drawn at `PICTURE` time,
  with the window and override as they are then, and a plain picture
  under an override draws as a plain picture: the override is not
  applied and the next `DISPLAY 0` spends it.

## Title screens

Ship `IMAGES\DAAD.png` and the game shows it at cold boot, over the
boot music if you have any, until a key is pressed. Then play begins as
normal. No source changes are needed, and a game with no title art boots
straight into play.

The art rules are identical to location pictures: 8-bit paletted PNG,
320 wide for full-screen or 256 wide for the classic bordered frame,
same `COMPRESS` handling. A title cannot be a positioned picture: the
kit takes no `DAAD.txt` sidecar, and the title is always drawn whole.

The title is shown once, at cold boot, and is never overridden per part
in a [multi-part game](multi-part-games.md).

For a slideshow with music instead of a single picture, see [Loader
intro](intro.md); a game may ship both.

## Already-converted artwork

Picture files converted elsewhere are staged untouched - the build does
not try to reconvert them.

**Location pictures go in `IMAGES\`**, named by number exactly as the
PNGs are: `001.NX2` for 320-wide art, `001.NXI` for 256-wide, or a
compressed `001.NX2.ZX0`, `001.N2Z`, `001.NXI.ZX0` or `001.NXZ`. A
positioned picture is `001.NX3`, or compressed `001.NX3.ZX0` or
`001.N3Z`; the kit checks its header and mode first. If both
a `001.png` and a ready-made `001.NX2` are there, the PNG conversion
wins. If you have several forms of the same number, the one staged is
the one the interpreter would load first: `.NX2` forms, then `.NXI`,
then `.NX3`, each compressed before uncompressed. Either way the build
prints a note naming the file used and the files set aside. Two files of
the same form for one number (`001.NX2` and `1.NX2`), or two PNGs with
the same number, stop the build: keep one of them.

A `.NX2`, `.NXI` or `.NX3` (or a compressed form) in `IMAGES\` whose
name is not a picture number stops the build rather than being ignored, so a file that could never be
loaded does not pass unnoticed.

**The title screen goes in the game folder itself**, not in `IMAGES\` -
a ready-made `DAAD.NX2` or `DAAD.NXI`, or a compressed variant. An
`IMAGES\DAAD.png` wins if you have both.

Staged-as-is means the kit never saw your source art, so the palette
audit is the only check these files get, and it can only read the
uncompressed ones. A compressed file is staged unexamined.

[Picture format](reference/picture-format.md) documents the file layout
itself - what the palette bytes mean, what the loader refuses, and which
ZX0 variant to compress with - for anyone writing a converter or paint
tool export.
