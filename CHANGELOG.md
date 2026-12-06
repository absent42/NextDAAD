# Changelog

All notable changes to NextDAAD are recorded here.

## v0.14.0 - Unreleased

- **Core 3.03.03 or later required**: the interpreter checks NR $01/$0E
  first at boot and on an older core stops with a blue border and
  `NextDAAD needs core 3.03.03 or later`. `nextdaad.nex` and `intro.nex`
  carry core 3.3.3 in their NEX headers, so NextZXOS's loader refuses
  them on an older core before the interpreter runs. Constant Next
  register reads use the core 3.03.03 read-register instruction.
- **Drawing on the zxnDDMA blitter**: picture draws (full and
  positioned), Layer 2 clears, back-to-front surface copies and tilemap
  window scrolls are blitter transfers by physical address. The chunked
  DMA copy, row buffer bounce and slot 6 remaps they replaced are gone.
  The blitter flags are cleared at boot.
- **Extern API version 4**: `SVC_VERSION` returns 4 (interpreter requires
  core 3.03.03). `xbn.inc` adds an `NRGET n` macro that reads Next
  register `n`; an extern using it should check for API 4 first. The
  fade extern requires API 4: below it fn 40 sets flag 240 to 1 and
  fns 41-43 do nothing. Existing extern binaries are unchanged.
- **CSpect 4.5.9.0 minimum**: `RUN.BAT`/`run.sh` and `DEBUG.BAT`/
  `debug.sh` warn below CSpect 4.5.9.0 or when the version cannot be
  read; `build.ps1 -Run` refuses an older CSpect and uses `CSPECT_DIR`.
  With `EMULATOR=jnext` the run launcher warns that no jNext release
  supports core 3.03.03 yet, so video cutscenes play on real hardware
  only.
- **Debugger plugin 0.2.4**: implements `GetName` and `GetDescription`,
  required by CSpect 4.5's plugin interface.
- **Stereo samples, volume and pan**: a WAV sample may be stereo (8-bit
  unsigned PCM, 3500-20000 Hz, even data length) and plays on the left
  and right outputs. New SFX subs 17/18 set channel 1/2 volume and 19/20
  set channel 1/2 pan (0-255; defaults 255 and 128), working on mono and
  stereo files, persisting across effects and reset at boot and by
  SFX n 5. A pan change on a channel playing a centred mono file applies
  at its next start. 15625 Hz is recommended for every sample; stereo
  costs more CPU than mono. Subs 17-20 are NextDAAD extensions.
- **Tear-free video, sparse layout**: `videnc` writes one layout on
  both routes, the sparse layout (header flags $73; version byte stays
  2): a raw clip's header, then sections of sound followed by a kind
  byte - 0 full picture, 1 palette and full picture, 2 sparse picture
  (list sectors of skip/read ops against the screen being painted
  over), 3 no picture. The player paints over three Layer 2 screens and
  switches to each picture when it is complete; the third screen takes
  five banks (80K) from the pool while a clip plays. On a bank shortage
  at open the picture cache is emptied and the open retried; a picture
  staged for display is loaded again when next shown. A clip that still
  cannot open is skipped (silent in Release). Delta, old direct and
  raw ($13) clips still play; the encoder no longer writes them.
- **Compressed and uncompressed routes**: compressed (default) stores
  full pictures at scene changes and changed bytes after, at a nominal
  25 fps; the encoder walks the player's timeline (fitted on a KS3,
  core 3.03.03) and leaves out pictures that would be very late,
  reporting average rate, on-time share and frames left out. Sound auto:
  stereo when 90 in 100 frames are on time with it, else mono.
  Uncompressed (`--direct`) stores full pictures only, any width 4-320
  in steps of 4 by 1-256 lines, centred on the 320 screen (256x192
  sits where the 256 screen showed it): without `--fps` at the fastest
  steady rate up to 25 (320x256 18.92 stereo / 20.27 mono, 320x192 and
  smaller 25), with `--fps` at that rate or refused. A one-frame scene's
  picture is left out. A rate other than 25, 16.67 or 12.5 prints a note
  on uneven picture times. Card space and limits: Video page.
- **Route choice**: a clip without `--direct`, `--compressed` or
  `--sparse-hold` is encoded compressed, falling back to uncompressed
  where that plays more frames a second or compressed has under 10 in
  100 frames on time, with a note; a rate given with `--fps` or
  `VIDFPS` is never changed (uncompressed only where the shape keeps
  it, else compressed, warned where an untyped rate would have gone
  uncompressed). `--compressed` keeps a clip
  compressed (a warning where uncompressed would do better); `--direct`
  makes it uncompressed. A clip's own `VIDOPTS_NNN` route wins over
  `VIDOPTS`, except `--compressed` against a 256-wide global shape of
  192 lines or fewer, which stops the build naming where each came
  from. The build drops the delta-only options (`--tile-slack`,
  `--stream-budget`, `--budget-target`, `--byte-cap`, `--kf-cadence`,
  `--no-merge`) with a notice and encodes 256x1-192 shapes uncompressed.
  Encoder generation `sp5`: every cached encode re-encodes.
- **Settings named, not dropped**: the build names each global video
  value a clip's `VIDOPTS_NNN` replaces, and warns about unknown,
  unreadable, duplicated and source-less `VID` lines. A bare `--width`
  (4-320) now sets the width, its height from the source's ratio or the
  build's `VIDASPECT`; `--aspect` takes a preset or `WIDTHxHEIGHT`.
  Encoder options are no longer abbreviated. A rate above 25 warns as
  untested. A replaced source of another size re-encodes.
- **Kit default `RUN=0`**: the shipped `CONFIG.BAT` no longer starts
  the emulator after a build; `RUN=1` in `CONFIG.local.BAT` restores it.
- **vidtune 0.13**: clips with no saved settings open on Auto (kit
  default), encoding as the build does; the size line names the route
  an Auto encode took. Route menu: Auto, Action at full rate (wide,
  tall - 280x224 now mono at 25), Full-screen action (16:9 source,
  narrower), Quiet scene (continuous motion) and Long cutscene, the
  last two compressed. Sound and colour hold (`--sparse-hold`) on both
  routes; route notes and warnings show in amber. The preview decodes
  sparse clips. A notes line shows the build's set-aside lines for the
  open clip before encoding, and a saved line naming two routes; the
  build's config warnings show above the clip list.
- **Mono video sound**: a raw or sparse clip may carry one channel at
  15625 Hz (header channel count 1). The zxnDMA plays it to the DAC
  port $B3, both sides, leaving the CPU to the card read. Pitch is 0.4
  percent flat against stereo.
- **Fix: a looped sample lost its loop when another sample condact
  followed it in the same process entry.** The loop flag of a start
  still waiting for the next frame was overwritten by the next SFX
  condact's own value, so `SFX n 12` or `SFX n 14` immediately followed
  by a play-once `SFX n 1` played the loop once. The flag is now
  committed only after any earlier start has been taken.
- **Fix: escapes in object text printed as characters.** `#g`, `#t` and
  the other control escapes in an object text were drawn as glyphs
  instead of acted on, in object listings and in `_`/`@` substitution,
  so `#g` never selected the upper charset there. They now behave as
  they do in message text.
- **Fix: `QUIT` and `END` waited with nothing on screen.** The question
  is now followed on its own line by the SM33 prompt and the parser
  cursor, as the original interpreters show it, and the reply is typed
  there instead of on the next line. The cursor follows `GFX n 22` to
  `26` (glyph, blink, colours) like the input line's. DELETE removes the
  last character of the reply; it used to type a `0`.
- **Fix: a sample number replayed the previous part's sound.** After a
  part switch or a cross-part `LOAD`, `SFX n` of a number the last part
  had played reused that part's sample instead of the new part's own
  `PART<n>\NNN.WAV`. Each part now loads its own.
- **Video encodes are several times faster** and write exactly the same
  files.
- **Pillow 13.0.0, Python 3.11 minimum**: `lib\requirements.txt` pins
  Pillow 13.0.0 (fixes the security advisories against 12.0.0) and one
  numpy version; Pillow 13 needs Python 3.11, so the Linux setup asks
  for 3.11 and Ubuntu 22.04 builds its venv with `python3.11`. The
  frozen `videnc.exe` and `vidtune.exe` are rebuilt with Pillow 13.0.0;
  encoder output is byte-identical.

## v0.13.0 - 30/10/2026

- **Text format 2 in the kit**: `lib\build.ps1` compiles with NDRC
  `-nxtext`. A format 2 `GAME.DDB` is up to 64K of game logic followed
  by a text region of up to 64K (Huffman-coded texts, token dictionary
  of up to 383 entries), 131070 bytes in all; texts per table are
  unchanged. The build's file check is 131070 for a format 2 DDB
  (version byte bit 7) and 65535 for format 1, part DDBs the same.
  A format 2 `GAME.DDB` runs only on NextDAAD 0.13.0 or later; other
  DAAD interpreters refuse it.
- **Interpreter reads text format 2**: Huffman decode with an indexed
  token dictionary (nested entries), texts read from the text region in
  banks 16-23. Text prints faster: a full Rabenstein location
  description takes 27 ms against 68 ms in format 1 (CSpect).
- **New fatal E5** (`NextDAAD: DDB text format - E5`): a format 2 DDB
  whose text block or region fails its checks, or an XMESSAGE whose
  `0.XMB` lacks the "X2" header or carries another build's fingerprint.
- **Debugger plugin** reads the format 2 text region.
- **NDRC v0.4.0**: `-nxtext` text format 2 with the text region;
  duplicate texts shared within a table; object texts compressed under
  `-auto-tokens`.

## v0.12.1 25/10/2026

- **CSpect debugger in the kit**: `DEBUG.BAT` (Linux: `./debug.sh`)
  builds the selected game with source maps and starts CSpect 4.0 or
  later with a debugger window beside it. The plugin,
  `lib\NextDAADDebug.dll`, is installed into the CSpect folder on the
  first run and replaced when the kit's copy differs, unless the one
  installed is a newer version. Break, `DEBUG` markers and breakpoints
  stop the game; step one condact, one entry or out of a process while
  the window shows the process stack, the condacts, the flags, objects,
  parser words and database. The
  Source tab shows your own `.DSF` lines from the NDRC 0.3.0 source
  maps (`GAME.DSM`), and a click in its margin sets a line breakpoint.
  Every part of a multi-part game gets its own map, and a line
  breakpoint names its file, so it never fires in another part.
  Breakpoints and watches are kept per game in `DEBUGGER.local.TXT`.
  Every build warns while a source contains `#debug`, because the
  markers it compiles in stay in the release.
- **CSpect on Linux runs kit games**: a game whose files are in `DATA\`
  now runs under CSpect on Linux; before, it stopped at `E1` as it
  started. `run.sh` and `debug.sh` end the `-mmc=` card folder in `//`,
  because CSpect's esxDOS plugin under mono needs the second separator
  to change into `DATA`.
