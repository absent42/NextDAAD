# What changed

Changes an author can see. If a release changed how your
game behaves, how it builds, or what the kit gives you, it is here.

## Unreleased

- **The manual is reorganised.** It starts at
  [Getting started](getting-started.md) (`docs\getting-started.html`),
  and [Index](index.md) lists every page A to Z. Each fact now has one
  home, and new reference pages gather what was spread across many:
  [Condacts on the Next](reference/condacts.md) (every `GFX`, `SFX`,
  `MOUSE` and `EXTERN` value), [Flags](reference/flags.md),
  [What survives what](reference/persistence.md),
  [Messages and errors](reference/messages.md) and an at-a-glance table
  in [Limits](reference/limits.md). The old Getting started guide is split
  into Installing, Your first game, Configuration, Testing and Updating;
  Graphics into Pictures, Screen and text, and Picture effects; Externs
  into Ready-made externs and Writing your own extern. Platform notes and
  Known differences are one page, [Porting](porting.md), and Video
  delivery is part of [Video](video.md). Every old page address still
  opens, with links to where its contents now live.
- **`DAADVER` setting.** `SET DAADVER=2` in your game's `<GAME>.CFG`
  compiles a version 2 database, for the main game and every part.
  Blank, or `3`, is the default version 3. It replaces editing
  `lib\build.ps1`, which a kit update undid. See
  [DAAD V3](daad-v3.md#compiling-version-2-instead).
- **`DAADLANG` setting.** `SET DAADLANG=ES` (or `PT`) in your game's
  `<GAME>.CFG` compiles a Spanish database, for the main game and every
  part: the `@` escape and article handling in substituted object names
  follow the Spanish rules. The kit used to compile every game as
  English. Blank is `EN`; `DE` and `FR` are accepted and behave as `EN`.
  See [Configuration](configuration.md).
- **Spanish articles and enclitic pronouns.** In a Spanish database a
  substituted name replaces its article as Uto's PC interpreter does
  ("un palo" gives "el palo", "una caja" "la caja"; `@` gives "El palo"),
  and English articles are no longer removed there. Verbs carrying a
  pronoun (`COGELO`, `DEJALA`) refer to the last noun, flag 53 bit 2
  keeps verbs 240 and above out of it, and pronoun words are ignored.
  `@` no longer capitalises a name that has no article. See
  [Spanish databases](porting.md#spanish-databases).
- **A build no longer starts the emulator.** The shipped `CONFIG.BAT`
  now has `RUN=0`: `BUILD.BAT` builds and stops, and `RUN.BAT` plays the
  game. Add `SET RUN=1` to `CONFIG.local.BAT` to have each build start
  the emulator as before. See [Configuration](configuration.md).
- **NextDAAD needs core 3.03.03 or later.** An older core stops at start
  with `NextDAAD needs core 3.03.03 or later`. Update the core on
  real hardware (launched from the Browser or a `.nexload`, NextZXOS's loader
  shows `Your core is ..., but this file needs 003.003.003.` instead). In CSpect use 4.5.9.0 or later; `RUN.BAT` (or `run.sh` on Linux) warns about an
  older one. No jNext release supports core 3.03.03 yet, so jNext shows the
  core message or misbehaves and the run launcher warns; until that changes, video
  cutscenes play on real hardware only. See
  [Getting started](installing.md#what-you-need).
- **Extern API version 4.** `SVC_VERSION` returns 4, meaning the
  interpreter requires core 3.03.03. `xbn.inc` gains an `NRGET n` macro that
  reads Next register `n` (it needs core 3.03.03); an extern that uses it
  should check for API 4 first. The fade extern now requires API 4. See
  [Externs](externs.md#versioning).
- **Stereo samples, volume and pan.** A `NNN.WAV` sample can now be stereo
  (8-bit unsigned PCM, 3500 to 20000 Hz, even data length) and plays through
  both outputs. Four new sub-commands set each sample channel's volume
  (`SFX n 17`, `SFX n 18`) and pan (`SFX n 19`, `SFX n 20`); both work on
  mono and stereo files, persist across effects and reset at boot and on
  `SFX n 5`. 15625 Hz is the recommended rate for every sample. See
  [Audio](audio.md#volume-and-pan).
- **Video plays tear-free, on two routes.** Every clip the kit encodes
  now plays through three screens: each picture is drawn out of sight
  and shown only when complete. While a clip plays it takes 80K more
  memory for the third screen; if memory is short the game's picture
  cache is emptied first (pictures load again when next shown), and a
  clip that still cannot get the memory is skipped. Compressed clips
  store only what changed and play the full screen at up to 25 frames a
  second; a picture not ready in time is shown late or left out, never
  half drawn, and the sound is never affected. Uncompressed clips
  (`--direct`) play at a steady rate: the fastest the shape keeps up
  with (320x256 at 18.92 frames a second with stereo sound, 320x192 and
  smaller at 25), or your own `--fps` when the shape keeps it. Any
  width that is a multiple of 4 up to 320 is allowed, centred on the
  screen. Sound is stereo or mono on either route; mono buys frame
  rate. See [Video](video.md).
- **The build chooses the route.** A clip with no route of its own is
  encoded compressed, or uncompressed where that plays more frames a
  second or compressed would show fewer than 10 in 100 frames on time,
  with a note saying which and why. A rate you set with `--fps` or
  `VIDFPS` is never changed: such a clip goes uncompressed only where its
  shape keeps that rate, and otherwise stays compressed at it, with a
  warning where it would have gone uncompressed had no rate been set.
  `--compressed` or `--direct` chooses
  the route yourself, in `VIDOPTS` for a whole game or in a clip's
  `VIDOPTS_NNN`; a clip's own line wins over `VIDOPTS`, except that
  `--compressed` in a clip's line cannot override a 256-wide shape of
  192 lines or fewer set for the whole game (the build stops and says
  where each came from). See
  [Video](video.md#how-the-build-chooses-and-when-to-choose-yourself).
- **Your clips re-encode by themselves.** The next build re-encodes
  every clip with an `.mp4` beside it. Options of the old compressed
  format (`--tile-slack`, `--stream-budget` and the like) are dropped
  with a notice: take them out of your `.CFG`. A line saved from a beta
  tuner's "Long cutscene, 4:3" preset (`--shape classic --tile-slack
  0.5`) now builds uncompressed at 256x192 and 25 frames a second,
  which costs about 1.27 MB of card a second; for a long scene, pick
  the tuner's Long cutscene preset again, which stays compressed.
  Pre-encoded `.vid` files from earlier kits still play as before.
- **Video settings the build sets aside are named.** Each global value a
  clip's own `VIDOPTS_NNN` replaces gets a line in the build output
  (`001: its own --fps 25 replaces VIDFPS=16.67`), and the build warns
  about `VID` lines it would ignore: an unknown name, a clip number with
  no source, a line it cannot read, a name set twice. See
  [Video](video.md#the-builds-own-encode-settings).
- **`--width` on its own now sets the picture width** (4 to 320 in steps
  of 4), its height from the source's ratio, or from `VIDASPECT` in the
  build; before, it was ignored without `--aspect`. `--aspect` also
  takes a preset or `WIDTHxHEIGHT` name. Check any clip line with a
  bare `--width`.
- **Encoder options must be typed in full.** A shortened option, such
  as `--dith 0.3` for `--dither 0.3`, now stops the encode; write it out.
- **VIDTUNE 0.13.** A clip with no saved settings opens on Auto (kit
  default), which encodes exactly as the build will and then shows the
  route it took. The route menu has new compressed presets (Quiet
  scene, Long cutscene) beside the uncompressed ones; "Action at full
  rate, tall" (280x224) now has mono sound so it keeps 25 frames a
  second. Sound and colour hold settings work on both routes, and the
  size line shows what an uncompressed clip costs on the card. A notes
  line shows, before you encode, each global setting the clip's own
  settings replace, and the build's warnings about your video settings
  show above the clip list.
- **Video encodes are several times faster.** The encoded files are
  exactly the same as before, so nothing needs re-encoding.
- **Linux: video needs Python 3.11 or newer.** The kit's Python packages
  moved to Pillow 13, which needs Python 3.11; 3.10 no longer works.
  On Ubuntu 22.04, whose `python3` is 3.10, make the virtual environment
  with its `python3.11` package. Windows is unaffected: the shipped video
  tools need no Python. See [Linux setup](installing.md#linux-setup).
- **Fix: a looped sample lost its loop when another sample condact
  followed it in the same process entry.** `SFX n 12` or
  `SFX n 14` immediately followed by a play-once `SFX n 1`
  played the loop once, because the second condact overwrote the first
  one's loop flag before the start had been taken. The flag is now kept
  until the earlier start has gone.
- **Fix: a sample number replayed the previous part's sound.** After a
  part switch or a cross-part `LOAD`, `SFX n` of a number the last part
  had played reused that part's sample instead of the new part's own
  `PART<n>\NNN.WAV`. Each part now loads its own. See
  [What survives what](reference/persistence.md).
- **Fix: escapes in object text printed as characters.** #g, #t and the 
  other control escapes in an object text were drawn as glyphs instead of 
  acted on, in object listings and in _/@ substitution, so #g never selected 
  the upper charset there. They now behave as they do in message text.
- **Fix: QUIT and END waited with nothing on screen.** The question is now 
  followed on its own line by the SM33 prompt and the parser cursor, as the 
  original interpreters show it, and the reply is typed there instead of on 
  the next line. The cursor follows GFX n 22 to 26 (glyph, blink, colours) 
  like the input line's.

## 0.13.0 - 30 October 2026

- **DAAD databases up to 128K.** The kit now compiles with NextDAAD text format
  2. Every text is Huffman-coded over a dictionary of up to 383 tokens
  chosen from your own game, and the texts move out of the game logic
  into a text region of their own. Game logic and text each get 64K,
  so `GAME.DDB` can reach 131070 bytes; the 255 texts per table stay.
  The compiler prints both sizes after each build and names the budget
  that overflowed. A game with no repeated text compiles as before, in
  one 64K image. A format 2 `GAME.DDB` runs only on NextDAAD 0.13.0
  or later; other DAAD interpreters refuse it. See [Limits](reference/limits.md).
- **Faster text.** In text format 2 each token is found through an
  index instead of a search of the token table, so text prints faster:
  a full location description in Rabenstein prints in 27 ms against
  68 ms before (measured in CSpect). Small games get format 2 for the
  speed alone.
- **New error E5.** `NextDAAD: DDB text format - E5` means a text
  format 2 `GAME.DDB` is damaged or cut short, or, when the game prints
  an XMESSAGE, that the `0.XMB` beside it comes from a different build.
  Rebuild and copy both files again.
- **NDRC 0.4.0.** Duplicate texts within a table are stored once, and
  object texts are compressed too, so the same game compiles smaller.
- **Debugger.** The debugger window reads text format 2 games.

## 0.12.1 - 25 October 2026

- **Debugger.** `DEBUG.BAT` (Linux: `./debug.sh`) builds the selected
  game and starts CSpect with a debugger window beside it. Stop the game
  with `Break`, a `DEBUG` marker or a breakpoint, and step one condact at
  a time while the window shows the process stack, the condacts and your
  own `.DSF` lines, and the flags, objects, parser words and database. A
  breakpoint can be set on a source line, a process entry, a condact, a
  flag changing or reaching a value, an object moving, or a runtime
  error. Flags and objects can be changed while the game is stopped.
  Your breakpoints and watches are kept per game in `DEBUGGER.local.TXT`
  in the game's folder. It needs CSpect 4.0 or later, and every part of
  a multi-part game gets its own source map. Every build now prints a
  warning while the source contains `#debug`, because the markers it
  compiles in stay in the release; other DAAD interpreters read a marker
  as `NEWTEXT`. On Linux the debugger window cannot be closed. See
  Debugger.
- **CSpect on Linux runs kit games.** A game whose files are in `DATA\`
  now runs under CSpect on Linux, from `./run.sh` and `./debug.sh`.
  Before, it stopped at `E1` as it started, because CSpect under mono
  did not find the `DATA` folder. If you start CSpect by hand, end the
  `-mmc=` folder in `//`, as in `-mmc=RELEASE/MYGAME//`.
- **Loader intros run under CSpect.** A game with a loader intro no
  longer stops at `NextDAAD: DDB missing - E1` under CSpect, from
  `RUN.BAT` or `DEBUG.BAT`. The interpreter now looks for `GAME.DDB` in
  the folder it starts in before it tries `DATA\`.
- **Debugger clicks stay out of the game.** A click in the debugger
  window, such as on the `Source` tab, no longer reaches the game's
  mouse, so it does not end a loader intro or click in the game. The
  game's pointer stays put while the button is held and catches up in one
  step when it is released.

## 0.12.0 - 24 October 2026

- **Multi-game kit support.** Game folders and a `DATA\` folder on the 
  card. Each game now lives in its own folder in the kit, 
  `MYGAME\MYGAME.DSF` with its `IMAGES\`, `AUDIO\`, `VIDEO\` and other 
  files, and one kit holds any number of games. Choose the one to build 
  with `SET GAME=` in `CONFIG.local.BAT` (a sample, 
  `CONFIG.local.BAT.sample`, ships with the kit). A game's own settings 
  go in `MYGAME\MYGAME.CFG`, read after `CONFIG.BAT` and before 
  `CONFIG.local.BAT`; vidtune saves its `VIDOPTS_NNN` lines there. Each 
  game builds to `RELEASE\MYGAME\`, which holds only `MYGAME.NEX`, the 
  file you launch, and a `DATA\` folder with everything else. Save games 
  and the files externs write (`GAME.HPR`, `GAME.HST`, `TRANS.TXT`) 
  land in `DATA\` too. Copy the contents of `RELEASE\` to the card root 
  and each game gets its own folder. `RUN.BAT` runs the selected game, 
  `CLEAN.BAT` empties only its folder, and `EXTERNS.BAT` writes 
  `GAME.XBN` into its game folder. The starter game moves into 
  `STARTER\`, which every kit update replaces: copy it to your own game 
  folder before you write a game. Games built by older kits, with every 
  file loose at the card root, still run. **Moving from v0.11:** unzip 
  0.12.0 into a new folder rather than over your old kit, and follow 
  Getting started, "Moving from v0.11.x or below to v0.12.0".
- **Positioned pictures.** A numbered PNG with an `IMAGES\NNN.txt` sidecar
  builds as `NNN.NX3`: fixed at `at=X,Y` in pixels or floating in the
  current text window with `at=window`, any size that fits, drawing only
  its own rectangle and applying only its `palette=F-L` range. Plain
  pictures draw as before. A game that uses positioned pictures must
  keep to one Layer 2 mode (the build fails on a 320/256 mix; the title
  does not count); a game without them builds as before. Any `.txt` in
  `IMAGES\` with a digit in its name now needs a PNG of the same name.
  `GFX x 8` / `GFX y 15` place the next
  `DISPLAY 0` at `x*8`,`y` instead, `GFX n 27` cancels, `GFX n 7` clears
  both Layer 2 surfaces. The format is documented in the
  picture-format reference so converters can write NX3 files directly. See Graphics, "Positioned pictures".
- **Instant fades, for fading up after a video.** In `externs/fade`,
  setting flag 241 to 255 makes `EXTERN c 40` and `EXTERN 0 41` take
  effect at once: the colour or the picture is on screen before the
  call returns, and flag 240 already reads 1. Fade to black instantly
  before playing a video clip and the clip returns to a black screen,
  ready for `EXTERN 0 41` to fade the picture up - no visible fade-out
  first. Set flag 241 back to a timed value before the fade-in. Timed
  fades now go up to 254 frames per step. The extern's `README.md`
  now also explains both of its flags.
- **Run in jNext.** `SET EMULATOR=jnext` makes `RUN.BAT` / `run.sh` (and
  `RUN=1` builds) start the game in the jNext emulator instead of
  CSpect. jNext plays video cutscenes and long streamed sounds, which
  CSpect cannot. CSpect stays the default. See Getting started,
  "Running in jNext".

## 0.11.1 - 29 September 2026

- **The Linux authoring kit** It builds the same bytes as the
  Windows kit from the same inputs, with the same ffmpeg build for video
  and PCM audio. The Getting Started guide gains a Linux setup section.
  `CONFIG.BAT` gains `CSPECTCMD`, the program that runs `CSpect.exe`
  on Linux (default `mono`).
- **A skill for AI assistants writing games.** The kit ships a second
  agent skill, `.agents\skills\daad-game-authoring\`, covering DSF
  source, the standard process tables, NextDAAD's extras and the build.
  The skills folder is renamed from `.agent` to `.agents`, and a new
  `AGENTS.md` at the kit root points assistants at both skills.
- **Kit build steps moved into scripts.** `BUILD.BAT`, `RUN.BAT` and
  `CLEAN.BAT` still work the same way from the command line; the
  separate `.BAT` files they used to call are gone, replaced by shared
  scripts. A customised copy of one of those old files no longer has
  any effect.
- **Tool settings come only from `CONFIG.BAT`.** Set your tool paths
  and versions in `CONFIG.BAT` or `CONFIG.local.BAT`. Setting `NDRC`
  or `NDRCVER` as an environment variable is no longer read; move
  that setting into `CONFIG.local.BAT`.
- **The loader intro's music check** It now looks at the
  `MUSIC` line in `INTRO.TXT` to decide whether a music tool is
  needed; before, it checked the wrong line and rarely ran.
- **A crashing DAAD compiler now stops the build.** Previously a
  compiler crash on Windows could slip through unnoticed and the
  build would carry on as if nothing had gone wrong.
- **VIDTUNE reads your local settings too.** VIDTUNE now reads
  `CONFIG.local.BAT` and honours an `FFMPEGDIR` setting, matching the
  main build.
- **Case-only name differences are caught early.** Two files in the
  kit folder whose names differ only by letter case are now refused
  with a clear message. An `#include` or `#incbin` whose name differs
  from the file on disk only by case, or which uses `\` between
  folders, prints a `WARNING` on Windows; both fail on Linux.
- **Kit folders need precise file times.** The build now refuses a kit
  folder on a filesystem that cannot keep precise file times - FAT,
  exFAT or a network share - because the incremental build relies on
  them to tell what has changed. Move the kit to a local NTFS drive.
- **`CONFIG.BAT` is read, not run.** The build scripts now read its
  `SET NAME=value` lines instead of running it with cmd, so a `%VAR%`
  reference in a value is no longer expanded; write the value out in
  full.
- **Output is unchanged.** Existing games build to the same bytes as
  before; only the interpreter, `nextdaad.nex`, differs, for the
  `DOALL` and streamed-music changes below.
- **`DOALL` now matches the original interpreter.** Flag 50 holds the
  location a `DOALL` is searching, not the object it has reached. The
  object on each pass is now the referenced object - flag 51, with its
  details in flags 54-59 - so `_` in a message and `HASAT` inside the
  loop refer to it. A game that read the object from flag 50 should
  read flag 51. See
  [Known differences](porting.md#flag-50-holds-the-doall-location-not-the-object).
- **Streamed music keeps all its voices.** After a sound effect, a
  `BEEP`, a stopped effect or a video, `.AYS` music now carries on as
  written. Before, some voices could stay silent or play a wrong note
  until the tune next changed them, and a tune that loops back to a
  point after its start could return with wrong notes.
- **Video cutscenes accept `.mkv` sources.** `VIDEO\NNN.mkv` works
  alongside `VIDEO\NNN.mp4`.
- **vidtune saves to `CONFIG.local.BAT`.** Per-video settings are saved
  there, so they survive kit updates. Existing `VIDOPTS_NNN` lines in
  `CONFIG.BAT` still apply and are overridden by the local file.

## 0.11.0 - 27 September 2026

- **Type ahead.** Keys pressed while the game is still printing,
  pausing or drawing are kept and appear at the next prompt, in order,
  up to fifteen of them. A quick tap is no longer lost, and a letter
  pressed while the previous one is still held is no longer dropped.
  The key that dismisses `More...`, `ANYKEY` or `GETKEY`, or that
  `INKEY` reports, is used up by that wait and is not typed, and so is
  anything typed before the wait began; anything you type after it is.
  In a game that polls `INKEY` every turn, keys typed before that poll
  do not carry over to the prompt. Two keys pressed within the same
  fiftieth of a second arrive in keyboard-matrix order, not typing
  order.
- **VIDTUNE zooms 1x to 5x.** The preview's single 2x button is now
  five zoom buttons beside Encoded, Flicker and Heatmap; keys `1` to `5`
  and the mouse wheel also change zoom, and the centre of the view
  stays put. A picture bigger than the pane scrolls: drag it to pan.
  Clicking the picture no longer switches Flicker - use Space.
- **Switching text width keeps your colours.** `GFX 1 18` and `GFX 0 18`
  now keep every window's `INK`, `PAPER` and `MODE`. The screen still
  clears and every window still goes back to full screen, but the
  cleared screen takes window 0's paper, so a blue screen stays blue.
  If your game relied on a switch to go back to white on black, issue
  `INK 7`, `PAPER 0` and `MODE 0` in each window you styled before the
  switch - the screen then clears black. See
  [40-column games](screen-and-text.md#40-column-games).
- **No version stamp at boot.** The interpreter no longer prints its
  version number and pauses for a second before the game starts; boot
  goes straight to the title, intro or first location.
- **Faster builds.** `BUILD.BAT` now converts or copies only the
  pictures, sprite sets, sounds, tunes and video that changed since the
  last build, and keeps the rest of `RELEASE\` as it is. A game with a
  hundred pictures rebuilds in a couple of seconds instead of over a
  minute. Removing a source still removes its file from `RELEASE\`.
  `CLEAN.BAT` forces everything to convert again. See
  [Getting started](first-game.md#build-and-run).
- **New extern: playername.** Asks for the player's name, keeps it with
  saved games and prints it back, and can test it against a message -
  for example a word that skips the introduction. Part of
  `externs\all\`. See [Externs](extern-collection.md#playername-the-players-name).
- **Your own externs in EXTERNS.BAT.** `EXTERNS.BAT fade ..\mymods\doors`
  builds one `GAME.XBN` from shipped modules and your own; name your
  module by its folder. The builder wires in its hooks and places its
  scratch RAM and saved state for you. See
  [Externs](externs.md#your-own-modules-in-a-subset).
- **Parser cursor.** `GFX n 22` to `GFX n 26` choose the cursor's glyph,
  blink and colours; the default inverse block is unchanged. Typing
  past what the input window can hold is now ignored instead of
  moving the line's start off the window. See [Graphics](screen-and-text.md#parser-cursor).
- **Process tables above 127.** `PROCESS n` and `REDO` now reach tables
  128 to 254. Before, a table number above 127 silently ran table
  n minus 128.
- **PUTIN and TAKEOUT messages.** The composite is now printed as
  system message 44, 45 or 52, the container's name and message 51
  with nothing added between them, as the original interpreters do.
  The template's messages carry their own trailing space, so the stock
  text reads "The hat is in the box." instead of "in the  box." with
  two spaces. If your messages 44, 45 or 52 have no trailing space,
  add one.
- **Failing externs and ISDONE.** An `EXTERN` that fails its entry
  (carry set) now behaves exactly like a failing built-in condition:
  an action that ran earlier in the same table keeps its done state,
  and the extern itself does not count as done. Before, the whole done
  state was cleared.
- **More... after short replies.** The page count now starts again
  each time the player types a command, as the original interpreters
  do. Before, a game with short replies paused with More... once a
  window-full of output had built up across turns.
- **Colour for externs.** A new service, `SVC_PAIR`, gives an extern
  the tilemap attribute for any ink and paper, the same way `INK` and
  `PAPER` resolve them. The XBN API version is now 3; every existing
  row is unchanged.
- **Fonts from the hoard of bitfonts.** `lib\fontconv.ps1` and the kit
  build now read monobit's `.yaff` and `.draw` text formats, so any 8x8
  character set from that collection drops in as `FONT.yaff` or
  `FONT.draw` and converts. A YAFF file declaring the ZX charset keeps
  its own pound and copyright signs. The fonts page now lists every
  format the converter reads and how to reach the rest through monobit.
  See [Fonts](fonts.md#other-font-formats).
- **Ticker extern.** `externs\ticker` now takes a row, column and
  width (fns 32-34), ink and paper (35-36), a typewriter or marquee
  mode (37) and a speed (38), all latched by the next `EXTERN n 30`.
  Arming clears the field first; `EXTERN 1 31` stops and clears. The
  defaults reproduce the old bottom-row ticker.
- **VIDTUNE bulk encode keeps your settings.** Encode All Stale used
  the settings saved in `CONFIG.BAT` and ignored changes you had not
  accepted, so a batch of newly tuned clips encoded at the defaults.
  The button, now Encode Stale + Edited, encodes each clip with the
  settings you gave it and saves them to `CONFIG.BAT` as Accept does.
  A clip with unsaved changes shows as `edited` in the clip list, and
  a new Revert button puts the open clip back to its saved settings.
  See [Video](video.md#encoding-by-hand).
- **Externs can read and drive the parser.** Four new services let your
  extern see the line the player typed this turn, read text still
  queued after "and", inject a line as if the player had typed it, and
  look up a word in your database's own vocabulary - enough to build a
  name-entry prompt, a password check, a command alias, or a
  walkthrough player that types for the player. See
  [Services](externs.md#services).
- **Externs can watch every line and every printed character.** A new
  XBN header format, 3, adds a line hook, called before each line is
  parsed, and an output hook, called on every character the game
  prints; either can be left unused. See
  [The line hook](externs.md#the-line-hook) and
  [The output hook](externs.md#the-output-hook).
- **A 128-byte extern state area now travels with your save.** `SAVE`,
  `LOAD`, `RAMSAVE` and `RAMLOAD` carry it the same way they carry your
  flags, so an extern no longer needs a flag of its own just to survive
  a `LOAD` - old saves still load, with the area zeroed. See
  [The extern state area](externs.md#the-extern-state-area).
- **New extern: transcript.** Records every command typed, and
  optionally everything the game prints, to a file on the card - a
  walkthrough recorder, or a bug report that writes itself. Not part of
  `externs\all\`: an output hook costs every game that loads it on every
  printed character, recording or not, so ship it standalone or in an
  `EXTERNS.BAT` subset instead. See
  [the extern collection](extern-collection.md#the-modules).
- **videnc and vidtune share one folder.** Both now live in
  `tools\vidtools\` and run from its `_internal\`, which halves the
  kit's download. `CONFIG.BAT`'s `VIDENCDIR` and `VIDTUNEDIR` become one
  setting, `VIDTOOLSDIR`. The old `tools\videnc\` and `tools\vidtune\`
  folders are no longer used and can be deleted. See
  [Video](video.md#encoding-by-hand).
- **Typed messages.** The ticker extern's new `EXTERN n 39` types
  message n at the cursor a letter at a time, wrapping words exactly as
  `MES` does. A new extern service, `SVC_FITWORD`, makes that possible
  for any extern.
- **Fixed: a rare crash or corruption in games using externs with a
  frame hook.** The interpreter could restore the wrong memory page
  after an extern or service call if a frame interrupt landed at
  exactly the wrong moment, occasionally running the wrong code next.
  That can no longer happen.
- **NDRC v0.2.2** - Entries that differ only in indirection no longer share one compiled
  body. Entry sharing ignored `@` on either parameter, so `MES @x` could
  run as `MES x` and `LET a @b` could lose its `INDIR` prefix. This
  reproduced a bug in the DRC reference that Uto fixed upstream in
  commit 71df4e5; output stays byte-identical to DRC.

## 0.10.0 - 18 September 2026

- **Loader intro.** A separate launcher, staged as `<GAME>.NEX`, plays a
  scripted slideshow with captions, a credits crawl and AKY, streamed
  AY, stereo sampled or NextDAW music before the game. See [Loader
  intro](intro.md).
- **Colour cycling and palette entries.** `GFX n 11` and `GFX n 12` cycle a
  run of Layer 2 palette entries on the frame interrupt, PC/DOS style,
  and `GFX n 9` and `GFX n 10` set and read one entry through flags. A cycle
  survives `RESTART` and video playback, stops on `LOAD`/`RAMLOAD`. See
  [Colour cycling and palette
  entries](picture-effects.md#colour-cycling-and-palette-entries).
- **The `#int` hook is suspended from a clip's arm point to its
  teardown.** Hook code no longer needs to poll `SVC_BUSY` bit 0 to
  keep a clip safe; a clip's own palette streaming is now protected by
  the suspend. `SVC_BUSY` bit 3 reports an armed cycle.
- **Optimisations.** The interpreter video player has been optimised 
  and the encoder updated to reflect that.
- **Uncompressed routes re-measured.** Action at full rate is now
  `256x167` (was `256x153`), and its wide framing `320x105`; `320x123`
  at 25 fps is refused, as it plays slow on real hardware. At 12.5 fps
  full-screen 320x256 still fits, and 320-wide letterbox heights go up
  to 247. See [Video](video.md) section 4.

## 0.9.0 - 3 September 2026

- **Animated sprites.** `GFX n 19`, `GFX f 20` and `GFX n 21` start and stop sprite
  sets packed by the kit from `IMAGES\SPRITES`; 8-bit and 4-bit sets,
  up to eight at once, cached after the first load. See
  [Animated sprites](sprites.md).
- **Externs speak XBN format 2.** The header is fourteen bytes now,
  with a version byte of 2 and four reserved bytes that must be
  zero; a version 1 `GAME.XBN` is rejected and the game plays with
  externs off - rebuild your extern against the current `xbn.inc`.
  See [XBN format](reference/xbn-format.md#header).
- **`EXTERN` is now a condition, not just an action.** A carry flag
  set on return fails the entry the way a failed `AT` or `PRESENT`
  does, and clears its done state; carry clear continues past it
  exactly as before. An `EXTERN` with no `GAME.XBN` loaded, the
  interpreter's reserved function codes, and `CALL` itself can never
  fail an entry this way. See
  [Condition semantics](externs.md#condition-semantics).
- **Five new services, and `SVC_VERSION` now reads 2.**
  `SVC_FRAMES`, `SVC_GETDATE`, `SVC_BUSY`, `SVC_PALREAD` and
  `SVC_WINDOW` join the table at `$BEC8`, which now marks the rows
  safe to call from the `#int` hook - `SVC_VERSION`, `SVC_RANDOM`,
  `SVC_FRAMES` and `SVC_BUSY`. The object count byte, `XBN_NUMOBJ`,
  is a frozen address at `$A900`. See
  [Services](externs.md#services).
- **The extern collection reworked for v2.** Every module returns a
  deliberate carry verdict; hints reports through carry alone now,
  so flag 243 is only fn 51's level count, never a status code.
  Clock and timer keep time from `SVC_FRAMES` deltas instead of
  counting their own invocations. Fade reads the staged palette back
  through `SVC_PALREAD` and holds the palette interlock before it
  writes. The ticker stays silent while a video clip owns the
  tilemap window and follows a `GFX n 18` width switch mid-message.
  `CALL` slots in a collection binary moved to `$C00E`. See
  [The extern collection](extern-collection.md#the-modules).
- **New: the `realtime` module.** Fns 66-69 and flags 238-239 read
  the Next's own clock for date and time fields, and keep a day
  stamp in `GAME.HST` beside the database so a game can tell how
  long it has been since the last visit. See
  [realtime - the wall clock and day stamps](extern-collection.md#realtime-the-wall-clock-and-day-stamps).
- **Toolkit grew fns 76-81 and 84.** A random-without-repeat picker,
  object queries by location, noun and extended attribute, total
  carried and worn weight as a 16-bit pair, and a print-target
  window that brackets its own output, so a status line no longer
  needs a `WINDOW` switch wrapped around it. See
  [toolkit - printing and 16-bit arithmetic](extern-collection.md#toolkit-printing-and-16-bit-arithmetic).
- **An agent skill for writing externs.** The kit ships one at
  `.agent\skills\xbn-extern-authoring\` for any AI coding assistant
  to load before writing an extern.
- **Fix: Sampled/AY mixing** - Sample audio played at the 
  same time as AY music no longer distorts

## 0.8.0 - 30 August 2026

- **A new 40-column text mode: fewer, wider columns, for a game that
  wants bigger glyphs at the cost of characters per line.** `GFX 1 18` switches
  the tilemap to 40x32 double-width text; `GFX 0 18` returns to the
  80x32 default. Switching is a clean slate - the screen clears, all 8
  windows reset to full screen at the new width, and a pending
  word-wrap fragment is discarded - so re-issue `WINAT`/`WINSIZE`
  afterwards if you use custom windows. The width is game-owned, the
  same way as the `GFX n 17` layer order: it survives `RESTART`,
  `LOAD`, `RAMLOAD` and a part switch, and a same-width call does
  nothing, so `GFX 1 18` in your init process is safe to issue
  unconditionally. Flags 29 and 62 are unaffected - they read 129 and
  144 in both widths, because graphics remain available at either
  width. The whole authoring pattern, including the Layer 2
  hole-cutting arithmetic at the new width, is in
  [40-column games](screen-and-text.md#40-column-games); the sub-command is
  in the [GFX reference](screen-and-text.md#layer-order-and-text-width). `MOUSE n 3`
  (`GETMS`)'s reported column clamps to 0-39 in 40-column mode instead
  of 0-79 - see [Mouse](mouse.md#mouse-sub-commands).
- **NDRC v0.2.1`-cols=40` or `-cols=80`** sets the compiler's exported
  `COLS` symbol to match the width your game runs at, so window and
  centring arithmetic written against `COLS` comes out right whichever
  width you chose. `-cols=80` is the default and matches the
  interpreter's boot width.
-  **NDRC v0.2.1** `-auto-tokens` option enabled: per-game text compression. Instead of
  DRC's fixed per-language token table, the compiler selects up to 128
  tokens from the compiling game's own text and encodes the text with
  an optimal parse. Compressed text measures 8-14% smaller than the
  builtin table across a corpus of real games.

## 0.7.4 - 28 August 2026

- **Streamlined toolkit with less dependencies.**
  The kit now builds your database with its own compiler [`NDRC`](https://github.com/absent42/NDRC) (Next DAAD Reborn Compiler). 
  NDRC v0.1 ships in `lib\ndrc.exe` and compiles the `NEXTDAAD` target
  byte-identical to the DRC reference pipeline it replaces - a single
  exe, no PHP, no separate front and back end. DAAD Ready, PHP and the
  NextDAAD DRC fork are no longer required to build a game with this
  kit. `NDRC` is a port of [DRC](https://github.com/Utodev/DRC) under GPL-3.0,
  credit to Uto. See [Getting started](getting-started.md).
- **`NEXTDAAD` compiles at its real 80x32 geometry.** A game that reads
  `COLS`/`ROWS` (or otherwise sizes a window off them) now gets the
  correct 80x32 figures; the compiler previously handed every target,
  NEXTDAAD included, the classic 42x25 defaults.
- **`#ifdef "bit8"` blocks now compile on `NEXTDAAD`.** They were
  silently skipped before. A game imported from an 8-bit target with
  `#ifdef "bit8"` sections now pulls that code in - check what is
  inside before rebuilding.
- **`#ifdef "NEXTDAAD"` can be used in DSF source to compile code that conditionally targets NextDAAD 
  game builds.**

## 0.7.3 - 19 August 2026

- **Text over an unmodified full-frame picture: put the text layer on
  top and let transparent paper decide where the art shows.** Until now
  the only way to mix text and a picture was to cut a hole in the
  artwork where the text would land, which welded each picture to one
  layout. `GFX 1 17` puts the text layer above the picture and `GFX 0
  17` restores the default; with the text on top, `PAPER 227` makes a
  cell's background transparent so the picture shows through it, and
  `INK 227` goes the other way and makes the glyph shapes themselves
  transparent - stencil letters with the artwork inside them. The same
  full-frame picture now serves any layout, and the layout can change
  at runtime. The order belongs to your game: boot starts at picture on
  top, and nothing in the interpreter changes it afterwards - it
  survives every picture operation, `RESTART`, `LOAD`, `RAMLOAD` and a
  part switch, so set it once and a player restoring a save comes back
  in the order you chose. `BORDER 227` stays an ordinary magenta - the
  border is final output and has no transparency to trigger. The whole
  recipe, including keeping text readable over busy art, is in
  [Text over a picture](screen-and-text.md#text-over-a-picture); the
  sub-command is in the [GFX reference](screen-and-text.md#layer-order-and-text-width).
- **`PAPER 11` and `INK 11` render bright magenta now, instead of
  punching holes.** Classic colour 11's hardware value happens to be
  the reserved transparency colour, so until now `PAPER 11` opened a
  hole in the text and `INK 11` printed invisible glyphs - with nothing
  on screen to explain why. Both are now nudged one green step, the
  same escape converted artwork already gets, so they render as a
  near-identical bright magenta. If an existing game of yours uses
  colour 11, it looks very slightly different and works, where before
  it was broken.
- **The mouse pointer survives picture draws.** Showing a picture used
  to switch the pointer's sprite off as a side effect, so a pointer
  shown with `MOUSE n 1` vanished at the next picture operation until
  something re-armed it. It stays on screen now, in either layer order.
- The near-magenta substitute for artwork that collides with the
  transparency colour moved from two blue steps down to one green step
  up, which is much closer to the authored colour on screen - and the
  same substitute everywhere, so a dodged colour now renders
  identically in stills and video. If a picture of yours leaned on the
  old substitute, it renders fractionally differently; nothing needs
  re-converting.
- **Fonts can be converted from PC, Linux and X11 formats now, not just
  ZX charsets.** `lib\fontconv.ps1` reads Windows `.fon` bitmap fonts,
  Linux console `.psf` and `.psfu`, X11 `.bdf`, and a raw glyph dump of
  any length with `-First` naming the character code its first glyph
  belongs to - alongside the 768-byte `.ch8` and the full 2048-byte
  table it already took. This is worth having because NextDAAD prints
  80 columns, where each pixel is half the physical width it has at 32
  and the two-pixel stems that read as bold on a Spectrum fill in;
  fonts drawn for 80-column displays have one-pixel stems and open
  counters and survive the transfer. A source whose ink needs more than
  an 8x8 cell is refused rather than squeezed - a squeezed descender is
  not worth reading. New options `-First`, `-Face` (which face of a
  `.fon` that holds several) and `-Slots` are all in
  [Fonts](fonts.md).
- **You can draw your own font and convert it with gfx2next.** Lay the
  glyphs out as 8 by 8 cells in an image editor and run
  `gfx2next -font MyFont.png FONT.spr`; a 96-glyph sheet covering
  characters 32 to 127 comes out at 768 bytes and needs nothing else.
  Use `-font` and not `-font-y`: both write a file of the same length,
  neither records which you used, and a `-font-y` file has its rows
  interleaved by a number that is not stored anywhere, so it cannot be
  put back in order. A `.spr` sheet keeps its own characters 96 and 127
  the same way a `.ch8` does.
- The build picks all of them up. A `FONT.ch8`, `.fon`, `.psf`,
  `.psfu`, `.bdf`, `.spr` or `.fnt` in the kit folder - or `FONT1.*` to
  `FONT9.*` - is converted for you, the way `FONT.ch8` already was. Two
  convertible sources for the same number is an error rather than a
  guess, and a ready-made `.CHR` still wins over both.
- **A converted font now fills glyphs 160 to 255 with a copy of its own
  32 to 127.** Those are the glyphs `GFX ON` and an upper-charset
  window print through, so a game using either used to print half a
  sentence in your font and half in the built-in one. A ready-made
  2048-byte `FONT.CHR` is still passed through untouched and keeps
  whatever you put at 160 to 255.
- Characters 96 and 127 are a pound sterling and a copyright sign here
  but a grave accent and a house on a PC, so a converted font takes
  those two from the built-in font. Only 96 can stay in the converted
  face, and only when the source declares itself OEM/CP437 and has a
  pound of its own at slot 156; 127 always comes from the built-in font,
  because CP437 has no copyright sign to lift from. A 768-byte classic
  ZX charset is exempt from both - it is the ZX charset by definition,
  so its own pound and copyright are kept in its own face. `-Slots
  Source` keeps the PC glyphs instead. Either way the output line names
  which of the three ran.

## 0.7.2 - 17 August 2026

- **Scene changes behind a fade: change the picture mid-fade, with no
  flash of the new image.** Two additions to `externs/fade` and two
  GFX sub-commands from the original DAAD set, working together. The
  fade snapshot is taken when you fade out, so changing the picture
  used to fade back up to the colours of a scene that was no longer
  there - `EXTERN 0 42` re-takes the snapshot for the new picture. And
  on real hardware the new image could still show a brief strip at
  full brightness between the fade out and the fade in - closed by
  `GFX 0 4`, which sends drawing to the back buffer so `PICTURE` /
  `DISPLAY 0` stages the new picture without showing anything, and
  `GFX 0 2`, which reveals it: surface, resolution and colours
  together. The screen holds the fade colour through the whole change
  and the new picture only ever appears through the fade. Order
  matters: `PICTURE` comes before `GFX 0 4`, so a dark room or missing
  picture cannot leave drawing stuck in the buffer. `EXTERN 0 43`
  blocks until the running fade finishes, replacing a flag-poll loop.
  The exact sequence is in the fade example's README and the
  [GFX reference](screen-and-text.md#layer-order-and-text-width). The example's prebuilt
  `GAME.XBN` is rebuilt again - copy it over yours.
- **Fixed: the fade example did not put a picture's colours back
  exactly.** Fading out and back left a slight colour cast - on a
  red-heavy photograph red and green returned exactly, but blue came
  back short, and any colour marked to sit in front of the other
  layers quietly lost that marking. Pictures are stored with more blue
  precision than the example was capturing. It now snapshots and
  restores the full colour, so a completed fade-in is bit for bit what
  you started with. If you use `examples/fade`, copy its rebuilt
  `GAME.XBN` over your old one - unlike the fix above, this one does
  need the new binary.
  
## 0.7.1 - 15 August 2026

- **Fixed: fetching more than one message from an extern corrupted the
  game.** `SVC_GETMSG` damaged the database's text compression tables
  whenever it decoded a compressed message, so a second fetch returned
  wrong text, ordinary game messages garbled, and the interpreter
  eventually stopped with `RD STACK - E9`. If your extern fetched one
  message per session you were safe - the shipped ticker example was -
  but anything more ambitious hit it.

## 0.7.0 - 14 August 2026

- **Your game can now run your own machine code.** Put a `GAME.XBN`
  binary next to `GAME.DDB` and the interpreter loads it at boot:
  `EXTERN` calls reach your code with the classic register contract,
  `CALL` jumps to any routine in it, and an optional hook in it runs
  once per frame at 50Hz - music-style timers, animations, effects.
  Assemble against the kit's `xbn.inc`; a bad or missing file simply
  means the game plays without externs. See [Externs](externs.md) for
  the whole story and [XBN format](reference/xbn-format.md) for the
  binary layout.
- **Ten interpreter services your code can call** - print through the
  game's own text windows, read and write files on the card, random
  numbers, and fetching any user message's text. They live at a fixed
  address that will never move between releases, so a compiled XBN
  keeps working on every future interpreter.
- **Two ready-to-run examples ship in the kit, binaries included.**
  Copy the prebuilt `GAME.XBN` from `examples/ticker` (a news-ticker
  that types a game message across the screen character by character)
  or `examples/fade` (fade the Layer 2 picture to any colour and back,
  with transparent regions correctly staying transparent throughout -
  changing the picture between the two halves needs 0.7.2, see above)
  next to your database and try them without assembling anything. Each folder's
  README shows the two or three DSF lines that drive it.
- **What externs cannot do**, so you are not surprised: parameters
  travel in the two EXTERN bytes and in flags (there is no inline data
  after the condact), the binary's memory is not saved into save games
  (keep durable state in flags), and `SFX` remains the interpreter's
  own audio system. The full list is in
  [Known differences](porting.md).

## 0.6.0 - 13 August 2026

- **The kit now builds NextDAAD-specific databases.** Your game is
  compiled for a new `NEXTDAAD` compiler target, which lifts the database
  ceiling from 31744 bytes to 64K - roughly twice the room for text,
  rooms and processes. Two consequences worth knowing:
  - The build needs one extra download, the NextDAAD DRC fork, into
    `tools\DRC\`. DAAD Ready is still required and still supplies the
    compiler front end and PHP. This is temporary: when a DAAD Ready
    release carries the new target, point `DRCDIR` in `CONFIG.BAT` at it
    and delete `tools\DRC`. See [Getting started](getting-started.md).
    Superseded in 0.7.4: the kit bundles its own compiler, `ndrc`, and
    neither DAAD Ready, PHP nor the DRC fork are needed to build any
    more.
  - A database built this way runs on NextDAAD only. It will not run on
    the ZX Spectrum interpreter DAAD Ready builds for the Next, and
    NextDAAD no longer loads databases built for those targets - it
    refuses them at boot with `DDB wrong machine - E4`. Rebuilding an
    existing game from its source is all that is needed.
- **`#classic` is refused.** That directive tells the compiler to  pad the token table and
  turning off the sharing of identical condact sequences. The build now stops and
  says so rather than spending your 64K on it.
- **Each tool can live in its own folder.** If you already have Arkos
  Tracker, CSpect or ffmpeg installed, you no longer need a second copy
  under `tools\`. `CONFIG.BAT` has a directory setting per tool -
  `DAADDIR`, `DRCDIR`, `GFXDIR`, `ARKOSDIR`, `CSPECTDIR`, `FFMPEGDIR` -
  and each one you set is used instead of the folder under `TOOLSDIR`.
  Leave them blank and nothing changes, so you can set only the ones you
  keep elsewhere. Arkos Tracker and ffmpeg accept either the install root
  or the subfolder their programs sit in. See
  [Getting started](getting-started.md). `DAADDIR` and `DRCDIR` are gone
  as of 0.7.4, along with the tools they pointed at; delete them from a
  `CONFIG.local.BAT` that still sets either.
- **Timing change:** `PAUSE`, `BEEP` and `XPLAY` durations come out about
  17% shorter than before. This is a change in DRC itself, not in
  NextDAAD - the compiler lowered the note-length base for this machine -
  and it arrives with any newer DRC. A game tuned to the old timings
  plays slightly quicker; adjust the values if it matters.

## 0.5.0 - 12 August 2026

- `INK n`, `PAPER n` and `BORDER n` now take any value from 0 to 255,
  not just 0 to 15. 0 to 15 are the classic Spectrum colours, unchanged;
  16 to 255 are the standard Next colour of that number, the same
  `RRRGGGBB` convention used for Layer 2 artwork. See
  [Colours](screen-and-text.md#colours) for the arithmetic and worked examples.
- `PAPER 8-15` now renders bright rather than folding to the dim hue,
  matching the Spectrum's own `BRIGHT` semantics more closely. A game
  that used those values expecting the old dim fold will look different.
- A `GAME.DDB` compiled for another computer - CPC, C64, MSX, PC and the
  rest - is now refused at boot with `NextDAAD: DDB wrong machine - E4`
  rather than loading and then behaving strangely. The kit compiles for
  the Spectrum already, so this only bites on a database that arrived
  from elsewhere. See [Getting started](getting-started.md) for the full
  list of boot messages.

## 0.4.0 - 10 August 2026

- Your game can change its text font while it runs. `GFX n 16` installs
  font n: 0 is the base font, and 1 to 9 are `FONT1.CHR` to `FONT9.CHR`
  in the kit folder. The whole screen restyles at once, including text
  already printed, because the hardware reads the glyph table live. A
  part switch reinstalls the base font, so re-select a numbered one
  after switching part. See [Fonts](fonts.md).
- `MOUSE n 5` (`POINTERMS`) now selects a pointer shape, where before
  the number did nothing. Shape 0 is the base pointer, and 1 to 9 are
  `POINTER1.SPR` to `POINTER9.SPR`. The hotspot you set with `MOUSE n 6`
  and `MOUSE n 7` is not disturbed by a shape change.
- The built-in mouse pointer is now a conventional arrow cursor. If
  your game ships no `POINTER.SPR`, `MOUSE 0 5` returns to it even
  after a numbered shape has been shown.
- A font or pointer file that is missing or the wrong size is ignored,
  as before: whatever is already installed stays and your game carries
  on.
- The build converts and stages the numbered files for you. Drop
  `IMAGES\POINTER1.png` to `POINTER9.png` in for pointer artwork, or a
  classic 768-byte `FONT1.ch8` to `FONT9.ch8` in the kit folder for
  fonts. A ready-made `.CHR` or `.SPR` still wins over a converted
  source of the same number.
- `lib\fontconv.ps1` takes a new `-Base` option so a second font can be
  padded against your own first font instead of the built-in one, which
  is how you keep custom glyphs across a font change.
- The build now stops with an error if a converted pointer is not
  exactly 256 bytes, rather than staging a file the interpreter would
  silently refuse. A 32x32 source is the usual cause; pointers are
  16x16.
- [Mouse](mouse.md) gains a section on exporting a pointer
  from a sprite editor, and why an export can be exactly the right size
  and still come out as a solid block of the wrong colour.
- Sound effects and samples can now play two at once. `SFX n 1` and
  `SFX n 2` pick a channel for you automatically, or you can reserve
  one outright with the new sub-commands `SFX n 11` to `SFX n 16`. See
  [Audio](audio.md) for the full two-channel picture, including how a
  channel gets taken over when both are busy.
- A sample's length is no longer limited by memory - files of any size
  now play, small ones from a fast fixed area and large ones streamed
  from the card. See [Audio](audio.md) for what changes at 24K and
  what a very large looping effect sounds like at its seam.
- 15625 Hz is now the recommended rate for new WAV samples, because it
  matches the hardware's own clock on most video modes. Existing
  samples at 16000 Hz keep working exactly as before - nothing needs
  re-exporting.

## 0.3.2 - 7 August 2026

- Location pictures can now have holes. Palette slot 255 is reserved:
  paint the Spectrum Next's standard transparency magenta into that slot
  and pixels drawn with it show the text layer through. If you do not
  want a hole, quantize your art to 255 colours (indices 0-254) instead
  and leave slot 255 unused - see [Graphics](graphics.md) for what the
  build warns about and what it cannot check.
- The screen no longer shows a white background before a game's first
  picture, or in any area a game has not painted.
- The kit's documentation is now a manual you read in a browser. Open
  `docs\index.html`. The old single-file guides are gone and their
  contents are spread across the pages that own each subject:
  `SETUP.md` across [Getting started](getting-started.md),
  [Graphics](graphics.md), [Audio](audio.md), [Video](video.md),
  [Fonts](fonts.md), [Mouse](mouse.md), [Colours](screen-and-text.md#colours),
  [Multi-part games](multi-part-games.md),
  [DAAD V3](daad-v3.md), [Limits](reference/limits.md) and
  [Video delivery](reference/video-delivery.md); `DIVERGENCES.md` across
  [Platform notes](porting.md),
  [Known differences](porting.md) and
  [DAAD V3](daad-v3.md); `VIDEO-PRESETS.md` into
  [Video](video.md); `NX2-FORMAT.md` into
  [Picture format](reference/picture-format.md); and the encoder's own
  readme into [Video format](reference/video-format.md).

## 0.3.1 - 4 August 2026

A compliance release. NextDAAD now runs real DAAD databases the way the
reference interpreters do across messages, object resolution, flags and
refusals, and it accepts DAAD version 3 databases, so the standard DAAD
Ready authoring path for this target works unmodified.

**Behaviour changes are the point of this release.** A game tuned around
any of the old behaviour below - the silent `GET`, the forced continuous
listing, the old random sequence, the old convertible-noun threshold -
plays differently now.

### Breaking: cutscene audio is always stereo

The --mono encoder option is gone. Mono cost more playback time than it
saved and made no audible difference against 8-bit sound. A mono source
still needs nothing from you; it is put on both channels automatically.

If a `CONFIG.BAT` still carries --mono in `VIDOPTS` or `VIDOPTS_NNN`,
the build now stops with an unrecognised-argument error. Delete the
option; nothing replaces it.

### DAAD V3

- Version 3 databases load and run, and the kit compiles `-v3` by
  default. A version 2 database behaves exactly as it did before.
- `XMES`, second-parameter indirection and `SETAT` are implemented, as
  are the version 3 flag 53 bits. `PAUSE 0` under version 3 means "wait
  for a key". `SYNONYM` no longer marks its entry done under version 3.
- An existing version 2 game needs three checks before you trust a
  version 3 build of it - see [DAAD V3](daad-v3.md).

### Objects and messages

- `GET`, `DROP`, `WEAR`, `REMOVE`, `PUTIN` and `TAKEOUT` print their
  success messages. The objects always moved; the player was simply
  never told. `GET ALL` and `DROP ALL` were completely silent.
- Refusal messages come out in the right order across the whole family,
  so the message that appears is the one that fits. A refusal now
  performs `NEWTEXT` and aborts the rest of a compound order, so
  `GET SWORD AND KILL ORC WITH IT` no longer attacks the orc when the
  sword was refused. `OK` deliberately does not abort.
- The AUTO- family tells "there is no such object anywhere" apart from
  "that word is not an object".
- `TAKEOUT` performs the weight check it never had.
- Object names are no longer article-stripped in listings. `LISTOBJ`,
  `LISTAT`, the inventory and `LOOK` print the text as authored - "a
  pair of dungarees", not "pair of dungarees".
- Substituting a name into a message removes only a leading "a ",
  "an ", "some " or "the ", and keeps any other first word, so "rusty
  sword" stays "rusty sword". A substituted name is also truncated at
  the first ".". See [Platform notes](porting.md).
- An object text with no space in it used to print nothing at all. It
  now prints.
- Abandoning a name part-way through no longer leaves the text that
  follows reading from the wrong place.
- `@` substitutes only in Spanish databases now, matching DAAD Ready's
  own escape table. In an English database `@` is an ordinary printable
  character, so a message containing `-@@-` prints `-@@-`; it used to
  eat any literal `@` an English message contained. In a Spanish
  database its capitalisation now actually happens.
- Extended object attributes are loaded in the right order. `HASAT` for
  attributes 0-7 was reading 8-15 and the other way round, which
  silently corrupted every attribute test in every game.
- A bare noun resolves against an object that carries an adjective, so
  `GET LAMP` finds a "QUAINT LAMP". A full adjective match still beats a
  partial one.
- Search priority is restored for the AUTO- family and `WHATO`. Every
  "carried" pass was really an "anywhere" pass, which could match
  objects that had never been created and let `AUTOT` take something out
  of a container the player was nowhere near.
- `WHATO` with no match clears flags 54-59 instead of leaving the
  previous object's data in them.
- `SWAP` is a raw exchange that no longer adjusts flag 1, and sets the
  referenced object. `COPYOO` sets the referenced object and does adjust
  flag 1.
- Zero-weight containers are magic bags: their contents no longer
  transmit weight.

### Listings and flow

- `LISTOBJ` and `LISTAT` honour flag 53 bit 6 - clear lists one object
  per line, set gives the continuous "a, b and c." form. The continuous
  form used to be forced. Flag 53 bit 7 is maintained on both paths, and
  an empty `LISTAT` prints SM53 alone.
- A listing no longer overwrites the referenced object.
- `ISDONE` and `ISNDONE` report everything done since the current
  process table was entered. `SKIP` and `REDO` no longer count.
- `PICTURE` and `MOVE` mark the process table done on every exit,
  including their failing ones. **One authoring pattern changes:** a
  `PROCESS` holding only a `MOVE`, tested afterwards with `ISNDONE` to
  print "I can't go in that direction", no longer prints it. Let `MOVE`
  gate the entry itself and put the message in the following entry,
  which reads the same everywhere.
- A `DOALL` that finds nothing performs `NEWTEXT` and `NOTDONE`; one
  that iterated and ran out still completes done.
- `EXIT n` with n non-zero restarts the game. It used to do nothing.
- `WINDOW n` out of range keeps the current window instead of falling
  back to window 0.
- An out-of-range location raises runtime error 1, not error 7.
- `RANDOM` and `CHANCE` use a real generator. The old one returned six
  distinct values in a repeating cycle of eight, and `CHANCE 50` fired
  62 per cent of the time. Any game that depended on the old sequence
  now differs.

### Parser and input

- `PARSE 1` re-parses the quoted section of the last order, so
  `SAY "..."` commands work - see [Platform notes](porting.md).
- `INPUT stream options` switches the active window for the input and
  restores it afterwards.
- `QUIT` and `END` read a whole line at the confirmation prompt, echoed
  live, and act on ENTER. They used to act on a single keypress.
- The convertible-noun threshold is 40, not 20. **Any noun numbered
  20-39 now acts as a command when typed on its own.**

### Flags

- Flag 29 reads 129 and flag 62 reads 144. Flag 29 was never written at
  all, so a game gating its artwork on `HASAT GMODE` drew nothing.
- Flags 37 and 52 start at 0 rather than 4 and 10. Set your own limits
  in your reset process with `ABILITY`, or `LET fMaxCarr` /
  `LET fStrength`. Every corpus game and the starter already do.
- Flag 61 is cleared whenever flag 60 is written.
- Saves made before this release still load, but they carry the old
  values of flags 29, 53 and 62. Start a fresh game to pick up the
  current ones.

### Audio

- `BEEP` plays the note and the length the compiler actually emitted.
  The two parameters were being read the wrong way round, so most
  authored `BEEP`s played a wrong note or were dropped. The tone ceiling
  is 238 rather than 222, which recovers the top eight semitones.
- Sampled sound effects no longer distort while a picture is drawn.
- Two AY music symptoms remain open: distortion when all nine channels
  are driven at once, and a tune restarting at a lower tone after
  `STOPM`.

### Video

- A clip can be up to 256 MB, lifted from 16 MB, and the encoder refuses
  an over-size clip at build time with a message naming the limit -
  it used to write a file the player then refused to open. See
  [Video](video.md) section 6 and
  [Video format](reference/video-format.md).
- Shapes replace the five fixed profiles: `full`, `16:9`, `scope`,
  `classic` and `classic-wide`, plus any explicit width by height and a
  free height derived from an aspect ratio. Whether a clip plays
  resident or streams is chosen for you; direct-serve is a separate
  per-clip opt-in (`--direct` in `VIDOPTS_NNN`).
- The mid-clip pause is gone, keyframes no longer hitch, and half-rate
  clips play at their true rate.
- Sources that are not 25 fps are retimed by blending rather than by
  dropping frames, which removes the motion stutter the old method
  caused. `--retime` selects the other methods.
- The frame-rate floor for sound is 10.17 fps, down from 24.4, so a
  12.5 fps encode of a demanding clip is a real option.
- Uncompressed playback reaches 256x153 at 25 fps, and full-screen
  320x256 at 12.5 fps.
- The streaming budget is derived per clip rather than guessed, and the
  encoder reports what it chose. The kit no longer ships per-clip budget
  values.
- New: `--prefilter` for grainy sources and `--tile-slack` for
  sustained motion. Removed: offset copy and cut approximation, neither
  of which improved the picture.
- Stale-picture recovery now works, so a screen that has drifted too far
  from the source is refreshed.
- A clip stored in exactly 32 fragments on the card was falsely refused.
  The real limits are 32 fragments for a resident clip and 8 for a
  streamed or direct one.
- A cutscene that fails to open now says why on screen instead of
  silently skipping.
- Video needs a 2MB Next. A 1MB machine has too small a memory pool to
  hold or stream clips reliably.

### The kit

- New `VIDTUNE.BAT`: pick a clip, preview a segment, change the shape,
  frame rate and dither, encode and accept - the settings are written
  into `VIDOPTS_NNN` in `CONFIG.BAT`, so the next build reproduces what
  you previewed. Ships ready to run.
- Location pictures draw slightly faster.
- The "!" glyph was redrawn to match the font's stroke and baseline.

## 0.2.0 - 23 July 2026

- Cutscene video: the native NXV format and a build step that encodes
  `VIDEO\NNN.mp4` for you and caches the result. Playback with
  `GFX n 13` and `GFX n 14`.
- `videnc.exe` ships with the kit, so no Python is needed to encode a
  cutscene. ffmpeg is the only extra download video authoring wants.
- AY music is parked during a cutscene and resumes after it.
- Deleting a source no longer leaves its converted file behind in
  `RELEASE\`. A tune or picture you remove from the kit folder is
  cleared out on the next build instead of lingering on the card.
- Keyboard fixes: the symbol-shift map was off by one from F onward, and
  CAPS+2 typed a literal 2 instead of toggling caps lock.
- Font fixes: a proper ampersand and pound sign in place of the euro
  sign and apostrophe the inherited font carried.

## 0.1.0 - 20 July 2026

First release: a DAAD interpreter for the ZX Spectrum Next, with Layer 2
location graphics, tilemap text, AY music and sound effects, sampled
sound, and the authoring kit that builds an SD card image from your DSF.
