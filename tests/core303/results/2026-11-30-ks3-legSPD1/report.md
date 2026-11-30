# Sparse part 4 sitting, KS3, 2026-11-30 (second sitting)

Build 3f5def0 (DEBUG, Release). The interpreter is byte-identical to legSPC1; only the encoder changed (era sp4). Logs: NXPLAY.TXT (leg A). Predictions: PREDICT.TXT. Header: sitting.txt. Decoded log: playback.md.

## Result

Every sparse and all-full play on leg A returned ERR=00, SLIP=00, URUN=0000, TO=00, LN=137 and RUNS=01. Pictures shown and sections with no picture equal the prediction on all 24 compared plays. 056 was refused with `VID FMT?`. The 049 LOOP capture reads PASS=03; the sheet expected PASS=04. Seven of 24 compared plays agree on every figure. Seventeen differ (late count or a switch count outside tolerance): 9 of 15 sparse plays and 8 of 9 all-full plays. That is 26 figures outside tolerance in all, listed below. The owner noticed no tear on any clip.

## Board against prediction (leg A)

Each cell is predicted / board.
- pictures = SPA first field.
- none = SPA third field. Predicted none for a sparse clip = left_out + 1 (the opening section). For an all-full clip left_out is 0, so predicted none = 1, which is PREDICT's sections less pictures. The board reads 0001 on every all-full play, and FRM = pictures + 1.
- late = SPA middle field, against PREDICT's `late` column.
- direct / copper / next = SW fields.
- waits = WAIT screen/palette.

Tolerances:
- pictures and none: equal.
- late and each switch count: within the larger of 10 percent of the prediction or 3.
- each wait: within 3.

| clip | route | pictures | none | late | direct | copper | next | waits | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 046 | sparse | 246/246 | 2/2 | 3/3 | 242/242 | 4/4 | 0/0 | 0/0 vs 0/0 | agrees |
| 040 | sparse | 146/146 | 19/19 | 107/98 | 57/44 | 89/102 | 0/0 | 1/0 vs 1/0 | differs |
| 050 | sparse | 159/159 | 6/6 | 78/59 | 46/59 | 113/100 | 0/0 | 1/0 vs 1/0 | differs |
| 051 | sparse | 139/139 | 26/26 | 99/91 | 53/41 | 86/98 | 0/0 | 1/0 vs 1/0 | differs |
| 041 | sparse | 156/156 | 9/9 | 98/88 | 53/62 | 102/93 | 1/1 | 2/0 vs 2/0 | differs |
| 052 (same file as 041) | sparse | 156/156 | 9/9 | 98/88 | 53/62 | 102/93 | 1/1 | 2/0 vs 2/0 | differs |
| 042 | sparse | 144/144 | 5/5 | 36/29 | 86/94 | 58/50 | 0/0 | 0/0 vs 0/0 | differs |
| 043 | sparse | 147/147 | 2/2 | 25/23 | 89/94 | 57/52 | 1/1 | 1/0 vs 1/0 | agrees |
| 048 | sparse | 213/213 | 1/1 | 0/0 | 212/211 | 1/2 | 0/0 | 0/0 vs 0/0 | agrees |
| 047 | sparse | 215/215 | 26/26 | 80/80 | 136/141 | 79/74 | 0/0 | 9/3 vs 7/3 | agrees |
| 044 | sparse | 171/171 | 43/43 | 145/138 | 30/37 | 141/134 | 0/0 | 0/0 vs 0/0 | differs |
| 045 | sparse | 173/173 | 78/78 | 173/173 | 40/38 | 133/135 | 0/0 | 0/1 vs 0/1 | agrees |
| 054 | sparse | 232/232 | 19/19 | 228/195 | 50/54 | 182/178 | 0/0 | 0/0 vs 0/0 | differs |
| 055 | sparse | 237/237 | 13/13 | 93/70 | 105/105 | 132/132 | 0/0 | 0/1 vs 0/1 | differs |
| 049 (single play) | sparse | 121/121 | 5/5 | 36/34 | 80/84 | 41/37 | 0/0 | 0/0 vs 0/0 | agrees |
| 057 | all-full | 125/125 | 1/1 | 0/1 | 28/23 | 97/102 | 0/0 | 0/0 vs 0/0 | differs |
| 058 | all-full | 190/190 | 1/1 | 7/26 | 42/34 | 148/156 | 0/0 | 0/1 vs 0/1 | differs |
| 059 | all-full | 189/189 | 1/1 | 0/1 | 42/35 | 147/154 | 0/0 | 0/0 vs 0/0 | differs |
| 061 | all-full | 162/162 | 1/1 | 15/50 | 35/31 | 127/131 | 0/0 | 0/2 vs 0/2 | differs |
| 062 | all-full | 133/133 | 1/1 | 0/1 | 28/24 | 105/109 | 0/0 | 0/0 vs 0/0 | differs |
| 063 | all-full | 167/167 | 1/1 | 0/0 | 125/118 | 42/49 | 0/0 | 0/0 vs 0/0 | differs |
| 064 | all-full | 249/249 | 1/1 | 0/3 | 108/102 | 141/147 | 0/0 | 0/0 vs 0/0 | agrees |
| 065 | all-full | 182/182 | 1/1 | 100/155 | 34/36 | 148/146 | 0/0 | 0/9 vs 0/8 | differs |
| 066 | all-full | 250/250 | 1/1 | 0/0 | 201/194 | 49/56 | 0/0 | 0/0 vs 0/0 | differs |

