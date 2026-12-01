# Sparse video, part 1 - KS3 bench sitting SPA1 and the evidence for a decision (2026-11-27)

## The answer first

- The board agreed with the PC everywhere it could be checked: all 24 picture checksums came back as the PC predicted, and the control run repeated the 25 November sitting to within one raster line.
- The faster decoder (KQ) costs 92.8 T for each entry in a frame's list and 16.54 T for each byte read from the card. It is faster than KR on every real frame, by 6 to 12 percent (18 percent on the synthetic entry-heavy frame).
- Priced with those figures, the first 10 seconds of 46 clips play full screen in stereo at the default dither at a median of 24.8 frames a second. 33 of the 46 average 24 or better, 45 average 20 or better, and 16 have nine frames in ten or more on time. In mono at dither 0, 43 of 46 average 24 or better and 29 have nine in ten on time.
- Plain uncompressed video at the same size manages 19.3 frames a second in stereo and 20.6 in mono, on every clip.
- Urban Upstart 151 averages 23.8 frames a second in stereo at the default dither (29 percent of frames on time), 24.7 in mono, and 25.0 at dither 0 in either form. Clip 152 averages 24.8 in stereo at the default dither.
- Solid-colour fills and screen copies would save nothing measurable (0.0 percent of time on all three clips studied).
- These are predictions from bench timings, not playback. Nothing has been played yet.

## 1. What was run, and whether the board agreed with the PC

Staged from commit edec615 (BenchQuiet build). The log has three captures, in order: bench session RS1 on the stereo bench clip (090), the same on the mono bench clip (091), then the older control session RT1 on clip 060. No exceptions were reported. Details are in sitting.txt.

Each bench clip carries six frames, each decoded by both decoders:

| Slot | Frame | What it is |
|---|---|---|
| 1 | Urban Upstart 151, "typical" | the median frame of the clip by entry count |
| 2 | Urban Upstart 151, "worst" | the frame with the most entries |
| 3 | Rollercoaster 027, "worst" | the frame with the most entries |
| 4 | Sintel, "typical" | the median frame by entry count |
| tiny | synthetic | 4000 changes of 4 bytes each: entry-heavy |
| big | synthetic | 320 changes of 200 bytes each: byte-heavy |

"Typical" and "worst" were picked by number of entries, not by time. The 151 "typical" frame is the slowest real frame, because it has the most bytes to read.

| Check | Result |
|---|---|
| Picture checksums: after each frame the board sums the picture; the PC rebuilt the same frames and summed them (12 per clip, 24 in all) | all 24 equal |
| Rows marked as disturbed by a file-position jump (would void a timing) | none |
| The same unarmed timing row on the stereo and mono clips (these do not depend on sound) | identical to the raster line on 11 of 12 rows; the 12th differs by 0.011 percent |
| Control run (RT1 on clip 060, 12 rows) against the same capture of 25 November | all 12 agree, below |

Control run. "Earlier spread" is the range of the row over the four RT1 captures of 25 November.

| Row | What it is | Against 25 November | Earlier spread | Verdict |
|---|---|---|---|---|
| IDEN | clip identity | equal | - | agrees |
| TCHK | turbo read-back and two spins | read-back equal ($37), turbo spin equal, normal spin +0.055 percent (one count) | one count | agrees |
| SPN0 | timed spin | equal | 0.007 percent | agrees |
| TSPN | timed spin in turbo | equal | 0.000 percent | agrees |
| TCTC | spin under the sound timer | equal | 1.31 percent (mono clips read differently; the two stereo captures agree exactly) | agrees |
| TCN1 | count | equal | - | agrees |
| NSEC | sector read | equal | 0.000 percent | agrees |
| NSM0, TSTR, TSLO, TSUM | checksums of card data | all equal | - | agree |
| TSEC | sector read in turbo | -0.042 percent (one raster line) | 0.042 percent | agrees |

The board, card and clock behaved as on 25 November.

## 2. Measured costs

Each timed row is divided by its repetitions and the 196 T of bench harness (not run by the real player) removed. Three numbers are then fitted per decoder over the six frames: a cost per list entry (te), a cost per card byte (tb, which includes opening each 512-byte sector) and a fixed cost per frame (tf). Frame geometry comes from rebuilding the bench frames on the PC; the checksums prove the rebuild matches what the board decoded.

