# Sparse part 3 sitting, KS3, 2026-11-30

Build 99d6357 (DEBUG, Release, BenchQuiet). Logs: NXPLAY.TXT (leg A), NXBENCH.TXT (leg N). Predictions: PREDICT.TXT. Header: sitting.txt. Decoded log: playback.md. Refit: fit.txt, fit.json.

## Result

Every sparse play on leg A returned ERR=00, SLIP=00, URUN=0000, TO=00, LN=137. Pictures shown and sections with no picture equal the prediction on every comparable play. 056 was refused with `VID FMT?`. 053 read in four runs (RUNS=04). The cache-flush pair gave SNAP=00 (FLUSH) and SNAP=05 (KEEP). Nine of sixteen compared plays agree on every figure; seven differ (late count or a switch count outside tolerance), listed below.

## Board against prediction (leg A)

Each cell is predicted / board. Pictures = SPA first field; none = SPA third field (predicted = left out + the opening section); late = SPA middle field (predicted = pictures painted past their due point on the encoder timeline, tests\sparse_replay.py on the staged clips; PREDICT.TXT has no late column); direct / copper / next = SW fields; waits = WAIT screen/palette. Tolerances: pictures and none equal; late and each switch count within 10 percent of the prediction or 3, whichever is larger; each wait within 3.

| clip | pictures | none | late | direct | copper | next | waits | verdict |
|---|---|---|---|---|---|---|---|---|
| 046 | 246/246 | 2/2 | 3/3 | 242/242 | 4/4 | 0/0 | 0/0 vs 0/0 | agrees |
| 040 | 145/145 | 20/20 | 101/94 | 49/49 | 96/96 | 0/0 | 1/0 vs 1/0 | agrees |
| 050 | 159/159 | 6/6 | 84/61 | 52/61 | 107/98 | 0/0 | 1/0 vs 1/0 | differs |
| 041 | 155/155 | 10/10 | 99/89 | 48/56 | 106/98 | 1/1 | 2/0 vs 2/0 | differs |
| 052 (same file as 041) | 155/155 | 10/10 | 99/89 | 48/56 | 106/98 | 1/1 | 2/0 vs 2/0 | differs |
| 042 | 144/144 | 5/5 | 36/29 | 86/94 | 58/50 | 0/0 | 0/0 vs 0/0 | differs |
| 043 | 147/147 | 2/2 | 28/25 | 89/93 | 57/53 | 1/1 | 1/0 vs 1/0 | agrees |
| 048 | 213/213 | 1/1 | 0/0 | 212/211 | 1/2 | 0/0 | 0/0 vs 0/0 | agrees |
| 047 | 215/215 | 26/26 | 80/80 | 136/141 | 79/74 | 0/0 | 8/3 vs 7/3 | agrees |
| 044 | 171/171 | 43/43 | 146/138 | 32/37 | 139/134 | 0/0 | 0/0 vs 0/0 | differs |
| 045 | 173/173 | 78/78 | 173/173 | 39/39 | 134/134 | 0/0 | 0/1 vs 0/1 | agrees |
| 054 | 229/229 | 22/22 | 226/198 | 50/42 | 179/187 | 0/0 | 0/0 vs 0/0 | differs |
| 055 | 237/237 | 13/13 | 93/70 | 108/105 | 129/132 | 0/0 | 0/1 vs 0/1 | differs |
| 053 (040 fragmented, RUNS=04) | 145/145 | 20/20 | 101/94 | 49/50 | 96/95 | 0/0 | 1/0 vs 1/0 | agrees |
| 049 FLUSH (pool 4F), SNAP=00 | 121/121 | 5/5 | 36/34 | 82/84 | 39/37 | 0/0 | 0/0 vs 0/0 | agrees |
| 049 KEEP (pool 4C), SNAP=05 | 121/121 | 5/5 | 36/34 | 82/84 | 39/37 | 0/0 | 0/0 vs 0/0 | agrees |

SLIP=00, URUN=0000, TO=00 and LN=137 on every row above.

Other plays:
- 049 LOOP: PASS=04, FRM=01C4, SLIP=00, URUN=0000, TO=00. Nothing else compared (the prediction covers pass 1 only).
- 045 stopped by the stop key: FRM=0059/0059, ERR=00, SPA 61/61/28, SW 15/46/0, WAIT 0/1, SLIP=00, URUN=0000, TO=00. Not compared.
- 056: row 23 `VID FMT?`, no report rows, as expected.
- 129 (raw) and 004 (delta) controls: ERR=00, SPA 0/0/0, SLIP=00, no SW row; 129 RUNS=01, 004 RUNS=00.
- 053 and 040 rows are identical except SW (50/95 against 49/96), FILL (0002 against 0001) and RUNS.
- 051: no capture in the log; the owner copied the rows from the screen by hand (sitting.txt). Pictures 139/139, none 26/26, direct 46/44, copper 93/95, next 0/0, waits 1/0 vs 1/0, SLIP=00, URUN=0000, TO=00, LN=137, PH=0F8: agrees. Late 93 on the board, not compared. PLAY and CHK as copied are not trusted (digit counts differ from the row format).

