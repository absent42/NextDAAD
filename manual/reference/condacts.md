# Condacts on the Next

Every value of the four condacts whose second parameter selects what
they do here: `GFX`, `SFX`, `MOUSE` and `EXTERN`. Each row says what the
value does; the page it links to explains how to use it.

[DAAD Ready's manual](https://www.ngpaws.com/daadready/doc_en.html)
lists, in its Appendix D, symbolic names for the sub-command argument
of `SFX` and `MOUSE` (`PLAYSFX`, `SHOWMS`, and so on). The bundled ndrc
compiler predefines every one of them, and a DSF written with the
symbolic form compiles byte-identical to the same DSF written with the
raw number - use whichever reads better. `GFX` has no symbolic names, so
write the number. **Typo warning:** the DAAD Ready manual's own
Appendix D table names `SFX` value 10 `FPLAYFLIL`. That is a
documentation typo - `FPLAYFLIL` does not compile. The compiler defines
`PLAYFLI` (9) and `PLAYFLIL` (10).

## GFX

`GFX n s` takes the sub-command in its **second** parameter, `s`; each
row says what the first parameter, `n`, means for it. "Front" is the
screen you can see; "back" is the hidden one you draw into.

| s | What it does | See |
|---|---|---|
| 0 | Copy the back screen onto the front one, in place. What you drew off-screen becomes visible. If a picture is buffered behind a pending reveal (drawn while `GFX n 4` buffer mode was open), the copy also applies its palette - but the copy happens gradually rather than all at once, and does not change the picture size, so it does not support revealing a buffered picture whose size differs from the one currently on screen. Use `GFX n 2` for that case. `n` is ignored. | [Drawing off-screen and revealing](../picture-effects.md#drawing-off-screen-and-revealing) |
| 1 | Copy the front screen onto the back one, in place - the reverse of 0. `n` is ignored. | |
| 2 | Swap the front and back screens, and show the new front immediately. Nothing is copied, so this is the cheap way to show an off-screen picture. If a picture is buffered behind a pending reveal, the swap shows the picture, its size and its palette together, all at once - this is the clean reveal, and the only supported way (besides re-issuing `DISPLAY`) to reveal a buffered picture whose size differs from the one currently on screen. `n` is ignored. | [Drawing off-screen and revealing](../picture-effects.md#drawing-off-screen-and-revealing) |
| 3 | Pictures draw straight to the screen - the default. `PICTURE`/`DISPLAY` draw and reveal on the visible screen directly; nothing is buffered. Also closes buffer mode opened by `GFX n 4`. `n` is ignored. | |
| 4 | Pictures draw off-screen. `DISPLAY 0` draws the picture and its palette onto the hidden screen only - the screen stays exactly as it was until a reveal (`GFX n 0` or `GFX n 2`). `n` is ignored. | [Drawing off-screen and revealing](../picture-effects.md#drawing-off-screen-and-revealing) |
| 5 | Clear the front screen - the visible one - in place. `n` is ignored. | |
| 6 | Clear the back screen. `n` is ignored. | |
| 7 | Clear both Layer 2 screens, the front and the back, in one call - the same as 5 followed by 6. `n` is ignored. | [Positioned pictures](../pictures.md#positioned-pictures) |
| 8 | Set a position override: the next `DISPLAY 0` draws its picture with the X position set to `n * 8` pixels. Takes indirection. | [Positioned pictures](../pictures.md#drawing-at-a-different-place) |
| 9 | Set one Layer 2 palette entry from flags. Flag `n` holds the palette index, flags `n+1`, `n+2` and `n+3` hold red, green and blue as 0-255; the Next keeps the top three bits of each channel. Index 255 is the reserved transparent entry and is ignored, and a colour that would make the entry transparent is nudged one green step, exactly as happens when a picture loads. The entry lands in the palette the display shows, or in the buffered picture's palette while a `DISPLAY 0` reveal is pending under `GFX n 4`. `n` above 252 is ignored. | [Colour cycling and palette entries](../picture-effects.md#colour-cycling-and-palette-entries) |
| 10 | Read one Layer 2 palette entry into flags: flag `n` holds the index, flags `n+1`, `n+2` and `n+3` receive red, green and blue as 0, 32, 64 ... 224 - three bits per channel, shifted up. Same palette rule as 9; index 255 is allowed and reads the transparent colour. `n` above 252 is ignored. | [Colour cycling and palette entries](../picture-effects.md#colour-cycling-and-palette-entries) |
| 11 | Start colour cycling. Flag `n` holds the first palette index, `n+1` the last, `n+2` the frames per step. Every `frames` frames the entries from first to last shift one index down: entry first takes entry first+1's colour, and entry last takes what entry first had. Nothing starts when frames is 0, when last is not above first, or when `n` is above 253; a last index of 255 is treated as 254. Starting while a cycle runs replaces it. | [Colour cycling and palette entries](../picture-effects.md#colour-cycling-and-palette-entries) |
| 12 | Stop colour cycling. `n` is ignored. The palette stays exactly where the last step left it. | |
| 13 | Play video `n` (`NNN.VID`) once. Identical to `SFX n 9` (`PLAYFLI`). | [Video](../video.md) |
| 14 | As 13, looped until a key is pressed. Identical to `SFX n 10` (`PLAYFLIL`). | [Video](../video.md) |
| 15 | Set a position override: the next `DISPLAY 0` draws its picture with the Y position set to `n` pixels. Together with 8, an axis you did not set is 0. | [Positioned pictures](../pictures.md#drawing-at-a-different-place) |
| 16 | Install font `n`. `n` 0 is the base font - the built-in font, then `FONT.CHR` over it if one exists; 1-9 select `FONT1.CHR` to `FONT9.CHR`. A missing or wrong-size file does nothing - the previously-installed font stays. | [Fonts](../fonts.md#numbered-fonts-and-switching-at-runtime) |
| 17 | Text layer order. `n` 0 puts the picture on top (Layer 2 above the text layer - the default); `n` 1 puts the text layer on top. `n` 2 and above does nothing - the previously-set order stays. | [Text over a picture](../screen-and-text.md#text-over-a-picture) |
| 18 | Text mode width. `n` 0 selects 80x32 single-width text (the default); `n` 1 selects 40x32 double-width text. A same-width call does nothing. Switching resets the layout: the screen clears, all 8 windows reset to full screen at the new width, a part-printed word waiting to wrap is discarded, and every window's print position returns to its top-left corner - re-issue `WINAT`/`WINSIZE` after switching if your game uses custom windows. Every window keeps its `INK`, `PAPER` and `MODE`, and the cleared screen takes window 0's paper, so a blue screen stays blue (`PAPER 227` in window 0 clears to transparent). `n` 2 and above does nothing. | [40-column games](../screen-and-text.md#40-column-games) |
| 19 | Start animated sprite set `n` (0-254) at the position baked into `NNN.ANI`. A set already running restarts from its first frame. Silently ignored when the file is missing or the set does not fit beside what is already running. | [Animated sprites](../sprites.md) |
| 20 | As 19, taking the set number from flag `n`, X from flags `n+1` (low) and `n+2` (high), Y from flag `n+3`. The flags are read once and never reserved. `n` above 252 is ignored. | [Animated sprites](../sprites.md) |
| 21 | Stop sprite set `n` and free its space; `n` 255 stops every set. Stopping a set that is not running does nothing. | [Animated sprites](../sprites.md) |
| 22 | Parser cursor glyph. `n` 0 is the default block - the cell at the insertion point drawn with the window's ink and paper swapped; 1-255 is the character drawn after the typed text, the same number a printed character carries (32-127 ASCII, 128-255 the upper charset), taken as is - the window's upper-charset mode does not shift it, so the upper-charset underscore is 223. | [Parser cursor](../screen-and-text.md#parser-cursor) |
| 23 | Parser cursor blink. `n` 0 is steady (the default); 1-255 shows the cursor for `n` frames and hides it for `n`, at 50 or 60 frames a second by the machine's timing mode - `GFX 25 23` is a half-second blink at 50 Hz. Every keypress restarts the visible phase. | [Parser cursor](../screen-and-text.md#parser-cursor) |
| 24 | Parser cursor ink `n`, any colour `INK` takes. Independent of 25: set alone, the paper still follows the window. | [Parser cursor](../screen-and-text.md#parser-cursor) |
| 25 | Parser cursor paper `n`, any colour `PAPER` takes, including 227 for a see-through cursor over a picture. | [Parser cursor](../screen-and-text.md#parser-cursor) |
| 26 | Parser cursor colours follow the window again (the default). `n` is ignored. | [Parser cursor](../screen-and-text.md#parser-cursor) |
| 27 | Cancel a pending position override set by `GFX n 8` or `GFX n 15` without drawing. `n` is ignored. `RESTART`, `LOAD` and part switches do not cancel an override; this does. | [Positioned pictures](../pictures.md#drawing-at-a-different-place) |

A sub-command not in the table - everything from 28 up - is accepted
and does nothing at all, so a game that uses one still runs (a DEBUG
build prints a marker).

## SFX

`SFX n s`: `n` is the sample, song or video number, `s` the
sub-command.

| s | Symbol | What it does | See |
|---|---|---|---|
| 1 | `PLAYSFX` | Play `NNN.WAV` once. If no matching WAV exists, the same number plays as an AY sound effect from the effects bank instead. Numbers 1-254 may resolve to a WAV or fall back to an AY effect; 255 is reserved and always plays from the AY effects bank. | [Digital samples](../audio.md#digital-samples) |
| 2 | `PLAYSFXL` | As 1, looped. | |
| 3 | `PLAYSFXF` | Same as `PLAYSFX` (1) - the DOS-only sample-rate setting is not supported by this kit's compiler, so the WAV's own header rate plays. | |
| 4 | `PLAYSFXFL` | Same as `PLAYSFXL` (2), for the same reason. | |
| 5 | `STOPSFX` | Stop whichever effect kind is currently active (sample and AY), and release both channel reservations. Also resets both channels' volume and pan to full volume and centre. | [Two sample channels](../audio.md#two-sample-channels) |
| 6 | `PLAYDRO` | Play music once - a streamed song (`NNN.AYS`, or `GAME.AYS` for `n` 255) is tried first, an AKY song plays if none exists. On DOS these condacts played OPL music; on this target they play the game's music. | [Music](../audio.md#music) |
| 7 | `PLAYDROL` | As 6, looped. | [Music](../audio.md#music) |
| 8 | `STOPDRO` | Stop music of both kinds (AYS stream and AKY song). | [Music](../audio.md#music) |
| 9 | `PLAYFLI` | Play video `NNN.VID` once - identical to `GFX n 13`. | [Video](../video.md) |
| 10 | `PLAYFLIL` | As 9, looped until a key is pressed - identical to `GFX n 14`. | [Video](../video.md) |
| 11 | - | Play `NNN.WAV` once, reserved to sample channel 1. | [Two sample channels](../audio.md#two-sample-channels) |
| 12 | - | As 11, looped. | [Two sample channels](../audio.md#two-sample-channels) |
| 13 | - | Play `NNN.WAV` once, reserved to sample channel 2. | [Two sample channels](../audio.md#two-sample-channels) |
| 14 | - | As 13, looped. | [Two sample channels](../audio.md#two-sample-channels) |
| 15 | - | Stop sample channel 1 and release its reservation. | [Two sample channels](../audio.md#two-sample-channels) |
| 16 | - | Stop sample channel 2 and release its reservation. | [Two sample channels](../audio.md#two-sample-channels) |
| 17 | - | Channel 1 volume, `n` 0 (silent) to 255 (full, the default). | [Volume and pan](../audio.md#volume-and-pan) |
| 18 | - | Channel 2 volume, as 17. | [Volume and pan](../audio.md#volume-and-pan) |
| 19 | - | Channel 1 pan, `n` 0 (left) to 255 (right), 128 centre (the default). | [Volume and pan](../audio.md#volume-and-pan) |
| 20 | - | Channel 2 pan, as 19. | [Volume and pan](../audio.md#volume-and-pan) |

11 to 20 are NextDAAD extensions: they are not in DAAD Ready's Appendix
D, and the compiler predefines no names for them, so write the number.
Any other sub-command - 0, or 21 and up - does nothing (a DEBUG build
prints a marker).

## MOUSE

`MOUSE n s`: `n` is a flag number, a shape number or an offset, as each
row says. The pointer moves only while the game reads the mouse: each
`MOUSE n 3` or `MOUSE n 4` reads the mouse and moves the pointer to
match, so a game showing a pointer reads the mouse in a loop.

| s | Symbol | What it does | See |
|---|---|---|---|
| 0 | `RESETMS` | Re-centre the pointer at (160,128), zero the buttons, clear the hotspot offset, and ignore any mouse movement made before the reset. | |
| 1 | `SHOWMS` | Show the hardware sprite pointer. It moves only when the game reads the mouse with 3 or 4. | |
| 2 | `HIDEMS` | Hide the hardware sprite pointer. | |
| 3 | `GETMS` | Read the mouse, move the pointer, and write four flags starting at `n`: `flags[n]` = buttons (idle 0, left 1, right 2, middle 4, chords additive - as jDAAD reports them, not the raw Kempston mouse value), `flags[n+1]` = column 0-79 (X/8), `flags[n+2]` = row 0-31 (Y/8), `flags[n+3]` = column 0-53 (X/6). In 40-column text mode (`GFX 1 18`) `flags[n+1]` clamps to 0-39 instead, so it always spans the full text grid at whichever width is current. | |
| 4 | `GETFINEMS` | Read the mouse, move the pointer, and write the fine position into **three** flags: `flags[n]` = buttons (same convention as 3), `flags[n+1]` = X/2 (0-159), `flags[n+2]` = Y undivided (0-255). This is the DRC manual's VGA case, which is what the 320x256 area the pointer moves over is; `flags[n+3]` is NOT written. | |
| 5 | `POINTERMS` | Install pointer shape `n` into hardware sprite 0. `n` 0 always reaches a known shape - the built-in arrow, then `POINTER.SPR` over it if one exists; `n` 1-9 select `POINTER1.SPR` to `POINTER9.SPR`, and a missing or wrong-size file for that number does nothing - the previously-installed shape stays. Every call reloads the shape regardless, so the documented `POINTERMS` then `SHOWMS` idiom always leaves sprite 0 holding your pointer, whatever else used it meanwhile. | [Custom mouse pointer](../mouse.md#custom-mouse-pointer) |
| 6 | `DELTAXMS` | Set the pointer's hotspot X offset within its bitmap - **not** a movement delta, despite the symbol name. The reported coordinates do not change; the bitmap shifts so the hotspot pixel lands on the reported position. Near the top or left edge of the screen the bitmap stops at the edge rather than wrapping to the far side. | [The format](../mouse.md#the-format) |
| 7 | `DELTAYMS` | As 6, for the hotspot Y offset. | [The format](../mouse.md#the-format) |

A sub-command above 7 does nothing (a DEBUG build prints a marker).

## EXTERN

`EXTERN n v`: `n` is a parameter passed on, `v` selects what runs.

| v | What it does | See |
|---|---|---|
| 3 | `XMESSAGE`: print external text from `0.XMB`, exactly like a database message. Its encoding is three bytes; never write `EXTERN n 3` by hand for anything else. | [XMESSAGE / XMES](limits.md#xmessage-xmes) |
| 4 | `XPART`: switch the running game to part `n`. | [Multi-part games](../multi-part-games.md#switching-parts) |
| 7 | `XUNDONE`: clear the DONE status the current action set. | |
| 6, 8-14 | Reserved in a DEBUG build for the interpreter's own test routines; in a Release build they reach `GAME.XBN` like any other value. | [The EXTERN contract](../externs.md#the-extern-contract) |
| any other | Calls your `GAME.XBN` with `v` as its function code; with no `GAME.XBN` loaded, nothing happens and play continues. An extern can make the entry fail, like a failed condition. | [The EXTERN contract](../externs.md#the-extern-contract) |
