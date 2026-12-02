# Configuration

`CONFIG.BAT` in the kit folder holds every setting with its default
value and a note on what it does. It belongs to the kit and every
update replaces it, so do not edit it. Change a setting by copying its
line into one of the two files below and editing the copy:

- **`<GAME>\<GAME>.CFG`** - settings that belong to one game: `COLS`,
  `COMPRESS`, the video options, and so on. Each game keeps its own, so
  two games never share settings by accident.
- **`CONFIG.local.BAT`** in the kit folder - settings that belong to
  your machine, such as tool folders and `RUN`, plus the `GAME`
  selector. Create it from `CONFIG.local.BAT.sample` the first time.

Your own game's `.CFG` and `CONFIG.local.BAT` are never shipped with
the kit (only the starter's `STARTER.CFG` is), so an update never
touches them.
Both use the same `SET NAME=value` lines as `CONFIG.BAT`, and a line
starting `REM` is ignored, so a line copies between the three files
unchanged. The build only reads these files; it never runs them.

The settings:

| Setting | Meaning |
|---------|---------|
| `GAME` | The game to build: the name of its game folder. Set it in `CONFIG.local.BAT`. Blank = pick one automatically, see [Choosing the game](first-game.md#choosing-the-game). |
| `COMPRESS` | `1` = ZX0-compress pictures (smaller files); `0` = raw. |
| `RUN` | `1` = launch the emulator chosen by `EMULATOR` after a successful build; `0` = build only (the shipped setting; `RUN.BAT` plays the game). |
| `EMULATOR` | The emulator `RUN` launches: `cspect` (blank means this) or `jnext`. See [Running in jNext](testing.md#running-in-jnext). |
| `COLS` | Text columns your game is authored for. Blank = 80 (the default), or `40` for the double-width 40-column mode. Sets the compiler's `-cols` option - the interpreter still boots at 80, so a 40-column game must issue `GFX 1 18` in its init process. See [40-column games](screen-and-text.md#40-column-games). |
| `DAADVER` | DAAD database version. Blank = 3 (the default), or `2` to compile a version 2 database. Applies to the main game and every `PART<n>\`. See [DAAD V3](daad-v3.md). |
| `DAADLANG` | The language your game is written in. Blank = `EN` (the default), or `ES`, `DE`, `FR` or `PT`. `ES` and `PT` compile a Spanish database: the `@` escape and article handling in substituted object names follow the Spanish rules. `DE` and `FR` behave as `EN`. Applies to the main game and every `PART<n>\`. See [Spanish databases](porting.md#spanish-databases). |
| `TOOLSDIR` | Folder holding the tools above. Default `tools`. |
| `GFXDIR`, `ARKOSDIR`, `CSPECTDIR`, `FFMPEGDIR`, `SJASMPLUSDIR` | Where each individual tool lives. Blank means "the folder under `TOOLSDIR`", so leave them alone for the simple layout and set only the ones you keep elsewhere. See [Already have some of these?](installing.md#already-have-some-of-these). |
| `CSPECTCMD` | Linux only: the program that runs `CSpect.exe`. Blank means `mono`. Ignored on Windows. |
| `JNEXTDIR` | The folder holding `jnext.exe`, only for `EMULATOR=jnext`. Blank means `tools\jnext\`; on Linux, blank finds `jnext` on your PATH. |
| `JNEXT` | The full path to the jNext program itself, only for `EMULATOR=jnext`. Overrides `JNEXTDIR`; set it when the program is not named `jnext` or `jnext.exe`, as with a Flatpak launcher. |
| `JNEXTIMG` | The SD-card image jNext downloaded on its first run. Blank means jNext's own copy in your home folder (`.jnext\sdcard\`). The kit copies it and never changes it. |
| `VIDTOOLSDIR` | Same, for the folder holding `videnc.exe` and `vidtune.exe`, which the kit ships. You should not need to set this. On Linux the encoder runs from `lib\videnc.py` and this setting is unused. |
| `NDRCVER` | Normally unset: the compiler version the kit was tested against is pinned in `lib\toolversions.txt` and the build refuses any other. Set it only alongside your own `NDRC` override. |
| `NEXFILE` | The interpreter file to ship. Default `nextdaad.nex`. The build copies it under your game's name - see [What comes out](first-game.md#what-comes-out). |
| `NEXTDAWDIR` | Your NextDAW install, only for `MUSIC NDR` in a [loader intro](intro.md). |
| `INTRONEX` | The loader intro launcher to ship. Default `intro.nex`. |
| `VIDASPECT`, `VIDFPS`, `VIDOPTS`, `VIDOPTS_NNN` | Cutscene encoding - see [Video](video.md). |

**Local overrides.** The build reads three files in turn, and a later
file wins:

1. `CONFIG.BAT` - the kit's defaults.
2. `<GAME>\<GAME>.CFG` - the selected game's own settings.
3. `CONFIG.local.BAT` - your machine's settings.

Every key works the same way: the last file to set it wins, and an
empty `SET NAME=` clears the value. A line in `CONFIG.BAT` is masked
while the same key is set in either of the other two. `GAME` is the one
exception - a game's own `.CFG` cannot choose a different game, so a
`GAME` line there is ignored, with a warning naming the file.

**Copy only the lines you change.** Never copy the whole of
`CONFIG.BAT` into `CONFIG.local.BAT` or a `.CFG`. A full copy pins every
default - the compiler version, file names, tool folders - and from then
on hides any change a kit update makes to them.

vidtune saves its per-video `VIDOPTS_NNN` settings in the game's
`<GAME>.CFG`, so each game keeps its own tuning and kit updates keep
it. See [Video](video.md).
