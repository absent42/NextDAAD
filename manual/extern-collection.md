# Ready-made externs

The kit ships a collection of ready-made externs under `externs\`, one
folder each: the assembly source, a prebuilt `GAME.XBN` you can copy
straight to the card, a `README.md` with the DSF lines that drive it,
and a rebuild script. Every module is a library to use as it comes, no assembler needed:
copy a `GAME.XBN` into your game folder and the build puts it beside
`GAME.DDB` in `DATA\`.

To write an extern of your own, see
[Writing your own extern](externs.md).

## The modules

| Extern | What it does | Function codes (`v` in `EXTERN n v`) | Flags used |
|--------|--------------|----------|------------|
| `playername/` | Asks for the player's name and keeps it with the game: captures the typed line, prints it back, and tests it against a message. Kept in the extern state area, so `SAVE` and `LOAD` carry it. Needs API 3 | 20 capture the last typed line, 21 print, 22 no name yet, 23 name equals message p | - |
| `ticker/` | Types or scrolls a database message in a field you place, size and colour - typewriter, marquee once or looping marquee | 30 start, 31 stop (p = 1 clears), 32 row, 33 column, 34 width, 35 ink, 36 paper, 37 mode, 38 speed, 39 type message at cursor | - |
| `fade/` | Fades the Layer 2 picture to any RRRGGGBB colour and back - fade to black for a scene change, change the picture, fade up again. Transparent regions stay transparent; a completed fade-in restores the palette bit for bit | 40 fade out, 41 fade in, 42 take the new picture's colours after a picture change, 43 wait for the fade | 240 done, 241 speed |
| `hints/` | Prints hint text served from an SD card file (`GAME.HNT`), so a game can ship a large hint book without spending DAAD message slots or interpreter RAM | 50 print hint, 51 level count, 52 preflight, 53 clear progress | 242 level override, 243 level count |
| `clock/` | An in-game clock advanced automatically every frame, with minutes rolling over into hours, and an author-driven advance for sleeping or travelling | 60 start, 61 stop, 62 advance p minutes | 224 hours, 225 minutes, 226 running, 227/228 rate, 244 days |
| `timer/` | Three independent countdown timers, counting real seconds or in-game minutes, that expire into a flag your process table can test | 63 start, 64 stop all three, 65 start slot p as an in-game-minute deadline | 229-234 remaining (3 pairs), 235-237 status; a running in-game-minute timer also reads the clock's 224, 225 and 244 |
| `realtime/` | Reads the Next's real-time clock: date and time fields for the game to print or test, and day stamps kept in `GAME.HST` beside the database so a game can tell how long it has been since the last visit | 66 refresh, 67 field, 68 stamp, 69 days since | 238 result, 239 available |
| `toolkit/` | Decimal printing, 16-bit flag-pair arithmetic, object queries, a random-without-repeat picker and time formatting. Nothing runs in the background - every function runs to completion inside the EXTERN that calls it; functions 76 and 84 keep their state in the extern state area, restored by LOAD | 70-84: 70 print flag as decimal, 71 print pair as decimal, 72-75 16-bit arithmetic, 76/77 picker, 78-81 object queries, 82 HH:MM, 83 MM:SS, 84 print target window | 248 width, 249 operand, 250 function 79's high byte, 251 result |
| `transcript/` | Records every typed line, and optionally everything printed, to `TRANS.TXT` beside the database - a walkthrough recorder, or a bug report that writes itself. Needs a v0.10.1 interpreter - an older interpreter loads the game with the module off. NOT in `externs\all\GAME.XBN` - see below | 90 start recording (mode bits), 91 stop, 92 condition, 93 write message n as a label line, 94 restrict to window w | - |

No two modules share a function code or a flag, so any mix of modules
works together in one `GAME.XBN`. Flags 224-251 are the collection's
reserved band: a game using any collection module should treat that
range as spoken for - see the [flag map](reference/flags.md#flag-map).

## Which GAME.XBN to ship

A game loads ONE `GAME.XBN`, and you never merge sources by hand:

- `externs\all\GAME.XBN` ships every module in this collection EXCEPT
  transcript, in one prebuilt binary. Copy it into your game folder and use
  whichever functions you want. Printing costs nothing extra with this
  binary. Playername and ticker need interpreter API 3; each checks for
  it itself.
- `externs\transcript\GAME.XBN` ships that module alone, or fold it
  into a subset build below. Any binary that includes transcript
  watches every printed character, at a small cost on each one, whether
  or not the module is recording, so include it only in a game that
  means to record.
- `EXTERNS.BAT ticker fade` from the kit root builds a binary holding
  only the modules you name, your own included, and writes it as
  `GAME.XBN` into the folder of the game `GAME` selects (this route
  needs sjasmplus - see `externs\README.md` for where it looks).

An unused module costs nothing at run time. Every module does nothing
until the game calls it - a start call for the modules that have one
(`EXTERN 0 60` for the clock, `EXTERN 0 63` for the timer, `EXTERN n 30`
for the ticker), or simply never being called for the rest. Until then
its cost each frame is negligible and its flags are untouched, so a
game shipping `all/GAME.XBN` and using only the fade pays for only the
fade. A started module stays started: this survives `RESTART`, a part
switch and a `LOAD`, but not a fresh boot, so start calls belong in your
start process, the way classic DAAD games initialised externs from `PRO 6`.

The toolkit's picker (function 76) and print target (function 84) keep their state
in the [extern state area](externs.md#the-extern-state-area), so a `LOAD` or a
`RAMLOAD` restores the picker's pool size and the numbers it has already
picked and the print target's window exactly as they stood when the game
was saved - no restart needed on that path. The start process still covers a fresh
boot, which the state area's own zero-at-boot rule does not.

`CALL` into the collection uses fixed addresses: entry n is at
`$C00E + 3n`, so entry 0 is `CALL 14 192`. Never use other addresses
from the source, which move whenever a module is edited. An unused
entry does nothing.

## Fading a scene

The recommended sequence for a scene change behind a fade, buffered so
the new picture never flashes onto screen mid-fade:

```
EXTERN 0 40   ; fade out to the target colour
EXTERN 0 43   ; wait
PICTURE @room ; CONDITION - aborts the entry on missing art, leaving
              ; the screen untouched
