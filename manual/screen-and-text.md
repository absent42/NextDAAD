# Screen and text

The Next shows text and pictures on two separate layers: text on the
tilemap, pictures on Next Layer 2. This page covers how they combine, the text
width, colours and the parser cursor.

## The two layers

Text is drawn on its own layer with its own fixed palette. A picture's
palette only ever reaches Layer 2, so no artwork can recolour your
prose.

By default the picture layer is drawn in front of the text layer, 
so if you set DAAD window 1 to fullscreen and display a location picture 
it will cover the text or part of the text. DAAD text window heights are 
measured in rows, each row equates to 8 pixels, so if your location pictures 
are 128 pixels in height your text window should should start at row 16 to 
display both the picture and text without either one overlaying the other.

## Text over a picture

`GFX 1 17` puts the text layer on top of the picture; `GFX 0 17`
restores the default, picture on top. With the text layer on top,
`PAPER 227` lets the picture show through wherever it is used, so a
full-frame picture needs no hole cut into it and the same artwork works
under any text layout - no per-window arithmetic against the picture,
unlike the hole-cutting route in [Pictures](pictures.md#transparency). Both routes remain valid: holes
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
  picture only when the text layer is on top (`GFX 1 17`, see [Layer order and text width](#layer-order-and-text-width)) -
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

**Legibility over artwork is yours to solve.** With `GFX 1 17`, ink sits over whatever
the picture happens to be doing at that spot, and that varies per
picture. Three approaches work and none needs anything from the
interpreter: keep a strip of solid paper where text must always be
readable, keep the artwork dark where text lands, or choose an ink that
survives everything the art can put behind it.

## The classic bordered screen

256-wide art gives you the traditional Spectrum look - a picture sitting
in the paper area with a coloured surround around it. To lay your text
out to match, keep your windows inside the paper area of the 80x32 text
grid, which spans rows 4 to 27 and columns 8 to 71. `WINAT 4 8` with
`WINSIZE 24 64` is the whole classic screen.

`BORDER n` sets the surround, taking the same 0-255 range as `INK` and
`PAPER` - see [Colours](#colours) for
what the numbers mean. What it colours here is everything outside the
artwork and the text.
There is no classic border on this target - the text layer covers the
whole display, edge to edge, and the classic Spectrum screen is switched off
underneath it - so the interpreter colours the area the picture and the
text do not reach instead. The result on screen is the one you expect.

320-wide art covers the border area as well, so in a 320-wide game
`BORDER` shows only through transparent pixels and where no picture has
drawn (below a short picture, or around positioned pictures on a
cleared screen).

## Layer order and text width

`GFX n 17` sets the layer order only - it never shows or hides
Layer 2, so it cannot bring back a picture the game has hidden.

The layer order and the text width are game-owned state, like `INK`,
`PAPER` and your window settings: the game boots with the picture on top
at 80x32, the interpreter never changes either afterwards, and both
survive every picture operation, `RESTART`, `LOAD`, `RAMLOAD` and a move to another part - see
[What survives what](reference/persistence.md#the-table).
Because a call that keeps the current width does nothing, issuing `GFX 1 18` unconditionally
in the init process is safe - it only does anything the first time.
Order a width switch before video playback in the same response if both
happen there: video playback is synchronous and preserves whichever
width is current, but a clip started before the switch renders over the
old width instead of the one the response is moving to.

## 40-column games

`GFX 1 18` switches the tilemap from 80x32 single-width text to 40x32
double-width text - fewer, wider columns, for a game that wants larger
glyphs at the cost of characters per line. `GFX 0 18` returns to 80x32.
See [Condacts on the Next](reference/condacts.md#gfx) for the full switch behaviour (layout
reset, style kept, game-owned, same width does nothing).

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
- **Layer 2 hole-cutting moves with the width.** The hole-cutting route
  in [Pictures](pictures.md#transparency) gives `left = column x 4, width = width x 4` against a 320-wide
  picture, because one 80-column text cell is 4 picture pixels wide. A
  40-column cell is double that: 8 picture pixels wide in the same
  320-wide picture modes, so a hole for a 40-column window uses `column
  x 8, width x 8` instead - halve the 80-column multiplier's assumption
  and the hole comes out half the intended width. At 40-column width the
  Transparency section's 256-wide example spans text columns 4 to 35, at
  8 Layer 2 pixels per text column.
- **Floating pictures anchor to the wider cells too.** A floating
  [positioned picture](pictures.md#positioned-pictures) lands at its window's
  corner counted in window cells, 8 Layer 2 pixels wide in 40-column
  mode (4 in 80-column mode), so the same `WINAT` puts it twice as far
  from the screen's left edge.

**Flag 29 and flag 62 are unaffected by the width** - a game knows its
own width because it chose it with `GFX n 18`. See
[Flags](reference/flags.md#flags-29-and-62-describe-this-machine).

## Colours

`INK n`, `PAPER n` and `BORDER n` take any value from 0 to 255, and the
compiler checks all three against that full range.

### Colour chart

![The 256-colour ZX Spectrum Next palette, indices 0-255](reference/palette.png)

Row 0 is the classic block, 0-15. Every row after it is the extended
range, 16-255, left to right in numeric order - read a cell's number
straight into `INK`, `PAPER` or `BORDER`.

**0 to 15 are the classic Spectrum colours**, unchanged: 0 to 7 are the
eight classic Spectrum colours in the usual `INK`/`PAPER` order, and 8 to 15 are the
same eight again, bright.

**16 to 255 are the standard Next colour of that same number** - the
`RRRGGGBB` byte convention already used for [location
art](pictures.md) and Gfx2Next: bits 7-5 are red, bits 4-2 are green,
and bits 1-0 are blue. It is one mental model for pictures and text
alike - whatever a number means to Gfx2Next, it means the same thing
here.

There is no palette file to supply, and none is needed. Text uses the
fixed standard Next palette, and every one of its 256 colours is
already addressable by its own number - there is nothing to load,
generate or ship alongside your database. Location pictures are
separate: each carries its own palette on the picture layer (see
[Pictures](pictures.md)), so a number in a picture's palette and the
same number in `INK` are not the same colour.

### Working out a colour from its number

For any `n` from 16 to 255:

```
red   = (n >> 5) & 7      -- 0-7
green = (n >> 2) & 7      -- 0-7
blue  =  n       & 3      -- 0-3
```

or build a number from the three components the other way round:

```
n = red*32 + green*4 + blue
```

A few worked examples: 224 is full red (`7,0,0`), 28 is full green
(`0,7,0`), and 255 is white (`7,7,3`, the maximum of everything). 3
works out to pure blue by the same arithmetic, but 3 is inside 0 to 15,
so it reads as the classic colour it already was rather than as blue -
every value below 16 keeps its classic meaning regardless of what the
`RRRGGGBB` arithmetic would say about that same number; only 16 and above
are decoded this way.

Because blue only has two bits, the same thing is true of every pure
blue: with red and green both 0, the value never climbs past 3, so a
saturated blue with no red or green in it is always a classic colour
(1, or 9 for bright), never one from the extended range. Add a touch of
red or green and the value moves above 15, with a matching shift in the
resulting hue.

If you would rather see the numbers than compute them, the
[colour chart](#colour-chart) above is exactly this palette, indexed.
Any paint or sprite tool that lets you pick from the Next's standard
RGB332 palette - the same one described under [Custom mouse
pointer](mouse.md#custom-mouse-pointer) - previews colour `n` at index
`n` too, since it is the identical 256-colour palette `INK`,
`PAPER` and `BORDER` draw from.

One value is reserved: `PAPER 227` makes the paper transparent rather
than magenta, because 227 is `#FF00FF`, the transparent colour
throughout NextDAAD; `INK 227` likewise makes the glyph shapes
transparent; `BORDER 227` is unaffected and renders magenta; and any
other colour that would land on the transparent value is shifted one
step up the green scale, which is why colour 11 renders as a very
slightly different magenta.

## Parser cursor

The cursor the player types at is an inverse block by default: the cell
at the insertion point in the window's colours swapped. `GFX n 22` to `GFX n 26`
change it, and all five are game-owned state like the layer order: set
them once and they survive a width switch and everything in
[What survives what](reference/persistence.md#the-table). They are not
saved in a game file; a loaded game keeps whatever the running game
last set.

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
colour set with `GFX n 24` or `GFX n 25` replaces the window-derived one wherever the
cursor draws. A text cell holds one glyph, so on a character the glyph
is never drawn over it; the character shows in the cursor colours
instead. In an upper-charset window (`MODE 1` or `#g`) the character
under the cursor is shown shifted, as it was typed.

`GFX n 25` takes 227 too, for a cursor that is transparent over a
picture the same way `PAPER 227` is - but it only floats visibly over
the art when the text layer is on top (`GFX 1 17`, see
[Layer order and text width](#layer-order-and-text-width));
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
