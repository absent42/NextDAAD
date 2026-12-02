# Porting from other interpreters

Where a DAAD game behaves differently on the Next than on other DAAD
interpreters, and what to write so it reads correctly everywhere. Read
this first when a game you are bringing across does something you did
not expect.

Each entry is tagged. *Settled* is how this target works and is not
going to change, whether the hardware forced it or it was chosen.
*May change* is a difference meant to be removed: its workaround
reads correctly on every DAAD interpreter, so a game written around it
keeps working when the difference goes.

## Timing

### `PAUSE` and `BEEP` durations are scaled by the compiler

*Settled.* This one is not the interpreter. **The compiler rewrites the number
before the interpreter ever sees it.** The compiler multiplies every `PAUSE` and
`BEEP` duration by this target's own note length, 0.6, on the way into
the database: `PAUSE 100` in your source compiles to `PAUSE 60`, and
`BEEP 50 120` compiles with a duration of 30. The interpreter then waits
exactly the number of frames the database asks for, at 50 Hz.

The consequence is that a pause you authored as one second lasts about
0.6 of a second.

**Author against what you hear, not against the arithmetic.** One second
is `PAUSE 83` on this target - 83 scaled by 0.6 is 50 frames at 50 Hz.
`PAUSE 167` gives about two seconds. Duration tables in older DAAD or
MALUVA guides were written for other targets, so treat them as a
starting point and check the result by ear.

`XPLAY`'s generated notes are scaled the same way. See
[Audio](audio.md) for the rest of what the compiler does to a `BEEP`.

## Pictures and the screen

### `DISPLAY` works on the picture layer, not on text

*Settled.* `DISPLAY n` with a non-zero value clears the Layer 2 picture and
shows the cleared screen. It does **not** clear text, because on this machine
text is not on the picture layer at all. The old DAAD idiom `DISPLAY @0`
- "clear the screen when it is dark" - therefore does not clear your
prose here. Use `CLS` for text and `DISPLAY` for pictures; they are two
different layers and each condact reaches one of them.

`DISPLAY 0` re-draws the current picture. It always does the work, even
if the same picture is already on screen, so it is not free - do not put
one inside a tight loop and expect it to cost nothing.

### `GFX n 9` and `GFX n 10` keep three bits per channel