GFX 0 4       ; open buffer mode - AFTER the PICTURE condition, so a
              ; failing PICTURE never strands buffer mode with
              ; GFX 0 3 unreached
DISPLAY 0     ; picture drawn off-screen; screen untouched
EXTERN 0 42   ; take the new picture's colours for the fade
GFX 0 2       ; reveal: show the new picture
GFX 0 3       ; close buffer mode; drawing targets the screen again
EXTERN 0 41   ; fade up to the new picture
EXTERN 0 43
```

Three rules keep this sequence honest:

- **`PICTURE` before `GFX 0 4`.** `PICTURE` is a condition - it aborts
  the entry on missing or unloadable art (this interpreter's PICTURE
  has no darkness handling of its own). Opening buffer mode before
  that condition runs would strand it open on an abort, since the
  aborted entry never reaches the `GFX 0 3` that would have closed it.
- **No reveal while a fade is still stepping.** Do not run `GFX 0 2` or
  `GFX 0 3` between starting a fade (`EXTERN 0 40`/`41`) and its
  completion - wait on `EXTERN 0 43` or flag 240 first. The fade
  and the reveal both write the palette; if they overlap, one palette
  entry can come out wrong. The `EXTERN 0 43` after the fade-out is required for
  the same reason, and because `EXTERN 0 42` and `EXTERN 0 41` are
  ignored while a fade is stepping: a picture that loads faster than
  the fade is revealed at full brightness and never fades up. When the
  fade-out exists only to take the snapshot (the screen is already
  black), use `LET 241 255` before `EXTERN 0 40` for an instant
  fade-out that needs no wait, and set flag 241 back before
  `EXTERN 0 41`.
- **Fade functions are actions, never conditions.** They never fail
  the entry, whatever happens, and report completion in flag 240, so no fade
  call can fail the entry that holds the `GFX 0 4` ... `GFX 0 3`
  bracket and strand buffer mode open. If another module holds the
  palette when function 40 is called, the fade is refused and flag 240 reads
  1 at once - nothing to wait for. Fade needs interpreter API 4: an older
interpreter refuses function 40 the same way.

For extern writers, two more palette rules live elsewhere: the hook's interlock (see
[The #int hook](externs.md#the-int-hook)) and `SVC_BUSY` bit 2 (see
[Services](externs.md#services)).

This is the sequence `externs/fade/README.md` documents; function 42 needs
buffer mode open: without `GFX 0 4` there is no off-screen palette for it
to read, so the sequence above is the one to use.

## hints - a hint book on the card

Author `HINTS.TXT` beside your game source; `BUILD.BAT` packs it into
`RELEASE\<GAME>\DATA\GAME.HNT` (up to 256 topics, 255 levels per topic, 64KB of
text - see [Limits](reference/limits.md)). The extern prints a topic's
next unread hint and remembers per-topic progress in `GAME.HPR`, which
it writes in the game's `DATA\` folder on the card,
costing you no flags and surviving `LOAD` and `RESTART`:

```
EXTERN 0 52    ; CONDITION: fails the entry when the hint book is
               ; missing or unreadable - check it once at startup