- **Loader intros run under CSpect**: a game with a loader intro no
  longer stops at "DDB missing - E1" under CSpect (`RUN.BAT`,
  `DEBUG.BAT`, Windows and Linux). The interpreter tries `GAME.DDB` in
  its start folder first and changes into `DATA\` only when it is not
  there; CSpect's esxDOS accepted the change into a missing `DATA\DATA`.
- **Debugger clicks kept off the Kempston mouse**: a press that starts
  in the debugger window no longer reaches the emulated mouse; until
  every button is released the plugin (0.2.3) answers port `$FADF` with
  no buttons and holds `$FBDF`/`$FFDF` at their values from before the
  press, so the game's pointer catches up in one step on the release.
  Clicking a tab no longer ends a loader intro.
- **NDRC v0.3.0**: adds source map output for CSPect debugger plugin.

## v0.12.0 24/10/2026

- **Multi-game kit support**: Game folders and a `DATA\` folder on the 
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
- **Positioned Layer 2 pictures (NX3)**: a picture drawn at a fixed X,Y or
  floating in the current text window, any size that fits, that changes
  only its own rectangle and applies only its own palette range.
  Plain NXI/NX2 pictures are unchanged. Files are NNN.NX3, NNN.NX3.ZX0
  or NNN.N3Z: a 16-byte header (placement, size, palette range) before
  the usual palette and pixels, probed after the plain shapes. A
  positioned picture in the other Layer 2 mode clears the screen and
  switches mode; drawn in GFX 4 buffer mode it stays hidden until
  GFX 0 or GFX 2.
- GFX n 7 clears both Layer 2 surfaces. GFX x 8 and GFX y 15 place the
  next DISPLAY 0 at x*8, y (positioned or plain picture); GFX n 27
  cancels, as does DISPLAY n with n other than 0. RESTART and LOAD do
  not cancel.
- kit: IMAGES\NNN.png with an NNN.txt sidecar (at=X,Y or at=window,
  palette=F-L or none, mode=256 or 320) builds NNN.NX3; unknown sidecar
  keys fail the build. Ready-made NX3 files are staged after a header
  check. A game with positioned pictures must use one Layer 2 mode (the
  title does not count); a game without them builds as before. A .txt
  in IMAGES\ with a digit in its name and no PNG of the same name fails
  the build. palcheck reports NX3 pixels outside the declared palette
  range.
- manual: Graphics gains "Positioned pictures"; the picture-format
  reference documents NX3 for converter writers; platform notes cover
  GFX 7, 8 and 15 on ported games.
- externs/fade: flag 241 = 255 makes `EXTERN c 40` and `EXTERN 0 41`
  instant - the end state is written before the call returns, flag 240
  is set and no steps run. An instant fade-out before a video clip
  means the clip's exit restores the solid colour, so the picture can
  fade up from black without a timed fade-out first. Timed fades now
  top out at 254 frames per step. README gains a Flags section and an
  instant-fade section; fade, all and kit-root GAME.XBN rebuilt.
- **Run in jNext.** `SET EMULATOR=jnext` makes `RUN.BAT` / `run.sh` (and
  `RUN=1` builds) start the game in the jNext emulator instead of
  CSpect. jNext plays video cutscenes and long streamed sounds, which
  CSpect cannot. CSpect stays the default. See Getting started,
  "Running in jNext".

## v0.11.1 29/09/2026

- kit: build orchestration moved from the .BAT files into
  lib\build.ps1, lib\run.ps1, lib\clean.ps1, lib\externs.ps1 and
  lib\vidtune.ps1; the .BAT files are launchers. lib\tools.bat and
  lib\*.bat stages removed.
- kit: CONFIG.BAT is read by the scripts (last value wins, quoted SET
  accepted); NDRCVER now lives in lib\toolversions.txt. An NDRC or
  NDRCVER set in the environment is no longer read; put it in
  CONFIG.local.BAT instead.
- kit: the loader intro's MUSIC tool check now reads the MUSIC line of
  INTRO.TXT; the old check read the script's first line, so it rarely
  ran.
- kit: a DAAD compiler that crashes now always fails the build;
  Windows crash codes are negative and slipped past the old check.
- vidtune: reads CONFIG.local.BAT and honours FFMPEGDIR.
- vidtune: per-video settings are saved to CONFIG.local.BAT, so they
  survive kit updates. Existing VIDOPTS_NNN lines in CONFIG.BAT still
  apply and are overridden by the local file.
- kit: two kit files whose names differ only by case are refused. An
  #include or #incbin whose name differs from the file on disk only by
  case, or which uses \ between folders, prints a WARNING on Windows
  (an ERROR on Linux, where it cannot be opened).
- kit: the build refuses a kit folder on a filesystem that cannot keep
  precise file times (FAT, exFAT, network shares): the incremental
  build compares them to find changed inputs.
- kit: CONFIG.BAT is read by the build scripts rather than run by cmd,
  so %VAR% references in it are no longer expanded.
- Outputs are unchanged: tests\kit-parity pins the RELEASE bytes
  against v0.11.0, apart from nextdaad.nex (the DOALL and AYS stream
  changes below).
- kit: new agent skill `daad-game-authoring` for AI assistants writing
  games: SKILL.md plus references for DSF source, condacts, flags and
  objects, process patterns, NextDAAD features, the kit workflow and
  pitfalls. Engine rules stated from src: any action except SKIP/REDO
  marks a table done (a pre-move entry ends NOTDONE), process 4 re-runs
  after every RESTART, the boot theme loops.
- kit: skills folder renamed `.agent` to `.agents` (xbn-extern-authoring
  moved with it); new `AGENTS.md` at the kit root names both skills.
  README.txt and the externs manual page point there.
- DOALL matches the original ZX interpreter: flag 50 holds the loop
  location (255 resolved to the player's location, set even when
  nothing is found) and is read back on every pass, where it held the
  object number. Each taken object sets the referenced object (flags
  51, 54-59); Noun1/Adjective1 are set before the ALL EXCEPT test.
  Nested DOALL still raises error 4.
- audio: streamed .AYS music keeps all its voices after an AY sound
  effect, a BEEP, a stopped effect or a video, and when it loops. Before,
  a voice could stay silent or play a wrong note until the tune next
  changed it. Existing .AYS files need no re-conversion. While an AY
  effect plays, the music on the first two AY chips is still silent.
- kit: the Linux authoring kit ships, building byte-identical output to
  the Windows kit from the same inputs, with the same ffmpeg build for
  video and PCM audio. Getting started gains a Linux setup section.
  CONFIG.BAT gains CSPECTCMD (Linux only, default mono) to name the
  program that runs CSpect.exe.
- video: VIDEO\NNN.mkv is accepted as a cutscene source alongside
  VIDEO\NNN.mp4.

## v0.11.0 - 27/09/2026

- Typeahead. The frame ISR (`kb_tick`, main.asm) reads the keyboard
  matrix once per frame and queues each press edge (matrix code plus
  shift bits, 16 slots); `kb_char` delivers queued presses before it
  polls live, so keys typed while a response prints, pauses or draws
  reach the next prompt, one-frame taps are kept, and a key pressed
  while another is held is no longer masked by scan order. `wait_key`,
  `wait_key_timeout`, `key_wait_char` and the Layer 2 screen exit flush
  the queue after their release wait; `INKEY` (on a hit) and the clip
  teardown wait one frame tick first (`kb_flush_frame`) so the press is
  queued before it is dropped. Presses inside one frame are queued in
  matrix-row order. The two-frame new-key settle moves from `kb_char`
  into the ISR (`KB_SETTLE` = 1: the newest entry takes live shift bits
  for one more frame, so a key is delivered two frame ticks after it is
  first seen, as before); the CAPS+2 lock toggle and the 35/5-frame
  autorepeat are unchanged. `kb_tick` runs its own `ei`/`di` bracket
  inside `im2_isr`, so the CTC sample feeders nest through it as they do
  through the audio path. Regression: `tests\typeahead_run.py` on the
  `-KbLog` lab (LONG now pauses 2.5 s). The DEBUG keystroke-log
  instrument used to diagnose the fault is removed.
- vidtune preview zoom 1x-5x: the 2x toggle becomes five exclusive
  zoom buttons in the mode row; keys 1-5 and the mouse wheel (one step
  per notch, touchpad deltas accumulated) also set zoom, keeping the
  view centre. The picture sits in a scroll area (`_ImageView`) that
  pans by drag once it outgrows the view. Clicking the picture no
  longer toggles Flicker; Space does. `tests/vidtune/test_gui_smoke.py`
  gains six tests; the pane-width floor test is measured under the
  theme. vidtune.exe rebuilt.
- GFX 18 keeps each window's display style across a width change:
  MODE, INK, PAPER and the cached attribute pairs survive in all 8
  windows; geometry, cursors and line counts still reset, and the
  cleared map takes window 0's attribute (paper 227 clears to
  transparent). `tm_width_apply` is split: resident `tm_width_core`
  sets the width and fills from `tmAttr`; boot and `fatal()` keep the
  default clean slate through `tm_width_apply`; overlay2's
  `win_regeom` resets geometry only. The parser-cursor reset-site guard
  throws on a missing label. `tests/txt40.dsf` verbs
  COLR/COLB/MORE/SAME/TRNS/REKEY and headless check
  `tests/txt40_dump.py`. Kit interpreter and manual rebuilt.
- Version stamp is DEBUG-only. Release and kit builds no longer print
  `VERSION_STR` or hold for 50 frames at boot; the DEBUG build still
  shows it with its diagnostics. The Release `boot_banner` is removed
  and `main.asm` calls `txt_init` directly, keeping the early tilemap
  setup. `title_present` and `intro_present` (overlay2.asm), which
  only gated that print, are removed. Kit interpreter and manual
  rebuilt.
- New collection extern `playername` (fns 20-23): fn 20 captures the
  last typed line (SVC_GETLINE) as the player's name, trimmed, cut to
  16 characters, first letter capitalised; fn 21 prints it; fn 22
  passes while none is stored; fn 23 fails when it equals message p.
  The name is a fixed extern state claim at the top of the area,
  offsets 111-127. Collection state claims now grow down from the top
  (`XBN_STATE_TOP` in `xbnmod.inc`), so authors' own-module claims keep
  starting at offset 10 and are asserted against `XBN_STATE_TOP`. Wired
  into `all.asm`, the drift list and the kit-root `GAME.XBN`.
  `tests/extern.dsf` verbs XNMU/XNMA/XNMK/XNMP and emulator check
  `tests/xbn/namecheck.py`.
- `tests/audit-externs.ps1` validates format 3 headers as the loader
  does: version 2 or 3, bytes 10-13 zero only in v2, `lineEntry`/
  `outEntry` range-checked in v3, the end of a 16K image clamped to
  `$FFFF`. `all` and `transcript` now pass. New `-ExternsDir` and
  `tests/audit-externs-selftest.ps1` (crafted headers).
- EXTERNS.BAT combines an author's own XBN modules with the kit's. A
  module is a bare name (`externs\<name>\`) or a folder path, relative
  to the caller's directory; a path may not reuse a name from
  `externs\`. `lib\xbnbuild.ps1` scans each `MODULE` block for
  `ext`/`int`/`line`/`out` labels at column 0 and
  `SCRATCH_SIZE`/`STATE_SIZE` equates, replacing its fixed module and
  hook tables; a format 3 header gets `0` for a hook no module has.
  Declared claims are placed after the collection's by
  `xbnmod.inc`'s new `XBN_CLAIM_AT`/`XBN_CLAIMS`, with overflow
  asserts. An entry label or size equate sjasmplus defines outside the
  scanned file (an `INCLUDE`) is refused. `EXTERNS.BAT` re-quotes its
  arguments and takes its own folder once, so a trailing `\` and a
  quoted relative launch path both work. Paths are taken literally
  (`[` and `]` are not wildcards), `<folder>\<folder>.asm` names its
  folder, and a non-ASCII module path is refused up front. Errors print
  one `xbnbuild:` line. New
  `tests/xbnbuild-selftest.ps1`, fixtures `tests/xbn/usermods/`,
  emulator check `tests/xbn/hookshape.py`.
- PROCESS and REDO now reach process tables 128 to 254. The process
  list index was doubled in 8 bits, so a table number above 127 ran
  table n-128 instead. Both references and DRC/NDRC allow 255 tables.
  New differential fixture `tests/prochi.dsf` with
  `tests/parser/scripts/prochi/hi.json` pins it.
- PUTIN and TAKEOUT print SM44/45/52, the container name and SM51 with
  no inserted space, as the original ZX interpreters do. The DAAD Ready
  English template's messages carry their own trailing space, so the
  stock text now renders "in the box." instead of "in the  box.".
  `tests/condacts.dsf` adopts the template's trailing spaces; new
  fixture `tests/putinsp.dsf`.
- XBN: a forwarded extern that fails its entry (carry set) now leaves
  the done state as a failed built-in condition would. An action that
  ran earlier in the table keeps its done stamp; the extern itself does
  not count as done. Previously the whole done state was cleared.
  `tests/extern.dsf` XCND re-pinned, XCNE added.
- GFX 22-26: parser cursor glyph, blink, ink, paper and reset. `GFX n
  22` sets the cursor's glyph tile (0 is the default inverse block; 1-255
  is a tile drawn raw with no charset shift); `GFX n 23` sets the blink
  half-period in frames (0 is steady); `GFX n 24` and `GFX n 25` set
  ink and paper independently, each resolved lazily through the
  tilemap pair allocator and cached, with pair_reclaim marking the
  cached pair; `GFX n 26` reverts to the window's own colours. All
  five are game-owned: they survive `RESTART`, `LOAD`, `RAMLOAD`, a
  part switch and a `GFX n 18` width switch, and are never saved.
- The character under a mid-line cursor now takes the window's
  charset shift, matching the echoed text instead of drawing
  unshifted.
- The input line is now capped to what the input window holds from
  the prompt (`min(127, W*H - startX - 1)`); previously a line longer
  than a one-row `INPUT` window moved the line's start off the window
  and drew the cursor outside it. A recalled line is cut to the same
  length.
- Pinned by `tests/cursor.dsf` (the -Cursor leg, byte-asserted), the
  ZEsarUX harness `tests/cursor_dump.py`, and build-tests'
  Assert-CursorStateWriters.
- Optimisation pass over the extern collection and the loader intro,
  with no change in behaviour anywhere. The fade extern streams its
  palette through `OUTINB` (its 8-bit burst halves, its 9-bit burst
  drops by a third); the hints keystream decodes a whole buffer per
  call instead of one byte per call; the toolkit reaches its fn codes
  through a jump table, indexes flags on the page-aligned base and
  walks the object table with a pointer instead of rebuilding each
  address; the timer indexes its slots the same way; realtime shifts
  through `BSRL`; and in the launcher the transition copies are
  unrolled, the palette interpolation keeps its operands in registers
  (a full sweep drops by about a third) and `str_len` scans with
  `CPIR`. Every module's `GAME.XBN` was rebuilt from its source; the
  combined collection binary is 9476 bytes. Old and new code were
  compared byte for byte wherever a routine's output is bytes.
- The loader intro's sample interrupt keeps its ring pointer in the
  main registers. Holding it in the alternate set, tried during the
  pass above, hung the PCM leg on hardware: esxDOS keeps state in
  those registers during a call and not merely across one, so the
  interrupt corrupted a card read while music played through a
  picture load.
- PARSE zeroes the More... line count in all 8 windows after fresh
  player input, on submit (after the flag 49 echo) and on timeout, as
  jDAAD, msx2daad and ZXDAAD128 do. Orders taken from the pending
  buffer do not reset it. Previously the count ran on across turns, so
  short replies paged once a window-full of output had built up. Pinned by
  `check_pager` in `tests/cursor_dump.py`.
- XBN: `SVC_PAIR` (row 15, `XBN_API+45`): B = paper, C = ink -> A =
  tilemap attribute, via the resident `pair_get`. `SVC_VERSION` returns
  3. `XBN_API_ROWS` 16. Fixture fn 42 / verb XPRB; XSVC expects 3.
- ticker: fns 32-38 (row, column, width, ink, paper, mode, speed), fn
  31 p=1 clears, arm clears the field, marquee once/loop, colour via
  SVC_PAIR gated on API 3; xbnmod.inc XBN_TILEMAP; verbs XTPS XTPR
  XTBD XTNR XTLA XTCO XTCD XTC0 XTMQ XTML XTMX XTMW; tickcheck.py.
- fontconv: reads monobit's YAFF and draw text formats (the
  hoard-of-bitfonts collection). `lib\fontfmt.ps1` gains Read-FontYaff
  (0x/decimal/0o codepoint labels, u+XXXX and 'A' labels below 128,
  shift-up and left-bearing placement against a shared baseline,
  `encoding:` naming the charset) and Read-FontDraw (hex label, `-`/`#`
  rows on or below the label line). Both are detected structurally by
  their row characters, draw first, since a bare hex label also reads
  as a YAFF decimal. A source declaring the ZX charset keeps its own 96
  and 127 like a 768-byte `.ch8`. BUILD.BAT auto-converts `FONT.yaff`
  and `FONT.draw`. `tests/fontconv-selftest.ps1` Y1-Y10 and D1-D3.
  Manual fonts page gains an "Other font formats" section listing every
  readable format and the monobit route.