| | KR (rel lists) | KQ (relq lists) |
|---|---|---|
| Cost per entry, fitted | 134.3 T (plus or minus 1.0) | 92.8 T (plus or minus 1.2) |
| Cost per entry from the code listing, weighted by how often the rare path runs here | 135.7 T (133 common, 154 rare) | 94.6 T (92 common, 113 rare) |
| Cost per card byte, fitted, in the bench | 16.58 T | 16.54 T |
| ... sector opening share, per sector, bench | 296 T | 276 T |
| ... per sector with the player's faster open (104 T less) | 192 T | 172 T |
| Fixed cost per frame | 28,300 T (plus or minus 5,300) | 30,100 T (plus or minus 5,900) |
| Largest gap, fit against measurement, six frames | 0.32 percent | 0.40 percent |

- The three-number model fits every frame within 0.40 percent (limit 1), so no refinement was needed. A fit that weights rare-path entries by the listing (model B, fit.txt) fits no better (0.38 percent) and moves te by 0.7 T.
- Measured entry costs sit 1 to 2 T below the listing's weighted figure: listing and board agree.
- A separate per-sector cost cannot be fitted here: sectors are exactly bytes over 512, so a per-sector term would only move tb. The sector figures above are read from tb.
- The fixed cost per frame (about 30,000 T, 2.7 percent of a period) is the least certain figure and the listing does not explain it. Card waits at frame start are a likely source; not proven.

