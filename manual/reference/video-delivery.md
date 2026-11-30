# Video delivery

## How a clip is read and shown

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
before it stays up while its sound plays. On a KS3 (core 3.03.03) no
tearing was seen on either route.

**Compressed** is the default. It plays at a nominal 25 frames a
second, with as many pictures on time as the footage allows; the
encoder reports the average rate, the share on time and the frames
left out.

**Uncompressed** (`--direct`) stores every picture whole and plays at
a steady rate: the fastest the shape keeps up with, or the `--fps` you
give, which the encoder refuses when the shape cannot keep it. For the
fastest steady rate, at 25 fps the tallest pictures are 320x192,
280x217 and 256x238 with stereo sound (320x203, 280x232 and 256x256
with mono), and at 16.67 fps every shape up to 320x256 plays. The full
320x256 screen plays at 18.92 frames a second with stereo sound, 20.27
with mono. A frame whose scene lasts one frame is left out, so no
picture waits for a palette change. The limits were measured on one
card; see [Video](../video.md#uncompressed-limits-and-your-card) for a
slower card.

With no route given, the encoder writes the compressed clip unless
uncompressed plays more frames a second, or compressed shows fewer than
10 in 100 frames on time; see [Video](../video.md) and
[Video format](video-format.md#route-choice).

**Older clips.** Clips from earlier kits play as they always did. A
delta-layout clip that fits the player's RAM bank pool (about 1.2 MB on
a fresh boot) is loaded whole and played from RAM; a bigger one streams
from SD through a prefetch ring of the same banks. Old direct and raw
clips are read straight from the card.

## Memory

Video needs a 2MB Next. While a clip plays the player holds banks from
the pool for its reading and sound, a snapshot of the picture that was
on screen (see below), and, for a clip in the sparse layout (every clip
this kit encodes), five 16K banks - 80K - for the third screen.

If the pool cannot supply them, the player empties the game's picture
cache and tries once more. Nothing is lost: each cached picture loads
again from the card the next time it is shown, including a picture
loaded and waiting to be displayed (staged for a fade around the
clip). A clip that still cannot get its memory is not played, and the
game carries on.

## When a clip will not play

The Release interpreter the kit ships skips a clip that cannot start,
with no message, and the game carries on; a looping effect that was
playing is restored as if the clip had played. A DEBUG build of the
interpreter prints one of these on row 23:

| Message | Meaning |
| ------- | ------- |
| `VID FILE?` | No `NNN.VID` (or `PART<n>\NNN.VID`) for that video number. |
| `VID FMT?` | Not a file this interpreter plays: damaged, a newer layout, a header it refuses, or a sparse clip with flags $33 from an earlier development build. |
| `VID NOBANK2` | Not enough free banks, even after emptying the picture cache. |
| `VID SIZE?` | Too few free banks for a ring of the clip's size, even after emptying the picture cache. |
| `VID FRAG?` | The file is in more pieces on the card than the player can follow, or past the 256 MB ceiling. |

## Playback notes

**Game audio during playback.** A cutscene owns the sound hardware
while it plays: a sampled effect is stopped for the duration, and a
LOOPING one that was already playing when the clip started starts again
by itself the moment the clip ends - a one-shot does not, since it was
going to finish anyway; AY music is
frozen in place (paused, not stopped) and resumes automatically the
instant playback ends; and a BEEP still sounding when the video starts
is cut short, staying silent for the rest of its nominal duration
rather than resuming. No author action is needed for any of them.

A resumed loop restarts from the beginning rather than from where the
cutscene interrupted it, keeps whatever channel reservation it had, and
comes back on the same channel it was playing on. It is the second
sound to return, roughly a frame behind the music, and a loop that was
streaming from the card (over 24K) takes a moment longer while its
buffer refills. A video that refuses to play at all restores the loop
the same way.

The one case that does not resume is an effect triggered in the SAME
turn as the video. It has not started playing by the time the cutscene
takes the hardware, so the video discards it rather than let it start
underneath the clip, and there is nothing left to bring back. Trigger
the effect an entry earlier than the video and it resumes normally.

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
scene-change choice when the story moves on - a choice, no longer a
necessity.

**Contiguity.** Videos are read from the SD card at a rate that assumes
the file is reasonably contiguous. A heavily fragmented file refuses
to play: the ceiling is 8 fragments for a clip read off the card live,
which includes every clip this kit encodes, and 32 for an older
delta-layout clip small enough to play from RAM (exactly 32 is fine,
33 refuses).
Defragment the card (or re-copy the file to a freshly formatted card)
if a video will not start or stutters.

**60Hz displays.** NXV is 50Hz-designed (frames present on the 50Hz
vblank cadence); on a 60Hz display, expect slower playback and audio
popping - an accepted limitation, not a bug to report.