- vidtune: Encode All Stale encoded every clip with its CONFIG.BAT
  settings, ignoring unaccepted per-clip edits, so a new clip tuned in
  the session encoded at the kit defaults. The queue now snapshots each
  clip's session settings, queues any clip whose settings differ from
  CONFIG.BAT, and on success writes its VIDOPTS_NNN line the way Accept
  does (shared `_save_vidopts`), so BUILD.BAT agrees. The button is
  renamed Encode Stale + Edited. The clip rail shows a new `edited`
  status (accent colour, outranks `stale`), refreshed on every panel
  edit. New Revert button drops the open clip's unsaved edits back to
  CONFIG.BAT. `tests/vidtune/test_gui_smoke.py` gains four tests.
  vidtune.exe rebuilt.
- XBN: rows 16-19, all API version 3 and append-only - `SVC_GETLINE`
  (`XBN_API+48`, out HL/BC = this turn's typed line, CF set = none
  submitted), `SVC_GETPENDING` (`+51`, out HL/BC = unconsumed
  conjunction remainder), `SVC_INJECT` (`+54`, in HL/A, queues a line
  for the next PARSE 0, replacing any pending order, refuses over 127
  chars or a second injection with nothing written), `SVC_VOCFIND`
  (`+57`, in HL, out D/E/CF, vocabulary lookup - foreground only, never
  from the output hook). `XBN_API_ROWS` 16 -> 20. Fixture fns 43-48,
  verbs XGLN XINJ XLIN XPND XSAV XINE XINL (rows 16-18), XVOC (row 19);
  fixture prompt pinned to SM2 by flag 42.
- XBN: format 3 header (version byte 3; offsets 10-11 lineEntry, 12-13
  outEntry, reusing format 2's reserved bytes - `XBN_HEADER3` /
  `XBN_BEGIN3`). The line hook runs on extSaved, before the echo and the
  parse; CF set consumes the line silently, no parse, no each-turn
  process, no turn advance. The output hook runs on its own cell
  (outSaved) once per printed character, reads the MMU through
  `nr_read`'s DI bracket, calls no service, and must preserve
  AF'/BC'/DE'/HL'. Collection chaining via xbnmod.inc's
  `XBN_LINE_ENTER`/`XBN_LINE_CALL`/`XBN_LINE_END` and `XBN_OUT_CALL`;
  every collection module needs an `int` entry even if it is only a
  `ret`. An older interpreter rejects a format 3 header and the game
  plays with externs off. Fixture verbs XHKZ XHKS XSWL; harness
  `-XbnBad` gains `line`, `rsv` now builds a format 2 header.
- XBN: extern state area at `XBN_STATE` (`$BF80`, 128 bytes, frozen).
  Save format v3 = v2 + one length byte (128) + the area; v1/v2 files
  load with it zeroed, a v3 save loads on an older interpreter with the
  extra bytes ignored. `RAMLOAD n` restores it unconditionally; zeroed
  at boot only, not on RESTART or a part switch. Claims chained off
  `xbnmod.inc`'s `XBN_STATE_FREE`; toolkit claims offsets 0-9 (picker
  pool size, 8-byte used bitmap, print target window) - fns 76 and 84
  no longer go stale across LOAD/RAMLOAD. A cross-part LOAD whose target
  part fails to load leaves the area restored while the flags are not.
  Fixture verbs XSTW XSTZ XSTR XLOD XRMS XRML XLD2, V2.SAV fixture.
- externs: transcript module (fns 90-94, no flags). fn 90
  `EXTERN mode 90` starts recording to TRANS.TXT, truncating it - mode
  bit 0: 1 full (typed lines + printed text), 0 input-only (replayable
  walkthrough); bit 1: 1 = no date stamp (skips SVC_GETDATE, which some
  emulators hang on). fn 91 stop (flush + disarm), fn 92 condition (CF
  clear while recording), fn 93 writes user message n as a `##` label
  line, fn 94 restricts recording to window w (255 = all, the default).
  Flush runs at every line hook: open read-write, seek to the running
  length, write, check the byte count, close - one card round trip per
  turn before the response. TRANSCRIPT_RING build define (default
  2048) sizes the buffer; output past the cap becomes one `~` and drops
  the rest of that turn's output, the next command line is never among
  the dropped bytes. ZEsarUX's esxDOS emulation keeps only the last
  write of a reopened file, so multi-turn transcripts are only faithful
  on real hardware. Fixture verbs XTRS XTRI XTRE XTRQ XTRL XTR1 XTR2
  XTRF XTRO XTRD (XTRD silicon-only); tests/xbn/transcheck.py (tilemap
  vs file diff), tests/parser/transcript2jsonl.py, tests/xbn/mkv2sav.py,
  tickcheck.py --grab. Not part of externs/all: the loader arms the
  output tap for any binary whose header names one, so a binary with
  this hook costs every game that loads it on every printed character,
  recording or not. Ships standalone (externs/transcript/GAME.XBN) or in
  an EXTERNS.BAT subset; the collection stays a format 2 binary.
  Playername's SVC_GETLINE and ticker's SVC_PAIR/SVC_FITWORD need API 3,
  each module checking the version itself.
- kit: videnc.exe and vidtune.exe are now one PyInstaller onedir bundle,
  `authoring-kit/tools/vidtools/`, sharing `_internal/`; built from
  `scripts/vidtools.spec` by `scripts/build-vidtools.ps1` (build outside
  the repo, check_frozen_exes, mirror-deploy). The two launchers can no
  longer drift apart. Unused Qt modules (Quick, QML, PDF, Network, SVG,
  VirtualKeyboard, opengl32sw, translations), Pillow AVIF/WebP/CMS and
  OpenSSL are excluded: 94 MB of exes becomes a 42 MB zip. Encodes are
  byte-identical to the previous videnc.exe on both kit clips.
  VIDENCDIR/VIDTUNEDIR are replaced by VIDTOOLSDIR (tools.bat, video.ps1,
  VIDTUNE.BAT, vidtune kitmodel). A frozen vidtune runs its sibling
  videnc.exe first. `LICENSES/` ships the Python, Qt (LGPL-3.0), numpy,
  Pillow and PyInstaller licences. check_frozen_exes takes an optional
  bundle folder.
- kit: BUILD.BAT stages assets incrementally. It no longer clears
  pictures, sprite sets, audio or video from `RELEASE\`. The new
  `lib/assets.ps1` (`-Stage Pictures|Audio|Video`) replaces the
  per-file loops in gfx.bat, audio.bat and video.bat, which are now
  thin wrappers. Copies (WAV, VID, ready-made pictures and title) are
  current when size and modified time match the source. Conversions
  (PNG, AKY, AYS, SFB, ANI) are current when the output's modified
  time equals the newest source time plus a fingerprint of the sources
  and converters (name, size, time, including assets.ps1) in the
  sub-second ticks. That catches edits, older replacements and tool or
  kit updates, and writes no state files. At the end of each stage,
  outputs with no source are deleted, so a COMPRESS switch swaps .NX2
  and .NX2.zx0. Fonts, pointers, hints, XBN, DDB, INTRO\ and PART<n>\
  are still rebuilt every run. Palette reports and sprite lines print
  only when a file converts. With 102 pictures a build took 67.8 s
  before, 5.8 s cold and 2.1 s unchanged. Output is byte-identical to
  the old scripts. pnginfo.ps1 is removed.
- XBN: SVC_FITWORD (row 20, XBN_API+60): flush, then prn_fit's wrap
  rule for a word of length A; out A = the window's width.
  prn_flush now calls prn_fit. XBN_API_ROWS 21. Ticker fn 39 types
  message n at the cursor (tybuf scratch claim), a word as wide as
  the window in chunks of that width as prn_char flushes it. Fixture
  fns 49/50, XFWD XFWF; verbs XTTY XTTW XTTO XTTA XTTB XTTC XTTM
  XTTK XTTL.
- Fixed: the MMU save around extern and service calls (`mmu_save_hl`)
  read the register-select port pair with interrupts on, so a frame
  interrupt landing between the select and the read could restore the
  wrong memory page, rarely returning into the wrong code in a game
  using externs with a frame hook. The select-then-read is now
  DI-bracketed like every other user of that pair. Fixture fn 51, verb
  XMMU.
- NDRC v0.2.2 - Entries that differ only in indirection no longer share one compiled
  body. Entry sharing ignored `@` on either parameter, so `MES @x` could
  run as `MES x` and `LET a @b` could lose its `INDIR` prefix. This
  reproduced a bug in the DRC reference that Uto fixed upstream in
  commit 71df4e5; output stays byte-identical to DRC.

## v0.10.0 - 18/09/2026

- Loader intro: `intro.nex`, a standalone launcher the kit stages as
  `<GAME>.NEX` when `INTRO.TXT` exists. It plays a scripted slideshow of
  320x256 or 256x192 pictures (cut, fade to any colour, wipes, dissolve,
  blinds), captions and a credits crawl in the game's font or a
  16-colour font, one music source (AKY at a 16K slot, AYS loaded
  resident, a stereo PCM stream at 15625 Hz, or a NextDAW song through
  its runtime player staged from the author's install), skip and loop
  rules, 60 Hz timing, then chain-loads `nextdaad.nex` through an
  embedded NEX loader. The interpreter's boot banner stays quiet when
  `INTRO\INTRO.DAT` ships.
- kit: `lib\introc.ps1` compiles `INTRO.TXT`; `lib\intro.bat` runs it;
  `NEXTDAWDIR` and `INTRONEX` knobs; `RUN.BAT` launches `<GAME>.NEX`
  when present; `INTRO.TXT.sample`.
- Colour cycling, the PC/DOS `GFX` subs 11 and 12. `GFX f 11` reads
  the first palette index from flag f, the last from f+1 and the frames
  per step from f+2, then rotates that run of the Layer 2 palette one
  index down every step: entry first takes entry first+1's colour and
  entry last takes what entry first had. `GFX n 12` stops it and the
  palette stays where the last step left it. Semantics follow the PC
  interpreter's source: nothing starts when frames is 0 or last is not
  above first, a start while a cycle runs replaces it, and the run is
  rotated in place from the live palette, so a new `DISPLAY` is simply
  cycled on from wherever its palette puts those indices. A last index
  of 255 is treated as 254 so the transparent hole never moves. The
  steps come from the frame interrupt through the sprites-page tick,
  so a cycle runs through key waits and parser input; a step is
  skipped, never split, while the interpreter itself programs a palette
  (a picture load, a text colour allocation, a sprite start), guarded by
  a resident lock every foreground palette burst holds. A cycle
  survives `RESTART`, `PICTURE`, `DISPLAY`, the `GFX` buffer subs and
  the font, layer-order and text-width switches, and video playback
  suspends it and resumes it on the restored picture; `END`, `EXIT n`,
  a part switch, `LOAD` and `RAMLOAD` stop it. Nothing is saved. A frame
  is one frame interrupt (50 or 60 Hz by timing mode); PC/DOS actually
  counts milliseconds despite its manual, so a ported value divides
  by 20.
- `GFX f 9` and `GFX f 10` set and read one Layer 2 palette entry
  through flags: f holds the index, f+1 to f+3 red, green and blue as
  0-255. The Next keeps three bits per channel, so a read returns 0,
  32, ... 224. Index 255 is ignored by 9 (10 reads the transparent
  colour), a colour that would make an entry transparent is nudged one
  green step as the picture loader does, and both act on the palette
  the display shows, or on the staged palette between a `DISPLAY 0`
  under buffer mode and its `GFX n 2` reveal. DEBUG builds print
  `CYC? nn` for a refused 9, 10 or 11; Release is silent.
- Video: the `#int` hook and the cycle tick are suspended from a clip's
  arm point until its teardown has restored the screen. An XBN with a
  live hook used to run through a clip's palette streaming and could
  split a two-byte palette write; the hook still runs during the clip's
  open and prefill, where `SVC_BUSY` bit 0 reads 1. A clip that opened
  but failed inside the player (bad header or read, no bank, no ring,
  too fragmented) used to leave `SVC_BUSY` bit 0 set for the rest of
  the session; the bail now clears it.