*Settled.* On PC/DOS these set and read one palette entry with six bits per
channel; the Next's palette holds three, so red, green and blue given as
0-255 keep their top three bits and read back as 0, 32, 64 ... 224. Index
255 is the reserved transparent entry: `GFX n 9` ignores it, and a colour
that would make an entry transparent is nudged one green step, exactly
as happens when a picture loads. See [Colour cycling and palette
entries](picture-effects.md#colour-cycling-and-palette-entries).

### Colour cycling counts frames, not milliseconds

*Settled.* `GFX n 11`'s third flag is documented everywhere as frames, and that is
what it counts here: one frame, 1/50 s or 1/60 s by the
machine's timing mode. PC/DOS's interpreter actually counts milliseconds,
so a value ported from a PC game is twenty times too slow: divide it by
20. `LOAD` and `RAMLOAD` stop a running cycle here (PC leaves it
running), and a last index of 255 is treated as 254.

### `GFX n 7`, `GFX n 8` and `GFX n 15` mean something different here

*Settled.* `GFX n 7`, `GFX n 8` and `GFX n 15` mean something different here. On Atari ST, 7 and 8
select the text write target, and on CPC and C64, 15 is `XSPLITSCR`.
Here `GFX n 7` clears both the visible and the hidden screen, and 8 and 15 set the position of
the next `DISPLAY 0` (see [Positioned pictures](pictures.md#positioned-pictures)).
A game ported with those calls should drop them, or follow them with
`GFX n 27`. `GFX n 16`, their neighbour, installs a font - see
[Fonts](fonts.md).

### The parser cursor is an inverse block

*Settled.* Every other interpreter draws an underscore in the text colour after
the typed line; here the default is an inverse block at the insertion
point, and the line editor moves through the line (cursor left and
right, insert and delete anywhere). `GFX 95 22` gives the underscore
look; `GFX n 23` to `GFX n 26` add a blink and colours - see
[Parser cursor](screen-and-text.md#parser-cursor). The typed line wraps inside the input
window and is capped to the window's capacity, where PC and ADP refuse
at the end of one row.

## Text colour

### Only 128 ink/paper combinations can be on screen at once

*Settled.* The text layer keeps each cell's paper and ink in a pair of
neighbouring palette entries, one even and one odd. That splits the
256-entry palette into 128 pairs, so at most **128 distinct ink/paper
combinations** can be live on screen at once. That is combinations, not
colours - a game that uses only a handful of colours but pairs them in
many different ways can still reach the ceiling, while a game that uses
every one of the 256 colours but only ever as a single ink/paper pairing
uses one.

Combinations are allocated as your game uses them and reclaimed
automatically once the table fills, so nothing needs managing by hand.
Exceeding 128 live combinations at once is the only way to see a
colour change happen under you - some other combination is reclaimed to
make room for the new one, and text already on screen in that
combination changes colour without you having asked it to. No realistic
adventure comes near that ceiling; this is here to document what
happens on the way past it, not to warn you off anything achievable in
practice.

### `INK`, `PAPER` and `BORDER` reach the full Next palette

*Settled.* Values 16 to 255 select the standard Next colour of that number - see
[Colours](screen-and-text.md#colours) for what the
numbers mean. This is a NextDAAD extension: jDAAD folds all three
condacts modulo 16, so the `INK 224` that gives full red here gives
`INK 0` there. The extension is deliberate and one-way - a game that
stays inside 0-15 plays identically on both, but a game written against
the extended palette will not look right under jDAAD, since jDAAD wraps
those values into its own sixteen rather than rejecting them. Stay
inside 0-15 if the same source needs to look right on jDAAD too.

### `PAPER 8-15` is bright, matching the Spectrum's own `BRIGHT`

*Settled.* 0 to 7 are the eight classic Spectrum colours and 8 to 15 are the same eight again,
bright - the ordinary Spectrum attribute convention, and the settled
behaviour here. If you are bringing across a game that relied on 8-15
folding to the dim hue instead, expect the picture to look different:
write the dim colour's own number, 0-7, if that is what you want.

## Locations

### `DESC 255` is an error, not "here"

*May change.* `DESC 255` raises runtime error 1, "invalid location". Write `DESC @38`
instead - flag 38 holds the player's location - which is unambiguous
everywhere.

The wider problem is that 255 does not mean the same thing in every
condact. It is translated to the player's location in `PLACE`, `PUTO`
and `AUTOT` parameters, and it is not translated in `AUTOP` or `PUTIN`,
which hit the invalid-location error instead. Until that is even, use
255 only in the three condacts that accept it, and write `@38` anywhere
else you mean "here".

## Objects

### `CREATE`, `DESTROY` and `PLACE` do not set the referenced object

*May change.* After any of the three, the referenced object - flag 51 and its
companions in flags 54 to 59 - still holds whatever it held before.

If you need the referenced object to follow the object you just moved,
say so explicitly with `SETCO n`. That works on every interpreter and
costs one condact.

### `COPYOO` adjusts flag 1

*May change.* `COPYOO objno1 objno2` copies object 1's location to object 2, and flag
1 - the carried count - is adjusted to match: down if the move takes
object 2 out of the player's hands, up if it puts one into them.
`SWAP` behaves differently: it is a raw exchange of two locations and
never touches flag 1.

Interpreters disagree about this, so a game that reads flag 1
immediately after a `COPYOO` can see a different number elsewhere.
There is no condact that recounts the carried objects on demand -
`ABILITY` only sets the carry limits in flags 37 and 52, and the
condacts that do rebuild the count all restart the game. If the exact
number matters at that point, set flag 1 yourself rather than waiting
for a recount.

### `PUTIN` and `TAKEOUT` space their message differently elsewhere

*Settled.* The composite message these condacts print is SM44 (or SM45, or SM52),
then the container's name, then SM51, with no space inserted anywhere
by the interpreter - matching both original ZX interpreters. The stock
DAAD Ready English message table gives SM44/45/52 their own trailing
space, so with stock text that gives

    The hat is in the old box.

jDAAD and msx2daad insert a space before the container name, so a game
whose system messages were tuned against one of them can come out with
a doubled or a missing space here. Write SM44, SM45 and SM52 with the
trailing space you want before the name (or none), and SM51 as the
punctuation you want the sentence to end on with no leading space of
its own; that reads correctly on both original interpreters and on
NextDAAD.

## Condacts

### A `DOALL` inside a `DOALL` stops with error 4

*Settled.* There is one `DOALL` at a time. If a sub-process called from inside a
`DOALL` starts its own, the game stops with runtime error 4 rather than
quietly producing the wrong answer.

Do not nest `DOALL` loops. The loud failure is the point: a nested
`DOALL` has no correct meaning here, and finding that out as an error on
screen is better than finding it out as an inventory that silently lost
half its objects.

### `MOUSE n 6` and `MOUSE n 7` set the pointer hotspot

*Settled.* Despite the symbol names `DELTAXMS` and `DELTAYMS`, these two do not
report how far the mouse moved. They set the hotspot offset inside the
pointer bitmap - the pixel of your artwork that lands on the reported
coordinate. If your pointer is a cross, you probably want its hotspot at
5,5 rather than at the top-left corner.

A pointer shape switch (`MOUSE n 5`) does not move or reset the
hotspot. Every value is listed in
[Condacts on the Next](reference/condacts.md#mouse).

### `EXTERN` implements three vectors

*Settled.* `EXTERN n v` picks a vector - the mechanism MALUVA used to bolt
extra features onto older DAAD. Three vectors are the interpreter's own
here:

- **Vector 3, `XMESSAGE`** - print external text held in `0.XMB`. It
  reads exactly like a message stored in the database: same token
  expansion, same word wrap, same More... paging. A missing or
  unreadable `0.XMB` prints nothing and the game carries on. In a
  version 3 database the `XMES` condact reaches the same text with
  no `EXTERN` involved; the vector stays for version 2 databases. See
  [Limits](reference/limits.md).
- **Vector 4, `XPART`** - switch the running game to another part. See
  [Multi-part games](multi-part-games.md).
- **Vector 7, `XUNDONE`** - clear the current action's DONE status, for a
  `SYNONYM`-style entry that should not count as a completed turn.

**Every other vector does nothing unless a `GAME.XBN` is loaded**, in
which case it forwards to the extern (see
[Externs](externs.md#the-extern-contract)); with no extern the condact
does nothing and play continues. The rest of classic MALUVA - `XPICTURE`,
`XSAVE`, `XLOAD`, `XBEEP`, `XSPEED`, `XNEXTCLS`, `XNEXTRST` - is deprecated
in the compiler in favour of interpreter features this target covers natively:
`PICTURE`/`DISPLAY` for pictures, `SAVE`/`LOAD` for game state, `EXIT` for
a reset, and `SFX` for sound.

Two things are deliberately unavailable. The compiler's `-X`
(`dumpToXMB`) switch, which would route all of a game's text through
`0.XMB` rather than only the text you asked for by name, is not
implemented. And **do not hand-write `EXTERN n 3`** for anything else:
vector 3 has a three-byte encoding of its own, and the interpreter always
reads that extra byte, so any other use of a literal 3 there throws off
every condact after it.

### `EXTERN` can fail an entry

*Settled.* A NextDAAD extension, settled behaviour. When a loaded extern returns with
the carry flag set, the `EXTERN` behaves as a failed condition: the entry
stops and processing falls to the next matching entry. The done state is
handled as for any failed condition: the extern does not count as an action
performed, and an earlier action's DONE status in the same table survives.
With no `GAME.XBN` present, and for the three
reserved vectors, `EXTERN` remains a pure action that never fails; `CALL`
never fails an entry. Classic DAAD interpreters treat `EXTERN` as an
action only; a database that relies on this extension is portable only to
NextDAAD. The full contract is in
[Externs](externs.md#condition-semantics).

### `AUTOG` searches here, then carried, then worn

*Settled.* `AUTOG` - the condact behind a `GET` entry that takes its object from
what the player typed rather than from a number in your source - looks
for that noun at the player's location first, then among carried
objects, then among worn ones, and takes the first it finds.

That order only shows when the same noun matches more than one object at
once. If your game can have a duplicate both carried and worn, the
carried one is the one `GET` resolves to here. jDAAD tries worn before
carried, so a game written against it can pick up the other object.
Where it matters, name the object explicitly rather than relying on the
search order.

### `END` confirms against SM31

*Settled.* `END` prints SM13 and reads a line. A reply beginning with SM31's first
character ends the session; anything else restarts the game. (`QUIT` is
the mirror image: it prints SM12 and confirms on SM30's first
character.)

Write SM30 as your "yes" word and SM31 as your "no" word, and both read
correctly. The prompt itself is SM13 either way; what differs is which
message the reply is tested against - jDAAD tests `END` against SM30
instead, so a game whose message table was written for it can act on the
wrong reply here. Check SM30 and SM31 when you bring one across.

### `RAMLOAD n` restores flags 0 to n inclusive

*Settled.* `RAMLOAD` with a flag argument restores object locations in full and
flags **0 to n inclusive** - that is, n + 1 flags. `RAMLOAD 10` restores
eleven flags, 0 through 10.

jDAAD stops one short, at 0 to n - 1. A game that leans on the partial
restore to protect a particular flag will find that flag restored here
and not there, or the other way round, with nothing on screen to say so.
Choose an argument that leaves an unused flag on the boundary and the
question stops mattering.

**One exception.** In a [multi-part game](multi-part-games.md), a
`RAMLOAD` whose snapshot was taken in a different part is always a full
restore - the argument is ignored entirely, and every flag comes back.
The partial restore only applies within one part.

## Text and messages

### `@` capitalises, and only in Spanish databases

*Settled.* `_` substitutes the referenced object's name into a message, in every
language. `@` is the capitalising form of the same escape and it exists
for **Spanish databases only**.

So in an English database `@` is an ordinary printable character: a
message containing `-@@-` prints `-@@-`. In a Spanish database `@`
substitutes the name like `_`, with the replaced article capitalised -
"un palo" gives "El palo" - see
[Articles in a substituted name](#articles-in-a-substituted-name). A
name with no article is printed as it is, not capitalised.

If you are bringing in a game whose English messages relied on `@`
substituting, change those to `_`. A Spanish game needs `DAADLANG=ES`
(or `PT`) in its settings - see [Configuration](configuration.md).

### Article stripping in substituted names

*Settled.* In an English database, when an object's text is substituted
into a message, a leading **"a "**, **"an "**, **"some "** or **"the "**
is removed - matched whatever the case - and nothing else is. Any other
first word survives: an object text of "rusty sword" substitutes as
"rusty sword", not "sword". A Spanish database replaces its articles
instead - see [Articles in a substituted name](#articles-in-a-substituted-name).

The stock system messages supply their own article ("You now have the
_."), so write your `/OTX` entries as "a lamp", "an axe", "some rope" or
"the key" and all four read correctly. An `/OTX` beginning with any
other word keeps that word, which is the point - a descriptive name
stays intact.

Leading spaces are not touched. The article has to be the literal start
of the text.

**Porting note.** jDAAD removes the first word whatever it is. A game
written against that will have object texts that only read correctly
when the first word is thrown away - "my wallet" gives "You now have the
my wallet." here. Rewrite those few texts without the possessive.

Listings are not affected at all. `LISTOBJ`, `LISTAT` and the inventory
print the object text whole, article included.

### A substituted name stops at the first "."

*Settled.* A substituted object name is truncated at the first full stop. An object
text of "a quaint lamp. It is unlit." reads as "quaint lamp" inside a
message and prints whole in a listing, so one `/OTX` entry can serve as
both a short name and a longer description.

## The parser

### A bare noun numbered below 40 acts as a verb

*Settled.* If the player types a noun on its own and gives no verb, DAAD moves the
noun into the verb slot when its vocabulary id is below 40. Ids 39 and
below convert; 40 and above do not.

The 1991 DAAD manual says the limit is 20 ("a Noun with a word value
<20"). That figure does not match the shipped interpreters: the original
ZX Spectrum interpreter converts ids up to 39, and the DRC compiler
accepts nouns up to 39 in the verb position of a process entry or a
SYNONYM. NextDAAD follows the interpreter and compiler, not the manual.

**What to do with that:** any noun you number in the 20-39 band will act
as a command when it is typed bare. If you have a noun that must never
be a verb, number it 40 or above. Direction words and other words meant
to work when typed on their own belong below 40.

### `PARSE 1` and quoted text

*Settled.* `PARSE 1` re-parses the quoted section of the last order. Two separate
rules govern it, and it is worth knowing which is which:

- **Whether a quoted section exists** decides whether the sentence flags
  are refilled. `SAY HELLO`, with no quotes, leaves the current sentence
  untouched. `SAY ""`, with empty quotes, clears it.
- **What the quoted section contains** decides the condition, by the
  same "a verb or a noun was found" test `PARSE 0` uses. `SAY "PLUGH"`
  fails the condition, because it filled a verb. `SAY "FAST"` passes -
  an adverb on its own is not a sentence. `SAY "ZZZZ"` passes.

Words after the closing quote still parse into the normal sentence, and
convertible nouns are converted inside a quoted section exactly as they
are outside one.

## Flags

### Flags 29 and 62 describe this machine

*Settled.* Flag 29 reads 129, so `HASAT GMODE` is true and a period game that
gates its pictures on it draws them; flag 62 reads 144. Test the bit you
care about rather than the whole byte. What each bit means, and why an
old save can bring back a flag 29 of 0, is in
[Flags](reference/flags.md#flags-29-and-62-describe-this-machine).

### Flag 50 holds the `DOALL` location, not the object

*Settled.* Flag 50 holds the location a `DOALL` is searching, as on the original
ZX interpreter, and the object on each pass is in flag 51. jDAAD and
msx2daad keep the object number in flag 50 instead, and jDAAD saves and
restores flag 50 around a `PROCESS` call. Read the object from flag
51, and do not carry a value in flag 50 across a `PROCESS` call - see
[Flags](reference/flags.md#flag-50-the-doall-location).

### Flags 25-27 and 39-40 are not free

*Settled.* The DAAD manual lists these flags as unused, and classic games have
treated them as scratch. Here they hold the second object of a
sentence, so data a game keeps there is overwritten - see
[Flags](reference/flags.md#flags-25-27-and-39-40-the-second-object).

## Externs

### EXTERN and CALL do not consume extra bytes from the condact stream

*Settled.* Some classic interpreters let an extern advance past its own condact and
read further bytes the compiler left sitting in the stream immediately
after it - an inline-parameter convention. This interpreter does not
support that: the condact stream position is private to the engine, and
an extern gets exactly the registers [Externs](externs.md) documents,
nothing more.

Pass extra data through a flag instead - `LET` it before the `EXTERN`
call - or build a lookup table inside your XBN indexed by the function
code. Either reads correctly regardless of which interpreter a database
targets, since neither relies on inline stream bytes existing at all.

### The object table an extern sees is not a flat locations array

*Settled.* An extern reads object state directly at `XBN_OBJTABLE`, and that table
is six bytes per object (location, weight/attribute bits, extended
attributes, noun and adjective vocabulary IDs), not the flat
one-byte-per-object locations array some classic externs assumed. `DE`
already points at the right object's entry base on entry to an `EXTERN`
call, so `ld a, (de)` reads its location without needing to know the
stride - but code ported from a classic extern that indexed a flat
array directly will read the wrong bytes if it is not adjusted.

### SFX cannot be overridden by author code

*Settled.* The `SFX` condact always drives this interpreter's own native audio
path - background music, AY effects and sampled sound. An extern cannot
intercept or replace it, unlike some classic implementations that let
author code take over sound entirely. There is no workaround; author
audio work belongs in the `#int` hook driving hardware directly (see
[Externs](externs.md#the-int-hook)) rather than through `SFX`.

### SFX sub-commands 17-20 are NextDAAD extensions

*Settled.* `SFX n 17` to `SFX n 20` set the volume and pan of the two sample
channels (see [Audio](audio.md#volume-and-pan)). They exist only in
NextDAAD; other DAAD interpreters do not implement them, so a
game that sets volume or pan will not sound the same there.

### CALL only reaches addresses inside your own loaded XBN

*Settled.* `CALL lsb msb` only runs code that falls inside the extent of the
currently loaded `GAME.XBN` - it cannot jump anywhere else in the
address space the way a classic `CALL` into a flat memory map could.
An out-of-range address, or no XBN loaded at all, does nothing.

### The #int hook is the 50Hz frame interrupt

*Settled.* An extern's interrupt entry point runs once per frame, timed by the
interpreter's own vertical-blank interrupt - there is no author-selectable
interrupt source or rate. Only the services the
[service table](reference/xbn-format.md#service-table) marks as safe from
the hook may be called from inside it; every other row is foreground-only
(`EXTERN`/`CALL` context) and will misbehave if called from `#int`. Do any file IO, printing or window work
the hook needs from a foreground `EXTERN` call instead, staging the result
somewhere the hook can read without calling a service itself.

## Spanish databases

A Spanish database is one compiled with `DAADLANG=ES` or `PT` - see
[Configuration](configuration.md). NextDAAD follows Uto's PC
interpreter here. An English game sees none of this.

### Articles in a substituted name

*Settled.* When `_` or `@` substitutes an object's name - in a message,
or as the container in `PUTIN` and `TAKEOUT` - the indefinite article is
replaced with the definite one:

- Leading spaces are dropped and the name stops at the first ".".
- A name starting "un " (any case) starts "el" instead: "un palo" gives
  "el palo".
- Any other name starting "un" has those two letters replaced by "l":
  "una caja" gives "la caja", "unos guantes" "los guantes", "unas
  llaves" "las llaves".
- `@` capitalises the replaced article: "El palo", "La caja".
- Any other name is printed as it is. English articles are not removed.

The rule looks only at the first two letters, so a name such as
"unicornio" comes out as "licornio". Give such an object another
`/OTX` text, for example "el unicornio".

Listings (`LISTOBJ`, `LISTAT`, the inventory) print the object text
whole.

### Enclitic pronouns

*Settled.* A verb carrying a pronoun - `COGELO`, `DEJALA`, `EXAMINALOS`
- refers to the last noun the player used, as "it" does in English:
when a word recognised as a verb ends in LO, LA, LOS or LAS and is
longer than the ending, the order's noun 1 is filled from flags 46 and
47 if no noun was typed before it. Only the first pronoun in an order
counts. A noun typed after the verb is noun
2: in `COGELO CAJA` the pronoun is noun 1 and `CAJA` noun 2.

- Words are recognised on their first five letters, so a short verb
  needs a vocabulary entry with the start of the ending: `COGE` and
  `COGEL`, `DEJA` and `DEJAL`. `EXAMINALOS` matches `EXAMI` as it is.
- Some verbs end in LA or LO themselves, such as `HABLA`. Give them a
  verb number of 240 or above and set flag 53 bit 2 (`LET 53 4` in your
  start process, as the Spanish template does): verbs 240 and above
  then never take a pronoun. This works in version 2 and version 3
  databases alike.
- Pronoun words in the vocabulary are ignored in a Spanish database;
  the pronoun rides on the verb.

## The `#debug` directive

### A game built with `#debug` plays exactly like a normal one

*Settled.* A `DEBUG` line in a process entry is compiled into the game as a marker
when your source contains the directive `#debug`. NextDAAD steps over
those markers whenever no debugger is attached, so a game built with
`#debug` plays exactly like one built without it.

**This is the only DAAD interpreter where that works.** Everywhere else
the marker is read as `NEWTEXT`, which throws away the rest of a
multi-command order - so a game built with `#debug` stops obeying `GET
SWORD AND KILL ORC` half way through, with nothing on screen to say why.
Take `#debug` out before you release a game that anyone might play on
another interpreter, because the markers stay in the game you release.
See [Debugger](debugger.md#debug-markers).