## Figures outside tolerance (predicted, board, difference, allowed)

- 050 late 84, 61, -23, 8.4
- 050 direct 52, 61, +9, 5.2
- 041 late 99, 89, -10, 9.9
- 041 direct 48, 56, +8, 4.8
- 052 late and direct as 041 (same file)
- 042 late 36, 29, -7, 3.6
- 042 copper 58, 50, -8, 5.8
- 044 direct 32, 37, +5, 3.2
- 054 late 226, 198, -28, 22.6
- 054 direct 50, 42, -8, 5.0
- 055 late 93, 70, -23, 9.3

The board late count is at or below the prediction on every compared play.

## Raster phase (PH)

PH=0F8 (cvc 248) on every stereo play (sound path S); PH=0F9 (cvc 249) on every mono play (sound path D: 041, 052, 043). The model puts the field tick at cvc 248, 8 T in, and the clock start START_LAT_T after it (provisional 700 T, authoring-kit\lib\nxv2switch.py line 10). PH is read in spa_pre at the first section (src\video.asm 13104-13111), a further path after the clock start. With 1824 T a line, PH resolves START_LAT_T plus that path to one line:
- stereo: 0 to 1815 T after the tick; 700 lies inside it.
- mono: 1816 to 3639 T after the tick.

The log does not separate START_LAT_T from the path to the read; no single START_LAT_T value follows from PH alone. Mono starts at least one line later than stereo.

## Refit (leg N, fit.txt)

Sum rows: all 12 equal (S1QU 77D6, S2QU 2A38, S3QU 2955, S4QU 201A, SYQU D00A, SGQU C608 on 90 stereo and 91 mono). Walked rows 0. Control 060 agrees. Exit 0.

| term | refit (model A) | shipped SPARSE_K (authoring-kit\lib\nxv2enc.py 5520-5526) | difference |
|---|---|---|---|
| te | 70.50 T (se 0.94) | 74.83 T | -4.33 T (-5.8%) |
| tb | 16.6650 T (se 0.0739) | 16.539 T | +0.126 T (+0.76%) |
| tf | 28218 T (se 4763) | 30052 T | -1834 T (-6.1%) |
| armed stereo | 1.06182 | 1.06177 | +0.005% |
| armed mono | 1.00767 | 1.00747 | +0.020% |

Model A max residual 0.361 percent (limit 1.0). Model B: te 71.12, tb 16.6890, tf 20284. Listing: 74 T common, 95 carry, entry-weighted 76.62 T. Measured entry cost 70.50 T against the modelled 74.83 T. The fit tool's tolerances (residual 1.0 percent, control) pass; no tolerance is stated for the difference from the shipped constants.

## Owner's notes

Leg A: A.20 "not heard, not seen". A.21 "missed the second the run": the two-chunk rewrite was written to the card but not replayed; the four-chunk copy read RUNS=04. A.6 rows copied by hand (sitting.txt).

Leg B (verbatim):

```
B.3 no tear
B.5 no tear
B.6 no tear
B.7 no tear, clean - although the colours in each palette are very similar so it's hard to tell
B.8 no tear, smooth
B.9 clean loop

B.12 040 - there is a tear in 57
B.13 no tear
B.14 058
B.16 059
B.17 no tear

Logs are coped to their folders
```

B.3 is 043, B.5 044, B.6 047, B.7 055, B.8 054, B.9 049 LOOP, B.13 045, B.17 129. In B.12, 57 is clip 057, the uncompressed twin of 040, at 18.89 fps: the tear was seen on the uncompressed route. No tear was reported on any sparse clip on the Release leg.

Leg N: none written.

## Route pairs (leg B)

| pair | sparse, predicted average | uncompressed, best fit | owner preferred |
|---|---|---|---|
| B.11 / B.12 | 040, 22.10 fps | 057, 18.89 fps stereo | 040 (tear seen in 057) |
| B.13 / B.14 | 045, 17.30 fps | 058, 18.89 fps stereo | 058 |
| B.15 / B.16 | 054, 22.90 fps | 059, 18.89 fps stereo | 059 (B.8 called 054's zoom smooth) |

Slow-zoom clip 054: predicted 22.90 fps average; board 229 pictures in 251 sections (as predicted), 198 painted past their due point against 226 predicted.