- Externs: `SVC_BUSY` bit 3 reports an armed colour cycle, from the hook
  or the foreground alike. Frame-counting externs that measure deltas
  from `SVC_FRAMES` (the clock and timer examples) lose nothing across
  a clip; the ticker's emission pauses.
- manual: `GFX` rows 9-12 and a Colour cycling and palette entries
  section, platform notes (three bits per channel; frames, not
  milliseconds; `LOAD` stops a cycle), the externs chapter and the XBN
  format reference for bit 3 and the hook during clips; kit `xbn.inc`,
  the ticker README and the xbn-extern-authoring references updated.
- tests: `-Cycle` leg (`tests\cycle.dsf`, a fifteen-step fixture on the
  palette card; `tests\cycle_dump.py` reads the DEBUG snapshot, the
  live hook mask, the flags and the tick's scratch buffer over ZRCP and
  asserts rotation against the identity palette, the refusal reasons,
  `RESTART` survival, the `RAMLOAD` stop and a 48-pair print storm);
  condact byte assertions; `Assert-CycleStopSites` (`RESTART` never
  reaches the stop, the hook-mask writers per file, the video suspend
  and bail shapes) and `Assert-PaletteWriterCensus` (every palette
  write site per file, so a new writer fails the build until its lock
  is answered for); the manual guard forbids the superseded wording.
- The parser selftest suite passes again. Its known-address check
  still pinned `RNGSTATE` at `$A94A`; the map has since moved it to
  `$A948`, and the stale pin was failing that check on this tree.
- Fixed: a `WHATO` that matched nothing leaves object number 255 in
  flag 51, and a condact that then spent it indirectly - the
  `WHATO` / `NOTEQ @51 255` / `PRESENT @51` idiom a game uses to answer
  "examine anything else" - raised runtime error 0 and froze the
  machine. Any object number a database does not declare now resolves
  to a slot of its own and reads as not created, so the condact fails
  its condition and the entry falls through to the game's own refusal. The undeclared slots
  are filled at load and again on `RESET`. Error 0 is no longer raised.
- Fixed: the audio tick's five interrupt-disable brackets could drop
  a sample. Their comments claimed the AY player entries they guarded
  moved the stack pointer, but only the player's `PLAY` routine does,
  and it was already called unbracketed and nest-safe - so the
  brackets guarded nothing and are now removed. The longest of them
  outlasted one interrupt period at the sampled rates, long enough to
  drop a sample when music stopped during a sampled effect. Confirmed
  on hardware: no click, dropout or pitch flick at any stop, at
  16 kHz and 20 kHz.
- Fixed: the streamed-effects opener's run-count loop only exited on
  an exact zero count, so a filemap byte count that was not a whole
  number of entries made it spin instead of being refused. It now
  exits on borrow as well.
- Debug-only work fenced out of the release build: six measurement
  probe calls, five marker strings, a clip-window shadow and its two
  cells, and a counter increment. The DEBUG image is byte-identical;
  Release gets 68 bytes back.
- Thirteen stale comments corrected across seven files; both images
  stay byte-identical.
- Together these fixes give Release 76 bytes back across the regions
  touched (resident 6, overlay0 12, overlay1 6, overlay2 40, sprites
  4, audio page 10, less 2 spent on the streamed-effects loop guard)
  and DEBUG 8.
- Bytes freed in the
  release build: resident tail 449, overlay0 181, video 170, video2 219,
  page 48 18. The resident pre-anchor area gives up 123 as routines move
  into it, and the graphics overlay uses 30 more for its faster picture
  path. Location pictures stage each row with one DMA copy, scatter
  320-wide rows with the Z80N LDWS instruction, and skip the pre-clear
  when the picture fills the screen. Printed characters, condition
  condacts and the video decoder's copy, fill and direct-serve paths are
  cheaper. CHANCE, RANDOM and the extern random service now share one
  generator whose update an extern's frame hook cannot interrupt, so no
  draw is lost when both run at once. The extern interface, the save
  format and every condact are unchanged. Hardware passes H2 (pictures
  and sampled audio) and H3 (video) complete: wave 3 passed on Next
  hardware.
- Repeated sequences within a
  page moved into one shared routine each, with no contract change.
  Bytes freed in the release build: resident 73, overlay0 5, overlay1
  223, overlay2 218, page 48 34, streamed effects 12. The extern
  memory-map save and restore, the audio loaders' name, open, stop-wait
  and end-of-file steps, the save and load gather and scatter, and the
  graphics row blit, chain walk, picture fetch and GFX sub-command
  dispatch now share code. A wav file that ends inside a skipped chunk
  is refused at the first short read instead of after reading out the
  rest of the chunk. The extern interface, the save format and every
  condact are unchanged. Hardware pass H1 complete: waves 1 and 2
  passed on Next hardware.
- Peephole and dead-code
  pass over the resident core, both condact overlays, the graphics
  overlay, the sprite engine and the audio pages. Bytes freed in the
  release build: resident pre-anchor 127, resident tail 19, overlay0
  174, overlay1 117, overlay2 205, sprites 62, page 48 20, streamed
  effects 55. The debug build frees more where debug-only code was
  removed. Hot paths are cheaper by the amounts the review measured,
  chiefly printed characters, condact dispatch and the Next register
  read. The sprite hook mask is now set and cleared in one
  read-modify-write, so a frame tick can no longer observe it
  half-updated. No condact, save format or extern contract changed.
- Video decode re-fitted to hardware measurements. The player's COPY
  kernel select moves from 81 to 53 bytes: copies of 53-80 bytes now
  take the DMA path, which measured cheaper from 53.75 B on flat
  surfaces and 67.88 B / 68.61 B on the 192- and 144-row letterboxes.
  A hardware sweep over real clip frames decoded 1.6% faster than at
  81. The RUN select stays at 71. Release changes by the three select
  operands only.
- Video encoder: the decode-cost model now charges every player event
  it measured on hardware - per-op dispatch, the 16-byte kernel passes,
  8- and 16-bit op entries, edge bails, SKIP passes, destination seams,
  letterbox column hops, frame types, palette loads and the frame-loop
  glue - and prices source-window seams, edges and palette straddles at
  each frame's real file offset. Keyframe chunks are sized to the
  largest length that fits. The composition margins fall from 1.19
  (full height) and 1.46 (letterbox) to 1.10 and 1.09, so a 25 fps
  compressed clip gets 874696 T of decode per frame on a full-height
  shape (was 800000) and 882721 T on a letterbox (was 652055).
- Video encoder, direct serve: the gate prices a frame as 24.2 T per
  byte, 674.6 T per column on a 320-wide letterbox and 28061 T per
  frame, fitted to four hardware sessions. 320x123 at 25 fps measured
  44.25 ms a frame against its 40 ms period, so it is refused; the
  wide full-rate route becomes 320x105 and the 256-wide full-rate route
  grows to 256x167. The 12.5 fps routes are unchanged; 320-wide heights
  248-255 at 12.5 fps are now refused (320x256 is admitted).
- Encoder generation bumped to pal9w: re-encoding changes the bytes of
  every compressed clip. videnc.exe and vidtune.exe rebuilt. Confirmed on Next
  hardware: decode byte-exact on the predicted checksums, the bench
  rows as predicted, and every direct-serve route at rate.

## v0.9.0 - 03/09/2026

- Animated sprites on the Next sprite layer. `GFX n 19` starts set n,
  `GFX f 20` starts the set named in flag f at the position in flags
  f+1 to f+3, `GFX n 21` stops a set and `GFX 255 21` stops them all.
  A set is a `NNN.ANI` file packed by the kit from a sprite sheet in
  `IMAGES\SPRITES` (a PNG converted through gfx2next, or a gfx2next
  `.spr` directly) plus a `NNN.txt` sidecar for cell size, position,
  frame delays, loop and colour depth; identical cells dedupe. Sets
  are up to 32x32 (anchor plus relatives), 8-bit or 4-bit, and both
  kinds run together: an 8-bit set holds the sprite palette blocks
  its colours use at identity, a 4-bit set loads its own 16-colour
  block palettes, and a start that would need a block the other kind
  holds is refused. Eight sets at once; the hardware pointer stays
  sprite 0 on top. Frames advance from the frame interrupt, so
  animation runs through key waits and parser input. Loads come from
  the card into a pool bank (two for sets over 16K) through esxDOS,
  patterns go to sprite RAM by zxnDMA memory-to-port, and the last
  sixteen sets stay cached in banks with cold-first eviction that
  never takes a running set; a start of a cached set is instant. Bank
  36 is withdrawn from the bank pool for the sprite state. Every
  picture operation, video playback and part switch stops all sets
  (`PICTURE` and `DISPLAY` included); `RESTART` leaves them running.
  A refused or failed start does nothing in Release; DEBUG builds
  print `SPR? xx` with a reason code.
- The mouse pointer is placed on the sprite plane with no 32-pixel
  inset, so it reaches every part of the 320x256 display in both
  picture modes, `MOUSE n 0` centres it on the display, and its tip
  now sits in the text cell `MOUSE n 3` reports; it used to sit four
  rows below. Over a 320-wide picture the old inset kept the arrow
  out of the top-left band entirely.
- Overlay ceiling raised from `$F800` to `$FE00`. The old bound was a
  first-day margin, never a reservation; 512 bytes at `$FE00-$FFFF`
  stay held back for a stated need.
- kit: `lib\anipack.ps1` packs sprite sheets; `BUILD.BAT` runs it over
  `IMAGES\SPRITES` and rejects a sheet whose colours cannot be placed
  or that needs more than 126 4-bit patterns.
- manual: Animated sprites page, `.ANI` format reference, `GFX` rows
  19-21, mouse page updated for the pointer's range.
- tests: `-Sprites` leg (sixteen-step sprite fixture, ZEsarUX reader
  over the DEBUG snapshot, byte-asserted stimulus) and `-SprAud` leg
  (four sets under AY music, one-shot, in-memory and streamed samples,
  with the coexistence controls that isolated the player hold above);
  `anipack-selftest.ps1` (81 checks).
- Accented text: the graphics-charset toggle (`$0E`/`$0F`) now shifts
  every character, not just `$20-$7F`, so DRC's second accent encoding
  (`#g` chr(16..31) `#t`) renders the French/German/Portuguese
  lowercase accents at glyphs 144-159 instead of colliding with the
  sixteen direct codes. Shifted characters enter the word-wrap buffer
  pre-resolved, so a closing `#t` no longer strips accents from a
  buffered word. Uppercase accent triples (160-175), uppercase acutes 
  (251-255) and sharp-s (direct `$7F`, glyph 127) all render.
- More.../ANYKEY/`#k` key waits are edge-triggered: the ENTER that
  submitted a command can no longer dismiss a More... prompt that arms
  while the key is still held (page one of a long response flashed and
  vanished; intermittent, hardware-only). A fresh press after all keys
  release is now required, and the input timeout keeps counting while
  a stale key is held.
- font: U-grave and U-circumflex added at glyphs 174/175 in the
  embedded and kit default faces, completing the uppercase accent set.
- tests: `-Accent` staging leg with a byte-asserted fixture covering
  both accent encodings, the uppercase sets, sharp-s and a
  collision probe.
- `GAME.XBN` format 2: the header grows to fourteen bytes (four
  reserved bytes, must be zero) and the version byte reads 2; a
  version 1 binary is rejected and the game plays with externs off.
  `xbn.inc`'s `XBN_HEADER` macro emits the new layout; collection
  binaries get it from `xbnmod.inc`'s `XBN_BEGIN`.
- `EXTERN` is a condition now: a carry flag set on return from a
  forwarded fn fails the entry and clears the done stamp the
  dispatcher had already written; carry clear continues. The engine's
  forwarded-EXTERN return path is split from the CF-blind action path
  the reserved vectors and `CALL` still use, so neither of those can
  fail an entry by construction.
- Five new service rows, 10-14: `SVC_FRAMES` (16-bit free-running
  frame counter), `SVC_GETDATE` (RTC date/time/seconds), `SVC_BUSY`
  (video/card/palette-critical-section bits), `SVC_PALREAD`
  (256-entry Layer 2 palette readback by bank) and `SVC_WINDOW`
  (select a DAAD window, return the previous one). `SVC_VERSION`
  reads 2; it, `SVC_RANDOM`, `SVC_FRAMES` and `SVC_BUSY` are marked
  hook-safe in the table.
- `SVC_RANDOM` hardened: the `rngState` read-modify-write gets an
  interrupt-state-preserving (IFF2) di/ei bracket around the update,
  borrowed from `nr_read`'s idiom, so a hook draw racing a
  foreground draw can no longer corrupt the shared stream.
- `numObj` gets a frozen-anchor `ASSERT numObj == $A900` in
  engine.asm, pinning `XBN_NUMOBJ` the same way the flags base and
  the service table are already pinned.
