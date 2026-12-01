# Messages and errors

Every message the kit and the interpreter print, by when you see it.

## While building

| Message | What to do |
|---|---|
| `set GAME in CONFIG.local.BAT (found ... .DSF files and ... game folders here, need exactly one)` | `GAME` is blank and the build cannot pick a game by itself: there is more than one game folder, or none, or more than one loose `.DSF` in the kit folder. Add `SET GAME=` with your game folder's name to `CONFIG.local.BAT` - see [Choosing the game](../getting-started.md#choosing-the-game). |
| `MYGAME\ has no MYGAME.DSF` / `MYGAME.DSF not found in MYGAME\ or this folder` | `GAME` names a game that is not there. The folder and the `.DSF` inside it must both carry the name `GAME` gives. |
| `WARNING: STARTER\ is replaced by every kit update` | You are building the shipped starter. Fine for a first try; to write a game, copy it first - see [Starting a new game](../getting-started.md#starting-a-new-game). |
| `WARNING: AUDIO\STARTER.aks is not used` / `WARNING: AUDIO\STARTER_FX.aks is not used` | Your game folder is a copy of the starter and its music or sound effects still carry the starter's name, so the build leaves them out. Rename them to `AUDIO\<GAME>.aks` and `AUDIO\<GAME>_FX.aks` - see [Starting a new game](../getting-started.md#starting-a-new-game). |
| `WARNING: GAME in ... .CFG is ignored` | A game's `.CFG` cannot select the game. Move the `SET GAME=` line into `CONFIG.local.BAT`. |
| `WARNING: RELEASE\ holds ... item(s) from an older kit build` | Files left loose in `RELEASE\` by a kit before v0.12.0. Delete them - see [Updating the kit](../getting-started.md#updating-the-kit). |
| `differ only by case - keep one` | Two files in the kit folder have names that differ only in letter case. Windows treats them as one file and Linux as two; rename one. |
| `does not keep sub-microsecond file times` | The kit folder is on a FAT, exFAT, network or bind-mounted drive. Move it to a local NTFS or ext4 folder. |
| `required tool missing` | The named path does not exist. Install that tool there, or fix `TOOLSDIR` / `NEXFILE`. |
| `wrong DAAD compiler version` | The banner `lib\ndrc.exe` prints does not match the version pinned in `lib\toolversions.txt`. This should not happen with the kit as shipped; if you have replaced `ndrc.exe` yourself, set `NDRCVER` in `CONFIG.local.BAT` to match. |
| `CSpect is running - close it before building` | CSpect holds the `RELEASE\` files open. Close it and build again. |
| `ERROR: EMULATOR=... - use cspect or jnext` | `EMULATOR` holds something else. Set it to `cspect` or `jnext`, or leave it blank for CSpect. |
| `WARNING: CSpect ... is older than 4.5.9.0 - NextDAAD needs 4.5.9.0 or later and may misbehave` | The CSpect found may lack `NEXTREG A,n` or the zxnDDMA blitter, which the interpreter uses. Install CSpect 4.5.9.0 or later. |
| `WARNING: could not read the CSpect version - NextDAAD needs CSpect 4.5.9.0 or later` | The version of `CSpect.exe` could not be read. The game starts anyway; use CSpect 4.5.9.0 or later. |
| `WARNING: no jNext release supports core 3.03.03 yet - the game is refused at load (NextZXOS's 'Please update your core' or NextDAAD's own core message). Video cutscenes need real hardware for now.` | jNext cannot yet provide the core the interpreter needs, so the game is refused at load, with NextZXOS's loader message or NextDAAD's own. Run with CSpect 4.5.9.0 or later, or on real hardware. |
| `ERROR: jNext not found at ...` | Install jNext 1.1.87 or later at the path shown, or set `JNEXTDIR` in `CONFIG.local.BAT`. On Linux, installing the `.deb` or `.rpm` package puts `jnext` on your PATH. See [Running in jNext](../getting-started.md#running-in-jnext). |
| `ERROR: no jNext SD-card image at ...` | Start jNext once and let it download its SD-card image, or set `JNEXTIMG` in `CONFIG.local.BAT`. |
| `ERROR: jNext is running - close it before running the game` | Close jNext and run again. |
| `ERROR: jNext could not write the SD-card image (step N, exit CODE)` | The kit could not add your game to its copy of the SD card. Step 1 adds `AUTOEXEC.BAS`; steps 2 and 3 add your game. Look up CODE in the list below the table. |
| `ndrc failed compiling` | The compiler rejected your source. Its own output above the message names the line. |
| `WARNING: ... -> on disk as ... (case differs; Linux cannot open it)` / `WARNING: ... -> uses \ (Linux needs /)` | An `#include` or `#incbin` line names a file whose name on disk is spelled with different capitals, or separates folders with `\`. Windows builds it anyway; on Linux the same line is an `ERROR:` and the build stops. Match the case and use `/`. |
| `GAME.DDB is N bytes, over the 65535 limit` / `over the 131070 limit` | The database is too large. The kit compiles with text format 2, which gives the game logic and the text 64K each (131070 bytes in all); a game with no repeated text compiles as format 1, one 64K image. The compiler's own message above names the budget that overflowed: `DDB file goes N bytes over the 65535 memory address boundary` is the game logic, `Text region goes N bytes over the 65535 limit` is the text. See [Limits](limits.md), which suggests where to cut. |
| `uses #classic, which NextDAAD does not support` | Remove the `#classic` line from your source. It tells the compiler to imitate the original pre-DRC DAAD compiler, for the benefit of interpreters that cannot read a NextDAAD database in any case; here it only makes the database bigger. |
| `gfx2next not found` | Install Gfx2Next, or fix `TOOLSDIR`. |
| `expected a 320 or 256 wide PNG` | Resize the named image to exactly 320 or 256 pixels wide. |
| `must be a paletted 8-bit PNG` | Export the image again as an indexed-colour PNG. Truecolour is rejected. |
| `GAME.AKY is N bytes, over the 10208 song limit` | The tune does not fit the song slot. Shorten it, reduce channels, or stream it - see [Audio](../audio.md). |
| `SongToAky not found` / `SongToYm not found` | Install Arkos Tracker 3, or fix `TOOLSDIR`. |
| `the uncompressed route cannot keep ... on time` | The clip's shape does not keep up at the frame rate you gave. The message names the rates it does reach and the tallest picture that keeps yours; use one of those, or leave `--fps` out - see [Video](../video.md#uncompressed-limits-and-your-card). |
| `dropped ... - options of the old compressed format` | `VIDOPTS` or `VIDOPTS_NNN` still carries an option from an earlier kit's encoder. The build leaves it out; remove it from your `.CFG`. |
| `audio bytes/frame ... exceeds` | The frame rate is below the floor sound needs. Raise `VIDFPS`. |
| `over the NXV player's ... ceiling` | The clip is too big or too long to play. The message names the longest clip your shape and frame rate allow. |

The jNext card-write error ends with the code jNext gave back:

- `exit 1` - jNext is older than 1.1.87. Update jNext.
- `exit 2` - jNext could not read a file it was asked to add. Close any
  program holding the file; antivirus software scanning a new file is a
  common cause. Run again.
- `exit 3` - a file or folder name in your game folder cannot be stored
  on an SD card, or two names differ only in capitals. Rename it.
- `exit 4` - the file already exists on the card. Run `CLEAN.BAT` and run
  again.
- `exit 5` - the card copy in `CACHE\jnext\` is damaged or could not be
  written. Run `CLEAN.BAT`, check there is free disk space, and run again.
- `exit 6` - the card is full. Your game folder is too big for it.

Warnings are different from errors. Anything about the sound-effects
bank, or about picture transparency, is advisory - the build carries on
and the game still ships.

Warnings about the video lines of your settings files are listed in
[Video](../video.md#the-builds-own-encode-settings).

## When the game starts

On a core older than 3.03.03 the game stops at start with
`NextDAAD needs core 3.03.03 or later`; started from the Browser or a
`.nexload`, NextZXOS's own loader shows `Your core is ..., but this file
needs 003.003.003.` instead. Update the core either way - see
[Getting started](../getting-started.md#what-you-need).

A build that finished can still fail on the card. These are the
interpreter's own messages. Each one paints a magenta bar right across
the top row of the screen and prints itself into it in white, so it is
legible whatever the game had drawn - and it appears in a release build
as readily as a debug one. All of them stop the interpreter; reset or
power-cycle to try again.

| Message | What to do |
|---|---|
| `NextDAAD: DDB missing - E1` | There is no `GAME.DDB` beside the interpreter, or the card could not be read at all. The interpreter looks in the `DATA\` folder next to the `<GAME>.NEX` you launched, so keep the game's folder whole: copy the **contents** of `RELEASE\` to the card root, which puts `<GAME>.NEX` and its `DATA\` together in the game's own folder. |
| `NextDAAD: DDB oversize - E2` | `GAME.DDB` is larger than the interpreter will load. See [Limits](limits.md). |
| `NextDAAD: DDB bad header - E3` | The file is there but is not a database this build can load - a truncated or corrupted copy, most often. Rebuild and copy it again. |
| `NextDAAD: DDB wrong machine - E4` | `GAME.DDB` is a perfectly good database, but it was compiled for a different computer - CPC, C64, MSX, PC or another. Recompile it for the Spectrum: the kit's own build already does, so this normally means a `.DDB` arrived from somewhere else. Spanish and English databases are both fine; it is the machine that is wrong, not the language. |
| `NextDAAD: DDB text format - E5` | `GAME.DDB` is a text format 2 database whose text part is damaged or cut short - most often a truncated copy. Rebuild and copy it again. |
| `NextDAAD: RD STACK - E9` | The text reader ran out of nesting depth. This should not happen with a database this kit compiled - if it does, it is worth reporting. |

## While playing

A runtime error paints the same magenta bar and stops the interpreter;
reset or power-cycle to try again.

| Message | What to do |
|---|---|
| `NextDAAD: RUNTIME ERROR - E<n>` | The engine hit a fault while running your game. The digit names it: 1 is an invalid location and 4 a nested `DOALL`, both covered in [Known differences](../known-differences.md) and [Platform notes](../platform-notes.md); 5 is a version 3 opcode in a version 2 database, see [DAAD V3](../daad-v3.md). |

A cutscene that cannot start is skipped without a message in the
interpreter the kit ships, and the game carries on - see
[Video](../video.md#8-if-it-will-not-play).

## Loader intro

The intro launcher never stops a game from starting on a broken show.
Only a missing, unreadable or refused `nextdaad.nex` is fatal: a failure
opening it or reading its header shows `E9 nextdaad.nex` in white on a
magenta bar. See [Loader intro](../intro.md#when-something-is-missing).

## DEBUG build markers

A DEBUG build of the interpreter prints short markers where a Release
build carries on silently.

A cutscene that cannot start prints one of these on row 23:

| Message | Meaning |
| ------- | ------- |
| `VID FILE?` | No `NNN.VID` (or `PART<n>\NNN.VID`) for that video number. |
| `VID FMT?` | Not a file this interpreter plays: damaged, a newer layout, or a header it refuses. |
| `VID NOBANK2` | Not enough free banks, even after emptying the picture cache. |
| `VID SIZE?` | Too few free banks for a ring of the clip's size, even after emptying the picture cache. |
| `VID FRAG?` | The file is in more pieces on the card than the player can follow, or past the 256 MB ceiling. |

A sprite set that cannot start prints `SPR? nn`, where `nn` is a hex
reason code - see [ANI format](ani-format.md#4-what-the-loader-refuses).

A `GAME.XBN` the loader rejects prints a rejection marker on the boot
screen, and the game plays with externs off - see
[XBN format](xbn-format.md#validation).

## Debugger

The debugger's own status messages, and the messages `DEBUG.BAT` stops
with, are listed in [Debugger](../debugger.md#status-messages) and
[When DEBUG.BAT stops](../debugger.md#when-debugbat-stops).
