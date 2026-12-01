# Picture effects

Drawing a picture off-screen and revealing it whole, setting and
cycling palette entries, and fading.

## Drawing off-screen and revealing

Buffer mode (`GFX n 4`) is transient: once opened it lasts until `GFX n 3`,
`RESTART`, a same-part `LOAD`/`RAMLOAD`, or any game (re)start -
whichever comes first. Revealing a buffered picture (`GFX n 0` or `GFX n 2`) clears
only the pending reveal, never the mode itself - a game that opens
buffer mode and reveals a picture is still in buffer mode afterwards,
and the next `DISPLAY` draws off-screen again rather than to the screen. The
usual sequence for one scene change is `GFX n 4`, `DISPLAY 0`,
`GFX n 2`, `GFX n 3` - always close with an explicit `GFX n 3`, even
though nothing in the reveal itself does it for you.

While a buffered picture's size differs from the one currently
on screen, the only supported buffer operations are `DISPLAY 0`
(draw it off-screen again) and `GFX n 2` (the reveal, above); `GFX n 0`,
`GFX n 1` and `GFX n 5` all work to the size of the picture on screen,
which is out of date until the reveal.

Video playback (`GFX n 13`/`14`) while buffer mode is active is
unsupported - issue `GFX n 3` first.

Known limitation: when the picture cache is filled by an oversized,
uncompressed picture - effectively unreachable on a 2MB Next - a
buffered scene change can flash its picture early and reveal it on a
mismatched surface or palette until the next picture change.

## Colour cycling and palette entries

`GFX n 11` rotates a run of Layer 2 palette entries once per
frame, the classic water and fire effect, and `GFX n 12` stops it.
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

**Units.** A frame is one display frame: 1/50 s in 50 Hz timing modes,
1/60 s in 60 Hz ones, the same clock `PAUSE` runs on. PC/DOS's own
interpreter counts milliseconds despite what its documentation says, so
a value ported from a PC game runs twenty times slower here: divide it
by 20.

**What stops it.** `GFX n 12`, and everything
[What survives what](reference/persistence.md#the-table) lists as
stopping it, `LOAD` and `RAMLOAD` included - so a restored game never
inherits a cycle from the room the player left: restart it from the
room's own logic, which the usual re-describe after a load runs anyway.
`RESTART` does not stop it, and a cutscene pauses it and resumes it on
the restored picture.

**Rules.** Index 255 is the reserved transparent entry and never moves:
a last index of 255 is treated as 254. Do not overlap a cycle with the
fade extern - stop the cycle before `EXTERN 0 40`, restart it after
`EXTERN 0 43` - the two would fight over the same palette entries.
A cycle skips a step, rather than corrupting anything, while the
interpreter is itself setting a palette (a picture load, a text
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
value written: the eight levels are 0, 32, 64 ... 224. `GFX n 9` and `GFX n 10` both act on
the palette the display shows, except between a `DISPLAY 0` under
buffer mode (`GFX n 4`) and its `GFX n 2` reveal, when they act on the
buffered picture's palette so a tweak reaches the screen with the picture.

## Fades

The `fade` extern fades the picture to any colour and back, for a scene
change. Its scene-change sequence, buffered so the new picture never
flashes onto the screen, is in
[Ready-made externs](extern-collection.md#fading-a-scene).