- Extern collection reworked for the v2 contract: ticker (`SVC_BUSY`
  skip, width-switch aware), fade (`SVC_PALREAD` staged read,
  palette interlock), clock and timer (`SVC_FRAMES` time base),
  hints (CF-only verdicts, no status enumeration), toolkit (CF
  discipline, fns 76-81 object queries/picker, fn 84 print-target
  window). `CALL` slots in collection binaries relocated to `$C00E`.
  New `realtime` module: fns 66-69, flags 238-239, `SVC_GETDATE`
  wrapper, `GAME.HST` day stamps.
- `tests/audit-externs.ps1` now validates the v2 header (magic,
  version 2, reserved bytes zero, size field) on every collection
  binary.
- `tests/extern.dsf` fixture verbs extended for the new services,
  condition semantics and every reworked or new collection module;
  the `-Xbn*` staging leg family covers good/bad v2 headers and each
  module subset.
- Sampled sound under AY music no longer distorts. The music player
  ran with interrupts off for its whole per-frame call, and hardware
  IM2 holds only one pending request per source, so the 15625 Hz
  sample feed lost every CTC edge after the first inside that window:
  three to eight samples a frame held on the DAC, a 50 Hz buzz that a
  pure tone under a three-PSG tune made plain, and the sample running
  slightly slow. The player is now safe to interrupt (song data is no
  longer read through the stack; its return chain runs on a guarded
  resident copy), only the per-pattern linker read still masks, well
  under one sample period, and the bracket around the call is gone.
  Confirmed on hardware with the sprite/audio test build and the kit
  build with real-world samples.

## v0.8.0 - 30/08/2026

- 40x32 tilemap text mode: runtime `GFX n 18` switch between 80x32
  single-width and 40x32 double-width text. Clean slate on switch
  (screen cleared, all 8 windows reset full-screen, pending word-wrap
  fragment discarded, cursors homed); same-width call is a no-op;
  game-owned setting, survives RESTART/LOAD/RAMLOAD/part switch.
  Flags 29 and 62 keep their static values (129/144) in both widths.
- NDRC v0.2.1: `-cols=40|80` sets the exported `COLS` symbol to match
  the compiled game's text width.
- authoring-kit: `SET COLS=` knob in `CONFIG.BAT`, `NDRCVER` bumped to
  0.2.1.
- NDRC v0.2: `-auto-tokens` text compression enabled: per-game text compression. Instead of
  DRC's fixed per-language token table, the compiler selects up to 128
  tokens from the compiling game's own text and encodes the text with
  an optimal parse. Compressed text measures 8-14% smaller than the
  builtin table across a corpus of real games. Output DDBs remain
  format-identical and decode on every DAAD interpreter, on every
  target; without the flag, output stays byte-identical to DRC.

## v0.7.4 - 28/08/2026

- authoring-kit: Streamlined toolchain, bundles [NDRC](https://github.com/absent42/DAAD-DSF) v0.1 (`lib\ndrc.exe`) as the DAAD compiler,
  replacing the DRF + PHP + DRC-fork build chain with one native exe,
  byte-identical to the DRC reference pipeline (github.com/Utodev/DRC,
  GPL-3.0). DAAD Ready and PHP are no longer required to build
- NEXTDAAD target: compiles at its real 80x32 geometry - COLS/ROWS
  previously defaulted to 42x25 for this target;
- `#ifdef "bit8"` blocks
  now compile (previously silently skipped, so an imported 8-bit source
  can change behaviour);
- `#ifdef "NEXTDAAD"` can be used in DSF source to compile code that conditionally targets NextDAAD 
  game builds.
- video.asm: gate vid_open_fail_print/vid_play_missing_print call sites 
  and print block behind IFDEF DEBUG - Release streams fail silently, no 
  error codes shown to the player mid-game

## v0.7.3 - 19/08/2026

- `authoring-kit\lib\fontconv.ps1` reads five more source formats:
  Windows `.fon` (a 16-bit NE wrapping one or more FNT faces, `-Face
  <index|WxH>` picking one), PSF1 and PSF2 console fonts, X11 `.bdf`
  (glyphs positioned from the baseline, so descenders land where the
  font meant them to), and a raw glyph dump at any length with `-First
  <code>` naming its first glyph's character. Detection is by the
  file's own signature, never its extension. Acceptance measures the
  real ink extent over codes 32-127 instead of the declared cell, so a
  16-row source whose ink stops at row 7 converts and one whose ink
  reaches row 12 is refused; nothing is ever cropped, scaled or
  squeezed, and a declared width over 8px is fatal inside 32-127 and
  dropped-and-counted outside it. `BUILD.BAT` converts a kit-root
  `FONT<n>.<ext>` for ch8, fon, psf, psfu, bdf and fnt, erroring rather
  than guessing when two sources could fill one slot. An assembled
  table mirrors glyphs 32-127 into 160-255, so `GFX ON` and
  upper-charset windows stay in the converted face; a ready-made
  2048-byte table is still a byte-for-byte passthrough and keeps
  whatever it has there. Codes 96 and 127 are taken from the base font
  for sources of unknown charset ordering - the pound lifted in-face
  from slot 156 instead when a source declares CP437 and that slot is
  non-blank - with a 768-byte classic ZX charset exempt from both
  substitutions and `-Slots Source` disabling them everywhere.
- `GFX n 17` sets the layer order: `GFX 1 17` puts the text layer above
  the picture, `GFX 0 17` restores the default of picture on top. With
  the text layer on top, transparent paper decides where the picture
  shows, so text can be laid over an unmodified full-frame picture and
  the same artwork serves any layout - no hole cut into the art, and the
  layout can change at runtime. The order is game-owned state: boot
  leaves it at picture on top and nothing in the interpreter changes it
  afterwards, so it survives every picture operation, RESTART, LOAD,
  RAMLOAD and a part switch, and a restored save comes back in the order
  the game chose. The sub composes layer priority only and never enables
  or disables Layer 2.
- `PAPER 227` and `INK 227` are reserved for transparency: 227 is the
  one logical colour that reaches the hardware transparent value, so
  `PAPER 227` makes a cell's background transparent and `INK 227` makes
  the glyph shapes themselves transparent (a stencil). Requested per
  window, alongside the layer order above. `BORDER 227` is unaffected
  and still renders magenta - the border colour is final output and is
  never compared against the transparency register.
- `PAPER 11` and `INK 11` render as bright magenta instead of punching
  holes. Classic colour 11's RRRGGGBB happens to be the transparency
  value, so until now `PAPER 11` produced a hole and `INK 11` erased the
  glyphs; both are now shifted to the same $E7 escape the picture loader
  uses. A visible change for any existing game that uses colour 11, and
  the condact now produces a colour rather than a hole, which is what
  the interpreter's colour model always promised.
- Enabling Layer 2 no longer clears the sprite bits of NR $15. The
  enable path used to write that register whole, so a pointer shown with
  `MOUSE n 1` vanished at the next picture operation until something
  re-armed it; it is a read-modify-write now and the pointer survives
  picture draws, flips and reveals.
- The Layer 2 transparency collision dodge now substitutes $E7 (one
  green step up, hue and blue kept) instead of $E2 (two blue steps
  down) wherever a palette entry lands on the reserved transparency
  colour $E3: the interpreter's picture loader, the fade extern (both
  its target and mid-fade lerp guards - rebuilt GAME.XBN), the video
  encoder's emission safety net, and the palette audit's warning. The
  substitute is perceptually much closer to the authored magenta and
  matches the escape the video encoder's lattice remap already used
  for pure magenta, so a dodged colour now renders identically in
  stills and video. Encoder generation bumped to pal9u: re-encoding a
  clip whose palette lands on $E3 emits different palette bytes;
  ordinary clips are unaffected. Existing converted art needs no
  reconversion - the dodge is applied at load.

## v0.7.2 - 17/08/2026

- GFX condact 87 subs 3 and 4 are implemented (previously documented
  no-ops, per the DAAD reference table): `GFX n 4` sets graphics
  drawing to the back buffer - `DISPLAY 0` then renders the picture to
  the back surface and loads its palette into the hidden Layer 2
  palette bank without flipping, so nothing on screen changes; `GFX n
  3` returns drawing to the screen (the default). Buffer mode is
  transient: cleared by `GFX n 3`, RESTART, same-part LOAD/RAMLOAD, or
  any game (re)start. `GFX n 2` becomes the reveal when a deferred
  picture is pending: surface, resolution and palette land together
  (flip + l2_mode_set + display-bank switch, then bank 1 refilled from
  the live bank via l2_pal_mirror21 and handed back); `GFX n 0` also
  applies a pending palette after its copy. `DISPLAY n!=0`'s clear
  path now flips through l2_mode_set and discards a pending reveal;
  immediate blits clear stale deferral state. Motivation: a scene
  change behind a fade could scan out a strip of the new picture at
  full brightness between fade out and fade in (raster-phase window
  between gfx_blit's flip and the extern's blank) - with the buffered
  sequence the window is zero by construction. Confirmed fixed on
  real hardware. Known limitation, documented in the manual: the
  pool-exhaustion fallback loader draws at PICTURE time, before the
  recommended sequence opens buffer mode, so an oversized-raw-art
  cache-exhaustion load mid-fade still flashes (transient,
  self-healing at the next picture change).
- `externs/fade` gains fn 42 and fn 43. The snapshot is taken once, at
  fade-out, so changing the picture between a fade out and a fade in
  restored the OLD picture's palette onto the new pixels - and with an
  immediate `DISPLAY 0`, which loads the new palette as it flips
  (gfx_blit), the new scene also appeared instantly at full brightness
  with no fade at all. `EXTERN 0 42` re-takes the snapshot for the
  incoming picture (reading its palette out of the hidden Layer 2
  bank), rebuilds the tables towards the same target colour, restreams
  the solid end so its transparency pins match the new art, and
  streams the solid colour into the hidden bank as well (new
  applyOther/pal_apply_ctl path in apply) - so at the `GFX 0 2` reveal
  every palette the beam can see holds the fade colour, and a
  following fn 41 fades up to the NEW picture. In the recommended
  sequence - fade out, `PICTURE` (the condition comes first so a
  dark-room abort cannot strand buffer mode), `GFX 0 4`, `DISPLAY 0`,
  `EXTERN 0 42`, `GFX 0 2`, `GFX 0 3`, fade in - the change is
  invisible end to end; the unbuffered form, fn 42 straight after an
  immediate DISPLAY, still works but can show the band the buffered
  sequence closes. Documented in the extern header, its README and
  the kit manual. `EXTERN 0 43` blocks until the running fade
  finishes, bounded at 8*speed+32 frames, replacing a DSF flag-poll
  loop for the common case. The `active` guard moved from the top of
  ext_main into each branch - a top-level guard would have swallowed
  fn 43, whose job is to be called mid-fade. Prebuilt `GAME.XBN`
  rebuilt (3328 bytes).
- Fixed: the `examples/fade` XBN did not restore a picture's palette
  exactly. It snapshotted and restored 8-bit `RRRGGGBB` through NR
  $41, but Layer 2 art is loaded as 9-bit pairs through NR $44
  (`l2_palette_load`, overlay2.asm), so a restore re-derived the blue
  LSB as `(B1 OR B0)` - blue 1 collapsing to 0, blue 2/4/6 rounding up
  - and discarded the second byte's bit 7, the Layer 2 per-pixel
  priority flag. Measured over a 256-colour photographic picture: red
  and green restored bit-exact, blue 3.3% low, visible as a colour
  cast after one fade out and back. The snapshot now also reads NR $44
  per colour and the fade-in endpoint restreams 9-bit pairs; the
  interpolated steps stay 8-bit.
  The example's prebuilt `GAME.XBN` is rebuilt (3328 bytes).
- The display does not stay on the second bank: every tilemap palette
  write programs NR $43 with bit 2 clear (PAL_TM_FIRST and friends),
  which would drag Layer 2 back to a stale bank 1. gfx_blit refills
  bank 1 behind the live bank 2 and hands the display back once the
  two are identical - both steps invisible by construction. The
  palette rewind is factored out as gfx_pal_rewind and l2_palette_load
  gains an l2_palette_load_ctl entry taking the NR $43 value in C; the
  plain entry is byte-identical, so title_blit is untouched.
- `externs/fade` derives its NR $43 bursts from the bank currently
  DISPLAYED (pal_edit_ctl) instead of writing a constant $10. Writing
  the constant forced the display to bank 1 for the length of every
  burst, which was harmless only while everything parked there - not
  true once a picture load or a video clip leaves bank 2 live. It also
  clobbered the sprite and ULA display-select bits, which are now
  preserved.

## v0.7.1 - 15/08/2026

- Fixed: `SVC_GETMSG` corrupted the in-RAM database when decoding a
  token-compressed message. The service held its store pointer in HL
  across the text decoder, whose token paths clobber HL - every
  decoded byte after the first token reference was written into the
  DDB's own token table instead of the staging buffer. Symptoms:
  short/stale returned text from the second fetch, the interpreter's
  own messages garbling, then `RD STACK - E9` after a handful of
  fetches. One fetch of an uncompressed message (all the v0.7.0
  fixture and the ticker example ever did) never triggered it.
  Reported from the field with a six-build isolation matrix.
- The text decoder's register contract now states the HL corruption
  explicitly, and the XBN fixture gains a six-message token-compressed
  multi-fetch regression (XMS6) with a post-fetch system-message
  print to expose any future token-table damage on screen.

## v0.7.0 - 14/08/2026

