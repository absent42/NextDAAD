# NextDAAD - ZX Spectrum Next DAAD text adventure interpreter

NextDAAD runs [DAAD](https://github.com/daad-adventure-writer/daad) text
adventures on the ZX Spectrum Next. Written in Z80 assembly using
the Next's extended instruction set.

In addition to the standard DAAD features it adds Layer 2 location pictures 
up to 320x256 in 8-bit colour, full-screen video cutscenes with sound, AY music and
sampled sound effects across the Turbo Sound Next's three chips and DACs,
40 and 80-column runtime switchable tilemap based text display with switchable fonts 
and paper/ink colours from the full ZX Next palette, mouse input, games that can 
span several databases with runtime switching, and DAAD databases up to 128KB in size.

An [authoring kit](#for-authors) ships alongside it, so writing a game
for NextDAAD means just editing your DSF source and double-clicking one batch 
file to compile it and assemble the assets.

A demo game ready to run on your ZX Spectrum Next can be downloaded [here](https://condact.xyz/games/nextdaad-demo).

**Downloads, documentation, and tutorials for NextDAAD can now be found on the [condact.xyz website](https://condact.xyz).**

<img src="demo/nextdaad.png" alt="NextDAAD" width="934">

NextDAAD


<img src="demo/nextdaad-40-column.png" alt="NextDAAD 40 column mode" width="934">

NextDAAD 40 column mode


<img src="demo/vidtune.png" alt="NextDAAD VidTune" width="934">

VidTune video encoder


<img src="demo/debugger.png" alt="NextDAAD debugger" width="934">

NextDAAD CSpect debugger


## Requirements

- A ZX Spectrum Next (or an emulator) with an SD card. Video
  cutscenes need 2MB of RAM. Cutscenes and sampled effects longer than
  24K stream from the card, so they need a real machine or jNext 1.1.87 or later - CSpect
  cannot play them. Everything else, including shorter effects, runs
  under either emulator.
- A DAAD DSF source file and game assets. The authoring kit builds the DAAD database 
  from source and converts your game assets for you.
- Windows or Linux, to run the automated build scripts of the authoring kit.

## Features

- **Location graphics** - 256x192 and 320x256 pictures in Layer 2's
  8-bit colour modes, each with its own palette, optionally
  ZX0-compressed, drawn through a bank-allocated cache and a
  double-buffered surface. Layer 2 graphics can be drawn in front of 
  or behind the text display, and at any X/Y point on the screen
- **80x32 or 40x32 text** - a tilemap based text driver with per-character 
  colour from the full ZX Next palette, with optional paper/ink transparency
- **Title screens** - a picture shown at boot over the theme music,
  needing no changes to your game
- **Video cutscenes** - NXV, NextDAAD's own delta-video format, played
  up to full screen with synchronised digitised audio, streamed
  from the card when a clip is too big to hold in RAM
- **AY music** - interrupt-driven Arkos playback over the Turbo Sound
  Next's three PSGs, resident or streamed from the card, with boot
  autoplay and the classic `BEEP` tone
- **Sound effects and samples** - Arkos AY effects, plus 8-bit WAV
  samples of any length via card streaming, on two concurrent DAC
  channels that auto-allocate with stealing or pin outright, looping
  ones resuming after a video
- **Animation** - The Spectrum Next's sprite layer can be used to add 
  animated aspects to location graphics, and layer 2 graphics can have 
  palette cycling
- **Custom fonts and pointers** - drop in a `FONT.CHR` or a
  `POINTER.SPR` and the interpreter picks them up at boot, and a game
  can switch between up to ten of each while it runs
- **Custom parser cursor** - modify the parser cursor colours, glyph 
  and blink speed
- **Mouse input** - Kempston mouse with a hardware sprite pointer
- **128KB databases** - DAAD game databases up to 128KB in size, split
  between 64KB for text and 64KB for game logic, with an additional
  64KB of XMESSAGE external message text
- **Huffman text compression** - Game text is stored using Huffman compression
  allowing for much more prose within a DAAD database
- **Multi-part games** - switch between databases at runtime with flags
  and objects intact, with per-part assets and saves that load from any
  part
- **Loader intro** - the authoring kit includes an optional loader 
  intro that can feature a layer 2 slideshow with wipes, scrolling text 
  credits, AY music, stereo digitised music, or NextDAW music
- **The Next's memory** - RAM detection and an 8K bank allocator across
  the extended memory map
- **DAAD engine** - all 128 condacts, the eight-window system, the
  vocabulary parser with multi-command sentences, the object model,
  `SAVE`/`LOAD` and `RAMSAVE` to the card, and the DDB text reader
- **EXTERN support and API** - load and run external machine code binaries up 
  to 16KB in size, either once or on an interrupt, passing flags, object 
  table, message text etc
- **CSpect debugger plugin** - Stop your game in the middle of a turn and 
  look inside it. You can step one condact at a time, stop automatically 
  when a flag changes or an object moves, and change flags and objects 
  while the game is stopped. It shows the lines of your own `.DSF` as 
  you step through them.
- Skills for AI assistants to aid in writing Z80 externs, and DAAD games

## For authors

`authoring-kit\` is a DAAD-Ready-style workflow. Drop in a `.DSF`, add
PNG artwork, Arkos music and MP4 cutscenes if you want them, and
double-click `BUILD.BAT`: it compiles the database, converts every
asset, and leaves a `RELEASE\` folder to copy straight onto an SD card. A
DSF source file is included with it showing examples of NextDAAD multimedia condact usage.

A **manual** covering the specifics of creating a game for NextDAAD is included with the authoring kit
[`authoring-kit\docs\getting-started.html`](authoring-kit/docs/getting-started.html) - or
you can read the same pages on GitHub from [`manual/getting-started.md`](manual/getting-started.md)

The kit ships a **collection of ready-made externs** in
`authoring-kit\externs\` - a text ticker, Layer 2 palette fades, an
SD-card hint book, an in-game clock, countdown timers, a real-time
clock reader, player name input/recall, transcripts for producing walkthoughs, 
and a toolkit of printing, arithmetic and object
queries - each as source plus a prebuilt binary, shipped prebuilt as
one combined `GAME.XBN`, no assembler needed. See
[`authoring-kit\externs\README.md`](authoring-kit/externs/README.md)
for the catalogue.

The DAAD compiler, [NDRC](https://condact.xyz/ndrc) (Next DAAD Reborn Compiler), ships built in, 
along with [Gfx2Next](https://www.rustypixels.uk/gfx2next/) for graphics conversion. The kit still needs a
few third-party tools it does not redistribute:

- [Arkos Tracker 3](https://www.julien-nevo.com/arkostracker/index.php/download/) - music and sound effects
- [CSpect](https://mdf200.itch.io/cspect) - emulator, to play the result
- [jNext](https://github.com/jorgegv/jnext) - optional second emulator
  (1.1.87 or later) that also plays video cutscenes and long streamed
  sounds.
- [ffmpeg](https://ffmpeg.org/) - only for encoding cutscene

Also included with the kit is VidEnc & VidTune, a encoder and UI app for fine-tuning video encodes and 
experimenting with different settings to get the best results for your videos.

**A packaged kit, holding only what an author needs, can be downloaded from the
[releases](https://github.com/absent42/NextDAAD/releases) page or the [condact.xyz website](https://condact.xyz/nextdaad).**

A companion app, [NextDither](https://condact.xyz/nextdither), for converting true-colour images to the layer 2 format spec for NextDAAD is available as a seperate download via itch.io

## Building the interpreter

If you wish to modify or build your own version of the interpreter rather than
using the pre-built version included in the authoring kit, the toolchain lives in
`tools\` and is not part of the repository:
[sjasmplus](https://github.com/z00m128/sjasmplus),
[CSpect](https://mdf200.itch.io/cspect),
[DeZog](https://github.com/maziac/DeZog),
[Gfx2Next](https://www.rustypixels.uk/gfx2next/).

```
powershell -File build.ps1            # debug build
powershell -File build.ps1 -Release   # release build
powershell -File build.ps1 -Kit       # authoring kit build
powershell -File build.ps1 -Run       # build, then launch CSpect (CSPECT_DIR, default
                                      # D:\ZXNextDev\cspect; needs 4.5.9.0 or later)
powershell -File build.ps1 -Clean
```

A debug build carries an on-screen diagnostic console and SLD data for
source-level debugging in DeZog. VS Code tasks wrap the same script.

`tests\build-tests.ps1` compiles the test databases and stages a card
folder for whichever leg you ask for - the condact suite, the fixtures,
or a full corpus game. Its switches are documented in the script itself.

`build.ps1 -Kit` assembles the authoring kit, which includes generating
`authoring-kit\docs\` from `manual\` with `scripts\build_manual.py`. Edit
the Markdown, never the generated HTML.

## Other DAAD projects

- [NDRC](https://github.com/absent42/NDRC) - Next DAAD Reborn Compiler
- [DAAD DSF](https://github.com/absent42/DAAD-DSF) - VS Code extension with DAAD map preview, compiler-parity diagnostics and syntax highlighting

## Acknowledgments

- [Tim Gilberts](http://www.gilsoft.co.uk/) for writing the original [DAAD](https://github.com/daad-adventure-writer/daad)
- [Andres Samudio](https://elviejoarchivero.com/) of Aventuras AD for contributing DAAD to the public domain
- [Uto](https://uto.speccy.org/) for creating [DRC](https://github.com/Utodev/DRC) and [DAAD Ready](https://github.com/Utodev/DAAD-Ready) which influenced a lot of this project
- NataliaPC for creating [MSX2DAAD](https://github.com/nataliapc/msx2daad) which inspired this project
- Julien Nevo for [ArkosTracker](https://www.julien-nevo.com/arkostracker/)
- em00k for [playwav32](https://github.com/em00k/playwav32) which informed the sample sound playback method
- Rusty Pixels for [Gfx2Next](https://www.rustypixels.uk/gfx2next/)
- Mike Dailly for [CSpect](https://mdf200.itch.io/cspect)
- Jorge Gonzalez Villalonga (ZXjogv) for [jNext](https://github.com/jorgegv/jnext)
- Cesar Hernandez Baño for [ZEsarUX](https://github.com/chernandezba/zesarux)
- z00m for [sjasmplus](https://github.com/z00m128/sjasmplus)
- Stefan Vogt for [The Curse of Rabenstein](https://github.com/ByteProject/Rabenstein) which was used during development testing
- tadaskay for the [mouse pointer sprite](https://tadaskay.itch.io/pixelated-cursors-16x16)

## Licence

MIT - see [LICENSE](LICENSE).

## Changelog

[CHANGELOG.md](CHANGELOG.md) records what changed in each version.

## Disclaimer

The development of NextDAAD is largely AI agent driven.
