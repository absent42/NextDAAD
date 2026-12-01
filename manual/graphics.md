# Graphics

Location pictures and a title screen, drawn on the Next's Layer 2
picture layer.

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
screen](#the-classic-bordered-screen).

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

### Transparency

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

## The classic bordered screen

256-wide art gives you the traditional Spectrum look - a picture sitting
in the paper area with a coloured surround around it. To lay your text
out to match, keep your windows inside the paper area of the 80x32 text
grid, which spans rows 4 to 27 and columns 8 to 71. `WINAT 4 8` with
`WINSIZE 24 64` is the whole classic screen.

`BORDER n` sets the surround, taking the same 0-255 range as `INK` and
`PAPER` - see [Colours](colours.md) for
what the numbers mean. What it colours here is everything outside the
artwork and the text.
There is no classic border on this target - the text layer covers the
whole display, edge to edge, and the old ULA screen is switched off
underneath it - so the interpreter colours the area the picture and the
text do not reach instead. The result on screen is the one you expect.

320-wide art covers the border area as well, so in a 320-wide game
`BORDER` shows only through transparent pixels and where no picture has
drawn (below a short picture, or around positioned pictures on a
cleared screen).

## Text colours are never at risk

Text is drawn on its own layer with its own fixed palette. A picture's
palette only ever reaches Layer 2, so no artwork can recolour your
prose, however extreme its palette.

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

## Text over a picture

`GFX 1 17` puts the text layer on top of the picture; `GFX 0 17`
restores the default, picture on top. With the text layer on top,
`PAPER 227` lets the picture show through wherever it is used, so a
full-frame picture needs no hole cut into it and the same artwork works
under any text layout - no per-window arithmetic against the picture,
unlike the hole-punching route above. Both routes remain valid: holes
in the artwork are still the right answer when the picture should stay
on top of a window instead of behind it (a status bar or graphic border
you don't want text drawn over, for instance).

`PAPER` and `INK` are independent here, and each does its own job:

- **`PAPER 227` makes the cell's background transparent, and its
  colour then has no visible effect.** Transparency replaces the paper
  colour rather than tinting it, so there is nothing left of the paper
  to see - the picture shows through instead. `INK` alone decides how
  the glyphs on that cell render, and any ink value works: `PAPER 227`
  with `INK 15` gives solid white text over the picture, which is the
  ordinary way to use this.
- **`INK 227` additionally makes the glyphs themselves transparent.**
  The ink pixels become see-through, so the picture shows through the
  letter shapes - a stencil. Combine it with an opaque paper for
  picture-filled lettering on a solid band, or with `PAPER 227` for a
  cell that is transparent throughout.
- **A window using `PAPER 227` gets the default block cursor with
  transparent glyph pixels.** The block cursor is drawn in the
  window's colours inverted (paper and ink swapped), so a window whose
  paper is 227 draws its cursor with ink 227 - a see-through cursor
  block over whatever glyph shape it lands on, visible over the
  picture only when the text layer is on top (`GFX 1 17`, see sub 17) -
  see [Parser cursor](#parser-cursor) for a cursor with its own colours.

**Where there is nothing to show through, you get the border colour.**
Transparent paper falls through to whatever `BORDER` last set wherever
the picture layer has nothing opaque underneath: a transparent pixel,
part of the screen no picture has drawn, or the area outside the picture
layer altogether. Which areas those are depends on the Layer 2 mode and
on what has been drawn:

- While the 256x192 mode is showing, the picture layer covers only character columns 8
  to 71 and rows 4 to 27, so transparent paper outside that rectangle
  always shows the border colour.
- While the 320x256 mode is showing, the picture layer covers the whole screen, so only
  what has been drawn decides it. A full-size opaque picture leaves no
  gap, but below a short picture, and outside the rectangles of
  positioned pictures on a cleared screen, transparent paper shows the
  border colour too.

**Legibility over artwork is yours to solve.** with `GFX 1 17` ink now sits over whatever
the picture happens to be doing at that spot, and that varies per
picture. Three approaches work and none needs anything from the
interpreter: keep a strip of solid paper where text must always be
readable, keep the artwork dark where text lands, or choose an ink that
survives everything the art can put behind it.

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

## 40-column games

`GFX 1 18` switches the tilemap from 80x32 single-width text to 40x32
double-width text - fewer, wider columns, for a game that wants larger
glyphs at the cost of characters per line. `GFX 0 18` returns to 80x32.
See the sub-command table below for the full switch behaviour (layout
reset, style kept, game-owned, same-width no-op).

Author against your chosen width from the start, not as an afterthought:

- **Every coordinate is in the current width's columns.** `WINAT`,
  `WINSIZE`, `TAB` and `CENTRE` all take column numbers against
  whichever width is active, so a window sized for 80 columns covers
  only the left half of a 40-column screen and a `CENTRE` computed for
  80 lands off-centre at 40. Write your layout against the width you
  intend to ship, not the boot default.
- **Set `COLS=40` in your game's `<GAME>.CFG`.** The build then
  compiles with NDRC's `-cols=40`, which sets the exported `COLS` symbol
  to match, so any source arithmetic against `COLS` (window widths,
  centring, wrap columns) comes out right for the width the game
  actually runs at. Blank is 80, the interpreter's boot width.
- **Issue `GFX 1 18` in the init process, before drawing anything.**
  The switch clears the screen and resets every window's position and
  size, so doing it first avoids drawing at the wrong width and
  immediately wiping it. `INK`, `PAPER` and `MODE` survive the switch;
  set them before it and the cleared screen already takes window 0's
  paper.
- **Layer 2 hole-cutting moves with the width.** [Transparency](#transparency)
  above gives `left = column x 4, width = width x 4` against a 320-wide
  picture, because one 80-column text cell is 4 picture pixels wide. A
  40-column cell is double that: 8 picture pixels wide in the same
  320-wide picture modes, so a hole for a 40-column window uses `column
  x 8, width x 8` instead - halve the 80-column multiplier's assumption
  and the hole comes out half the intended width. At 40-column width the
  Transparency section's 256-wide example spans text columns 4 to 35, at
  8 Layer 2 pixels per text column.
- **Floating pictures anchor to the wider cells too.** A floating
  [positioned picture](#positioned-pictures) lands at its window's
  corner counted in window cells, 8 Layer 2 pixels wide in 40-column
  mode (4 in 80-column mode), so the same `WINAT` puts it twice as far
  from the screen's left edge.

**Flag 29 and flag 62 are unaffected by the width.** The 1991 DAAD
manual's classic inference - flag 29 under 128 means an 80-column
text-only machine - is a period-hardware correlation this interpreter
does not honour: flag 29 stays 129 and flag 62 stays 144 in both
widths, because graphics remain available whichever width the game is
running at. A game knows its own width because it chose it with `GFX n
18`, not by reading these flags.

## GFX sub-commands

`GFX n s` takes the sub-command in its **second** parameter, `s`. There
are no symbolic names for these - DAAD Ready's Appendix D covers `SFX`
and `MOUSE` only - so write the number.

For every sub-command except 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19,
20, 21, 22, 23, 24 and 25 the first parameter `n` is ignored: the buffer
operations act on the whole surface and take no argument. For 9, 10 and
11, `n` is a flag number, the first of a group of flags carrying the
parameters; for 8 it is the X position in 8-pixel steps and for 15 the Y position in
pixels; for 13 and 14, `n` is the video number; for 16, it is the
font number; for 17, it is the layer-order selector; for 18, it is the
text width selector; for 19 and 21, it is the sprite set number; for 20,
it is the first of four flags carrying the set number and position; for
22 it is a tile number, for 23 a frame count, for 24 an ink and for 25 a
paper colour (26 ignores it).

"Front" is the surface you can see; "back" is the off-screen one you
draw into. A sub-command that is not in the table below is accepted and
does nothing at all, so a game that uses one still runs (a DEBUG build
prints a marker). That covers everything from 28 up.

| s | Behaviour on this target |
|---|---------------------------|
| 0 | Copy the back surface onto the front one, in place. What you drew off-screen becomes visible; the two surfaces keep their identities. If a picture is staged behind a pending reveal (drawn while sub 4's buffer mode was open, below), the copy also applies its palette - but the copy is progressive, not atomic, and does not change surface resolution, so it does not support revealing a staged picture whose resolution differs from the one currently on screen. Use 2 for that case. |
| 1 | Copy the front surface onto the back one, in place - the reverse of 0. |
| 2 | Swap the front and back surfaces, and show the new front immediately. Nothing is copied, so this is the cheap way to present an off-screen frame. If a picture is staged behind a pending reveal, the swap lands the surface, its resolution and its palette together, atomically - this is the clean reveal, and the only supported way (besides re-issuing `DISPLAY`) to reveal a staged picture whose resolution differs from the one currently on screen. |
| 3 | Graphics write to the physical screen - the default. `PICTURE`/`DISPLAY` draw and reveal on the visible surface directly; nothing is staged. Also closes buffer mode opened by sub 4. |
| 4 | Graphics write to the back buffer. `DISPLAY 0` stages the incoming picture's pixels and palette into the hidden surface only - the screen stays exactly as it was until a reveal (sub 0 or 2, above). |
| 5 | Clear the front surface - the visible one - in place. |
| 6 | Clear the back surface. |
| 7 | Clear both Layer 2 surfaces, the front and the back, in one call - the same as 5 followed by 6. `n` is ignored. See [Positioned pictures](#positioned-pictures). |
| 8 | Arm a position override: the next `DISPLAY 0` draws its picture with the X position set to `n * 8` pixels. Takes indirection. See [Positioned pictures](#positioned-pictures). |
| 9 | Set one Layer 2 palette entry from flags. Flag `n` holds the palette index, flags `n+1`, `n+2` and `n+3` hold red, green and blue as 0-255; the Next keeps the top three bits of each channel. Index 255 is the reserved transparent entry and is ignored, and a colour that would make the entry transparent is nudged one green step, exactly as the picture loader does. The entry lands in the palette the display shows, or in the staged palette while a `DISPLAY 0` reveal is pending under sub 4. `n` above 252 is ignored. See [Colour cycling and palette entries](#colour-cycling-and-palette-entries). |
| 10 | Read one Layer 2 palette entry into flags: flag `n` holds the index, flags `n+1`, `n+2` and `n+3` receive red, green and blue as 0, 32, 64 ... 224 - three bits per channel, shifted up. Same bank rule as 9; index 255 is allowed and reads the transparent colour. `n` above 252 is ignored. |
| 11 | Start colour cycling. Flag `n` holds the first palette index, `n+1` the last, `n+2` the frames per step. Every `frames` frames the entries from first to last shift one index down: entry first takes entry first+1's colour, and entry last takes what entry first had. Nothing starts when frames is 0, when last is not above first, or when `n` is above 253; a last index of 255 is treated as 254. Starting while a cycle runs replaces it. See [Colour cycling and palette entries](#colour-cycling-and-palette-entries). |
| 12 | Stop colour cycling. `n` is ignored. The palette stays exactly where the last step left it. |
| 13 | Play video `n` (`NNN.VID`) once. Identical to `SFX n 9` (`PLAYFLI`). See [Video](video.md). |
| 14 | As 13, looped until a key is pressed. Identical to `SFX n 10` (`PLAYFLIL`). |
| 15 | Arm a position override: the next `DISPLAY 0` draws its picture with the Y position set to `n` pixels. Together with 8, an axis you did not set is 0. See [Positioned pictures](#positioned-pictures). |
| 16 | Install font `n`. `n` 0 is the base font - the embedded table, then `FONT.CHR` over it if one exists; 1-9 select `FONT1.CHR` to `FONT9.CHR`. A missing or wrong-size file is a silent no-op - the previously-installed font stays. See [Fonts](fonts.md). |
| 17 | Text layer order. `n` 0 puts the picture on top (Layer 2 above the tilemap - the default, and what every existing game gets); `n` 1 puts the text layer on top. `n` 2 and above is a no-op - the previously-set order stays. See [Text over a picture](#text-over-a-picture) above for the transparent-paper technique this enables. |
| 18 | Text mode width. `n` 0 selects 80x32 single-width text (the default); `n` 1 selects 40x32 double-width text. A same-width call does nothing. Switching resets the layout: the screen clears, all 8 windows reset to full screen at the new width, a pending word-wrap fragment is discarded, and every window's cursor homes - re-issue `WINAT`/`WINSIZE` after switching if your game uses custom windows. Every window keeps its `INK`, `PAPER` and `MODE`, and the cleared screen takes window 0's paper, so a blue screen stays blue (`PAPER 227` in window 0 clears to transparent). `n` 2 and above is a no-op. See [40-column games](#40-column-games) below. |
| 19 | Start animated sprite set `n` (0-254) at the position baked into `NNN.ANI`. A set already running restarts from its first frame. Silently ignored when the file is missing or the set does not fit beside what is already running. See [Animated sprites](sprites.md). |
| 20 | As 19, taking the set number from flag `n`, X from flags `n+1` (low) and `n+2` (high), Y from flag `n+3`. The flags are read once and never reserved. `n` above 252 is ignored. See [Animated sprites](sprites.md). |
| 21 | Stop sprite set `n` and free its space; `n` 255 stops every set. Stopping a set that is not running does nothing. See [Animated sprites](sprites.md). |
| 22 | Parser cursor glyph. `n` 0 is the default block - the cell at the insertion point drawn with the window's ink and paper swapped; 1-255 is the tile drawn after the typed text, the same number a printed character carries (32-127 ASCII, 128-255 the upper charset), taken as is - the window's upper-charset mode does not shift it, so the upper-charset underscore is 223. See [Parser cursor](#parser-cursor) below. |
| 23 | Parser cursor blink. `n` 0 is steady (the default); 1-255 shows the cursor for `n` frames and hides it for `n`, at 50 or 60 frames a second by the machine's timing mode - `GFX 25 23` is a half-second blink at 50 Hz. Every keypress restarts the visible phase. |
| 24 | Parser cursor ink `n`, any colour `INK` takes. Independent of 25: set alone, the paper still follows the window. |
| 25 | Parser cursor paper `n`, any colour `PAPER` takes, including 227 for a see-through cursor over a picture. |
| 26 | Parser cursor colours follow the window again (the default). `n` is ignored. |
| 27 | Cancel an armed position override from 8 or 15 without drawing. `n` is ignored. `RESTART`, `LOAD` and part switches do not cancel an override; this does. |

Sub 17 composes the layer priority only - it never enables or disables
Layer 2, so it cannot bring back a picture surface the game has hidden.

Sub 17's layer order is NOT transient the way buffer mode (below) is. It
is game-owned state, like `INK`, `PAPER` and the window table: the game
boots with the picture on top and the interpreter never changes the order
afterwards. It survives every picture operation, `RESTART`, `LOAD`,
`RAMLOAD` and a move to another part, so a game sets it once and a
restored save comes back in the order the game chose.

Sub 18's text width is game-owned state too, the same way as sub 17's
layer order: the game boots at 80x32 and the interpreter never changes
it on its own. It survives `RESTART`, `LOAD`, `RAMLOAD` and a move to
another part, so a 40-column game stays 40-column across all of those.
Because a same-width call is a no-op, issuing `GFX 1 18` unconditionally
in the init process is safe - it only does anything the first time.
Order a width switch before video playback in the same response if both
happen there: video playback is synchronous and preserves whichever
width is current, but a clip started before the switch renders over the
old width instead of the one the response is moving to.

### Parser cursor

The cursor the player types at is an inverse block by default: the cell
at the insertion point in the window's colours swapped. Subs 22 to 26
change it, and all five are game-owned state like the layer order and
the text width - set them once and they survive `RESTART`, `LOAD`,
`RAMLOAD`, a part switch and a width switch. They are not saved in a
game file; a loaded game keeps whatever the running game last set.

    GFX 95 22        ; an underscore after the text, as other interpreters draw
    GFX 25 23        ; blink, half a second on, half a second off
    GFX 6 24         ; yellow ink
    GFX 0 25         ; on black, whatever the window's colours

What is drawn:

| | After the typed text | On a character (after cursor left) |
|---|---|---|
| Block (`GFX 0 22`) | a space in the cursor colours | the character in the cursor colours |
| Glyph (`GFX n 22`) | the glyph in the cursor colours | the character in the cursor colours |

"Cursor colours" are the window's ink and paper swapped, except that a
glyph after the text uses them unswapped, so `GFX 95 22` alone gives the
underscore-in-text-colour of the PC, HTML and ZX interpreters. Any
component set with 24 or 25 replaces the window-derived one wherever the
cursor draws. A tile cell holds one glyph, so on a character the glyph
is never drawn over it; the character shows in the cursor colours
instead. In an upper-charset window (`MODE 1` or `#g`) the character
under the cursor is shown shifted, as it was typed.

Paper 25 takes 227 too, for a cursor that is transparent over a
picture the same way `PAPER 227` is - but it only floats visibly over
the art when the text layer is on top (`GFX 1 17`, see sub 17 above);
with the default picture-on-top order the picture covers it.

The typed line wraps inside the input window and is capped to what the
window can hold from the prompt, leaving a cell for the cursor: a
one-row window 80 wide with the prompt in column 0 accepts 78
characters, then ignores further keys. A recalled line is cut to the
same length.

`QUIT` and `END` draw the same cursor while they wait for a reply. Each
prints its question, then system message 33 on the same line, and the
reply is typed straight after it with the cursor in the shape, blink
and colours set here. DELETE removes the last character typed; there is
no cursor left, so the cursor is only ever drawn after the text.

Buffer mode (sub 4) is transient: once opened it lasts until sub 3,
`RESTART`, a same-part `LOAD`/`RAMLOAD`, or any game (re)start -
whichever comes first. Revealing a staged picture (sub 0 or 2) clears
only the pending reveal, never the mode itself - a game that opens
buffer mode and reveals a picture is still in buffer mode afterwards,
and the next `DISPLAY` stages again rather than drawing to screen. The
canonical sequence for one scene change is `GFX n 4`, `DISPLAY 0`,
`GFX n 2`, `GFX n 3` - always close with an explicit `GFX n 3`, even
though nothing in the reveal itself does it for you.

While a deferred picture's resolution differs from the one currently
on screen, the only supported buffer operations are `DISPLAY 0`
(re-stage) and `GFX n 2` (the reveal, above); `GFX n 0`, `1` and `5`
all operate on front-surface sizing that is stale for the length of
that deferral.

Video playback (`GFX n 13`/`14`) while buffer mode is active is
unsupported - issue `GFX n 3` first.

Known limitation: buffer-mode scene changes are not guaranteed when
the picture cache is exhausted by an oversized, uncompressed picture
(only reachable after a full eviction pass finds nothing left to
evict - effectively unreachable on 2MB-standard hardware). The
fallback loader runs at `PICTURE` time, and in the recommended fade
sequence `GFX n 4` opens buffer mode only after the `PICTURE` condact
(the ordering that protects against dark-room strands) - so when an
exhaustion fallback fires during that `PICTURE`, buffer mode is not
yet open: the fallback draws and flips immediately, a mid-fade flash,
and clears the staged-picture state. The sequence's following
`DISPLAY 0` is then a no-op, no reveal is pending, and `GFX n 2`
performs a plain surface swap rather than the clean reveal - the
fade-in can land on a mismatched surface or palette until the next
picture change.

## Colour cycling and palette entries

`GFX n 11` rotates a run of Layer 2 palette entries on the frame
interrupt, the classic water and fire effect, and `GFX n 12` stops it.
The three parameters travel in flags, PC/DOS style:

```
LET 100 16      ; first entry
LET 101 31      ; last entry
LET 102 10      ; frames per step
GFX 100 11      ; entries 16-31 shift one index down every 10 frames
...
GFX 0 12        ; stop; the colours stay where they are
```

Each step, entry 16 takes entry 17's colour and so on up the run, and
entry 31 takes what entry 16 had, so a gradient painted across those
indices flows towards lower indices. Only the entries in the run
change; text colours, sprites and everything else are untouched. The
run is read from the picture's own palette as it stands, so a `DISPLAY`
of a new picture is simply cycled on from wherever its palette puts
those indices - stop the cycle first, or start a fresh one, if the new
room does not want it.

**Units.** A frame is one frame interrupt: 1/50 s in 50 Hz timing modes,
1/60 s in 60 Hz ones, the same clock `PAUSE` runs on. PC/DOS's own
interpreter counts milliseconds despite what its documentation says, so
a value ported from a PC game runs twenty times slower here: divide it
by 20.

**What stops it.** `GFX n 12`; a game start, `END` answered with play
again, `EXIT` with a non-zero value, a move to another part; `LOAD` and
`RAMLOAD`, so a restored game never inherits a cycle from the room the
player left - restart it from the room's own logic, which the usual
re-describe after a load runs anyway. `RESTART` does NOT stop it: like
the layer order and running sprite sets, a cycle survives the per-move
re-entry. Video playback suspends it and resumes it on the restored
picture when the clip ends.

**Rules.** Index 255 is the reserved transparent entry and never moves:
a last index of 255 is treated as 254. Do not overlap a cycle with the
fade extern - stop the cycle before `EXTERN 0 40`, restart it after
`EXTERN 0 43` - the two would fight over the same palette registers.
A cycle skips a step, rather than corrupting anything, while the
interpreter is itself programming a palette (a picture load, a text
colour allocation, a sprite start), so a brief hesitation at a
`DISPLAY` is normal.

`GFX n 9` and `GFX n 10` set and read one entry through flags, which is
how a game builds the run it wants to cycle, or reads a colour back:

```
LET 110 40      ; index
LET 111 255     ; red
LET 112 0       ; green
LET 113 0       ; blue
GFX 110 9       ; entry 40 is now red
GFX 110 10      ; flags 111-113 read back 224, 0, 0
```

The Next keeps three bits per channel, so a read never returns the exact
value written: the eight levels are 0, 32, 64 ... 224. Both subs act on
the palette the display shows, except between a `DISPLAY 0` under
buffer mode (`GFX n 4`) and its `GFX n 2` reveal, when they act on the
staged palette so a tweak reaches the screen with the picture.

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
