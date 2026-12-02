# Your first game

## Where your files go

Each game lives in its own folder inside the kit folder, called its
**game folder**. The folder and the game's source file share one name:
the game `MYGAME` is `MYGAME\MYGAME.DSF`. One kit can hold any number of
games side by side, and you tell the build which one to work on (see
[Choosing the game](#choosing-the-game)).

The kit ships one game folder, `STARTER\`, holding the starter game.
On a fresh kit with nothing configured, `BUILD.BAT` builds it and
`RUN.BAT` plays it, so you can check your setup before you write anything.

**Copy `STARTER\` before you write your game.** Every kit update
replaces `STARTER\` completely, so anything you change inside it is lost
at the next update. To start from the starter game, copy it to a game
folder of your own first, then edit and build the copy, never
`STARTER\STARTER.DSF` itself. While `STARTER\` is the game being built,
the build reminds you of this every time:

    WARNING: STARTER\ is replaced by every kit update - copy it to your own game folder before writing a game (see Getting started).

The build still succeeds. A game folder named `STARTER` is always
treated as the shipped starter - the warning prints and vidtune will not
save there - so give your own game any other name.

Everything the build reads for a game is inside its game folder:

- **`<GAME>.DSF`** - your adventure. Files it `#include`s or `#incbin`s
  are looked up inside the game folder too.
- **`<GAME>.CFG`** - this game's own settings (see
  [Configuration](configuration.md)). Optional.
- **`IMAGES\`** - location pictures as `001.png`, `002.png` and so on,
  plus `DAAD.png` for a title screen. See [Pictures](pictures.md) for
  the art rules.
- **`AUDIO\`** - Arkos `.aks` music and effects, and `.wav` samples. See
  [Audio](audio.md).
- **`VIDEO\`** - cutscene sources as `001.mp4` or `001.mkv` (or a
  pre-encoded `001.vid`). See [Video](video.md).
- **Ready-made files in the game folder itself** - a `FONT.CHR` custom
  font (see [Fonts](fonts.md)) or a `POINTER.SPR` mouse pointer (see
  [Mouse](mouse.md)), or already-converted title art. These
  are copied through untouched.
- **`INTRO.TXT`**, **`HINTS.TXT`**, **`GAME.XBN`**, **`PART2\`** to
  **`PART9\`** - a [loader intro](intro.md), hints and other
  [externs](extern-collection.md), and the extra parts of a
  [multi-part game](multi-part-games.md), when your game has them.

A pure-text game needs only its `.DSF`. Graphics, audio and video are
all optional and the build skips whatever is absent. A game folder is
self-contained: the build never looks in the kit folder or in another
game folder for a file your game is missing, so a new game cannot pick
up the starter's pictures or tunes by accident.

Everything else in the kit folder - the launchers, `CONFIG.BAT`,
`lib\`, `docs\`, `externs\`, `tools\` and the rest - belongs to the kit.
[Updating the kit](updating.md) lists what an update replaces.

## Starting a new game

1. Copy the `STARTER\` folder to a new folder named after your game,
   say `MYGAME\`. In the copy, rename `STARTER.DSF` to `MYGAME.DSF`,
   `STARTER.CFG` to `MYGAME.CFG`, `AUDIO\STARTER.aks` to
   `AUDIO\MYGAME.aks` and `AUDIO\STARTER_FX.aks` to
   `AUDIO\MYGAME_FX.aks`. The build takes a game's music and sound
   effects from the `.aks` files named after the game, so without the
   last two renames the copy builds with no music and no sound effects.
2. Copy `CONFIG.local.BAT.sample` in the kit folder to
   `CONFIG.local.BAT`, open it, and add the line `SET GAME=MYGAME`.
3. Put your game's own settings in `MYGAME\MYGAME.CFG`. Leave the
   kit's `CONFIG.BAT` alone.
4. Edit `MYGAME\MYGAME.DSF` and build it with `BUILD.BAT`. Do not edit
   the files in `STARTER\`.

The starter's pictures, audio and video come along in the copy. Keep
what you want and delete or replace the rest. `MYGAME.CFG` holds
`VIDOPTS_001` and `VIDOPTS_002` lines tuned for the starter's two demo
clips; delete them when you replace those clips with your own.

## Choosing the game

Name the game to build in `CONFIG.local.BAT`, one `SET GAME=` line per
game you have, with all but one turned off by `REM`:

    REM SET GAME=MYGAME1
    SET GAME=MYGAME2

To switch games, move the `REM`. `GAME` is the name of the game folder
(and of the `.DSF` inside it), with no extension.

When `GAME` is blank, the build looks for something it can pick without
being told:

- if the kit folder itself holds exactly one `.DSF`, it builds that game
  in the old single-game layout (see
  [Updating the kit](updating.md));
- otherwise, if the kit folder holds no loose `.DSF` and exactly one
  game folder exists, it builds that one - on a fresh kit that is
  `STARTER\`;
- otherwise it stops with `set GAME in CONFIG.local.BAT`.

So once you have copied the starter to your own folder there are two
game folders, and you need the `SET GAME=` line. The folders `PART2\` to
`PART9\` hold the extra parts of a multi-part game and are never taken
for game folders.

## Build and run

- **`BUILD.BAT`** (Linux: `./build.sh`) - compiles the database, converts
  graphics and audio, encodes any new video, copies the interpreter,
  and launches the emulator if `RUN=1`. It finishes with
  `BUILD OK: RELEASE\MYGAME\ is ready - copy the contents of RELEASE\ to the root of an SD card`,
  naming your game.
- **`RUN.BAT`** (`./run.sh`) - launches the emulator chosen by `EMULATOR`
  (CSpect unless you say otherwise) on the game already built in
  `RELEASE\<GAME>\`, without rebuilding. CSpect sees that folder as its
  SD card, the same shape as the folder you copy to a real card; jNext
  gets a card image with the game added, see
  [Running in jNext](testing.md#running-in-jnext).
- **`CLEAN.BAT`** (`./clean.sh`) - empties `RELEASE\<GAME>\` for the
  selected game only; other games' output is left alone. It also deletes
  `CACHE\jnext\`, the jNext card copy. The next build
  then converts everything from scratch.
- **`DEBUG.BAT`** (`./debug.sh`) - builds the game as `BUILD.BAT` does,
  also writing the source maps the debugger reads, then starts CSpect
  with the debugger attached. It needs CSpect 4.0 or later (4.5.9.0 or later for the game to run correctly) and
  `EMULATOR=cspect`; `RELEASE\<GAME>\` is the same as `BUILD.BAT` makes.
  See [Debugger](debugger.md).

All four work on the game `GAME` selects (see
[Choosing the game](#choosing-the-game)). Each launcher is a few lines
that start the matching script in `lib\` (`build.ps1`, `run.ps1`,
`clean.ps1`, `debug.ps1`); the build itself is the same code on both
platforms.

The build stops at the first error, with a message naming the cause.

Pictures, sprite sets, sounds, tunes and video are only converted or
copied when their source has changed since the last build. Everything
else in `RELEASE\<GAME>\` is left as it is, so a game with hundreds of
pictures rebuilds in seconds. A file counts as changed when its size or
modified time differs, including a file replaced by an older copy.
Updating the kit or a conversion tool also converts everything again.
The build deletes the output of any picture or tune you remove from the
game folder, so nothing lingers on the card from an earlier build.

### How your database is compiled

The build compiles your `.DSF` with NDRC, the DAAD compiler in `lib\`,
straight into `RELEASE\<GAME>\DATA\GAME.DDB` (and each part of a
[multi-part game](multi-part-games.md) the same way). You never run it
yourself; with the default settings the command is:

    ndrc NEXTDAAD EN MYGAME.DSF GAME.DDB -v3 -auto-tokens -nxtext

| Part | What it means for your game | Changed by |
|---|---|---|
| `NEXTDAAD` | Compiled for this interpreter. | - |
| `EN` | Your game's language: English rules for object names and the `@` escape. | `DAADLANG` - `ES` or `PT` for the Spanish rules, see [Configuration](configuration.md) |
| `-v3` | DAAD version 3. If you are bringing in a game written for version 2, three behaviours change silently - see [DAAD V3](daad-v3.md). | `DAADVER=2` leaves it out - see [Configuration](configuration.md) |
| `-auto-tokens` | Text is compressed with words chosen from your own game, not a fixed list. | - |
| `-nxtext` | Text format 2: faster printing, and text gets a 64K budget of its own beside the game logic's - see [Limits](reference/limits.md#ddb-size-two-64k-budgets). | - |
| `-cols=40` | Added for a 40-column game. | `COLS=40` - see [40-column games](screen-and-text.md#40-column-games) |
| `-srcmap=` | Added by `DEBUG.BAT`: writes the source map the debugger reads. The database is the same either way. | `DEBUG.BAT` |

**The database runs only in NextDAAD.** Text format 2 marks
`GAME.DDB` so that every other DAAD interpreter, and NextDAAD before
0.13.0, refuses it. (A game with no repeated text at all is the one
exception: it compiles as before, in a single 64K image.) To try the
same source in another interpreter, compile it separately for that
interpreter's machine.

The compiler's own options are documented with
[NDRC](https://condact.xyz/ndrc).

## What comes out

Each game builds into its own folder, `RELEASE\<GAME>\`. Copy the
**contents** of `RELEASE\` (not the `RELEASE` folder itself) to the
root of the SD card, and each game arrives in a folder of its own. A
built game holds exactly two things:

- **`<GAME>.NEX`** - the file you launch.
- **`DATA\`** - everything else the game reads.

Without a [loader intro](intro.md), `<GAME>.NEX` is the interpreter
itself. With one, `<GAME>.NEX` is the intro launcher, and the
interpreter it starts is `DATA\nextdaad.nex`. Launch `<GAME>.NEX` either
way.

`DATA\` holds:

- `GAME.DDB` - your compiled adventure.
- `0.XMB` - external message text, if your game uses XMESSAGE or XMES.
  It must stay beside `GAME.DDB`; without it those messages silently
  print nothing.
- `NNN.NX2` / `NNN.NXI` - converted location pictures, `NNN.NX3` for a
  positioned picture, and `DAAD.NX2` /
  `DAAD.NXI` for a title screen (with a `.zx0` suffix when
  `COMPRESS=1`).
- `GAME.AKY`, `NNN.AKY`, `NNN.AYS`, `GAME.SFB`, `NNN.WAV` - converted
  and copied audio.
- `NNN.VID` - encoded cutscenes.
- `FONT.CHR`, `POINTER.SPR` - your custom font and pointer, if you
  supplied them.
- `GAME.XBN`, `GAME.HNT` - externs and hints, if your game has them.
- `nextdaad.nex` and `INTRO\` - the interpreter and the intro's own
  files, only when the game has a loader intro.
- `PART2\` to `PART9\` and `GAME2.DDB` onwards - the extra parts of a
  [multi-part game](multi-part-games.md).

`DATA\` is also where the game writes while it is played: save games,
and the files externs keep, such as `GAME.HPR` (hint progress),
`GAME.HST` (the realtime extern's day stamps) and `TRANS.TXT` (a transcript), all land in
`<GAME>\DATA\` on the card.

A game built by an older kit has a different card layout - see
[Older kits](updating.md#older-kits).

## The starter game

`STARTER\` ships with the kit, holding `STARTER.DSF` along with example
graphics, audio and video, so a first build works before you have
written anything. It shows the Next-specific condacts in use -
`PICTURE`/`DISPLAY` for location art, `SFX` for music and effects,
`BEEP` for tones, `GFX` for cutscenes. Try the verbs `MUSIC`, `MUTE`,
`TUNE`, `BLEEP`, `ZAP`, `SAMPLE`, `MOVIE` and `REEL`. To build on it,
copy it first - see [Starting a new game](#starting-a-new-game).

## When the build fails

Every build message, with what to do about it, is in
[Messages and errors](reference/messages.md#while-building), along with
the jNext card-write exit codes. Warnings are different from errors:
anything about the sound-effects bank, or about picture transparency,
is advisory - the build carries on and the game still ships.

## When the game will not start

A build that finished can still fail on the card. The interpreter's own
messages - `E1` to `E5` and `E9` at start, and runtime errors while
playing - are listed in
[Messages and errors](reference/messages.md#when-the-game-starts).

Once a build runs, the game itself may still behave differently from how
it did on another DAAD interpreter.
[Porting from other interpreters](porting.md) is the place to look first.
