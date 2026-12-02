# Multi-part games

A game can ship as several separate DDBs - "parts" - that switch between
each other at runtime with `EXTERN n 4` (MALUVA's `XPART n`). The two
usual reasons are a game too large for one DDB's
[64K budgets](reference/limits.md), and a natural chapter or
episode structure.

This is entirely optional. A single-part game, which is what the kit
builds by default, never touches any of the machinery below.

## Laying the parts out

- **Part 1 is your main `.DSF`** in your game folder, built exactly as
  it always was and written as `GAME.DDB` in the game's `DATA\` folder.
  Nothing about a single-part build changes.
- **Parts 2 to 9** - the supported range - each get a `PART<n>\` folder
  inside your game folder, holding exactly one `.DSF` plus that part's
  own already-converted art and audio, if any.
- `BUILD.BAT` compiles each `PART<n>\` DSF the same way as the main game
  and writes the result as `RELEASE\<GAME>\DATA\GAME<n>.DDB` and
  `RELEASE\<GAME>\DATA\PART<n>\0.XMB` if that part uses XMESSAGE or
  XMES. It then copies every other file from `PART<n>\` into
  `RELEASE\<GAME>\DATA\PART<n>\` untouched.
- On the SD card that becomes `GAME.DDB`, `GAME2.DDB`, `GAME3.DDB` and
  so on in `<GAME>\DATA\`, alongside `PART2\`, `PART3\` folders holding
  each part's own shadowed assets.

**Part folders take converted files, not sources.** Put ready-to-use
`.NX2`, `.NXI`, `.NX3`, `.AKY`, `.AYS`, `.WAV`, `.VID`, `GAME.SFB`, `FONT.CHR`
to `FONT9.CHR` and `POINTER.SPR` to `POINTER9.SPR` files in a `PART<n>\`
folder - not `.png` or `.aks` sources. Only the game folder's own
`IMAGES\` and `AUDIO\` are converted.

A part switch opens its target by the exact name `GAMEn.DDB`, so a stray
file beside it - a `GAMEn.DSF` source left next to the compiled DDB, say
- is ignored and harmless.

## Switching parts

- `EXTERN n 4` (`XPART n` under MALUVA) switches the running game to
  part `n`, 1 to 9. It loads `GAMEn.DDB` (`GAME.DDB` for part 1) from
  the game's `DATA\` folder.
- **If that file is not there, the switch silently does nothing.** The game
  keeps running in the current part, unaffected. A game that ships an
  `EXTERN n 4` trigger must also ship that part's DDB, or the trigger
  quietly does nothing.
- **A part over 64K is fine.** A part switch is never refused for lack of
  memory: a DDB larger than 64K takes 16K of extra memory for each
  16K, or part of 16K, above 64K, and the interpreter finds them whatever
  the current part holds. Parts may be any size within the DDB limit.
- A successful switch is a **fresh entry** into the new part, not a
  resume. It starts at the new part's own `PRO 0`, never at wherever the
  `EXTERN` was called from.

## Shadowed assets

For a part of 2 or above, these asset kinds are looked for in
`PART<n>\<name>` **first**, and fall back to `DATA\` itself if they are
not there:

- location art (every picture file type is looked for in `PART<n>\`
  first, then in `DATA\` if none is found) - see
  [Pictures](pictures.md)
- `NNN.WAV` samples, and numbered `NNN.AYS` / `NNN.AKY` songs, and
  `GAME.SFB` - see [Audio](audio.md)
- `NNN.VID` videos - see [Video](video.md)
- `0.XMB` external message text
- `FONT.CHR`, and numbered `FONT1.CHR` to `FONT9.CHR` - see [Fonts](fonts.md)
- `POINTER.SPR`, and numbered `POINTER1.SPR` to `POINTER9.SPR` - see
  [Mouse](mouse.md)

**Root-only, never shadowed:** the title screen (`DAAD.*`, shown once at
cold boot), and the boot-autoplay default song (`GAME.AYS` /
`GAME.AKY`). The music sub-commands' special value 255 - the "play
`GAME.AYS`/`GAME.AKY`" case, see [Audio](audio.md#music) - is
also always root-only and behaves identically from every part: `SFX 255
6` or `SFX 255 7` plays the game's theme from anywhere. That is by
design, not an override that failed.

Part 1 never looks in `PART<n>\` at all, so a part-1-only game is
byte-identical to a plain single-part build.

## What carries across a switch, what does not

- **All 256 flags carry verbatim - there is no clean slate.** Score,
  turns, and every other system or user flag survive a switch unchanged.
  A part that assumes its scratch flags start at zero must zero them in
  `PRO 0`, or the previous part must clear them before switching. The
  location flag holds a part-1 room number until `PRO 0` places the
  player, so always set the start location first.
- **Object locations carry by index**, for as many objects as both parts
  define in common - see [Before you split a game](#before-you-split-a-game).
- **Object attributes and descriptions do not carry.** Weight,
  container and wearable bits, extended attributes, and text always come
  from the currently active part's own DDB, so a carried object weighs
  what part 2 says it weighs.
- **Vocabulary is per-part and entirely independent.** A word's
  spelling, its ID, and whether it exists at all can differ freely
  between parts. Only OBJECT NUMBERS need a shared convention across
  parts; vocabulary needs none.

## Save, load and RAMSAVE across parts

SAVE always records the current part number in the file, and LOAD reads
it back and switches automatically if it differs from the running part.
A save records flags, objects and part; loading it from ANY part lands
in the SAVED part, and everything above applies to the restored state
exactly as it does to a live switch. A cross-part LOAD is a part entry,
exactly like `EXTERN n 4`: it enters the saved part at `PRO 0` rather
than resuming mid-turn. A same-part LOAD behaves as classic DAAD.

Save files share one set of file names in `DATA\` regardless of part -
SAVE and LOAD never look inside `PART<n>\`, and identical names
overwrite across parts.

**Only distribute save files your own build wrote, and do not hand-edit
them.** The interpreter tells save files apart by their length, so a
malformed or hand-edited file can be mistaken for another kind. The outcome is always bounded to a wrong-part
restore or a clean rejection, never file corruption, but it is a
pointless class of bug to invite.

RAMSAVE and RAMLOAD use ONE buffer that also survives a switch, so a
RAMLOAD taken two parts later still restores to wherever the RAMSAVE was
last taken - the "died, try again" checkpoint feature. A stale slot
restores a stale part, so refresh it with a RAMSAVE in the new part's
`PRO 0` after each switch if you want the checkpoint to track it. A
cross-part RAMLOAD is always a full restore: it ignores RAMLOAD's
"restore up to flagno" partial-restore argument, which only applies
within the same part.

## Before you split a game

1. **OBJECT NUMBERING IS YOUR CONTRACT.** The carry copies object
   locations BY INDEX. Object 7 in part 1 must mean the same thing as
   object 7 in part 2, or a carried lamp becomes whatever part 2 defined
   at that index. Keep a shared object-numbering map across parts, and
   define cross-part objects at the same indexes in every part.
2. **THE WHOLE TABLE CARRIES, NOT JUST THE INVENTORY.** Objects left in
   part-1 rooms arrive in part 2 holding part-1 location NUMBERS, which
   now name different rooms, or nothing. If only carried and worn
   objects matter across a boundary, have the new part's `PRO 0` re-PLACE
   or ABSENT everything else - the classic housekeeping idiom.
3. **Object counts may differ.** Objects the new part defines beyond the
   old part's count start at the new part's compiled initial locations.
4. **Inventory limits are per-part (CTL).** Arriving with more carried
   objects than the new part's limit is stable until the next GET.
   Authors who lower the limit should handle the overflow in `PRO 0`.

## Compiling every part the same way

Every part of a multi-part game must be compiled in the same DAAD
version, because a part switch reloads a header while the flags carry
across. The kit's `DAADVER` and `DAADLANG` settings apply to the main
game and every `PART<n>\` together, so a game built by the kit always
meets this. See [DAAD V3](daad-v3.md).
