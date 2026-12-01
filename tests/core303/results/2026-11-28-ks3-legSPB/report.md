# Sparse playback sitting, KS3, 2026-11-28

Build a302052. Log: NXPLAY.TXT. Predictions: PREDICT.TXT. Header: sitting.txt.

## Result

Every clip opened, played to its end and returned with ERR=00. Pictures shown and sections with no picture equal the prediction on every clip. Mono sound through the DMA (041, 043), the loop restart (049, five passes) and the fragmented read (053, RUNS=04 and RUNS=02) all work on the board.

## Board against prediction

SPA row = pictures switched / pictures late / sections with no picture. Predicted late = unforced pictures not on time plus the forced full pictures (two a scene, each longer than a period at full size). Predicted no-picture = left out + the opening section.

| clip | what | pictures board / pred | none board / pred | late board / pred | SLIP | URUN |
|---|---|---|---|---|---|---|
| 046 | church, stereo | 247 / 247 | 1 / 1 | 2 / 2 | 0 | 0 |
| 040 | UU 151 stereo | 158 / 158 | 7 / 7 | 109 / 106 | 3 | 3 |
| 051 | UU 151 hold previous | 154 / 154 | 11 / 11 | 111 / 111 | 2 | 2 |
| 041 | UU 151 mono | 163 / 163 | 2 / 2 | 84 / 70 | 2 | 2 |
| 042 | UU 152 stereo | 147 / 147 | 2 / 2 | 26 / 27 | 2 | 2 |
| 043 | UU 152 mono | 148 / 148 | 1 / 1 | 20 / 15 | 0 | 0 |
| 050 | UU 151 dither 0 | 164 / 164 | 1 / 1 | 44 / 37 | 0 | 0 |
| 048 | RC 027 letterbox | 213 / 213 | 1 / 1 | 0 / 0 (15 small forced) | 0 | 0 |
| 047 | plane strobe | 225 / 225 | 16 / 16 | 73 / 73 | 0 | 0 |
| 044 | RC 027 full | 186 / 186 | 28 / 28 | 147 / 143 | 0 | 0 |
| 045 | car chase | 189 / 189 | 62 / 62 | 189 / 189 | 0 | 0 |
| 049 | police car, LOOP, 5 passes | 521 | 9 | 134 | 0 | 0 |
| 053 | 040 fragmented, 4 runs then 2 | 158 / 158 | 7 / 7 | 109 / 106 | 3 | 3 |

Repeat plays of one clip gave identical rows (051 three times, 050 three times, 053 as 040).

## Where the board disagrees with the model

- Slips. The encoder plans no slip (a picture is left out when it would be later than 0.9 period). The board slipped a whole period 2 or 3 times on the four Urban Upstart clips whose predicted worst lateness is 0.885 to 0.900 (040, 051, 041, 042), each with an under-run count equal to the slips. Clips with the same predicted worst lateness from other footage did not slip (047, 044, 045, 049). So some heavy frames of this footage cost over 0.1 period more than the model says.
- Late counts. Stereo is within 0 to 7 pictures of the prediction. Mono is 5 to 14 pictures over (043, 041): the mono cost model is slightly optimistic.

## Seen and heard

- Hold against the hidden screen (040) and against the previous frame (051): still areas look the same. 051 leaves out 4 more frames.
- Dither 0 (050): no colour steps seen.
- Loop restart (049): gap not heard, hold not seen.
- 043 on the Release build: one slight horizontal tear in the middle of the clip. Not reported for 043 on the DEBUG build or for any other clip. The screen switch is written at once, not at the vertical blank, so a switch that lands mid-display shows one field with the old picture above the line and the new below it. Not confirmed as the cause.

## Sitting 1

Stopped at A.6: 051 ended after its first section three times, ERR=00 (NXPLAY-sitting1.TXT). The stop-key test read the ENTER that launched the clip. a302052 arms the stop key only after the keyboard has read idle at two section checks; 051 then played three times in sitting 2.
