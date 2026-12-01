# Testing your game

Where to run a build while you write it, and what only a real Next can
tell you.

## Emulators and real hardware

`RUN.BAT` (`./run.sh` on Linux) plays the game in CSpect unless you
choose jNext with `EMULATOR`. Most of a game develops and tests in
CSpect; check sound and cutscenes on a real Next before you release.

In an emulator, use CSpect 4.5.9.0 or later: the interpreter reads Next
registers with `NEXTREG A,n` and draws with the zxnDDMA blitter, which older CSpect lacks, and `RUN.BAT` (or `run.sh` on Linux) warns when
it finds an older one. No jNext release supports core 3.03.03 yet, so in jNext
the game is refused at load (NextZXOS's `Please update your core` message or
NextDAAD's own); until a jNext release
supports it, video cutscenes play on real hardware only.

| What you are checking | CSpect 4.5.9.0 or later | Real Next |
|---|---|---|
| Text, the parser, pictures, sprites, the mouse, externs | Yes | Yes |
| Your source, step by step, in the [debugger](debugger.md) | Yes (the debugger needs CSpect 4.0 or later) | - |
| A sound effect up to 24K | Yes | Yes |
| A longer, streamed sound effect | The first second and a half only | Yes |
| A sample playing over music | Plays, but drags the music's tempo | Yes |
| Video cutscenes | No | Yes |
| The final timing: pauses, sample pitch, cutscene frame rate | Judge it on a real Next | Yes |

No jNext release runs a core 3.03.03 game yet; see
[Running in jNext](#running-in-jnext).

**A streamed effect needs real hardware to hear in full.** An
effect up to 24K - about one and a half seconds at the recommended rates
- plays completely under CSpect, so short effects develop and test fine
there. A longer effect streams from the card as it plays: under CSpect it
plays only that opening ~1.5 seconds, then stops cleanly; under
ZEsarUX it is inaudible entirely - nothing plays. A real Next plays it
through, however long the effect runs. No jNext release runs a core
3.03.03 game yet (see [Running in jNext](#running-in-jnext)).
Judge the final timing on a real Next.

**Testing samples in an emulator.** A sample playing over music drags
the music's tempo down under CSpect. That is the emulator, not your
game - on real hardware the tune holds its tempo while a sample plays.
Judge the mix on hardware before you change anything.

## Running in jNext

jNext is an optional second emulator. No jNext release yet supports
core 3.03.03 (1.3.5 is the latest checked), so the game shows the core
refusal there, and
`RUN.BAT` (or `run.sh` on Linux) warns about it. Until a jNext release
adds that support, video cutscenes and long streamed sounds need real
hardware: CSpect cannot play video cutscenes and stops a long streamed
sound after about a second and a half. CSpect stays the default.

The kit's card handling needs jNext 1.1.87 or later; the steps below
set it up for when a release supports the core.

1. Download jNext 1.1.87 or later from
   https://github.com/jorgegv/jnext/releases. On Windows, extract the
   x64 zip into `tools\jnext\`. On Linux, install the `.deb` or `.rpm`
   package, which puts `jnext` on your PATH. A Flatpak install is untested
   and may not see the kit's folders; if you use one, add
   `SET JNEXT=<launcher>` to `CONFIG.local.BAT`.
2. Start jNext once by itself and let it download its SD-card image
   (about 1 GB, kept in `.jnext\sdcard\` in your home folder). Close it
   again.
3. Add `SET EMULATOR=jnext` to `CONFIG.local.BAT`.

From then on `RUN.BAT` (and a `RUN=1` build) copies that card image to
`CACHE\jnext\card.img`, adds your game to the copy, and boots NextZXOS,
which starts the game. It takes a few seconds longer than CSpect. Your
own copy of the card is never changed. The copy, about 1 GB, stays in
`CACHE\jnext\` between runs until `CLEAN.BAT` removes that folder.

- Saves made in jNext are lost on the next RUN, because every run starts
  from a fresh copy of the card.
- Close jNext before the next RUN; the kit will not start it twice.
- A jNext run is still an emulator. Check cutscenes and sound on a real
  Next before you release.

## 50 Hz and 60 Hz displays

The Next runs its display at 50 or 60 frames a second, by its timing
mode, and a game is written for 50. What changes at 60:

- **Cutscenes** are worked out for a 50 Hz display at 4:3. At 60 Hz the
  picture is narrower, the top and bottom lines of a 256-line picture
  are cut, and playback runs slower with the sound popping. No setting
  fixes it; it is an accepted limitation, not a fault to report. See [Video](video.md).
- **Sprite sets** count their frame delays in frames, so a set authored
  to look right at 50 Hz runs about a fifth faster at 60, and a frame
  change on a large multi-cell set can show a single torn frame - one
  frame, which does not accumulate; small sets are unaffected. See
  [Animated sprites](sprites.md#timing).
- **The parser cursor's blink** and **colour cycling** count frames too,
  so both run a fifth faster at 60. See
  [Condacts on the Next](reference/condacts.md#gfx).
- **A loader intro** keeps its holds, transitions and caption delays the
  same length at 60 Hz; typed captions reveal 30 characters a second
  instead of 25. See [Loader intro](intro.md#timing-and-skipping).

## The debugger

`DEBUG.BAT` (`./debug.sh`) builds the game and runs it in CSpect with a
window that stops it, steps through your source and shows every flag
and object. See [Debugger](debugger.md).
