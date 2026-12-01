# NextDAAD authoring manual

Everything you need to build a DAAD game for the ZX Spectrum Next.

## Find it fast

- Which flags can I use? - [Flags](reference/flags.md#flag-map)
- What does `GFX n 22` (or any `GFX`, `SFX`, `MOUSE` or `EXTERN` value) do? - [Condacts on the Next](reference/condacts.md)
- My game shows `E1`, or the build stopped with a message - [Messages and errors](reference/messages.md)
- What survives `RESTART`, `LOAD` or a part switch? - [What survives what](reference/persistence.md#the-table)
- Where do my settings go? - [Configuration](configuration.md)
- How big can my database, a song or a sprite set be? - [Limits](reference/limits.md#at-a-glance)
- My game behaves differently than on another interpreter - [Porting from other interpreters](porting.md)
- Can I test this in an emulator? - [Testing your game](testing.md#emulators-and-real-hardware)
- How do I put text over a picture? - [Text over a picture](screen-and-text.md#text-over-a-picture)
- Which video route should this clip take? - [How the build chooses](video.md#how-the-build-chooses-and-when-to-choose-yourself)
- I want a hint book, a clock or a timer without writing assembler - [Ready-made externs](extern-collection.md)
- Where did a page go? - every old page address still opens, with links to where its contents now live - see [Old page addresses](index.md#old-page-addresses)
- Every page, A to Z - [Index](index.md)

## Start here

- [Installing the kit](installing.md) - what you need, Windows and Linux setup
- [Your first game](first-game.md) - your game folder, building and running, what comes out
- [Configuration](configuration.md) - every setting and where it goes
- [Testing your game](testing.md) - emulators, real hardware and 60 Hz displays
- [Updating the kit](updating.md) - what an update replaces, and older kits

## Adding to your game

- [Pictures](pictures.md) - location pictures, title screens, transparency, positioned pictures
- [Screen and text](screen-and-text.md) - text over pictures, 40 columns, colours, the parser cursor
- [Picture effects](picture-effects.md) - buffered reveals, palette entries, colour cycling, fades
- [Animated sprites](sprites.md) - sprite sheets, starting and stopping sets, budgets
- [Fonts](fonts.md) - custom fonts, numbered fonts
- [Mouse](mouse.md) - the pointer, custom pointer artwork
- [Audio](audio.md) - music, sound effects, sampled sound, volume and pan
- [Video](video.md) - cutscenes
- [Loader intro](intro.md) - a slideshow with music before the game starts
- [Multi-part games](multi-part-games.md) - splitting a game across several databases
- [DAAD V3](daad-v3.md) - using a version 3 database
- [Ready-made externs](extern-collection.md) - the kit's extern modules: hints, clocks, timers, fades, a ticker and more
- [Writing your own extern](externs.md) - your own machine code via EXTERN, CALL and the frame interrupt

## Tools

- [Debugger](debugger.md) - stop a running game, step through your source, watch and change flags and objects

## Reference

- [Condacts on the Next](reference/condacts.md) - every `GFX`, `SFX`, `MOUSE` and `EXTERN` value
- [Flags](reference/flags.md) - who owns each flag, and what the interpreter sets
- [What survives what](reference/persistence.md) - game state across `RESTART`, `LOAD`, parts and cutscenes
- [Messages and errors](reference/messages.md) - every build, start, runtime and debugger message
- [Limits](reference/limits.md) - every size and ceiling
- [Porting from other interpreters](porting.md) - how this target differs, and what to write instead
- [What changed](changes.md) - author-visible changes by version
- [Index](index.md) - every page of the manual, A to Z

## File formats, for tool writers

- [Picture format](reference/picture-format.md) - NX2, NXI and NX3
- [ANI format](reference/ani-format.md) - animated sprite sets
- [Video format](reference/video-format.md) - NXV and the encoder options
- [XBN format](reference/xbn-format.md) - the extern binary header, validation and service table
