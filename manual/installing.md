# Installing the kit

The authoring kit turns your DAAD source into a folder you copy straight
onto an SD card. It compiles the database, converts your artwork and
audio, copies the interpreter beside them, and can launch an emulator (CSpect, or jNext) on
the result. There is nothing to assemble by hand.

## What you need

The kit runs on Windows and on Linux. The build scripts, the compiler
and the picture converter ship in the kit; the emulator, the music
converters, ffmpeg and the assembler are third-party downloads. Pick
your platform below, then read [Already have some of these?](#already-have-some-of-these).

On either platform, keep the kit folder on a local drive: NTFS on
Windows; ext4, btrfs or xfs on Linux. A FAT or exFAT USB stick, a
network share or a Docker bind mount cannot keep the precise file times
the incremental build relies on, and the build refuses to run there.

NextDAAD needs core 3.03.03 or later. On real hardware, update the
core if a game shows `NextDAAD needs core 3.03.03 or later` at start.
On real hardware started from the Browser or a `.nexload`, NextZXOS's loader shows its own message instead (`Your core is ..., but this file needs 003.003.003. Please update your core.`); update the core either way.
To run the game in an emulator, see [Testing your game](testing.md).

### Windows setup

Windows 10 or 11. Windows PowerShell, which is part of Windows, runs the
build; nothing else needs installing for a text-only game.

The interpreter, `nextdaad.nex`, and the DAAD compiler,
[`NDRC`](https://condact.xyz/ndrc), as `lib\ndrc.exe`, are in the kit.
Gfx2Next and the video encoder are too. Download the rest and extract
each into the kit's `tools\` folder at the path shown:

| Tool | Provides | Extract into | Needed |
|---|---|---|---|
| Arkos Tracker 3 | `SongToAky.exe`, `SongToSoundEffects.exe`, `SongToYm.exe` | `tools\ArkosTracker3\tools\` | only with `.aks` audio |
| CSpect | emulator, to play the result without hardware | `tools\CSpect\` | to run the build |
| jNext | optional second emulator; no release yet runs a core 3.03.03 game (see [Running in jNext](testing.md#running-in-jnext)) | `tools\jnext\` | to run the build in jNext |
| ffmpeg | reads your video sources | `tools\ffmpeg\` | only when encoding an `.mp4` cutscene |
| sjasmplus | Z80 assembler | `tools\sjasmplus\` | only to rebuild an extern with `EXTERNS.BAT` |

`tools\README.txt` lists the download addresses and the exact executable
paths the build checks for.

Double-click `BUILD.BAT` to build, `RUN.BAT` to play the result in
CSpect (or jNext, see `EMULATOR`), `CLEAN.BAT` to start over. `DEBUG.BAT`
builds and plays the game in the [debugger](debugger.md). On a fresh kit the first build makes
the starter game; read [Where your files go](first-game.md#where-your-files-go)
before you start your own.

### Linux setup

x86_64 Linux with glibc 2.34 or newer: Ubuntu 22.04, Debian 12, Fedora
36 and later. Follow the steps below in order, in a terminal. First the
programs the later steps use:

    sudo apt install unzip wget ca-certificates

Then install **PowerShell 7.4 or newer** (`pwsh`), which runs the build
scripts. Microsoft publishes packages for every major distribution:
https://learn.microsoft.com/powershell/scripting/install/installing-powershell-on-linux

Unzip the kit into its own folder and go into it. Every command from
here on runs in that folder:

    unzip NextDAAD-AuthoringKit-<version>-linux.zip -d NextDAAD-AuthoringKit
    cd NextDAAD-AuthoringKit

The interpreter, the compiler (`lib/ndrc`) and Gfx2Next
(`tools/gfx2next/gfx2next`) ship in the Linux kit. A tool that is on
your `PATH` is found without any setting; a tool under `tools/` is
found there; a setting in `CONFIG.local.BAT` points anywhere else
(see [Configuration](configuration.md)). Install only the
optional tools your game uses:

- **Arkos Tracker 3** Linux release from https://www.julien-nevo.com/arkostracker/,
  for `.aks` music only. Extract the Arkos zip into `tools/`: its own
  top folder is `ArkosTracker3/`, giving
  `tools/ArkosTracker3/tools/SongToAky`. Or set `ARKOSDIR`.
- **ffmpeg** from your distribution (`sudo apt install ffmpeg`), for
  video cutscenes and `MUSIC PCM` intros only.
- **CSpect** Linux build from https://mdf200.itch.io/cspect plus mono
  (`sudo apt install mono-devel`), to play the result. Extract into
  `tools/CSpect/`; `run.sh` starts it as `mono CSpect.exe`, or set
  `CSPECTCMD` in `CONFIG.local.BAT` to run it some other way (Linux only,
  ignored on Windows). The kit ends the card folder it gives CSpect in
  `//`, which works around a CSpect bug on Linux; see
  [Debugger](debugger.md#differences-on-linux).
- **jNext**, optional, runs natively on Linux (no mono). See
  [Running in jNext](testing.md#running-in-jnext).
- **sjasmplus**, only to rebuild an extern with `externs.sh`: a
  distribution package where one exists (`sudo apt install sjasmplus`
  on Debian), otherwise build it from
  https://github.com/z00m128/sjasmplus.
- **Python 3.11 or newer** with `Pillow` and `numpy`, for video cutscenes
  only, in a virtual environment - see below.

Debian and Ubuntu do not allow pip to install into the system Python,
and `python3 -m venv` needs the `python3-venv` package, so create a
virtual environment once, from inside the kit folder:

    sudo apt install python3 python3-venv
    python3 -m venv ~/nextdaad-venv
    ~/nextdaad-venv/bin/pip install -r lib/requirements.txt
    . ~/nextdaad-venv/bin/activate      # optional: only to run python3 yourself

Ubuntu 22.04's `python3` is 3.10, too old; there, use its `python3.11`
package for the first two lines instead:

    sudo apt install python3.11 python3.11-venv
    python3.11 -m venv ~/nextdaad-venv

`lib/requirements.txt` pins the `Pillow` and `numpy` versions the kit
is tested with. The scripts find `~/nextdaad-venv` on their own, so
activating it is optional; a `python3` on your PATH that already has
the packages is used first.

The video tuning window (`./vidtune.sh`) also needs PySide6. Install it
into the same venv, from inside the kit folder:

    ~/nextdaad-venv/bin/pip install -r lib/requirements-vidtune.txt

A minimal install may lack the system libraries Qt needs; on Debian
and Ubuntu, add them with:

    sudo apt install libgl1 libegl1 libxkbcommon0 libfontconfig1 libdbus-1-3 libglib2.0-0

Then build and play:

    chmod +x build.sh run.sh clean.sh externs.sh vidtune.sh debug.sh lib/ndrc tools/gfx2next/gfx2next   # only if your unzip dropped the execute bits
    ./build.sh
    ./run.sh

The shipped `CONFIG.BAT` has `RUN=0`, so a build does not start an
emulator. Set `RUN=1` in `CONFIG.local.BAT` to play the game after each
build; until CSpect is installed such a build ends with
`ERROR: CSpect not found` after the build succeeds.

On a fresh kit the first build makes the starter game; read
[Where your files go](first-game.md#where-your-files-go) before you start your own.

`build.sh`, `run.sh`, `clean.sh`, `externs.sh`, `vidtune.sh` and `debug.sh`
are the Linux names of the six `.BAT` launchers and take the same
arguments.

Two things differ from Windows:

- **File names are case-sensitive.** Use the names this manual shows:
  `IMAGES/`, `AUDIO/`, `VIDEO/`, `001.png`, `STARTER.DSF`, `FONT.CHR`.
  An `#include` or `#incbin` in your source must match the file's case
  exactly and use `/` between folders.
- **`CONFIG.BAT` keeps its name**, and so does `CONFIG.local.BAT`.
  They are plain settings files of `SET NAME=value` lines that the
  scripts read; nothing executes them. Paths in them may use `/`.

### Already have some of these?

Arkos Tracker, CSpect and ffmpeg are general-purpose tools you may well
have installed already, and there is no need for a second copy.
There is a directory setting per tool - `ARKOSDIR`, `CSPECTDIR`,
`FFMPEGDIR`, `GFXDIR`, `SJASMPLUSDIR`, `JNEXTDIR` - and each one you set in
`CONFIG.local.BAT` is used
instead of the folder under `TOOLSDIR`. Anything you leave blank still
comes from `TOOLSDIR`, so mixing the two is fine: keep the small stuff
in `tools\` and point the big installs wherever they already are.
Absolute paths, including ones with spaces, are fine:

    SET CSPECTDIR=C:\Emulators\CSpect
    SET ARKOSDIR=C:\Program Files\Arkos Tracker 3
    SET FFMPEGDIR=/usr/bin

Point each at the folder the tool was installed into. Arkos Tracker and
ffmpeg keep their programs in a subfolder (`tools\` and `bin\`); either
the install root or that subfolder is accepted. If you keep every tool
somewhere else, point `TOOLSDIR` at that folder instead.

## Learning DAAD itself

This manual covers what is specific to the Next: the kit, the build,
and how each condact behaves on this target. It does not teach the DAAD
language. For that:

- **The [DAAD Ready manual](https://www.ngpaws.com/daadready/doc_en.html)**
  covers the DSF source format, the condact set, the system flags and
  the symbol tables. It is the go-to reference to write your adventure against.
- **The original DAAD manual** is in the `Docs` folder of the
  [DAAD project](https://github.com/daad-adventure-writer/daad) (or a hardcopy is available [here](https://www.lulu.com/shop/tim-gilberts/aventuras-ad-daad/paperback/product-186692n7.html)), it is
  the fuller treatment of the language, worth reading once you know your
  way around the DAAD Ready manual.

The kit compiles your DSF with its own bundled
`NDRC` (Next DAAD Reborn Compiler). If a `CONFIG.local.BAT` from an older kit still sets `DAADDIR` or
`DRCDIR`, it is safe to delete those lines - neither setting is read
any more since it migrated from DRC to NDRC.

## Setting up an editor

Any text editor can write a `.DSF` file, but a few tools make the job
easier:

- **[VS Code](https://code.visualstudio.com/)** is a good general-purpose
  editor for DAAD source - free, cross-platform, and with an extension
  marketplace covering the two tools below.
- **[DAAD-DSF](https://condact.xyz/daad-vs)** is a VS Code
  extension for the DSF source format: syntax highlighting for the
  condact set, messages and object definitions, plus checking that flags
  potential compiler and structural problems before you run a
  build. Install it from Github releases page in the repository
  above.
- **[git](https://git-scm.com/)** tracks changes to your source as you
  write it, giving you a history to fall back on and, if you keep it on
  GitHub or similar, a backup off your own machine. In VS Code's terminal 
  type `git init` initialise the tracking.

None of this is required - the build only reads the files described
below, however they were written.

For a step-by-step tutorial on setting up a dev environment, please 
see the [condact.xyz](https://condact.xyz/nextdaad/tutorials/dev-environment) website.
