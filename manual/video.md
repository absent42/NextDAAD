# Video

Full-screen, full-motion cutscenes with synchronised sound, in
NextDAAD's own NXV format.

Drop a video source in your game folder's `VIDEO\`, named by video
number. `VIDEO\001.mp4` is encoded by the build to `VIDEO\001.vid` and
staged as `RELEASE\<GAME>\DATA\001.VID`; a pre-encoded `VIDEO\001.vid` with no `.mp4` beside
it is staged as it is. `.mkv` sources are accepted the same way, with
the same numeric naming (`VIDEO\001.mkv`).

Your game plays one with `GFX n 13` (play once) or `GFX n 14` (loop
until any key), where `n` is the video number - `GFX 3 13` plays
`003.VID`. The classic DOS DAAD symbols `SFX n 9` (`PLAYFLI`) and
`SFX n 10` (`PLAYFLIL`) do the same thing - see
[Condacts on the Next](reference/condacts.md#sfx).

In a [multi-part game](multi-part-games.md), `PART<n>\NNN.VID` shadows
the root copy for that part only.

**Video needs a 2MB Next.** Playback works through a large pool of RAM
banks, and while a clip plays it takes 80K more for a third screen (see
[Memory](#memory)). A 1MB machine does not have the room.

**Video needs real hardware to judge.** The player reads the card
directly and paces itself off a hardware timer, so check every
cutscene, and how it moves, on a real Next - see
[Testing your game](testing.md#emulators-and-real-hardware). The rest of your game tests
in an emulator as usual.

The kit can encode the same footage two different ways, and that
choice decides more about how a cutscene looks than any other setting.
By default the build chooses for you, clip by clip, and tells you what
it chose; [The two routes](#the-two-routes) and
[How the build chooses](#how-the-build-chooses-and-when-to-choose-yourself)
explain the choice so you can read its notes
and overrule it when you want to.

## Shapes

An NXV file is fully self-describing - there is nothing to select at
the DSF level. A clip is encoded to a *shape*, a width and a height in
pixels. Five preset shapes ship:

| Preset | Shape | On screen | Displayed aspect | Character |
|---|---|---|---|---|
| `full` | 320x256 | the whole screen | 4:3, edge to edge | The default. The most to read for each picture, so it is the first to lose frame rate. |
| `16:9` | 320x192 | full width, letterboxed | 16:9 | The usual choice for widescreen sources. |
| `scope` | 320x144 | full width, letterboxed | ~2.35:1 | Cinematic scope. Small, so it keeps up easily. |
| `classic` | 256x192 | centred, bordered | ~1.42:1 | The classic Spectrum frame. Uncompressed only. |
| `classic-wide` | 256x144 | centred, bordered and letterboxed | ~1.90:1 | Uncompressed only. |

Every clip plays on the 320-wide screen. A picture narrower or shorter
than 320x256 is centred, with black around it; the black costs no file
bytes and no playing time. The 256-wide shapes sit exactly where the
classic 256-wide frame would put them, so they look the same as they
always have. Pixels are slightly wider than tall (16:15) at every width,
so a 256-wide shape is a little wider than its pixel count suggests:
`classic` is not 4:3 and `classic-wide` is not 16:9. For an exact
ratio at 256 wide, use `--width 256 --aspect` (below). Shapes are
worked out for a 50 Hz display at 4:3; on a 60 Hz display the picture
is narrower and the top and bottom lines of a 256-line picture are cut.

Pictures are 256 colours, with a palette chosen for each scene. Sound
is 8-bit at 15625 Hz, stereo, or mono where that buys frame rate (see
[Mono sound](#mono-sound)). A mono source is converted to stereo for a
stereo clip, and a stereo source is mixed down for a mono one. Sources
are centre-cropped to the shape's displayed aspect (the table above)
and then scaled, never stretched to fit or padded with bars, so a
picture keeps its source's proportions; a source with non-square
pixels is cropped as it is displayed. With no shape option at all, a
clip is `full`: the source is centre-cropped to 4:3 and scaled to
320x256. A 4:3 source in `full` and a 16:9 source in `16:9` are not
cropped at all.

**Settle the shape before anything else.** Because the crop is a crop,
a 16:9 source encoded into the 4:3 `full` shape loses its sides. Match
the shape to how your footage is framed first.

**Smaller shapes keep up better.** On either route the player has less
to read from the card for each picture, so a smaller picture plays
more frames on time compressed and a faster rate uncompressed.

**Free shapes.** Beyond the presets, any width from 4 to 320 that is a
multiple of 4, by any height from 1 to 256, is a valid shape (`320x150`,
`280x224`, `256x240` and so on). `--aspect` derives the height for a
target displayed aspect ratio - `--aspect 2.35` gives true cinema scope,
with the pixel shape corrected for automatically. `--aspect` also takes
a preset or `WIDTHxHEIGHT` name, meaning that shape's ratio as the Next
shows it: `--width 256 --aspect 16:9` is a 16:9 picture 256 wide
(256x154). It pairs with `--width` (320 if you
leave `--width` out).

**`--width` on its own** takes its height from the source's own
displayed ratio, and the encoder says what it worked out:

```
  note: --width 256: source is 16:9 -> 256x154
```

In the build, where `VIDASPECT` (or a `--shape` or `--aspect` in
`VIDOPTS`) sets a shape for every clip, a clip's bare `--width` takes
its height from that shape's ratio instead, and the build says so
([Where the settings go](#where-the-settings-go)). A source too tall for the width is limited to 192 lines at
width 256 and 256 lines at any other width, with a note that the
picture is then not at the source's ratio (a 4:3 source at 256 wide
would need 205 lines, so it gets 192); so a bare `--width 256` is
always 192 lines or fewer, and always uncompressed (below). With
`--shape` beside it, `--width` is set aside, because the shape sets both
width and height:

```
  note: --shape 16:9 sets both width and height; --width 256 is set aside
```

`--aspect` with `--shape` uses `--aspect` and notes that `--shape` is
set aside. One exception: a picture 256 wide and 192 lines or
fewer (`classic`, `classic-wide`, `256x100` and so on) is offered
uncompressed only. The build encodes such a clip uncompressed and says
so; a clip whose options ask for the compressed route at such a shape
stops the build.

**Encode the picture at its own height.** A widescreen clip that is
320x136 should be encoded as 320x136, not padded with black bars to
320x192 or any other taller size. The player centres a shorter picture
by itself, and bars baked into the source are read from the card like
any other pixels.

## The two routes

**Compressed** stores a whole picture at each scene change and after
that only the pixels that changed. It plays the full 320x256 screen at
up to 25 frames a second, and on footage that mostly holds still it
plays every frame. Where a lot of the picture changes at once - water,
weather, crowds, a camera moving over detail - a picture can take
longer to draw than one frame allows. It is then shown a little late,
or, when it would be very late, left out, and the next one is shown in
its place. You see that as uneven motion: a hitch, a jump, a stretch
that looks slower than the rest. You never see half a picture, and the
sound is never affected.

**Uncompressed** (`--direct`) stores every picture whole, and plays at
a steady rate: the fastest the shape keeps up with, or the rate you ask
for. Motion is even, but the rate goes down as the picture gets bigger,
and every second of it costs well over a megabyte of card space.

| Shape | Fastest steady rate, stereo | Fastest steady rate, mono | What `--direct` alone gives |
|---|---|---|---|
| 320x256 | 18.92 | 20.27 | 18.92, stereo |
| 320x240 | 19.96 | 21.37 | 19.96, stereo |
| 320x224 | 21.64 | 23.05 | 21.64, stereo |
| 320x208 | 23.01 | 24.53 | 23.01, stereo |
| 320x200 | 23.89 | 25 | 25, mono |
| 320x192 and smaller | 25 | 25 | 25, stereo |
| 280x224 | 24.49 | 25 | 25, mono |
| 256x256 | 23.6 | 25 | 25, mono |
| 256x240 | 24.88 | 25 | 25, mono |
| 256x192 and smaller | 25 | 25 | 25, stereo |

Rates are frames a second. With no `--fps`, an uncompressed clip
takes the fastest steady rate up to 25: mono when mono reaches 25 and
stereo does not, otherwise stereo, even when mono would be a little
faster (choose `--direct-sound mono` for that). With `--fps`, the clip
plays at your rate if the shape keeps up at it; if it does not, the
encoder refuses and names the rates the shape does reach and the
tallest picture at your width that keeps your rate.

Both routes play tear-free: the player draws each picture on a screen
you cannot see and shows it only when it is complete.

Neither route is better. Compressed keeps the big picture and the full
rate where it can, at the cost of uneven motion where it cannot;
uncompressed keeps the motion even, at the cost of rate, picture size
and card space.

## How the build chooses, and when to choose yourself

With no route given, the build encodes a clip compressed and compares
the result with what uncompressed would give at the same shape. It
encodes the clip uncompressed instead when either:

- compressed would play fewer frames a second, on average, than
  uncompressed plays steadily, or
- compressed would show fewer than 10 in 100 pictures on time.

Either way it prints a note saying which route it took and why:

```
  note: compressed plays this clip at 17.30 frames a second on average, below the 18.92 the uncompressed route gives it at 320x256; encoding uncompressed. --compressed keeps it compressed.
  note: compressed shows 2 in 100 frames of this clip on time, under the 10 in 100 the kit's default route accepts; the uncompressed route gives it 18.92 frames a second at 320x256; encoding uncompressed. --compressed keeps it compressed.
```

A clip that stays compressed prints how it plays:

```
  plays at 22.1 frames a second on average; 27 in 100 frames arrive on time; 19 of 165 frames are left out
```

Read it this way. *On time* means the picture was ready at the moment
it was due. A *late* picture is shown when it is ready, a fraction of
a frame or more after it was due, which is what makes motion uneven. A
frame *left out* is skipped altogether. The average counts the frames
shown. The higher the on-time figure, the smoother the motion; below
half, the encoder adds a line suggesting a lower `--dither` or mono
sound. If uncompressed could not hold the
clip either - too long for the 256 MB file limit at its rate, say - the
note says so and the clip stays compressed.

**When you give a rate.** A rate you type with `--fps` (or set with
`VIDFPS`) is never changed. With no route given, the build still
compares the two routes, but against your rate: it encodes the clip
uncompressed only when uncompressed keeps that shape at your rate, and
the note names the rate kept:

```
  note: compressed plays this clip at 20.0 frames a second on average, below the 25.0 asked for; the uncompressed route keeps 320x192 at 25 frames a second; encoding uncompressed. --compressed keeps it compressed.
```

Where uncompressed cannot keep your rate at that shape, the clip stays
compressed at your rate. The encoder prints a warning only when the
clip would have gone uncompressed had you typed no rate - compressed
plays it below the uncompressed fastest steady rate, or shows fewer
than 10 in 100 pictures on time. The warning says what the clip does
get and what you can do:

```
  warning: this clip cannot keep the 25 frames a second asked for: compressed plays it at 17.9 frames a second on average with 62 in 100 frames on time, and the uncompressed route cannot hold 320x256 at 25 (its fastest steady rate there is 18.92). Leave --fps out to let the encoder choose, give --fps 18.92, or use a smaller shape.
```

**Choosing a route yourself.** An explicit choice is always carried
out:

- `--compressed` keeps a clip compressed. Where uncompressed would play
  it at a higher rate, or compressed would show fewer than 10 in 100
  pictures on time, the encoder prints a warning, and encodes it
  compressed anyway:

  ```
    warning: compressed plays this clip at 17.30 frames a second on average, below the 18.92 the uncompressed route gives it at 320x256.
    warning: compressed shows 2 in 100 frames of this clip on time, under the 10 in 100 the kit's default route accepts; the uncompressed route gives it 18.92 frames a second at 320x256.
  ```

- `--direct` makes a clip uncompressed, at `--fps` if you give one or
  at the fastest steady rate if you do not.

Put either in the clip's `VIDOPTS_NNN` line ([Where the settings go](#where-the-settings-go)), or pick a
preset in the tuner that sets it ([The presets](#the-presets)). To choose one route for
every clip of a game, put it in `VIDOPTS` instead ([Where the settings go](#where-the-settings-go)).

**When to choose yourself:**

- **The clip is long.** Uncompressed costs well over a megabyte for
  every second ([Space on the card](#space-on-the-card-and-how-long-a-clip-can-be)). Past about 15 seconds it is spending more
  card than most games want to give one scene; set `--compressed`
  (Preset 5).
- **You prefer the uneven full-rate picture.** The build's rule is a
  floor, not a judgement. Look at both and keep the one you like; on
  some footage the compressed version reads better even with many late
  pictures. `--compressed` keeps it.
- **You prefer even motion.** Detailed motion that fills the frame -
  sea, rain, smoke, foliage, crowds - often looks better uncompressed
  at a lower steady rate than compressed with many late pictures, even
  when compressed passes the rule. `--direct` (Presets 2 and 3).
- **You want 25 frames a second, every one even.** Uncompressed at
  320x192 or smaller, or at one of the mono shapes in the table above
  (Preset 3).

**A clip that looks uneven.** Try these, roughly cheapest first:

1. **Mono sound** (`--direct-sound mono`). Stereo takes a little more
   of the player's time on every frame. On the compressed route the
   encoder already picks mono when stereo would leave fewer than 90 in
   100 frames on time; uncompressed, mono reaches a higher rate at the
   larger shapes.
2. **Less dither** (`--dither 0`, or `--dither 0.3`). Dither changes
   pixels from frame to frame, and every changed pixel costs drawing
   time on the compressed route. Gradients may show steps.
3. **A smaller shape** - `16:9`, then `scope`. Less to read for each
   picture, on either route.
4. **The uncompressed route at a lower steady rate**, Preset 2 or 3.
   Motion is even; the rate is lower.
5. **A calmer source**: a shorter or steadier shot, `--prefilter` on a
   grainy one (Preset 4).

## The presets

Each one is a complete answer for a class of footage, and each is an
entry in the tuner's route menu. Copy the line into your `<GAME>.CFG`,
adjust the video number, build.

### Auto - the kit default

```
SET VIDOPTS_001=
```

Nothing at all: the build chooses the route as [How the build chooses](#how-the-build-chooses-and-when-to-choose-yourself) describes,
full 320x256 at up to 25 frames a second. The tuner calls this
**Auto (kit default)**. Start here, read the note the build prints,
and look at the result.

### Preset 1 - Quiet scene

**For:** held shots, slow zooms and pans, talking heads, title cards,
establishing shots - anything where most of the frame is the same from
one moment to the next.

```
SET VIDOPTS_001=--compressed
```

For a zoom or pan that never stops, the tuner's **Quiet scene,
continuous motion** drops the dither, which keeps far more frames on
time; gradients may show steps:

```
SET VIDOPTS_001=--compressed --dither 0
```

**You get:** the whole screen at up to 25 frames a second, and on this
kind of footage nearly every frame on time.

**You pay:** nothing on quiet footage. On busy footage this keeps the
clip compressed even where uncompressed would play it at a higher rate;
the encoder warns when that happens.

### Preset 2 - Full-screen action

**For:** detailed sustained motion filling the whole frame - sea,
weather, falling snow, crowds, smoke - where you want a big picture and
can accept a lower rate.

```
SET VIDOPTS_001=--direct --shape 320x240 --fps 16.67
```

For a 16:9 source, use its own shape instead. At 320x192 the picture
plays at the full 25 frames a second, in stereo:

```
SET VIDOPTS_001=--direct --shape 16:9 --fps 25
```

Or keep the height and narrow the picture to 256 pixels, with black at
the sides, for a fifth less card space:

```
SET VIDOPTS_001=--direct --shape 256x240 --fps 16.67
```

**You get:** a 320x240 picture - the full width and all but 16 lines of
the height - with even motion, every picture exactly as the encoder
made it.

**You pay:** card space - about 1.3 MB for every second - and, at
320x240 and 256x240, two-thirds of the motion rate: 16.67 frames a
second instead of 25. Each picture is held for the same time, so the
motion steps evenly, but it is noticeably less smooth; look at it
before committing. Without `--fps 16.67` the same shapes play at their
fastest steady rate instead (19.96 at 320x240, 25 mono at 256x240), at
the cost of slightly unequal picture times ([Frame rate](#frame-rate-and-matching-your-source)).

### Preset 3 - Action at full rate

**For:** the same detailed motion as Preset 2, when smooth movement
matters more than picture size.

```
SET VIDOPTS_001=--direct --shape 256x192
```

For a cinematic wide framing at full width instead:

```
SET VIDOPTS_001=--direct --shape 320x160
```

For a taller picture at 25 frames a second, with mono sound:

```
SET VIDOPTS_001=--direct --shape 280x224
```

**You get:** 25 frames a second, even motion, every picture exactly as
the encoder made it.

**You pay:** the picture is smaller. `256x192` is the classic Spectrum
frame, centred; `320x160` uses the full width but is letterboxed;
`280x224` has black at the sides as well as above and below, and its
sound is mono, because stereo keeps 280x224 up only to 24.49 frames a
second. There is no full-screen version of this preset: uncompressed,
320x256 plays at 18.92.



### Preset 4 - Grainy or noisy source

**For:** film grain, sensor noise, heavy source compression, or any
footage that looks busy even where nothing is moving. Grain is change
as far as the compressed route is concerned, and it is paid for on
every frame.

Add `--prefilter` to whichever preset you are already using - it is an
extra option, not a route of its own:

```
SET VIDOPTS_001=--compressed --prefilter
```

`--prefilter` runs a light temporal denoise before encoding. It can be
given an explicit ffmpeg filter string if you want to control it, but
the bare form is deliberately conservative and is the one to try first.

**You get:** on the compressed route, fewer changed pixels a frame, so
more frames on time. On the uncompressed route a picture costs the same
whatever is in it, so denoising there only changes how it looks.

**You pay:** a little fine texture. On clean sources it takes away more
than it gives, so this is not a default.

### Preset 5 - Long cutscene

**For:** a long scene mixing still and busy shots, too big to store
uncompressed ([Space on the card](#space-on-the-card-and-how-long-a-clip-can-be)).

```
SET VIDOPTS_001=--compressed --dither 0 --direct-sound mono
```

**You get:** the whole screen, at a fraction of the uncompressed card
space, with no dither and mono sound so that as many frames as possible
arrive on time.

**You pay:** busy whole-screen movement still drops below 25 frames a
second and moves unevenly; gradients may show steps. A smaller shape
(`--shape 16:9`) helps both.

If a long sequence really needs even full motion, consider cutting it
into separate numbered clips played one after another, and send only
the busy ones uncompressed. Each play is its own load, so expect a beat
between them - this works for a sequence with natural cuts, not for one
continuous shot.

## The uncompressed route

What decides an uncompressed clip's sound, rate and height, and how
your own card moves the limits.

### Mono sound

Mono sound - one channel, played from both speakers - takes the player
less time on every frame than stereo, and that time goes to the
picture.

- **Uncompressed**, with the sound left on `auto`, a clip is mono only
  where mono keeps its rate and stereo does not (with no `--fps`, where
  mono reaches 25 and stereo does not), and the encoder prints a note
  saying so. `--direct-sound stereo` keeps stereo: with no `--fps` at
  stereo's own fastest steady rate, and with `--fps` only where stereo
  keeps that rate (the encoder refuses otherwise). `--direct-sound mono`
  gives mono everywhere, which raises the fastest steady rate of the
  larger shapes (the table in [The two routes](#the-two-routes)).
- **Compressed**, with the sound left on `auto`, a clip is stereo when
  9 in 10 or more of its frames arrive on time with stereo, and mono
  otherwise, with a message giving the stereo figure. `--direct-sound
  stereo` or `--direct-sound mono` chooses.

Mono sound plays about 0.4 percent slower than stereo, so it sounds a
shade flat - far less than a semitone - and a mono clip runs about 0.4
percent longer. The picture keeps pace with the sound, so the two never
drift apart.

### Uncompressed limits and your card

The tallest uncompressed picture that plays at 25 frames a second, for
each width, when you leave `--fps` out:

| Width | Stereo sound | Mono sound |
| ----- | ------------ | ---------- |
| 320 | 192 lines | 203 lines |
| 280 | 217 lines | 232 lines |
| 256 | 238 lines | 256 lines |

At 16.67 or 12.5 fps every shape up to the full 320x256 plays. Ask for
a rate a shape does not keep up with and the encoder refuses, naming
the fastest rate the shape plays at and the tallest picture at your
width that plays at your rate. The fastest steady rate keeps a margin
of 1 percent in hand; a rate you give with `--fps` is held to the
measured limit itself, which can admit a few lines more.

**Scene cuts.** The first picture of every scene also carries that
scene's palette, which takes the player a little longer. Where a scene
lasts a single frame - cuts on two consecutive frames - that frame's
picture is left out and the previous picture stays on screen for it,
so no picture has to wait for a palette change. Its sound still plays. A picture that would otherwise be shown too late is left out the
same way. The encoder prints how many:

```
  note: uncompressed leaves out 3 frames, at scene cuts on consecutive frames or where a frame would be late.
```

These limits were measured on one Next with one SD card. Cards differ a
little in how fast they hand over data, so a clip right at a limit may
run late on a slower card - the motion stalls or the sound breaks up.
If that happens, use a smaller shape or a lower frame rate, or tell the
encoder about your card with `--direct-transport-factor`: `1.05` says
your card takes 5 percent longer per byte than the measured one, and
every limit moves down to match. The default is 1.00.

**Stall budget.** Now and then a card pauses briefly before handing
over the next block of a file. `--stall-budget measured` makes the
encoder allow, on every frame, for the longest such pause measured on
the bench card. That pause was a single short wait, so the option moves
the limits by less than a line; it is off by default.

## Frame rate, and matching your source

**25 frames a second is the most a clip plays.** Compressed clips aim
at 25 and show fewer where pictures are late or left out ([The two routes](#the-two-routes)).
Uncompressed clips play at a steady rate of 25 or less. A higher
`--fps` is encoded as given, with a warning, because it has not been
tested on the Next:

```
  warning: 30 frames a second is above 25, which is not a tested rate on the Next
```

**25, 16.67 and 12.5 are the even rates.** The display shows 50
pictures a second, so at 25 each frame is on screen for two of them, at
16.67 for three and at 12.5 for four. At any other rate - an
uncompressed clip's fastest steady rate of 18.92, say - most frames
show for the same time and a few for one display picture more, so
steady motion is smoothest at those three rates. The encoder says so
when it encodes at another rate:

```
  note: this clip plays at 18.92 frames a second; at 25, 16.67 and 12.5 frames a second nearly every frame shows for the same time, so steady motion is smoothest at those rates.
```

On footage that is mostly cuts or irregular movement the difference is
hard to see, and the higher rate is worth more. On a steady pan, try the
clip at the next even rate below with `--fps` (16.67 below 25) and keep
whichever you prefer.

**There is a floor.** One frame may carry at most 3072 sound bytes, so
15625 Hz stereo needs 10.17 fps or more. The encoder refuses an encode
below the floor and names the remedy - raise the frame rate. A few
rates leave no room in a frame for the player's own marker bytes; the
encoder refuses those too, naming the nearest rates that work.

**Your footage is retimed for you.** Almost no source material is 25p:
film is 24 (or 23.976), and most cameras and stock libraries shoot 30 or
29.97. Every one of those has to be resampled in time on the way in, and
how that is done is visible. The encoder blends to the target rate,
automatically, whenever the source rate is not the target rate. A source
that is already at the target rate is not touched at all.

Two overrides, both per title via `VIDOPTS`/`VIDOPTS_NNN`:

| Setting | Use it for |
| ------- | ---------- |
| (nothing) | The default blend. Correct for most footage, and always correct if you are unsure. |
| `--retime mci` | Slow pans and zooms. Reconstructs the in-between motion rather than mixing two frames, and on slow-moving material that reads as smoother. Wrong for water, smoke, crowds and anything else that moves non-rigidly, where it tears. |
| `--retime drop` | Fast or heavily cut material. Picks the nearest source frame and keeps it sharp, at the cost of an uneven cadence - a 30 fps source loses every 6th frame, and a 24 fps source gains a duplicate once a second. |

**This matters more on the uncompressed route.** Uncompressed playback
reproduces every picture exactly as the encoder made it, blended
in-between frames included, so if you can see the blend you will see it
clearly. On a slow uncompressed shot try `--retime mci`; on a fast cut
one try `--retime drop`.

## Space on the card, and how long a clip can be

**Uncompressed costs 1 to 1.6 MB for every second of screen time -
roughly 60 to 100 MB a minute** at the preset shapes. A smaller shape or
a lower frame rate costs less, roughly in proportion to the pixels sent
each second. A frame is its sound and its picture; the first frame of
each scene also carries that scene's palette, 512 bytes more.

| Preset | Shape and rate | Per frame | Card space |
| ------ | -------------- | --------- | ---------- |
| 2 | 320x240 at 16.67 fps | 78,848 bytes | about 1.31 MB per second |
| 2 | 320x192 at 25 fps | 62,976 bytes | about 1.57 MB per second |
| 2 | 256x240 at 16.67 fps | 63,488 bytes | about 1.06 MB per second |
| 3 | 256x192 at 25 fps | 50,688 bytes | about 1.27 MB per second |
| 3 | 320x160 at 25 fps | 52,736 bytes | about 1.32 MB per second |
| 3 | 280x224 at 25 fps | 64,000 bytes | about 1.60 MB per second |

All with stereo sound except 280x224, which is mono. The full 320x256
screen at its fastest steady rate, 18.92 frames a second with stereo
sound, is 83,968 bytes a frame, about 1.59 MB per second.

**Compressed clips are smaller**, by an amount that depends on how much
of the picture changes: a held shot costs little more than its sound,
while busy footage costs nearer the uncompressed figure for the frames
it shows. The encoder prints the finished size, and the `.vid` file in
`VIDEO\` is the file that goes on the card.

Budget accordingly. Three uncompressed cutscenes of twelve seconds each
is 40 to 60 MB - fine on a modern card, but it is the largest thing in
most games by a wide margin, and it is worth deciding early which scenes
deserve it.

### Clip length limit

A video file can be up to **256 MB**, and no clip may run past **65535
frames** - roughly 43 minutes at 25 fps, 87 at 12.5. Divide 256 MB by
the rate in the table above for the longest uncompressed clip each shape
can carry: **between about two and three-quarters and four and a
quarter minutes** at the preset shapes, and longer at smaller ones.
Compressed clips carry far more in the same 256 MB, and on very cheap
material the frame count becomes the limit first.

You do not have to work either limit out yourself: the encoder checks
both before it writes anything, and if a clip is over it says so, and
names the longest clip your shape and frame rate can reach. Nothing it
writes is too big to play. With no route given, a clip too long to go
uncompressed simply stays compressed, and the note says why.

## Where the settings go

Settings go in a clip's `VIDOPTS_NNN` line, as below; the
[tuner](#the-tuner) writes the same lines for you, and
[Encoding by hand](#encoding-by-hand) takes the same options.

**Per video, with `VIDOPTS_NNN`.** Set it for the video number, and the
next build re-encodes that clip:

```
SET VIDOPTS_001=--direct --shape 320x240 --fps 16.67
```

This is the normal place for anything in this document, because these
are per-clip decisions - one cutscene may want one route and the next
another. `VIDASPECT`, `VIDFPS` and `VIDOPTS` apply to
*every* clip in the game, so use those only for something you
genuinely want everywhere.

**A clip's own setting wins over a global one.** Where `VIDOPTS_NNN`
and a global setting disagree, the clip's line decides for that clip.
That includes the route: if `VIDOPTS` chooses one route
for the game (`--compressed`, say) and a clip's `VIDOPTS_NNN` chooses
the other (`--direct`, or an uncompressed preset from the tuner), that
clip is encoded the way its own line says. The one exception: a clip
cannot be compressed at a 256-wide shape of 192 lines or fewer, so
`--compressed` in a clip's line with such a shape from `VIDASPECT` or
`VIDOPTS` stops the build with an error naming where each came from;
give the clip its own 320-wide `--shape`, or drop one of the two.

Every global value a clip's own line replaces is named in the build
output, on a line for that clip just before it encodes:

```
  001: its own --fps 25 replaces VIDFPS=16.67
  001: its own --shape 16:9 replaces VIDASPECT=scope
  002: its own --direct replaces the global --compressed
  003: its own --width 256 takes its height from the ratio of VIDASPECT=scope
```

Put `VIDOPTS_NNN` lines, and any `VIDASPECT`, `VIDFPS` or `VIDOPTS`
line, in your game's own settings file, `<GAME>\<GAME>.CFG`.
Each game then keeps its own: video 001 in one game never shares
settings with video 001 in another. A line in `CONFIG.local.BAT` would
also work, but that file is read last and applies to every game you
build, so it masks the same line in every game's `.CFG`. Do not put
them in `CONFIG.BAT`, which a kit update replaces. See
[Getting started](configuration.md) for how the three
files combine.

**Before you drop your own footage into `VIDEO\001.mp4` or `002.mp4`,
read the `VIDOPTS_NNN` lines already in your `<GAME>.CFG`.** A game
copied from the starter keeps the lines written for the starter's demo
clips. Options that suited a cartoon will not suit your footage, and
they apply silently to whatever file you put in that slot. Delete them
from your `.CFG`, or reset the clip in the tuner.

### The build's own encode settings

| Setting | Meaning |
|---------|---------|
| `VIDASPECT` | Shape for every encode: a preset name, `WIDTHxHEIGHT`, or a bare aspect number (`2.35`, a free height at 320 wide). Blank = `full`. |
| `VIDFPS` | Frames per second for every encode. Blank = 25 compressed, and the encoder may choose a lower steady rate for a clip it makes uncompressed. Set, the rate is never changed: a clip with no route stays compressed at it, or goes uncompressed only where its shape keeps that rate; a clip kept compressed gets a warning only where it would have gone uncompressed had no rate been set ([How the build chooses](#how-the-build-chooses-and-when-to-choose-yourself)). A `--direct` clip whose shape cannot keep it is refused. |
| `VIDOPTS` | Extra encoder options for every encode (`--dither 0.3`, say). |
| `VIDOPTS_NNN` | Extra options for video `NNN` only (3-digit number), appended after `VIDOPTS`. |
| `VIDPROFILE` | An older way of naming the shape (`n0` to `n4`), read only when `VIDASPECT` is blank. Use `VIDASPECT` instead. Beside a `VIDASPECT` it is set aside with a note: `note: VIDPROFILE=n1 is set aside: VIDASPECT=16:9 sets the shape; remove VIDPROFILE (deprecated)`. |

**Option names are typed in full.** The encoder does not accept a
shortened option: `--dith 0.3` stops the encode with `error:
unrecognized arguments: --dith 0.3`. Write `--dither 0.3`.

**Warnings about the settings themselves.** Before it encodes anything,
the build reads the video lines of `CONFIG.BAT`, your `<GAME>.CFG` and
`CONFIG.local.BAT`, and warns about any it would otherwise pass over
without a word. Each warning names the line and the file:

| Warning | What it means |
|---|---|
| `warning: VIDFPS_001 (in MYGAME.CFG) is not a video setting the build reads; it is ignored - options for one clip go in VIDOPTS_NNN, NNN its three-digit number` | A `VID` name the build does not know, here a misspelling. Per-clip options all go in `VIDOPTS_NNN` (`SET VIDOPTS_001=--fps 20`). |
| `warning: VIDOPTS_007 (in MYGAME.CFG) is for clip 007, but VIDEO has no 007.mp4 or .mkv; it is ignored` | A clip's line with no source to encode. Check the number, or remove the line. |
| `warning: MYGAME.CFG line 8 is not read: 'SET VIDOPTS_001 =--direct' - write it as SET NAME=value, with no space before the =` | A line the build cannot read, so it has no effect. |
| `warning: VIDFPS is set more than once in MYGAME.CFG; the build uses the last value set, '20'` | The same name twice in one file. Only the last one counts; remove the other. |
| `warning: VIDOPTS in MYGAME.CFG uses %VIDOPTS%, which the build does not expand - it is read as written, '%VIDOPTS% --prefilter'; write the whole value out on one SET line` | The build reads each value as written and does not expand a `%NAME%` in it, so `SET VIDOPTS=%VIDOPTS% --prefilter` does not add to an earlier `VIDOPTS`. Put all the options on one line. |
| `ERROR: clip 001 has more than one source in VIDEO (001.mkv and 001.mp4) - keep one of them` | Two files in `VIDEO` give the same clip number, so the build stops rather than pick one. Keep one and move or delete the other. |
| `ERROR: clip 001 has more than one source in VIDEO (001.mp4 and 001.vid) - keep one of them` | A `.vid` you made (one the build did not encode) shares its number with a source, or two `.vid` files do (`001.vid` and `1.vid`). Either would land on the card as `001.VID`, so the build stops rather than replace or drop one. Keep one and move or delete the other. |

A clip whose options give neither `--compressed` nor `--direct` takes
the build's rule in [How the build chooses](#how-the-build-chooses-and-when-to-choose-yourself). To keep every clip compressed with no
fallback, put `--compressed` in `VIDOPTS`; to make every clip
uncompressed, put `--direct` there. Either way, a clip whose own
`VIDOPTS_NNN` chooses the other route is encoded that way, except
`--compressed` against a 256-wide global shape (above).

For most repeated options the encoder takes the last occurrence, so
`VIDOPTS_NNN` wins over `VIDOPTS`. Shape is guaranteed rather than left
to order: a `VIDOPTS_NNN` that sets its own `--shape` or `--aspect`
always wins, because the build leaves `VIDASPECT` out for that video. A
bare `--width` in `VIDOPTS_NNN` keeps the global shape's ratio and takes
its height from it.

Two global settings that disagree, and an option given twice in one
line, are named as well. `VIDOPTS` comes after `VIDASPECT` and `VIDFPS`,
so its `--fps` or `--shape` is the one used, except that an `--aspect`
always wins over a `--shape`; within one line the last of a repeated
option is used. The build prints a line for each, once per build for the
global settings and per clip for a clip's own line:

```
  note: --fps 25 in VIDOPTS replaces VIDFPS=20
  note: --shape scope in VIDOPTS replaces VIDASPECT=16:9
  note: VIDASPECT=2.35 replaces --shape scope in VIDOPTS
  note: --dither 0.4 replaces the earlier --dither 0.2 in VIDOPTS
  001: --dither 0.4 replaces the earlier --dither 0.2 in VIDOPTS_001
```

The tuner shows the same lines: the global ones above the clip list, a
clip's own in its notes.

The `.vid` beside the source is an encode cache. A clip re-encodes by
itself when:

- its options changed - the effective `VIDASPECT`, `VIDFPS`, `VIDOPTS`
  and `VIDOPTS_NNN` for that video,
- the kit's encoder changed what it writes,
- the source is newer than the `.vid`, or
- the source's size changed (so a replaced source re-encodes even when
  the new file is older).

There is nothing to delete by hand. What the cache recorded is kept in
a sidecar, `VIDEO\NNN.vid.args`, which keeps the source's size but not
its date, so copying a game folder elsewhere does not make its clips
encode again as long as each `.vid` is no older than its source.

**Encode time.** The encoder is deliberately slow, and an automatic
route choice that falls back encodes the clip both ways. Expect minutes
per clip, once per source or settings change.

## The tuner

Per-clip tuning has a window: run `VIDTUNE.BAT`.
Pick a clip, preview a segment, adjust shape, frame rate, sound, dither
and the other settings above, encode and accept - the settings land in
`VIDOPTS_NNN` in your game's `<GAME>.CFG`, so the next build reproduces
the same encode.

The tuner works on the game `GAME` selects. When you accept an encode
it saves the matching `VIDOPTS_NNN` line into that game's
`<GAME>.CFG` (creating the file if it is not there yet, as Encode
Stale + Edited also does when it saves a clip) and never edits
`CONFIG.BAT`, so the settings survive a kit update. Resetting a clip
removes its line, or writes an empty `SET VIDOPTS_NNN=` when a
`CONFIG.BAT` line needs clearing. Accepting a clip on the kit defaults
(Auto, no options) writes `SET VIDAUTO_NNN=accepted` instead, a note
for the tuner that the build never reads.

The tuner refuses to save in two cases, and says why:

- **The game is the shipped `STARTER\`.** A kit update would replace
  the file and lose your tuning. Copy the starter to your own game
  folder and tune the copy - see
  [Starting a new game](first-game.md#starting-a-new-game).
- **`CONFIG.local.BAT` already sets that `VIDOPTS_NNN`.** That file is
  read last, so its line would hide what the tuner saved. Move the line
  from `CONFIG.local.BAT` into `<GAME>.CFG`, then accept again.

For a game in an older kit's layout, see
[Older kits](updating.md#older-kits).

**Auto.** A clip with no settings of its own opens on **Auto (kit
default)**, which encodes exactly as the build will, route choice
included. Opening a clip saves nothing and does not mark it `edited`.
After an encode, the line under the route names the route the encode
came out on - compressed with its average frame rate, or uncompressed
with its rate and sound - and the encoder's route notes and warnings
show in amber in the status bar.

**The route menu** lists Auto first, then the [presets](#the-presets) and
their variants: Action at full rate (wide, tall), Full-screen action
(16:9 source, narrower), Quiet scene (continuous motion) and Long
cutscene. Each entry shows what it will change, and what an
uncompressed one costs, before you pick it.
Accept a clip on Auto and the tuner records that you chose it, so the
clip no longer counts as untouched; Revert forgets it again.

**The size line** under the route says what the clip costs: for an
uncompressed clip its sound and megabytes a second, and the size of the
whole clip when its length is known, with a warning past the 256 MB
limit; for a compressed clip, that the size depends on the footage and
an encode shows it. It also reminds you that every clip plays through a
third screen, 80K more memory while it plays.

**The notes line** under the size line, in amber, says before you
encode what the build will say about the clip's settings: each global
value the clip's own settings replace, in the build's own words
(`its own --shape 16:9 replaces VIDASPECT=scope`), updated as you edit.
A clip whose saved line names both routes, such as `--direct
--compressed`, is refused by the build; the notes say so, which route
the panel is showing, and what saving will remove:

```
VIDOPTS_001 names two routes, --direct and --compressed: the build refuses it. The panel shows the uncompressed route (--direct); saving removes --compressed.
```

The build's warnings about the video lines of your settings files
([Where the settings go](#where-the-settings-go)) show in amber above the clip list.

**Every control shows what the build will use.** A setting in the
clip's own line shows in its control even when it matches a default:
with `VIDFPS=20`, a clip saved with `--fps 25` shows 25 in the rate
box, and it is saved again as `--fps 25`.

**The rate box.** A typed rate is the rate the clip is held to. Left
empty, the box says in grey what the encoder will choose, so you can
tell its choice from a rate you typed: `fastest steady: 18.92` for an
uncompressed clip (ticked `direct`, or a 256-wide shape), `25` for a
compressed one, and for a clip on Auto `25 compressed, or fastest
steady 18.92 uncompressed`. Typing a rate saves it as `--fps`, and the
size line shows what follows: on the uncompressed route at a shape
that cannot keep that rate, `uncompressed: too much for the card at
this shape and rate`; on Auto, compressed at that rate, with a warning
from the encoder if the clip cannot keep it.

**Width.** The width box (under Advanced) takes any width from 4 to 320
in steps of 4. Left without an aspect, the clip saves a bare
`--width`, and its height comes from the kit's shape ratio, or else
the source's own (see Shapes). The shape row shows the picture that
gives, such as `picture 256x154`, the size line costs that picture,
and the notes show the encoder's line for it:

```
note: --width 256: source is 16:9 -> 256x154
```

A picture 256 wide plays uncompressed only, and the notes say so as
the build does:

```
shape 256 wide is not offered compressed - encoding it uncompressed (--direct)
```

A width the encoder refuses is shown in red beside the box in the
encoder's words, such as `--width 250: the width is 4-320 in steps of
4`, and is kept as you typed it until you change it.

**Settings that apply to every clip.** Turning one off for a single
clip works where the clip's own line can say so: clear a shape set by
`VIDASPECT` and the clip saves `--shape full`; untick `direct` set in
`VIDOPTS` and the tuner ticks `compressed`, so the clip saves
`--compressed`. Some cannot be turned off from a clip's line: a rate
from `VIDFPS` (or `--fps` in `VIDOPTS`), and `--duration`,
`--prefilter` or `--compressed` in `VIDOPTS`. Cleared or unticked, the
control is struck through in amber, the notes say the setting still
applies, and the clip is not marked edited:

```
VIDFPS=16.67 is kit-wide and still applies to this clip: a clip's line cannot turn it off
```

Use the control's reset button, or change the setting in `<GAME>.CFG`
for every clip.

The **sound** setting is `auto`, `stereo` or `mono` on either route
(see [Mono sound](#mono-sound)); the readings under the preview show
which sound the encoded clip got. The **colour hold** setting is
`--sparse-hold`: steadier (the default) or previous frame.

A clip whose settings you have changed but not saved shows as `edited`
in the clip list. Revert throws those changes away and goes back to
the saved settings. Encode Stale + Edited encodes every stale or edited
clip with the settings you gave it, and saves them to `<GAME>.CFG`
the same way Accept does.

## Encoding by hand

The build's encode pass needs an encoder and ffmpeg, both resolved from
`TOOLSDIR` (see [Configuration](configuration.md)):

- **`videnc.exe`** (`tools\vidtools\videnc.exe`) - the standalone encoder,
  which ships with the kit. No Python needed, nothing to download, and
  it is preferred automatically. It shares `tools\vidtools\` with
  `vidtune.exe` and runs from that folder's `_internal\`, so keep the
  folder whole.
- **`lib\videnc.py`** - the same encoder as a script, the fallback if
  `videnc.exe` is ever missing. Needs Python 3, Pillow and numpy
  (`pip install Pillow numpy`).
- **ffmpeg** (`tools\ffmpeg\bin\ffmpeg.exe`) - required either way, for
  reading the source video. `tools\README.txt` has the download.

None of this is needed for pre-encoded `.vid` files - a kit with only
`.vid` sources, or with no `VIDEO\` at all, builds with no encoder
present.

Run the encoder by hand for per-file control or to cut a clip from a
longer source:

```
videnc.exe INPUT.mp4 VIDEO\001.vid --shape 16:9 --start 00:00:03 --duration 4
```

`python lib\videnc.py ...` takes the same options. The ones this
document uses:

| Option | What it does |
|---|---|
| `--shape S` | A preset name or `WIDTHxHEIGHT` (width 4 to 320 in steps of 4, height 1 to 256; a 256-wide picture of 192 lines or fewer needs `--direct`). Default `full`: the source centre-cropped to 4:3. |
| `--aspect A` | Derive a free height from a displayed aspect ratio instead: a number (`2.35`), or a preset or `WIDTHxHEIGHT` for that shape's ratio. Pairs with `--width` (default 320) and wins over `--shape`, with a note. |
| `--width W` | Picture width, 4 to 320 in steps of 4. With `--aspect`, the height follows that ratio; on its own, the source's displayed ratio (a note names the shape worked out). Set aside, with a note, beside `--shape`. |
| `--fps N` | Frames per second. Default 25 compressed; uncompressed, the fastest steady rate up to 25. A rate you give is never changed: with no route, the clip goes uncompressed only where its shape keeps that rate, and otherwise stays compressed, with a warning only where it would have gone uncompressed had no rate been given. Above 25, a warning that the rate is untested. |
| `--compressed` | The compressed route, with no fallback to uncompressed; warns where uncompressed would play more frames a second, or where fewer than 10 in 100 pictures are on time. |
| `--direct` | The uncompressed route (Presets 2 and 3). |
| `--direct-sound M` | `auto` (default), `stereo` or `mono`, on either route. See [Mono sound](#mono-sound). |
| `--sparse-hold M` | Compressed only: what colours are kept steady against, `hidden` (default, fewer changed pixels) or `previous` (try it if still areas shimmer). Giving it also chooses the compressed route. |
| `--retime M` | How a source at another rate is resampled: `blend` (default), `drop` or `mci`. |
| `--dither AMP` | Blue-noise dither amplitude, 0.0 to 1.0. Default 0.5: 0 is no dither and hard steps on gradients, 1 is the smoothest gradients and the most visible pattern noise. Lower keeps more compressed frames on time. |
| `--prefilter` | Light temporal denoise before encoding (Preset 4). Takes an ffmpeg filter string if you want to name your own. |
| `--direct-transport-factor F` | Moves the uncompressed limits for a card slower or faster than the one they were measured on. Default 1.00. With `--direct`, or with no route given (the uncompressed fallback uses it). |
| `--stall-budget M` | `off` (default) or `measured`: allow for the bench card's longest pause on every uncompressed frame. With `--direct`, or with no route given. |
| `--start HH:MM:SS`, `--duration S` | Cut a clip out of a longer source. A `--duration` that runs past the end of the source gives a shorter clip, with a note: `note: --duration 20 runs past the end of the source; the clip is 12.40 seconds long`. |

Type every option name in full; a shortened one is refused.

[Video format](reference/video-format.md) lists the full set, and
documents every option and the NXV file layout;
[How a clip plays](#how-a-clip-plays) covers what happens to the screen
and to game audio around it.

For a one-off encode, or to cut a clip from a longer source, run the
encoder yourself:

```
tools\vidtools\videnc.exe source.mp4 VIDEO\001.vid --direct --shape 320x240 --fps 16.67 --start 00:01:12 --duration 8
```

Keep the source file outside `VIDEO\` when you do this. A
`VIDEO\001.mp4` (or `1.mp4`) next to your hand-made `VIDEO\001.vid`
gives clip 001 two sources, and the build stops rather than encode
over your file. A `.vid` with no `.mp4` beside it is used exactly as
you made it.

## If it does not look right

**Uneven motion - hitches, jumps, stretches that look slower.** On a
compressed clip, pictures are arriving late or being left out: check
the build's "on time" figure, then work through "A clip that looks
uneven" in [How the build chooses](#how-the-build-chooses-and-when-to-choose-yourself). On an uncompressed clip at a rate other than 25,
16.67 or 12.5, see [Frame rate](#frame-rate-and-matching-your-source).

**Juddery or stuttering motion, at a regular beat.** The source frame
rate is being resampled badly. Check [Frame rate](#frame-rate-and-matching-your-source) - if you have set
`--retime drop`, remove it, and if you have not set anything, try
`--retime mci` on slow material.

**Motion that steps rather than flows, but at a steady even cadence.** A
16.67 or 12.5 fps encode looks like this and is meant to - Preset 2
trades motion for picture size on purpose. If you did not ask for a
lower `--fps`, check that no `VIDFPS` or `VIDOPTS` line in your `<GAME>.CFG` or
`CONFIG.local.BAT` is setting it for every clip.

**The whole clip runs slow, with the audio popping.** That is a 60Hz
display, not the encode: playback is designed for a 50 Hz display, and
no setting fixes it. See
[Testing your game](testing.md#50-hz-and-60-hz-displays).

**A pause, or a frame that holds, in the middle of an uncompressed
clip.** A single held frame at a quick pair of cuts is the scene-cut
rule in [The presets](#the-presets) at work. A longer pause usually means the card cannot
keep up: defragment it, or copy the file onto a freshly formatted one,
and try again. If it survives that, the clip is sitting at the top of
what your card can deliver: use a smaller shape or a lower rate, or
see [Uncompressed limits and your card](#uncompressed-limits-and-your-card).

**Gradients step visibly - skies, fades, soft lighting.** Raise the
dither with `--dither 0.8`. If instead what you are seeing is the dither
pattern itself, as a fine speckle over flat areas, lower it with
`--dither 0.3`. The default is 0.5 and suits most footage. On the
compressed route, lower dither also keeps more frames on time.

**Colours shimmer in still parts of a compressed picture.** Try
`--sparse-hold previous` (the tuner's colour hold, "previous frame").

**Everything looks worse than it did, across every clip.** Check
`VIDOPTS` and `VIDASPECT` in your `<GAME>.CFG` and in
`CONFIG.local.BAT` - those apply to every video in the game. Per-clip
settings belong in `VIDOPTS_NNN`.

## If it will not play

A cutscene that cannot start is skipped without a message, and the game
carries on as if it had played. The causes, most likely first:

| Cause | What to do |
| ----- | ---------- |
| No `NNN.VID` for that video number | Check the number in your `GFX n 13`, and check the file reached `RELEASE\<GAME>\DATA\` and then the card. |
| Not enough free memory | A clip needs a 2MB Next. When memory is short the player first empties the game's picture cache and tries again (see [Memory](#memory)); a clip that still cannot get its memory is skipped. Play it at a quieter moment, with fewer pictures or effects loaded around it. |
| The file is scattered across the card, or past the 256 MB limit | Defragment the card, or copy the file onto a freshly formatted one. A file over 256 MB cannot be played however it is laid out ([Space on the card](#space-on-the-card-and-how-long-a-clip-can-be)). |
| The file is not one this interpreter can read | A damaged copy, or a file made by a newer kit than the interpreter on the card. Re-encode it with this kit (a build does it by itself when the `.mp4` is there) and re-copy it. |

If the encoder itself refuses to make the file, it says why and names
the remedies in the same breath - it will not produce a video that
cannot play. The ones you are most likely to meet are a frame rate below
the sound floor (raise `--fps`) and an uncompressed shape that will not
keep up at the rate you gave:

```
error: the uncompressed route cannot keep 320x256 on time at 25 fps with stereo or mono sound. 320x256 plays at up to 18.92 fps stereo, 20.27 fps mono; the tallest picture 320 wide at 25 fps is 320x192 stereo, 320x203 mono. Use a lower --fps or a smaller shape, or leave --fps out for the fastest steady rate.
```

Take one of those, or leave `--fps` out and let the encoder pick the
fastest steady rate (18.92 here). The rates and heights the message
names keep the same 1 percent margin as the fastest steady rate. A rate
you type with `--fps` is accepted up to the measured limit itself (about
19.10 for 320x256 with stereo sound), with no margin in hand: on a
slower card a clip right at that limit may show late frames.

## How a clip plays

Every clip this kit encodes, compressed or uncompressed, is read
straight from the card as it plays, a section at a time, while its
sound plays from a ring in RAM. The sound sets the clock: each section
is due when the sound before it has played, and the sound never waits
for a picture.

The player paints each picture on one of three Layer 2 screens that is
not showing, then switches the display to it at a raster point it
chooses, so no picture is ever seen half drawn. A compressed picture is
painted over the screen that showed the picture three before it and
changes only what differs from that one. A picture that is not ready
by its due point is shown late, when it is ready; one the encoder knew
would be very late is left out of the file altogether, and the screen
before it stays up while its sound plays.

**Game audio.** A cutscene owns the sound hardware while it plays, and
puts music and looping effects back when it ends - see
[Audio](audio.md#two-sample-channels).

**Automatic picture restore.** When a cutscene ends, the player puts
the screen back by itself: the visible picture surface AND its palette
are snapshotted before the video starts and restored before the screen
is re-shown - no post-video redraw is needed (the starter's MOVIE verb
is just the play). Details worth knowing: the hidden back surface is
NOT preserved (its contents are undefined after a video - only matters
if a game draws there directly), the snapshot reserves a few memory
banks per session (see [Memory](#memory): the picture cache is emptied
first if the pool is short; a 1MB machine is outside video support
entirely), and a text-only game with the picture layer hidden pays nothing. A full
redescribe (`CLS` then `RESTART`, the starter's REEL verb) remains a
scene-change choice when the story moves on - a choice, not a
necessity.

**Contiguity.** Videos are read from the SD card at a rate that assumes
the file is reasonably contiguous. A heavily fragmented file refuses
to play: the ceiling is 8 fragments for a clip read off the card live,
which includes every clip this kit encodes.
Defragment the card (or re-copy the file to a freshly formatted card)
if a video will not start or stutters.

## Memory

Video needs a 2MB Next. While a clip plays it holds a set of RAM banks
for reading ahead, a copy of the picture that was on screen (put back
when the clip ends), and, for every clip this kit encodes, 80K for a
third screen, which is what makes playback tear-free.

If memory is short when a clip starts, the player empties the game's
picture cache and tries again. Nothing is lost: each picture loads
again from the card the next time it is shown, including a picture you
had loaded to fade in around the clip. A clip that still cannot get the
memory is skipped ([If it will not play](#if-it-will-not-play)).

Clips encoded by earlier kits are covered in
[Older kits](updating.md#video-from-earlier-kits).

## The starter game's demo clips

`STARTER\VIDEO\001.mp4` and `STARTER\VIDEO\002.mp4` build with the kit
so the video condacts work out of the box. `STARTER\STARTER.CFG` holds
a tuned `VIDOPTS_NNN` line for each, as worked examples of per-video
options: 001 encodes at the 16:9 shape, 002 at 12.5 frames a second on
the uncompressed route. Try the verbs MOVIE, which plays `001.VID` once, and REEL,
which loops `002.VID` until a key is pressed.
