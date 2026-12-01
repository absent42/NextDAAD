# NextDAAD authoring manual

Everything you need to build a DAAD game for the ZX Spectrum Next.

## Start here

- [Installing the kit](installing.md) - what you need, Windows and Linux setup
- [Your first game](first-game.md) - your game folder, building and running, what comes out
- [Configuration](configuration.md) - every setting and where it goes
- [Testing your game](testing.md) - emulators and real hardware
- [Updating the kit](updating.md) - what an update replaces, and older kits

## Adding things to your game

- [Pictures](pictures.md) - location pictures, title screens, transparency, positioned pictures
- [Screen and text](screen-and-text.md) - text over pictures, 40 columns, colours, the parser cursor
- [Picture effects](picture-effects.md) - buffered reveals, palette entries, colour cycling, fades
- [Loader intro](intro.md) - a slideshow with music before the game starts
- [Audio](audio.md) - music, sound effects, sampled sound, SFX sub-commands
- [Video](video.md) - cutscenes
- [Fonts](fonts.md) - custom fonts, numbered fonts, GFX 16
- [Animated sprites](sprites.md) - sprite sheets, GFX 19 to 21, budgets
- [Mouse](mouse.md) - the MOUSE condact, custom pointer artwork
- [Multi-part games](multi-part-games.md) - splitting a game across several databases
- [DAAD V3](daad-v3.md) - using a version 3 database
- [Ready-made externs](extern-collection.md) - the kit's extern modules: hints, clocks, timers, fades, a ticker and more
- [Writing your own extern](externs.md) - your own machine code via EXTERN, CALL and the frame interrupt

## Good to know

- [Debugger](debugger.md) - stop a running game, step through your source, watch and change flags and objects
- [Porting from other interpreters](porting.md) - how this target differs from other DAAD interpreters, and what to write instead
- [What changed](changes.md) - author-visible changes by version

## Reference

- [Picture format](reference/picture-format.md) - NX2, NXI and NX3, for tool authors
- [ANI format](reference/ani-format.md) - animated sprite sets, for tool authors
- [Video format](reference/video-format.md) - NXV and the encoder options
- [Video delivery](reference/video-delivery.md) - how clips are loaded and played
- [XBN format](reference/xbn-format.md) - the extern binary header, validation and service table
- [Limits](reference/limits.md) - sizes and ceilings