EXTERN 3 50    ; CONDITION: prints topic 3's next unread hint and
               ; advances; fails when there is no further hint to give
EXTERN 3 51    ; ACTION: level count for topic 3 into flag 243
EXTERN 0 53    ; CONDITION: resets every topic's progress; fails if
               ; the reset did not take
```

Flag 242 nonzero pins every topic to that level (1 = the first hint)
instead of advancing. There are no status codes: whether a function fails
the entry is its only result, and flag 243 is only function 51's count. A hint that
printed but whose progress could not be saved still counts as success -
the player got the hint; it may print again next time. The module's
README has the authoring rules for hint text.

## clock and timer - in-game time and deadlines

The clock keeps hours, minutes and days in flags 224/225/244, advanced
every frame at flag 227/228's rate (frames per in-game minute:
50 = one in-game minute per real second, 3000 = true 1:1). Both
modules count elapsed frames, so time spent in a long draw or a video
clip is still counted. Setting the
time is a plain `LET`; an event at 14:37 is an ordinary process entry:

```
LET 227 50     ; rate, then start from your start process:
EXTERN 0 60    ; start (first call only; does nothing once started)
...
> _  _    EQ  224 14
          EQ  225 37
          ; the guard returns
```

The timer module runs three independent countdowns that expire into
state flags (235-237: 0 idle, 1 real seconds, 2 in-game minutes,
3 expired), each with a 16-bit pair (229/230, 231/232, 233/234, low
byte first). A real-seconds timer is started with plain `LET`s; an
in-game-minute deadline needs `EXTERN d 65` to convert a duration into
a deadline against the clock. `EXTERN d 65` refuses a duration of 32768
or more - it fails the entry and, because it stops that timer before
checking, also stops any countdown that slot was running.
Each module's README covers the arithmetic and the save/load
behaviour.

## realtime - the wall clock and day stamps

The realtime module reads the Next's own clock, when the machine has
one. It takes the date and time as a single snapshot and then serves
that snapshot a field at a time into flag 238, so an ordinary DSF
condition can test the hour, the weekday or the month - and the hour
and the minute you test in the same turn cannot come from either side
of a tick. Nothing runs in the background and there is no start call:

```
EXTERN 0 66    ; CONDITION: refresh the snapshot from the clock; fails
               ; the entry when there is no RTC. Flag 239 = 1 when one
               ; answered, 0 when none did
EXTERN 2 67    ; ACTION: field 2, the hour, into flag 238. The fields
               ; are 0 second, 1 minute, 2 hour, 3 day of the month,
               ; 4 month, 5 year as a 2000-2099 offset (2026 reads 26),
               ; 6 weekday with 0 = Sunday
EXTERN 0 68    ; CONDITION: stamp today into GAME.HST beside the
               ; database; fails with no clock, or if the write failed
EXTERN 0 69    ; CONDITION: days since that stamp into flag 238; fails
               ; when there is no stamp yet, reads 0 if the clock has
               ; gone backwards, and caps at 255