- Author machine code support (XBN): a `GAME.XBN` binary beside
  `GAME.DDB` is loaded at boot into one 16K bank and executes through
  the $C000-$FFFF window under a resident trampoline. The 10-byte
  header (magic, version, EXTERN entry, #int entry, size) is validated
  at load; any reject leaves the game playing without externs, and a
  Release build never crashes on a bad file.
- `EXTERN n fn` forwards to the binary's entry for every fn code not
  claimed natively - 0, 1, 2, 5, 6, 8-15 and everything from 16 up in
  Release (3/4/7 stay XMESSAGE/XPART/XUNDONE; DEBUG builds keep 6 and
  8-14 as internal probes). The classic Z80 register contract is
  honoured on entry: A=B=param1, C=fn, HL=flags+param1,
  DE=objTable+param1*6, IX=flags base.
- `CALL lsb msb` dispatches to any address inside the loaded binary's
  extent - the classic multi-entry idiom, made window-deterministic.
  Out of range, or with no XBN loaded, it stays the documented no-op.
- A 50Hz #int hook: the frame ISR calls the binary's int entry once
  per frame, after the audio tick so music timing never waits on
  author code. Full context saved around the call; one load-and-test
  on the frame path when no hook is armed.
- Ten interpreter services behind a jump table at $BEC8, frozen from
  this release and append-only: VERSION, PUTCHAR, PUTS (full DAAD
  window semantics), FOPEN/FREAD/FWRITE/FSEEK/FCLOSE (esxDOS with the
  interpreter's card discipline), RANDOM, and GETMSG (decode a user
  message into a resident buffer - the ticker's text source). Flags
  ($A200) and the object table are read and written directly, no
  service needed; `xbn.inc` in the kit carries the whole contract.
- Two worked examples ship in the kit with PREBUILT binaries beside
  the source, so an extern can be tried with no toolchain: a message
  ticker (GETMSG + per-frame tilemap writes) and a Layer 2 fade to
  any RRRGGGBB colour and back (palette readback + snapshot restore,
  transparency-pinned so punched holes never seal over mid-fade). The
  test harness byte-compares each shipped binary against a fresh
  assembly of its source and fails on drift.
- Manual: a new externs chapter and an XBN format reference; limits
  and known-differences updated (no inline parameters after
  EXTERN/CALL - flags carry parameters; 6-byte object entries; SFX
  not author-overridable; bank state is not part of save games).
- `tests/extern.dsf` and a `-Xbn` harness leg family (reject variants,
  no-binary control, both examples) exercise the whole surface; the
  feature set is verified on real hardware (register contract, CALL
  both pages, hook cadence 1:1 at 50Hz, services, file round-trip,
  GETMSG, both examples end to end).

## v0.6.0 - 13/08/2026

- Databases are compiled for a new `NEXTDAAD` DRC target: pointers are
  file offsets rather than addresses based at $8400, so the ceiling is
  64K instead of 31744 bytes. The interpreter accepts that target only -
  a classic ZX database is refused at boot with E4 - which is what lets
  the reader drop the rebase from every text seek and condact re-seek.
  The target lives in a DRC fork until upstream carries it; the kit and
  the test harness both take DRB from there and DRF from DAAD Ready.
- The kit refuses a source using `#classic`. Caught at build time because it
  cannot be caught at boot: nothing in the compiled header distinguishes
  a classic-mode database from a DRC one.
- `CONFIG.BAT` takes a directory per tool - `DAADDIR`, `DRCDIR`, `GFXDIR`,
  `ARKOSDIR`, `CSPECTDIR`, `FFMPEGDIR`, and `VIDENCDIR`/`VIDTUNEDIR` for
  the two the kit ships. An author who already has Arkos Tracker, CSpect
  or ffmpeg installed can point at it instead of keeping a second copy
  under `TOOLSDIR`. Each is blank by default and falls under `TOOLSDIR`,
  so the single-folder layout is unchanged and the two mix freely. Arkos
  and ffmpeg accept either the install root or the subfolder holding the
  programs (`tools\` and `bin\`), since both are reasonable readings of
  where the tool is.
- The tool-path derivation moved into `lib\tools.bat`, resolved after
  `CONFIG.local.BAT` loads and called by BUILD, RUN, CLEAN and VIDTUNE.
  Those four carried diverging copies of it: `VIDTUNE.BAT` ignored
  `TOOLSDIR` entirely, and `DRCDIR` was expanded before the local
  override could move it.
- `tests/bigddb.dsf` and a `-BigDdb` harness leg compile a 49645-byte
  database and assert out of the compiled bytes that the process,
  location, connection and message tables, and the text of the highest
  message, all land past the old 31744 ceiling. `tests/machine_gate.py`
  boots one patched header per case to pin which machine nibbles are
  accepted, and the harness now refuses to stage any database that is
  not this target.

## v0.5.0 - 12/08/2026

- `INK`, `PAPER` and `BORDER` take the full 0 to 255 the database
  already carried. 0 to 15 are the classic ULA colours, unchanged. 16
  to 255 are the standard Next colour of that number in `RRRGGGBB`
  form, the same convention Layer 2 artwork uses. DRC declares all three as a generic value parameter
  checked only against 0-255, and DRB writes the byte through
  untouched, so the range was always expressible and the interpreter
  was the only thing discarding it.
- **Behaviour change:** `PAPER 8-15` renders bright where it previously
  folded to the dim hue. This is closer to the Spectrum's own BRIGHT
  semantics than the old silent mask, but an existing game using those
  values looks different.
- DEBUG resident space reclaimed to fund the above: the debug console
  now draws from the resident embedded font instead of carrying its own
  2048-byte copy of the stock DAAD charset, and the SP8 DMA prescaler
  probe and the Layer 2 bring-up test-card hook are retired, both
  having answered their questions long ago. The bare-metal isolation
  ladder and the status helpers it shares are untouched.
- `tests/palette.dsf` and a `-Palette` harness leg assert at the byte
  level that extended `INK`, `PAPER` and `BORDER` parameters reach the
  compiled database unfolded, and drive 200 distinct combinations
  against the 128-pair table so the reclaim and eviction paths execute.
- 64K of banks released to the allocator. The database reservation was
  8 banks (128K) for a database the interpreter can never address more
  than 64K of, so it is now 4. On a 1MB machine the pool grows from 14
  banks to 18, which is 29% more room for the picture cache and sampled
  audio; on a 2MB machine, from 78 to 82.
- **Behaviour change:** a `GAME.DDB` over 64K is refused at boot with
  `NextDAAD: DDB oversize - E2`. It previously loaded, with everything
  past 64K unreachable by any pointer.
- The DEBUG allocator selftest works again. Its expected free-bank
  counts still counted a bank that had been withdrawn for video use, so
  it had been failing its first check, and its verdict was the one boot
  diagnostic never replayed onto the tilemap - so the failure was
  printed where nothing could show it.
- DEBUG video-page space reclaimed: the tick-based frame-timeline
  instrument is gone - the per-phase accumulators, `vid_tl_stamp` and
  its five frame-loop call sites, the CTC ISR's tick counter, the
  LNF/LNL raster probe, and the five phase rows and TOT total from the
  report. It measured phase occupancy in video-CTC ISR ticks, a clock
  that is structurally blind to a suppressed interrupt, and the
  investigation it was built for ended by finding the instrument itself
  was the artifact. The PLAY= wall-clock bracket, which exists because
  of exactly that, and the ERR/OP/POS/PASS abort breadcrumbs remain, on
  a three-row report. 582 bytes back: the two tightest pools in the
  DEBUG image go from 49 and 21 bytes free to 308 and 344. No Release
  change - the binary is byte-identical.
- A `GAME.DDB` compiled for another computer is now refused at boot with
  `NextDAAD: DDB wrong machine - E4` instead of loading and then
  misbehaving. Ten of the twelve targets DRC can compile for - CPC, C64,
  MSX, PC, Atari ST, Amiga, PCW, CP/M, Plus/4 and jDAAD - passed the old
  version and magic-number checks unchanged, then read every text and
  process through pointers based at an address the Spectrum never used.
  Only the machine is tested; Spanish and English databases both load as
  before.

## v0.4.0 - 10/08/2026

- Games can change text font while they run. `GFX n 16` installs font
  n: 0 is the base font - the embedded table, then `FONT.CHR` over it
  if one is staged - and 1 to 9 select `FONT1.CHR` to `FONT9.CHR`.
  `PART<m>\` overrides apply per number, as they already did for
  `FONT.CHR`. The tilemap reads the glyph table live, so a switch
  restyles text already on screen with no redraw. Sub-command 16 and
  not 15, because 15 is `XSPLITSCR` on CPC and C64 and a ported game
  using it would otherwise change font instead of doing nothing.
- `MOUSE n 5` (`POINTERMS`) honours its parameter, which it previously
  accepted and discarded. Shape 0 is the base pointer, 1 to 9 select
  `POINTER1.SPR` to `POINTER9.SPR`. Selecting the shape already
  installed skips the card read but still re-uploads the pattern and
  re-arms it, so the documented `POINTERMS` then `SHOWMS` sequence
  keeps its guarantee. The hotspot set by `DELTAXMS` and `DELTAYMS` is
  not touched by a shape change.
- The built-in mouse pointer is a conventional arrow cursor in place of
  the solid diagonal triangle, and is now held as a pristine copy
  separate from the live upload buffer, so `MOUSE 0 5` can restore it
  after a numbered shape has overwritten it.
- A missing or wrong-size font or pointer file stays a silent no-op:
  whatever is installed remains and the game plays on.
- The kit stages `FONT1.CHR` to `FONT9.CHR` and `POINTER1.SPR` to
  `POINTER9.SPR`, converts `IMAGES\POINTER.png` and `IMAGES\POINTER1.png`
  to `POINTER9.png` with gfx2next, and converts a kit-root `FONT.ch8`
  or `FONT1.ch8` to `FONT9.ch8` with `fontconv.ps1`. A ready-made
  `.CHR` or `.SPR` still wins over a converted source of the same
  number.
- `fontconv.ps1` gains `-Base`, which pads a 768-byte classic charset
  against a font you supply rather than the kit default, so a second
  font keeps the glyphs you defined in the first.
- The build now fails when a converted pointer is not exactly 256
  bytes instead of staging it. A 32x32 source produced 1024 bytes at
  exit 0, which the interpreter then rejected silently, so the author
  saw no error from either end.
- Deleting a numbered font or pointer source no longer leaves its
  converted file behind in `RELEASE\`.
- A failure inside the multi-part build loop returns exit code 1. It
  printed the error and stopped, but reported success to anything
  checking the exit code.
- The video player's DMA transfers can now be interrupted by the audio
  ISR instead of blocking it (interrupt-controller-guarded, DI
  brackets removed). Verified on hardware; no user-visible behaviour
  change beyond steadier audio timing during video playback.
- Sampled effects (`SFX n 1` / `SFX n 2`) now play on either of two
  independent hardware channels, mixed together and both centred, so
  two effects can sound at once. Auto-allocation prefers the channel
  already caching the number, then an idle channel, then steals a
  one-shot over a loop (oldest first); a channel can be reserved
  outright with the new sub-commands 11-14 (play once/looped, pinned
  to channel 1 or 2) and released with 15/16 or the existing 5 (now
  the documented superset: stops both sampled channels and the AY
  effect, releasing both reservations). `SFX 255` still always plays
  from the AY bank and never reserves a channel.
- A sampled effect's length is no longer bounded by the old 1 MB
  payload ceiling or by free memory at all. Files up to 24K per
  channel stage into a fixed window and replay for free on every
  re-trigger; larger files stream from the card, and a re-trigger on
  the channel still holding the file reuses what that channel has open
  instead of searching the card again, so a repeat play costs only a
  window refill. Streamed effects have a brief last-sample hold rather
  than silence at a looping effect's seam. A file split across more
  than 8 SD card fragments is refused, the same ceiling streamed video
  already uses - defragment the card.
- The recommended WAV sample rate is now 15625 Hz, which divides the
  hardware's own timing clock exactly on six of the eight video modes.
  16000 Hz - what existing NextDAAD samples use - remains fully
  supported: the clock varies by video mode and 16000 rarely divides it
  exactly, so it plays a little sharp on most modes, up to about 0.7%
  in the worst case and inaudible in practice; the supported range is
  unchanged at 3500-20000 Hz. Re-triggering an effect re-derives its
  pitch from the video mode active at that moment, so a mode change
  between triggers no longer leaves it playing at the old mode's pitch.

## v0.3.2 - 07/08/2026

- Location pictures can have holes. The reserved palette index moved to
  255: paint the Spectrum Next's standard transparency magenta,
  #FF00FF, into that slot and pixels drawn with it show the text layer
  through. Quantize to 255 colours (indices 0-254) and leave slot 255
  unused when you do not want transparency - the kit converts the PNG
  you supply as-is, it does not re-quantize. Uncompressed
  location art and title screens are audited after conversion and
  warned about; COMPRESS=1 output cannot be checked, because a
  compressed file has no readable palette.
- The screen no longer shows a white background before a game's first
  picture, or in any area a game has not painted. The tilemap was
  filling those cells with white paper while claiming to make them
  transparent.
- The authoring kit's documentation is now a generated HTML manual at
  `authoring-kit\docs\`, written as Markdown in `manual\` and built by
  `scripts\build_manual.py`. The five stand-alone guides are gone and
  their content redistributed: `SETUP.md` across getting-started,
  graphics, audio, video, customising, multi-part-games, daad-v3,
  reference/limits, reference/symbols and reference/video-delivery;
  `DIVERGENCES.md` across platform-notes, known-differences and
  daad-v3; `VIDEO-PRESETS.md` into video; `NX2-FORMAT.md` into
  reference/picture-format; `lib\videnc-README.md` into
  reference/video-format. Dropped rather than moved: DIVERGENCES
  section 7 (the reference-interpreter defect table) and section 8
  (provenance). Older entries below that name a deleted file refer to
  it under its old name; the mapping above is where its content now
  lives.

## v0.3.1 - 04/08/2026

DAAD compliance sweep. NextDAAD now executes real DAAD databases with
reference-correct behaviour across messages, object resolution, flags
and refusal semantics, and accepts DAAD V3 databases so the standard
DAAD-READY ZX Next authoring path works unmodified. Correctness only;
no new features beyond V3.

Three long-standing questions were settled by scripted measurement of
the original ZX Spectrum 48K interpreter rather than by argument: the
convertible-noun threshold, the QUIT/END confirmation input model, and
the PARSE 1 rule. Where NextDAAD deliberately still differs from the
reference interpreters, the reasons are now written down for authors
in `authoring-kit/DIVERGENCES.md`.

Reference divergence rulings: where the two reference interpreters
disagree with each other, three cases were settled rather than left
open. Flag 50 (the DOALL object) stays a flat global as msx2daad has
it, so jDAAD's per-level save/restore across PROCESS is the deviation
- do not carry flag 50 across a PROCESS call. COPYOO keeps jDAAD's
flag-1 adjustment, below. PUTIN/TAKEOUT's composite spacing took
neither reference wholesale: msx2daad's leading space, jDAAD's absent
trailing one.

### Breaking change: mono cutscene audio is gone

`--mono` no longer exists. Cutscene audio is stereo, always. Mono cost
more playback time than it saved and made no audible difference
against 8-bit sound, so it was not worth keeping. A mono source still
needs nothing from you - the encoder puts it on both channels
automatically, as it always did.

If a game or a `CONFIG.BAT` still carries `--mono` in `VIDOPTS` or
`VIDOPTS_NNN`, the build now stops on it with an unrecognised-argument
error from the encoder. Delete the option; nothing replaces it.

### Video

- A video file can now be up to 256 MB, lifted from 16 MB. An
  uncompressed clip goes from about fifteen seconds to about four
  minutes at full screen; a compressed clip is limited instead by a
  frame count worth roughly 43 minutes at 25 fps. The encoder checks
  both before it writes anything, so an over-size clip is refused at
  build time with a message naming the limit and the longest clip
  your shape and frame rate can reach - it used to write a file the
  player then refused to open.
- The mid-clip pause is gone. A long clip with no cuts used to hold
  the picture still for about a sixth of a second every few seconds,
  while the whole screen was refreshed at once. That refresh is now
  spread across ordinary frames, so nothing stops. `--kf-cadence
  SECONDS` (default 5, 0 disables) still sets how often it happens,
  and still costs nothing measurable at the default.
- Half-rate clips play at their true rate. A 12.5 fps streamed clip
  ran slightly slow, with the audio buffer running dry underneath it.
  Both are fixed, and the encoder now allows for what the slower rate
  costs when it sizes a clip to the card.
- Keyframes no longer hitch: keyframe bursts are paced to fit inside
  the frame period at every budget, removing the once-per-keyframe
  stutter on streamed clips.
- The audio frame-rate floor is lower: 10.17 fps, down from 24.4, at
  no extra memory cost. Half-rate encodes of demanding clips are a
  real option now - 12.5 fps doubles the byte and decode budget per
  frame, and divides the 50 Hz display evenly so playback cadence
  stays smooth.
- Uncompressed (direct) playback got faster: the at-rate ceiling
  grows from 256x133 to 256x153 at 25 fps, and full-screen 320x256 at
  12.5 fps now plays - pixel-perfect video at the full display size
  for content that delta compression handles badly.
- Sources that are not 25 fps (most footage: 23.976/24/29.97/30) are
  now retimed by blending instead of dropping frames, removing the
  motion stutter the old method caused. Automatic when the source
  rate differs from the target; `--retime drop` restores the old
  behaviour, `--retime mci` selects motion-compensated interpolation
  for slow pans. Genuine 25 fps sources are untouched. Note: on
  uncompressed (direct) encodes the blend's mixed frames are
  faithfully visible; `--retime drop` or `mci` may look better there.
- `--prefilter` (opt-in, off by default): a light denoise before
  scaling, for grainy or noisy sources. Grain is detail the
  compressed route pays for on every single frame, so giving up a
  little of it buys back room for everything else in the picture.
  Bare `--prefilter` uses a conservative setting; it buys nothing on
  an uncompressed encode, where a frame costs the same whatever is
  in it.
- Removed: `--ocopy` (offset copy) and `--approx-cuts` (cut
  approximation). Neither improved the picture, and offset copy made
  it worse.
- Stale-picture recovery now works: the checks that should force a
  keyframe when the picture has drifted too far from the source were
  structurally unable to fire; they now trigger on genuinely broken
  screens without disturbing clips that were already acceptable.
- Streamed auto-budgets are derived slightly more conservatively, so
  at-capacity clips keep a safety margin against stutter.
- `--tile-slack 0..1` (default 0): lets the delta scheduler spend a
  bounded slice of the supply margin on finer-grained updates - a
  per-clip quality/margin trade for sustained-motion content.

### Fixes

- Object names are no longer article-stripped when they are listed.
  LISTOBJ, LISTAT, the inventory and LOOK print the object text exactly
  as authored - "a pair of dungarees", not "pair of dungarees" -
  matching DAAD Ready's own ZX Next interpreter and both reference
  interpreters. The strip was being applied on every path instead of
  only to message substitution.
- Substituting an object name into a message now removes only a leading
  "a ", "an ", "some " or "the ", whatever the case, and keeps any
  other first word. So "rusty sword" substitutes as "rusty sword"
  rather than "sword". jDAAD removes the first word whatever it is;
  NextDAAD deliberately does not, because it destroys descriptive text -
  in one surveyed game it was deleting the character's name from every
  object described as "'Alapetia'; a wig maker". The trade is that a
  game written for the old behaviour, with object texts like "my
  wallet", will now read "the my wallet" in a message that supplies its
  own article. See `authoring-kit/DIVERGENCES.md`.
- An object text with no space in it used to print nothing at all, in
  listings as well as substitutions. It now prints.
- The capitalising `@` escape, which applies to Spanish databases only,
  now capitalises the first character of a name that carries no
  article, not just one that followed a stripped article.
- Abandoning an object name part-way through a compressed token no
  longer leaks a level of the text reader's stack, which could leave
  the following text reading from the wrong place. This affected the
  existing "." truncation rule as well as the new article scan.
- PICTURE and MOVE now mark the process table done, matching both
  reference interpreters. PICTURE marked it nowhere at all; MOVE marked
  it only when it found a connection. Both now mark it on every exit,
  including their failing ones. This is visible to `ISDONE`/`ISNDONE`
  only when the condact under test is the first Action in its table.
  One authoring pattern changes: a `PROCESS` whose table is just a
  `MOVE`, tested afterwards with `ISNDONE` to print "I can't go in that
  direction", no longer prints it - the failed MOVE now marks the table
  done, so the `ISNDONE` fails and the entry stops. It behaved that way
  on both references all along. Test the movement directly instead:
  MOVE is itself a condition, so let it gate the entry and put the
  message in the following entry, which reads the same on every
  interpreter. The same applies to PICTURE, which still fails its own
  entry when no art loads.
- Flags 37 (objects carried) and 52 (strength) are no longer
  pre-initialised to 4 and 10 and now start at 0, matching both
  references - neither pre-initialises them, and both write the pair
  only in `ABILITY`. Set your own limits in your RESET process with
  `ABILITY`, or with `LET fMaxCarr` / `LET fStrength`. Every corpus game
  and `STARTER.DSF` already does, so a game started from the kit is
  unaffected; a game that set neither could carry four objects here and
  none anywhere else, and now carries none everywhere.
- Compiling with DRC's debug flag no longer breaks the game. The
  markers DRC writes into the process tables for the ZEsarUX debugger
  were being read as `NEWTEXT`, so every marker silently threw away the
  rest of a multi-command order - a debug build stopped obeying commands
  half way through, with no error and nothing on screen to explain it.
  NextDAAD now steps over them, so a debug build plays exactly like a
  normal one. Every other DAAD interpreter still has this bug; see
  `DIVERGENCES.md`.
- `ISDONE` and `ISNDONE` now report everything done since the current
  process table was entered, which is what both reference interpreters
  do. Previously they reported only the last sub-process that ended, so
  an `ISDONE` with no `PROCESS` in front of it read a stale result from
  whichever table happened to finish last. `SKIP` and `REDO` no longer
  count as actions for this, again matching both references. The common
  idiom - `PROCESS n` followed by `ISDONE` - behaves exactly as before.
- The `@` message escape now substitutes the referenced object's name
  only in Spanish databases, matching jDAAD and DAAD Ready's own escape
  table, where `@` is "the same as the underscore, but the article has
  its first letter uppercased - only works for Spanish interpreter". In
  an English database `@` is an ordinary printable character, so a
  message containing `-@@-` now prints `-@@-`. It used to substitute in
  every language, which silently ate any literal `@` an English message
  contained. The underscore is unaffected and still substitutes in
  every language.
- Sampled sound effects no longer distort while a picture is being
  drawn. An effect playing across a location picture or any screen
  redraw came out buzzy and rough - a grating edge on the sound that
  cleared the moment the picture finished. It affected every game
  using sampled effects, on every build, from the day sampled effects
  were added.
- Location pictures draw slightly faster, out of the same work.
- A video file stored in exactly 32 fragments on the SD card was
  falsely refused. The real limits are now enforced and documented:
  resident clips up to 32 fragments, streamed and direct clips up to
  8 (defragment the card or re-copy the file if a clip is refused).
- The '!' glyph did not read as an exclamation mark; redrawn to match
  the font's stroke and baseline (kit default.chr updated to match).
- A video that fails to open now says why on screen (VID FILE?/VID
  FMT?/VID NOBANK2/VID SIZE?/VID FRAG?) instead of silently skipping
  the cutscene.

### DAAD V3

- Version 3 databases load and run. Header version 2 or 3 is accepted;
  everything version-specific is gated on the loaded header, so a
  version 2 database behaves exactly as it did before.
- V3 condacts implemented: XMES (120), INDIR (122, second-parameter
  indirection - the one DRC emits automatically and cannot be avoided
  in a V3 database) and SETAT (124, set/clear/toggle an attribute
  bit). Under version 2 all three still raise runtime error 5, as
  both references do.
- V3 flag 53 bits: bit 0 (DOALL found no objects, set at DOALL entry
  and cleared on the first object found), bit 1 (alternative attribute
  flag bank at 91 rather than 59, honoured by HASAT, HASNAT and SETAT
  alike), bit 4 (a preposition preceded noun 1), bit 5 (an
  unrecognised word followed the verb). Bit 2 (suppress Spanish
  enclitic pronouns) has nothing to suppress here - see below.
- `PAUSE 0` under V3 means "wait for a key" (the GETKEY keyword), not
  "wait 256 frames".
- `SYNONYM` no longer marks the entry DONE under V3, and still does
  under V2 - the DAAD platform split, with Z80 on the marking side.
- The authoring kit now compiles `-v3` by default, matching DAAD
  Ready's own ZX Next build script, so a DSF authored elsewhere in the
  DAAD ecosystem for this target builds here in the dialect its author
  compiled against. Both DRF sites carry the flag - the main game and
  each `PART<n>\` part - because every part of a multi-part game must
  be the same dialect. An existing version 2 game needs three checks
  before you trust a V3 build of it (SYNONYM done-marking, `PAUSE 0`,
  and flag 53 bit 1): migration notes in
  `authoring-kit/DIVERGENCES.md` section 6, "Moving your game to V3".
  The bundled starter game passes all three and compiles
  byte-identically in either dialect apart from its version byte. To
  stay on version 2, remove `-v3` from `lib\ddb.bat` and `BUILD.BAT`.

### Object interaction and messages

- GET, DROP, WEAR, REMOVE, PUTIN and TAKEOUT print their success
  messages (SM36/SM37/SM38/SM39, and PUTIN/TAKEOUT's composite
  SM44/SM45/SM51 output). The objects always moved; the player was
  simply never told. Most visible with GET ALL and DROP ALL, which
  were completely silent. The composite's final form is the leading
  message, a space, the container's name, then SM51 with no space
  before it - so a stock SM51 of "." renders "The hat is in the old
  box." and not "... the old box ." The same form covers AUTOP, AUTOT
  and TAKEOUT's two refusal messages, which share the helper.
- Refusal check order restored across the whole family, so the right
  refusal message appears: DROP of an object lying at the player's
  location answers SM49 rather than "I don't have one of those"; WEAR
  tests location, worn and carried before wearability, which makes
  SM49 reachable at all; REMOVE produces SM23 ("I'm not wearing one of
  those") where it previously used SM50 for both cases; GET tests
  weight before the hands-full count, which decides whether a GET ALL
  against an over-strength load stops dead or keeps going.
- A refusal now performs NEWTEXT, so it aborts the rest of a compound
  order. `GET SWORD AND KILL ORC WITH IT` no longer attacks the orc
  when the sword was refused. OK (condact 23) deliberately does not -
  a successful entry ending in OK keeps the rest of the order alive.
- The AUTO- family distinguishes "there is no such object anywhere"
  from "that word is not an object": SM8 is printed for the latter, as
  both references do.
- TAKEOUT performs the weight check it never had.
- Substituted object names are truncated at the first "." (both
  references do this), so one `/OTX` entry can serve as both a short
  name and a longer description. Plain LISTOBJ/LISTAT output is not
  truncated.
- In a Spanish database, `@`'s capitalisation now actually happens. A
  register clobber in the message seek meant it had never fired at
  all, and whether the branch was even reached depended on where the
  database happened to load. (What `@` does per language is covered
  under Fixes, above.)

### Object resolution

- Extended object attribute bytes are loaded in the right order.
  `HASAT n` for attributes 0-7 was reading attributes 8-15 and vice
  versa, silently corrupting every attribute test in every game.
- A bare noun resolves against an object that carries an adjective:
  `GET LAMP` finds a "QUAINT LAMP". A full adjective match still wins
  over a partial one, so disambiguation between "RUSTY SWORD" and
  "SHINY SWORD" is preserved.
- Search priority restored for the whole AUTO- family and WHATO. The
  "anywhere" sentinel collided with the object-carried location value,
  so every "carried" pass was really an "anywhere" pass and could
  match objects that had never been created. This also made AUTOT able
  to take an object out of a container the player was nowhere near.
- WHATO with no match clears flags 54-59 instead of leaving the
  previous object's data in them.
- SWAP is a raw exchange that no longer adjusts flag 1 (swapping two
  carried objects used to leave it two too low) and sets the
  referenced object; COPYOO sets the referenced object and, unlike
  SWAP, does adjust flag 1 - it is a one-way move that can take an
  object out of the player's hands, so the carried count owes it a
  decrement.
- Zero-weight containers are magic bags: their contents no longer
  transmit weight.

### Listing and display

- LISTOBJ and LISTAT honour flag 53 bit 6: clear (the default) lists
  one object per line, set gives the continuous "a, b and c." form.
  The continuous form used to be forced, which is not DAAD's default.
- Flag 53 bit 7 ("objects were listed") is maintained on both the
  LISTOBJ and the LISTAT path, set when objects were listed and
  cleared when none were.
- An empty LISTAT prints SM53 alone, with no extra newline.
- A listing no longer overwrites the referenced object. Any LISTOBJ or
  LISTAT silently re-pointed flags 51 and 54-59 at the last object it
  listed.

### Flow control

- A DOALL that finds no matching object performs NEWTEXT and NOTDONE.
  A DOALL that iterated and then ran out still completes DONE - the
  two cases are distinct and were merged.
- `EXIT n` with n non-zero reinitialises windows, flags and objects
  and restarts the game. It used to do nothing at all.
- `WINDOW n` with n out of range keeps the current window instead of
  masking to window 0.
- An out-of-range location raises runtime error 1 ("invalid location")
  rather than error 7 ("bad message").
- MOUSE sub-commands 4-7 are implemented: GETFINEMS (fine position
  into three flags), POINTERMS (re-upload the built-in pointer into
  sprite slot 0), DELTAXMS and DELTAYMS (the pointer hotspot offset -
  not movement deltas, despite the symbol names). RESETMS also clears
  the hotspot now.
- RANDOM and CHANCE use a real 16-bit xorshift (period 65535) with
  uniform output scaling. The old generator was degenerate: it could
  return only six distinct values in a repeating cycle of eight, and
  CHANCE 50 fired 62 per cent of the time. Any game whose behaviour
  depended on the old sequence will now differ.

### Parser and input

- `PARSE 1` re-parses the quoted section of the last order, so
  `SAY "..."` style commands work. The rule was measured on the
  original interpreter and no reference implements it correctly:
  whether a quoted section exists decides whether the sentence flags
  are refilled, and what it contains decides the condition.
- `INPUT stream options` switches the active window for the duration
  of the input and restores it afterwards.
- QUIT and END read a LINE at the confirmation prompt - the reply is
  echoed live and nothing happens until ENTER. NextDAAD used to act on
  a single keypress; measurement of the original settled it against
  NextDAAD, which was the outlier of three.
- The convertible-noun threshold is 40, not 20: a bare noun with a
  vocabulary id below 40 acts as a verb. Measured on the original.
  Behaviour change worth knowing about - any noun numbered 20-39 now
  acts as a command when typed on its own.

### Flags

- Flag 29 (graphics flags) reads 129 - bit 7 because Layer 2 location
  graphics exist, bit 0 because the MOUSE condact is implemented. It
  was never written at all, so a period game gating its picture
  drawing on `HASAT GMODE` drew nothing on a machine whose headline
  feature is Layer 2 artwork.
- Flag 62 (screen mode) reads 144 at initialisation.
- Flag 61 is cleared whenever flag 60 is written, matching INKEY's
  documented pair behaviour.

### Audio

- BEEP plays the note and the length the compiler actually emitted.
  DRC deliberately swaps BEEP's two parameters for ZX targets, so the
  interpreter was reading the tone as a duration and the duration as a
  pitch: most authored BEEPs played a wrong note or were silently
  dropped.
- BEEP's tone ceiling is 238 rather than 222, which recovers the top
  eight semitones of octave 8 - the range DRC can actually emit.
- Two AY music symptoms are still open and not fixed here: distortion
  when all nine channels are driven at once, and a tune restarting at
  a lower tone after STOPM. Both were investigated for this release
  without a cause being found.

### Compatibility

- Save format is unchanged, and saves made before this release load
  normally. They carry the old VALUES of flags 29, 53 and 62, though:
  an older save restores flag 29 as 0, so a loaded game will take
  the no-graphics branch of `HASAT GMODE` until something rewrites the
  flag. Start a fresh game to pick up the new flag values.
- Behaviour changes are the point of this release. A game tuned around
  any of the old behaviour above - the silent GET, the forced
  continuous listing, the old RNG sequence, the 20 convertible-noun
  threshold - will play differently.

### Authoring kit

- New `DIVERGENCES.md`: the register of places where NextDAAD
  deliberately differs from the reference DAAD interpreters, with what
  each reference does, what NextDAAD does and why, and what it means
  for a DSF. Also lists the reference-interpreter defects found while
  adjudicating, so a difference against one particular reference is
  not mistaken for a NextDAAD fault.
- New `VIDEO-PRESETS.md`: how to choose video settings for your own
  footage. Which of the two routes suits which kind of clip, six
  ready-made blocks of settings to copy, a step-by-step ladder to
  work down when a clip bands, how much card space a clip costs and
  how long one can run, and what each on-screen video error means.
- New `VIDTUNE.BAT`: a video tuning window. Pick a clip, preview a
  segment of it, change the shape, frame rate, dither and the rest,
  encode and accept - the settings are written into `VIDOPTS_NNN` in
  `CONFIG.BAT`, so the next build reproduces exactly what you
  previewed. Ships ready to run; no Python needed.
- `SETUP.md`: MOUSE sub-command table updated for the full 0-7 set,
  BEEP parameter order and tone range documented.

## v0.3.0 - unreleased

### Video

- L2 snapshot/restore: the game's visible picture surface and its
  palette are snapshotted at video start and restored automatically at
  exit, while the screen is still hidden. The post-video redraw
  convention is retired - games no longer need PICTURE/DISPLAY (or the
  starter's PROCESS 7) after a cutscene; CLS+RESTART remains a
  scene-change choice. Costs 3 (256x192 game) or 5 (320x256) pool
  banks per session, 0 with L2 hidden; reservation failure refuses
  the video (VID NOBANK2). Back surface is undefined across a video.
- NXV v2 replaces NXV v1 outright - v1 files no longer play, re-encode
  from source. FLIC-lineage delta format (SKIP/RUN/COPY/palette opcodes
  over the Layer 2 surface, keyframes composed hidden and flipped
  atomically, scene-scoped adaptive palettes), roughly 7:1 smaller
  files. Format frozen 2026-07-25 on silicon bench evidence.
- Shapes replace the five fixed profiles: presets full 320x256,
  16:9 320x192, scope 320x144, classic 256x192, classic-wide 256x144,
  plus any explicit WIDTHxHEIGHT and --aspect free-height derivation
  (true 2.35:1 scope). fps is free (default 25) above the audio floors:
  stereo 24.40, mono 18.22.
- Delivery unified and automatic: resident (file fits the bank pool),
  ring-streamed (prefetch ring of pool banks, files bigger than the
  pool), or direct-served (encoder-hinted uncompressed, straight from
  SD). All strictly at true rate; direct-serve gate is unconditional
  (TIGHTEN ruling 2026-07-26, no slow-playback opt-out).
- Encoder: quality-maximalist dual-budget rate control at
  silicon-measured prices; encode-time supply gates refuse infeasible
  encodes with named remedies (at-rate direct envelope, smaller shape,
  lower fps).
- Streaming budget is derived per clip, not guessed: --stream-budget
  now defaults to an automatic search for the highest budget the SD
  wire carries, targeting 0.90 mean utilization (margin under the 1.00
  refusal line, because a mean at the ceiling still bands and judders),
  and the encoder reports what it chose. An explicit --stream-budget
  still overrides it. The kit no longer ships per-clip budget values.
- Exit-order fix: Layer 2 hidden across the mode restore - kills the
  exit flash when a mode-0 video ends inside a 320-wide game.
- Kit: VIDPROFILE replaced by VIDASPECT (preset/WIDTHxHEIGHT/aspect
  number; old name maps for one release) plus VIDFPS, VIDOPTS and
  per-video VIDOPTS_NNN; shape-quality guidance in SETUP.md; demo
  clips re-encoded (001 full, 002 16:9).
- Breaking hardware requirement: video needs a 2MB Next (the standard
  fit on issue 2 boards and later) - a 1MB machine has too small a
  pool to hold or stream clips reliably.
- Fixed: multi-PSG AKY tunes left PSG 3 unparked on video entry,
  an audible frozen tone under video. Entry now parks all three PSGs.

## v0.2.0 - 23/07/2026

Cutscene video playback, hardware-measured performance work,
and a self-contained authoring pipeline.

### Video

- New native NXV video format. One parameterized
  container: self-describing header, 512-byte-block-aligned sections,
  per-frame adaptive palettes, full-rate audio (stereo 15625 Hz or
  mono 23325 Hz), play-once and loop.
- Five encoding profiles, all verified inside their frame budgets on
  real hardware: N0 cinema 320x256@12.5, N1 classic 256x192@20,
  N2 widescreen 256x144@25, N3 widescreen XL 320x192@16.67,
  N4 epic 320x120@20.
- Video player: raw SD streaming (persistent CMD18 window, no esxDOS
  in the hot path), double-buffered per-frame palette apply (palette
  sparkle eliminated), presentation isolation (tilemap hidden and
  fallback black around the video), cheap loop restart (no file
  reopen, header read skipped on rewind).
- AY music is parked cleanly during video playback and resumes after.
- videnc.py encoder: NXV output with profile auto-selection,
  center-crop, clipping, mono and no-palette options.

### Performance

- Codebase-wide optimization: engine dispatch (MUL-based, ~96T saved   per condact on hot paths), overlay routine slimming, alternate-register-set residency
  in the video gap path, unrolled transfer runs with computed entry.
- Silicon-measured throughout: the SD SPI sustained floor
  (~22T/byte effective) was established by emulator-vs-hardware
  differential measurement and every profile budget derives from it.

### Fixes

- Keyboard symbol-shift map off-by-one (comma read as period, and
  every symbol from F onward shifted) - an escaped backslash
  assembled as two bytes.
- CAPS+2 caps-lock now toggles instead of typing a literal 2.
- Font glyphs: proper ampersand at $26 and pound sterling at $60
  (genuine 48K ROM shapes; the inherited Spanish-lineage DAAD font
  carried a euro sign and apostrophe there).
- Layer 2 exit state after 256x192 video in a 320x256 game left to
  the game redraw convention (see SETUP.md - PICTURE/DISPLAY or
  CLS+RESTART after a cutscene).

### Authoring kit

- mp4-to-NXV cutscene pipeline in BUILD.BAT: drop VIDEO\NNN.mp4 in
  and the build encodes it (cached beside the source, re-encoded only
  when the source changes; VIDPROFILE knob, auto by default).
- videnc.exe shipped with the kit - no Python needed;
  ffmpeg is the only extra download for video authoring.
- Starter template demonstrates both post-video restore conventions.
- Stale-clean fix: removed audio sources no longer leave their old
  WAV staged in RELEASE.
- Kit interpreter republished (plays NXV).

## v0.1.0 - 20/07/2026

Initial release. DAAD interpreter for the ZX Spectrum Next:
all 128 condacts (CALL as a documented no-op), DDB loading and
validation, the DAAD window system, parser, process engine and object
model, Layer 2 location graphics (raw and ZX0-compressed, embedded
palettes), AY music (AKY and streamed AYS) with sound effects and
BEEP, digitised sample playback, Kempston mouse with hardware sprite pointer, boot title
screens, native multi-part games with
part-transparent saves, SAVE/LOAD/RAMSAVE, and the authoring kit
(single-click build from DSF source plus asset conversion).
