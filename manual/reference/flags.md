# Flags

Who owns each of the 256 flags, and what the interpreter writes into
the ones it sets itself. The meaning of each DAAD system flag is in the
[DAAD Ready manual](https://www.ngpaws.com/daadready/doc_en.html); this
page covers what is particular to the Next.

## Flag map

| Flags | Owner | What it holds |
|---|---|---|
| 0-63 | System | DAAD's system flags: location, carried count, the parsed sentence, the referenced object and the rest. Reading one is fine; writing one changes how the game behaves. |
| 1 | System | Objects carried; `COPYOO` adjusts it (see [Porting](../porting.md#copyoo-adjusts-flag-1)). |
| 25-27, 39-40 | Interpreter | The second object of a sentence: number, container, location and attribute pair. Not free - see [below](#flags-25-27-and-39-40-the-second-object). |
| 28 | System | The only flag of the default attribute bank the interpreter leaves free; DAAD Ready's TEST.DSF and the kit's STARTER.DSF both use it, so check before you do. |
| 29 | Interpreter | Graphics capability: 129 - see [below](#flags-29-and-62-describe-this-machine). |
| 37, 52 | System | Carry limits, set by `ABILITY`. |
| 38 | System | The player's location. |
| 48 | System | The input timeout, in seconds; flag 49 bit 7 reports that it fired. |
| 50 | Interpreter | The location a `DOALL` is searching - see [below](#flag-50-the-doall-location). |
| 51, 54-59 | System | The referenced object, and its location, weight, container, wearable state and attributes. |
| 53 | Interpreter and you | Under DAAD version 3, bit 1 moves the attribute bank from flag 59 to flag 91, and the interpreter writes bits 0, 4 and 5 - see [DAAD V3](../daad-v3.md#flag-53-bit-1-and-the-alternative-attribute-bank). In a Spanish game, bit 2 keeps verbs 240 and above from taking an enclitic pronoun, in either version - see [Enclitic pronouns](../porting.md#enclitic-pronouns). |
| 62 | Interpreter | Screen mode: 144 - see [below](#flags-29-and-62-describe-this-machine). |
| 64-223, 252-255 | You | Free for your game, less any flag an extern you ship claims. |
| 224-251 | Extern collection | The collection's reserved band: a game using any module from it treats the whole band as spoken for. Clock 224-228 and 244, timer 229-237, realtime 238-239, fade 240-241, hints 242-243, toolkit 248-251 - see [Externs](../extern-collection.md#the-modules). |

## Flags this interpreter sets

### Flags 25-27 and 39-40: the second object

The DAAD manual lists these flags as unused, and classic games have
treated them as scratch. NextDAAD uses all five for V3 second-object
state: flag 25 the second object's number, 26 its container, 27 its
location, and 39-40 its attribute pair. A game that writes them is
writing parser state, and a game that stores its own data there will
see it overwritten whenever a sentence references a second object.

Keep your own data in flags 64-255 (minus any an extern you ship
claims). If you are bit-packing booleans with `SETAT` under the
default attribute bank, flag 28 is the only flag in that bank the
interpreter leaves free - and both DAAD Ready's TEST.DSF convention
and the kit's own STARTER.DSF already claim it, so check before
building on it.

### Flag 50: the DOALL location

As on the original ZX interpreter, flag 50 holds the location a `DOALL`
is searching, with 255 already turned into the player's location. It
is set even when the `DOALL` finds nothing and keeps its value after
the loop ends. The loop reads its location back from flag 50 on every
pass, so writing flag 50 inside the loop moves the rest of the loop to
that location.

The object on the current pass is the referenced object: flag 51, with
its location, weight, container and wearable state and attributes in
flags 54-59, as after `GET` or `WHATO`. Read the object from flag 51,
which the original ZX interpreter and jDAAD also set on every pass.

Flag 50 is shared by every process. After `PROCESS n`, where process n ran a
`DOALL` of its own, flag 50 holds that `DOALL`'s location. Do not carry
a value in flag 50 across a `PROCESS` call.

### Flags 29 and 62: describe this machine

- **Flag 29**, the graphics capability byte, reads **129**: bit 7
  because Layer 2 location graphics exist, bit 0 because the `MOUSE`
  condact is implemented. `HASAT GMODE` is therefore true here, so a
  period game that gates its picture drawing on `HASAT GMODE` does draw
  its pictures. Bit 0 is set whether or not a mouse is plugged in.
- **Flag 62**, the screen mode byte, reads **144**: bit 7 for "palette
  switching is available", bit 4 for "a native machine mode, not one of
  the original ST or PC values", and the low four bits naming the mode -
  0 here, for Layer 2 at 256x192 in 256 colours. Test the bit you care
  about rather than comparing the whole byte against a number; every
  machine puts a different value in it.

Both are written once when the game starts and are not rewritten if the
game switches Layer 2 mode later. Neither changes with the text width:
the 1991 DAAD manual's inference that flag 29 under 128 means an
80-column text-only machine is a period-hardware correlation this
interpreter does not honour, because graphics remain available at
either width. A game knows its own width because it chose it with
`GFX n 18`, not by reading these flags.

A save file made before these flags were published carries the old
values, so an old save restores flag 29 as 0 and takes the no-graphics
branch of `HASAT GMODE` until something rewrites it. Start a fresh game
to pick up the current values.
