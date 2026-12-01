# What survives what

What happens to each piece of game state at a `RESTART`, a `LOAD` or
`RAMLOAD`, a move to another part, a cutscene, `END` answered with play
again, and a fresh boot. `RESTART` goes back to the start of
process 0 each move, not a reset; `END` answered with play again starts the
game over.

## The table

| State | `RESTART` | Same-part `LOAD`, `RAMLOAD` | Cross-part `LOAD` | Part switch | Video clip | `END`, play again | Fresh boot |
|---|---|---|---|---|---|---|---|
| Flags | Kept | Restored from the save (1) | Restored from the save | Carried, all 256 | Kept | Reset to the game's start values | Start values |
| Objects | Kept | Restored from the save | Restored from the save | Locations carried by number (2) | Kept | Reset to the game's start values | Start values |
| Layer order (`GFX n 17`) | Kept | Kept | Kept | Kept | Kept | Kept | Picture on top |
| Text width (`GFX n 18`) | Kept | Kept | Kept | Kept | Kept | Kept | 80 columns |
| Parser cursor (`GFX n 22`-`26`) | Kept | Kept (not saved) | Kept (not saved) | Kept | Kept | Kept | Default block |
| Position override (`GFX n 8`, `15`) | Kept | Kept | Kept | Kept | Kept | Kept | None |
| Buffer mode (`GFX n 4`) | Closed | Closed | Closed | Closed | Close it first (3) | Closed | Off |
| Colour cycle (`GFX n 11`) | Kept | Stopped | Stopped | Stopped | Paused, then resumed | Stopped | None |
| Sprite sets | Kept | Stopped | Stopped | Stopped | Stopped (4) | Stopped | None |
| Music | Kept playing | Kept playing | Kept playing | Kept playing | Paused, then resumed | Kept playing | The theme, if the game has one |
| Samples, channel reservations, volume and pan | Kept | Kept | Kept (8) | Kept (8) | See (5) | Kept | None; full volume, centre |
| Font | Kept | Kept | Base font looked for again (6) | Base font looked for again (6) | Kept | Kept | `FONT.CHR`, or built-in |
| Pointer shape | Kept | Kept | Base shape looked for again (6) | Base shape looked for again (6) | Kept | Kept | `POINTER.SPR`, or the arrow |
| Extern bank memory and arming | Kept | Kept, not restored (7) | Kept, not restored | Kept | Kept | Kept | Loaded fresh, nothing armed |
| Extern state area | Kept | Restored from the save | Restored from the save | Kept | Kept | Kept | Zeroed |

Notes:

1. `RAMLOAD n` restores flags 0 to n within one part; a `RAMLOAD` whose
   snapshot was taken in another part restores every flag. See
   [Multi-part games](../multi-part-games.md#save-load-and-ramsave-across-parts).
2. Object locations carry by index for as many objects as both parts
   define; weights, attributes and texts come from the new part. See
   [Multi-part games](../multi-part-games.md#what-carries-across-a-switch-what-does-not).
3. Video playback while buffer mode is open is not supported: issue
   `GFX n 3` before `GFX n 13` or `14`.
4. Sprites are off for the whole of a clip, and no set is running when
   it ends; start the ones you want again. `PICTURE` and `DISPLAY` also
   stop every set.
5. A clip stops sampled sound for its duration. A loop that was already
   playing when the clip started comes back on its own channel, with its
   reservation, when the clip ends; a one-shot does not, and an effect
   triggered in the same turn as the clip is discarded. See
   [Audio](../audio.md#two-sample-channels).
6. A part switch, and a `LOAD` that moves to another part, looks for
   `FONT.CHR` and `POINTER.SPR` (in the part's folder, then the game's)
   without first restoring the built-in font or arrow. With neither file,
   whatever was installed stays. Only `GFX 0 16` and `MOUSE 0 5` always
   reach a known font and shape.
7. `LOAD` leaves an extern's own memory exactly as it was, so a value
   kept there no longer agrees with the restored flags. Keep anything
   that must agree in a flag or in the extern state area. See
   [Externs](../externs.md#save-and-load).
8. A sample that is playing when the part changes plays on. The next
   `SFX` of a sample number loads it for the new part (`PART<n>\` first,
   then `DATA\`), even if that number was playing a moment before. See
   [Multi-part games](../multi-part-games.md#shadowed-assets).

Other things that end state:

- A cutscene saves the visible picture and its palette and restores
  both when it ends; the hidden screen is not kept.
- `GFX n 12` stops a colour cycle, and so does `EXIT` with a non-zero
  value.
- `SFX n 5` stops every effect, releases both reservations and resets
  volume and pan; leaving the game for real (declining play again,
  `EXIT 0`, a fatal error) silences everything.
- Any `DISPLAY` of a number other than 0, and `GFX n 27`, cancel a
  position override.
