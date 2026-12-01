# Samples across parts - KS3, 2026-12-01

A channel remembers the last sample number it loaded. Before the fix, after
a part switch (`EXTERN n 4`) the same number replayed the previous part's
sample instead of the new part's `PART2\NNN.WAV`. The fix tags the cached
number with its part; a cutscene's loop resume keeps its loop across a switch.

Result: leg A and leg B both pass, as reported by the owner.

| Step | Check | Expected | Result |
|---|---|---|---|
| A.3 | part 1 `SFX 1 1` (auto, COMPLETE) | low, 1 s | pass |
| A.4 | part 1 `SFX 3 13` (pinned, STREAMING) | low, 3 s | pass |
| A.6 | part 2 `SFX 1 1` after the switch | high, 1 s | pass |
| A.7 | part 2 `SFX 3 13` after the switch | high, 3 s | pass |
| A.8 | part 2 repeat of `SFX 1 1` | high, 1 s | pass |
| A.10 | part 1 `SFX 1 1` after switching back | low, 1 s | pass |
| A.11 | part 1 `SFX 3 13` after switching back | low, 3 s | pass |
| A.13 | part 1 `SFX 2 2` loop | hum keeps going | pass |
| A.14 | loop through the part switch | hum continues | pass |
| A.15 | `SFX 1 9` cutscene in part 2 | no hum in the clip; hum back after | pass |
| A.16 | `SFX 0 5` | hum stops | pass |
| B.2 | control, part 1 `SFX 1 1` | low, 1 s | pass |
| B.3 | control, part 1 `SFX 3 13` | low, 3 s | pass |
| B.5 | control, part 2 `SFX 1 1` | low (the fault reproduced) | pass |
| B.6 | control, part 2 `SFX 3 13` | low (the fault reproduced) | pass |

Leg B confirms the fixture detects the fault on the old interpreter; leg A
confirms the fix for both the COMPLETE and the STREAMING cache, in both
switch directions, and the loop resume after a cutscene.
