# Updating the kit

To update, unzip the new kit over your existing kit folder and let it
replace files. Moving up from v0.11.x or earlier is the one exception:
see [Moving from v0.11 to v0.12.0](#moving-from-v011-to-v0120) below.

An update replaces the kit's own files and leaves yours alone.

**Replaced by every update (the kit's files):**

- `CONFIG.BAT` and `CONFIG.local.BAT.sample`
- the launchers: `BUILD.BAT`, `RUN.BAT`, `CLEAN.BAT`, `EXTERNS.BAT`,
  `VIDTUNE.BAT`, `DEBUG.BAT` (Linux: `build.sh`, `run.sh`, `clean.sh`,
  `externs.sh`, `vidtune.sh`, `debug.sh`)
- the folders `lib\`, `docs\`, `externs\` and `.agents\`
- `AGENTS.md`, `README.txt`, `NEXTDAAD.SYM`, `xbn.inc`, `xbnmod.inc`
- `nextdaad.nex` and `intro.nex`
- `tools\gfx2next\` and `tools\vidtools\`
- `STARTER\`, the starter game

**Never shipped, so never touched (your files):**

- `CONFIG.local.BAT`
- every game folder of your own, including any extern module sources
  you keep inside it
- `RELEASE\`
- the other tools you installed under `tools\` (Arkos Tracker, CSpect,
  ffmpeg, sjasmplus)

**Where your settings belong:**

| Setting | File |
|---|---|
| A game's own settings (`COLS`, `COMPRESS`, intro and video options, `VIDOPTS_NNN`) | `<GAME>\<GAME>.CFG` |
| Machine settings (`TOOLSDIR`, tool folders, `RUN`) and the `GAME` selector | `CONFIG.local.BAT` |
| Nothing | `CONFIG.BAT` - the update replaces it |

Do not edit anything in `STARTER\`: copy it (see
[Starting a new game](first-game.md#starting-a-new-game)).

## Older kits

A game in the layout of kits before v0.12.0 - its `.DSF` loose in the
kit folder, with no game folder of its own - still builds, with these
differences:

- Its `FONT*` and `POINTER*` files sit loose in the kit folder, not in
  a game folder.
- It has no `<GAME>.CFG`, so its video settings live in
  `CONFIG.local.BAT`, and the tuner saves there.
- A game built that way has no `DATA\` folder on the card: an extern's
  files, and save games, are opened beside the launched file.

Games built by kits before v0.12.0 put every file loose at the card
root. The interpreter still runs a game laid out that way: it looks for
`GAME.DDB` in the game's folder first and then in `DATA\`, so do not
leave an old `GAME.DDB` in the root of a game folder.

**A game still in the old layout.** A game whose `.DSF` sits loose in
the kit folder, as every game did before v0.12.0, still builds. But
its pictures, audio and other files sit in the kit folder too, among the
kit's own files, and any setting you changed in `CONFIG.BAT` is lost at
the next update. The safe course is to move the game into a game folder
of its own, and any `VIDOPTS_NNN` lines into its `.CFG`, before you rely
on updates - the steps below do exactly that.

The build also warns when `RELEASE\` still holds loose files from a
build made by an older kit:

    WARNING: RELEASE\ holds 12 item(s) from an older kit build (001.NX2, 002.NX2, 003.NX2, FONT.CHR, GAME.AKY and 7 more) - delete them; each game now builds into RELEASE\MYGAME\

The build never deletes them for you. Delete them yourself, so they do
not end up on your card.

### Video from earlier kits

Clips this kit has encoded from a `VIDEO\NNN.mp4` re-encode by
themselves on the next build: the encoder's version is part of the
cache key. Pre-encoded `.vid` files with no source beside them are used
as they are - compressed and uncompressed clips made by earlier kits
still play, with the playback of the kit that made them. To get
tear-free three-screen playback for one of those, encode it again from
its source with this kit.

A delta-layout clip that fits the player's RAM bank pool (about 1.2 MB
on a fresh boot) is loaded whole and played from RAM, and is refused
when it lies in more than 32 pieces on the card; a bigger one streams
from SD through a prefetch ring of the same banks. Old direct and raw
clips are read straight from the card. A clip read from the card as it
plays is refused in more than 8 pieces.

**Options from earlier kits.** `--tile-slack`, `--stream-budget`,
`--budget-target`, `--byte-cap`, `--kf-cadence` and `--no-merge`
belonged to the compressed format of earlier kits. The build drops
them from `VIDOPTS` and `VIDOPTS_NNN` with a notice naming each one,
and the encoder refuses them on the compressed route; take them out of
your `.CFG`.

A `SET VIDROUTE_NNN=` line left by a tuner from the v0.14.0 betas means
the same as `SET VIDAUTO_NNN=accepted`, and is replaced the next time
the clip is saved.

### Moving from v0.11 to v0.12.0

Do this one update into a **new, empty folder**, not over the old kit.
Unzipped over a v0.11 kit, v0.12.0 would leave the old starter files
(`STARTER.DSF`, `IMAGES\` and the rest) loose in the kit folder, and
with `GAME` blank a loose `.DSF` makes the build use the old layout.

1. Unzip v0.12.0 into a new folder beside your old kit.
2. In the new kit folder, make a folder named after your game, matching
   its `.DSF` - for `MYGAME.DSF`, make `MYGAME\`. From the old kit
   folder, copy into it: the `.DSF` and any source files it includes,
   `IMAGES\`, `AUDIO\`, `VIDEO\`, `INTRO.TXT`, `HINTS.TXT`, the `DAAD.*`
   title files, the `FONT*` and `POINTER*` files, `GAME.XBN`, and any
   `PART2\` to `PART9\` folders. Copy only the ones your game has.
3. Compare your old `CONFIG.BAT` with the `CONFIG.BAT` from the v0.11
   kit zip as it was shipped (re-download the v0.11 kit zip from the
   releases page if you no longer have it), and copy across only the
   lines you changed. Game settings (`COLS`, `COMPRESS`, intro and video options)
   go into a new `MYGAME\MYGAME.CFG`. Machine settings (`TOOLSDIR`, the
   tool folders, `RUN`) go into a new `CONFIG.local.BAT`, made from
   `CONFIG.local.BAT.sample`. The v0.11 `CONFIG.BAT` shipped
   `VIDOPTS_001` and `VIDOPTS_002` lines for the starter's demo clips;
   leave those behind unless your game uses them.
4. From your old `CONFIG.local.BAT`, if you had one: the `VIDOPTS_NNN`
   lines go into `MYGAME\MYGAME.CFG`, and machine settings go into the
   new `CONFIG.local.BAT`. Then add `SET GAME=MYGAME` to the new
   `CONFIG.local.BAT`.
5. Copy across the tools you installed under the old kit's `tools\`
   folder (Arkos Tracker, CSpect, ffmpeg, sjasmplus), unless they live
   somewhere else and `CONFIG.local.BAT` points at them.
6. Build. The video encode cache is kept in `VIDEO\` beside your clips
   (`NNN.vid` with its `NNN.vid.args`), so it moved with `VIDEO\` in
   step 2: your cutscenes do not re-encode, as long as the
   `VIDOPTS_NNN` lines you moved give the same encoder settings.
7. On the SD card, delete your game's old loose files from the card
   root, then copy the new `MYGAME\` folder from `RELEASE\`. Save games
   made with the old layout go into `MYGAME\DATA\` to stay loadable.
8. Once the new kit builds and runs your game, you can retire the old
   kit folder.

If you would rather keep your game in the old layout, do step 2 without
the game folder: copy the same loose game files straight into the new
kit folder. Skip steps 3 and 4 and keep every setting you changed in
`CONFIG.local.BAT`, the one settings file an update leaves alone. It
still builds, but moving the game into its own folder is the better
choice.
