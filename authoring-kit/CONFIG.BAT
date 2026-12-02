@echo off
REM ---- NextDAAD authoring kit configuration ----
REM Kit defaults. Do not edit: a kit update replaces this file. Select the
REM game in CONFIG.local.BAT (SET GAME=MYGAME builds MYGAME\MYGAME.DSF);
REM blank auto-detects when exactly one game folder is present. Per-game
REM settings go in <GAME>\<GAME>.CFG and machine settings in
REM CONFIG.local.BAT; copy only the lines you change.
SET GAME=

REM 1 = ZX0-compress location graphics (smaller, uses the interpreter depack
REM path); 0 = raw NX2/NXI. Default is raw.
SET COMPRESS=0

REM 1 = launch the emulator (see EMULATOR) after a successful build; 0 = build only.
SET RUN=0

REM Text columns your game is authored for: blank = 80 (the default), or 40
REM for the double-width 40-column mode. Sets the compiler's COLS symbol
REM (ndrc -cols). The interpreter still boots at 80: a 40-column game must
REM issue GFX 1 18 in its init process - see docs\screen-and-text.html.
SET COLS=

REM DAAD database version: blank = 3 (the default), or 2 to compile a
REM version 2 database. Applies to the main game and every PART<n>\ - see
REM docs\daad-v3.html.
SET DAADVER=

REM Language of your game's text: blank = EN (the default), or ES, DE, FR,
REM PT. ES and PT give Spanish object names and the @ escape; applies to
REM the main game and every PART<n>\ - see docs\first-game.html.
SET DAADLANG=

REM Location of the toolchain (gfx2next, Arkos tools, CSpect). Install the
REM tools into this folder - see tools\README.txt.
SET TOOLSDIR=tools

REM ---------------------------------------------------------------------
REM WHERE EACH TOOL LIVES
REM
REM Leave these BLANK and each falls under TOOLSDIR above, which is the
REM simple layout: one folder, everything in it, nothing to configure.
REM
REM Set one to point somewhere else if you ALREADY have that tool
REM installed - Arkos Tracker, CSpect, ffmpeg and sjasmplus are
REM general-purpose and are commonly already on the machine. That saves
REM keeping a second copy in sync. Absolute paths are fine:
REM
REM   SET CSPECTDIR=C:\Emulators\CSpect
REM   SET ARKOSDIR=C:\Program Files\Arkos Tracker 3
REM   SET FFMPEGDIR=C:\ffmpeg
REM
REM Point at the folder the tool was installed into. For Arkos Tracker
REM and ffmpeg, whose programs sit in a subfolder (tools\ and bin\), the
REM install root and that subfolder are both accepted.
REM
REM Leave them blank here even if you move TOOLSDIR: CONFIG.local.BAT is
REM read after this file, so a path set there wins.
REM ---------------------------------------------------------------------

REM Gfx2Next - PNG to Layer 2 picture conversion.
SET GFXDIR=

REM Arkos Tracker 3 - SongToAky, SongToSoundEffects, SongToYm.
SET ARKOSDIR=

REM CSpect - the emulator BUILD.BAT and RUN.BAT launch.
SET CSPECTDIR=

REM Linux only: the program that runs CSpect.exe (default mono). Ignored on Windows.
SET CSPECTCMD=

REM The emulator RUN launches: cspect (the default) or jnext. No jNext
REM release runs a core 3.03.03 game yet - see docs\testing.html
REM "Running in jNext".
SET EMULATOR=

REM jNext - folder holding jnext.exe (Windows). Linux: blank finds jnext on PATH.
SET JNEXTDIR=

REM The SD-card image jNext downloaded on its first run. Blank = jNext's
REM own copy in your home folder. The kit copies it and never changes it.
SET JNEXTIMG=

REM ffmpeg - reads your .mp4 cutscene sources.
SET FFMPEGDIR=

REM sjasmplus - Z80 assembler. Needed ONLY to rebuild an extern or build a
REM subset binary with EXTERNS.BAT; not needed to build a game.
SET SJASMPLUSDIR=