```

Functions 68 and 69 read the clock for themselves, so neither needs an
`EXTERN 0 66` first; the snapshot serves function 67 only.

A machine with no working clock is the normal case to write for, not an
error: `EXTERN 0 66` fails its entry and sets flag 239 = 0, and
`EXTERN f 67` then writes flag 238 = 0 for every field. Functions 68 and 69
fail the same way. Hang the date-dependent path off a successful function 66,
or off a test of flag 239, and the game plays normally without one.

A flag changing while the player sits at the prompt is invisible until
a turn runs, so a clock event on its own only fires when the player
happens to type. DAAD's input timeout is the other half of real time:
flag 48 sets it, in seconds, and flag 49 bit 7 reports that it fired.
With flag 48 set, a turn happens on a timer and your process table
runs - and your clock events fire - while the player is still
thinking. Without it, "real time" quietly is not.

The module's README has the full field table, the invalid-reading case
and what function 67 writes for a field above 6.

## toolkit - printing and 16-bit arithmetic

Fifteen functions, and nothing runs in the background: each one runs to
completion inside the `EXTERN` that calls it. Most take the `EXTERN`
parameter as a FLAG NUMBER and read or write through that flag. The
exceptions take it as a plain value: the object queries (functions 78-81),
the picker's pool size (function 76) and the print target's window number
(function 84).

```
LET 248 5          ; field width 5, space-padded (133 = zero-padded)
EXTERN 100 71      ; print the 16-bit pair at flags 100/101
EXTERN 224 82      ; print the clock's flags 224/225 as HH:MM
LET 249 102
EXTERN 100 74      ; compare pair [100] with pair [102] into flag 251
```

Functions 70/71 print a flag and a 16-bit pair as decimal, padded to flag
248's field width; functions 72/73/75 add and subtract 16-bit pairs, leaving
1 in flag 251 when the result wrapped and 0 when it did not; function 74
compares two pairs and writes 0 less, 1 equal, 2 greater into flag 251,
changing neither pair; functions 82/83 format HH:MM and MM:SS. All of these
are ACTIONS - an overflow reports in a flag rather than failing the
entry, because wrapping and carrying on is often what a game wants.
Four of the printing functions are also reachable through `CALL` slots
0-3 with the flag number in flag 249.

Printing goes through the current DAAD window by default. `EXTERN 2 84`
sets a print target once, and from then on functions 70, 71, 82, 83 and the
four `CALL` slots bracket their own output - select the target, print,
restore what was current - so you write no `WINDOW` bracket around them
and never leave a bare number buffered. A DAAD `MES` is unaffected: it
still prints wherever the game's own `WINDOW` points.

Entering the target flushes the CURRENT window's pending word first,
the same as any window switch, so a
`MES "Score "` issued just before an `EXTERN 100 71` puts "Score" in
the game window and the number in the status window rather than side by
side. Clear the target with `EXTERN 0 84` before a print that mixes
`MES` text and a number inline. The target positions and clears
nothing, so its prints APPEND after whatever was painted there last,
until the status process repaints with its own `WINDOW 2` and `CLS`.

The other six read the game's current object data, or the module's
own picker, and all but one are CONDITIONS - they fail the entry when
there is nothing to report, exactly like a failed `AT`:

```
EXTERN loc 78    ; CONDITION: count the objects at location loc into
                 ; flag 251; fails when there are none
EXTERN noun 80   ; CONDITION: lowest-numbered object with that noun
                 ; into flag 251; fails when nothing matches
EXTERN bit 81    ; CONDITION: count objects with extended attribute
                 ; bit set, into flag 251; fails at none, and a bit
                 ; above 15 is refused the same way
EXTERN 0 79      ; ACTION: total carried and worn weight as a 16-bit
                 ; pair - LOW byte in flag 251, HIGH byte in flag 250
EXTERN 6 76      ; CONDITION: start the picker with a pool of 6; refuses
                 ; a pool of 0, or above 64, and leaves the old one
EXTERN 0 77      ; CONDITION: pick an index not yet used into flag
                 ; 251; fails once the pool is exhausted
```

Test whether `EXTERN n 80` fails, not its flag: object 0 is a
legitimate answer, so a bare `EQ 251 0` cannot tell "found object 0"
from "found nothing". Function 79's pair is HIGH-then-low across 250/251,
which is not function 71's low-first order, so copy it into a pair of your
own before printing it. An exhausted picker does not restart itself: a
second `EXTERN 6 76` starts the cycle again, one visible line rather
than a silent reset. The module's README has the full worked status
line and the container rules function 79 follows.

A number printed as the last thing in an entry is held back for
word-wrapping until a space, a newline, a window switch or a full
window width flushes it - which is what the print target's own bracket
does for you.

## playername - the player's name

DAAD cannot keep free text, so read the name as an ordinary line with
`PARSE 0` and let the module copy it from the line the player just
typed. Blanks are trimmed, the name is cut to 16 characters and its
first letter is capitalised. It lives in the
[extern state area](externs.md#the-extern-state-area), so `SAVE`, `LOAD`,
`RAMSAVE` and `RAMLOAD` keep it with the game:

```
$askName
> _ _   MESSAGE "What is your first name?"
> _ _   PARSE   0           ; the next entry runs either way
> _ _   EXTERN  0 20        ; fails only when nothing was typed
        SKIP    $named
> _ _   SKIP    $askName
$named
> _ _   EXTERN  40 23       ; fails when the name is message 40 ("SKIP")
        SKIP    $greet
> _ _   PROCESS proNEWGAME  ; the player typed SKIP
        DONE
$greet
> _ _   MES     "May luck be with you, "
        EXTERN  0 21        ; prints the name
```

`EXTERN 0 22` passes while no name is stored. The module needs an
interpreter with API 3; on an older one, or with no `GAME.XBN`, no name
is kept and every condition passes. Its README has the full function
table.