On every row above: SLIP=00, URUN=0000, TO=00, LN=137, RUNS=01, ERR=00, and FRM equals PREDICT's sections.

### All-full clips: rate, sound form, header letters, PH

The header letters are s (sound path: S stereo, D mono from the zxnDMA) and v (reader: I inline, T column train).

| clip | header rate (PREDICT fps) | sound | header letters | PH |
|---|---|---|---|---|
| 057 | 18.92 | stereo | S I | 0F8 |
| 058 | 18.92 | stereo | S I | 0F8 |
| 059 | 18.92 | stereo | S I | 0F8 |
| 061 | 18.92 | stereo | S I | 0F8 |
| 062 | 20.27 | mono | D I | 0F9 |
| 063 | 16.67 | stereo | S I | 0F8 |
| 064 | 25 | stereo | S T | 0F8 |
| 065 | 18.92 | stereo | S I | 0F8 |
| 066 | 25 | stereo | S T | 0F8 |

062 (20.27 fps mono, the tightest case), rows as logged:

```
#PLAY 062 4F 43BF D I
 FRM=0086/0086 ERR=00 OP=00 POS=000000 PASS=01
RING   =0000/0000/00 FILL=0001 SNAP=00
PLAY   =0148 NOM=0149 CHK=002670EF
LATE   =0085 MAXL=000F URUN=0000 RUNS=01
SPA    =0085/0001/0001 SLIP=00
SW     =0018/006D/0000 WAIT=00/00 TO=00 LN=137 PH=0F9
```

### Sparse clips beside legSPC1 (board less prediction)

The sparse clips were re-encoded at sp4, so the files differ from SPC1's. For example, 040 has 146 pictures here against 145 in SPC1. SPC1's 051 figures are from the owner's hand copy; its late was not compared.

| clip | late SPC1 | late SPD1 | direct SPC1 | direct SPD1 | copper SPC1 | copper SPD1 |
|---|---|---|---|---|---|---|
| 046 | 0 | 0 | 0 | 0 | 0 | 0 |
| 040 | -7 | -9 | 0 | -13 | 0 | +13 |
| 050 | -23 | -19 | +9 | +13 | -9 | -13 |
| 051 | - | -8 | -2 | -12 | +2 | +12 |
| 041 / 052 | -10 | -10 | +8 | +9 | -8 | -9 |
| 042 | -7 | -7 | +8 | +8 | -8 | -8 |
| 043 | -3 | -2 | +4 | +5 | -4 | -5 |
| 048 | 0 | 0 | -1 | -1 | +1 | +1 |
| 047 | 0 | 0 | +5 | +5 | -5 | -5 |
| 044 | -8 | -7 | +5 | +7 | -5 | -7 |
| 045 | 0 | 0 | 0 | -2 | 0 | +2 |
| 054 | -28 | -33 | -8 | +4 | +8 | -4 |
| 055 | -23 | -23 | -3 | 0 | +3 | 0 |
| 049 | -2 | -2 | +2 | +4 | -2 | -4 |

Other plays:
- 049 LOOP: PASS=03, SLIP=00, URUN=0000, TO=00. The sheet expected PASS=04; no note was written at A.28. Nothing else compared (the prediction covers pass 1 only).
- 056: row 23 `VID FMT?`, no report rows, as expected.
- Controls 129, 100 and 004: ERR=00, SPA 0/0/0, SLIP=00, no SW row. 129 RUNS=01 (reader T); 100 RUNS=01 (reader I, FILL=0000); 004 RUNS=00.