| Slot | KR | KQ | KR slower by |
|---|---|---|---|
| 1, 151 typical | 1,226,626 T | 1,152,302 T | 6.4 percent |
| 2, 151 worst | 1,040,360 T | 936,327 T | 11.1 percent |
| 3, Rollercoaster 027 worst | 979,949 T | 879,107 T | 11.5 percent |
| 4, Sintel typical | 689,458 T | 638,677 T | 8.0 percent |
| tiny | 1,100,179 T | 935,087 T | 17.7 percent |
| big | 1,173,283 T | 1,189,538 T | -1.4 percent (a KQ entry reads at most 127 bytes: 730 entries to KR's 440) |

KQ is the decoder priced below.

| Sound | KQ, slot 2 | KQ, tiny | KQ mean (used) | KR mean | Previous project |
|---|---|---|---|---|---|
| stereo | 1.06182 | 1.06172 | 1.06177 | 1.06178 | 1.06181 |
| mono | 1.00772 | 1.00723 | 1.00747 | 1.00753 | 1.00784 |

(How much longer a frame takes while sound plays.) The sparse decoders slow under sound exactly as the raw reader does.

## 3. What one frame of each bench slot costs against a frame period

A frame period is the time sound takes to play 625 samples: 1,120,000 T stereo, 1,124,775 T mono (the DMA path's measured 1799.64 T a sample). The totals are one sparse picture with KQ: bench time less 104 T a sector (faster open), times the armed ratio, plus per-frame terms and sound reading from the previous project's raw model (section 4).

| Slot | KQ picture, unarmed, fast open | Whole frame, stereo | periods | Whole frame, mono | periods |
|---|---|---|---|---|---|
| 1, 151 typical | 1,140,965 T | 1,244,681 T | 1.11 | 1,171,217 T | 1.04 |
| 2, 151 worst | 928,110 T | 1,013,051 T | 0.90 | 953,121 T | 0.85 |
| 3, Rollercoaster 027 worst | 871,411 T | 951,350 T | 0.85 | 895,025 T | 0.80 |
| 4, Sintel typical | 632,748 T | 691,637 T | 0.62 | 650,486 T | 0.58 |
| tiny | 928,534 T | 1,013,512 T | 0.90 | 953,555 T | 0.85 |
| big | 1,176,122 T | 1,282,938 T | 1.15 | 1,207,239 T | 1.07 |
| full raw picture, no palette | - | 1,449,600 T | 1.29 | 1,364,600 T | 1.21 |

A frame with more than a period's work is shown late; lighter frames after it let the player catch up.

## 4. The corpus

### How it was priced

- **Clips:** 46 in all - the 27 test clips, Urban Upstart 151 and 152, the 14 Adventures in Videoland clips, and Sintel, Big Buck Bunny and Jellyfish.
- **Length and format:** first 10 seconds of each (whole clip where shorter: 151 is 164 frames, the shortest 47), at 320x256, 25 fps.
- **Dither:** 0.5 (default) and 0 (none, for palette and picture). Frames are made as the bench frames were: the encoder's extraction, scene palettes, cut detection and frame-to-frame index hold.
- **Timeline:**
  - Every picture goes to the hidden screen, which holds the picture shown two switches ago.
  - Painting starts at the previous switch.
  - The frame chosen is the one due when the paint lands.
  - The switch is at the later of landing and due.
  - A source frame is left out when lateness reaches a period.
  - The first picture is painted before sound starts.
- **Full pictures:** the first two pictures of the clip and of each scene are full raw pictures (the first with its palette). Any other picture is full if that is cheaper than sparse.
- **A sparse picture** is planned exactly (PC reference planner, relq lists) over the screen it will really be painted on. Its price is the sum of:
  - the fitted KQ picture time with the fast open, plus 401 T for the per-frame routine (raw model), both times the measured armed ratio;
  - the raw model's per-frame remainder (stereo 1,438 T, mono 580 T) and frame-loop glue (1,139 T);
  - sound reading, charged as a share of elapsed time equal to the raw model's sound term over its period (stereo 27,208 T, 2.43 percent; mono 18,826 T, 1.67 percent).
- **A full picture** is the raw model's frame without its sound term, plus the same share. These raw-model terms were taken unchanged from the encoder; nothing else was carried over.
- **Coverage:** all 46 clips, both dither levels, stereo and mono, every frame, exact planner; about 20 minutes on the PC.
- **Gap setting** (how many unchanged bytes are read through rather than starting a new entry): each picture took the cheapest of gaps 4, 6, 8, 10, 12, 16. Gap 8 won 62 percent of pictures, gap 10 most of the rest. A fixed gap 8 gives the same average rate as the per-picture choice to two decimals in all four settings (corpus.txt). Gap 8 wins.

### The spread over the corpus

"Average" is shown frames a second over the clip. "On time" is the share of shown pictures switched at their due time; forced full pictures at the start and at cuts count, and are usually late.

| Setting | clips | average >= 24 | >= 22 | >= 20 | on time >= 90% | on time >= 50% | median average | slowest |
|---|---|---|---|---|---|---|---|---|
| sparse stereo, dither 0.5 | 46 | 33 | 42 | 45 | 16 | 39 | 24.8 | 19.6 (fringe car chase) |
| sparse mono, dither 0.5 | 46 | 40 | 44 | 46 | 19 | 39 | 25.0 | 20.9 (fringe car chase) |
| sparse stereo, dither 0 | 46 | 40 | 44 | 46 | 23 | 41 | 25.0 | 20.6 (fringe car chase) |
| sparse mono, dither 0 | 46 | 43 | 46 | 46 | 29 | 41 | 25.0 | 22.0 (fringe car chase) |
| uncompressed stereo | 46 | 0 | 0 | 0 | 0 | 0 | 19.3 | 19.3 (every clip) |
| uncompressed mono | 46 | 0 | 0 | 46 | 0 | 0 | 20.6 | 20.6 (every clip) |

### The ten weakest clips (by stereo average at the default dither)

| Clip | stereo, dither 0.5 | mono, dither 0.5 | stereo, dither 0 | mono, dither 0 |
|---|---|---|---|---|
| fringe car chase | 19.6 fps, 0% on time | 20.9, 0% | 20.6, 0% | 22.0, 2% |
| Caprica bomb | 20.4, 1% | 21.8, 3% | 21.4, 0% | 22.9, 1% |
| Rollercoaster 025 | 21.1, 3% | 22.5, 2% | 23.1, 30% | 24.2, 37% |
| fringe snow | 21.9, 0% | 23.5, 0% | 22.7, 0% | 24.3, 7% |
| Rollercoaster 027 | 22.1, 17% | 23.1, 29% | 22.9, 23% | 23.7, 38% |
| From diner | 22.9, 60% | 23.6, 57% | 23.5, 58% | 24.0, 64% |
| From car 2 | 23.5, 50% | 24.4, 49% | 25.0, 78% | 25.0, 98% |
| Law Order Titles | 23.7, 67% | 24.2, 67% | 24.1, 66% | 24.5, 68% |
| Rollercoaster 020 | 23.7, 69% | 24.2, 69% | 24.9, 76% | 25.0, 94% |
| Urban Upstart 151 | 23.8, 29% | 24.7, 42% | 25.0, 65% | 25.0, 99% |

What the figures show:

- **Quiet footage** (one scene, little movement: church, boat, Jellyfish, Big Buck Bunny, several Rollercoaster clips) plays at 25 with every frame on time apart from the opening full picture, in every setting.
- **Busy whole-screen movement** (fringe car chase, fringe snow, Caprica bomb) leaves most frames late and drops 3 to 5 frames a second whatever the setting.
- **Many scene cuts** (fringe plane strobe, 26 scenes in 10 s; Rollercoaster 024, 14) cost two full pictures each, about 1.3 periods apiece. The on-time share falls to about two thirds.
- **Dither 0** helps busy-but-detailed clips most (151: 29 to 65 percent on time; From car 2: 50 to 78) and the busy whole-screen clips little.
- **Mono** gains 0.3 to 1.6 frames a second on the weak clips. Sound adds about 6 percent to picture time in stereo and under 1 percent in mono.
- **Against uncompressed:** every clip in every sparse setting averages above uncompressed stereo (19.3). The closest is fringe car chase in stereo at dither 0.5 (19.6).

Per-clip tables for both dither levels are in corpus.txt.

## 5. Solid-colour fills and screen copies

The host study was re-run with the measured KQ entry cost including its two list bytes: 92.8 T + 2 x 16.34 T = 125.5 T, in place of the 128 T guess. It covered 10 seconds of each clip at the default dither, and compares each frame with the one before it.

| Clip | Bytes read, share of screen | Fills: bytes fillable; time saved mean, busiest tenth | Copies (one offset a frame, within 6 pixels): bytes; time saved mean, busiest tenth |
|---|---|---|---|
| Urban Upstart 151 | 0.37 | 0.1 percent; 0.0, 0.0 percent | 0.0 percent; 0.0, 0.0 percent |
| Urban Upstart 152 | 0.26 | 0.0 percent; 0.0, 0.0 percent | 0.0 percent; 0.0, 0.0 percent |
| Big Buck Bunny | 0.23 | 0.0 percent; 0.0, 0.0 percent | 0.0 percent; 0.0, 0.0 percent |

The measured entry cost changes nothing: neither feature would earn its place on these clips.

## 6. Limits of these figures

- **No playback has been seen.** Everything is a prediction from single-frame bench timings run through a PC timeline. Sound under-run, the pump, the ring and lateness carried across sections have not run on the board.
- **First 10 seconds only** (shorter clips whole). Later stretches may be heavier or lighter.
- **One board (KS3), one card.** Another card may read slower.
- **Terms carried over from the previous project:** per-frame remainder, frame-loop glue, the 401 T frame routine, sound reading cost and the full raw picture cost.
  - Sound reading is charged by elapsed time; the real format pads each section's sound to whole sectors, a little more on short sections.
  - The part 2 section header is not priced.
- **Fit range:** the bench frames had 730 to 4000 entries and 63 to 129 sectors.
  - About 7 percent of sampled corpus pictures have more than 129 sectors. The byte term is near the wire rate and well measured, but this is an extrapolation.
  - The fixed per-frame cost (30,000 T, plus or minus 5,900) is the least certain term; 6,000 T is about half a percent of a period.
- **Armed frames:** only two were timed per sound form. They agree with each other and with the previous project to 0.05 percent.
- **Mono** uses the DMA sound path and its measured sample period (0.43 percent slower than nominal), as the previous project's mono form does.
- **Quantiser:** the frames come from the PC's quantiser with the frame-to-frame index hold, as the bench frames did. A different part 2 quantiser changes entry counts.
- **On-time share** includes forced full pictures. The spec reports those separately, so an encoder report would read a little higher on cut-heavy clips.
- **No safety margin** is in these figures.

## 7. Options

Stated neutrally, each with what it would cost. The decision is the owner's.

1. **Proceed to part 2 as designed** (stereo or mono by the encoder's 90 percent rule, default dither 0.5).
   - Cost: player, encoder back end, reference decoder, kit work, and the two further sittings the spec plans.
   - Outcome on this corpus: 33 of 46 clips average 24 or better in stereo, 40 in mono.
   - Urban Upstart 151 and 152: 23.8 and 24.8 in stereo, 24.7 and 25.0 in mono. Clip 151 in stereo falls just short of the spec's 24 fps goal.
2. **Proceed with mono, dither 0, or both as this route's default.**
   - Cost: the same part 2 work, plus a preset change and a manual note.
   - Outcome: mono at dither 0.5, 40 of 46 at 24 or better; stereo at dither 0, 40 of 46; mono at dither 0, 43 of 46, with 29 having nine frames in ten on time. Clip 151 reaches 24.7 (mono) or 25.0 (dither 0).
   - Cost to the author: mono sound, or a flatter picture without dither.
3. **Aim at a smaller than full screen picture** (letterboxed full width).
   - Not priced here. It cuts bytes and entries roughly in proportion to height.
   - Uncompressed already plays 320x195 stereo and 320x208 mono at 25 fps, so a sparse picture would have to be taller than those to add anything.
   - Cost: the same part 2 work and a re-pricing at the chosen height.
4. **Stop.** No further cost. Full screen stays at 19 to 20 fps uncompressed, or the banding delta route.

## Files

- NXBENCH.TXT: the log.
- sitting.txt: the sitting record.
- fit.txt: `python tests\sparse_fit.py NXBENCH.TXT --geo <geometry> --frame <the four specs> --control <25 November NXBENCH.TXT> --json fit.json` (exit 0).
- fit.json: the fit, armed ratios and rebuilt geometry.
- corpus.txt: `python tests\sparse_price.py --fit fit.json <46 clips>` then `--summary`; per-clip tables and the gap table.