REM NextDAW - only for MUSIC NDR in an intro script. Your own licensed copy
REM (the runtime player cannot be downloaded or redistributed); point at the
REM folder holding RuntimePlayer\.
SET NEXTDAWDIR=

REM videnc and vidtune - shipped with the kit as one folder; you should not
REM need this. Keep the folder whole: both exes run from its _internal\.
SET VIDTOOLSDIR=

REM The compiler version this kit was tested against lives in
REM lib\toolversions.txt. Set NDRCVER here only with a matching NDRC override.
REM SET NDRCVER=

REM Blank means lib\ndrc.exe - set to use a different ndrc build, and set NDRCVER above to match.
REM SET NDRC=

REM The pre-built interpreter to ship in RELEASE\ as nextdaad.nex.
SET NEXFILE=nextdaad.nex

REM The pre-built loader intro launcher, staged as RELEASE\<GAME>.NEX when
REM INTRO.TXT exists - see docs\intro.html.
SET INTRONEX=intro.nex

REM NXV v2 video shape for VIDEO\NNN.mp4 encoding (lib\videnc). Blank = full
REM (320x256 full-screen). Set a preset - full, 16:9, scope, classic,
REM classic-wide - or an explicit WIDTHxHEIGHT (width 4-320 in steps of 4,
REM height 1-256, e.g. 320x150), or a bare display-aspect number (e.g. 2.35)
REM for a derived free height at 320 wide. Smaller shapes keep up better on
REM either route - see docs\video.html for which shape a clip wants.
REM classic, classic-wide and 256x1-192 are encoded uncompressed.
SET VIDASPECT=

REM Frames per second for encoded cutscenes. Blank = 25 for a compressed
REM clip; an uncompressed clip takes the fastest steady rate up to 25 that
REM its shape keeps. Set, the rate is never changed: a clip with no route
REM stays compressed at it, or goes uncompressed only where its shape keeps
REM it; kept compressed, it warns where, with no rate set, it would have
REM gone uncompressed.
REM A --direct clip whose shape cannot keep it is refused. Audio floor: 10.17
REM or more, so 12.5 is available with sound (see docs\video.html).
SET VIDFPS=

REM Extra videnc options applied to every encode (e.g.
REM --dither 0.3 to soften the blue-noise dither below its 0.5 default; a
REM lower dither also keeps more compressed frames on time).
REM --prefilter (off by default) is the one to try on a grainy or noisy
REM source: it denoises lightly before scaling, trading a little texture
REM for fewer changed pixels on the compressed route.
REM The route: --compressed or --direct (uncompressed). With neither, the
REM kit default: compressed, uncompressed where that plays more frames a
REM second or compressed shows under 10 in 100 frames on time (the build
REM prints a note).
REM A clip's own VIDOPTS_NNN wins over VIDOPTS for that clip, the route
REM included: --compressed here and --direct in VIDOPTS_NNN gives that
REM clip the uncompressed route. Except: --compressed in VIDOPTS_NNN with a
REM 256-wide shape of 192 lines or fewer from VIDASPECT or VIDOPTS stops
REM the build; give that clip its own 320-wide --shape.
REM Options of the old compressed format (--tile-slack, --stream-budget,
REM --budget-target, --byte-cap, --kf-cadence, --no-merge) are dropped
REM with a notice.
REM Recommended settings per kind of clip: docs\video.html "The presets".
REM Full list: docs\reference\video-format.html, or run the encoder with --help.
SET VIDOPTS=

REM Per-video overrides: VIDOPTS_NNN (3-digit video number) appends options
REM for that video only, after VIDOPTS, and wins over it - including for
REM the shape, whichever of --shape/--width/--aspect you set. The encode
REM pass echoes each VIDOPTS_NNN it applies. Set them in <GAME>\<GAME>.CFG;
REM vidtune saves its per-video overrides there, which wins over this file
REM (STARTER\STARTER.CFG holds worked examples for the demo clips).
REM How clips play and what memory they take: docs\video.html
REM "How a clip plays" and "Memory".