## Figures outside tolerance (predicted, board, difference, allowed)

Sparse:
- 040 direct 57, 44, -13, 5.7
- 040 copper 89, 102, +13, 8.9
- 050 late 78, 59, -19, 7.8
- 050 direct 46, 59, +13, 4.6
- 050 copper 113, 100, -13, 11.3
- 051 direct 53, 41, -12, 5.3
- 051 copper 86, 98, +12, 8.6
- 041 late 98, 88, -10, 9.8
- 041 direct 53, 62, +9, 5.3
- 052 late and direct as 041 (same file)
- 042 late 36, 29, -7, 3.6
- 042 copper 58, 50, -8, 5.8
- 044 direct 30, 37, +7, 3
- 054 late 228, 195, -33, 22.8
- 055 late 93, 70, -23, 9.3

All-full:
- 057 direct 28, 23, -5, 3
- 058 late 7, 26, +19, 3
- 058 direct 42, 34, -8, 4.2
- 059 direct 42, 35, -7, 4.2
- 061 late 15, 50, +35, 3
- 061 direct 35, 31, -4, 3.5
- 062 direct 28, 24, -4, 3
- 063 copper 42, 49, +7, 4.2
- 065 late 100, 155, +55, 10
- 066 copper 49, 56, +7, 4.9

That is 26 figures: 16 on sparse plays (052 counted twice) and 10 on all-full plays.
- Late: on sparse plays the board count is at or below the prediction on every play. On all-full plays the board count is at or above the prediction on every play.
- 064's late (0 predicted, 3 on the board) sits at the limit and is counted within.
- Every wait is within 3.

## Raster phase (PH)

- Mono plays (sound path D: 041, 052, 043, 062): PH=0F9 on all 4.
- Stereo plays (sound path S): PH=0F8 on 18 of 21 plays and PH=0F9 on 3: 046, 049 (single play) and 049 LOOP. In legSPC1, 046 and 049 read 0F8.

With 1824 T a line, 0F8 resolves the clock start plus the path to the PH read to 0-1815 T after the field tick, and 0F9 to 1816-3639 T (as in legSPC1).

## Owner's notes

Leg A: none written.

Leg B (verbatim):

```
B.4 40, slight more judder on 57,no tear
B.5 58, no tear
B.8 same, no tear
B.10 same, no tear
B.12 same, maybe 129, no tear
B.14 same, no tear
B.15 no tear, even
B.16 no tear, clean, slightly uneven

log in folder
```

Asked afterwards about B.11 (129) and B.13 (100), verbatim: "no tear noticed on any clip". And then: "It's hard to tell on Sintel because the cuts are so fast they can hide tears". The Sintel clips on leg B are 129, 064, 100, 066 and 004, so "no tear" on those is weak evidence either way. The all-full clips on other footage are 057, 058, 059, 061, 063 and 065.

Mapping from the sheet:
- B.4: the 040 / 057 pair. 040 preferred; no tear on 057.
- B.5: written against B.5 (045), but it answers the 045 / 058 pair, whose answer step is B.6 (an inference). 058 preferred; no tear on 058.
- B.8: the 054 / 059 pair. Same; no tear on 059.
- B.10: the 044 / 061 pair. Same; no tear on 061.
- B.12: the 129 / 064 pair. "same, maybe 129"; no tear on 064.
- B.14: 066 against 100. "same", read as `same place` (an inference); no tear on 066. Asked afterwards about the surround of 066, verbatim: "No blue surround noticed."
- B.15: 063. No tear; even.
- B.16: 065. No tear; clean; slightly uneven.

## Route pairs (leg B)

| pair | compressed, predicted average / on-time share | uncompressed rate | shipped default | owner's verdict |
|---|---|---|---|---|
| 040 / 057 | 22.26 fps / 0.273 | 18.92 stereo | compressed | 040 ("slight more judder on 57"), no tear on 057 |
| 045 / 058 | 17.30 fps / 0.000 | 18.92 stereo | fallback | 058 (written at B.5), no tear on 058 |
| 054 / 059 | 23.20 fps / 0.017 | 18.92 stereo | fallback | same, no tear on 059 |
| 044 / 061 | 20.07 fps / 0.176 | 18.92 stereo | compressed | same, no tear on 061 |
| 129 / 064 | raw control / - | 25 stereo | - | "same, maybe 129", no tear on 064 or 129 |
| 100 / 066 | raw control / - | 25 stereo | - | "same", no tear on 066 or 100 |
