# ===================================================================
# LEG FOLDERS
# ===================================================================
# Every staging switch writes into exactly ONE self-contained subfolder
# of sd\ (never the sd\ root), chosen by the switches given: the folder
# is emptied once at the start of a run then filled, so one leg's files
# can never land on another leg's leftovers. A NextDAAD game opens
# GAME.DDB and all its assets by RELATIVE name, so the leg folder IS its
# asset directory - copy that one folder to the card and launch the
# .nex inside it.
#
#   switch(es)          folder        active GAME.DDB
#   ------------------  ------------  --------------------------------
#   (none) / -Aud       sd\TEMPLATE\  tests\test.dsf (the template)
#   -Vid / -VidLong      sd\VID\       template (the VID*/PICK verbs)
#   -VidRawBench         sd\VIDRAW\    template (PICK/GO/LOOP, NXBW/NXBM/NXBP/NXBD, MCTC/MDMA)
#   -VidRaw              sd\VIDRAW2\   template (PICK/GO/LOOP, MCTC/MDMA)
#   -VidSparse           sd\VIDSP\     template (PICK/GO/LOOP)
#   -VidShape            sd\VIDSHP\    template (PICK/GO/LOOP, SHOW)
#   -NxBench             sd\NXBENCH\   template (the NXB* verbs)
#   -Suite               sd\SUITE\     tests\condacts.dsf
#   -Err4                sd\ERR4\      tests\doallnest.dsf
#   -GMode               sd\GMODE\     tests\gmodegate.dsf
#   -V3                  sd\V3\        tests\v3probe.dsf
#   -Rab                 sd\RAB\       Rabenstein
#   -UU                  sd\UU\        Urban Upstart
#   -Part                sd\PART\      NDPARTA + PART2\ shadow
#   -AudLad              sd\AUDLAD\    tests\audlad.dsf
#   -SfxDi               sd\SFXDI\     tests\sfxdi.dsf
#   -SfxLong             sd\SFXLONG\   tests\sfxlong.dsf
#   -Sfx2                sd\SFX2\      tests\sfx2.dsf
#   -SfxSt               sd\SFXST\     tests\sfxst.dsf
#   -SfxPart             sd\SFXPART\   tests\sfxparta.dsf + sfxpartb.dsf (GAME2.DDB, PART2\ samples)
#   -AysReg              sd\AYSREG\    tests\aysreg.dsf
#   -L2Holes             sd\L2HOLES\   tests\l2holes.dsf
#   -L2Pos               sd\L2POS\     tests\l2pos.dsf    (-L2PosWide: the 320x256 set)
#   -TmOver              sd\TMOVER\    tests\tmover.dsf
#   -TileSlack           sd\TILESLK\   tests\tileslack.dsf
#   -Uto                 sd\UTO\       tools\TEST.DSF     (V2)
#   -UtoV3               sd\UTOV3\     tools\TEST.DSF     (V3)
#   -FontSw              sd\FONTSW\    tests\fontsw.dsf
#   -Txt40               sd\TXT40\     tests\txt40.dsf
#   -Accent              sd\ACCENT\    tests\accents.dsf  (-Accent boots the -auto-tokens compile)
#   -Palette             sd\PALETTE\   tests\palette.dsf
#   -Sprites             sd\SPRITES\   tests\sprites.dsf
#   -SprAud              sd\SPRAUD\    tests\spraud.dsf   (four sets under music + samples)
#   -Cycle               sd\CYCLE\     tests\cycle.dsf    (GFX 9-12; palette card as 001.NX2)
#   -Cursor              sd\CURSOR\    tests\cursor.dsf   (GFX 22-26; palette card as 001.NX2)
#   -KbLog               sd\KBLOG\     tests\kblog.dsf    (typeahead lab, tests\typeahead_run.py)
#   -BigDdb              sd\BIGDDB\    tests\bigddb.dsf   (past 31744)
#   -BigDdbTok           sd\BIGDDBT\   tests\bigddb-autotok.dsf  (past 31744, -auto-tokens)
#   -Xbn                 sd\XBN\       tests\extern.dsf
#   -Intro               sd\INTRO\     tests\condacts.dsf + a scripted show (SHOW.NEX launches it)
#   -Text2               sd\TEXT2\     tests\text2\OBJVERIF2.DSF -nxtext (text format 2, header 0x82)
#   -Text2Ctl            sd\TEXT2C\    tests\text2\OBJVERIF2.DSF -auto-tokens (format 1 control)
#   -Text2Wide           sd\TEXT2W\    tests\text2\OBJVERIF3.DSF -nxtext (383-token alphabet, symbols >= 256)
#   -Text2Bad            sd\TEXT2BAD\  patched format 2 copies, one card per sd\TEXT2BAD\<name>\
#   -Text2WideCtl        sd\TEXT2WC\   tests\text2\OBJVERIF3.DSF -auto-tokens (format 1 control for TEXT2W)
#   -Text2Nest           sd\TEXT2N\    tests\text2\NEST4.DSF -nxtext + its 0.XMB (reader nesting)
#   -Text2NestCtl        sd\TEXT2NC\   tests\text2\NEST4.DSF -auto-tokens + its 0.XMB (format 1 control)
#   -Text2Xmb            sd\TEXT2X\    NEST4 -nxtext DDB with the -auto-tokens 0.XMB (expect E5 at READ)
#   -Text2XmbPart        sd\TEXT2X2\   NDPARTA (format 1) + root 0.XMB, GAME2.DDB = NEST4 -nxtext, no
#                                      PART2\ (part 2's READ falls back to the root 0.XMB: expect E5)
#   -Text2XmbFp          sd\TEXT2X3\   NEST4 -nxtext DDB + its 0.XMB, "X2" kept, fingerprint XORed (expect E5 at READ)
#   -Text2Region         sd\TEXT2REG\  REGION.DSF -nxtext (tests\text2\gen_region.py), file over 64K
#   -Text2RegionCtl      sd\TEXT2REGC\ REGIONC.DSF -auto-tokens (REGION with messages 30+ trimmed, format 1 control)
#   -Text2RegionPart     sd\TEXT2REGP\ REGPART1.DSF -nxtext + its 0.XMB + 001.NXI (part 1), GAME2.DDB = REGION -nxtext
#   -Text2RegionBad      sd\TEXT2REGBAD\ patched copies, one card per sd\TEXT2REGBAD\<name>\: REGION -nxtext with
#                                      word 32 = 59 (A59), region over 65535 (REGOVER), word 8 = 2 (BLK2);
#                                      REGIONC padded past 65536 (F1BIG), to exactly 65536 (F1EQ,
#                                      loads) and to 65537 (F1P1, E2)
#   (the -Text2* legs need an NDRC with -nxtext, 0.4.0 or later:
#    set NEXTDAAD_NDRC=D:\NDRC\ndrc.exe - the kit's ndrc lacks it)
#   (sd\L2DMA\ is an owner-hand-built folder in the same shape and is
#    never touched by this script)
#
# If more than one leg switch is given the LAST one in the table above
# wins (matches the DDB copy order below), so the folder and the active
# DDB can never disagree. Modifier switches (-Aud, -Title, -Font,
# -Gfx256, -GfxZx0) have no folder of their own; they stage into
# whichever leg folder the run resolved to.
# -Vid and -VidLong share sd\VID\ - GIVE THEM TOGETHER
# (`-Vid -VidLong`) for the full 001-014+099 card; encodes are cached in
# tests\out\ so the second switch costs file copies, not encodes.
# build\nextdaad.nex is copied into the leg folder as NEXTDAAD.NEX
# (skipped with a warning if not yet built) so the folder is genuinely
# self-contained; the run prints both folder and .nex at the end.
# The sd\ ROOT is not read or cleaned by this script - files left there
# by earlier runs are inert; clear them by hand.
#
# CSPECT-LOCK HAZARD (stated once here - staging blocks below mark it
# "CSpect-lock: see header."): every switch that copies files into a
# leg folder throws "CSpect is running - close it before staging"
# rather than warn, because a locked sd\ file under CSpect produces a
# silently partial fixture instead of a clean failure. Only a CSpect
# whose -mmc= mounts sd\ (or a folder under it) counts; see Test-SdCSpect.
#
# CHANGE-AWARE: every always-on step and the leg staging reruns only when
# its input set (see "change-aware steps" below) changed since its last
# pass, stamped in tests\out\stamps\ by tests\stamps.py. Sources count by
# mtime; another step's outputs (build\ files, compiled fixtures) by
# content, so a rerun that writes the same bytes restages nothing. A
# skipped step prints "<step>: unchanged since <time>"; a leg is skipped
# only while its sd\<LEG>\ folder still holds the bytes it staged. -Full
# ignores the stamps and reruns everything; -Plan prints each step's
# stamp state and runs nothing. The last line names the staged folder:
# "staged leg: sd\<LEG>".
# ===================================================================
#
# Compiles tests\test.dsf (template), tests\condacts.dsf (suite),
# tests\doallnest.dsf (DOALL depth/error demo), tests\gmodegate.dsf
# (GMODE graphics-gate fixture) and tests\debugflag.dsf (ndrc's -D
# debug marker, compiled twice with/without -d and asserted in bytes)
# with ndrc, and generates corrupt/oversize variants from the template.
# -Suite makes the suite DDB active GAME.DDB; -Err4 makes doallnest
# active (deliberate error 4: DOALL in a sub-process called from inside
# a live DOALL); -GMode
# makes gmodegate active and stages the single Layer 2 picture it needs
# (see its own block below); -V3 makes v3probe active (V3 condacts;
# most fixtures compile -v3 now) together with the 0.XMB its XMES probe
# reads (see its own block below).
# -Rab compiles the modernised next-only
# tools\Rabenstein-master\nextdaad\rabenstein.dsf (the real commercial-
# quality DAAD game), makes that DDB active, and stages the Layer 2 art
# (default N.NX2 -> NNN.NX2); -UU compiles the owner-authored
# tools\urban-upstart\URBAN-UPSTART.DSF (untracked vendor dir - never
# edit it here), makes that DDB active, and stages whatever N.NXI/N.NX2
# art exists there as-is to NNN.NXI. In practice that is NOTHING: the
# vendor dir holds 10 PNGs and no converted art, so -UU stages 0 files
# and the leg runs TEXT-ONLY. This script has no image-conversion step
# by design - Rabenstein's art ships pre-converted - so giving -UU
# pictures means running gfx2next on the PNGs somewhere outside the
# read-only vendor dir and pointing $uuSrc's art scan at it (owner's
# call, not done).
# All destinations are inside the run's leg folder - see the LEG
# FOLDERS block at the top.
# The DDB switches are mutually exclusive - if more than one is given,
# whichever copy runs LAST wins, in the physical block order below:
# -Suite, -Err4, -GMode, -V3, -Xbn, -Rab, -UU, -Part, -AudLad, -SfxDi,
# -SfxLong, -Sfx2, -L2Holes, -L2Pos, -TileSlack. $legName is resolved in a
# DIFFERENT order that puts -Xbn last of every switch even though its
# staging block runs right after -V3's: combine -Xbn with any switch
# after it in the list above and $legName can name XBN while the other
# switch's DDB copy actually wins (latent, not exercised by any
# recommended combination). The template is active if no switch given.
# Two-part fixture, independent of the single-DDB switches above except
# that it also writes GAME.DDB (same last-copy-wins rule):
#   -Part    compile and stage both halves of NDPARTA.DSF/NDPARTB.DSF
#            into sd\PART\. NDPARTA -> GAME.DDB (part 1) + 0.XMB;
#            NDPARTB -> GAME2.DDB (part 2) + PART2\0.XMB. The two 0.XMB
#            files hold DIFFERENT content at overlapping offsets by
#            design - NDPARTB's own XMES line only reads back clean if
#            the interpreter's PARTn\ probe wins over the root file; a
#            wrong probe reads part A's bytes at part B's offsets
#            (garbled text, not a crash). Exercises both directions of
#            both part-switch primitives (EXTERN forward/back, LOAD/
#            RAMLOAD cross-part auto-switch) in one PRO 0 pass (owner
#            leg only - run ./build.ps1 -Run after staging; see each
#            DSF's own header for the transcript). One typed SAVE and
#            two typed LOADs share a filename - answer all three prompts
#            the same (e.g. "pt"). CSpect-lock: see header.
# Art-staging modifiers (effective only with -Rab, combinable; -GfxZx0
# also with -L2Pos/-L2PosWide):
#   -Gfx256  stage the 256-wide N.NXI set instead of the N.NX2s
#   -GfxZx0  ZX0-compress each staged file (NNN.NX2.ZX0 / with
#            -Gfx256 NNN.NXI.ZX0) so the interpreter's compressed
#            picture path is exercised. NX3 keeps its 16-byte header
#            raw and compresses only the rest (NNN.NX3.ZX0)
#   (-UU always stages whatever single art shape ships in
#    tools\urban-upstart - no modifiers; that corpus has no parallel
#    NX2/NXI pair to choose between)
# Audio staging (combinable with any DDB switch):
#   -Aud     stage the test audio assets from tools\audio_assets\
#            (GAME.AKY, 001.AKY, GAME.SFB, 001.WAV, 001.AYS, 002.AYS -
#            produced by the export script / aysconv.ps1) into the leg
#            folder (sd\TEMPLATE\ on its own); warns and skips if the
#            source folder is empty
#   -AudLad  make the tests\audlad.dsf DDB active AND stage the AY
#            characterization ladder into sd\AUDLAD\ - L1/L3/L6/L9/L9Q.AKY
#            from tests\audio\ -> 001..005.AKY, the kit's own 9-channel
#            tune (converted here from the tracked authoring-kit\STARTER\AUDIO\
#            1.aks) -> 006.AKY, and GAME.AKY as a byte-identical copy of
#            006.AKY - the STOPM control: boot autoplay and the LADR
#            verb then replay the SAME bytes, on the real material.
#            sd\AUDLAD\ holds nothing else, so it and -Aud are
#            alternatives, not companions - run one or the other.
#   -SfxDi   sampled-SFX DI-exposure EAR fixture, sd\SFXDI\: make
#            tests\sfxdi.dsf active AND stage two steady-tone WAVs
#            (tests\audio\mktone.py, 440 Hz) as 001.WAV (16000 Hz, the
#            only rate this project ships) and 002.WAV (20000 Hz =
#            AUD_RATE_MAX), plus the Layer 2 corruption-detector card
#            (tests\art\mkl2card.py) as 001.NXI (256x128, 256-wide so
#            DISPLAY 0 takes the blitter's row-major path). No .AKY staged - a playing song would put
#            the AKY player's own per-frame DI hold under the readout.
#            Stops and waits for a keypress at each phase boundary so a
#            symptom can be attributed to its phase. Alternative to
#            -Aud/-AudLad, not a companion.
#   -SfxLong SD-streamed sampled-effect wire fixture, sd\SFXLONG\: make
#            tests\sfxlong.dsf active AND stage three generated 16000 Hz
#            mono 8-bit WAVs as 001.WAV (~200000 B, over SFX_WIN_BYTES -
#            forces the STREAMING arm of sfx_stream_open), 002.WAV
#            (~16000 B, under threshold - COMPLETE/free-hybrid arm) and
#            003.WAV (~100000 B, a second streaming number, contrasted
#            against a cached rewind of effect 1). PLAY1/LOOP1,
#            PLAY2/LOOP2, PLAY3/LOOP3 map to SFX 1/2/3 1/2, STOP to SFX
#            0 5; boot autoplay starts LOOP1. Also stages 001.NXI (the
#            same card -SfxDi stages) and, if cached, 001.VID (the
#            smallest -Vid leg encode). SAVE 0 / LOAD 0 are the standard
#            condacts. Compiled condact bytes (SFX 18, PICTURE 84,
#            DISPLAY 28, SAVE 25, LOAD 26) are asserted below every run
#            - DRC can silently rewrite condacts. Proves the STREAMING
#            arm is reachable and byte-correct; the refiller's raw SD
#            SPI cannot be exercised on CSpect, so its own counters
#            (refilled blocks, underruns, fails) are read only on
#            hardware - manual wire procedure is in
#            tests\sfxlong.dsf's own header.
#   -Sfx2    two-channel sampled-effect API fixture, sd\SFX2\: make
#            tests\sfx2.dsf active AND stage three generated 16000 Hz
#            mono 8-bit WAVs (same sine writer as -SfxLong) as 001.WAV
#            (16000 B, 440 Hz, COMPLETE), 002.WAV (12000 B, 880 Hz,
#            COMPLETE) and 003.WAV (40000 B, 220 Hz, over threshold -
#            STREAMING). Verbs cover auto-allocation (SFX n 1/2), pinned
#            channels (SFX n 11/12/13/14), per-channel stops (SFX 0
#            15/16), stop-all (SFX 0 5), the STEAL case (loop + one-shot
#            on auto, then a third effect - the one-shot must lose) and
#            the pin-reject case (both channels pinned, third trigger
#            dropped). Boot autoplay starts both effects looping.
#            Compiled SFX bytes (opcode 18, incl. sub-commands 11-16)
#            asserted below every run - DRC can rewrite condacts.
#            CSpect: effects 1/2 are both COMPLETE so both channels play
#            concurrently and every steal/pin/stop verb is audible plus
#            DEBUG markers ("SFX BUSY?" row 30 col 50 for a dropped
#            trigger); effect 3 streams and dies cleanly on CSpect's SD
#            emulation after SFX_FAIL_LIMIT ticks (expected, does not
#            affect the steal verb's proof). Alternative to
#            -Aud/-AudLad/-SfxDi/-SfxLong.
#   -SfxSt   stereo sample, volume and pan fixture, sd\SFXST\: make
#            tests\sfxst.dsf active AND stage seven generated 8-bit WAVs
#            as 001-007.WAV (mono/stereo, 15625 and 20000 Hz, including
#            an odd-length stereo file that must be refused and two
#            240000-byte stereo loops that stream), two location
#            pictures (001.NXI = tests\art\mkl2card.py's card, 002.NXI =
#            tests\art\mkl2pos.py's 256-wide 001.NXI), plus 001.VID from
#            the -Vid cache when present. Verbs cover pinned play (SFX n
#            11-14), channel volume (SFX v 17/18), channel pan (SFX p
#            19/20), stop-all, video and N/S moves between the two
#            pictures. Compiled SFX bytes asserted every run.
#            Silicon-only verdicts for the soundrive-2 ports.
#   -AysReg  AYS stream register-loss fixture, sd\AYSREG\: make
#            tests\aysreg.dsf active AND stage the two generated streams
#            (tests\audio\mkays.py) as 001.AYS (steady) and 002.AYS
#            (loop-wrap probe), GAME.SFB converted from the kit's
#            STARTER_FX.aks, and the smallest cached -Vid encode as
#            001.VID if one exists. No 001.WAV, so SFX 1 1 is AY
#            effect 1. Headless check: tests\audio\aysreg_check.py.
#   -L2Holes Layer 2 transparency/punch-out fixture, sd\L2HOLES\: make
#            tests\l2holes.dsf active AND stage the punch-out card
#            (tests\art\mkl2holes.py) as 001.NXI (256x192, opaque with
#            index-255 holes punched at known places over an 80x32
#            tilemap position ruler, so what you read THROUGH a hole
#            names the hole). .NXI not .NX2 deliberately: NX2 probes
#            first and its 320-wide surface would cover the control
#            margin. Alternative to every other DDB switch.
#   -L2Pos   positioned-picture (NX3) fixture, sd\L2POS\: make
#            tests\l2pos.dsf active AND stage tests\art\mkl2pos.py's
#            mode 0 set (001.NXI + 002-007.NX3) from tests\out\l2pos-art\,
#            where its expect_*.bin and l2pos_walk.json stay. One key =
#            one walk step. -L2PosWide stages the mode 1 set (001.NX2)
#            from tests\out\l2pos-art-wide\ into the same folder.
#            -GfxZx0 applies. Alternative to every other DDB switch.
#   -TmOver  transparent-tilemap-paper/layer-order fixture, sd\TMOVER\:
#            make tests\tmover.dsf active AND stage the full-frame card
#            (tests\art\mktmover.py) as 001.NXI (256x192, NO transparent
#            pixels - the inverse of -L2Holes - because this feature
#            puts the text layer on top instead of cutting a hole). The
#            DSF prints four 2x32 bands (PAPER 227 transparent, ordinary
#            opaque, INK 227 transparent glyphs, PAPER 11 must be bright
#            magenta not a hole) and runs a timed six-state choreography
#            (picture/text on top, redraw, RESTART, RAMLOAD while
#            flipped). Verbs FLIP/FLOP/DRAW/STORE/RECAL/RESET/LHIDE/
#            LSHOW drive the same states by hand. .NXI not .NX2, same
#            reason as -L2Holes. Alternative to every other DDB switch.
#   -TileSlack
#            --tile-slack A/B fixture, sd\TILESLK\: make
#            tests\tileslack.dsf active AND stage four encodes of the
#            kit's two demo clips as two A/B pairs - 001/002.VID = BUNNY
#            at --tile-slack 0.0 and 0.5, 003/004.VID = JELLYFISH at the
#            same two values (320x256@25 mode-1, whole clip; only the
#            knob differs within a pair). NOT a reproduction of the
#            manual's --tile-slack benchmark table (that table's source
#            clips are not in this repository) - this leg asks whether
#            the knob helps the footage that ships in the kit. Encodes
#            come from tests\video\tileslack_ab.py (not a videnc call
#            here), cached under tests\out\tileslack\; staging re-runs
#            it only if the cache is incomplete. Both slack-0.5 arms
#            measure over STREAM_WARN_UTIL (0.912 vs 0.90) and print the
#            encoder's at-capacity warning - watch those arms for judder
#            and audio breakup. Alternative to every other DDB switch.
#   -Xbn     XBN extern support fixture, staged into sd\XBN\: make the
#            tests\extern.dsf DDB active AND assemble/stage
#            tests\xbn\xbntest.asm's fixture extern as GAME.XBN (the
#            XREG/XCAL/XCNR/XTIK/XSVC/XFIO/XMSG/XABS probe verbs, all
#            live against the interpreter's XBN support as of Task 9).
#            Seven companion switches, all no-ops without -Xbn. Not
#            designed to be combined with each other; the staging code
#            checks them in this priority order, so if more than one is
#            given -XbnNoBin wins over -XbnBad over -XbnTicker over
#            -XbnFade over -XbnAll over -XbnHints over -XbnClock over
#            -XbnTool over -XbnTrans:
#              -XbnNoBin      stage GAME.DDB with NO GAME.XBN (XABS
#                              no-XBN control - EXTERN must stay inert).
#              -XbnBad <kind> stage a corrupt/truncated GAME.XBN instead
#                              of the good one: magic|ver|rsv|line|
#                              shorthdr|size|trunc (a kind is required). All seven
#                              variants are generated unconditionally
#                              alongside the good GAME.XBN so a break in
#                              the generator is caught on a plain run.
#              -XbnTicker     stage the shipped ticker worked example
#                              (authoring-kit\externs\ticker\ticker.asm)
#                              as GAME.XBN instead of the fixture, built
#                              fresh into tests\out\xbn\TICKER.XBN (scratch
#                              cwd so it cannot collide with the fixture's
#                              own GAME.XBN). Every other XBN probe verb
#                              is meaningless in this combination - the
#                              ticker only recognises fn 30/31.
#              -XbnFade       stage the Layer 2 fade worked example
#                              (authoring-kit\externs\fade\fade.asm) as
#                              GAME.XBN instead of the fixture, plus the
#                              single Layer 2 picture (001.NX2, same
#                              source -GMode reuses) that XFAD draws and
#                              fades. Same scratch-cwd pattern as
#                              -XbnTicker (-> tests\out\xbn\FADE.XBN).
#              -XbnAll        stage the combined-collection binary
#                              (authoring-kit\externs\all\all.asm) as
#                              GAME.XBN instead of the fixture, so
#                              XTCK/XFAD/XFDI/XFSC chain-dispatch through
#                              both modules (-> tests\out\xbn\ALL.XBN),
#                              plus a packed GAME.HNT (its hints module
#                              needs one). Same scratch-cwd/picture
#                              staging as -XbnFade; see this switch's own
#                              code block below for the shared behaviour
#                              -XbnHints/-XbnClock/-XbnTool all reuse.
#              -XbnHints      same combined binary as -XbnAll (hints is
#                              one of its modules) plus a packed
#                              GAME.HNT (authoring-kit\lib\hintpack.ps1
#                              over authoring-kit\STARTER\HINTS.TXT), so
#                              XHNP/XHNQ/XHNA/XHNR/XHNT have a hint file.
#              -XbnClock      same combined binary as -XbnAll (clock and
#                              timer are two of its modules), no hint
#                              packing, so XCLK/XCLA/XCLS/XTMR/XTMI have
#                              both modules to drive.
#              -XbnTool       same combined binary as -XbnAll (toolkit is
#                              one of its modules), no hint packing, so
#                              XTKP/XTKA/XTKO/XTKT/XSLT have the toolkit
#                              fns and CALL slots to drive.
#              -XbnTrans      stage a `toolkit transcript` subset built by
#                              xbnbuild.ps1 (XTR2 needs toolkit fn 70) as
#                              GAME.XBN instead of the fixture, so
#                              XTRS/XTR1/XTR2/XTRE have the transcript
#                              module to drive - it left the combined
#                              collection binary and needs its own build.
#                              Same scratch-cwd/CSpect-lock pattern as
#                              -XbnAll, no picture or hint staging.
#            An alternative to every other DDB switch, not a companion.
# THIRD-PARTY compliance test (tools\TEST.DSF), the only fixture here
# this project did not write - and the only one whose SOURCE is not in
# this repository:
#
#   LICENCE. tools\TEST.DSF is Uto's TestUnitDAAD
#   (https://github.com/Utodev/TestUnitDAAD), GPL-3.0. NextDAAD does not
#   vendor it and MUST NOT: copying it in - or committing anything
#   derived from it, the compiled DDB included - would either breach the
#   copyleft terms or force this project's own licensing to change.
#   It is treated exactly like DRC, gfx2next and ffmpeg: an owner-
#   supplied third-party tool that lives under the gitignored tools\ and
#   is CONSUMED, never redistributed. The owner downloads it himself;
#   both blocks below read it in place, and every artefact they produce
#   lands in tests\out\ or sd\, both gitignored. Do not "tidy" a copy
#   into tests\ - a modified GPL file is still GPL.
#
#   -Uto     make the V2 build the active GAME.DDB, sd\UTO\. Its value
#            depends on NOT being edited - it encodes what the DAAD
#            ecosystem considers correct, so a failure is a finding
#            about the interpreter, never "fixed" in the DSF.
#            Self-scoring: each condact prints "<CONDACT> ... OK" or "*
#            <CONDACT> ERROR!" and DONEs out on the first failure - 64
#            OK lines = a full V2 pass; the visual half after that is
#            operator-scored. Needs nothing but the DDB. If
#            tools\TEST.DSF is absent a plain run warns and skips;
#            -Uto/-UtoV3 without it throws with the download URL.
#   -UtoV3   same source compiled WITH -v3, sd\UTOV3\: two #ifdef "V3"
#            blocks exercise SETAT x3 (flag 57 via attribute 16) and
#            second-parameter indirection (LET 200 @100), plus a GETKEY
#            leg in the visual half. 68 OK lines = a full V3 pass - the
#            only independent test of the V3 work (v3probe.dsf is ours).
#            This ndrc build has real SETAT/GETKEY keywords (SETAT emits
#            opcode 124, GETKEY compiles to PAUSE 0); v3probe authors
#            SETAT directly, no stand-in.
# Boot title screen, independent of the DDB switches:
#   -Title   stage the owner 320x256 title (tools\demo-files\DAAD.NX2,
#            gfx2next ADAPTIVE 256 -bitmap -pal-embed) into the leg
#            folder. Default (no -Title) stages none - the leg folder is
#            emptied every run so a title cannot survive into a leg that
#            did not ask for one.
# Custom font, independent of the DDB switches:
#   -Font    stage a visually distinctive custom font: runs
#            authoring-kit\lib\fontconv.ps1 on tools\demo-files\fonts\
#            Crews\Spectrum\Crews.ch8 (768-byte classic ZX charset,
#            chars 32-127) against authoring-kit\lib\default.chr into a
#            fresh FONT.CHR (no binary committed). Degrades to staging
#            no font (warning, not a throw) if the Crews .zip is not
#            extracted. ALSO generates a fresh 256-byte POINTER.SPR (a
#            16x16 solid green square, 2px transparent border, 1px black
#            outline) via New-PointerFixture, which also produces the
#            three colour-coded shapes -FontSw stages.
# Video benchmark fixtures, independent of the DDB switches:
#   -Vid       stage the current NXV v2 leg set into sd\VID\001-006.VID:
#              short real-footage/test-card cuts sized to the resident
#              ring (NOT full-clip encodes - see -VidLong). Shape/
#              source/start/duration mapping and the encoder invocation
#              live at this switch's own code block below. Cached at
#              tests\out\00X_<shape>_<settlementTag>_leg_cache.vid;
#              $vidLegSettlementTag (below) must be bumped whenever a
#              silicon-settled encoder constant changes, or a stale
#              cache is silently restaged - Assert-VidEraInSync enforces
#              it stays in sync with authoring-kit\lib\video.ps1's own
#              stamp. CSpect-lock: see header.
#   -VidLong   stage the streaming + direct leg fixtures into sd\VID\
#              007-014.VID + 099.VID: full-duration research clips that
#              exceed the pool ring (007-009, exercising the prefetch
#              producer across ring wraps) plus five --direct legs
#              (010-014, the old direct layout through
#              tests\videnc_old_direct.py: they back the DS1 rows) and a
#              deliberate-underrun copy (099 = a byte copy of 007).
#              Operating points for 007-009 are auto-derived by videnc's
#              streaming supply gate - see this switch's own code block
#              for the per-file table and the 007 at-capacity ruling
#              (007 is a deliberate stress fixture: visible banding
#              there is the documented expected picture, not a bug).
#              Shares sd\VID\ with -Vid - give both together for the
#              full 001-014+099 card. Cached like -Vid. CSpect-lock:
#              see header.
#   -VidRawBench  stage the raw direct video bench card (session verbs) into
#              sd\VIDRAW\: raw clips 060-079 and 088-089 (tests\mkrawclip.py,
#              ungated), header-fault copies 080-086 (tests\mkrawbad.py),
#              old-layout direct 010
#              (tests\videnc_old_direct.py) and the -Vid delta 004. Encodes are
#              cached in tests\out\vidraw\ by source, shape, rate, channels, cut
#              and $vidLegSettlementTag (the tone source and its clips also by
#              tests\mktoneclip.py's text). Every staging asserts each raw header,
#              walks each raw clip's layout and checks its sound stimulus with
#              tests\rawsound_check.py, and checks each fault copy differs from
#              its parent only at the offsets mkrawbad printed. CSpect-lock: see
#              header.
#   -VidRaw    stage the raw direct video playback card (sitting 2) into
#              sd\VIDRAW2\: gated A/B pairs 100-111 (stall budget off / measured,
#              Sintel, the six target shapes), 120-121 (120 s loop), 123 (in
#              FRAG\ with tests\fragcard.ps1), 125-133 (sound, scene cuts, mono
#              edge shapes), 134 (raw width 324, tests\mkrawbad.py), old-layout
#              010, 004, 007. Every raw clip goes through videnc.py --direct (the
#              gate); a refusal is named, not fatal. Encodes cached in
#              tests\out\vidraw2\. Asserts each header, walks each clip with
#              tests\rawsound_check.py, the expected RUNS (5 for 120-121, else 1)
#              and B no taller than A; writes tests\out\vidraw-pairs.txt.
#              CSpect-lock: see header.
#   -VidSparse stage the sparse video playback card into sd\VIDSP\: sparse
#              clips 040-052, 054, 055 through videnc.py --compressed (table at
#              the switch's block), old-format 056, all-full twins 057-059, 061,
#              062 (--direct, at the best fit), all-full 063-066 (--direct),
#              controls raw 129, raw 256x192 100 and delta 004 copied from the
#              -VidRaw / -Vid caches, and the cache flush art 011-028, 030 for
#              FLUSH / KEEP. Encodes and their --report JSON cached in
#              tests\out\vidsparse\ by source, options and $vidLegSettlementTag.
#              tests\sparse_fixture_check.py asserts each clip's bytes, the side
#              of ROUTE_ON_TIME_MIN and of the rate rule of 040, 044, 045, 054,
#              and writes its line of PREDICT.TXT (the encoder's report, and dbg_
#              figures: the file replayed on the DEBUG build's costs), staged
#              beside the clips; tests\flush_fixture_check.py asserts the FLUSH /
#              KEEP entries in the compiled template and the art. Also builds
#              040, 044, 045, 054 with no route (host checks, not staged): 045
#              and 054 equal 058 and 059, 040 and 044 equal themselves.
#              CSpect-lock: see header.
#   -VidShape  stage the pixel-shape card into sd\VIDSHP\: tests\art\mkshapes.py's
#              ruler pictures 101-103 (NX2) and 111-113 (NXI) through the kit's
#              picture stage (SHOW nnn), and its 1920x1080 disc-and-bands source as
#              720x576 at 64:45 (.mp4 codec aspect, .mkv container aspect); clips
#              071-077 encoded by the frozen kit videnc.exe (table at the block),
#              STARTER 001 / 002 as committed, and 081-084 (the -VidSparse 065, 058,
#              045, 046 definitions) for the DEBUG play log with PREDICT.TXT.
#              tests\shape_fixture_check.py asserts the pictures and each disc
#              clip's crop; sparse_fixture_check.py the 081-084 bytes. Encodes
#              cached in tests\out\vidshape\ by source bytes, options and the exe.
#              CSpect-lock: see header.
#   -NxBench  stage the decode-kernel bench payloads into sd\NXBENCH\
#              NXB0.BIN..NXB9.BIN (nxv2enc.py --bench-fixtures). NXB8
#              (real classic 256x192@25 segment) is cut from a dedicated
#              --no-merge encode (a merged cache would collapse the
#              dense small-op stream the dispatch bench measures), built
#              first if its cache is missing. CSpect-lock: see header.
#   -Nxv2Test  run tests\nxv2_selftest.py (plain python, no pytest -
#              header/opcode/keyframe-span roundtrips, scene-cut
#              lookahead, dual-budget rate control, validate() sanity vs
#              both research clips, CLI rewire) and throw if it exits
#              non-zero. Independent of every other switch, touches
#              neither sd\ nor the DAAD toolchain. Slow (real ffmpeg
#              encodes) - not part of the default no-switch run.
param([switch]$Suite, [switch]$Err4, [switch]$GMode, [switch]$FontSw, [switch]$Txt40, [switch]$Accent, [switch]$Palette, [switch]$Sprites, [switch]$SprAud, [switch]$Cycle, [switch]$Cursor, [switch]$KbLog, [switch]$V3, [switch]$Rab, [switch]$UU, [switch]$Gfx256, [switch]$GfxZx0, [switch]$Aud, [switch]$AudLad, [switch]$SfxDi, [switch]$SfxLong, [switch]$Sfx2, [switch]$SfxSt, [switch]$SfxPart,[switch]$AysReg, [switch]$L2Holes, [switch]$L2Pos, [switch]$L2PosWide, [switch]$TmOver, [switch]$TileSlack, [switch]$Title, [switch]$Part, [switch]$Font, [switch]$Vid, [switch]$VidLong, [switch]$VidRawBench, [switch]$VidRaw, [switch]$VidSparse, [switch]$VidShape, [switch]$NxBench, [switch]$Nxv2Test, [switch]$Uto, [switch]$UtoV3, [switch]$BigDdb, [switch]$BigDdbTok, [switch]$DrcDiff, [switch]$Xbn, [ValidateSet('', 'magic', 'ver', 'rsv', 'line', 'shorthdr', 'size', 'trunc')][string]$XbnBad = '', [switch]$XbnNoBin, [switch]$XbnTicker, [switch]$XbnFade, [switch]$XbnAll, [switch]$XbnHints, [switch]$XbnClock, [switch]$XbnTool, [switch]$XbnTrans, [switch]$Intro, [switch]$Text2, [switch]$Text2Ctl, [switch]$Text2Wide, [switch]$Text2Bad, [switch]$Text2WideCtl, [switch]$Text2Nest, [switch]$Text2NestCtl, [switch]$Text2Xmb, [switch]$Text2XmbPart, [switch]$Text2XmbFp, [switch]$Text2Region, [switch]$Text2RegionCtl, [switch]$Text2RegionPart, [switch]$Text2RegionBad, [ValidateSet('aky', 'ays', 'pcm', 'ndr', 'none')][string]$IntroMusic = 'aky', [switch]$Full, [switch]$Plan)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
# True when a CSpect mounts sd\ (or a folder under it) via -mmc=. No -mmc is false; a relative,
# unparseable or unreadable command line is true (cwd unknown).
function Test-MmcMountsSd([AllowNull()][string]$CommandLine, [string]$SdDir) {
    if ([string]::IsNullOrEmpty($CommandLine)) { return $true }
    $m = [regex]::Match($CommandLine, '(?i)(?:^|\s)"?-mmc=(?:"([^"]*)"|([^\s"]*))')
    if (-not $m.Success) { return $false }
    $v = if ($m.Groups[1].Success) { $m.Groups[1].Value } else { $m.Groups[2].Value }
    if ($v -notmatch '^(?:[A-Za-z]:[\\/]|\\\\)') { return $true }
    try { $full = [System.IO.Path]::GetFullPath($v).TrimEnd('\', '/') } catch { return $true }
    $sd = $SdDir.TrimEnd('\', '/')
    return ($full -ieq $sd) -or $full.StartsWith($sd + '\', [System.StringComparison]::OrdinalIgnoreCase)
}
function Test-SdCSpect {
    try { $procs = @(Get-CimInstance Win32_Process -Filter "Name='CSpect.exe'" -ErrorAction Stop) } catch { return $true }
    $sd = [System.IO.Path]::GetFullPath((Join-Path $root 'sd'))
    foreach ($p in $procs) { if (Test-MmcMountsSd $p.CommandLine $sd) { return $true } }
    return $false
}
$dr = Join-Path $root 'tools\DAAD-READY'

# ---- which compiler builds the fixtures ----------------------------
# ndrc.exe is what the authoring kit ships (authoring-kit\lib\build.ps1),
# so the harness compiles what users compile. DRC is resolved too but
# is needed only by -DrcDiff.
$drcRoot = if ($env:NEXTDAAD_DRC) { $env:NEXTDAAD_DRC } else { Join-Path $root 'tools\DRC' }
$drcDrb  = Join-Path $drcRoot 'src\drb.php'
$drcPhp  = Join-Path $dr 'PHP\php.exe'
$drcDrf  = Join-Path $dr 'TOOLS\DRC\DRF.exe'
[string[]]$drcTarget = 'nextdaad'   # typed: a bare single-element array unwraps to a string and splats per-character

# ndrc is the compiler the authoring kit ships, so the harness compiles
# what users compile. NEXTDAAD_NDRC overrides for compiler work.
$ndrc = if ($env:NEXTDAAD_NDRC) { $env:NEXTDAAD_NDRC } else { Join-Path $root 'authoring-kit\lib\ndrc.exe' }
if (-not (Test-Path -LiteralPath $ndrc)) {
    throw "no ndrc.exe at $ndrc - build it into authoring-kit\lib, or set NEXTDAAD_NDRC to point at one."
}
$ndrcVer = (& $ndrc -h 2>&1 | Select-Object -First 1)
if ($ndrcVer -notmatch '^NDRC \S+') {
    throw "$ndrc did not report a version - expected a leading 'NDRC <version>' banner, got: $ndrcVer"
}
"compiler: $ndrcVer ($ndrc)"
$sd = Join-Path $root 'sd'

# -IntroMusic without -Intro used to silently stage the default TEMPLATE
# leg. Imply -Intro when no other leg switch came with it; refuse the
# combination if one did, rather than guess which leg was wanted.
if ($PSBoundParameters.ContainsKey('IntroMusic') -and -not $Intro) {
    $otherLegSwitches = @(
        'Vid', 'VidLong', 'VidRawBench', 'VidRaw', 'VidSparse', 'VidShape', 'NxBench', 'Suite', 'Err4', 'GMode', 'V3', 'Rab', 'UU',
        'Part', 'AudLad', 'SfxDi', 'SfxLong', 'Sfx2', 'SfxSt', 'SfxPart', 'AysReg', 'L2Holes', 'L2Pos', 'L2PosWide', 'TmOver',
        'TileSlack', 'Uto', 'UtoV3', 'FontSw', 'Txt40', 'Accent', 'Palette',
        'Sprites', 'SprAud', 'BigDdb', 'BigDdbTok', 'Xbn', 'Text2', 'Text2Ctl', 'Text2Wide', 'Text2Bad',
        'Text2WideCtl', 'Text2Nest', 'Text2NestCtl', 'Text2Xmb', 'Text2XmbPart', 'Text2XmbFp',
        'Text2Region', 'Text2RegionCtl', 'Text2RegionPart', 'Text2RegionBad'
    ) | Where-Object { $PSBoundParameters.ContainsKey($_) }
    if ($otherLegSwitches.Count -gt 0) {
        throw "-IntroMusic was given with -$($otherLegSwitches -join ' -') but not -Intro - that leg switch picks a different leg, so the combination is ambiguous. Pass -Intro explicitly, or drop the other switch."
    }
    $Intro = $true
}

# ---- leg folder (see the LEG FOLDERS block at the top) -------------
# Resolved in the SAME order the DDB copies used to run in, so the last
# switch given wins and the folder can never disagree with the active
# GAME.DDB. Modifier switches (-Aud/-Title/-Font/-Gfx256/-GfxZx0) have
# no entry here - they stage into whatever this resolves to.
$legName = 'TEMPLATE'
if ($Vid -or $VidLong) { $legName = 'VID' }
if ($VidRawBench)      { $legName = 'VIDRAW' }
if ($VidRaw)           { $legName = 'VIDRAW2' }
if ($VidSparse)        { $legName = 'VIDSP' }
if ($VidShape)         { $legName = 'VIDSHP' }
if ($NxBench)          { $legName = 'NXBENCH' }
if ($Suite)            { $legName = 'SUITE' }
if ($Err4)             { $legName = 'ERR4' }
if ($GMode)            { $legName = 'GMODE' }
if ($V3)               { $legName = 'V3' }
if ($Rab)              { $legName = 'RAB' }
if ($UU)               { $legName = 'UU' }
if ($Part)             { $legName = 'PART' }
if ($AudLad)           { $legName = 'AUDLAD' }
if ($SfxDi)            { $legName = 'SFXDI' }
if ($SfxLong)          { $legName = 'SFXLONG' }
if ($Sfx2)             { $legName = 'SFX2' }
if ($SfxSt)           { $legName = 'SFXST' }
if ($SfxPart)          { $legName = 'SFXPART' }
if ($AysReg)           { $legName = 'AYSREG' }
if ($L2Holes)          { $legName = 'L2HOLES' }
if ($L2Pos -or $L2PosWide) { $legName = 'L2POS' }
if ($TmOver)           { $legName = 'TMOVER' }
if ($TileSlack)        { $legName = 'TILESLK' }
if ($Uto)              { $legName = 'UTO' }
if ($UtoV3)            { $legName = 'UTOV3' }
if ($FontSw)           { $legName = 'FONTSW' }
if ($Txt40)            { $legName = 'TXT40' }
if ($Accent)           { $legName = 'ACCENT' }
if ($Palette)          { $legName = 'PALETTE' }
if ($Sprites)          { $legName = 'SPRITES' }
if ($SprAud)           { $legName = 'SPRAUD' }
if ($Cycle)            { $legName = 'CYCLE' }
if ($Cursor)           { $legName = 'CURSOR' }
if ($KbLog)            { $legName = 'KBLOG' }
if ($BigDdb)           { $legName = 'BIGDDB' }
if ($BigDdbTok)        { $legName = 'BIGDDBT' }
if ($Xbn)              { $legName = 'XBN' }
if ($Intro)            { $legName = 'INTRO' }
if ($Text2)            { $legName = 'TEXT2' }
if ($Text2Ctl)         { $legName = 'TEXT2C' }
if ($Text2Wide)        { $legName = 'TEXT2W' }
if ($Text2Bad)         { $legName = 'TEXT2BAD' }
if ($Text2WideCtl)     { $legName = 'TEXT2WC' }
if ($Text2Nest)        { $legName = 'TEXT2N' }
if ($Text2NestCtl)     { $legName = 'TEXT2NC' }
if ($Text2Xmb)         { $legName = 'TEXT2X' }
if ($Text2XmbPart)     { $legName = 'TEXT2X2' }
if ($Text2XmbFp)       { $legName = 'TEXT2X3' }
if ($Text2Region)      { $legName = 'TEXT2REG' }
if ($Text2RegionCtl)   { $legName = 'TEXT2REGC' }
if ($Text2RegionPart)  { $legName = 'TEXT2REGP' }
if ($Text2RegionBad)   { $legName = 'TEXT2REGBAD' }
$leg = Join-Path $sd $legName

function Reset-LegDir {
    # Empty the run's leg folder, then recreate it. This is the ONLY
    # stale-clean in the script now - the per-file-type sweeps every
    # switch used to carry (sd\*.AKY, sd\*.WAV, the six art extension
    # variants, sd\DAAD.*, sd\00[1-6].VID) existed solely because the
    # sd\ root was shared, and each one only removed the kinds ITS own
    # switch owned, which is exactly how a stale 001.NX2 / DAAD.NX2 /
    # *.AKY survived into a leg that never asked for it.
    #
    # Deliberately narrow: the name must be one of the known leg
    # folders and the resolved path must sit directly under sd\, so a
    # recursive delete can never be pointed anywhere else (and never at
    # sd\ itself, sd\L2DMA\, or anything outside sd\).
    param([string]$Name)
    $known = @('TEMPLATE', 'VID', 'VIDRAW', 'VIDRAW2', 'VIDSP', 'VIDSHP', 'NXBENCH', 'SUITE', 'ERR4', 'GMODE',
               'V3', 'RAB', 'UU', 'PART', 'AUDLAD', 'SFXDI', 'SFXLONG', 'SFX2', 'SFXST', 'SFXPART', 'AYSREG',
               'L2HOLES', 'L2POS', 'TMOVER', 'TILESLK', 'UTO', 'UTOV3', 'FONTSW', 'TXT40', 'ACCENT',
               'PALETTE', 'SPRITES', 'SPRAUD', 'CYCLE', 'CURSOR', 'KBLOG', 'BIGDDB', 'BIGDDBT', 'XBN', 'INTRO', 'TEXT2', 'TEXT2C', 'TEXT2W', 'TEXT2BAD',
               'TEXT2WC', 'TEXT2N', 'TEXT2NC', 'TEXT2X', 'TEXT2X2', 'TEXT2X3',
               'TEXT2REG', 'TEXT2REGC', 'TEXT2REGP', 'TEXT2REGBAD')
    if ($known -notcontains $Name) { throw "Reset-LegDir: '$Name' is not a known leg folder" }
    $p = Join-Path $sd $Name
    if ((Split-Path -Parent $p) -ne $sd) { throw "Reset-LegDir: '$p' is not directly under $sd" }
    if (Test-Path -LiteralPath $p) {
        Get-ChildItem -LiteralPath $p -Force | Remove-Item -Recurse -Force
    }
    New-Item -ItemType Directory -Force $p | Out-Null
}

# 16x16 8-bit hardware sprite pattern (POINTER.SPR / POINTERn.SPR), a
# solid $fill square with a 2px $E3 (hardware transparent) border and a
# 1px $00 (black) outline - only the fill colour varies, so which shape
# is live is answerable by eye (SP12 Task 3's original green square,
# generalised for SP18 Task 5's three colour-coded shapes: green/red/
# blue for POINTER.SPR/POINTER1.SPR/POINTER2.SPR).
function New-PointerFixture([byte]$fill) {
    $p = New-Object byte[] 256
    for ($y = 0; $y -lt 16; $y++) {
        for ($x = 0; $x -lt 16; $x++) {
            if ($x -lt 2 -or $x -gt 13 -or $y -lt 2 -or $y -gt 13) { $b = 0xE3 }
            elseif ($x -eq 2 -or $x -eq 13 -or $y -eq 2 -or $y -eq 13) { $b = 0x00 }
            else { $b = $fill }
            $p[$y * 16 + $x] = $b
        }
    }
    return $p
}

# Canonical 44-byte RIFF/WAVE/fmt/data header + deterministic 8-bit
# unsigned sine payload, mono, whole cycles only (no click at a loop
# seam) and centred on 128 = DAC_SILENCE (peaks land on 1 and 255) -
# the same three design rules tests\audio\mktone.py documents for the
# -SfxDi tones, reproduced here inline per the SP18 item 7 Task 7 brief
# (these two sizes are not shared with any other fixture's tone, so a
# dedicated Python script would be one more one-shot generator). Used
# only by the -SfxLong staging block below.
function New-SfxLongWav([int]$Rate, [double]$ToneHz, [int]$PayloadBytes) {
    $cycles = $ToneHz * $PayloadBytes / $Rate
    $cyclesRound = [math]::Round($cycles)
    if ([math]::Abs($cycles - $cyclesRound) -gt 1e-9) {
        throw "New-SfxLongWav: $ToneHz Hz over $PayloadBytes bytes at $Rate Hz gives $cycles cycles - not a whole number, the loop would click"
    }
    $pcm = New-Object byte[] $PayloadBytes
    for ($n = 0; $n -lt $PayloadBytes; $n++) {
        $s = [math]::Sin(2.0 * [math]::PI * $cyclesRound * $n / $PayloadBytes)
        $v = [math]::Floor(128 + 127 * $s + 0.5)
        if ($v -lt 0) { $v = 0 } elseif ($v -gt 255) { $v = 255 }
        $pcm[$n] = [byte]$v
    }
    $wav = New-Object System.Collections.Generic.List[byte]
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("RIFF"))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32](36 + $PayloadBytes)))
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("WAVE"))
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("fmt "))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32]16))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]1))       # PCM
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]1))       # mono
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32]$Rate))   # sample rate
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32]$Rate))   # byte rate (1 byte/sample, mono)
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]1))       # block align
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]8))       # bits per sample
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("data"))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32]$PayloadBytes))
    $wav.AddRange($pcm)
    return , $wav.ToArray()
}

# Stereo twin of New-SfxLongWav: nChannels 2, interleaved L,R, 8-bit
# unsigned. A side with Hz 0 is held at $80. An odd PayloadBytes writes the
# odd data size and appends the RIFF pad byte.
function New-SfxStereoWav([int]$Rate, [double]$LeftHz, [double]$RightHz, [int]$PayloadBytes) {
    $frames = [int][math]::Floor($PayloadBytes / 2)
    $pcm = New-Object byte[] $PayloadBytes
    for ($n = 0; $n -lt $PayloadBytes; $n++) {
        $hz = if (($n -band 1) -eq 0) { $LeftHz } else { $RightHz }
        $v = 128
        if ($hz -ne 0) {
            $f = [math]::Floor($n / 2)
            $v = [math]::Floor(128 + 127 * [math]::Sin(2.0 * [math]::PI * $hz * $f / $Rate) + 0.5)
            if ($v -lt 0) { $v = 0 } elseif ($v -gt 255) { $v = 255 }
        }
        $pcm[$n] = [byte]$v
    }
    $fmtLen = 16
    $pad = $PayloadBytes -band 1
    $wav = New-Object System.Collections.Generic.List[byte]
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("RIFF"))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32](20 + $fmtLen + $PayloadBytes + $pad)))
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("WAVE"))
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("fmt "))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32]$fmtLen))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]1))       # PCM
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]2))       # stereo
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32]$Rate))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32](2 * $Rate)))  # byte rate
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]2))       # block align
    $wav.AddRange([System.BitConverter]::GetBytes([UInt16]8))       # bits per sample
    $wav.AddRange([System.Text.Encoding]::ASCII.GetBytes("data"))
    $wav.AddRange([System.BitConverter]::GetBytes([UInt32]$PayloadBytes))
    $wav.AddRange($pcm)
    if ($pad) { $wav.Add([byte]0) }
    return , $wav.ToArray()
}

New-Item -ItemType Directory -Force "$root\tests\out" | Out-Null
New-Item -ItemType Directory -Force $sd | Out-Null

# ---- change-aware steps (see CHANGE-AWARE in the header) ------------
# An input set names a step's own files where its code names them, else the
# tracked tree; outputs a later step or leg reads are checked before a skip.
. "$PSScriptRoot\stamps.ps1"
$stepTool = @{
    ndrc = $ndrc; kitndrc = "$root\authoring-kit\lib\ndrc.exe"; drf = $drcDrf
    sjasmplus = "$root\tools\sjasmplus\sjasmplus.exe"; gfx2next = "$root\tools\gfx2next\gfx2next.exe"
    s2a = "$root\tools\ArkosTracker3\tools\SongToAky.exe"; s2y = "$root\tools\ArkosTracker3\tools\SongToYm.exe"
    s2e = "$root\tools\ArkosTracker3\tools\SongToSoundEffects.exe"; ffmpeg = "$root\tools\ffmpeg\bin\ffmpeg.exe"
    zx0 = "$root\tools\z88dk\bin\z88dk-zx0.exe"
}
function New-StepSpec {
    # Git/Files/Trees/Globs are sources (mtime); HashFiles/HashTrees are other steps' outputs
    # (content). -Upstream: @{ step; files } for -Plan. -With merges other specs' inputs.
    param([string[]]$Git, [string[]]$Files, [string[]]$Trees, [string[]]$Globs, [string[]]$Tools,
          [string[]]$HashFiles, [string[]]$HashTrees, [hashtable[]]$Upstream,
          [string[]]$Outputs, [string[]]$OutputTrees, [switch]$HashOutputs, [hashtable[]]$With)
    $s = @{ git = @($Git | Where-Object { $_ }); files = @($Files | Where-Object { $_ })
            trees = @($Trees | Where-Object { $_ }); globs = @($Globs | Where-Object { $_ })
            hash_files = @($HashFiles | Where-Object { $_ }); hash_trees = @($HashTrees | Where-Object { $_ })
            upstream = @($Upstream | Where-Object { $_ }); tools = @{}; ident = @{} }
    foreach ($n in @($Tools | Where-Object { $_ })) { $s.tools[$n] = $stepTool[$n] }
    foreach ($w in @($With | Where-Object { $_ })) {
        foreach ($k in 'git', 'files', 'trees', 'globs', 'hash_files', 'hash_trees', 'upstream') { $s[$k] = @($s[$k]) + @($w[$k] | Where-Object { $_ }) }
        foreach ($n in $w.tools.Keys) { $s.tools[$n] = $w.tools[$n] }
    }
    if ($Outputs) { $s.outputs = $Outputs }
    if ($OutputTrees) { $s.output_trees = $OutputTrees }
    if ($HashOutputs) { $s.hash_outputs = $true }
    $s
}
# Compiler-dependent steps are stamped per compiler: the text2 legs use NEXTDAAD_NDRC.
$ndrcTag = if ($ndrc -eq $stepTool.kitndrc) { 'kit' } else { Split-Path -Leaf (Split-Path -Parent $ndrc) }
$fxStep = "bt-fixtures@$ndrcTag"; $nexStep = "bt-nex-bytes@$ndrcTag"; $t2Step = "bt-text2-fixtures@$ndrcTag"
$text2Any = $Text2 -or $Text2Ctl -or $Text2Wide -or $Text2Bad -or $Text2WideCtl -or $Text2Nest -or $Text2NestCtl -or $Text2Xmb -or $Text2XmbPart -or $Text2XmbFp -or $Text2Region -or $Text2RegionCtl -or $Text2RegionPart -or $Text2RegionBad
$kitGit = 'authoring-kit'
$fxDsf = @('test', 'condacts', 'doallnest', 'bigddb', 'bigddb-autotok', 'gmodegate', 'audlad', 'sfxdi', 'sfxlong',
           'sfx2', 'sfxst', 'aysreg', 'debugflag', 'l2holes', 'l2pos', 'tmover', 'tileslack', 'fontsw', 'sprites',
           'cycle', 'cursor', 'kblog', 'spraud', 'txt40', 'accents', 'palette', 'v3probe', 'extern') | ForEach-Object { "tests/$_.dsf" }
$fxOut = @('template.ddb', 'template.xmb', 'condacts.ddb', 'condacts.xmb', 'doallnest.ddb', 'bigddb.ddb',
           'bigddb-autotok.ddb', 'gmodegate.ddb', 'audlad.ddb', 'sfxdi.ddb', 'sfxlong.ddb', 'sfx2.ddb', 'sfxst.ddb',
           'aysreg.ddb', 'debugflag.ddb', 'debugflag-debug.ddb', 'l2holes.ddb', 'l2pos.ddb', 'l2pos-work\NDL2POS.json',
           'tmover.ddb', 'tileslack.ddb', 'fontsw.ddb', 'sprites.ddb', 'cycle.ddb', 'cursor.ddb', 'kblog.ddb',
           'spraud.ddb', 'txt40.ddb', 'accents.ddb', 'accents-autotok.ddb', 'palette.ddb', 'v3probe.ddb', 'v3probe.xmb',
           'utotest.ddb', 'utotest_v3.ddb', 'extern.ddb', 'xbn\GAME.XBN', 'xbn\xbntest.sym', 'xbn\BADMAGIC.XBN',
           'xbn\BADVER.XBN', 'xbn\BADRSV.XBN', 'xbn\BADLINE.XBN', 'xbn\SHORTHDR.XBN', 'xbn\BADSIZE.XBN', 'xbn\TRUNC.XBN',
           'corrupt.ddb', 'oversize.ddb', 'badwav.bin', 'truncwav.bin') | ForEach-Object { "tests/out/$_" }
$t2Out = @('objverif2-nx.ddb', 'objverif2-tok.ddb', 'objverif3-nx.ddb', 'objverif3-tok.ddb', 'nest4-nx.ddb',
           'nest4-nx.xmb', 'nest4-tok.ddb', 'nest4-tok.xmb', 'nest4-nx-badfp.xmb', 't2x2-parta.ddb', 't2x2-parta.xmb',
           'region-nx.ddb', 'region-tok.ddb', 'regpart1-nx.ddb', 'regpart1-nx.xmb') | ForEach-Object { "tests/out/$_" }
$aniIn = New-StepSpec -Git $kitGit -Files 'tests/anipack-selftest.ps1', 'tests/testtools.ps1', 'tests/art/mkanisheets.py' -Tools gfx2next
$introIn = New-StepSpec -Git $kitGit, 'src/intro' -Files 'tests/intro-selftest.ps1', 'tests/testtools.ps1', 'tests/art/mkintro.py',
    'tests/art/mkanisheets.py', 'src/font.chr', 'tools/NextDAW/DemoCode/z88dk_asm/Silver-Surfer.NDR',
    'tools/NextDAW/RuntimePlayer/NextDAW_RuntimePlayer_E000.bin' -Tools gfx2next, ffmpeg, s2a, s2y
$steps = [ordered]@{
    'bt-check-cprops'            = New-StepSpec -Files 'tests/check-cprops.ps1', 'src/engine.asm' -Tools drf
    # the optional font pack is the path fontconv-selftest.ps1 reads
    'bt-fontconv-selftest'       = New-StepSpec -Git $kitGit -Files 'tests/fontconv-selftest.ps1', 'tests/testtools.ps1' -Trees 'D:\Urban Upstart\fonts\oldschool_pc_font_pack_v2.2_FULL\fon - Bm (windows bitmap)'
    'bt-anipack-selftest'        = New-StepSpec -With $aniIn -HashOutputs -Outputs ('002.ANI', '003.ANI', '006.ANI', '015.png', '015.txt', '017.png', '017.txt', '018.png', '018.txt' | ForEach-Object { "tests/out/anipack/$_" })
    'bt-l2pos-selftest'          = New-StepSpec -Git $kitGit -Files 'tests/l2pos-selftest.ps1', 'tests/testtools.ps1', 'tests/art/mkl2pos.py' -Tools gfx2next
    'bt-intro-selftest'          = New-StepSpec -With $introIn -HashOutputs -Outputs ('font.png', 'p320a.png', 'p256a.png', 'p320c.png' | ForEach-Object { "tests/out/intro/$_" })
    'bt-xbn-drift'               = New-StepSpec -Git $kitGit -Tools sjasmplus -Outputs 'tests/out/xbn-subset-drift.XBN'
    'bt-xbnbuild-selftest'       = New-StepSpec -Git $kitGit, 'tests/xbn' -Files 'tests/xbnbuild-selftest.ps1', 'tests/testtools.ps1' -Tools sjasmplus
    'bt-audit-externs-selftest'  = New-StepSpec -Git $kitGit -Files 'tests/audit-externs-selftest.ps1', 'tests/audit-externs.ps1', 'tests/testtools.ps1', 'src/overlay0.asm' -Tools sjasmplus
    'bt-hintpack-selftest'       = New-StepSpec -Git $kitGit -Files 'tests/hintpack-selftest.ps1', 'tests/extern.dsf' -Tools kitndrc
    'bt-hintpack-accent-oracle'  = New-StepSpec -Git $kitGit -Files 'tests/hintpack-accent-oracle.ps1', 'tests/testtools.ps1', 'tests/decode-ddb.ps1' -Tools kitndrc
    'bt-source-asserts'          = New-StepSpec -Git 'src', $kitGit -Files 'tests/build-tests.ps1', 'tests/art/mkpalcard.py'
    'bt-pngchain'                = New-StepSpec -Files 'tests/art/pngchain.py', 'src/nextdaad.inc' -Tools gfx2next
    'bt-frozen-exes'             = New-StepSpec -Git $kitGit -Files 'tests/check_frozen_exes.py'
    'bt-manual'                  = New-StepSpec -Git 'manual', 'src', $kitGit -Files 'tests/manual_facts.py', 'tests/build-tests.ps1'
    'bt-dma-contract'            = New-StepSpec -Files 'tests/dma_contract.py', 'tests/ddma_contract.py', 'tests/vidraw_contract.py', 'tests/vidraw_oldpaths.py' -HashFiles 'build/nextdaad.nex', 'build/nextdaad.sld'
    'bt-core-floor'              = New-StepSpec -Git 'src', $kitGit, 'tests/*.py', 'tests/corefloor' -HashFiles 'build/nextdaad.nex', 'build/intro.nex' -Tools sjasmplus
    'bt-bank-alloc-exec'         = New-StepSpec -Files 'tests/build-tests.ps1' -HashFiles 'build/nextdaad.nex', 'build/nextdaad.sld'
    $nexStep                     = New-StepSpec -Git 'src' -Files 'tests/build-tests.ps1', 'tests/sfx2.dsf' -HashFiles 'build/nextdaad.nex', 'build/nextdaad.sld', 'build/NEXTDAAD.SYM' -Tools ndrc
    $fxStep                      = New-StepSpec -Git 'tests/xbn' -Files (@($fxDsf) + 'tests/build-tests.ps1', 'authoring-kit/xbn.inc', 'tools/TEST.DSF') -Tools ndrc, sjasmplus -Outputs $fxOut -HashOutputs
}
$steps['bt-xbn-drift'].ident = @{ args = 'ticker fade hints clock timer realtime toolkit playername' }
if ($text2Any) {
    $steps[$t2Step] = New-StepSpec -Git 'tests/text2' -Files 'tests/build-tests.ps1', 'tests/NDPARTA.DSF' -Tools ndrc -Outputs $t2Out -OutputTrees 'tests/out/text2bad', 'tests/out/text2regbad' -HashOutputs
}
# Leg staging: the switches given, the leg's own sources (audited switch sets below) or the
# whole tracked tree plus the tools\ corpora, build\nextdaad.nex, and the staged folder itself.
$legKey = (@($PSBoundParameters.Keys | Where-Object { $_ -notin 'Full', 'Plan', 'IntroMusic' }) + @(if ($Intro) { 'Intro' }) |
           Sort-Object -Unique | ForEach-Object { "-$_" }) -join ' '
$legIdent = (@($PSBoundParameters.Keys | Where-Object { $_ -notin 'Full', 'Plan' } | Sort-Object | ForEach-Object {
    $v = $PSBoundParameters[$_]; if ($v -is [System.Management.Automation.SwitchParameter]) { "-$_" } else { "-$_ $v" } }) +
    @(if ($Intro) { "intro music $IntroMusic" })) -join ' '
$vidCache = 'tests/out/*_leg_cache.vid'
# An audited leg keys on the compiled fixture and self-test output bytes it copies, so a
# recompile that writes the same bytes restages nothing; -Upstream names their sources.
function Get-FxSpec([string[]]$Out, [string[]]$Dsf) {
    New-StepSpec -HashFiles ($Out | ForEach-Object { "tests/out/$_" }) -Upstream @{ step = $fxStep; files = @($Dsf | ForEach-Object { "tests/$_" }) }
}
$aniOut = New-StepSpec -HashFiles ('002.ANI', '003.ANI', '006.ANI', '015.png', '015.txt', '017.png', '017.txt', '018.png', '018.txt' |
    ForEach-Object { "tests/out/anipack/$_" }) -Upstream @{ step = 'bt-anipack-selftest' }
$introOut = New-StepSpec -HashFiles ('font.png', 'p320a.png', 'p256a.png', 'p320c.png' | ForEach-Object { "tests/out/intro/$_" }) -Upstream @{ step = 'bt-intro-selftest' }
$legXbn = New-StepSpec -With (Get-FxSpec ('extern.ddb', 'xbn\GAME.XBN', 'xbn\BADMAGIC.XBN', 'xbn\BADVER.XBN', 'xbn\BADRSV.XBN',
    'xbn\BADLINE.XBN', 'xbn\SHORTHDR.XBN', 'xbn\BADSIZE.XBN', 'xbn\TRUNC.XBN') 'extern.dsf') -Git 'tests/xbn', $kitGit `
    -Files 'tools/Rabenstein-master/nextdaad/1.NX2', 'tools/Rabenstein-master/nextdaad/2.NX2' -Tools sjasmplus
$legL2Pos = New-StepSpec -With (Get-FxSpec ('l2pos.ddb', 'l2pos-work\NDL2POS.json') 'l2pos.dsf') -Files 'tests/art/mkl2pos.py' -Tools zx0
$legText2 = New-StepSpec -HashFiles $t2Out -HashTrees 'tests/out/text2bad', 'tests/out/text2regbad' -Files 'tests/art/mkl2card.py' -Upstream @{ step = $t2Step }
$legNarrow = @{
    '-AysReg'    = New-StepSpec -With (Get-FxSpec 'aysreg.ddb' 'aysreg.dsf') -Files 'tests/audio/mkays.py', 'authoring-kit/STARTER/AUDIO/STARTER_FX.aks' -Globs $vidCache -Tools s2e -OutputTrees 'tests/out/aysreg'
    '-AudLad'    = New-StepSpec -With (Get-FxSpec 'audlad.ddb' 'audlad.dsf') -Files 'tests/audio/L1.AKY', 'tests/audio/L3.AKY', 'tests/audio/L6.AKY', 'tests/audio/L9.AKY', 'tests/audio/L9Q.AKY', 'authoring-kit/STARTER/AUDIO/1.aks', 'authoring-kit/RELEASE/STARTER/DATA/GAME.AKY' -Tools s2a
    '-Cursor'    = New-StepSpec -With (Get-FxSpec 'cursor.ddb' 'cursor.dsf') -Files 'tests/art/mkpalcard.py'
    '-Cycle'     = New-StepSpec -With (Get-FxSpec 'cycle.ddb' 'cycle.dsf'), $aniOut -Files 'tests/art/mkpalcard.py', 'authoring-kit/externs/all/GAME.XBN' -Globs $vidCache
    '-Intro'     = New-StepSpec -With (Get-FxSpec 'condacts.ddb' 'condacts.dsf'), $introOut -Git $kitGit -Files 'tests/intro/fixtures/harness.txt',
                       'tools/NextDAW/DemoCode/z88dk_asm/Silver-Surfer.NDR', 'tools/NextDAW/RuntimePlayer/NextDAW_RuntimePlayer_E000.bin' -HashFiles 'build/intro.nex' -Tools gfx2next, s2a, s2y, ffmpeg
    '-L2Pos'     = New-StepSpec -With $legL2Pos -OutputTrees 'tests/out/l2pos-art'
    '-GfxZx0 -L2Pos' = New-StepSpec -With $legL2Pos -OutputTrees 'tests/out/l2pos-art'
    '-L2PosWide' = New-StepSpec -With $legL2Pos -OutputTrees 'tests/out/l2pos-art-wide'
    '-GfxZx0 -L2PosWide' = New-StepSpec -With $legL2Pos -OutputTrees 'tests/out/l2pos-art-wide'
    '-BigDdb'    = Get-FxSpec 'bigddb.ddb' 'bigddb.dsf'
    '-BigDdbTok' = Get-FxSpec 'bigddb-autotok.ddb' 'bigddb-autotok.dsf'
    '-SprAud'    = New-StepSpec -With (Get-FxSpec 'spraud.ddb' 'spraud.dsf'), $aniOut -Files 'authoring-kit/STARTER/AUDIO/1.aks', 'authoring-kit/RELEASE/STARTER/DATA/GAME.AKY' -Tools s2a
    '-Sprites'   = New-StepSpec -With (Get-FxSpec 'sprites.ddb' 'sprites.dsf'), $aniOut -Files 'tests/art/mkpalcard.py', 'authoring-kit/lib/anipack.ps1' -Tools gfx2next
    '-Txt40'     = New-StepSpec -With (Get-FxSpec 'txt40.ddb' 'txt40.dsf') -Globs $vidCache
    '-KbLog'     = Get-FxSpec 'kblog.ddb' 'kblog.dsf'
    '-VidRawBench' = New-StepSpec -With (Get-FxSpec ('template.ddb', 'template.xmb') 'test.dsf') -Git 'authoring-kit/lib' `
                       -Files 'tests/mkrawclip.py', 'tests/mkrawbad.py', 'tests/mktoneclip.py', 'tests/rawsound_check.py',
                       'tests/videnc_old_direct.py', 'tests/videnc_delta.py', 'tools/demo-files/1920x1080-25p.mp4', 'tools/demo-files/Sintel_1080_10s_30MB.mp4',
                       'tools/demo-files/sintel sound.mp4' -Globs 'tests/out/vidraw/*.vid', $vidCache -Tools ffmpeg
    '-VidRaw'    = New-StepSpec -With (Get-FxSpec ('template.ddb', 'template.xmb') 'test.dsf') -Git 'authoring-kit/lib' `
                       -Files 'tests/mkrawbad.py', 'tests/mktoneclip.py', 'tests/rawsound_check.py', 'tests/videnc_old_direct.py', 'tests/videnc_delta.py',
                       'tests/fragcard.ps1', 'tools/demo-files/Sintel_1080_10s_30MB.mp4', 'tools/demo-files/sintel sound.mp4',
                       'tools/demo-files/bunny sound.mp4', 'tools/demo-files/jellyfish sound.mp4' `
                       -Globs 'tests/out/vidraw2/*.vid', 'tests/out/vidraw/old_*.vid', 'tests/out/007_*_long_cache.vid', $vidCache -Tools ffmpeg
    # The Rollercoaster source sits outside the tree: an absolute input would turn off the folder cache.
    '-VidSparse' = New-StepSpec -With (Get-FxSpec ('template.ddb', 'template.xmb') 'test.dsf') -Git 'authoring-kit/lib' `
                       -Files 'tests/sparse_fixture_check.py', 'tests/flush_fixture_check.py', 'tools/urban-upstart/URBAN-UPSTART-DEMO/VIDEO/151.mp4',
                       'tools/urban-upstart/URBAN-UPSTART-DEMO/VIDEO/152.mp4',
                       'tools/demo-files/test-clips/fringe car chase.mp4', 'tools/demo-files/test-clips/church.mp4',
                       'tools/demo-files/test-clips/fringe plane strobe.mp4', 'tools/demo-files/test-clips/police car.mp4',
                       'tools/demo-files/bunny sound.mp4', 'tools/demo-files/sintel sound.mp4', 'tools/demo-files/Sintel_1080_10s_30MB.mp4',
                       'tools/demo-files/1920x1080-25p.mp4', 'tools/demo-files/Big_Buck_Bunny_1080_10s_30MB.mp4' `
                       -Globs 'tests/out/vidsparse/*.vid', 'tests/out/vidsparse/flushart/DATA/*.NX2', 'tests/out/vidraw2/129_*.vid', 'tests/out/vidraw2/100_*.vid',
                       'tests/out/004_scope_*_leg_cache.vid' -Tools ffmpeg, gfx2next
    '-VidShape'  = New-StepSpec -With (Get-FxSpec ('template.ddb', 'template.xmb') 'test.dsf') -Git 'authoring-kit/lib' `
                       -Files 'tests/shape_fixture_check.py', 'tests/sparse_fixture_check.py', 'tests/art/mkshapes.py',
                       'authoring-kit/tools/vidtools/videnc.exe', 'authoring-kit/STARTER/VIDEO/001.vid', 'authoring-kit/STARTER/VIDEO/002.vid',
                       'tools/demo-files/test-clips/fringe car chase.mp4', 'tools/demo-files/test-clips/church.mp4',
                       'tools/demo-files/test-clips/fringe plane strobe.mp4', 'tools/demo-files/Sintel_1080_10s_30MB.mp4' `
                       -Globs 'tests/out/vidshape/*.vid' -Tools ffmpeg, gfx2next
}
foreach ($k in '', 'All', 'Ticker', 'Trans', 'Fade', 'Hints', 'Clock', 'Tool', 'NoBin', 'Bad') { $legNarrow[('-Xbn ' + $(if ($k) { "-Xbn$k" })).Trim()] = $legXbn }
foreach ($k in 'Text2', 'Text2Ctl', 'Text2Wide', 'Text2Bad', 'Text2WideCtl', 'Text2Nest', 'Text2NestCtl', 'Text2Xmb',
               'Text2XmbPart', 'Text2XmbFp', 'Text2Region', 'Text2RegionCtl', 'Text2RegionPart', 'Text2RegionBad') { $legNarrow["-$k"] = $legText2 }
$legSpec = if ($legNarrow.ContainsKey($legKey)) { $legNarrow[$legKey] }
           else {
               New-StepSpec -Git 'src', 'tests', $kitGit, 'build.ps1' -Files 'tools/TEST.DSF' -HashFiles 'build/intro.nex' -Globs 'tests/out/*.vid' `
                   -Trees 'tools/Rabenstein-master', 'tools/urban-upstart', 'tools/demo-files', 'tools/audio_assets', 'tools/NextDAW' `
                   -Tools sjasmplus, gfx2next, s2a, s2y, s2e, ffmpeg, zx0
           }
$legSpec = New-StepSpec -With $legSpec -Files 'tests/build-tests.ps1' -HashFiles 'build/nextdaad.nex' -Tools ndrc -OutputTrees (@("sd/$legName") + @($legSpec.output_trees | Where-Object { $_ }))
$legSpec.ident = @{ switches = $legIdent }
$legSpec.hash_outputs = $true
# One stamp per switch set. A folder another switch set restaged since (the guard records
# who last wrote it) is put back from this stamp's copy; any other change restages.
$legStep = "leg-$legName@$legIdent"
$legSpec.cache_dir = 'tests/out/stamps/cache/' + ($legStep -replace '[^A-Za-z0-9._-]', '_')
$legSpec.cache_guard = "tests/out/stamps/sd-$legName.json"
$legSpec.cache_guard_tree = "sd/$legName"
$legSpec.cache_limit = 64MB
$steps[$legStep] = $legSpec
if ($Plan) {
    # Report only: no step runs and no stamp is written.
    $stepCheck = Invoke-StampCheck $root $steps -Plan
    foreach ($n in $steps.Keys) { "PLAN`t$n`t$($stepCheck[$n].State)`t$($stepCheck[$n].Info)" }
    "PLAN-LEG`tsd\$legName`t$legStep`t$($stepCheck[$legStep].State)`t$($stepCheck[$legStep].Info)"
    return
}
# The leg is checked at the staging section: the steps below may rewrite outputs it reads.
$steps.Remove($legStep)
$stepCheck = Invoke-StampCheck $root $steps -Full:$Full
function Test-StepRun([string]$Name) {
    # True when the step must run; prints one line either way.
    $r = $stepCheck[$Name]
    if ($r.Fresh) { Write-Host "${Name}: unchanged since $($r.Info)"; return $false }
    Write-Host "${Name}: run ($($r.Info))"
    return $true
}
function Complete-Step([string]$Name) { Complete-Stamp $root @($Name) }
$runFx = Test-StepRun $fxStep

# The COMPILE half of this script writes nothing into sd\ - every
# fixture lands in tests\out\ and the STAGING section further down copies
# whichever ones the run's switches ask for into the one leg folder.
# Keeping the two halves apart is what makes cross-contamination
# impossible by construction rather than by careful cleaning.
# The fixture compiles and their byte checks are one step ($fxStep): its
# blocks below sit inside "if ($runFx) {" ... "}" guards, left unindented.
$templateXmb = $false
if ($runFx) {
$templateWork = Join-Path $root 'tests\out\template-work'
Remove-Item $templateWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $templateWork | Out-Null
Copy-Item "$PSScriptRoot\test.dsf" "$templateWork\NDTEST.DSF" -Force
Push-Location $templateWork
try {
    & $ndrc @drcTarget EN NDTEST.DSF NDTEST.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (template)" }
    Move-Item NDTEST.DDB "$root\tests\out\template.ddb" -Force
    # tests\test.dsf has no XMESSAGE yet (Task 5 adds the verb), so ndrc
    # emits no 0.XMB for the template - tolerate absence. Wired now so
    # Task 5 needs no script change: $templateXmb makes the staging
    # section copy it next to the template DDB when it does appear.
    if (Test-Path '0.XMB') {
        Move-Item '0.XMB' "$root\tests\out\template.xmb" -Force
        $templateXmb = $true
    }
    # A stale copy would read as this compile's XMB when the step is skipped.
    else { Remove-Item "$root\tests\out\template.xmb" -Force -ErrorAction SilentlyContinue }
}
finally { Pop-Location }
}

foreach ($selftest in 'check-cprops', 'fontconv-selftest', 'anipack-selftest', 'l2pos-selftest', 'intro-selftest') {
    if (Test-StepRun "bt-$selftest") { & "$PSScriptRoot\$selftest.ps1"; Complete-Step "bt-$selftest" }
}

# xbnbuild.ps1 drift guard: its generated subset source must stay
# equivalent to the hand-written externs\all\all.asm. Builds every
# shipping module through the generator and requires a byte-identical
# GAME.XBN to the committed all\GAME.XBN - catches both a broken
# generator and any future divergence between the two paths.
if (Test-StepRun 'bt-xbn-drift') {
$xbnDriftOut = "$root\tests\out\xbn-subset-drift.XBN"
& "$root\authoring-kit\lib\xbnbuild.ps1" ticker fade hints clock timer realtime toolkit playername -SjasmPlus "$root\tools\sjasmplus\sjasmplus.exe" -Out $xbnDriftOut
$xbnDriftFresh = [IO.File]::ReadAllBytes($xbnDriftOut)
$xbnDriftShipped = [IO.File]::ReadAllBytes("$root\authoring-kit\externs\all\GAME.XBN")
if (-not [System.Linq.Enumerable]::SequenceEqual($xbnDriftFresh, $xbnDriftShipped)) {
    throw "xbnbuild.ps1 ticker fade hints clock timer realtime toolkit playername DRIFTED from authoring-kit\externs\all\GAME.XBN (format v$($xbnDriftFresh[3]) vs v$($xbnDriftShipped[3])) - generator and all.asm disagree; compare $xbnDriftOut"
}
# STARTER\GAME.XBN is what BUILD.BAT stages into RELEASE\STARTER\DATA; it must be a
# byte copy of externs\all\GAME.XBN.
$xbnKitRoot = [IO.File]::ReadAllBytes("$root\authoring-kit\STARTER\GAME.XBN")
if (-not [System.Linq.Enumerable]::SequenceEqual($xbnKitRoot, $xbnDriftShipped)) {
    throw "authoring-kit\STARTER\GAME.XBN differs from authoring-kit\externs\all\GAME.XBN - copy the combined build to STARTER\ and commit both together"
}
Complete-Step 'bt-xbn-drift'
}

foreach ($selftest in 'xbnbuild-selftest', 'audit-externs-selftest', 'hintpack-selftest', 'hintpack-accent-oracle') {
    if (Test-StepRun "bt-$selftest") { & "$PSScriptRoot\$selftest.ps1"; Complete-Step "bt-$selftest" }
}

# ---- Layer 2 transparency constants: five files, three value classes ----
# The transparent COLOUR ($E3), the reserved INDEX (255), and the dodge
# COLOUR ($E7) are written out longhand across five files in three
# languages - src/nextdaad.inc is canonical, and the other four are the
# kit's encoder, its audit script, a DAAD extern, and a test card
# generator. Not every file carries every value: colour is checked at
# five sites, index at two, dodge at six. There is no shared header
# they can include, so the only thing that keeps them together is this
# check. A silent divergence is the nastiest shape of failure available
# here: the interpreter would dodge one colour while a converter
# reserved another, and nothing would say so until art punched holes on
# hardware. Runs on EVERY invocation - it is source-only, needs no
# build, and costs five file reads.
function Assert-TranspConstantsInSync {
    # file -> @{ colour = <regex>; index = <regex> }; each regex must
    # capture the literal in group 1. Index is optional, colour is not.
    $sites = [ordered]@{
        'src\nextdaad.inc' = @{
            colour = '(?m)^\s*L2_TRANSP_COLOUR\s+equ\s+\$([0-9A-Fa-f]+)'
            index  = '(?m)^\s*L2_TRANSP_INDEX\s+equ\s+(\d+)'
        }
        'authoring-kit\lib\nxv2enc.py' = @{
            colour = '(?m)^\s*L2_TRANSPARENT_BYTE0\s*=\s*0x([0-9A-Fa-f]+)'
            index  = $null
        }
        'authoring-kit\lib\palcheck.ps1' = @{
            colour = '(?m)^\s*\$TRANSP\s*=\s*0x([0-9A-Fa-f]+)'
            index  = '(?m)^\s*\$RESERVED\s*=\s*(\d+)'
        }
        'authoring-kit\externs\fade\fade.asm' = @{
            colour = '(?m)^\s*TRANSP\s+equ\s+\$([0-9A-Fa-f]+)'
            index  = $null
        }
        'authoring-kit\lib\anipack.ps1' = @{
            colour = '(?m)^\s*\$TRANSP\s*=\s*0x([0-9A-Fa-f]+)'
            index  = $null
        }
    }
    # Dodge sites: the substitute colour written on an $E3 collision.
    # Asm and python derive it as colour+N (group 1 = the offset, the
    # site's OWN parsed colour resolves it); the other two carry the
    # absolute value (group 1 = hex). All five resolved values must
    # agree with the canonical nextdaad.inc one.
    $dodgeSites = [ordered]@{
        'src\nextdaad.inc'                    = @{ rx = '(?m)^\s*L2_TRANSP_DODGE\s+equ\s+L2_TRANSP_COLOUR\+(\d+)'; offset = $true }
        'authoring-kit\externs\fade\fade.asm' = @{ rx = '(?m)^\s*TRANSP_DODGE\s+equ\s+TRANSP\+(\d+)'; offset = $true }
        'authoring-kit\lib\nxv2enc.py'        = @{ rx = '(?m)^\s*L2_DODGE_BYTE0\s*=\s*L2_TRANSPARENT_BYTE0\s*\+\s*(\d+)'; offset = $true }
        'authoring-kit\lib\palcheck.ps1'      = @{ rx = '(?m)^\s*\$DODGE\s*=\s*0x([0-9A-Fa-f]+)'; offset = $false }
        'tests\art\mkpalcard.py'              = @{ rx = '(?m)^\s*TRANSP_DODGE\s*=\s*0x([0-9A-Fa-f]+)'; offset = $false }
        'authoring-kit\lib\anipack.ps1'       = @{ rx = '(?m)^\s*\$DODGE\s*=\s*0x([0-9A-Fa-f]+)'; offset = $false }
    }
    $colours = [ordered]@{}
    $indices = [ordered]@{}
    $texts = @{}
    foreach ($rel in $sites.Keys) {
        $path = Join-Path $root $rel
        if (-not (Test-Path -LiteralPath $path)) {
            throw "L2 transparency constant sync: $rel is missing - the agreement check needs it (if the file moved, update Assert-TranspConstantsInSync)"
        }
        $text = Get-Content -LiteralPath $path -Raw
        $texts[$rel] = $text
        $m = [regex]::Match($text, $sites[$rel].colour)
        if (-not $m.Success) {
            throw "L2 transparency constant sync: no transparent-colour definition found in $rel (pattern '$($sites[$rel].colour)') - it was renamed or deleted, so nothing is holding the sync sites together any more"
        }
        $colours[$rel] = [Convert]::ToInt32($m.Groups[1].Value, 16)
        if ($sites[$rel].index) {
            $mi = [regex]::Match($text, $sites[$rel].index)
            if (-not $mi.Success) {
                throw "L2 transparency constant sync: no reserved-index definition found in $rel (pattern '$($sites[$rel].index)')"
            }
            $indices[$rel] = [int]$mi.Groups[1].Value
        }
    }
    $dodges = [ordered]@{}
    foreach ($rel in $dodgeSites.Keys) {
        $path = Join-Path $root $rel
        if (-not (Test-Path -LiteralPath $path)) {
            throw "L2 transparency constant sync: $rel is missing - the dodge agreement check needs it (if the file moved, update Assert-TranspConstantsInSync)"
        }
        $text = if ($texts.ContainsKey($rel)) { $texts[$rel] } else { Get-Content -LiteralPath $path -Raw }
        $m = [regex]::Match($text, $dodgeSites[$rel].rx)
        if (-not $m.Success) {
            throw "L2 transparency constant sync: no dodge definition found in $rel (pattern '$($dodgeSites[$rel].rx)')"
        }
        if ($dodgeSites[$rel].offset) {
            $base = if ($colours.Contains($rel)) { $colours[$rel] } else { $colours['src\nextdaad.inc'] }
            $dodges[$rel] = $base + [int]$m.Groups[1].Value
        } else {
            $dodges[$rel] = [Convert]::ToInt32($m.Groups[1].Value, 16)
        }
    }
    foreach ($pair in @(@{ n = 'transparent COLOUR'; v = $colours; f = 'X2' },
                        @{ n = 'reserved INDEX';    v = $indices; f = 'D' },
                        @{ n = 'dodge COLOUR';      v = $dodges;  f = 'X2' })) {
        $canon = 'src\nextdaad.inc'
        $want = $pair.v[$canon]
        $bad = @($pair.v.Keys | Where-Object { $pair.v[$_] -ne $want })
        if ($bad.Count -gt 0) {
            $detail = ($pair.v.Keys | ForEach-Object { "$_ = $($pair.v[$_].ToString($pair.f))" }) -join '; '
            throw ("L2 transparency $($pair.n) DESYNC: src\nextdaad.inc says $($want.ToString($pair.f)) but " +
                   (($bad | ForEach-Object { "$_ says $($pair.v[$_].ToString($pair.f))" }) -join ' and ') +
                   ". All copies must move together - $detail")
        }
    }
    "L2 transparency constants agree: colour `$$($colours['src\nextdaad.inc'].ToString('X2')) ($($colours.Count) sites), index $($indices['src\nextdaad.inc']), dodge `$$($dodges['src\nextdaad.inc'].ToString('X2')) ($($dodges.Count) sites)"
}

# pal_colour must reserve exactly one logical colour as the transparent
# request and shift every other route off the transparent value. Both
# facts are structural and cheap to read from source; the runtime proof
# is the -TmOver fixture.
function Assert-PalColourDodge {
    $rel = 'src\tmpairs.asm'
    $txt = Get-Content -LiteralPath (Join-Path $root $rel) -Raw
    $body = [regex]::Match($txt, '(?ms)^pal_colour:.*?(?=^[A-Za-z_;])').Value
    if (-not $body) { throw "$rel : pal_colour not found" }
    if ($body -notmatch 'cp\s+TXT_TRANSP_COLOUR') {
        throw "$rel : pal_colour does not test TXT_TRANSP_COLOUR on entry - the transparency request must be exempt from the shift, and an output test cannot tell it from colour 11"
    }
    if ($body -notmatch 'ld\s+d,\s*L2_TRANSP_DODGE') {
        throw "$rel : pal_colour does not shift to L2_TRANSP_DODGE - a literal would escape Assert-TranspConstantsInSync"
    }
    if ($body -match 'ld\s+d,\s*\$E7') {
        throw "$rel : pal_colour writes a literal `$E7 - use L2_TRANSP_DODGE so the sync check governs it"
    }
    "pal_colour: 227 exempt, everything else shifts to L2_TRANSP_DODGE"
}

# gfxLayerOrder must sit inside the contiguous block that
# gfx_drawtarget_clear walks, and every site that clears that block by
# hand must clear it too. A byte that resets on some paths and not
# others is worse than one that never resets.
function Assert-LayerOrderReset {
    # gfxLayerOrder is declared next to the transient trio for locality,
    # NOT because anything walks into it - the walker stops after three
    # bytes (owner ruling 2026-08-18: the order is game-owned state and
    # the interpreter never resets it after boot). The adjacency is still
    # pinned so the four bytes are read and edited as one story.
    $cache = Get-Content -LiteralPath (Join-Path $root 'src\gfxcache.asm') -Raw
    if ($cache -notmatch '(?m)^gfxRevealMode:[^\r\n]*\r?\n(?:;[^\r\n]*\r?\n)*^gfxLayerOrder:') {
        throw "src\gfxcache.asm : gfxLayerOrder must stay declared immediately after gfxRevealMode (a comment block between them is fine) - the four bytes are one story and the walker's stopping point is only readable if they sit together"
    }
    # THREE writes, not four. A fourth would clear the game's layer order
    # at every reset site, which is exactly what the ruling forbids.
    $main = Get-Content -LiteralPath (Join-Path $root 'src\main.asm') -Raw
    $body = [regex]::Match($main, '(?ms)^gfx_drawtarget_clear:.*?\r?\n    ret').Value
    $writes = ([regex]::Matches($body, 'ld\s+\(hl\),\s*a')).Count
    if ($writes -ne 3) {
        throw "src\main.asm : gfx_drawtarget_clear writes $writes bytes, expected 3 (gfxDrawTarget, gfxRevealPend, gfxRevealMode). A fourth would walk into gfxLayerOrder, which is game-owned state the interpreter must never reset (owner ruling 2026-08-18)"
    }
    if ($body -notmatch '(?ms)ld \(hl\), a\s*(?:;[^\r\n]*\r?\n|\s)*gfx_layer_apply:') {
        throw "src\main.asm : gfx_drawtarget_clear must fall through into gfx_layer_apply with no ret between the third ld (hl),a and the gfx_layer_apply label - clearing the transient bytes and RE-ASSERTING the game's layer order to NR `$15 must be one operation, not two calls a reset site could forget to pair"
    }
    $siteCounts = @{ 'src\overlay1.asm' = 2; 'src\engine.asm' = 1; 'src\gfxcache.asm' = 1 }
    foreach ($rel in $siteCounts.Keys) {
        $t = Get-Content -LiteralPath (Join-Path $root $rel) -Raw
        $want = $siteCounts[$rel]
        $clears = ([regex]::Matches($t, 'call\s+gfx_drawtarget_clear')).Count
        if ($clears -lt $want) {
            throw "$rel : only $clears call(s) to gfx_drawtarget_clear, expected at least $want - every hand-written reset site must clear the whole block through the resident walker, which now also composes NR `$15 by falling through into gfx_layer_apply"
        }
    }
    # OVERLAY0 IS THE INVERSE PIN, and the only one (owner ruling
    # 2026-08-18). h_restart must NOT reset the layer order: RESTART is
    # the per-move render-loop re-entry in a template DAAD game - the
    # movement path ends with it on every successful move - so the order
    # has to survive it or the flip would have to be re-issued every
    # turn. It IS still a reset site for the three buffer-mode bytes,
    # which it clears with its own inline stores.
    #
    # The shape is pinned in BOTH directions on purpose. Asserting only
    # "no call" would let a later tidy-up drop the buffer-state clear
    # altogether, and asserting only the three stores would let someone
    # add a gfxLayerOrder write beside them; the buffer-mode transience
    # contract and the layer-order persistence ruling are separate
    # promises made by the same six lines of code.
    # AND NOTHING ANYWHERE MAY WRITE THE ORDER BYTE EXCEPT SUB 17. This
    # is the whole ruling in one assertion: GFX n 17 (overlay2's h_gfx
    # .layer) is the only writer, so no reset path, no part switch and no
    # save/load route can quietly reintroduce a reset. Scanned across all
    # of src\ rather than at the known sites, because the failure this
    # guards against is a write appearing somewhere nobody thought to look.
    $orderWriters = @()
    foreach ($f in Get-ChildItem -LiteralPath (Join-Path $root 'src') -Recurse -Include '*.asm', '*.inc' -File) {
        $t = Get-Content -LiteralPath $f.FullName -Raw
        if ($t -match 'ld\s+\(gfxLayerOrder\)') { $orderWriters += $f.Name }
    }
    $orderWriters = @($orderWriters | Sort-Object -Unique)
    if ($orderWriters.Count -ne 1 -or $orderWriters[0] -ne 'overlay2.asm') {
        throw "gfxLayerOrder is written in ($($orderWriters -join ', ')) - GFX n 17 in src\overlay2.asm must be the ONLY writer. The layer order is game-owned state and the interpreter never resets it after boot (owner ruling 2026-08-18)"
    }
    $ovl0 = Get-Content -LiteralPath (Join-Path $root 'src\overlay0.asm') -Raw
    if ($ovl0 -match 'call\s+gfx_drawtarget_clear') {
        throw "src\overlay0.asm : h_restart must NOT call gfx_drawtarget_clear - that walker clears gfxLayerOrder too, and RESTART is the per-move render-loop re-entry in a template game, so the layer order deliberately survives it (owner ruling 2026-08-18). Clear the three buffer-mode bytes inline instead."
    }
    if ($ovl0 -match 'ld\s+\(gfxLayerOrder\)') {
        throw "src\overlay0.asm : nothing in overlay0 may write gfxLayerOrder - GFX sub 17 owns it (overlay2) and RESTART must leave it alone"
    }
    $restart = [regex]::Match($ovl0, '(?ms)^h_restart:.*?^\s+ret\b').Value
    if (-not $restart) { throw "src\overlay0.asm : h_restart not found" }
    foreach ($b in @('gfxDrawTarget', 'gfxRevealPend', 'gfxRevealMode')) {
        if ($restart -notmatch "ld\s+\($b\),\s*a") {
            throw "src\overlay0.asm : h_restart does not store to $b - GFX 87/4 buffer mode is transient by contract and RESTART is one of the points it ends at, so all three buffer-state bytes must be cleared inline there"
        }
    }
    $mainSrc = Get-Content -LiteralPath (Join-Path $root 'src\main.asm') -Raw
    if ($mainSrc -notmatch '(?m)^gfx_layer_apply:') {
        throw "src\main.asm : gfx_layer_apply must be resident - overlay0 and overlay1 cannot reach l2_enable in overlay2"
    }
    $ovl2 = Get-Content -LiteralPath (Join-Path $root 'src\overlay2.asm') -Raw
    $en = [regex]::Match($ovl2, '(?ms)^l2_enable:.*?^\s+(?:ret|jp\s+gfx_layer_apply)\b').Value
    if (-not $en) { throw "src\overlay2.asm : l2_enable not found" }
    if ($en -match 'nextreg\s+NR_LAYERS,\s*%00000000') {
        throw "src\overlay2.asm : l2_enable still writes NR `$15 whole - it runs on six picture paths, so this reverts a flipped layer order and clears the sprite enable bits"
    }
    if ($en -notmatch 'gfx_layer_apply') {
        throw "src\overlay2.asm : l2_enable must delegate to gfx_layer_apply - one composer, so the byte and NR `$15 cannot disagree"
    }
    if ($ovl2 -notmatch '(?m)^[ \t]+ASSERT[ \t]+\$[ \t]*-[ \t]*\.tab[ \t]*==[ \t]*2\*GFX_SUB_LAYER[ \t]*\r?\n[ \t]+dw[ \t]+\.layer\b' -or $ovl2 -notmatch '\{\.tab\+2\*GFX_SUB_LAYER\}[ \t]*==[ \t]*\.layer\b') {
        throw "src\overlay2.asm : h_gfx's .tab must keep dw .layer directly under its GFX_SUB_LAYER offset ASSERT and read that slot back"
    }
    $inc = Get-Content -LiteralPath (Join-Path $root 'src\nextdaad.inc') -Raw
    if ($inc -notmatch 'GFX_SUB_LAYER\s+equ\s+17') {
        throw "src\nextdaad.inc : GFX_SUB_LAYER must be 17 - 0-15 are allocated by DAAD across its targets and 16 is FONT"
    }
    "gfxLayerOrder: game-owned; only GFX n 17 writes it, the walker clears three transient bytes and re-asserts the order, h_restart pinned to buffer-state only"
}

# RESTART must leave running sprite sets alone (owner ruling 2026-09-02):
# it is the per-move render-loop re-entry in a template DAAD game, the same
# reason the layer order survives it. The single stop-all site is the reset
# walker gfx_drawtarget_clear, which h_restart deliberately does not call.
# Both halves are pinned: a refactor that routes h_restart through the
# walker, or one that drops the stop-all out of it, breaks a promise the
# manual makes and nothing else would notice.
function Assert-RestartLeavesSprites {
    # Comments are stripped first - h_restart's own comment block names
    # gfx_drawtarget_clear to explain why it does NOT call it.
    function Strip-AsmComments([string]$t) { return (($t -split "`n" | ForEach-Object { $_ -replace ';.*$', '' }) -join "`n") }
    $ovl0 = Get-Content -LiteralPath (Join-Path $root 'src\overlay0.asm') -Raw
    $body = [regex]::Match($ovl0, '(?ms)^h_restart:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $body) { throw "src\overlay0.asm : h_restart not found (or nothing follows it) - Assert-RestartLeavesSprites cannot check a body it cannot isolate" }
    $code = Strip-AsmComments $body
    foreach ($bad in @('gfx_drawtarget_clear', 'spr_stop_all')) {
        if ($code -match ("\b" + $bad + "\b")) {
            throw "src\overlay0.asm : h_restart reaches $bad - RESTART is the per-move render-loop re-entry in a template DAAD game, so running sprite sets deliberately SURVIVE it (owner ruling 2026-09-02), exactly as the layer order does. Sets stop on PICTURE/DISPLAY, END, a completed LOAD/RAMLOAD, video start and a part change - nowhere else."
        }
    }
    $main = Get-Content -LiteralPath (Join-Path $root 'src\main.asm') -Raw
    $clear = [regex]::Match($main, '(?ms)^gfx_drawtarget_clear:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $clear) { throw "src\main.asm : gfx_drawtarget_clear not found (or nothing follows it)" }
    if ((Strip-AsmComments $clear) -notmatch 'call\s+spr_stop_all') {
        throw "src\main.asm : gfx_drawtarget_clear does not call spr_stop_all - the reset walker is THE stop-all site for sprite sets, which are transient like pictures. Every reset path reaches sets through this one call; h_restart is the deliberate exception because it does not go through the walker at all (owner ruling 2026-09-02)."
    }
    "sprite sets vs RESTART: h_restart reaches no stop-all, gfx_drawtarget_clear always does (owner ruling 2026-09-02)"
}

function Assert-CycleStopSites {
    # The colour cycle (GFX 11/12) survives RESTART like sprite sets and the
    # layer order (owner ruling 2026-09-09); its writers of xbnIntOn are
    # pinned by file so a new stop site cannot appear unnoticed.
    function Strip-AsmComments([string]$t) { return (($t -split "`n" | ForEach-Object { $_ -replace ';.*$', '' }) -join "`n") }
    $ovl0 = Get-Content -LiteralPath (Join-Path $root 'src\overlay0.asm') -Raw
    $body = [regex]::Match($ovl0, '(?ms)^h_restart:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $body) { throw "src\overlay0.asm : h_restart not found (or nothing follows it)" }
    foreach ($bad in @('cyc_stop', 'HOOK_CYC', 'xbnIntOn')) {
        if ((Strip-AsmComments $body) -match ("\b" + $bad + "\b")) {
            throw "src\overlay0.asm : h_restart reaches $bad - RESTART is the per-move render-loop re-entry in a template DAAD game, so a running colour cycle deliberately SURVIVES it (owner ruling 2026-09-09), as sprite sets and the layer order do. The cycle stops on GFX n 12, END, EXIT n, a part switch, a same-part LOAD/RAMLOAD and game start - nowhere else."
        }
    }
    $main = Get-Content -LiteralPath (Join-Path $root 'src\main.asm') -Raw
    $clear = [regex]::Match($main, '(?ms)^gfx_drawtarget_clear:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if ((Strip-AsmComments $clear) -notmatch 'call\s+cyc_stop') {
        throw "src\main.asm : gfx_drawtarget_clear does not call cyc_stop - the reset walker is THE stop site for the colour cycle"
    }
    # xbnIntOn writer census. main: boot clear, spr_boot_init, cyc_stop.
    # overlay0: XBN unload, XBN arm/disarm. sprites: stop-all, arm.
    # overlay2: GFX 11's clear then set. video: the suspend, the OR-back.
    # Two spellings count: `ld (xbnIntOn),a`, and `res/set n,(hl)` while
    # the most recent `ld hl,` loaded xbnIntOn (sprites and GFX 11).
    $want = @{ 'src\main.asm' = 3; 'src\overlay0.asm' = 2; 'src\sprites.asm' = 2; 'src\overlay2.asm' = 2; 'src\video.asm' = 2 }
    foreach ($f in Get-ChildItem (Join-Path $root 'src\*.asm')) {
        $rel = 'src\' + $f.Name
        $t = Strip-AsmComments (Get-Content -LiteralPath $f.FullName -Raw)
        $n = ([regex]::Matches($t, 'ld\s+\(xbnIntOn\),\s*a')).Count
        $hl = ''
        foreach ($line in ($t -split "`n")) {
            if ($line -match '^[A-Za-z_]') { $hl = '' }   # global label ends the reach
            elseif ($line -match 'ld\s+hl,\s*(\S+)') { $hl = $Matches[1] }
            elseif ($line -match '(?:res|set)\s+[0-7],\s*\(hl\)' -and $hl -eq 'xbnIntOn') { $n++ }
        }
        $w = if ($want.ContainsKey($rel)) { $want[$rel] } else { 0 }
        if ($n -ne $w) {
            throw "$rel : $n write(s) to xbnIntOn, expected $w - a new hook-mask writer must be a sanctioned stop, arm or suspend site; update Assert-CycleStopSites's table only after deciding which"
        }
    }
    $vid = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\video.asm') -Raw)
    if ($vid -notmatch '(?ms)\.hooksusp:.*?ld\s+\(vidSvHook\),\s*a') {
        throw "src\video.asm : the arm-point suspend (vidSvHook) is missing - the hook body's port-pair save would split vid_op_pal's burst"
    }
    if ($vid -notmatch '(?ms)\.restore_tail:.*?ld\s+\(vidPlaying\),\s*a.*?ld\s+a,\s*\(vidSvHook\).*?ld\s+\(xbnIntOn\),\s*a') {
        throw "src\video.asm : .restore_tail must clear vidPlaying BEFORE it ORs vidSvHook back into xbnIntOn"
    }
    if ($vid -notmatch '(?ms)jr\s+z,\s*\.hooksusp\s+xor\s+a\s+ld\s+\(vidPlaying\),\s*a\s+jp\s+\.sfxresume') {
        throw "src\video.asm : the failed-open bail must clear vidPlaying before jumping to .sfxresume"
    }
    "colour cycle vs RESTART: h_restart reaches no stop; gfx_drawtarget_clear stops; xbnIntOn writers pinned; video suspend/OR-back/bail clear present"
}

function Assert-CursorStateWriters {
    # The parser cursor's five state bytes (GFX 22-26) are game-owned like
    # gfxLayerOrder: written only by h_gfx, never reset after boot. The
    # three cache bytes are written only by the editor's resolver, and the
    # reclaim walk reads the cache regardless of curColSet (a reset does not
    # invalidate the cache, so the mark must not be gated on it).
    function Strip-AsmComments([string]$t) { return (($t -split "`n" | ForEach-Object { $_ -replace ';.*$', '' }) -join "`n") }
    $state = @('curGlyph', 'curBlink', 'curInk', 'curPaper', 'curColSet')
    $cache = @('curAttr', 'curResInk', 'curResPaper')
    $want = @{ 'src\overlay2.asm' = @{ curGlyph = 1; curBlink = 1; curInk = 1; curPaper = 1; curColSet = 3 };
               'src\overlay1.asm' = @{ curAttr = 1; curResInk = 1; curResPaper = 1 };
               'src\overlay0.asm' = @{ curAttr = 1; curResInk = 1; curResPaper = 1 } }
    foreach ($f in Get-ChildItem (Join-Path $root 'src\*.asm')) {
        $rel = 'src\' + $f.Name
        $t = Strip-AsmComments (Get-Content -LiteralPath $f.FullName -Raw)
        foreach ($sym in ($state + $cache)) {
            $n = ([regex]::Matches($t, "ld\s+\($sym\),\s*a")).Count
            $w = 0
            if ($want.ContainsKey($rel) -and $want[$rel].ContainsKey($sym)) { $w = $want[$rel][$sym] }
            if ($n -ne $w) {
                throw "$rel : $n write(s) to $sym, expected $w - cursor state is written only by h_gfx (overlay2) and the cache only by inp_cursor_attr (overlay1) and cfm_cursor_attr (overlay0); nothing resets either after boot"
            }
        }
    }
    $ovl1 = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\overlay1.asm') -Raw)
    $attr = [regex]::Match($ovl1, '(?ms)^inp_cursor_attr:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $attr) { throw "src\overlay1.asm : inp_cursor_attr not found" }
    $ovl0 = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\overlay0.asm') -Raw)
    $attr0 = [regex]::Match($ovl0, '(?ms)^cfm_cursor_attr:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $attr0) { throw "src\overlay0.asm : cfm_cursor_attr not found" }
    foreach ($sym in $cache) {
        if ($attr -notmatch "ld\s+\($sym\),\s*a") { throw "src\overlay1.asm : the write to $sym is not inside inp_cursor_attr" }
        if ($attr0 -notmatch "ld\s+\($sym\),\s*a") { throw "src\overlay0.asm : the write to $sym is not inside cfm_cursor_attr" }
    }
    $pairs = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\tmpairs.asm') -Raw)
    $reclaim = [regex]::Match($pairs, '(?ms)^pair_reclaim:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if ($reclaim -notmatch 'ld\s+a,\s*\(curAttr\)\s+srl\s+a\s+jp\s+pair_mark') {
        throw "src\tmpairs.asm : pair_reclaim must end by marking curAttr's pair unconditionally (ld a,(curAttr) / srl a / jp pair_mark) - the cache outlives a GFX 26 reset"
    }
    if ($reclaim -match 'curColSet') { throw "src\tmpairs.asm : pair_reclaim must not gate the cursor mark on curColSet" }
    foreach ($site in @(@{ f = 'src\overlay0.asm'; r = 'h_restart' }, @{ f = 'src\engine.asm'; r = 'eng_init_game' }, @{ f = 'src\main.asm'; r = 'gfx_drawtarget_clear' }, @{ f = 'src\main.asm'; r = 'tm_width_apply' }, @{ f = 'src\main.asm'; r = 'tm_width_core' }, @{ f = 'src\overlay2.asm'; r = 'win_regeom' })) {
        $t = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root $site.f) -Raw)
        $body = [regex]::Match($t, "(?ms)^$($site.r):.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)").Value
        if (-not $body) { throw "$($site.f) : $($site.r) not found as a top-level label - the reset-site check would pass on an empty body" }
        foreach ($sym in ($state + $cache)) {
            if ($body -match "\b$sym\b") { throw "$($site.f) : $($site.r) reaches $sym - the parser cursor is game-owned and survives every reset site" }
        }
    }
    "parser cursor: state written only by h_gfx, cache only by inp_cursor_attr, reclaim marks curAttr unconditionally, reset sites clean"
}

function Assert-PaletteWriterCensus {
    # Every NR $41/$44 write site that can run while a cycle is armed must sit
    # inside a palLock bracket, or be the tick itself. Counts, comments
    # stripped: overlay2 11 = the loaders, stamp, mirror, GFX 9's pair and gfx_pos_pal_half_run's pair;
    # sprites 8 = the two sprite block writers (4) + cyc_tick's own four (its
    # .wr loop and the last-entry pair); tilemap 2 = tm_pal_write9, boot-only;
    # tmpairs 4 = pair_alloc; video 4 = the pre-arm writer vid_pal_black
    # (under the tick's vidPlaying test) and the teardown writer
    # vid_snap_restore_body (under the hook suspend, before the OR-back).
    # A new writer changes a count and fails the build until the lock
    # question is answered.
    # DEBUG only: the console's txt_init reruns tm_pal_write9 unbracketed; a
    # wrong reserved pair at worst.
    $want = @{ 'src\overlay2.asm' = 11; 'src\sprites.asm' = 8; 'src\tilemap.asm' = 2; 'src\tmpairs.asm' = 4; 'src\video.asm' = 4 }
    foreach ($f in Get-ChildItem (Join-Path $root 'src\*.asm')) {
        $rel = 'src\' + $f.Name
        $t = (($f | Get-Content -Raw) -split "`n" | ForEach-Object { $_ -replace ';.*$', '' }) -join "`n"
        $n = ([regex]::Matches($t, 'nextreg\s+NR_PAL_VALUE9?\b')).Count
        $w = if ($want.ContainsKey($rel)) { $want[$rel] } else { 0 }
        if ($n -ne $w) {
            throw "$rel : $n NR `$41/`$44 write site(s), expected $w - a palette writer that can run while a colour cycle is armed must set palLock before its first NR `$43/`$40 write and clear it after its last NR `$44 write. Exempt: tilemap.asm's tm_pal_write9 (boot-only), video.asm's pre-arm writers (under the tick's vidPlaying test) and in-clip ops (under the hook suspend), and cyc_tick itself. Update Assert-PaletteWriterCensus's table only after deciding which"
        }
    }
    "palette writer census: overlay2 11, sprites 8, tilemap 2, tmpairs 4, video 4 - every armed-time site bracketed, gated or the tick"
}

function Assert-WidthSwitchKeepsStyle {
    # GFX 18 keeps each window's MODE, INK, PAPER and cached pairs: the
    # overlay2 geometry reset must not reach them, and boot/fatal() keep
    # the default clean slate through tm_width_apply.
    function Strip-AsmComments([string]$t) { return (($t -split "`n" | ForEach-Object { $_ -replace ';.*$', '' }) -join "`n") }
    $ovl2 = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\overlay2.asm') -Raw)
    $regeom = [regex]::Match($ovl2, '(?ms)^win_regeom:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $regeom) { throw "src\overlay2.asm : win_regeom not found as a top-level label" }
    if ($regeom -match '\bWIN_(INK|PAPER|ATTR|ATTRINV)\b|\bwindows_init\b|\bwin_attr_resolve\b|\bpair_get\b') {
        throw "src\overlay2.asm : win_regeom reaches window style - a GFX 18 width switch keeps MODE, INK, PAPER and the cached pairs"
    }
    if ($regeom -notmatch 'ld\s+bc,\s*WIN_FLAGS\b') {
        throw "src\overlay2.asm : win_regeom must ldir with bc = WIN_FLAGS - the geometry reset must copy only offsets 0-5 and store only WIN_LINES"
    }
    $hlStores = [regex]::Matches($regeom, 'ld\s+\(hl\),')
    if ($hlStores.Count -ne 1) {
        throw "src\overlay2.asm : win_regeom has $($hlStores.Count) (hl) store(s), expected 1 - the geometry reset must copy only offsets 0-5 and store only WIN_LINES"
    }
    $hgfx = [regex]::Match($ovl2, '(?ms)^h_gfx:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $hgfx) { throw "src\overlay2.asm : h_gfx not found as a top-level label" }
    if ($hgfx -notmatch 'call\s+tm_width_core\b' -or $hgfx -notmatch 'jp\s+win_regeom\b' -or $hgfx -match '\btm_width_apply\b') {
        throw "src\overlay2.asm : h_gfx must call tm_width_core then jp win_regeom, never tm_width_apply - GFX 18 must take the keep-style path"
    }
    $tm = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\tilemap.asm') -Raw)
    $txt = [regex]::Match($tm, '(?ms)^txt_init:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $txt) { throw "src\tilemap.asm : txt_init not found as a top-level label" }
    if ($txt -notmatch 'jp\s+tm_width_apply\b') {
        throw "src\tilemap.asm : txt_init must tail-call tm_width_apply - boot and fatal() take the default clean slate, not the keep-style path"
    }
    "width switch: win_regeom leaves style alone (single WIN_FLAGS copy, one LINES store), h_gfx's GFX 18 takes tm_width_core+win_regeom, txt_init keeps the default clean slate"
}

# Every source assembled into the interpreter: src\ recursed (main.asm
# INCLUDEs src\audio\), .asm and .inc, without src\intro (the launcher).
function Get-InterpreterSources {
    Get-ChildItem (Join-Path $root 'src') -Recurse -File -Include *.asm, *.inc |
        Where-Object { $_.FullName -notlike (Join-Path $root 'src\intro\*') }
}

# WARNING when build\nextdaad.nex is older than an interpreter source: an
# emitted-byte check would be testing stale bytes.
function Write-NexStaleWarning([string]$what) {
    $nexT = (Get-Item -LiteralPath "$root\build\nextdaad.nex").LastWriteTimeUtc
    $newer = @(Get-InterpreterSources | Where-Object { $_.LastWriteTimeUtc -gt $nexT })
    if ($newer.Count) { "WARNING: build\nextdaad.nex is older than $($newer[0].FullName.Substring($root.Length + 1)) ($($newer.Count) source(s)) - $what checks stale bytes (run .\build.ps1)" }
}

# partBanksMax boot scan (overlay1): call site, open sequence and name template
# as switch_to_part, skip/close/loop wiring, ddbName restore on the only exit,
# and esx_fchdir reachable only from the boot DDB load.
function Assert-PartBanksScan {
    function Strip-AsmComments([string]$t) { return (($t -split "`n" | ForEach-Object { $_ -replace ';.*$', '' }) -join "`n") }
    $main = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\main.asm') -Raw)
    $calls = [regex]::Matches($main, 'call\s+part_banks_scan\b')
    if ($calls.Count -ne 1) { throw "src\main.asm : $($calls.Count) call(s) to part_banks_scan, expected 1 in the boot sequence" }
    if ($main -notmatch '(?ms)call\s+xbn_api_init\s+ld\s+a,\s*OVL1_PAGE\s+call\s+ovl_map_page\s+call\s+part_banks_scan\s+call\s+aud_boot_probe\b') {
        throw "src\main.asm : part_banks_scan must be called right after the boot OVL1_PAGE map and before aud_boot_probe (which can claim AYS banks)"
    }
    if ($main -notmatch '(?ms)^pool_c_need:') { throw "src\main.asm : pool_c_need must be resident - t2_claim, switch_to_part's .probe (overlay0) and part_banks_scan (overlay1) all call it" }
    $ovl0 = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\overlay0.asm') -Raw)
    $ovl1 = Strip-AsmComments (Get-Content -LiteralPath (Join-Path $root 'src\overlay1.asm') -Raw)
    $body = [regex]::Match($ovl1, '(?ms)^part_banks_scan:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $body) { throw "src\overlay1.asm : part_banks_scan not found (or nothing follows it)" }
    $sw = [regex]::Match($ovl0, '(?ms)^switch_to_part:.*?(?=^[A-Za-z_][A-Za-z0-9_]*:)').Value
    if (-not $sw) { throw "src\overlay0.asm : switch_to_part not found" }
    $open = 'call\s+esx_getsetdrv\s+jr\s+c,\s*(?<gd>\.\w+)\s+ld\s+ix,\s*ddbName\s+ld\s+b,\s*ESX_MODE_READ\s+call\s+esx_fopen\s+jr\s+c,\s*(?<op>\.\w+)'
    if ($sw -notmatch ('(?ms)call\s+xpart_build_name\s+' + $open)) { throw "src\overlay0.asm : switch_to_part's open sequence changed - re-check part_banks_scan against it, then update Assert-PartBanksScan" }
    $m = [regex]::Match($body, '(?ms)ld\s+hl,\s*pbsName\s+ld\s+de,\s*ddbName\s+ld\s+bc,\s*10\s+ldir\s+add\s+a,\s*''0''\s+ld\s+\(ddbName\+4\),\s*a\s+' + $open + '\s+push\s+af\s+ld\s+ix,\s*aysHdr\s+call\s+esx_fstat\s+jr\s+c,\s*(?<fs>\.\w+)')
    if (-not $m.Success) { throw "src\overlay1.asm : part_banks_scan must build GAMEn.DDB in ddbName, open it exactly as switch_to_part does, push the handle and esx_fstat into aysHdr" }
    if ($ovl0 -notmatch '\.tpl:\s+db\s+"GAME\?\.DDB",\s*0\s' -or $ovl0 -notmatch '\.gameddb:\s+db\s+"GAME\.DDB",\s*0,\s*0\s') { throw "src\overlay0.asm : xpart_build_name's templates changed - pbsName must match them" }
    if ($ovl1 -notmatch 'pbsName:\s+db\s+"GAME\?\.DDB",\s*0,\s*0\s') { throw "src\overlay1.asm : pbsName must be xpart_build_name's template plus a spare NUL" }
    # .close pops the handle and closes, falling into .next, which pops the part and loops to 9
    $tail = [regex]::Match($body, '(?m)^(?<cl>\.\w+):\s+pop\s+af\s+call\s+esx_fclose\s+(?<nx>\.\w+):\s+pop\s+af\s+inc\s+a\s+cp\s+10\s+jr\s+c,\s*(?<lp>\.\w+)')
    if (-not $tail.Success) { throw "src\overlay1.asm : part_banks_scan's close/next/loop tail changed" }
    $nx = $tail.Groups['nx'].Value; $cl = $tail.Groups['cl'].Value; $lp = $tail.Groups['lp'].Value
    if ($body -notmatch ('(?m)^' + [regex]::Escape($lp) + ':\s+push\s+af\b')) { throw "src\overlay1.asm : part_banks_scan's loop label must push the part number first" }
    if ($m.Groups['gd'].Value -ne $nx -or $m.Groups['op'].Value -ne $nx) { throw "src\overlay1.asm : part_banks_scan's esx_getsetdrv/esx_fopen failures must go to $nx (next part), not abort the scan" }
    if ($m.Groups['fs'].Value -ne $cl) { throw "src\overlay1.asm : part_banks_scan's esx_fstat failure must go to $cl (close the handle)" }
    foreach ($need in @('call\s+pool_c_need', 'ld\s+\(partBanksMax\),\s*a')) {
        if ($body -notmatch $need) { throw "src\overlay1.asm : part_banks_scan lacks $need" }
    }
    $rs = [regex]::Match($body, '(?ms)ld\s+hl,\s*pbsName\+5\s+ld\s+de,\s*ddbName\+4\s+ld\s+bc,\s*6\s+ldir\s+ret\s*\z')
    if (-not $rs.Success) { throw "src\overlay1.asm : part_banks_scan must end by writing .DDB,0,0 to ddbName+4 so ddbName reads GAME.DDB" }
    if ($body.Substring(0, $rs.Index) -match '\b(ret|reti|retn|jp)\b') { throw "src\overlay1.asm : part_banks_scan has an exit before the ddbName restore" }
    foreach ($f in Get-InterpreterSources) {
        $rel = $f.FullName.Substring($root.Length + 1)
        $t = Strip-AsmComments (Get-Content -LiteralPath $f.FullName -Raw)
        $cur = ''
        foreach ($line in ($t -split "`n")) {
            if ($line -match '^([A-Za-z_][A-Za-z0-9_]*):') { $cur = $Matches[1] }
            if ($line -match '\b(call|jp|jr)\s+(\w+,\s*)?esx_fchdir\b' -and $cur -notin @('ddb_load_boot', 'ddb_load_debug_fallback')) {
                throw "$rel : $cur reaches esx_fchdir - only the boot DDB load may change the folder parts are opened from"
            }
            if ($line -match '\bESX_F_CHDIR\b' -and $line -notmatch '\bequ\b' -and $cur -ne 'esx_fchdir') {
                throw "$rel : $cur issues ESX_F_CHDIR directly - only esx_fchdir may"
            }
        }
    }
    "part banks scan: boot call after the OVL1 map before aud_boot_probe, pool_c_need resident, switch_to_part's open and template, getsetdrv/fopen fail -> next part, fstat fail -> close, no exit before the ddbName restore, chdir only from the boot DDB load"
}

# Allocator census: every bank_alloc / bank_alloc_long call site, keyed by
# file and enclosing label, with its lifetime class. A claim that survives a
# part switch (long-lived) must take bank_alloc_long, or it can hold a pool C
# bank the next part needs and the switch is refused. A new site fails until
# classified here.
function Assert-BankAllocCensus {
    $want = @{
        'src\overlay0.asm|ext_xmes'        = @(1, 'freed-by-switch')  # XMES bank, xms_part_reset
        'src\overlay2.asm|gfx_bank_get'    = @(1, 'freed-by-switch')  # picture cache
        'src\sprites.asm|spr_bank_get'     = @(1, 'freed-by-switch')  # sprite sets
        'src\overlay2.asm|font_load'       = @(1, 'transient')        # font scratch
        'src\video.asm|nxv2_open_body'     = @(4, 'transient')        # video ring
        'src\video.asm|nxb_ops_setup'      = @(2, 'transient')        # NXB ops banks
        'src\overlay1.asm|bank_selftest_o' = @(4, 'transient')        # DEBUG allocator self-test
        'src\overlay0.asm|xbn_boot_load'   = @(1, 'boot-only')        # GAME.XBN, first claim at boot
        'src\overlay1.asm|aud_banks_claim' = @(1, 'long-lived')       # AYS stream, kept until the next song
    }
    $seen = @{}
    foreach ($f in Get-InterpreterSources) {
        $rel = $f.FullName.Substring($root.Length + 1)
        $cur = ''; $ln = 0
        foreach ($raw in (Get-Content -LiteralPath $f.FullName)) {
            $ln++
            $line = $raw -replace ';.*$', ''
            if ($line -match '^([A-Za-z_][A-Za-z0-9_]*):') { $cur = $Matches[1] }
            if ($line -notmatch '\bbank_alloc') { continue }
            if ($line -match '^(bank_alloc|bank_alloc_long):') { continue }
            if ($rel -eq 'src\main.asm' -and $cur -eq 'bank_alloc_long' -and $line -match '^\s+jr\s+bank_alloc\.ent\s*$') { continue }
            $m = [regex]::Match($line, '^\s+(call|jp|jr)\s+(\w+,\s*)?(bank_alloc(?:_long)?)\s*$')
            if (-not $m.Success) { throw "${rel}:$ln : bank_alloc referenced other than by a call, jp or jr - the census cannot classify it: $($raw.Trim())" }
            $key = "$rel|$cur"
            if (-not $want.ContainsKey($key)) { throw "${rel}:$ln : unlisted allocator site in $(if ($cur) { $cur } else { '(no label)' }) - classify it in Assert-BankAllocCensus (freed-by-switch, transient, boot-only, long-lived)" }
            $entry = $m.Groups[3].Value
            $long = $want[$key][1] -eq 'long-lived'
            if ($long -and $entry -ne 'bank_alloc_long') { throw "${rel}:$ln : $cur is long-lived and must call bank_alloc_long - it survives a part switch" }
            if (-not $long -and $entry -ne 'bank_alloc') { throw "${rel}:$ln : $cur is $($want[$key][1]) and must call bank_alloc - bank_alloc_long is for claims that survive a part switch" }
            if (-not $seen.ContainsKey($key)) { $seen[$key] = @() }
            $seen[$key] += "${rel}:$ln"
        }
    }
    foreach ($key in $want.Keys) {
        $n = if ($seen.ContainsKey($key)) { $seen[$key].Count } else { 0 }
        if ($n -ne $want[$key][0]) {
            $at = if ($n) { ' at ' + ($seen[$key] -join ', ') } else { '' }
            throw "$($key -replace '\|', ' : ') has $n allocator call(s)$at, expected $($want[$key][0]) - reclassify in Assert-BankAllocCensus"
        }
    }
    # Direct bankTable writers: BT_* used other than in a compare or its definition
    # must sit in a known writer, or it can take a pool C bank behind the allocator.
    # vid_spa_scr_alloc / _free: the sparse third screen, banks 48-107 only (never pool C).
    $writers = @('bank_table_init', 'bank_alloc', 'bank_free', 't2_claim', 'aud_banks_claim', 'aud_sfx_init',
                 'vid_spa_scr_alloc', 'vid_spa_scr_free')
    foreach ($f in Get-InterpreterSources) {
        $rel = $f.FullName.Substring($root.Length + 1)
        $cur = ''; $ln = 0
        foreach ($raw in (Get-Content -LiteralPath $f.FullName)) {
            $ln++
            $line = $raw -replace ';.*$', ''
            if ($line -match '^([A-Za-z_][A-Za-z0-9_]*):') { $cur = $Matches[1] }
            if ($line -notmatch '\bBT_(USED|FREE|RESERVED)\b' -or $line -match '^\s*cp\s' -or $line -match '\bequ\b') { continue }
            if ($cur -notin $writers) { throw "${rel}:$ln : $(if ($cur) { $cur } else { '(no label)' }) writes a BT_* value outside the known bankTable writers ($($writers -join ', ')) - route it through bank_alloc or list it in Assert-BankAllocCensus: $($raw.Trim())" }
        }
    }
    $total = ($want.Values | ForEach-Object { $_[0] } | Measure-Object -Sum).Sum
    "allocator census: $total sites in $($want.Count) routines classified; the long-lived AYS stream takes bank_alloc_long; BT_* writes only in $($writers.Count) known routines"
}

function Assert-KitAudioDocs {
    # Stereo SFX Task 7: the kit audio page documents stereo, subs 17-20
    # and the 15625 Hz recommendation, and carries no 16000 rate.
    $t = [IO.File]::ReadAllText("$root\authoring-kit\docs\audio.html")
    foreach ($need in 'SFX n 17', 'SFX n 18', 'SFX n 19', 'SFX n 20', 'stereo', '15625') {
        if (-not $t.Contains($need)) { throw "KITAUDIO: audio.html lacks '$need'" }
    }
    if ($t.Contains('16000')) { throw "KITAUDIO: audio.html still mentions 16000" }
    "KITAUDIO: audio.html documents SFX n 17-20, stereo and 15625 Hz, no 16000 Hz"
}

if (Test-StepRun 'bt-source-asserts') {
    Assert-TranspConstantsInSync
    Assert-KitAudioDocs
    Assert-PalColourDodge
    Assert-LayerOrderReset
    Assert-RestartLeavesSprites
    Assert-CycleStopSites
    Assert-CursorStateWriters
    Assert-PaletteWriterCensus
    Assert-WidthSwitchKeepsStyle
    Assert-PartBanksScan
    Assert-BankAllocCensus
    Complete-Step 'bt-source-asserts'
}

# Proves the PNG-to-transparency chain end to end (tests\art\pngchain.py
# has the full why): a paletted PNG with the transparent colour in the
# reserved slot must survive gfx2next with its palette index intact.
if (Test-StepRun 'bt-pngchain') {
    & python "$PSScriptRoot\art\pngchain.py"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\pngchain.py failed - the PNG-to-transparency chain is broken" }
    Complete-Step 'bt-pngchain'
}

# tools\vidtools\ (videnc.exe + vidtune.exe) is a PyInstaller bundle that
# FREEZES the encoder source in; a stale bundle has silently shipped
# old-encoder bytes twice.
# tests\check_frozen_exes.py diffs each bundle against the working tree:
# exit 1 = stale, exit 2 = not verified (missing, LFS pointer, unreadable,
# or host Python minor version differs from the bundle's).
if (Test-StepRun 'bt-frozen-exes') {
    & python "$PSScriptRoot\check_frozen_exes.py"
    if ($LASTEXITCODE -eq 1) { throw "tests\check_frozen_exes.py failed - a frozen kit exe is stale, rebuild with scripts\build-vidtools.ps1" }
    if ($LASTEXITCODE -ne 0) { throw "tests\check_frozen_exes.py could not verify the frozen kit exes - see its NOT VERIFIED lines" }
    Complete-Step 'bt-frozen-exes'
}

function Assert-ManualFresh {
    # authoring-kit\docs is GENERATED and SHIPPED. A .md edited without
    # regenerating ships stale HTML to authors - the same silent-staleness
    # failure the frozen .exe files had. Fail loudly instead.
    $src = Join-Path $root 'manual'
    if (-not (Test-Path $src)) { return }
    $out = Join-Path $root 'authoring-kit\docs'
    foreach ($md in Get-ChildItem $src -Recurse -Filter *.md) {
        $rel = $md.FullName.Substring($src.Length + 1) -replace '\.md$', '.html'
        $html = Join-Path $out $rel
        if (-not (Test-Path $html)) {
            throw "manual: $rel has no generated HTML - run .\build.ps1 -Kit (or python scripts\build_manual.py)"
        }
        if ((Get-Item $html).LastWriteTime -lt $md.LastWriteTime) {
            throw "manual: $($md.Name) is newer than its generated HTML - run .\build.ps1 -Kit before committing"
        }
    }
}

function Assert-ManualIndexed {
    # A page nobody links to is a page nobody reads. Every document must
    # be reachable from the index. Checked one way only (document -> index),
    # so the index may name a document that does not exist yet during the
    # build-out; the reverse would block incremental work.
    $src = Join-Path $root 'manual'
    if (-not (Test-Path $src)) { return }
    $indexPath = Join-Path $src 'getting-started.md'
    if (-not (Test-Path $indexPath)) { throw "manual: no getting-started.md" }
    $index = Get-Content $indexPath -Raw
    foreach ($md in Get-ChildItem $src -Recurse -Filter *.md) {
        if ($md.Name -eq 'getting-started.md') { continue }
        # A moved-page stub keeps an old address working; the index links its new home.
        if ((Get-Content -LiteralPath $md.FullName -Raw) -match '(?m)^This page has moved') { continue }
        $rel = ($md.FullName.Substring($src.Length + 1) -replace '\\', '/')
        if ($index -notmatch [regex]::Escape($rel)) {
            throw "manual: $rel is not linked from getting-started.md - add it or nobody will find it"
        }
    }
}

if (Test-StepRun 'bt-manual') {
    Assert-ManualFresh
    Assert-ManualIndexed
    if (Test-Path (Join-Path $root 'manual')) {
        & python "$PSScriptRoot\manual_facts.py"
        if ($LASTEXITCODE -ne 0) { throw "tests\manual_facts.py failed - the manual contradicts the source" }
    }
    Complete-Step 'bt-manual'
}

# The DMA contracts, checked against the EMITTED BYTES of the current
# build\nextdaad.nex: the video kernels' arm shapes (tests\dma_contract.py)
# and the picture and scroll blits, executed on a host model of the
# blitter (tests\ddma_contract.py). This runs on every invocation, not
# behind a switch: these routines carry every picture, clear and scroll,
# and have been broken before by edits that assembled perfectly clean.
if ((Test-Path "$root\build\nextdaad.nex") -and (Test-Path "$root\build\nextdaad.sld")) {
    Write-NexStaleWarning 'the DMA contract checks'
    if (Test-StepRun 'bt-dma-contract') {
        & python "$PSScriptRoot\dma_contract.py"
        if ($LASTEXITCODE -ne 0) { throw "tests\dma_contract.py failed - a video DMA kernel is mis-emitted, do not run this build on hardware" }
        & python "$PSScriptRoot\ddma_contract.py"
        if ($LASTEXITCODE -ne 0) { throw "tests\ddma_contract.py failed - a blitter program is mis-emitted, do not run this build on hardware" }
        # Raw direct video reader on the host model; old video hot paths against the baseline images.
        # A skipped guard leaves the step unstamped, as a skipped check does elsewhere here.
        & python "$PSScriptRoot\vidraw_contract.py"
        if ($LASTEXITCODE -ne 0) { throw "tests\vidraw_contract.py failed - the raw video reader is mis-emitted, do not run this build on hardware" }
        $vrSld = "$root\build\nextdaad.sld"
        $vrVariant = if (Select-String -Path $vrSld -Pattern '\|dbgNoBank$' -Quiet) { 'debug' } else { 'release' }
        if (Select-String -Path $vrSld -Pattern '\|nxbQuietImage$' -Quiet) {
            "WARNING: build\nextdaad.nex is a -BenchQuiet image (no baseline) - old video path guard SKIPPED"
        }
        elseif (-not (Test-Path "$root\tests\out\vidraw-base\$vrVariant.nex")) {
            "WARNING: no tests\out\vidraw-base\$vrVariant.nex - old video path guard SKIPPED"
        }
        else {
            & python "$PSScriptRoot\vidraw_oldpaths.py" --variant $vrVariant
            if ($LASTEXITCODE -ne 0) { throw "tests\vidraw_oldpaths.py failed - an old video hot path changed its bytes" }
            Complete-Step 'bt-dma-contract'
        }
    }
}
else {
    "WARNING: no build\nextdaad.nex + .sld - DMA contract checks SKIPPED (run .\build.ps1 first)"
}

# Core 3.03.03 floor host checks: NRGET encoding, boot gate, CSpect launch wiring.
if (Test-StepRun 'bt-core-floor') {
    & python "$PSScriptRoot\core_floor_check.py"
    if ($LASTEXITCODE -ne 0) { throw "tests\core_floor_check.py failed - see its FAIL lines" }
    Complete-Step 'bt-core-floor'
}

# bank_alloc / bank_alloc_long executed from the emitted resident bytes over
# random bank tables: with partBanksMax 0 both hand out the same bank and
# leave the same table; with 1-4 the long entry skips banks 20..19+n only.
# Stack balanced on every return; an opcode that writes D or E is a named
# failure. Tiny Z80 model: an unknown opcode fails, so a rewrite of the
# allocator must extend it.
function Assert-BankAllocLongExec {
    $sym = @{}
    foreach ($l in (Get-Content -LiteralPath "$root\build\nextdaad.sld")) {
        $p = $l -split '\|'
        if ($p.Count -ge 8 -and $p[6] -in @('D', 'F')) { $sym[$p[7]] = @([int]$p[4], [int]$p[5]) }
    }
    foreach ($s in @('bank_alloc', 'bank_alloc_long', 'bankTable', 'partBanksMax')) {
        if (-not $sym.ContainsKey($s) -or $sym[$s][0] -notin @(4, 5)) { throw "build\nextdaad.sld : $s is not in resident pages 4-5" }
    }
    Write-NexStaleWarning 'the bank_alloc_long exec check'
    $nex = [IO.File]::ReadAllBytes("$root\build\nextdaad.nex")
    if ($nex[10] -ne 0) { throw "build\nextdaad.nex : header byte 10 (loading screens) is $($nex[10]), the reader assumes 0 - a palette or screen block would shift the bank offsets; extend Assert-BankAllocLongExec" }
    $order = @(5, 2, 0, 1, 3, 4) + (6..111)
    $present = @($order | Where-Object { $nex[18 + $_] })
    $off = 512 + 16384 * [array]::IndexOf($present, 2)
    $img = New-Object byte[] 65536
    [array]::Copy($nex, $off, $img, 0x8000, 16384)
    $free = $sym['BT_FREE'][1]; $used = $sym['BT_USED'][1]
    $tab = $sym['bankTable'][1]; $pbm = $sym['partBanksMax'][1]
    # D/E writers: ld/inc/dec/pop de, ld d|e,r, ex de,hl, exx; ED: Z80N DE
    # shifts, mul, add de, in d|e, ld de,(nn), ldws, ldi/ldd/ldix families
    $deOps = @(0x11, 0x13, 0x14, 0x15, 0x16, 0x1B, 0x1C, 0x1D, 0x1E, 0xD1, 0xD9, 0xEB) + (0x50..0x5F)
    $deOpsEd = @(0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x30, 0x32, 0x35, 0x50, 0x58, 0x5B, 0xA0, 0xA4, 0xA5, 0xA8, 0xAC, 0xB0, 0xB4, 0xB7, 0xB8, 0xBC)
    function Run-Alloc([byte[]]$m, [int]$entry) {
        $a = 0; $b = 0; $c = 0; $hl = 0; $zf = 0; $cf = 0; $sp = 0xBD00
        $sp -= 2; $m[$sp] = 1; $m[$sp + 1] = 0; $pc = $entry; $n = 0
        while ($pc -ne 1) {
            if (++$n -gt 5000) { throw "bank_alloc model: no return" }
            $op = $m[$pc]; $pc++
            if ($deOps -contains $op -or ($op -eq 0xED -and $deOpsEd -contains $m[$pc])) { throw ("bank_alloc model: opcode {0:X2} at {1:X4} writes DE - the contract never touches DE" -f $op, ($pc - 1)) }
            switch ($op) {
                0x3A { $a = $m[$m[$pc] + 256 * $m[$pc + 1]]; $pc += 2 }
                0x18 { $d = $m[$pc]; $pc++; $pc += $(if ($d -gt 127) { $d - 256 } else { $d }) }
                0xAF { $a = 0; $zf = 1; $cf = 0 }
                0xB7 { $zf = [int]($a -eq 0); $cf = 0 }
                0xF5 { $sp -= 2; $m[$sp + 1] = $a; $m[$sp] = 0x40 * $zf + $cf }
                0xF1 { $a = $m[$sp + 1]; $zf = [int](($m[$sp] -band 0x40) -ne 0); $cf = $m[$sp] -band 1; $sp += 2 }
                0xC1 { $c = $m[$sp]; $b = $m[$sp + 1]; $sp += 2 }
                0xC9 { $pc = $m[$sp] + 256 * $m[$sp + 1]; $sp += 2 }
                0xCD { $t = $m[$pc] + 256 * $m[$pc + 1]; $pc += 2; $sp -= 2; $m[$sp] = $pc -band 255; $m[$sp + 1] = $pc -shr 8; $pc = $t }
                0x21 { $hl = $m[$pc] + 256 * $m[$pc + 1]; $pc += 2 }
                0x01 { $c = $m[$pc]; $b = $m[$pc + 1]; $pc += 2 }
                { $_ -in 0x28, 0x30 } { $d = $m[$pc]; $pc++; $go = if ($op -eq 0x28) { $zf } else { 1 - $cf }; if ($go) { $pc += $(if ($d -gt 127) { $d - 256 } else { $d }) } }
                0x10 { $d = $m[$pc]; $pc++; $b = ($b - 1) -band 255; if ($b) { $pc += $(if ($d -gt 127) { $d - 256 } else { $d }) } }
                0x4F { $c = $a }
                0x47 { $b = $a }
                0x79 { $a = $c }
                0x7E { if ($hl -lt $tab -or $hl -ge $tab + 112) { throw ("bank_alloc model: scan read {0:X4}, outside bankTable" -f $hl) }; $a = $m[$hl] }
                0xC6 { $r = $a + $m[$pc]; $pc++; $cf = [int]($r -gt 255); $a = $r -band 255; $zf = [int]($a -eq 0) }
                0xFE { $v = $m[$pc]; $pc++; $cf = [int]($a -lt $v); $zf = [int]($a -eq $v) }
                0x23 { $hl = ($hl + 1) -band 0xFFFF }
                0x0C { $c = ($c + 1) -band 255; $zf = [int]($c -eq 0) }
                0x37 { $cf = 1 }
                0x36 { if ($hl -lt $tab -or $hl -ge $tab + 112) { throw ("bank_alloc model: write to {0:X4}, outside bankTable" -f $hl) }; $m[$hl] = $m[$pc]; $pc++ }
                0xED {
                    $op2 = $m[$pc]; $pc++
                    if ($op2 -eq 0x44) { $cf = [int]($a -ne 0); $a = (256 - $a) -band 255; $zf = [int]($a -eq 0) }
                    elseif ($op2 -eq 0x31) { $hl = ($hl + $a) -band 0xFFFF; $cf = 0 }
                    else { throw ("bank_alloc model: unknown opcode ED {0:X2} at {1:X4} - extend the model and re-verify" -f $op2, ($pc - 2)) }
                }
                default { throw ("bank_alloc model: unknown opcode {0:X2} at {1:X4} - extend the model and re-verify" -f $op, ($pc - 1)) }
            }
        }
        if ($sp -ne 0xBD00) { throw "bank_alloc model: stack unbalanced" }
        return @($a, $cf)
    }
    $rng = New-Object Random 20261029
    $cases = 0
    $resv = $sym['BT_RESERVED'][1]
    for ($i = 0; $i -lt 100; $i++) {
        $pf = @(0.0, 0.9, 1.0, 1.0)[$i % 4]          # share of banks outside pool C not free
        $t0 = New-Object byte[] 112
        for ($k = 0; $k -lt 112; $k++) {
            $inC = $k -ge 20 -and $k -le 23
            $t0[$k] = if ($inC) { @($free, $used, $resv)[$rng.Next(3)] } elseif ($rng.NextDouble() -lt $pf) { @($used, $resv)[$rng.Next(2)] } else { $free }
        }
        foreach ($skip in 0..4) {
            $ref = @{}
            foreach ($e in @('bank_alloc', 'bank_alloc_long')) {
                $m = [byte[]]$img.Clone()
                [array]::Copy($t0, 0, $m, $tab, 112)
                $m[$pbm] = $skip
                $r = Run-Alloc $m $sym[$e][1]
                $sk = if ($e -eq 'bank_alloc_long') { $skip } else { 0 }
                $scan = @(0..19) + @(24..111)
                if ($sk -lt 4) { $scan += @((20 + $sk)..23) }
                $want = -1
                foreach ($k in $scan) { if ($t0[$k] -eq $free) { $want = $k; break } }
                $after = New-Object byte[] 112
                [array]::Copy($m, $tab, $after, 0, 112)
                if ($want -lt 0) {
                    if ($r[1] -ne 1) { throw "$e (partBanksMax $skip, case $i): returned bank $($r[0]) with nothing it may take free" }
                    for ($k = 0; $k -lt 112; $k++) { if ($after[$k] -ne $t0[$k]) { throw "$e (partBanksMax $skip, case $i): failed claim changed bank $k" } }
                }
                else {
                    if ($r[1] -ne 0 -or $r[0] -ne $want) { throw "$e (partBanksMax $skip, case $i): got bank $($r[0]) CF $($r[1]), expected $want" }
                    for ($k = 0; $k -lt 112; $k++) { $x = if ($k -eq $want) { $used } else { $t0[$k] }; if ($after[$k] -ne $x) { throw "$e (partBanksMax $skip, case $i): bank $k left $($after[$k]), expected $x" } }
                }
                $ref[$e] = "$($r[0])/$($r[1])/" + [BitConverter]::ToString($after)
                $cases++
            }
            if ($skip -eq 0 -and $ref['bank_alloc'] -ne $ref['bank_alloc_long']) { throw "partBanksMax 0, case ${i}: bank_alloc_long differs from bank_alloc" }
        }
    }
    "bank_alloc_long exec: $cases emitted-byte runs; partBanksMax 0 matches bank_alloc exactly, 1-4 skip banks 20..19+n only, no DE writer, stack balanced"
}
if ((Test-Path "$root\build\nextdaad.nex") -and (Test-Path "$root\build\nextdaad.sld")) {
    if (Test-StepRun 'bt-bank-alloc-exec') { Assert-BankAllocLongExec; Complete-Step 'bt-bank-alloc-exec' }
}
else { "WARNING: no build\nextdaad.nex + .sld - bank_alloc_long exec check SKIPPED (run .\build.ps1 first)" }

if ($runFx) {
$condactsWork = Join-Path $root 'tests\out\condacts-work'
Remove-Item $condactsWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $condactsWork | Out-Null
Copy-Item "$PSScriptRoot\condacts.dsf" "$condactsWork\NDSUITE.DSF" -Force
Push-Location $condactsWork
try {
    & $ndrc @drcTarget EN NDSUITE.DSF NDSUITE.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (suite)" }
    Move-Item NDSUITE.DDB "$root\tests\out\condacts.ddb" -Force
    # condacts.dsf's check 72 always uses XMESSAGE, so ndrc always emits
    # 0.XMB here - no Test-Path guard (an absence would be a real
    # regression worth throwing on).
    Move-Item '0.XMB' "$root\tests\out\condacts.xmb" -Force
}
finally { Pop-Location }

$doallnestWork = Join-Path $root 'tests\out\doallnest-work'
Remove-Item $doallnestWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $doallnestWork | Out-Null
Copy-Item "$PSScriptRoot\doallnest.dsf" "$doallnestWork\NDNEST.DSF" -Force
Push-Location $doallnestWork
try {
    & $ndrc @drcTarget EN NDNEST.DSF NDNEST.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (doallnest)" }
    Move-Item NDNEST.DDB "$root\tests\out\doallnest.ddb" -Force
}
finally { Pop-Location }

# Every fixture DDB from here through -Palette's block compiles
# unconditionally on every run - no switch needed - so a DSF break is
# caught on a plain run; the named switch only stages the result as the
# active GAME.DDB. Not restated at each block below.
#
# Oversize fixture: proves DRC's ~49KB output (past the classic 31744-
# byte pointer ceiling) is reachable at NEXTDAAD's base-0 addressing.
# Only -BigDdb makes it the active GAME.DDB (sd\BIGDDB\). Boundary
# crossings are re-read out of the compiled DDB, not assumed from "it
# compiled".
$bigddbWork = Join-Path $root 'tests\out\bigddb-work'
Remove-Item $bigddbWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $bigddbWork | Out-Null
Copy-Item "$PSScriptRoot\bigddb.dsf" "$bigddbWork\NDBIG.DSF" -Force
Push-Location $bigddbWork
try {
    # No -auto-tokens: this is the builtin-table variant, and the one -DrcDiff
    # compares. bigddb-autotok is the per-game-table fixture.
    & $ndrc @drcTarget EN NDBIG.DSF NDBIG.DDB -v3
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (bigddb)" }
    Move-Item NDBIG.DDB "$root\tests\out\bigddb.ddb" -Force
}
finally { Pop-Location }
function Assert-BigDdb {
    # Both bigddb variants run this. Do not duplicate it: an assertion
    # added to one copy and not the other is how the variants drift.
    param([string]$Path, [string]$Label)
    $bytes = [System.IO.File]::ReadAllBytes($Path)
    $len = $bytes.Length
    $word = { param([int]$At) $bytes[$At] + 256 * $bytes[$At + 1] }
    if ($bytes[2] -ne 95) { throw "${Label}: magic byte is $($bytes[2]), expected 95" }
    if (($bytes[1] -band 0xF0) -ne 0xC0) {
        throw "${Label}: machine nibble is $('0x{0:X2}' -f ($bytes[1] -band 0xF0)), expected 0xC0 (NEXTDAAD) - compiled for the wrong target"
    }
    if (($bytes[1] -band 0x0F) -ne 0) {
        throw "${Label}: language nibble is $($bytes[1] -band 0x0F), expected 0 (EN) - the machine nibble must not have eaten the language half"
    }
    # 31744 is the classic ceiling; 65535 is the format's own, refused
    # by the interpreter with E2.
    if ($len -le 31744) {
        throw "${Label}: $len bytes - NOT past the 31744 classic ceiling, so it tests nothing. The text is token-compressed, so the .dsf must grow (or its --vocab widen) to move this."
    }
    if ($len -gt 65535) {
        throw "${Label}: $len bytes - past the 65535 format ceiling, which the interpreter refuses with E2. Shrink the .dsf."
    }
    # Header pointers are plain file offsets under the NEXTDAAD base-0
    # rebase, so each one must land inside the file.
    foreach ($h in 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30) {
        $v = & $word $h
        if ($v -ge $len) {
            throw "${Label}: header pointer at offset $h is $v, outside the $len-byte file - pointers are not plain file offsets"
        }
    }
    # The process list matters most of these: condact dispatch reads it
    # every turn.
    $proc = & $word 10; $loc = & $word 14; $msg = & $word 16; $con = & $word 20
    foreach ($t in @{n = 'process list'; v = $proc }, @{n = 'location table'; v = $loc },
        @{n = 'message table'; v = $msg }, @{n = 'connection table'; v = $con }) {
        if ($t.v -le 31744) {
            throw "${Label}: the $($t.n) is at $($t.v), inside the classic 31744 reach - the fixture is large but its tables are not past the boundary"
        }
    }
    # Both the lookup entry AND the text for message 254 must be past
    # 31744, or a screenshot only proves short messages work.
    $m254 = & $word ($msg + 2 * 254)
    $m254e = $msg + 2 * 254
    if ($m254e -le 31744) { throw "${Label}: message 254's lookup entry is at $m254e, inside the classic reach" }
    if ($m254 -le 31744) {
        throw "${Label}: message 254's TEXT is at $m254, inside the classic reach - the location texts are carrying the size instead of the messages. Lengthen the messages."
    }
    if ($bytes[5] -ne 255) { throw "${Label}: header message count is $($bytes[5]), expected 255 (the byte-wide maximum)" }
    # Asserted over all rooms, not just one, so no start-location
    # constant ends up shared with the generator.
    $locLo = 65536
    for ($i = 0; $i -lt $bytes[4]; $i++) {
        $v = & $word ($loc + 2 * $i)
        if ($v -lt $locLo) { $locLo = $v }
    }
    if ($locLo -le 31744) {
        throw "${Label}: the earliest location description is at $locLo, inside the classic 31744 reach - the room text on screen is not evidence of anything"
    }
    # Returns an object, not a bare length: a summary string emitted
    # here would join the return value into an array at the call site.
    return [pscustomobject]@{
        Len     = $len
        Summary = "${Label}: $len bytes, target C0 - process list @$proc, message table @$msg, MESSAGE 254 entry @$m254e text @$m254 (all past the 31744 classic ceiling)"
    }
}
$big = Assert-BigDdb "$root\tests\out\bigddb.ddb" 'bigddb'
$big.Summary
$bigLen = $big.Len

# Auto-tokens variant: a per-game table crushes the 103-word pool to 20745
# bytes, inside the classic reach, so this one uses a wider vocabulary.
# Generated with: python tests\bigddb-gen.py --dest tests\bigddb-autotok.dsf --vocab 1200
$bigTokWork = Join-Path $root 'tests\out\bigddb-autotok-work'
Remove-Item $bigTokWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $bigTokWork | Out-Null
Copy-Item "$PSScriptRoot\bigddb-autotok.dsf" "$bigTokWork\NDBIGT.DSF" -Force
Push-Location $bigTokWork
try {
    & $ndrc @drcTarget EN NDBIGT.DSF NDBIGT.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (bigddb-autotok)" }
    Move-Item NDBIGT.DDB "$root\tests\out\bigddb-autotok.ddb" -Force
}
finally { Pop-Location }
$bigTok = Assert-BigDdb "$root\tests\out\bigddb-autotok.ddb" 'bigddb-autotok'
$bigTok.Summary
$bigTokLen = $bigTok.Len

# GMODE graphics-gate fixture; only -GMode makes it active (sd\GMODE\).
$gmodegateWork = Join-Path $root 'tests\out\gmodegate-work'
Remove-Item $gmodegateWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $gmodegateWork | Out-Null
Copy-Item "$PSScriptRoot\gmodegate.dsf" "$gmodegateWork\NDGMODE.DSF" -Force
Push-Location $gmodegateWork
try {
    & $ndrc @drcTarget EN NDGMODE.DSF NDGMODE.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (gmodegate)" }
    Move-Item NDGMODE.DDB "$root\tests\out\gmodegate.ddb" -Force
}
finally { Pop-Location }

# AY characterization ladder fixture; only -AudLad makes it active (sd\AUDLAD\).
$audladWork = Join-Path $root 'tests\out\audlad-work'
Remove-Item $audladWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $audladWork | Out-Null
Copy-Item "$PSScriptRoot\audlad.dsf" "$audladWork\NDAUDLAD.DSF" -Force
Push-Location $audladWork
try {
    & $ndrc @drcTarget EN NDAUDLAD.DSF NDAUDLAD.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (audlad)" }
    Move-Item NDAUDLAD.DDB "$root\tests\out\audlad.ddb" -Force
}
finally { Pop-Location }

# Sampled-SFX DMA pre-emption fixture; only -SfxDi makes it active
# (sd\SFXDI\).
#
# THE COMPILED BYTES ARE ASSERTED, not assumed. This is a STIMULUS
# fixture - what the interpreter receives is the whole experiment - and
# DRC rewrites stimulus condacts silently: it multiplies every PAUSE by
# getBaseLength/DEFAULT_NOTE_DURAION (120/200 = 0.6 for ZX NEXT,
# drb.php:871-879 + 1509-1551), exactly as it rewrites out-of-range
# BEEPs into PAUSEs. So every number the experiment depends on is
# re-read out of the DDB here:
#   PAUSE 63 -> 38 frames (0.76 s), the two tone reference phases plus
#     the control leg's closing hold;
#   PAUSE 40 -> 24 frames (0.48 s), the four held renders - authored 40
#     precisely because 40 x 0.6 is exactly 24, with no rounding to
#     argue about;
#   the dense phase must arrive as TWENTY-FOUR contiguous DISPLAY 0
#     (48 bytes of 1C 00) and the accumulator as TWENTY contiguous
#     GFX 0 1 + GFX 0 0 pairs (120 bytes) - runs that cannot occur by
#     coincidence;
#   PICTURE 1 must be there at all, since a fixture that never loads
#     the card would prove nothing about the DMA pre-emption path.
# If any check fails the fixture no longer says what its comments say.
#
# EIGHT KEYPRESS BOUNDARIES stop the run so a symptom can be attributed
# to the phase that produced it. The wait is ANYKEY (opcode 24 = $18,
# ZERO parameters) - NOT "PAUSE 0": this fixture is compiled with no
# -v3, its header version byte is 2 (asserted below), and PAUSE 0 only
# means GETKEY under V3. Having no operand, ANYKEY is also immune to the
# duration rescaling that the PAUSE checks exist to catch.
# Each site is pinned by the condacts AROUND it (MES = 77 = $4D one
# param, PROCESS = 75 = $4B, PAUSE = $23, SFX = $12), never by a message
# number - DRC reallocates those whenever any string is edited:
#   8 x "MES <n> ANYKEY" total, and no more - the whole pause set;
#   1 x ANYKEY, MES, PAUSE 38   - the card-up boundary before phase 1/5;
#   2 x PAUSE 38, MES, ANYKEY   - the 1/5 boundary and the control
#                                 leg's closing hold;
#   2 x MES, ANYKEY, PROCESS 10 - the two boundaries that hand straight
#                                 into the shared burst;
#   1 x SFX 0 5, MES, MES, ANYKEY - the boundary after the final phase;
#   and, by offset from the three burst runs, the boundaries that close
#     phases 2/5, 3/5 and 4/5.
# The same offsets prove the NEGATIVE that matters more: nothing sits
# INSIDE a burst. The 24-DISPLAY and 20-pair runs are already asserted
# contiguous, and the four held renders are checked to be 4 bytes apart,
# so no pause can have fallen between them - each burst still runs at
# full speed, which is the load under test.
$sfxdiWork = Join-Path $root 'tests\out\sfxdi-work'
Remove-Item $sfxdiWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $sfxdiWork | Out-Null
Copy-Item "$PSScriptRoot\sfxdi.dsf" "$sfxdiWork\NDSFXDI.DSF" -Force
Push-Location $sfxdiWork
try {
    & $ndrc @drcTarget EN NDSFXDI.DSF NDSFXDI.DDB -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (sfxdi)" }
    Move-Item NDSFXDI.DDB "$root\tests\out\sfxdi.ddb" -Force
}
finally { Pop-Location }

# SD-streamed sampled-effect wire fixture; only -SfxLong makes it active
# (sd\SFXLONG\). -v3 like most fixtures here - sampled-SFX behaviour is
# unaffected by the header version.
#
# OUT OF TREE, for the same reason as l2holes/tileslack/fontsw above and
# by the same means: ndrc.exe is run by absolute path with the cwd set
# to tests\out\sfxlong-work, so nothing is written under tools\ -
# read-only working material git cannot restore.
$sfxLongWork = Join-Path $root 'tests\out\sfxlong-work'
Remove-Item $sfxLongWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $sfxLongWork | Out-Null
Copy-Item "$PSScriptRoot\sfxlong.dsf" "$sfxLongWork\NDSFXLNG.DSF" -Force
Push-Location $sfxLongWork
try {
    & $ndrc @drcTarget EN NDSFXLNG.DSF NDSFXLNG.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (sfxlong)" }
    Copy-Item NDSFXLNG.DDB "$root\tests\out\sfxlong.ddb" -Force
}
finally {
    Pop-Location
}

# Two-channel sampled-effect API fixture; only -Sfx2 makes it active
# (sd\SFX2\). Built out of tree for the same reason as sfxlong above.
# -v3 like most fixtures here - sampled-SFX behaviour is unaffected by
# the header version.
$sfx2Work = Join-Path $root 'tests\out\sfx2-work'
Remove-Item $sfx2Work -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $sfx2Work | Out-Null
Copy-Item "$PSScriptRoot\sfx2.dsf" "$sfx2Work\NDSFX2.DSF" -Force
Push-Location $sfx2Work
try {
    & $ndrc @drcTarget EN NDSFX2.DSF NDSFX2.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (sfx2)" }
    Copy-Item NDSFX2.DDB "$root\tests\out\sfx2.ddb" -Force
}
finally {
    Pop-Location
}

# Stereo sample / volume / pan fixture; only -SfxSt makes it active
# (sd\SFXST\). Built out of tree like sfx2 above.
$sfxStWork = Join-Path $root 'tests\out\sfxst-work'
Remove-Item $sfxStWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $sfxStWork | Out-Null
Copy-Item "$PSScriptRoot\sfxst.dsf" "$sfxStWork\NDSFXST.DSF" -Force
Push-Location $sfxStWork
try {
    & $ndrc @drcTarget EN NDSFXST.DSF NDSFXST.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (sfxst)" }
    Copy-Item NDSFXST.DDB "$root\tests\out\sfxst.ddb" -Force
}
finally {
    Pop-Location
}

# AYS stream register-loss fixture; only -AysReg makes it active
# (sd\AYSREG\).
$aysRegWork = Join-Path $root 'tests\out\aysreg-work'
Remove-Item $aysRegWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $aysRegWork | Out-Null
Copy-Item "$PSScriptRoot\aysreg.dsf" "$aysRegWork\NDAYSREG.DSF" -Force
Push-Location $aysRegWork
try {
    & $ndrc @drcTarget EN NDAYSREG.DSF NDAYSREG.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (aysreg)" }
    Copy-Item NDAYSREG.DDB "$root\tests\out\aysreg.ddb" -Force
}
finally {
    Pop-Location
}

# DRC debug-marker fixture: the ONLY fixture compiled via one
# --to-json pass then two --from-json passes (plain, and again with -d)
# so the second keeps the fake DEBUG condact instead of dropping it
# (drb.php:1114). No leg switch or staging - the experiment is the
# emitted bytes, asserted below; tests\debugflag.dsf's own header
# explains each of its three shapes, including the optional owner leg.
$debugflagWork = Join-Path $root 'tests\out\debugflag-work'
Remove-Item $debugflagWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $debugflagWork | Out-Null
Copy-Item "$PSScriptRoot\debugflag.dsf" "$debugflagWork\NDDBGF.DSF" -Force
Push-Location $debugflagWork
try {
    & $ndrc --to-json @drcTarget NDDBGF.DSF NDDBGF.json -v3
    if ($LASTEXITCODE -ne 0) { throw "ndrc --to-json failed (debugflag)" }
    & $ndrc --from-json @drcTarget EN NDDBGF.json NDDBGF.DDB -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc --from-json failed (debugflag)" }
    Move-Item NDDBGF.DDB "$root\tests\out\debugflag.ddb" -Force
    & $ndrc --from-json @drcTarget EN NDDBGF.json NDDBGF.DDB -d -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc --from-json -d failed (debugflag)" }
    Move-Item NDDBGF.DDB "$root\tests\out\debugflag-debug.ddb" -Force
}
finally { Pop-Location }

# Layer 2 transparency/punch-out fixture; only -L2Holes makes it active
# (sd\L2HOLES\).
#
# Out of tree like every block here. The .json is kept, not deleted,
# because the ruler verification below reads the compiled messages
# back out of it.
#
# No -v3, deliberately. The fixture's header version must stay 2 (asserted
# below); nothing here depends on a V3 condact, and a V3 header would
# change SYNONYM/attribute semantics under a fixture whose whole value is
# that exactly one thing moves.
$l2holesWork = Join-Path $root 'tests\out\l2holes-work'
Remove-Item $l2holesWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $l2holesWork | Out-Null
Copy-Item "$PSScriptRoot\l2holes.dsf" "$l2holesWork\NDL2HOLE.DSF" -Force
Push-Location $l2holesWork
try {
    & $ndrc @drcTarget EN NDL2HOLE.DSF NDL2HOLE.DDB --json -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (l2holes)" }
    Copy-Item NDL2HOLE.DDB "$root\tests\out\l2holes.ddb" -Force
}
finally {
    Pop-Location
}

# Positioned-picture (NX3) fixture; only -L2Pos/-L2PosWide make it active
# (sd\L2POS\). No -v3: no V3 condact is used. The .json is kept for the
# walk check in the staging block.
$l2posWork = Join-Path $root 'tests\out\l2pos-work'
Remove-Item $l2posWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $l2posWork | Out-Null
Copy-Item "$PSScriptRoot\l2pos.dsf" "$l2posWork\NDL2POS.DSF" -Force
Push-Location $l2posWork
try {
    & $ndrc @drcTarget EN NDL2POS.DSF NDL2POS.DDB --json -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (l2pos)" }
    Copy-Item NDL2POS.DDB "$root\tests\out\l2pos.ddb" -Force
}
finally {
    Pop-Location
}

# Transparent tilemap paper/layer order fixture; only -TmOver makes it
# active (sd\TMOVER\).
#
# OUT OF TREE, for the same reason as l2holes above and by the same
# means: ndrc.exe is run by absolute path with the cwd set to
# tests\out\tmover-work, so nothing is written under tools\ - read-only
# working material git cannot restore.
#
# No -v3, deliberately: the twelve PAUSE 0 holds are 256-frame timed
# pauses under V2 and would become GETKEY key-waits under V3, which
# the timed capture cannot drive. Same ruling as sfxdi.
$tmoverWork = Join-Path $root 'tests\out\tmover-work'
Remove-Item $tmoverWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $tmoverWork | Out-Null
Copy-Item "$PSScriptRoot\tmover.dsf" "$tmoverWork\NDTMOVR.DSF" -Force
Push-Location $tmoverWork
try {
    & $ndrc @drcTarget EN NDTMOVR.DSF NDTMOVR.DDB -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (tmover)" }
    Copy-Item NDTMOVR.DDB "$root\tests\out\tmover.ddb" -Force
}
finally {
    Pop-Location
}

# --tile-slack A/B fixture; only -TileSlack makes it active (sd\TILESLK\).
#
# OUT OF TREE, for the same reason as l2holes above and by the same means:
# ndrc.exe is run by absolute path with the cwd set to
# tests\out\tileslack-work, so nothing is written under tools\ - read-only
# working material git cannot restore.
#
# The .json is KEPT: the verification below reads the compiled verb table
# and messages back out of it, so an arm label that drifts away from the
# video number it plays is caught in the COMPILED bytes rather than by
# reading the DSF twice.
$tileSlackWork = Join-Path $root 'tests\out\tileslack-work'
Remove-Item $tileSlackWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $tileSlackWork | Out-Null
Copy-Item "$PSScriptRoot\tileslack.dsf" "$tileSlackWork\NDTILESL.DSF" -Force
Push-Location $tileSlackWork
try {
    & $ndrc @drcTarget EN NDTILESL.DSF NDTILESL.DDB --json -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (tileslack)" }
    Copy-Item NDTILESL.DDB "$root\tests\out\tileslack.ddb" -Force
}
finally {
    Pop-Location
}

# Font/pointer switching stimulus fixture. -FontSw is the leg switch
# that stages this DDB plus its numbered font/pointer assets into
# sd\FONTSW\ (see that switch's own block in the STAGING section below).
#
# OUT OF TREE, for the same reason as l2holes/tileslack above and by the
# same means: ndrc.exe is run by absolute path with the cwd set to
# tests\out\fontsw-work, so nothing is written under tools\ -
# read-only working material git cannot restore.
$fontswWork = Join-Path $root 'tests\out\fontsw-work'
Remove-Item $fontswWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $fontswWork | Out-Null
Copy-Item "$PSScriptRoot\fontsw.dsf" "$fontswWork\NDFONTSW.DSF" -Force
Push-Location $fontswWork
try {
    & $ndrc @drcTarget EN NDFONTSW.DSF NDFONTSW.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (fontsw)" }
    Copy-Item NDFONTSW.DDB "$root\tests\out\fontsw.ddb" -Force
}
finally {
    Pop-Location
}

# Sprite animation stimulus fixture. -Sprites is the leg switch that
# stages this DDB plus the .ANI sets and a picture into sd\SPRITES\ (see
# that switch's own block in the STAGING section below).
#
# OUT OF TREE, same reason and means as the blocks above: ndrc.exe is run
# by absolute path with the cwd set to tests\out\sprites-work.
$spritesWork = Join-Path $root 'tests\out\sprites-work'
Remove-Item $spritesWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $spritesWork | Out-Null
Copy-Item "$PSScriptRoot\sprites.dsf" "$spritesWork\NDSPRITE.DSF" -Force
Push-Location $spritesWork
try {
    & $ndrc @drcTarget EN NDSPRITE.DSF NDSPRITE.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (sprites)" }
    Copy-Item NDSPRITE.DDB "$root\tests\out\sprites.ddb" -Force
}
finally {
    Pop-Location
}

# tests\cycle.dsf: the GFX 9-12 stimulus fixture (colour cycling and the
# single-entry palette subs). Compiled on every run; its bytes are
# asserted below whether or not -Cycle is given. OUT OF TREE like the
# blocks above: ndrc.exe by absolute path, cwd tests\out\cycle-work.
$cycleWork = Join-Path $root 'tests\out\cycle-work'
Remove-Item $cycleWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $cycleWork | Out-Null
Copy-Item "$PSScriptRoot\cycle.dsf" "$cycleWork\NDCYCLE.DSF" -Force
Push-Location $cycleWork
try {
    & $ndrc @drcTarget EN NDCYCLE.DSF NDCYCLE.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (cycle)" }
    Copy-Item NDCYCLE.DDB "$root\tests\out\cycle.ddb" -Force
}
finally {
    Pop-Location
}

# tests\cursor.dsf: the GFX 22-26 parser cursor stimulus fixture.
# Compiled on every run; its bytes are asserted below whether or not
# -Cursor is given. OUT OF TREE like the blocks above.
$cursorWork = Join-Path $root 'tests\out\cursor-work'
Remove-Item $cursorWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $cursorWork | Out-Null
Copy-Item "$PSScriptRoot\cursor.dsf" "$cursorWork\NDCURSOR.DSF" -Force
Push-Location $cursorWork
try {
    & $ndrc @drcTarget EN NDCURSOR.DSF NDCURSOR.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (cursor)" }
    Copy-Item NDCURSOR.DDB "$root\tests\out\cursor.ddb" -Force
}
finally {
    Pop-Location
}

# tests\kblog.dsf: the typeahead lab. Compiled on every run;
# its bytes are asserted below whether or not -KbLog is given.
$kblogWork = Join-Path $root 'tests\out\kblog-work'
Remove-Item $kblogWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $kblogWork | Out-Null
Copy-Item "$PSScriptRoot\kblog.dsf" "$kblogWork\NDKBLOG.DSF" -Force
Push-Location $kblogWork
try {
    & $ndrc @drcTarget EN NDKBLOG.DSF NDKBLOG.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (kblog)" }
    Copy-Item NDKBLOG.DDB "$root\tests\out\kblog.ddb" -Force
}
finally {
    Pop-Location
}

# Sprites-under-audio fixture; -SprAud stages this DDB, four .ANI sets,
# a song and two WAVs into sd\SPRAUD\ (see that switch's block in the
# STAGING section).
$spraudWork = Join-Path $root 'tests\out\spraud-work'
Remove-Item $spraudWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $spraudWork | Out-Null
Copy-Item "$PSScriptRoot\spraud.dsf" "$spraudWork\NDSPRAUD.DSF" -Force
Push-Location $spraudWork
try {
    & $ndrc @drcTarget EN NDSPRAUD.DSF NDSPRAUD.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (spraud)" }
    Copy-Item NDSPRAUD.DDB "$root\tests\out\spraud.ddb" -Force
}
finally {
    Pop-Location
}

# 40-column tilemap mode fixture; -Txt40 is the leg switch that stages
# this DDB into sd\TXT40\ (see that switch's own block in the STAGING
# section below).
$txt40Work = Join-Path $root 'tests\out\txt40-work'
Remove-Item $txt40Work -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $txt40Work | Out-Null
Copy-Item "$PSScriptRoot\txt40.dsf" "$txt40Work\NDTXT40.DSF" -Force
Push-Location $txt40Work
try {
    & $ndrc @drcTarget EN NDTXT40.DSF NDTXT40.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (txt40)" }
    Copy-Item NDTXT40.DDB "$root\tests\out\txt40.ddb" -Force
}
finally {
    Pop-Location
}

# Accented-glyph fixture; -Accent stages the auto-tokens compile made
# below, not this one.
# tests\accents.dsf is Latin-1 ON PURPOSE - ndrc reads DSF text as
# Latin-1 and does the accent conversion itself (a UTF-8 source
# double-converts and the byte asserts below catch it).
$accentWork = Join-Path $root 'tests\out\accent-work'
Remove-Item $accentWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $accentWork | Out-Null
Copy-Item "$PSScriptRoot\accents.dsf" "$accentWork\NDACCENT.DSF" -Force
Push-Location $accentWork
try {
    # Builtin table on purpose: the byte assertions below read the compiled
    # accent triples, which a per-game token table splits across tokens.
    # The -Accent leg stages the auto-tokens compile made just below.
    & $ndrc @drcTarget EN NDACCENT.DSF NDACCENT.DDB -v3
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (accent)" }
    Copy-Item NDACCENT.DDB "$root\tests\out\accents.ddb" -Force
}
finally {
    Pop-Location
}
$accentBytesLength = (Get-Item "$root\tests\out\accents.ddb").Length

# Auto-tokens compile of the same source: what the kit ships and what
# the -Accent hardware leg boots. Not asserted byte by byte here.
$accentTokWork = Join-Path $root 'tests\out\accents-autotok-work'
Remove-Item $accentTokWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $accentTokWork | Out-Null
Copy-Item "$PSScriptRoot\accents.dsf" "$accentTokWork\NDACCENT.DSF" -Force
Push-Location $accentTokWork
try {
    & $ndrc @drcTarget EN NDACCENT.DSF NDACCENT.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (accents auto-tokens)" }
    Move-Item NDACCENT.DDB "$root\tests\out\accents-autotok.ddb" -Force
}
finally { Pop-Location }
$accentTokBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\accents-autotok.ddb")
if ($accentTokBytes[0] -ne 3) { throw "accents-autotok: DDB header version byte is $($accentTokBytes[0]), expected 3" }
if ($accentTokBytes.Length -ge $accentBytesLength) {
    throw "accents-autotok: $($accentTokBytes.Length) bytes is not smaller than the builtin compile ($accentBytesLength) - was -auto-tokens applied?"
}
if (($accentTokBytes[1] -band 0xF0) -ne 0xC0) { throw "accents-autotok: machine nibble is $('0x{0:X2}' -f ($accentTokBytes[1] -band 0xF0)), expected 0xC0 (NEXTDAAD)" }
# Header counts (objects, locations, user messages, system messages,
# processes) must match the builtin compile: a scoped-down second
# compile could otherwise pass for merely "smaller".
$accentBuiltinBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\accents.ddb")
$accentHdrFields = @('objects', 'locations', 'user messages', 'system messages', 'processes')
for ($i = 3; $i -le 7; $i++) {
    if ($accentTokBytes[$i] -ne $accentBuiltinBytes[$i]) {
        throw "accents-autotok: header field '$($accentHdrFields[$i - 3])' (byte $i) is $($accentTokBytes[$i]), builtin compile has $($accentBuiltinBytes[$i])"
    }
}
"accents-autotok: $($accentTokBytes.Length) bytes, V3, per-game token table (builtin compile is $accentBytesLength bytes)"

# 256-colour text stimulus fixture; -Palette makes it active. OUT OF
# TREE: ndrc.exe is run by absolute path with the cwd set to
# tests\out\palette-work, so nothing is written under tools\.
$paletteWork = Join-Path $root 'tests\out\palette-work'
Remove-Item $paletteWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $paletteWork | Out-Null
Copy-Item "$PSScriptRoot\palette.dsf" "$paletteWork\NDPAL.DSF" -Force
Push-Location $paletteWork
try {
    & $ndrc @drcTarget EN NDPAL.DSF NDPAL.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (palette)" }
    Copy-Item NDPAL.DDB "$root\tests\out\palette.ddb" -Force
}
finally {
    Pop-Location
}
}

function Find-ByteRuns {
    # Every start offset of $needle in $hay. Plain scan - the images
    # here are tens of KB, so nothing cleverer is warranted.
    param([byte[]]$hay, [byte[]]$needle)
    $hits = @()
    for ($i = 0; $i -le $hay.Length - $needle.Length; $i++) {
        $ok = $true
        for ($j = 0; $j -lt $needle.Length; $j++) {
            if ($hay[$i + $j] -ne $needle[$j]) { $ok = $false; break }
        }
        if ($ok) { $hits += $i }
    }
    return , $hits
}

function Find-MaskedRuns {
    # As Find-ByteRuns, but $null in $pattern matches any byte. Used by
    # the sfxdi ANYKEY checks below to anchor each keypress boundary on
    # its neighbouring condacts while leaving the MES message number - a
    # value DRC reallocates whenever any string in the DSF changes -
    # unconstrained.
    param([byte[]]$hay, [object[]]$pattern)
    $hits = @()
    for ($i = 0; $i -le $hay.Length - $pattern.Length; $i++) {
        $ok = $true
        for ($j = 0; $j -lt $pattern.Length; $j++) {
            if ($null -ne $pattern[$j] -and $hay[$i + $j] -ne $pattern[$j]) { $ok = $false; break }
        }
        if ($ok) { $hits += $i }
    }
    return , $hits
}

function Find-Bytes {
    # Boolean presence check on top of Find-ByteRuns. Not the same as a
    # bare 'if (Find-ByteRuns ...)': PowerShell collapses a one-element
    # array to the truthiness of that single element, so a hit at
    # offset 0 would read as $false. .Count -gt 0 sidesteps that.
    param([byte[]]$hay, [byte[]]$needle)
    return (Find-ByteRuns $hay $needle).Count -gt 0
}

function Assert-SfxRingLayout {
    # Stereo SFX Task 1: 2K DAC rings at $4000/$4800, level tables reserved
    # at $7C00-$7FFF, NR $84 bit 2 set (read-modify-write).
    param([byte[]]$nex)
    $inc = [System.IO.File]::ReadAllText("$root\src\nextdaad.inc")
    $want = [ordered]@{
        AUD_STAGE0 = 0x4000; AUD_STAGE2 = 0x4800
        AUD_STAGE_RING = 2048; AUD_STAGE2_RING = 2048
        SFX_TAB1_L = 0x7C00; SFX_TAB1_R = 0x7D00; SFX_TAB2_L = 0x7E00; SFX_TAB2_R = 0x7F00
    }
    foreach ($k in $want.Keys) {
        $m = [regex]::Match($inc, ('(?m)^' + $k + '\s+equ\s+(\$[0-9A-Fa-f]+|\d+)'))
        if (-not $m.Success) { throw "SFXRING: $k equate missing in nextdaad.inc" }
        $t = $m.Groups[1].Value
        $v = if ($t.StartsWith('$')) { [Convert]::ToInt32($t.Substring(1), 16) } else { [int]$t }
        if ($v -ne $want[$k]) { throw "SFXRING: $k is $v, expected $($want[$k])" }
    }
    # NRGET $84 / or 4 / nextreg $84,a (ED C7 84, or the harness call CD 84 nn)
    $hits = Find-ByteRuns $nex ([byte[]]@(0xF6, 0x04, 0xED, 0x92, 0x84))
    $ok = $false
    foreach ($h in $hits) {
        if ($h -lt 3) { continue }
        if (($nex[$h-3] -eq 0xED -and $nex[$h-2] -eq 0xC7 -and $nex[$h-1] -eq 0x84) -or
            ($nex[$h-3] -eq 0xCD -and $nex[$h-2] -eq 0x84)) { $ok = $true }
    }
    if (-not $ok) { throw "SFXRING: NR `$84 read-modify-write (or 4) not found in NEX" }
    "SFXRING: rings `$4000/`$4800 x 2048, tables `$7C00-`$7FFF, NR `$84 bit 2 RMW present"
}

function Read-SldSymbols {
    # name -> @(page, address) from build\nextdaad.sld; fails if the sld is
    # missing or older than build\nextdaad.nex.
    $sld = "$root\build\nextdaad.sld"; $nexp = "$root\build\nextdaad.nex"
    if (-not (Test-Path $sld)) { throw "build\nextdaad.sld missing (run .\build.ps1 first)" }
    if ((Test-Path $nexp) -and (Get-Item $sld).LastWriteTime -lt (Get-Item $nexp).LastWriteTime.AddSeconds(-5)) { throw "build\nextdaad.sld is older than build\nextdaad.nex (stale symbols)" }
    $sym = @{}
    foreach ($l in [IO.File]::ReadAllLines($sld)) {
        $p = $l -split '\|'
        if ($p.Count -ge 8 -and $p[6] -eq 'F') { $sym[$p[7]] = @([int]$p[4], [int]$p[5]) }
    }
    $sym
}

function Get-NexBankOffset {
    # File offset of 16K bank $bank in the NEX, or -1 if absent.
    param([byte[]]$nex, [int]$bank)
    if ($nex[10] -ne 0) { throw "NEX header byte 10 is $($nex[10]), the bank reader assumes 0" }
    $present = @((@(5, 2, 0, 1, 3, 4) + (6..111)) | Where-Object { $nex[18 + $_] })
    $i = [array]::IndexOf($present, $bank)
    if ($i -lt 0) { -1 } else { 512 + 16384 * $i }
}

function Assert-SfxPairFeeders {
    # Stereo SFX Task 2: ctc_isr_pair/ctc2_isr_pair resident, each driving its
    # soundrive-2 pair. Scan limited to the resident bank: video.asm's
    # VID_PAGE also emits out ($F3)/out ($F9).
    param([byte[]]$nex)
    $inc = [System.IO.File]::ReadAllText("$root\src\nextdaad.inc")
    $eq = @{}
    foreach ($k in @('CODE_ORG', 'RESIDENT_LIMIT', 'AUD_PLAYER_ORG', 'AUD_SFB_ORG')) {
        $m = [regex]::Match($inc, ('(?m)^' + $k + '\s+equ\s+\$([0-9A-Fa-f]+)'))
        if (-not $m.Success) { throw "SFXPAIR: $k equate missing in nextdaad.inc" }
        $eq[$k] = [Convert]::ToInt32($m.Groups[1].Value, 16)
    }
    $sym = Read-SldSymbols
    $resOff = Get-NexBankOffset $nex 2
    if ($resOff -lt 0) { throw "SFXPAIR: bank 2 not present in the NEX" }
    $lo = $eq['CODE_ORG']; $hi = $eq['RESIDENT_LIMIT']
    $res = New-Object byte[] ($hi - $lo)
    [array]::Copy($nex, $resOff, $res, 0, $hi - $lo)
    foreach ($f in @(@{ n = 'ctc_isr_pair'; l = 0xF1; r = 0xFB }, @{ n = 'ctc2_isr_pair'; l = 0xF3; r = 0xF9 })) {
        if (-not $sym.ContainsKey($f.n)) { throw "SFXPAIR: $($f.n) not in build\nextdaad.sld" }
        $pg = $sym[$f.n][0]; $a = $sym[$f.n][1]
        if ($pg -notin @(4, 5) -or $a -lt $lo -or $a -ge $hi) { throw ("SFXPAIR: {0} at {1:X4} page {2} is outside the resident range {3:X4}-{4:X4}" -f $f.n, $a, $pg, $lo, $hi) }
        $ok = $false
        foreach ($h in (Find-ByteRuns $res ([byte[]]@(0xD3, $f.l)))) {
            if ($h + $lo -lt $a -or $h + $lo -ge $a + 16) { continue }
            for ($j = $h + 2; $j -le [Math]::Min($h + 8, $res.Length - 2); $j++) {
                if ($res[$j] -eq 0xD3 -and $res[$j + 1] -eq $f.r) { $ok = $true }
            }
        }
        if (-not $ok) { throw ("SFXPAIR: {0} has no 'out (`${1:X2})' followed within 8 bytes by 'out (`${2:X2})'" -f $f.n, $f.l, $f.r) }
    }
    # page 48 (bank 24 low half) code: start/stop FLAGS masks keep bits 6/7
    $p48Len = $eq['AUD_SFB_ORG'] - $eq['AUD_PLAYER_ORG']
    $p48 = New-Object byte[] $p48Len
    $b24 = Get-NexBankOffset $nex 24
    if ($b24 -lt 0) { throw "SFXPAIR: bank 24 not present in the NEX" }
    [array]::Copy($nex, $b24, $p48, 0, $p48Len)
    foreach ($mk in @(@{ n = 'aud_smp_start and %11111100'; b = 0xFC }, @{ n = 'aud_smp_stop and %11101000'; b = 0xE8 })) {
        if (-not (Find-Bytes $p48 ([byte[]]@(0xE6, $mk.b)))) { throw "SFXPAIR: '$($mk.n)' (E6 $('{0:X2}' -f $mk.b)) not in page 48" }
    }
    "SFXPAIR: ctc_isr_pair (`$F1/`$FB) and ctc2_isr_pair (`$F3/`$F9) resident; page 48 masks E6 FC / E6 E8 present"
}

function Assert-SfxTabCells {
    # Stereo SFX Task 3: level-table cells and transfer bodies on SFX_PAGE,
    # sfxTabOn resident, and aud_smp_copy on page 48 keeps exactly one LDIR
    # (the identity path). Holds for either build variant.
    param([byte[]]$nex)
    $inc = [System.IO.File]::ReadAllText("$root\src\nextdaad.inc")
    $eq = @{}
    foreach ($k in @('CODE_ORG', 'RESIDENT_LIMIT', 'AUD_PLAYER_ORG', 'AUD_SFB_ORG', 'OVL_ORG')) {
        $m = [regex]::Match($inc, ('(?m)^' + $k + '\s+equ\s+\$([0-9A-Fa-f]+)'))
        if (-not $m.Success) { throw "SFXTAB: $k equate missing in nextdaad.inc" }
        $eq[$k] = [Convert]::ToInt32($m.Groups[1].Value, 16)
    }
    $sym = Read-SldSymbols
    if (-not $sym.ContainsKey('sfx_page_base')) { throw "SFXTAB: sfx_page_base not in build\nextdaad.sld" }
    $sfxPg = $sym['sfx_page_base'][0]
    foreach ($n in @('sfxVol', 'sfxPan', 'sfxTabMode', 'sfx_tab_build', 'sfx_xfer_byte', 'sfx_xfer_pair', 'sfx_xfer_expand')) {
        if (-not $sym.ContainsKey($n)) { throw "SFXTAB: $n not in build\nextdaad.sld" }
        $pg = $sym[$n][0]; $a = $sym[$n][1]
        if ($pg -ne $sfxPg -or $a -lt $eq['OVL_ORG'] -or $a -ge $eq['OVL_ORG'] + 0x1800) { throw ("SFXTAB: {0} at {1:X4} page {2} is not on SFX_PAGE {3}" -f $n, $a, $pg, $sfxPg) }
    }
    if (-not $sym.ContainsKey('sfxTabOn')) { throw "SFXTAB: sfxTabOn not in build\nextdaad.sld" }
    $pg = $sym['sfxTabOn'][0]; $a = $sym['sfxTabOn'][1]
    if ($pg -notin @(4, 5) -or $a -lt $eq['CODE_ORG'] -or $a -ge $eq['RESIDENT_LIMIT']) { throw ("SFXTAB: sfxTabOn at {0:X4} page {1} is not resident" -f $a, $pg) }
    # aud_smp_copy's range: its label up to the next non-local page-48 label
    if (-not $sym.ContainsKey('aud_smp_copy')) { throw "SFXTAB: aud_smp_copy not in build\nextdaad.sld" }
    $lo = $sym['aud_smp_copy'][1]
    $hi = $eq['AUD_SFB_ORG']
    foreach ($k in $sym.Keys) {
        if ($sym[$k][0] -ne 48 -or $k.StartsWith('aud_smp_copy.')) { continue }
        $v = $sym[$k][1]
        if ($v -gt $lo -and $v -lt $hi) { $hi = $v }
    }
    $b24 = Get-NexBankOffset $nex 24
    if ($b24 -lt 0) { throw "SFXTAB: bank 24 not present in the NEX" }
    $p48 = New-Object byte[] ($hi - $lo)
    [array]::Copy($nex, $b24 + ($lo - $eq['AUD_PLAYER_ORG']), $p48, 0, $hi - $lo)
    $ldir = (Find-ByteRuns $p48 ([byte[]]@(0xED, 0xB0))).Count
    if ($ldir -ne 1) { throw ("SFXTAB: aud_smp_copy ({0:X4}-{1:X4}) holds {2} LDIR (ED B0), expected exactly 1" -f $lo, $hi, $ldir) }
    $vo = Get-NexBankOffset $nex ([int][Math]::Floor($sfxPg / 2))
    if ($vo -lt 0) { throw "SFXTAB: SFX_PAGE bank not present in the NEX" }
    $vb = $vo + 8192 * ($sfxPg % 2) - $eq['OVL_ORG']
    foreach ($c in @(@{ n = 'sfxVol'; v = 0xFF }, @{ n = 'sfxPan'; v = 0x80 }, @{ n = 'sfxTabMode'; v = 0xFF })) {
        $o = $vb + $sym[$c.n][1]
        if ($nex[$o] -ne $c.v -or $nex[$o + 1] -ne $c.v) { throw ("SFXTAB: {0} assembles as {1:X2},{2:X2}, expected {3:X2},{3:X2}" -f $c.n, $nex[$o], $nex[$o + 1], $c.v) }
    }
    $variant = ((Get-Content "$root\build\NEXTDAAD.SYM" -TotalCount 2)[1] -split "`t")[2]
    "SFXTAB ($variant): level cells + transfer bodies on SFX_PAGE $sfxPg, sfxTabOn resident, one LDIR in aud_smp_copy $('{0:X4}' -f $lo)-$('{0:X4}' -f $hi)"
}

function Assert-SfxStereoLoader {
    # Task 4: loader accepts nChannels 2 and refuses odd data length
    # with a DEBUG marker; the generator self-check pins the stereo header.
    param([byte[]]$nex)
    $variant = ((Get-Content "$root\build\NEXTDAAD.SYM" -TotalCount 2)[1] -split "`t")[2]
    $mk = [System.Text.Encoding]::ASCII.GetBytes("SFX ST?")
    $has = Find-Bytes $nex $mk
    if ($variant -eq 'DEBUG') {
        if (-not $has) { throw "SFXST: DEBUG NEX lacks the 'SFX ST?' refusal marker" }
    } elseif ($has) { throw "SFXST: Release NEX carries the DEBUG 'SFX ST?' marker" }
    $w = New-SfxStereoWav 11025 440 0 100
    if ($w[22] -ne 2 -or $w[32] -ne 2 -or $w[34] -ne 8) { throw "SFXST: generator nChannels/blockAlign/bits = $($w[22])/$($w[32])/$($w[34]), expected 2/2/8" }
    if ($w[45] -ne 0x80) { throw "SFXST: RightHz 0 payload byte 1 is $($w[45]), expected 128" }
    if ($w.Length -ne 144) { throw "SFXST: generator length $($w.Length), expected 144" }
    $w1 = New-SfxStereoWav 11025 440 0 101
    $ds = [System.BitConverter]::ToUInt32($w1, 40)
    if ($ds -ne 101 -or $w1.Length -ne 44 + 102) { throw "SFXST: PayloadBytes 101 gives data size $ds, length $($w1.Length), expected 101 and 146 (RIFF pad byte)" }
    "SFXST ($variant): stereo loader marker policy ok, New-SfxStereoWav header self-check ok"
}

function Assert-SfxModeSites {
    # Stereo SFX Task 5: sfx_mode_decide on SFX_PAGE, reached from exactly
    # the two start-commit sites; sfxTabMode assembles as $FF,$FF.
    param([byte[]]$nex)
    $inc = [System.IO.File]::ReadAllText("$root\src\nextdaad.inc")
    $m = [regex]::Match($inc, '(?m)^OVL_ORG\s+equ\s+\$([0-9A-Fa-f]+)')
    if (-not $m.Success) { throw "SFXMODE: OVL_ORG equate missing in nextdaad.inc" }
    $ovl = [Convert]::ToInt32($m.Groups[1].Value, 16)
    $sym = Read-SldSymbols
    foreach ($n in @('sfx_page_base', 'sfx_mode_decide', 'sfxTabMode')) {
        if (-not $sym.ContainsKey($n)) { throw "SFXMODE: $n not in build\nextdaad.sld" }
    }
    $sfxPg = $sym['sfx_page_base'][0]
    foreach ($n in @('sfx_mode_decide', 'sfxTabMode')) {
        $pg = $sym[$n][0]; $a = $sym[$n][1]
        if ($pg -ne $sfxPg -or $a -lt $ovl -or $a -ge $ovl + 0x1800) { throw ("SFXMODE: {0} at {1:X4} page {2} is not on SFX_PAGE {3}" -f $n, $a, $pg, $sfxPg) }
    }
    $sites = @{ 'streamfx.asm' = '(?m)^[ \t]+call\s+sfx_mode_decide\b'; 'overlay1.asm' = '(?m)^[ \t]+ld\s+hl,\s*sfx_mode_decide\b' }
    $total = 0
    foreach ($f in (Get-ChildItem "$root\src" -Recurse -Filter *.asm)) {
        $t = [System.IO.File]::ReadAllText($f.FullName)
        $total += [regex]::Matches($t, '(?m)^[ \t]+(call|jp|jr|ld\s+hl,)\s*(\w+,\s*)?sfx_mode_decide\b').Count
        if ($sites.ContainsKey($f.Name) -and $f.DirectoryName -match '\\src(\\audio)?$') {
            $c = [regex]::Matches($t, $sites[$f.Name]).Count
            if ($c -ne 1) { throw "SFXMODE: $($f.Name) has $c sites matching '$($sites[$f.Name])', expected 1" }
        }
    }
    if ($total -ne 2) { throw "SFXMODE: $total references to sfx_mode_decide across src, expected exactly 2" }
    $bo = Get-NexBankOffset $nex ([int][Math]::Floor($sfxPg / 2))
    if ($bo -lt 0) { throw "SFXMODE: bank $([Math]::Floor($sfxPg / 2)) not present in the NEX" }
    $off = $bo + 8192 * ($sfxPg % 2) + ($sym['sfxTabMode'][1] - $ovl)
    if ($nex[$off] -ne 0xFF -or $nex[$off + 1] -ne 0xFF) { throw ("SFXMODE: sfxTabMode assembles as {0:X2},{1:X2}, expected FF,FF (never built)" -f $nex[$off], $nex[$off + 1]) }
    $variant = ((Get-Content "$root\build\NEXTDAAD.SYM" -TotalCount 2)[1] -split "`t")[2]
    "SFXMODE ($variant): sfx_mode_decide on SFX_PAGE $sfxPg, two start-commit sites, sfxTabMode FF,FF"
}

function Assert-SfxDualChannel {
    # SP18 item 7 / Task 8: written RED, ahead of Task 10's channel-2
    # CTC plumbing. nextreg $C5/$CD must enable BOTH CTC channels (bits
    # 0+1, %00000011). Task 10 landed ctc2_isr, the vector 8 carve and
    # the NR $C5/$CD bit-1 writes, so this now runs unconditionally on
    # every harness invocation and passes.
    param([byte[]]$nex)
    # nextreg $C5, %00000011  ->  ED 91 C5 03
    if (-not (Find-Bytes $nex ([byte[]]@(0xED, 0x91, 0xC5, 0x03)))) {
        throw "SFX2: NR `$C5 is not enabling CTC channels 0+1"
    }
    # nextreg $CD, %00000011  ->  ED 91 CD 03
    if (-not (Find-Bytes $nex ([byte[]]@(0xED, 0x91, 0xCD, 0x03)))) {
        throw "SFX2: NR `$CD does not admit both CTC channels"
    }
    # the old single-channel writes must be GONE
    if (Find-Bytes $nex ([byte[]]@(0xED, 0x91, 0xC5, 0x01))) {
        throw "SFX2: stale NR `$C5,1 write present"
    }
    if (Find-Bytes $nex ([byte[]]@(0xED, 0x91, 0xCD, 0x01))) {
        throw "SFX2: stale NR `$CD,1 write present"
    }
    "SFX2: NR `$C5/`$CD both enable CTC channels 0+1 (ED 91 C5/CD 03), no stale single-channel writes"
}

function Assert-SfxLevelSubs {
    # Stereo SFX Task 6: SFX subs 17-20 (volume/pan, channels 1/2). The
    # labels exist in the sld, sfx_level_reset has one reference (h_sfx's
    # .stopfx), and the four condacts assemble as 18,n,sub in order.
    param([byte[]]$nex)
    $names = Read-SldSymbols
    foreach ($n in @('h_sfx.level', 'sfx_level_set', 'sfx_level_reset')) {
        if (-not $names.ContainsKey($n)) { throw "SFXLEVEL: $n not in build\nextdaad.sld" }
    }
    $refs = 0
    foreach ($f in Get-ChildItem "$root\src" -Recurse -Include *.asm) {
        foreach ($ln in [IO.File]::ReadAllLines($f.FullName)) {
            $code = ($ln -split ';')[0]
            if ($code -match '\bsfx_level_reset\b' -and $code -notmatch '^\s*sfx_level_reset\s*:') { $refs++ }
        }
    }
    if ($refs -ne 1) { throw "SFXLEVEL: sfx_level_reset referenced $refs times outside its definition, expected 1 (.stopfx)" }
    $ov = [IO.File]::ReadAllText("$root\src\overlay1.asm")
    if ($ov -notmatch '(?s)\.stopfx:.{0,400}?sfx_level_reset') { throw "SFXLEVEL: the sfx_level_reset reference is not in h_sfx's .stopfx" }
    $work = Join-Path $root 'tests\out\sfxlevel-work'
    Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $work | Out-Null
    $src = [IO.File]::ReadAllText("$PSScriptRoot\sfx2.dsf")
    $new = $src -replace '(?m)^([ \t]+)SFX 1 1[ \t]*\r?$', "`$1SFX 0 17`r`n`$1SFX 255 18`r`n`$1SFX 0 19`r`n`$1SFX 128 20"
    if ($new -eq $src) { throw "SFXLEVEL: sfx2.dsf anchor line 'SFX 1 1' not found" }
    [IO.File]::WriteAllText("$work\NDLVL.DSF", $new)
    Push-Location $work
    try {
        & $ndrc @drcTarget EN NDLVL.DSF NDLVL.DDB -v3 -auto-tokens | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "SFXLEVEL: ndrc failed" }
    }
    finally { Pop-Location }
    $ddb = [IO.File]::ReadAllBytes("$work\NDLVL.DDB")
    $want = [byte[]]@(18, 0, 17, 18, 255, 18, 18, 0, 19, 18, 128, 20)
    if (-not (Find-Bytes $ddb $want)) { throw "SFXLEVEL: DDB lacks the condact run 18,0,17 18,255,18 18,0,19 18,128,20" }
    "SFXLEVEL: h_sfx.level, sfx_level_set, sfx_level_reset present; reset referenced once (.stopfx); SFX 17-20 condact bytes ok"
}

function Assert-SfxLoopAfterWait {
    # h_sfx commits audReqSmpLoop once, after .pend drains a pending start
    # and before the allocator: an earlier store would retarget that start.
    $lines = [IO.File]::ReadAllLines("$root\src\overlay1.asm")
    $start = -1
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^h_sfx\s*:') { $start = $i; break } }
    if ($start -lt 0) { throw "SFXLOOP: h_sfx not found in overlay1.asm" }
    $end = $lines.Count
    for ($i = $start + 1; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^[A-Za-z_]\w*\s*:') { $end = $i; break } }
    $pend = -1; $alloc = -1; $stores = @()
    for ($i = $start; $i -lt $end; $i++) {
        $code = ($lines[$i] -split ';')[0]
        if ($pend -lt 0 -and $code -match '^\.pend\s*:') { $pend = $i }
        if ($alloc -lt 0 -and $code -match '^\s+call\s+sfx_alloc_call\b') { $alloc = $i }
        if ($code -match '^\s+ld\s+\(\s*audReqSmpLoop\s*\)\s*,\s*a\b') { $stores += $i }
    }
    if ($pend -lt 0) { throw "SFXLOOP: h_sfx has no .pend label" }
    if ($alloc -lt 0) { throw "SFXLOOP: h_sfx has no 'call sfx_alloc_call'" }
    if ($stores.Count -ne 1) { throw "SFXLOOP: h_sfx has $($stores.Count) 'ld (audReqSmpLoop), a' stores (lines $(($stores | ForEach-Object { $_ + 1 }) -join ',')), expected exactly 1" }
    $s = $stores[0]
    if ($s -le $pend -or $s -ge $alloc) { throw "SFXLOOP: h_sfx's audReqSmpLoop store at line $($s + 1) is not between .pend (line $($pend + 1)) and 'call sfx_alloc_call' (line $($alloc + 1))" }
    "SFXLOOP: h_sfx commits audReqSmpLoop once (line $($s + 1)), after .pend (line $($pend + 1)) and before sfx_alloc_call (line $($alloc + 1))"
}

if ($runFx) {
$sfxdiBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\sfxdi.ddb")
# ANYKEY is the V2 wait-for-key condact and this fixture must stay V2 -
# under V3 the interpreter reads PAUSE 0 as GETKEY and SYNONYM changes
# its done-semantics, neither of which this DMA experiment wants to
# vary. Not a byte assertion: the fixture measures wait behaviour.
if ($sfxdiBytes[0] -ne 2) {
    throw "sfxdi: DDB header version byte is $($sfxdiBytes[0]), expected 2 - the fixture is compiled WITHOUT -v3 and its ANYKEY waits assume V2"
}
# The accumulator: 20 x (GFX 0 1 + GFX 0 0). Opcode 87 = $57, two
# params each, so one pair is 57 00 01 57 00 00 and the run is 120
# bytes. This is the phase whose damage PERSISTS (each copy's source is
# the previous copy's destination), so its length is the fixture's
# sensitivity and is pinned exactly.
$gfxRun = [byte[]]@(1..20 | ForEach-Object { 87, 0, 1, 87, 0, 0 })
$gfxHits = Find-ByteRuns $sfxdiBytes $gfxRun
if ($gfxHits.Count -ne 1) {
    throw "sfxdi: expected exactly one 20x'GFX 0 1 + GFX 0 0' run (120 bytes) in tests\out\sfxdi.ddb, found $($gfxHits.Count)"
}
# The dense shipped-path phase: 24 contiguous DISPLAY 0. Opcode 28 =
# $1C, one param, so 48 bytes of 1C 00. gfx_blit routes the staged
# 256-wide card to the blitter (gfx_seg), one transfer per row.
$dispRun = [byte[]]@(1..24 | ForEach-Object { 28, 0 })
$dispHits = Find-ByteRuns $sfxdiBytes $dispRun
if ($dispHits.Count -ne 1) {
    throw "sfxdi: expected exactly one 24x'DISPLAY 0' run (48 bytes of 1C 00) in tests\out\sfxdi.ddb, found $($dispHits.Count)"
}
# The four HELD renders: DISPLAY 0 followed by PAUSE 20 (authored 40 x
# DRC's 0.5). Without the hold a damaged render flashes past.
# The 0.5 was 0.6 until 2026-08-12: upstream DRC lowered the ZX NEXT base
# note length from 120 to 100, and this harness now compiles against a DRC
# that has that change. Every duration below moved with it.
$heldHits = Find-ByteRuns $sfxdiBytes ([byte[]]@(28, 0, 35, 20))
if ($heldHits.Count -ne 4) {
    throw "sfxdi: expected exactly four 'DISPLAY 0 + PAUSE 20' held renders (1C 00 23 14); found $($heldHits.Count) - DRC's duration scaling has changed"
}
# ...and the four must be back to back, 4 bytes apart. This is the check
# that a keypress boundary has not been dropped INSIDE phase 3/5: the
# pauses are interstitial by design and a burst interrupted mid-run is
# no longer the load the fixture exists to apply.
for ($i = 1; $i -lt 4; $i++) {
    if (($heldHits[$i] - $heldHits[$i - 1]) -ne 4) {
        throw "sfxdi: held renders $($i-1) and $i are $($heldHits[$i] - $heldHits[$i-1]) bytes apart, expected 4 - something has been inserted inside phase 3/5"
    }
}
# PAUSE ($23) 38 - the authored 63 after DRC's 0.6 ZX NEXT scaling.
# Three sites: the two tone reference phases and the control leg's hold.
$pauseHits = Find-ByteRuns $sfxdiBytes ([byte[]]@(35, 32))
if ($pauseHits.Count -lt 3) {
    throw "sfxdi: expected the reference phases and the control hold to compile to PAUSE 32 (23 20); found $($pauseHits.Count) occurrences - DRC's duration scaling has changed"
}
# PICTURE 1 (opcode 84 = $54): without it Layer 2 never comes up and
# the whole visual leg is vacuous - the rev 1 failure, asserted against.
if ((Find-ByteRuns $sfxdiBytes ([byte[]]@(84, 1))).Count -lt 1) {
    throw "sfxdi: 'PICTURE 1' (54 01) not present in tests\out\sfxdi.ddb - the fixture would never bring Layer 2 up"
}
# The three sample calls: SFX 1 2 / SFX 2 2 (load + loop) and SFX 0 5
# (stop both kinds). Opcode 18 = $12.
foreach ($s in @(@{ n = 'SFX 1 2'; b = [byte[]]@(18, 1, 2) },
                 @{ n = 'SFX 2 2'; b = [byte[]]@(18, 2, 2) },
                 @{ n = 'SFX 0 5'; b = [byte[]]@(18, 0, 5) })) {
    if ((Find-ByteRuns $sfxdiBytes $s.b).Count -lt 1) {
        throw "sfxdi: '$($s.n)' not present in tests\out\sfxdi.ddb"
    }
}

# ---- the eight keypress boundaries (rev 2a) -----------------------
# ANYKEY = 24 = $18, no parameters; every site is "MES <caption> ANYKEY".
# Eight and only eight: before phase 1/5 and after each of the five in a
# tone leg, plus the control leg's own card-up and closing boundaries.
# A ninth would mean a pause has landed somewhere unintended.
$akAll = Find-MaskedRuns $sfxdiBytes @(77, $null, 24)
if ($akAll.Count -ne 8) {
    throw "sfxdi: expected exactly eight 'MES <n> + ANYKEY' keypress boundaries (4D ?? 18) in tests\out\sfxdi.ddb, found $($akAll.Count)"
}
# Named sites, each anchored on what follows or precedes it:
#   ANYKEY, MES, PAUSE 38     - the card-up boundary that opens a tone
#                               leg, immediately before phase 1/5;
#   PAUSE 38, MES, ANYKEY     - x2: the 1/5 boundary and the control
#                               leg's closing hold;
#   MES, ANYKEY, PROCESS 10   - x2: the two boundaries that hand
#                               straight into the shared burst (the tone
#                               leg's 1/5 one and the control leg's);
#   SFX 0 5, MES, MES, ANYKEY - the final boundary, after the tone has
#                               been stopped and the card left held.
foreach ($site in @(
        @{ n = 'card-up boundary before phase 1/5 (ANYKEY, MES, PAUSE 32)'; p = @(24, 77, $null, 35, 32); c = 1 },
        @{ n = 'phase 1/5 + control-leg closing boundaries (PAUSE 32, MES, ANYKEY)'; p = @(35, 32, 77, $null, 24); c = 2 },
        @{ n = 'boundaries handing into the shared burst (MES, ANYKEY, PROCESS 10)'; p = @(77, $null, 24, 75, 10); c = 2 },
        @{ n = 'final boundary after phase 5/5 (SFX 0 5, MES, MES, ANYKEY)'; p = @(18, 0, 5, 77, $null, 77, $null, 24); c = 1 })) {
    $hits = Find-MaskedRuns $sfxdiBytes $site.p
    if ($hits.Count -ne $site.c) {
        throw "sfxdi: expected $($site.c) x '$($site.n)'; found $($hits.Count)"
    }
}
# The three burst boundaries, read off the runs themselves so no offset
# is hard-coded. Phase 2/5's caption sits immediately before its run
# with nothing between; the boundary that CLOSES 2/5 is the FF ending
# that entry followed by 'MES <n> ANYKEY MES <n>' introducing 3/5, and
# the same shape closes 3/5 ahead of the GFX run and closes 4/5 after
# it. Any pause that had fallen inside a run would break these.
$d = $dispHits[0]; $h = $heldHits[0]; $g = $gfxHits[0]
foreach ($chk in @(
        @{ n = 'MES caption immediately before the 24x DISPLAY run'; o = $d - 2; v = 77 },
        @{ n = 'entry end (FF) immediately after the 24x DISPLAY run'; o = $d + 48; v = 255 },
        @{ n = 'phase 2/5 closing MES'; o = $d + 49; v = 77 },
        @{ n = 'phase 2/5 closing ANYKEY'; o = $d + 51; v = 24 },
        @{ n = 'phase 3/5 caption MES before the held renders'; o = $h - 2; v = 77 },
        @{ n = 'phase 2/5 closing ANYKEY ahead of the held renders'; o = $h - 3; v = 24 },
        @{ n = 'phase 3/5 closing MES'; o = $g - 5; v = 77 },
        @{ n = 'phase 3/5 closing ANYKEY'; o = $g - 3; v = 24 },
        @{ n = 'phase 4/5 caption MES immediately before the GFX run'; o = $g - 2; v = 77 },
        @{ n = 'entry end (FF) immediately after the GFX run'; o = $g + 120; v = 255 },
        @{ n = 'phase 4/5 closing MES'; o = $g + 121; v = 77 },
        @{ n = 'phase 4/5 closing ANYKEY'; o = $g + 123; v = 24 })) {
    if ($sfxdiBytes[$chk.o] -ne $chk.v) {
        throw ("sfxdi: $($chk.n) - expected byte $('{0:X2}' -f $chk.v) at offset $($chk.o), found " +
               "$('{0:X2}' -f $sfxdiBytes[$chk.o]) - the phase/pause structure has moved")
    }
}
"sfxdi.ddb: v$($sfxdiBytes[0]), 24x DISPLAY 0 at $($dispHits[0]), 4x held render contiguous at $($heldHits[0]), 20x GFX 0 1/0 0 at $($gfxHits[0]), PAUSE 32 x$($pauseHits.Count), 8 ANYKEY boundaries at $($akAll -join ','), PICTURE 1 + SFX 1 2 / 2 2 / 0 5 all present"

# ---- l2holes: the ruler, cell by cell, then the compiled bytes ------
# Each ruler MES must be exactly 15 non-space chars + one trailing space
# (src\print.asm flushes non-space runs on a space) or columns shift and
# mis-colour the row. Re-verified here independently of the hole table
# in tests\art\mkl2holes.py, so a moved hole without its tag fails here.
$l2holesJson = Get-Content "$l2holesWork\NDL2HOLE.json" -Raw | ConvertFrom-Json
$l2hMsgs = @{}
foreach ($m in $l2holesJson.messages) { $l2hMsgs[[int]$m.Value] = [string]$m.Text }
$l2hProcs = @{}
foreach ($p in $l2holesJson.processes) { $l2hProcs[[int]$p.Value] = $p.entries }

$l2hTags = @{
    '4,1' = 'TL'; '5,1' = 'TL'; '4,8' = 'TR'; '5,8' = 'TR'
    '26,1' = 'BL'; '27,1' = 'BL'; '26,8' = 'BR'; '27,8' = 'BR'
    '15,2' = 'DG'; '16,2' = 'DG'; '17,2' = 'DG'
    '16,4' = 'CT'; '16,5' = 'CT'; '18,4' = 'CT'
    '15,6' = 'RN'; '15,7' = 'RN'; '13,6' = 'RN'
    '20,2' = '32'; '21,2' = '32'; '20,4' = '16'; '21,4' = '16'; '20,6' = '08'
    '21,3' = '4C'
    '9,3' = 'E3'; '9,4' = 'E3'; '10,3' = 'E3'; '11,4' = 'E3'
    '9,5' = 'E7'; '9,6' = 'E7'; '10,6' = 'E7'; '11,5' = 'E7'
}

$l2hRows = @()
foreach ($tbl in 2, 3) {
    if (-not $l2hProcs.ContainsKey($tbl)) { throw "l2holes: process $tbl is missing - the ruler would be blank" }
    foreach ($e in $l2hProcs[$tbl]) {
        $texts = @()
        $inks = @()
        foreach ($c in $e.condacts) {
            if ($c.Condact -eq 'MES') { $texts += $l2hMsgs[[int]$c.Param1] }
            elseif ($c.Condact -eq 'INK') { $inks += [int]$c.Param1 }
            else { throw "l2holes: unexpected condact '$($c.Condact)' inside the ruler fill" }
        }
        if ($texts.Count -ne 5 -or $inks.Count -ne 5) {
            throw "l2holes: ruler row $($l2hRows.Count) has $($inks.Count) INK / $($texts.Count) MES, expected 5 of each"
        }
        $l2hRows += , @{ text = ($texts -join ''); parts = $texts; inks = $inks }
    }
}
if ($l2hRows.Count -ne 32) { throw "l2holes: the ruler has $($l2hRows.Count) rows, expected 32" }

for ($r = 0; $r -lt 32; $r++) {
    $row = $l2hRows[$r]
    $last = ($r -eq 31)
    # 31 is one cell short on purpose: an 80th character there would wrap,
    # newline and scroll the whole screen up by one (win_newline,
    # src\windows.asm), destroying row 0.
    $wantLen = if ($last) { 79 } else { 80 }
    if ($row.text.Length -ne $wantLen) {
        throw "l2holes: row $r is $($row.text.Length) columns, expected $wantLen"
    }
    for ($i = 0; $i -lt 5; $i++) {
        $p = $row.parts[$i]
        $wantSeg = if ($last -and $i -eq 4) { 15 } else { 16 }
        if ($p.Length -ne $wantSeg) { throw "l2holes: row $r segment $i is $($p.Length) chars, expected $wantSeg" }
        if (-not $p.EndsWith(' ')) { throw "l2holes: row $r segment $i has no trailing space - it would not flush (see src\print.asm prn_flush)" }
        if ($p.Substring(0, $p.Length - 1).Contains(' ')) { throw "l2holes: row $r segment $i has an interior space - the column accounting assumes exactly one, at the end" }
    }
    if ($r -eq 0 -or $r -eq 31) { continue }   # legend rows, not ruler rows
    for ($u = 0; $u -lt 10; $u++) {
        $cell = $row.text.Substring(8 * $u, 8)
        $want = '{0:d2}-{1:d2}' -f $r, (8 * $u)
        if ($cell.Substring(0, 5) -ne $want) {
            throw "l2holes: row $r unit $u reads '$cell', expected it to start '$want'"
        }
        $t = $cell.Substring(5, 2)
        $key = "$r,$u"
        if ($l2hTags.ContainsKey($key)) {
            if ($t -ne $l2hTags[$key]) { throw "l2holes: row $r unit $u is tagged '$t', the card uncovers '$($l2hTags[$key])' there" }
        }
        elseif ($r -lt 4 -or $r -gt 27 -or $u -eq 0 -or $u -eq 9) {
            if ($t -ne 'CM') { throw "l2holes: row $r unit $u is in the control margin but tagged '$t', not CM" }
        }
    }
}

# The JSON above is the front end's view. These are the bytes the
# interpreter will actually execute - checked because DRC has rewritten
# stimulus condacts under this project before (see the sfxdi block).
$l2holesBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\l2holes.ddb")
if ($l2holesBytes[0] -ne 2) {
    throw "l2holes: DDB header version byte is $($l2holesBytes[0]), expected 2 - this fixture is compiled WITHOUT -v3"
}
foreach ($s in @(
        @{ n = 'MODE 2 (the More... pager off - without it the fill stops at 31 lines)'; b = [byte[]]@(81, 2) },
        @{ n = 'WINSIZE 32 80 (the full-screen ruler window)'; b = [byte[]]@(107, 32, 80) },
        @{ n = 'WINAT 31 79 + WINSIZE 1 1 (the ANYKEY parking window)'; b = [byte[]]@(82, 31, 79, 107, 1, 1) },
        @{ n = 'PAPER 1 (dark blue - the binary hole detector)'; b = [byte[]]@(65, 1) },
        @{ n = 'PICTURE 1 (the card)'; b = [byte[]]@(84, 1) },
        @{ n = 'DISPLAY 0 (card up)'; b = [byte[]]@(28, 0) },
        @{ n = 'DISPLAY 1 (card cleared - the A/B reference state)'; b = [byte[]]@(28, 1) },
        @{ n = 'ANYKEY (the toggle wait)'; b = [byte[]]@(24) })) {
    if ((Find-ByteRuns $l2holesBytes $s.b).Count -lt 1) { throw "l2holes: '$($s.n)' is not present in tests\out\l2holes.ddb" }
}
"l2holes.ddb: $($l2holesBytes.Length) bytes, v$($l2holesBytes[0]), ruler 32 rows x 80 columns verified from the compiled messages ($($l2hTags.Count) hole tags), MODE 2 / WINSIZE 32 80 / WINAT 31 79 / PAPER 1 / PICTURE 1 / DISPLAY 0 / DISPLAY 1 / ANYKEY all present"

# ---- l2pos: compiled bytes the walk depends on -----------------------
# Every walk step's full condact run is checked again at -L2Pos staging,
# against mkl2pos.py's l2pos_walk.json.
$l2posBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\l2pos.ddb")
if ($l2posBytes[0] -ne 2) {
    throw "l2pos: DDB header version byte is $($l2posBytes[0]), expected 2 - this fixture is compiled WITHOUT -v3"
}
foreach ($s in @(
        @{ n = 'WINDOW 0 / WINAT 28 0 / WINSIZE 4 80 / MODE 2 (text window below the pictures)'; b = [byte[]]@(78, 0, 82, 28, 0, 107, 4, 80, 81, 2) },
        @{ n = 'WINDOW 7 / WINAT 0 79 / WINSIZE 1 1 / MODE 2 (ANYKEY parking window)'; b = [byte[]]@(78, 7, 82, 0, 79, 107, 1, 1, 81, 2) },
        @{ n = 'WINDOW 7 / ANYKEY / WINDOW 0 / PROCESS 4 (the step driver)'; b = [byte[]]@(78, 7, 24, 78, 0, 75, 4) },
        @{ n = 'GFX 20 8'; b = [byte[]]@(87, 20, 8) },
        @{ n = 'GFX 64 15'; b = [byte[]]@(87, 64, 15) },
        @{ n = 'GFX 39 8'; b = [byte[]]@(87, 39, 8) },
        @{ n = 'GFX 0 27'; b = [byte[]]@(87, 0, 27) },
        @{ n = 'GFX 0 4'; b = [byte[]]@(87, 0, 4) },
        @{ n = 'GFX 0 0'; b = [byte[]]@(87, 0, 0) },
        @{ n = 'GFX 0 2'; b = [byte[]]@(87, 0, 2) },
        @{ n = 'GFX 0 3'; b = [byte[]]@(87, 0, 3) },
        @{ n = 'GFX 0 7'; b = [byte[]]@(87, 0, 7) },
        @{ n = 'PICTURE 7'; b = [byte[]]@(84, 7) },
        @{ n = 'DISPLAY 1'; b = [byte[]]@(28, 1) })) {
    if ((Find-ByteRuns $l2posBytes $s.b).Count -lt 1) { throw "l2pos: '$($s.n)' is not present in tests\out\l2pos.ddb" }
}
"l2pos.ddb: $($l2posBytes.Length) bytes, v$($l2posBytes[0]), windows / driver / GFX 0 0,2,3,4,7,27 / GFX 20 8, 64 15, 39 8 / PICTURE 7 / DISPLAY 1 present"

# ---- tileslack: the LABEL must name the file that actually plays -----
# The printed label (a message number) and the clip that plays (a
# separate GFX parameter) are independent and can drift. Re-verified
# here from the COMPILED output: each verb's GFX <video> <13|14>, its
# message text both before/after playback, and the message naming the
# same video file and --tile-slack value.
$tsJson = Get-Content "$tileSlackWork\NDTILESL.json" -Raw | ConvertFrom-Json
$tsMsgs = @{}
foreach ($m in $tsJson.messages) { $tsMsgs[[int]$m.Value] = [string]$m.Text }
$tsProcs = @{}
foreach ($p in $tsJson.processes) { $tsProcs[[int]$p.Value] = $p.entries }
if (-not $tsProcs.ContainsKey(5)) { throw "tileslack: process 5 (the verb table) is missing" }

# verb -> (video number, GFX sub-op, label message, slack, loops)
$tsArms = @(
    @{ verb = 'BUN0';  vid = 1; sub = 13; msg = 1; slack = '0.0'; loop = $false; clip = 'BUNNY' },
    @{ verb = 'BUN5';  vid = 2; sub = 13; msg = 2; slack = '0.5'; loop = $false; clip = 'BUNNY' },
    @{ verb = 'LBUN0'; vid = 1; sub = 14; msg = 1; slack = '0.0'; loop = $true;  clip = 'BUNNY' },
    @{ verb = 'LBUN5'; vid = 2; sub = 14; msg = 2; slack = '0.5'; loop = $true;  clip = 'BUNNY' },
    @{ verb = 'JEL0';  vid = 3; sub = 13; msg = 3; slack = '0.0'; loop = $false; clip = 'JELLYFISH' },
    @{ verb = 'JEL5';  vid = 4; sub = 13; msg = 4; slack = '0.5'; loop = $false; clip = 'JELLYFISH' },
    @{ verb = 'LJEL0'; vid = 3; sub = 14; msg = 3; slack = '0.0'; loop = $true;  clip = 'JELLYFISH' },
    @{ verb = 'LJEL5'; vid = 4; sub = 14; msg = 4; slack = '0.5'; loop = $true;  clip = 'JELLYFISH' }
)
foreach ($a in $tsArms) {
    $entry = @($tsProcs[5] | Where-Object { ([string]$_.Entry).Split(' ')[0] -eq $a.verb })
    if ($entry.Count -ne 1) { throw "tileslack: process 5 has $($entry.Count) entries for verb $($a.verb), expected exactly 1" }
    $cs = $entry[0].condacts
    $gfx = @($cs | Where-Object { $_.Condact -eq 'GFX' })
    if ($gfx.Count -ne 1) { throw "tileslack: $($a.verb) has $($gfx.Count) GFX condacts, expected 1" }
    if ([int]$gfx[0].Param1 -ne $a.vid -or [int]$gfx[0].Param2 -ne $a.sub) {
        throw "tileslack: $($a.verb) compiles to GFX $($gfx[0].Param1) $($gfx[0].Param2), expected GFX $($a.vid) $($a.sub)"
    }
    # The label, printed before playback and again after it. Both must be
    # the SAME message, and it must be the one this arm is named by.
    $lab = @($cs | Where-Object { $_.Condact -eq 'MESSAGE' -and [int]$_.Param1 -eq $a.msg })
    if ($lab.Count -ne 2) {
        throw "tileslack: $($a.verb) prints label message $($a.msg) $($lab.Count) time(s), expected 2 (before and after playback)"
    }
    if ($cs[0].Condact -ne 'PROCESS' -or [int]$cs[0].Param1 -ne 7) {
        throw "tileslack: $($a.verb) does not open with PROCESS 7 (the screen header) - the label could be printed over a stale screen"
    }
    # The message TEXT is the thing the owner actually reads. It has to
    # name this arm's own file and its own knob value, or a correct GFX
    # parameter would still be introduced by the wrong caption.
    $text = [string]$tsMsgs[$a.msg]
    $wantFile = '{0:d3}.VID' -f $a.vid
    if ($text -notlike "*$wantFile*") { throw "tileslack: label message $($a.msg) ('$text') does not name $wantFile, which is what $($a.verb) plays" }
    if ($text -notlike "*--tile-slack $($a.slack)*") { throw "tileslack: label message $($a.msg) ('$text') does not name --tile-slack $($a.slack)" }
    # And the CLIP. The verb, the video number and the caption must all agree
    # on WHICH of the kit's two demo clips this arm is - the fixture was
    # relabelled once already (it shipped naming clips it does not contain),
    # and a caption naming the wrong clip is exactly as unattributable as a
    # caption naming the wrong arm.
    if ($text -notlike "*$($a.clip)*") { throw "tileslack: label message $($a.msg) ('$text') does not name $($a.clip), which is the clip $($a.verb) plays" }
    $mode = @($cs | Where-Object { $_.Condact -eq 'MESSAGE' -and [int]$_.Param1 -eq $(if ($a.loop) { 5 } else { 6 }) })
    if ($mode.Count -ne 1) { throw "tileslack: $($a.verb) does not print its $(if ($a.loop) { 'LOOPS' } else { 'PLAYS ONCE' }) line exactly once" }
}
# Every video number staged must be reachable, and no other one may be:
# a GFX naming an unstaged number plays nothing and would read as a clip
# that "did not band", which is the most dangerous false result here.
$tsVids = @($tsProcs[5] | ForEach-Object { $_.condacts } | Where-Object { $_.Condact -eq 'GFX' } | ForEach-Object { [int]$_.Param1 } | Sort-Object -Unique)
if (($tsVids -join ',') -ne '1,2,3,4') { throw "tileslack: the verb table plays videos ($($tsVids -join ',')), expected exactly 1,2,3,4" }

$tsBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\tileslack.ddb")
if ($tsBytes[0] -ne 3) { throw "tileslack: DDB header version byte is $($tsBytes[0]), expected 3 - the fixture is compiled WITH -v3" }
foreach ($s in @(
        @{ n = 'MODE 2 (the More... pager off - without it the menu pages)'; b = [byte[]]@(81, 2) },
        @{ n = 'WINSIZE 32 80 (the full-screen text window)'; b = [byte[]]@(107, 32, 80) },
        @{ n = 'DISPLAY 1 (clears Layer 2 after playback - without it the last frame covers the label)'; b = [byte[]]@(28, 1) },
        @{ n = 'ANYKEY (the read-the-label gate before playback)'; b = [byte[]]@(24) })) {
    if ((Find-ByteRuns $tsBytes $s.b).Count -lt 1) { throw "tileslack: '$($s.n)' is not present in tests\out\tileslack.ddb" }
}
# GFX_OPCODE 87 (tools\DAAD-READY\TOOLS\DRC\drb.php) - all eight arms, in
# bytes, independently of the JSON above.
foreach ($a in $tsArms) {
    if ((Find-ByteRuns $tsBytes ([byte[]]@(87, $a.vid, $a.sub))).Count -lt 1) {
        throw "tileslack: GFX $($a.vid) $($a.sub) ($($a.verb)) is not present in tests\out\tileslack.ddb"
    }
}
"tileslack.ddb: $($tsBytes.Length) bytes, v$($tsBytes[0]), 8 A/B arms verified (label message, --tile-slack value and GFX n 13/14 agree for each), videos 1-4 only, MODE 2 / WINSIZE 32 80 / DISPLAY 1 / ANYKEY all present"

# --- fontsw: the font/pointer switching stimulus ---
$fontswBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\fontsw.ddb")
if ($fontswBytes[0] -ne 3) {
    throw "fontsw: DDB header version byte is $($fontswBytes[0]), expected 3 - the fixture is compiled WITH -v3"
}
# GFX is opcode 87 ($57), MOUSE is 86 ($56); both take two parameters,
# so each call is three bytes. Assert DRC emitted the sub-commands we
# authored rather than something it rewrote.
foreach ($c in @(@{ n = 'GFX 2 16';  b = [byte[]]@(87, 2, 16) },
                 @{ n = 'GFX 0 16';  b = [byte[]]@(87, 0, 16) },
                 @{ n = 'GFX 3 16';  b = [byte[]]@(87, 3, 16) },
                 @{ n = 'MOUSE 2 5'; b = [byte[]]@(86, 2, 5) },
                 @{ n = 'MOUSE 1 5'; b = [byte[]]@(86, 1, 5) },
                 @{ n = 'MOUSE 0 5'; b = [byte[]]@(86, 0, 5) },
                 @{ n = 'MOUSE 8 6 (DELTAXMS hotspot)'; b = [byte[]]@(86, 8, 6) },
                 @{ n = 'MOUSE 8 7 (DELTAYMS hotspot)'; b = [byte[]]@(86, 8, 7) })) {
    if ((Find-ByteRuns $fontswBytes $c.b).Count -lt 1) {
        throw "fontsw: '$($c.n)' not present in tests\out\fontsw.ddb - DRC did not emit the authored condact"
    }
}
# SP18 Task 1 rev 2: the live tracking loop (MOUSE 100 3 = GETMS, the
# poll, immediately followed by INKEY then a forward SKIP) is authored
# three times, once per shape. DRF resolves all three to the SAME
# relative distance - SKIP is relative to the CURRENT entry, not an
# absolute address, and in every copy the go-back entry is exactly one
# entry on and the loop's exit target exactly two on - so all three
# compile to the byte-identical stream asserted below, and DRB stores
# that stream ONCE, pointing three separate entry headers at it
# (confirmed against DRF's own NDFONTSW.json: 10 distinct process-0
# entries, three of them sharing one physical offset in the .ddb, three
# more sharing another). COUNT HERE IS CORRECTLY 1, NOT 3 - that is
# DRB's normal dedup of identical trailing condact streams, not a
# rewrite, and must not be "fixed" to expect 3. Asserting the full
# 6-byte run (rather than stopping at the MOUSE 8/6 and 8/7 hotspot
# calls the task called "at minimum") is what would actually catch a
# wrong label resolution: a bad SKIP distance breaks this exact byte
# run even though MOUSE 100 3 alone would still be present.
if ((Find-ByteRuns $fontswBytes ([byte[]]@(86, 100, 3, 111, 116, 1))).Count -lt 1) {
    throw "fontsw: 'MOUSE 100 3 + INKEY + SKIP 1' not present in tests\out\fontsw.ddb - the tracking loop's forward exit did not compile as authored"
}
# The go-back entry (a bare SKIP back to the poll) - same dedup
# reasoning as above; all three copies compile to SKIP -2 (254, "the
# previous one" per the DAAD manual) and share one physical offset.
if ((Find-ByteRuns $fontswBytes ([byte[]]@(116, 254))).Count -lt 1) {
    throw "fontsw: 'SKIP 254' (the tracking loop's go-back jump) not present in tests\out\fontsw.ddb"
}
# Debounce PAUSE after every loop exit: authored 25, DRC's ZX NEXT 0.6
# PAUSE scaling (tests\sfxdi.dsf's own header has the derivation) makes
# it exactly 15 with no rounding to argue about. Unlike the shared loop
# bodies above, these three ARE physically distinct runs - each is
# immediately followed by a different next condact (a different shape's
# MOUSE n 5, or END) - so nothing dedups them and the count is pinned
# at exactly 3, one per shape.
$fontswPauseHits = Find-ByteRuns $fontswBytes ([byte[]]@(35, 13))
if ($fontswPauseHits.Count -ne 3) {
    throw "fontsw: expected exactly 3 'PAUSE 25 -> 13' debounce holds (23 0D); found $($fontswPauseHits.Count) - DRC's duration scaling has changed, or a loop exit lost its debounce"
}
"fontsw.ddb: v$($fontswBytes[0]), GFX 2/0/3 16, MOUSE 2/1/0 5, the 8/8 hotspot, the GETMS tracking loop and its x3 debounce PAUSE all present as authored"

# --- sprites: the GFX 19/20/21 stimulus ---
# GFX is opcode 87 ($57), MOUSE is 86 ($56); both take two parameters, so
# each call is three bytes. Assert DRC emitted the sub-commands authored
# rather than something it rewrote.
$spritesBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\sprites.ddb")
foreach ($c in @(@{ n = 'GFX 2 19';   b = [byte[]]@(87, 2, 19) },
                 @{ n = 'GFX 6 19';   b = [byte[]]@(87, 6, 19) },
                 @{ n = 'GFX 15 19';  b = [byte[]]@(87, 15, 19) },
                 @{ n = 'GFX 6 21';   b = [byte[]]@(87, 6, 21) },
                 @{ n = 'GFX 255 21'; b = [byte[]]@(87, 255, 21) },
                 @{ n = 'GFX 100 20'; b = [byte[]]@(87, 100, 20) },
                 @{ n = 'GFX 253 20'; b = [byte[]]@(87, 253, 20) },
                 @{ n = 'GFX 17 19';  b = [byte[]]@(87, 17, 19) },
                 @{ n = 'GFX 18 19';  b = [byte[]]@(87, 18, 19) },
                 @{ n = 'GFX 28 19';  b = [byte[]]@(87, 28, 19) },
                 @{ n = 'GFX 29 19';  b = [byte[]]@(87, 29, 19) },
                 @{ n = 'GFX 32 19';  b = [byte[]]@(87, 32, 19) },
                 @{ n = 'GFX 33 19';  b = [byte[]]@(87, 33, 19) },
                 @{ n = 'MOUSE 0 1';  b = [byte[]]@(86, 0, 1) },
                 @{ n = 'MOUSE 0 0';  b = [byte[]]@(86, 0, 0) },
                 @{ n = 'MOUSE 104 3'; b = [byte[]]@(86, 104, 3) },
                 @{ n = 'INKEY';      b = [byte[]]@(111) })) {
    if ((Find-ByteRuns $spritesBytes $c.b).Count -lt 1) {
        throw "sprites: '$($c.n)' not present in tests\out\sprites.ddb - DRC did not emit the authored condact"
    }
}
"sprites.ddb: GFX 19/20/21, MOUSE 0/1/104 3 and INKEY stimuli all present as authored"

# GFX is opcode 87, PRINT 53, RAMSAVE 62, RAMLOAD 63, RESTART 117,
# PICTURE 84, DISPLAY 28. The cycle fixture's stimuli must reach the DDB
# exactly as authored - DRC has silently rewritten condacts before.
$cycleBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\cycle.ddb")
foreach ($c in @(@{ n = 'GFX 100 11';  b = [byte[]]@(87, 100, 11) },
                 @{ n = 'GFX 254 11';  b = [byte[]]@(87, 254, 11) },
                 @{ n = 'GFX 0 12';    b = [byte[]]@(87, 0, 12) },
                 @{ n = 'GFX 110 9';   b = [byte[]]@(87, 110, 9) },
                 @{ n = 'GFX 120 10';  b = [byte[]]@(87, 120, 10) },
                 @{ n = 'GFX 0 4';     b = [byte[]]@(87, 0, 4) },
                 @{ n = 'GFX 0 2';     b = [byte[]]@(87, 0, 2) },
                 @{ n = 'GFX 0 3';     b = [byte[]]@(87, 0, 3) },
                 @{ n = 'GFX 1 13';    b = [byte[]]@(87, 1, 13) },
                 @{ n = 'PRINT 121';   b = [byte[]]@(53, 121) },
                 @{ n = 'RAMSAVE';     b = [byte[]]@(62) },
                 @{ n = 'RAMLOAD 255'; b = [byte[]]@(63, 255) },
                 @{ n = 'RESTART';     b = [byte[]]@(117) },
                 @{ n = 'EXTERN 22 30'; b = [byte[]]@(61, 22, 30) },
                 @{ n = 'EXTERN 0 40';  b = [byte[]]@(61, 0, 40) },
                 @{ n = 'EXTERN 0 41';  b = [byte[]]@(61, 0, 41) },
                 @{ n = 'EXTERN 0 43';  b = [byte[]]@(61, 0, 43) },
                 @{ n = 'GFX 2 19';     b = [byte[]]@(87, 2, 19) },
                 @{ n = 'PICTURE 1';   b = [byte[]]@(84, 1) },
                 @{ n = 'DISPLAY 0';   b = [byte[]]@(28, 0) })) {
    if ((Find-ByteRuns $cycleBytes $c.b).Count -lt 1) {
        throw "cycle: '$($c.n)' not present in tests\out\cycle.ddb - DRC did not emit the authored condact"
    }
}
"cycle.ddb: GFX 9/10/11/12, PRINT, RAMSAVE/RAMLOAD, RESTART, PICTURE/DISPLAY stimuli all present as authored"

# GFX is opcode 87, MODE 81, INPUT 96, RAMSAVE 62, RAMLOAD 63, RESTART 117,
# MESSAGE 38, LET 51, SAVE 25, LOAD 26. The cursor fixture's stimuli must
# reach the DDB exactly as authored. One- and two-byte runs (a bare
# RESTART, MODE n) occur by chance in any DDB, so those are asserted as
# the authored run with their neighbour condact.
$cursorBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\cursor.ddb")
foreach ($c in @(@{ n = 'GFX 95 22';   b = [byte[]]@(87, 95, 22) },
                 @{ n = 'GFX 223 22';  b = [byte[]]@(87, 223, 22) },
                 @{ n = 'GFX 0 22';    b = [byte[]]@(87, 0, 22) },
                 @{ n = 'GFX 25 23';   b = [byte[]]@(87, 25, 23) },
                 @{ n = 'GFX 3 23';    b = [byte[]]@(87, 3, 23) },
                 @{ n = 'GFX 0 23';    b = [byte[]]@(87, 0, 23) },
                 @{ n = 'GFX 6 24';    b = [byte[]]@(87, 6, 24) },
                 @{ n = 'GFX 2 24';    b = [byte[]]@(87, 2, 24) },
                 @{ n = 'GFX 15 24';   b = [byte[]]@(87, 15, 24) },
                 @{ n = 'GFX 0 25';    b = [byte[]]@(87, 0, 25) },
                 @{ n = 'GFX 227 25';  b = [byte[]]@(87, 227, 25) },
                 @{ n = 'GFX 0 26';    b = [byte[]]@(87, 0, 26) },
                 @{ n = 'GFX 1 17';    b = [byte[]]@(87, 1, 17) },
                 @{ n = 'GFX 0 17';    b = [byte[]]@(87, 0, 17) },
                 @{ n = 'GFX 1 18 / GFX 0 18';          b = [byte[]]@(87, 1, 18, 87, 0, 18) },
                 @{ n = 'MODE 1 / MESSAGE 14';          b = [byte[]]@(81, 1, 38, 14) },
                 @{ n = 'MODE 2 / LET 100 16';          b = [byte[]]@(81, 2, 51, 100, 16) },
                 @{ n = 'INPUT 2 0 / MESSAGE 12';       b = [byte[]]@(96, 2, 0, 38, 12) },
                 @{ n = 'RAMSAVE / RAMLOAD 255 / MESSAGE 17'; b = [byte[]]@(62, 63, 255, 38, 17) },
                 @{ n = 'MESSAGE 16 / RESTART';         b = [byte[]]@(38, 16, 117) },
                 @{ n = 'SAVE 0 / MESSAGE 21';          b = [byte[]]@(25, 0, 38, 21) },
                 @{ n = 'LOAD 0 / MESSAGE 22';          b = [byte[]]@(26, 0, 38, 22) },
                 @{ n = 'INK 6 / PAPER 0 / MESSAGE 23'; b = [byte[]]@(66, 6, 65, 0, 38, 23) },
                 @{ n = 'QUIT / MESSAGE 24';            b = [byte[]]@(20, 38, 24) })) {
    if ((Find-ByteRuns $cursorBytes $c.b).Count -lt 1) {
        throw "cursor: '$($c.n)' not present in tests\out\cursor.ddb - DRC did not emit the authored condact run"
    }
}
"cursor.ddb: GFX 22-26, GFX 18, MODE, INPUT, RAMSAVE/RAMLOAD, RESTART, SAVE/LOAD, PROBE stimuli all present as authored"

# Keystroke lab stimuli, each asserted as an authored run with a neighbour.
$kblogBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\kblog.ddb")
foreach ($c in @(@{ n = 'LET 42 34';                   b = [byte[]]@(51, 42, 34) },
                 @{ n = 'PAUSE 125 / DONE (LONG, compiled)'; b = [byte[]]@(35, 125, 22) },
                 @{ n = 'MESSAGE 3 / ANYKEY / MESSAGE 4'; b = [byte[]]@(38, 3, 24, 38, 4) },
                 @{ n = 'PAUSE 0 / PRINT 60';          b = [byte[]]@(35, 0, 53, 60) },
                 @{ n = 'INKEY / PRINT 60';            b = [byte[]]@(111, 53, 60) })) {
    if ((Find-ByteRuns $kblogBytes $c.b).Count -lt 1) {
        throw "kblog: '$($c.n)' not present in tests\out\kblog.ddb - DRC did not emit the authored condact run"
    }
}
"kblog.ddb: LET 42, LONG's PAUSE, ANYKEY, GETKEY and INKEY stimuli present as authored"

# --- spraud: four sets under music and samples ---
# SFX is opcode 18 ($12), two parameters. The music loop (6 7), the COMPLETE
# one-shot (1 1), the STREAMING loop (3 2) and both stops must reach the DDB
# with their authored sub-command bytes or the leg tests silence.
$spraudBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\spraud.ddb")
foreach ($c in @(@{ n = 'SFX 6 7';     b = [byte[]]@(18, 6, 7) },
                 @{ n = 'SFX 1 1';     b = [byte[]]@(18, 1, 1) },
                 @{ n = 'SFX 2 2';     b = [byte[]]@(18, 2, 2) },
                 @{ n = 'SFX 3 2';     b = [byte[]]@(18, 3, 2) },
                 @{ n = 'SFX 0 5';     b = [byte[]]@(18, 0, 5) },
                 @{ n = 'SFX 0 8';     b = [byte[]]@(18, 0, 8) },
                 @{ n = 'GFX 2 19';    b = [byte[]]@(87, 2, 19) },
                 @{ n = 'GFX 6 19';    b = [byte[]]@(87, 6, 19) },
                 @{ n = 'GFX 100 20';  b = [byte[]]@(87, 100, 20) },
                 @{ n = 'GFX 255 21';  b = [byte[]]@(87, 255, 21) },
                 @{ n = 'MOUSE 104 3'; b = [byte[]]@(86, 104, 3) },
                 @{ n = 'INKEY';       b = [byte[]]@(111) })) {
    if ((Find-ByteRuns $spraudBytes $c.b).Count -lt 1) {
        throw "spraud: '$($c.n)' not present in tests\out\spraud.ddb - DRC did not emit the authored condact"
    }
}
"spraud.ddb: SFX 6 7 / 1 1 / 2 2 / 3 2 / 0 5 / 0 8, GFX 19/20/21 and the GETMS loops all present as authored"

# --- txt40: the 40-column text mode stimulus ---
# GFX=87, WINAT=82, WINSIZE=107 confirmed against the compiled condact
# bytes below (tools\DRC\src\UCondacts.pas carries the same numbers).
$txt40Bytes = [System.IO.File]::ReadAllBytes("$root\tests\out\txt40.ddb")
foreach ($c in @(
    @{ n = 'GFX 1 18'; b = [byte[]]@(87, 1, 18) },
    @{ n = 'GFX 0 18'; b = [byte[]]@(87, 0, 18) },
    @{ n = 'WINAT 2 2'; b = [byte[]]@(82, 2, 2) },
    @{ n = 'WINSIZE 10 36'; b = [byte[]]@(107, 10, 36) },
    @{ n = 'GFX 1 13 (video)'; b = [byte[]]@(87, 1, 13) },
    @{ n = 'COLR setup + style'; b = [byte[]]@(87, 0, 18, 78, 1, 66, 0, 65, 4, 81, 1, 78, 0, 66, 6, 65, 1, 81, 0) },
    @{ n = 'COLB setup + style'; b = [byte[]]@(87, 1, 18, 78, 0, 66, 6, 65, 1, 81, 0, 78, 1, 66, 0, 65, 4, 81, 1) },
    @{ n = 'MORE setup + MODE 2'; b = [byte[]]@(87, 0, 18, 78, 0, 81, 2) },
    @{ n = 'SAME setup + style'; b = [byte[]]@(87, 1, 18, 78, 0, 81, 0, 66, 6, 65, 1) },
    @{ n = 'TRNS setup + paper 227'; b = [byte[]]@(87, 0, 18, 78, 0, 66, 7, 65, 227, 81, 0) },
    @{ n = 'REKEY style'; b = [byte[]]@(78, 0, 66, 6, 65, 1, 78, 1, 66, 0, 65, 4, 78, 0) },
    @{ n = 'WINAT 10 0'; b = [byte[]]@(82, 10, 0) },
    @{ n = 'WINSIZE 4 40'; b = [byte[]]@(107, 4, 40) }
)) {
    if ((Find-ByteRuns $txt40Bytes $c.b).Count -lt 1) {
        throw "txt40: '$($c.n)' not present in tests\out\txt40.ddb - ndrc did not emit the authored condact"
    }
}
"txt40.ddb: GFX 18 both directions, WINAT/WINSIZE, the from-40-col video play and the keep-style verbs' setup/style runs all present as authored"

# --- accents: ndrc's two accent encodings ---
# Message text is stored complemented (byte = 255 - char; the
# interpreter's reader undoes it), so every text assertion below is the
# 255-complement of the authored sequence. ndrc does the conversion
# (drc-analysis section 16.2 in the NDRC repo is the authoritative
# table): encoding 1 = bare bytes 16-31, encoding 2 and the uppercase
# sets = $0E code $0F triples, sharp-s = a DIRECT $7F (never the DRB
# key-35 triple in this pipeline). Guards the whole stimulus surface
# the prn_shift charset redirect (src\print.asm) consumes.
$accBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\accents.ddb")
function Complement([int[]]$seq) { [byte[]]($seq | ForEach-Object { 255 - $_ }) }
foreach ($c in @(
    @{ n = 'E1: the 16 direct codes 21-31,16-20'; b = (Complement (21..31 + 16..20)) },
    @{ n = 'E2: triples for keys 16+17'; b = (Complement @(14, 16, 15, 14, 17, 15)) },
    @{ n = 'E2: triple for key 31'; b = (Complement @(14, 31, 15)) },
    @{ n = 'sharp-s: direct $7F after "SS "'; b = (Complement @(83, 83, 32, 127)) },
    @{ n = 'MX: bare 16 / triple 16 alternation'; b = (Complement @(16, 14, 16, 15, 16, 14, 16, 15)) },
    @{ n = 'UC: triples for codes $20+$21'; b = (Complement @(14, 32, 15, 14, 33, 15)) },
    @{ n = 'UC: triple for code $2F'; b = (Complement @(14, 47, 15)) },
    @{ n = 'UA: triple for code $7B'; b = (Complement @(14, 123, 15)) },
    @{ n = 'UA: triple for code $7F'; b = (Complement @(14, 127, 15)) },
    @{ n = 'OBJ: object text ending #g & apostrophe #t'; b = (Complement @(112, 14, 38, 39, 15)) },
    @{ n = 'MODE 1 (force-upper window)'; b = [byte[]]@(81, 1) },
    @{ n = 'MODE 0 (restore)'; b = [byte[]]@(81, 0) },
    @{ n = 'WINSIZE 5 32 (More paging window)'; b = [byte[]]@(107, 5, 32) }
)) {
    if ((Find-ByteRuns $accBytes $c.b).Count -lt 1) {
        throw "accents: '$($c.n)' not present in tests\out\accents.ddb - ndrc conversion changed, or the DSF lost its Latin-1 encoding"
    }
}
"accents.ddb: bare 16-31, lowercase/uppercase/acute triple sets, direct sharp-s, MX collision probe, MODE and the paging window all present as authored"

# --- palette: the 256-colour text stimulus ---
# PAPER is opcode 65, INK 66, BORDER 67; each takes one parameter, so
# each call is two bytes. The point of these assertions is that the
# parameter reached the database UNFOLDED - DRC declares all three as a
# generic value checked only against 0-255, and if that ever changes
# these fail rather than the interpreter silently receiving 200 AND 15.
$palBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\palette.ddb")
if ($palBytes[0] -ne 3) {
    throw "palette: DDB header version byte is $($palBytes[0]), expected 3 - the fixture is compiled WITH -v3"
}
foreach ($c in @(@{ n = 'INK 200';    b = [byte[]]@(66, 200) },
                 @{ n = 'PAPER 37';   b = [byte[]]@(65, 37) },
                 @{ n = 'BORDER 224'; b = [byte[]]@(67, 224) },
                 @{ n = 'INK 224';    b = [byte[]]@(66, 224) },
                 @{ n = 'PAPER 224';  b = [byte[]]@(65, 224) },
                 @{ n = 'INK 28';     b = [byte[]]@(66, 28) },
                 @{ n = 'INK 255';    b = [byte[]]@(66, 255) },
                 @{ n = 'PAPER 64';   b = [byte[]]@(65, 64) })) {
    if ((Find-ByteRuns $palBytes $c.b).Count -lt 1) {
        throw "palette: '$($c.n)' not present in tests\out\palette.ddb - DRC folded or rewrote the authored parameter"
    }
}
"palette.ddb: $($palBytes.Length) bytes, v$($palBytes[0]), 8 extended INK/PAPER/BORDER parameters survived compilation unfolded"

# The pressure process walks 200 distinct papers, which is more
# combinations than the 128-pair tilemap table holds. Assert a
# representative spread reached the DDB rather than trusting the
# generator, and assert the count so a truncated generation is caught.
$paperRuns = 0
for ($p = 16; $p -lt 216; $p++) {
    if ((Find-ByteRuns $palBytes ([byte[]]@(65, $p))).Count -ge 1) { $paperRuns++ }
}
if ($paperRuns -lt 200) {
    throw "palette: only $paperRuns of 200 pressure PAPER values present in tests\out\palette.ddb - the pressure process did not compile whole"
}
"palette.ddb: 200 distinct pressure PAPER values present - exceeds the 128-pair table"
# The Layer 2 card's own condacts. WINAT is opcode 82 (two parameters),
# WINSIZE 107 (two), PICTURE 84 (one), DISPLAY 28 (one). Asserted for the
# same reason as the colour values above: DRC rewrites some condacts'
# parameters silently, so "the DSF says so" is not evidence the
# interpreter will receive it. A rewrite here would leave the card
# drawing over the text, or not drawing at all, and the fixture would
# look merely odd rather than broken.
#
# THE BACKDROP PAIR IS LOAD-BEARING, not layout garnish. WINAT 0 0 with
# WINSIZE 16 80 is the card's exact footprint, cleared to red so that
# swatch 255 - the reserved transparent index - reads as a hole rather
# than as black. If those two ever drift from the card's real geometry
# the fixture silently stops testing transparency at all, so they are
# asserted alongside the picture condacts.
foreach ($c in @(@{ n = 'WINAT 0 0 (card footprint)';    b = [byte[]]@(82, 0, 0) },
                 @{ n = 'WINSIZE 16 80 (card footprint)'; b = [byte[]]@(107, 16, 80) },
                 @{ n = 'WINAT 16 0 (text window)';       b = [byte[]]@(82, 16, 0) },
                 @{ n = 'PICTURE 1';                      b = [byte[]]@(84, 1) },
                 @{ n = 'DISPLAY 0';                      b = [byte[]]@(28, 0) })) {
    if ((Find-ByteRuns $palBytes $c.b).Count -lt 1) {
        throw "palette: '$($c.n)' not present in tests\out\palette.ddb - the Layer 2 card's layout did not compile as authored"
    }
}
"palette.ddb: Layer 2 card layout present (backdrop WINAT 0 0, text WINAT 16 0, both WINSIZE 16 80, PICTURE 1, DISPLAY 0)"

# --- tmover: transparent tilemap paper + layer order ---------------
# THE COMPILED BYTES ARE ASSERTED, same rule as sfxdi/fontsw/palette
# above and for the same reason: DRC silently rewrites some condacts,
# and this project has shipped a fixture that tested nothing twice
# because the DSF was read instead of the database. Every claim the
# tmover run sheet makes rests on one of the runs below reaching the
# interpreter with the operand that was authored.
#
# GFX is opcode 87 ($57) and takes two parameters, so each call is three
# bytes: P1 then the sub-command. PAPER is 65 and INK 66, one parameter
# each, so each is two bytes.
$tmoBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\tmover.ddb")
if ($tmoBytes[0] -ne 2) {
    throw "tmover: DDB header version byte is $($tmoBytes[0]), expected 2 - this fixture stays V2: its PAUSE 0 timed holds would read as GETKEY under V3"
}
# The two layer-order calls. Each is authored EXACTLY ONCE in the DSF
# (processes 2 and 3; every other site calls that process), which is
# what makes these assertions falsifiable: break one in the source and
# the run below disappears from the database entirely, with no second
# copy left to mask it.
foreach ($c in @(@{ n = 'GFX 0 17 (picture on top)'; b = [byte[]]@(87, 0, 17) },
                 @{ n = 'GFX 1 17 (text on top)';    b = [byte[]]@(87, 1, 17) })) {
    if ((Find-ByteRuns $tmoBytes $c.b).Count -lt 1) {
        throw "tmover: '$($c.n)' not present in tests\out\tmover.ddb - DRC did not emit the authored GFX sub-command, and the fixture cannot flip the layer order"
    }
}
# The four bands' colours, asserted as the CONTIGUOUS paper+ink pairs
# they are authored as rather than as loose operands. A bare 'PAPER 227'
# two-byte run could be met by any 65 followed by any 227 anywhere in
# the database; the four-byte run is the band, and a band that lost its
# ink or gained a folded value fails here rather than on the glass.
#   227 = TXT_TRANSP_COLOUR, the one logical colour allowed to reach the
#         hardware transparent colour - as PAPER it is transparent
#         paper, as INK it is transparent glyphs.
#   11  = classic bright magenta, whose RRRGGGBB IS the transparent
#         value and which pal_colour now shifts to the dodge. It must
#         reach the database as 11, unfolded, or the band that proves it
#         is no longer a hole is testing some other colour.
foreach ($c in @(@{ n = 'band A: PAPER 227 + INK 15 (transparent paper)'; b = [byte[]]@(65, 227, 66, 15) },
                 @{ n = 'band B: PAPER 1 + INK 15 (opaque paper)';        b = [byte[]]@(65, 1, 66, 15) },
                 @{ n = 'band C: PAPER 1 + INK 227 (transparent glyphs)'; b = [byte[]]@(65, 1, 66, 227) },
                 @{ n = 'band D: PAPER 11 + INK 0 (must be magenta)';     b = [byte[]]@(65, 11, 66, 0) })) {
    if ((Find-ByteRuns $tmoBytes $c.b).Count -lt 1) {
        throw "tmover: '$($c.n)' not present in tests\out\tmover.ddb - DRC folded or rewrote the authored colour pair"
    }
}
# The bare operands too, so a failure above can be read: if the pair is
# missing but the operand is present, the ink moved; if the operand is
# missing as well, DRC folded the value itself - which is exactly what
# tests\palette.dsf's own assertions exist to catch.
foreach ($c in @(@{ n = 'PAPER 227'; b = [byte[]]@(65, 227) },
                 @{ n = 'INK 227';   b = [byte[]]@(66, 227) },
                 @{ n = 'PAPER 11';  b = [byte[]]@(65, 11) })) {
    if ((Find-ByteRuns $tmoBytes $c.b).Count -lt 1) {
        throw "tmover: '$($c.n)' not present in tests\out\tmover.ddb - DRC folded or rewrote the authored parameter"
    }
}
# The card, and the redraw the whole fixture exists to test. PICTURE is
# 84 and DISPLAY 28; the DSF issues the pair three times (the first
# draw, state 3's redraw WHILE FLIPPED, and the DRAW verb), and state
# 3 is the Task 3 regression: a picture operation must not revert a
# flipped layer order.
foreach ($c in @(@{ n = 'PICTURE 1'; b = [byte[]]@(84, 1) },
                 @{ n = 'DISPLAY 0'; b = [byte[]]@(28, 0) })) {
    if ((Find-ByteRuns $tmoBytes $c.b).Count -lt 1) {
        throw "tmover: '$($c.n)' not present in tests\out\tmover.ddb - the card would never be drawn and no band could be judged"
    }
}
# The RESTART leg. GOTO is opcode 37 and RESTART 117, both one byte of
# operand apart, so 'GOTO 0 + RESTART' is the three-byte run 37,0,117.
# It is authored twice - state 4 of the choreography and the RESET verb
# - and it is the ONLY way this fixture reaches h_restart, which is the
# site the owner ruled must LEAVE the layer order alone (2026-08-18).
# Without this run in the database state 4 proves nothing at all, and a
# bare 117 opcode byte would match almost anywhere.
$tmoRestart = Find-ByteRuns $tmoBytes ([byte[]]@(37, 0, 117))
if ($tmoRestart.Count -lt 2) {
    throw "tmover: found $($tmoRestart.Count) 'GOTO 0 + RESTART' runs (25 00 75) in tests\out\tmover.ddb, expected 2 - the choreography's RESTART leg and the RESET verb both need one, and the layer-order-survives-RESTART check has nothing to stand on without them"
}
# The RAMLOAD leg, the other half of the same claim. RAMLOAD is opcode
# 63 and takes one parameter, so 'RAMLOAD 255' is the two-byte run
# 63,255. Authored twice - state 6 of the choreography and the RECAL
# verb - and it is the only route this fixture has to the same-part
# reload path, which the owner ruled must ALSO leave the layer order
# alone (2026-08-18).
$tmoRamload = Find-ByteRuns $tmoBytes ([byte[]]@(63, 255))
if ($tmoRamload.Count -lt 2) {
    throw "tmover: found $($tmoRamload.Count) 'RAMLOAD 255' runs (3F FF) in tests\out\tmover.ddb, expected 2 - state 6 and the RECAL verb both need one, and the layer-order-survives-RAMLOAD check has nothing to stand on without them"
}
# The timed holds. PAUSE is 35 and 0 means 256 frames in a V2 database
# (h_pause, src\overlay0.asm); DRC's duration scaling multiplies by 0.6
# and so leaves 0 alone. Twelve are authored - two in the reset
# observation window and two in each of the five held choreography
# states - and without them the states flash past faster than a capture
# can land in one. Pinned at exactly 12 rather than bounded, so a lost
# hold is caught; a coincidental 35,0 pair elsewhere in the database
# would also move this count, in which case check WHICH holds are still
# authored before changing the number.
$tmoPause = Find-ByteRuns $tmoBytes ([byte[]]@(35, 0))
if ($tmoPause.Count -ne 12) {
    throw "tmover: expected exactly 12 'PAUSE 0' holds (23 00); found $($tmoPause.Count) - the timed choreography cannot be read by a timed capture without them"
}
"tmover.ddb: $($tmoBytes.Length) bytes, v$($tmoBytes[0]), GFX 0/1 17, the four PAPER/INK band pairs (227 transparent, 1 opaque, 227 ink, 11 magenta), PICTURE/DISPLAY, 12 PAUSE holds, 2 GOTO 0 + RESTART and 2 RAMLOAD 255 runs all present as authored"

# --- sfxlong: the SD-streamed sampled-effect wire fixture ---
# THE COMPILED BYTES ARE ASSERTED, same rule as sfxdi/fontsw above: DRC
# can silently rewrite condacts, so what the interpreter actually
# receives is verified here rather than assumed from the DSF. SFX is
# opcode 18 = $12, two parameters, so each call is three bytes. Task
# 14b added PICTURE (84), DISPLAY (28), SAVE (25) and LOAD (26), all
# one-parameter condacts (two bytes each), plus the SFX 3 x / SFX 1 9
# sub-commands - same guard, same idiom the sfxdi/l2holes blocks
# already use for their own PICTURE 1 / DISPLAY 0 checks. The 2026-08-09
# bench screen-discipline pass put a CLS (opcode 29, no parameter) ahead
# of every verb's action and added CLR (DISPLAY with a non-zero
# argument, which clears Layer 2 to transparent - see src\overlay2.asm
# h_display) - both checked below as adjacent-byte runs anchored on a
# verb whose action byte sequence is otherwise unique in this DDB, the
# same anchoring idiom Find-MaskedRuns's own header describes for the
# sfxdi ANYKEY checks.
$sfxLongBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\sfxlong.ddb")
if ($sfxLongBytes[0] -ne 3) {
    throw "sfxlong: DDB header version byte is $($sfxLongBytes[0]), expected 3 - the fixture is compiled WITH -v3"
}
foreach ($s in @(@{ n = 'SFX 1 1 (PLAY1, effect 1 once)';    b = [byte[]]@(18, 1, 1) },
                 @{ n = 'SFX 1 2 (LOOP1, effect 1 looped)';   b = [byte[]]@(18, 1, 2) },
                 @{ n = 'SFX 2 1 (PLAY2, effect 2 once)';    b = [byte[]]@(18, 2, 1) },
                 @{ n = 'SFX 2 2 (LOOP2, effect 2 looped)';   b = [byte[]]@(18, 2, 2) },
                 @{ n = 'SFX 3 1 (PLAY3, effect 3 once)';    b = [byte[]]@(18, 3, 1) },
                 @{ n = 'SFX 3 2 (LOOP3, effect 3 looped)';   b = [byte[]]@(18, 3, 2) },
                 @{ n = 'SFX 1 9 (VID, video 1 once)';       b = [byte[]]@(18, 1, 9) },
                 @{ n = 'SFX 0 5 (STOP, stop-all)';          b = [byte[]]@(18, 0, 5) },
                 @{ n = 'PICTURE 1 (PIC)';                   b = [byte[]]@(84, 1) },
                 @{ n = 'DISPLAY 0 (PIC)';                   b = [byte[]]@(28, 0) },
                 @{ n = 'SAVE 0 (SAVE)';                     b = [byte[]]@(25, 0) },
                 @{ n = 'LOAD 0 (LOAD)';                     b = [byte[]]@(26, 0) },
                 @{ n = 'CLS + DISPLAY 1 (CLR, the L2/text clear verb)';      b = [byte[]]@(29, 28, 1) },
                 @{ n = 'CLS + SFX 0 5 (STOP, CLS precedes the verb action)'; b = [byte[]]@(29, 18, 0, 5) })) {
    if ((Find-ByteRuns $sfxLongBytes $s.b).Count -lt 1) {
        throw "sfxlong: '$($s.n)' not present in tests\out\sfxlong.ddb - DRC did not emit the authored condact"
    }
}
# Boot autoplay (/PRO 6) issues SFX 1 2 a second time, ahead of the GOTO -
# so the loop sub must occur at least twice in total: once in LOOP1's
# verb entry and once in the boot autoplay entry. Confirms the autoplay
# trigger compiled, not just the verb.
$loop1Hits = (Find-ByteRuns $sfxLongBytes ([byte[]]@(18, 1, 2))).Count
if ($loop1Hits -lt 2) {
    throw "sfxlong: expected SFX 1 2 (18 01 02) at least twice (the LOOP1 verb and the boot autoplay trigger); found $loop1Hits"
}
"sfxlong.ddb: v$($sfxLongBytes[0]), SFX 1 1 / 1 2 / 2 1 / 2 2 / 3 1 / 3 2 / 1 9 / 0 5 all present, PICTURE 1 / DISPLAY 0 / SAVE 0 / LOAD 0 all present, CLS precedes CLR's DISPLAY 1 and STOP's SFX 0 5, SFX 1 2 occurs $loop1Hits times (verb + boot autoplay)"

# --- sfx2: the two-channel sampled-effect API fixture ---
# THE COMPILED BYTES ARE ASSERTED, same rule as sfxdi/sfxlong/fontsw
# above, and here it is load-bearing rather than routine: sub-commands
# 11-16 are new, and a DRC that clamped, remapped or dropped an unknown
# SFX sub-command would ship a fixture that silently tests the old
# single-channel behaviour instead. SFX is opcode 18 = $12, two
# parameters, so each call is three bytes.
$aysRegBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\aysreg.ddb")
# --- aysreg: every stimulus condact as compiled. BEEP 100 120 arrives
# tone first, duration halved by NDRC (64 120 50).
foreach ($s in @(@{ n = 'SFX 1 7 (STEADY)'; b = [byte[]]@(18, 1, 7) },
                 @{ n = 'SFX 2 7 (WRAP)';   b = [byte[]]@(18, 2, 7) },
                 @{ n = 'SFX 1 1 (ZAP)';    b = [byte[]]@(18, 1, 1) },
                 @{ n = 'BEEP 100 120 (BLEEP)'; b = [byte[]]@(64, 120, 50) },
                 @{ n = 'SFX 0 5 (STOPFX)'; b = [byte[]]@(18, 0, 5) },
                 @{ n = 'SFX 0 8 (STOPM)';  b = [byte[]]@(18, 0, 8) },
                 @{ n = 'SFX 1 9 (MOVIE)';  b = [byte[]]@(18, 1, 9) })) {
    if ((Find-ByteRuns $aysRegBytes $s.b).Count -ne 1) {
        throw "aysreg: '$($s.n)' not present exactly once in tests\out\aysreg.ddb - DRC did not emit the authored condact"
    }
}
"aysreg.ddb: v$($aysRegBytes[0]), SFX 1 7 / 2 7 / 1 1 / 0 5 / 0 8 / 1 9 and BEEP (64 120 50) each present once"

$sfx2Bytes = [System.IO.File]::ReadAllBytes("$root\tests\out\sfx2.ddb")
if ($sfx2Bytes[0] -ne 3) {
    throw "sfx2: DDB header version byte is $($sfx2Bytes[0]), expected 3 - the fixture is compiled WITH -v3"
}
foreach ($s in @(@{ n = 'SFX 1 1 (PLAY1, auto, once)';        b = [byte[]]@(18, 1, 1) },
                 @{ n = 'SFX 1 2 (LOOP1, auto, looped)';      b = [byte[]]@(18, 1, 2) },
                 @{ n = 'SFX 2 1 (PLAY2, auto, once)';        b = [byte[]]@(18, 2, 1) },
                 @{ n = 'SFX 2 2 (LOOP2, auto, looped)';      b = [byte[]]@(18, 2, 2) },
                 @{ n = 'SFX 3 1 (the third, uncached effect)'; b = [byte[]]@(18, 3, 1) },
                 @{ n = 'SFX 1 11 (PIN1, channel 1, once)';   b = [byte[]]@(18, 1, 11) },
                 @{ n = 'SFX 1 12 (PIN1L, channel 1, looped)'; b = [byte[]]@(18, 1, 12) },
                 @{ n = 'SFX 2 13 (PIN2, channel 2, once)';   b = [byte[]]@(18, 2, 13) },
                 @{ n = 'SFX 2 14 (PIN2L, channel 2, looped)'; b = [byte[]]@(18, 2, 14) },
                 @{ n = 'SFX 0 15 (STOP1, stop channel 1)';   b = [byte[]]@(18, 0, 15) },
                 @{ n = 'SFX 0 16 (STOP2, stop channel 2)';   b = [byte[]]@(18, 0, 16) },
                 @{ n = 'SFX 0 5 (STOP, the stop-all superset)'; b = [byte[]]@(18, 0, 5) })) {
    if ((Find-ByteRuns $sfx2Bytes $s.b).Count -lt 1) {
        throw "sfx2: '$($s.n)' not present in tests\out\sfx2.ddb - DRC did not emit the authored condact"
    }
}
# The STEAL verb is a THREE-CONDACT sequence and its order is the whole
# test (loop first, then the one-shot, then the uncached third effect):
# assert the three land contiguously, so a DRC reorder or an inserted
# condact cannot quietly turn it into a different experiment.
$stealRun = [byte[]]@(18, 1, 2, 18, 2, 1, 18, 3, 1)
if ((Find-ByteRuns $sfx2Bytes $stealRun).Count -ne 1) {
    throw "sfx2: expected exactly one contiguous STEAL sequence (SFX 1 2 + SFX 2 1 + SFX 3 1); found $((Find-ByteRuns $sfx2Bytes $stealRun).Count)"
}
# Likewise the pin-reject sequence: pin channel 1, pin channel 2, then
# an auto trigger with nowhere to go.
$bothRun = [byte[]]@(18, 1, 12, 18, 2, 14, 18, 3, 1)
if ((Find-ByteRuns $sfx2Bytes $bothRun).Count -ne 1) {
    throw "sfx2: expected exactly one contiguous pin-reject sequence (SFX 1 12 + SFX 2 14 + SFX 3 1); found $((Find-ByteRuns $sfx2Bytes $bothRun).Count)"
}
# Boot autoplay (/PRO 6) issues SFX 1 2 + SFX 2 2 as a pair, and the DUO
# verb issues the same pair - so that two-condact run must occur twice.
$duoRun = [byte[]]@(18, 1, 2, 18, 2, 2)
$duoHits = (Find-ByteRuns $sfx2Bytes $duoRun).Count
if ($duoHits -ne 2) {
    throw "sfx2: expected exactly two 'SFX 1 2 + SFX 2 2' pairs (the DUO verb and the boot autoplay); found $duoHits"
}
"sfx2.ddb: v$($sfx2Bytes[0]), subs 1/2/5 and all six of 11-16 present as authored, STEAL and pin-reject sequences contiguous, DUO pair occurs $duoHits times (verb + boot autoplay)"

# --- sfxst: every verb's SFX condact as compiled (opcode 18 = $12, three
# bytes each). Subs 17-20 are new; a DRC that clamped or remapped an
# unknown sub-command, or a level of 0 / 255, would ship a fixture that
# tests nothing. Each triple must occur exactly once.
$sfxStBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\sfxst.ddb")
if ($sfxStBytes[0] -ne 3) {
    throw "sfxst: DDB header version byte is $($sfxStBytes[0]), expected 3 - the fixture is compiled WITH -v3"
}
$sfxStAsserts = @(
    @{ n = 'PLAY1';  b = @(1, 11) },   @{ n = 'PLAY2';  b = @(2, 13) },
    @{ n = 'PLAY3';  b = @(3, 13) },   @{ n = 'LOOP4';  b = @(4, 14) },
    @{ n = 'LOOP7';  b = @(7, 12) },   @{ n = 'PLAY5';  b = @(5, 11) },
    @{ n = 'PLAY6';  b = @(6, 11) },   @{ n = 'LOOP6';  b = @(6, 12) },
    @{ n = 'LOOP1';  b = @(1, 12) },
    @{ n = 'V1FULL'; b = @(255, 17) }, @{ n = 'V1HALF'; b = @(128, 17) },
    @{ n = 'V1QTR';  b = @(64, 17) },  @{ n = 'V1OFF';  b = @(0, 17) },
    @{ n = 'V2FULL'; b = @(255, 18) }, @{ n = 'V2HALF'; b = @(128, 18) },
    @{ n = 'V2QTR';  b = @(64, 18) },  @{ n = 'V2OFF';  b = @(0, 18) },
    @{ n = 'PANL';   b = @(0, 19) },   @{ n = 'PANC';   b = @(128, 19) },
    @{ n = 'PANR';   b = @(255, 19) },
    @{ n = 'PAN2L';  b = @(0, 20) },   @{ n = 'PAN2C';  b = @(128, 20) },
    @{ n = 'PAN2R';  b = @(255, 20) }, @{ n = 'PL1B'; b = @(1, 13) },
    @{ n = 'PL2A'; b = @(2, 11) },   @{ n = 'PL3A'; b = @(3, 11) },
    @{ n = 'STOP';   b = @(0, 5) },    @{ n = 'VID';    b = @(1, 9) }
)
foreach ($s in $sfxStAsserts) {
    $hits = (Find-ByteRuns $sfxStBytes ([byte[]]@(18, $s.b[0], $s.b[1]))).Count
    if ($hits -ne 1) {
        throw "sfxst: $($s.n) (SFX $($s.b[0]) $($s.b[1])) found $hits times in tests\out\sfxst.ddb, expected exactly 1 - DRC did not emit the authored condact"
    }
}
"sfxst.ddb: v$($sfxStBytes[0]), all $($sfxStAsserts.Count) verb condacts (subs 5/9/11/12/13/14/17/18/19/20, incl. LOOP6/LOOP1 on 12) present exactly once as authored"

# ---- DRC's -D debug marker, both halves of the contract -------------
# HALF ONE: what DRC EMITS. tests\debugflag.dsf has three DEBUG lines;
# with -d they must arrive as three bare $DC opcode bytes at the
# authored positions and nothing else. Message numbers are masked out
# (DRC reallocates those whenever any string in a DSF is edited) but
# every opcode is pinned.
$dbgPlain = [System.IO.File]::ReadAllBytes("$root\tests\out\debugflag.ddb")
$dbgDebug = [System.IO.File]::ReadAllBytes("$root\tests\out\debugflag-debug.ddb")
# ZERO PARAMETERS, proved rather than assumed: one --to-json pass, two
# --from-json runs, three DEBUG lines, three bytes. Anything with an
# operand would make this 6 or 9 - and an interpreter that skipped only
# the opcode of an operand-carrying marker would desynchronise the whole
# entry stream.
if (($dbgDebug.Length - $dbgPlain.Length) -ne 3) {
    throw ("debugflag: -d grew the DDB by $($dbgDebug.Length - $dbgPlain.Length) bytes " +
           "(plain $($dbgPlain.Length), -d $($dbgDebug.Length)), expected exactly 3 for three DEBUG lines - " +
           "DRC's fake debug condact is no longer a bare zero-parameter opcode")
}
# PRO 1: DEBUG ($DC) / ISNDONE (115 = $73) / MESSAGE n (38 = $26) /
# DONE (22 = $16). The marker must not mark the table done: NextDAAD's
# dispatcher stamps done BEFORE dispatch for any Action row, and $DC's
# low seven bits are 92 = NEWTEXT, an Action - so a marker that reached
# the condact table would fail this ISNDONE and take the fixture's
# second entry ("FAIL") instead.
if ((Find-MaskedRuns $dbgDebug @(0xDC, 0x73, 0x26, $null, 0x16)).Count -ne 1) {
    throw "debugflag: expected exactly one 'DEBUG + ISNDONE + MESSAGE n + DONE' (DC 73 26 ?? 16) in tests\out\debugflag-debug.ddb"
}
if ((Find-MaskedRuns $dbgPlain @(0x73, 0x26, $null, 0x16)).Count -ne 1 -or
    (Find-ByteRuns $dbgPlain ([byte[]]@(0xDC, 0x73))).Count -ne 0) {
    throw "debugflag: without -d the same entry must be plain 'ISNDONE + MESSAGE n + DONE' (73 26 ?? 16) with no marker - the compiler is no longer dropping the fake DEBUG condact"
}
# PRO 2 (never executed - only PRO 0 runs by itself and nothing does
# PROCESS 2) is THE AMBIGUITY CHECK, in bytes: a real NEWTEXT sits
# between two markers, and it is $5C, not $DC. $DC's other possible
# reading is NEWTEXT with the indirection bit, and DRB only sets that
# bit on a condact that HAS parameters (drb.php:1130) while NEWTEXT has
# none (DRF's own table, checked row by row by check-cprops.ps1) - so
# intercepting $DC cannot shadow any real condact. The trailing $16 is
# PRO 1's fallback DONE, immediately before PRO 2's entry.
if ((Find-ByteRuns $dbgDebug ([byte[]]@(0x16, 0xDC, 0x5C, 0xDC, 0xFF))).Count -ne 1) {
    throw "debugflag: expected exactly one 'DEBUG + NEWTEXT + DEBUG' (DC 5C DC) run in tests\out\debugflag-debug.ddb - the marker and a real NEWTEXT must be distinguishable in the byte stream"
}
if ((Find-ByteRuns $dbgPlain ([byte[]]@(0x16, 0x5C, 0xFF))).Count -ne 1) {
    throw "debugflag: expected exactly one bare NEWTEXT (5C) entry in tests\out\debugflag.ddb"
}
}

# HALF TWO: what the INTERPRETER does with it, read out of the emitted
# image the same way tests\dma_contract.py reads the DMA kernels.
# eng_exec (src\engine.asm) must test for $DC BEFORE the $7F indirection
# mask and loop back to its own fetch, so the marker is consumed without
# reaching cprops/cdisp at all. In emitted bytes that is:
#   .fetch: CD lo hi     call rd_next
#           32 lo hi     ld (curOpcode), a
#           FE FF        cp $FF          (entry terminator)
#           CA lo hi     jp z, .endentry
#           FE DC        cp $DC          <- the marker test
#           28 F1        jr z, .fetch    (-15, back to the call)
#           E6 7F        and $7F         <- the mask it must precede
# The jr displacement is recomputed here rather than hard-coded, so the
# check says "the skip goes back to the fetch" instead of "the byte is
# F1". Same skip-with-a-warning rule as the DMA contracts above: a
# tree with no build yet is not a failure. The checks below on build\
# bytes are their own step ($nexStep).
if (Test-Path "$root\build\nextdaad.nex") {
if (Test-StepRun $nexStep) {
    $nex = [System.IO.File]::ReadAllBytes("$root\build\nextdaad.nex")
    $guard = Find-MaskedRuns $nex @(0xFE, 0xFF, 0xCA, $null, $null, 0xFE, 0xDC, 0x28, $null, 0xE6, 0x7F)
    if ($guard.Count -ne 1) {
        throw ("debug marker: expected exactly one 'cp `$FF / jp z / cp `$DC / jr z / and `$7F' dispatcher guard in build\nextdaad.nex, found $($guard.Count) - " +
               "eng_exec no longer intercepts DRC's debug condact ahead of the indirection mask, so a -D compile would run NEWTEXT at every marker")
    }
    $g = $guard[0]
    $disp = $nex[$g + 8]
    if ($disp -gt 127) { $disp -= 256 }
    $target = $g + 9 + $disp                  # PC after the 2-byte jr, plus displacement
    if ($target -ne ($g - 6) -or $nex[$g - 6] -ne 0xCD -or $nex[$g - 3] -ne 0x32) {
        throw ("debug marker: the `$DC skip in build\nextdaad.nex jumps to offset $target, expected $($g - 6) - " +
               "the re-fetch must land on eng_exec's own 'call rd_next', or a skipped marker leaves the stream pointer wrong")
    }
    "debugflag: -d adds exactly 3 bytes (DC x3, no operands); NEWTEXT stays 5C; eng_exec guard at nex offset $g re-fetches to $target"

    # --- Layer 2 transparency contract (SP18 Priority 0) ---
    # NR $14 is a COLOUR compare against the top 8 bits of the 9-bit palette
    # entry (wiki Global_Transparency_Colour_Register: "compared only by the
    # MSB bits of the final colour"; chapter-next-tilemap.tex:357). $E3 is the
    # hardware reset value and the conventional chroma-key. The reserved PIXEL
    # index is 255 and is a different kind of thing entirely - the two used to
    # be the same number (254) and that was the whole defect.

    # nextreg NR_L2_TRANSP($14), L2_TRANSP_COLOUR($E3)  ->  ED 91 14 E3
    $tr = Find-ByteRuns $nex ([byte[]]@(0xED, 0x91, 0x14, 0xE3))
    if ($tr.Count -lt 1) {
        throw "L2 transparency: no 'nextreg `$14,`$E3' in build\nextdaad.nex - Layer 2 is not on the standard transparent colour"
    }
    $old = Find-ByteRuns $nex ([byte[]]@(0xED, 0x91, 0x14, 0xFE))
    if ($old.Count -ne 0) {
        throw "L2 transparency: found $($old.Count) 'nextreg `$14,`$FE' write(s) - the old cream transparency colour is still being programmed"
    }

    # l2_pal9_stamp: index 255 <- colour $E3, priority bit clear.
    #   ED 91 40 FF   nextreg NR_PAL_INDEX,  L2_TRANSP_INDEX
    #   ED 91 44 E3   nextreg NR_PAL_VALUE9, L2_TRANSP_COLOUR
    #   ED 91 44 00   nextreg NR_PAL_VALUE9, 0   (blue LSB 0, priority 0)
    $stamp = Find-ByteRuns $nex ([byte[]]@(0xED,0x91,0x40,0xFF, 0xED,0x91,0x44,0xE3, 0xED,0x91,0x44,0x00))
    if ($stamp.Count -ne 1) {
        throw "L2 transparency: expected exactly one index-255/colour-`$E3 palette stamp, found $($stamp.Count) - l2_pal9_stamp is not reserving the right entry (or is not clearing the NR `$44 priority bit, chapter-next-palette.tex:279)"
    }

    # tm_clear_blank must set the ORDINARY default attribute, not the old
    # pair-127 "transparent" attribute. Pair 127's paper is dadPalette[7],
    # so the old value painted opaque DAAD white over every uncovered cell
    # - proved 2026-08-06 by recolouring dadPalette[7] green.
    #   3E 00      ld a, TM_ATTR_DEFAULT (reserved pair 0)
    #   32 lo hi   ld (tmAttr), a
    #   3E 20      ld a, GLYPH_SPACE
    #   C3 lo hi   jp tm_fill_rect
    # NOTE: >= 1, not == 1. src\debug.asm's dbg_bar_white independently
    # emits the identical four instructions (ld a,TM_ATTR_DEFAULT /
    # ld (tmAttr),a / ld a,GLYPH_SPACE / jp tm_fill_rect), so this pattern
    # legitimately appears twice in different pages. Do NOT tighten this
    # to an exact count - it will fail for the wrong reason. The
    # load-bearing half of this check is the attribute-254 scan below,
    # which must stay at 0.
    $blank = Find-MaskedRuns $nex @(0x3E, 0x00, 0x32, $null, $null, 0x3E, 0x20, 0xC3)
    if ($blank.Count -lt 1) {
        throw "tm_clear_blank: no 'ld a,0 / ld (tmAttr),a / ld a,`$20 / jp tm_fill_rect' sequence in build\nextdaad.nex - the tilemap blank is not using the default black-paper attribute"
    }
    $stale = Find-MaskedRuns $nex @(0x3E, 0xFE, 0x32, $null, $null, 0x3E, 0x20, 0xC3)
    if ($stale.Count -ne 0) {
        throw "tm_clear_blank: the old attribute-254 clear is still present - uncovered cells will still paint opaque DAAD white"
    }

    # SP18 item 7 / Task 10 landed channel 2's CTC plumbing, so this
    # now runs unconditionally on every harness invocation.
    Assert-SfxDualChannel $nex
    Assert-SfxRingLayout $nex
    Assert-SfxPairFeeders $nex
    Assert-SfxTabCells $nex
    Assert-SfxStereoLoader $nex
    Assert-SfxModeSites $nex
    Assert-SfxLevelSubs $nex
    Assert-SfxLoopAfterWait
    Complete-Step $nexStep
}
}
else {
    "WARNING: no build\nextdaad.nex - eng_exec debug-marker guard check SKIPPED (run .\build.ps1 first)"
    "debugflag: -d adds exactly 3 bytes (DC x3, no operands); NEWTEXT stays 5C"
}

# DAAD V3 fixture. Compiled with -v3 like most fixtures here; its value
# is the V3 condacts it exercises, not the header byte. Exercises the
# three V3 opcodes (XMES 120, INDIR 122, SETAT 124), both attribute
# banks, PAUSE 0 as GETKEY, flag 53's bits 0/4/5 and SYNONYM's V3 done-
# semantics; the DSF's own header lists which flag carries which answer.
# Only -V3 makes it the active GAME.DDB (sd\V3\).
#
# tests\v3probe.dsf will NOT compile without -v3: DRF rejects '@' on a
# second parameter and rejects GETKEY outside V3. Do not "simplify"
# this to reuse the plain invocation above.
#
if ($runFx) {
$v3probeWork = Join-Path $root 'tests\out\v3probe-work'
Remove-Item $v3probeWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $v3probeWork | Out-Null
Copy-Item "$PSScriptRoot\v3probe.dsf" "$v3probeWork\NDV3.DSF" -Force
Push-Location $v3probeWork
try {
    & $ndrc @drcTarget EN NDV3.DSF NDV3.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (v3probe)" }
    $v3hdr = [System.IO.File]::ReadAllBytes("$v3probeWork\NDV3.DDB")
    if ($v3hdr[0] -ne 3) {
        throw "v3probe DDB header byte 0 is $($v3hdr[0]), expected 3 - did -v3 reach ndrc?"
    }
    # The three SETAT sites, emitted by ndrc directly: 0 1 twice, 0 2 once.
    # No tagged-LET stand-in may remain (51 250 was the old tag).
    $setat01 = (Find-ByteRuns $v3hdr ([byte[]]@(124, 0, 1))).Count
    $setat02 = (Find-ByteRuns $v3hdr ([byte[]]@(124, 0, 2))).Count
    if ($setat01 -ne 2 -or $setat02 -ne 1) {
        throw "v3probe: expected SETAT 0 1 twice and SETAT 0 2 once (opcode 124), found $setat01 and $setat02 - the fixture no longer says what its header says"
    }
    if ((Find-ByteRuns $v3hdr ([byte[]]@(51, 250))).Count -ne 0) {
        throw "v3probe: a LET 250 n stand-in tag survives in the image - the SETAT stand-in was retired, author SETAT directly"
    }
    Move-Item NDV3.DDB "$root\tests\out\v3probe.ddb" -Force
    # The XMES probe always compiles an xmessage, so 0.XMB is always
    # emitted here - no Test-Path guard, an absence would be a real
    # regression worth throwing on.
    Move-Item '0.XMB' "$root\tests\out\v3probe.xmb" -Force
}
finally { Pop-Location }

# ===================================================================
# UTO'S OWN DAAD COMPLIANCE TEST - the one third-party fixture here
# ===================================================================
# tools\TEST.DSF is Uto's TestUnitDAAD - the DAAD compliance test
# written by the author of the DRC compiler this project targets, "to
# test compatibility of the new interpreters". Compiled IN PLACE from
# tools\ (gitignored, owner-supplied) BOTH ways, like every other
# fixture above - so a DSF or toolchain break is caught on a plain run -
# with only -Uto / -UtoV3 making either DDB the active GAME.DDB.
#
# GPL-3.0 - CONSUMED, NEVER REDISTRIBUTED. See the licence paragraph in
# the switch documentation at the top of this file. Neither the source
# nor either compiled DDB may be committed: the source stays in
# gitignored tools\, the DDBs land in gitignored tests\out\ and are
# staged into gitignored sd\. Do not copy the DSF into tests\.
#
# WHY TWO BUILDS. The file is titled a V2 test and its non-visual half
# is pure V2, but it also carries two #ifdef "V3" blocks. DRF's -v3
# defines the symbol V3 (its "[additional symbols]" mechanism, confirmed
# against DRF 0.40), so -v3 both raises the header version byte to 3 AND
# switches those blocks in. The two builds are therefore genuinely
# different tests, not the same test at two header bytes, and each gets
# its own leg folder.
#
# THE COMPILED BYTES ARE ASSERTED, same rule as sfxdi above: the whole
# point of a third-party fixture is that it says what its author wrote,
# so the things that would silently hollow it out are re-read out of the
# DDB rather than assumed.
#   header byte 0 - 2 for the V2 build, 3 for the V3 build;
#   the V3-only condacts - the three SETAT sites (opcode 124 = $7C,
#     attribute 16, ops set/clear/toggle) must be present exactly once
#     each in the V3 image and ABSENT ENTIRELY from the V2 image. That
#     pair is what proves #ifdef "V3" resolved the way each build
#     intends; without the negative half a V2 build that silently
#     compiled the V3 blocks would look identical from the outside;
#   GETKEY - the compiler compiles the V3 GETKEY keyword down to PAUSE 0
#     ($23 $00), which is exactly the byte pair the interpreter reads as
#     GETKEY under V3 and as a zero-length pause under V2. Asserted
#     present (followed by its PRINT of flag 60) in the V3 image and
#     absent from the V2 one;
#   the boot chain - RESET, CLEAR 100/101/102, SET 200 followed by
#     PROCESS 1 and EXIT 0. This fixture takes NO typed input: /PRO 0
#     runs the whole test at boot and restarts. If that chain is not in
#     the image the leg boots to a prompt and tests nothing, which is
#     the vacuous shape worth asserting against.
#
# ABSENT SOURCE. tools\ is gitignored and owner-supplied, so a fresh
# clone will not have TEST.DSF until the owner downloads it. A plain run
# then WARNS and skips both compiles (it must not break every other
# fixture over an optional third-party file); asking for -Uto/-UtoV3
# without it THROWS, with the URL. Same shape as every other
# owner-provisioned input this script consumes.
$utoDsf = "$root\tools\TEST.DSF"
$utoUrl = 'https://github.com/Utodev/TestUnitDAAD'
$utoBuilt = $false
$utoSetat = @(@{ n = 'SETAT 16 1 (set)';    b = [byte[]]@(124, 16, 1) },
              @{ n = 'SETAT 16 0 (clear)';  b = [byte[]]@(124, 16, 0) },
              @{ n = 'SETAT 16 2 (toggle)'; b = [byte[]]@(124, 16, 2) })
# GETKEY -> PAUSE 0, pinned by the PRINT 60 that reads the key back.
$utoGetkey = [byte[]]@(35, 0, 53, 60)
# RESET, CLEAR 100, CLEAR 101, CLEAR 102, SET 200 - the head of /PRO 0.
$utoBoot = [byte[]]@(127, 48, 100, 48, 101, 48, 102, 47, 200)

function Assert-UtoImage {
    # $Ver = expected header byte 0; $WantV3 = whether the #ifdef "V3"
    # blocks should have compiled in.
    param([string]$Path, [int]$Ver, [bool]$WantV3)
    $b = [System.IO.File]::ReadAllBytes($Path)
    if ($b[0] -ne $Ver) {
        throw "utotest: DDB header byte 0 is $($b[0]), expected $Ver - did the -v3 flag reach ndrc (or reach it when it should not have)?"
    }
    foreach ($s in $utoSetat) {
        $n = (Find-ByteRuns $b $s.b).Count
        if ($WantV3 -and $n -ne 1) {
            throw "utotest V3 build: expected exactly one '$($s.n)' (opcode 124) in $Path, found $n - the #ifdef ""V3"" block did not compile in"
        }
        if ((-not $WantV3) -and $n -ne 0) {
            throw "utotest V2 build: '$($s.n)' present in $Path - the #ifdef ""V3"" block compiled into a build that must stay V2"
        }
    }
    $g = (Find-ByteRuns $b $utoGetkey).Count
    if ($WantV3 -and $g -ne 1) {
        throw "utotest V3 build: expected exactly one GETKEY (compiled as PAUSE 0 + PRINT 60, 23 00 35 3C) in $Path, found $g"
    }
    if ((-not $WantV3) -and $g -ne 0) {
        throw "utotest V2 build: a GETKEY (23 00 35 3C) is present in $Path - that block must not compile without -v3"
    }
    if ((Find-ByteRuns $b $utoBoot).Count -ne 1) {
        throw "utotest: the /PRO 0 boot chain (RESET, CLEAR 100/101/102, SET 200) is not in $Path exactly once - the fixture would not self-start"
    }
    foreach ($s in @(@{ n = 'PROCESS 1'; b = [byte[]]@(75, 1) },
                     @{ n = 'EXIT 0';    b = [byte[]]@(110, 0) },
                     @{ n = 'DOALL 1';   b = [byte[]]@(85, 1) })) {
        if ((Find-ByteRuns $b $s.b).Count -lt 1) {
            throw "utotest: '$($s.n)' not present in $Path"
        }
    }
    return $b.Length
}

if (-not (Test-Path -LiteralPath $utoDsf)) {
    if ($Uto -or $UtoV3) {
        throw "-Uto/-UtoV3 need tools\TEST.DSF and it is not there. It is Uto's TestUnitDAAD (GPL-3.0), a third-party file this repository deliberately does NOT vendor - download it from $utoUrl and put TEST.DSF in tools\, then re-run."
    }
    "WARNING: tools\TEST.DSF absent - Uto's third-party compliance test not built (download from $utoUrl into tools\ to enable -Uto/-UtoV3)"
}
else {
    $utotestWork = Join-Path $root 'tests\out\utotest-work'
    Remove-Item $utotestWork -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $utotestWork | Out-Null
    Copy-Item $utoDsf "$utotestWork\NDUTO.DSF" -Force
    Push-Location $utotestWork
    try {
        # No -auto-tokens: third-party compliance source compiled as its
        # author expects.
        & $ndrc @drcTarget EN NDUTO.DSF NDUTO.DDB
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (utotest V2)" }
        Move-Item NDUTO.DDB "$root\tests\out\utotest.ddb" -Force
    }
    finally { Pop-Location }
    $utoV2Len = Assert-UtoImage "$root\tests\out\utotest.ddb" 2 $false

    $utotestV3Work = Join-Path $root 'tests\out\utotest-v3-work'
    Remove-Item $utotestV3Work -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $utotestV3Work | Out-Null
    Copy-Item $utoDsf "$utotestV3Work\NDUTO3.DSF" -Force
    Push-Location $utotestV3Work
    try {
        # No -auto-tokens: third-party compliance source compiled as its
        # author expects.
        & $ndrc @drcTarget EN NDUTO3.DSF NDUTO3.DDB -v3
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (utotest V3)" }
        Move-Item NDUTO3.DDB "$root\tests\out\utotest_v3.ddb" -Force
    }
    finally { Pop-Location }
    $utoV3Len = Assert-UtoImage "$root\tests\out\utotest_v3.ddb" 3 $true
    $utoBuilt = $true
    "utotest (tools\TEST.DSF, GPL-3.0, not redistributed): V2 image $utoV2Len bytes (no V3 blocks), V3 image $utoV3Len bytes (SETAT x3 + GETKEY in)"
}

# XBN extern support Task 1 fixture: tests\extern.dsf drives the
# XREG/XCAL/XCNR/XTIK/XSVC/XABS probe verbs against tests\xbn\xbntest.asm
# (the fixture extern binary - see authoring-kit\xbn.inc). Compiled
# unconditionally, like the fixtures above, so a break in either source
# is caught on a plain run; only -Xbn makes the extern DDB active and
# stages GAME.XBN (see its own block in the STAGING section below).
$externWork = Join-Path $root 'tests\out\extern-work'
Remove-Item $externWork -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $externWork | Out-Null
Copy-Item "$PSScriptRoot\extern.dsf" "$externWork\NDXBN.DSF" -Force
Push-Location $externWork
try {
    & $ndrc @drcTarget EN NDXBN.DSF NDXBN.DDB -v3 -auto-tokens
    if ($LASTEXITCODE -ne 0) { throw "ndrc failed (extern)" }
    Move-Item NDXBN.DDB "$root\tests\out\extern.ddb" -Force
}
finally { Pop-Location }
}

# ---- -DrcDiff: NDRC against its reference implementation ------------
# Compiles each fixture through both pipelines and asserts identical
# bytes. Tests the COMPILER on the feature set both implementations
# share, NOT each fixture's shipping configuration: both sides always
# use the builtin token table, because -auto-tokens is an NDRC
# extension DRC cannot express.
if ($DrcDiff) {
    if (-not (Test-Path -LiteralPath $drcDrb)) {
        throw "-DrcDiff needs DRB.PHP at $drcDrb - clone the NextDAAD DRC fork into tools\DRC, or set NEXTDAAD_DRC to point at it."
    }
    if (-not (Select-String -LiteralPath $drcDrb -Pattern 'NEXTDAAD' -Quiet)) {
        throw "$drcDrb has no NEXTDAAD target - update the fork clone, or set NEXTDAAD_DRC to one that has it."
    }
    $utoDsfPath = Join-Path $root 'tools\TEST.DSF'
    # rabenstein and urbanupstart are deliberately absent. Both use the
    # exported COLS/ROWS symbols, which DRF.exe (no NEXTDAAD case in
    # getColsByTarget/GetRowsByTarget) resolves to 42/25 where NDRC's
    # NEXTDAAD target gives 80/32. NDRC is right for the Next. Restore
    # the two entries once a DRF that knows the target is in use.
    # bigddb-autotok is deliberately absent: -auto-tokens has no DRC
    # counterpart, and its builtin-table compile exceeds 65535.
    $diffFixtures = @(
        @{ Name = 'template'; Dsf = "$PSScriptRoot\test.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'condacts'; Dsf = "$PSScriptRoot\condacts.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'doallnest'; Dsf = "$PSScriptRoot\doallnest.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'bigddb'; Dsf = "$PSScriptRoot\bigddb.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'gmodegate'; Dsf = "$PSScriptRoot\gmodegate.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'audlad'; Dsf = "$PSScriptRoot\audlad.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'sfxdi'; Dsf = "$PSScriptRoot\sfxdi.dsf" }
        @{ Name = 'sfxlong'; Dsf = "$PSScriptRoot\sfxlong.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'sfx2'; Dsf = "$PSScriptRoot\sfx2.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'debugflag'; Dsf = "$PSScriptRoot\debugflag.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'debugflag-debug'; Dsf = "$PSScriptRoot\debugflag.dsf"; SrcOpts = @('-v3'); DbOpts = @('-d') }
        @{ Name = 'l2holes'; Dsf = "$PSScriptRoot\l2holes.dsf" }
        @{ Name = 'l2pos'; Dsf = "$PSScriptRoot\l2pos.dsf" }
        @{ Name = 'tmover'; Dsf = "$PSScriptRoot\tmover.dsf" }
        @{ Name = 'tileslack'; Dsf = "$PSScriptRoot\tileslack.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'fontsw'; Dsf = "$PSScriptRoot\fontsw.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'txt40'; Dsf = "$PSScriptRoot\txt40.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'accents'; Dsf = "$PSScriptRoot\accents.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'palette'; Dsf = "$PSScriptRoot\palette.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'cycle'; Dsf = "$PSScriptRoot\cycle.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'v3probe'; Dsf = "$PSScriptRoot\v3probe.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'extern'; Dsf = "$PSScriptRoot\extern.dsf"; SrcOpts = @('-v3') }
        @{ Name = 'parta'; Dsf = "$PSScriptRoot\NDPARTA.DSF"; SrcOpts = @('-v3') }
        @{ Name = 'partb'; Dsf = "$PSScriptRoot\NDPARTB.DSF"; SrcOpts = @('-v3') }
        @{ Name = 'utotest'; Dsf = $utoDsfPath }
        @{ Name = 'utotest-v3'; Dsf = $utoDsfPath; SrcOpts = @('-v3') }
    )
    $diffRoot = Join-Path $root 'tests\out\drcdiff'
    Remove-Item $diffRoot -Recurse -Force -ErrorAction SilentlyContinue
    $same = 0; $skipped = 0; $differ = @()
    foreach ($f in $diffFixtures) {
        if (-not (Test-Path -LiteralPath $f.Dsf)) {
            "  skip  $($f.Name) - source absent ($($f.Dsf))"
            $skipped++
            continue
        }
        # Typed [string[]]: an if/else value assignment unwraps a
        # single-element array to a bare string, which then splats
        # per-character (same footgun as $drcTarget above).
        [string[]]$srcOpts = if ($f.SrcOpts) { $f.SrcOpts } else { @() }
        [string[]]$dbOpts = if ($f.DbOpts) { $f.DbOpts } else { @() }
        $w = Join-Path $diffRoot $f.Name
        New-Item -ItemType Directory -Force $w | Out-Null
        Copy-Item -LiteralPath $f.Dsf "$w\D.DSF" -Force
        Push-Location $w
        try {
            & $drcDrf @drcTarget D.DSF @srcOpts | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "DRF failed (drcdiff $($f.Name))" }
            & $drcPhp $drcDrb @drcTarget EN D.json drc.ddb @dbOpts | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "DRB failed (drcdiff $($f.Name))" }
            # Join form, matching what the fixture blocks run. The leg
            # must exercise the invocation shape the harness ships, not a
            # split form nothing else uses.
            & $ndrc @drcTarget EN D.DSF ndrc.ddb @srcOpts @dbOpts | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "ndrc failed (drcdiff $($f.Name))" }
            $a = [System.IO.File]::ReadAllBytes("$w\drc.ddb")
            $b = [System.IO.File]::ReadAllBytes("$w\ndrc.ddb")
            if ($a.Length -eq 0 -or $b.Length -eq 0) {
                throw "-DrcDiff: $($f.Name) produced a zero-length DDB (DRC $($a.Length) bytes, NDRC $($b.Length) bytes) - two empty files must not compare identical"
            }
            if ($a.Length -ne $b.Length) {
                $differ += "$($f.Name): DRC $($a.Length) bytes, NDRC $($b.Length) bytes"
            }
            else {
                $at = -1
                for ($i = 0; $i -lt $a.Length; $i++) {
                    if ($a[$i] -ne $b[$i]) { $at = $i; break }
                }
                if ($at -ge 0) {
                    $differ += ("$($f.Name): first difference at offset $at - DRC 0x{0:X2}, NDRC 0x{1:X2}" -f $a[$at], $b[$at])
                }
                else { $same++ }
            }
        }
        finally { Pop-Location }
    }
    foreach ($d in $differ) { "  DIFF  $d" }
    if ($differ.Count) {
        throw "-DrcDiff: $($differ.Count) fixture(s) differ between NDRC and DRC - see the DIFF lines above"
    }
    "drcdiff: $same fixtures byte-identical between NDRC and DRC$(if ($skipped) { ", $skipped skipped (source absent)" })"
}

# tests\xbn\xbntest.asm itself. Assembled from the repo root (same cwd
# convention as build.ps1's own sjasmplus call) so its own
# SAVEBIN "tests/out/xbn/GAME.XBN" resolves the same way every time
# regardless of where this script was invoked from. --sym exports
# call_target's address for extern.dsf's XCAL entry - see the coupling
# comment on both sides (tests\xbn\xbntest.asm's call_target label,
# tests\extern.dsf's XCAL entry).
if ($runFx) {
New-Item -ItemType Directory -Force "$root\tests\out\xbn" | Out-Null
Push-Location $root
try {
    & "$root\tools\sjasmplus\sjasmplus.exe" --msg=war --sym="$root\tests\out\xbn\xbntest.sym" "tests\xbn\xbntest.asm"
    if ($LASTEXITCODE -ne 0) { throw "xbntest.asm assembly failed" }
}
finally {
    Pop-Location
}
# XCAL coupling guard: extern.dsf's XCAL entry hard-codes CALL operands
# that must match the assembled fixture's call_target and tail_marker
# addresses. Two documents have already drifted from the real values;
# this makes the drift a build failure instead of a wild CALL on
# hardware. Checks source-to-sym: DRC compiling the DSF literal into
# the DDB is deterministic and covered by the byte-check discipline.
$xcalSym = Get-Content "$root\tests\out\xbn\xbntest.sym" -Raw
$xcalDsf = Get-Content "$PSScriptRoot\extern.dsf" -Raw
foreach ($xcalName in 'call_target', 'tail_marker') {
    if ($xcalSym -notmatch "(?m)^$xcalName\s*:?\s*(?:EQU\s+)?0x([0-9A-Fa-f]+)") {
        throw "xbntest.sym has no $xcalName symbol - XCAL coupling guard cannot run"
    }
    $xcalAddr = [Convert]::ToInt32($Matches[1], 16)
    $xcalLsb = $xcalAddr -band 0xFF
    $xcalMsb = ($xcalAddr -shr 8) -band 0xFF
    if ($xcalDsf -notmatch "CALL\s+$xcalLsb\s+$xcalMsb\b") {
        throw ("extern.dsf XCAL coupling: $xcalName assembles to " +
            ('${0:X4}' -f $xcalAddr) +
            " but extern.dsf has no 'CALL $xcalLsb $xcalMsb' - re-encode the XCAL entry")
    }
}
# Validation-reject variants for Task 2 (staged instead of the good XBN
# by -XbnBad <kind>). Generated unconditionally alongside the good
# GAME.XBN so a break in the generator is caught on a plain run, exactly
# like the corrupt/oversize DDB variants below.
$xbnGood = [IO.File]::ReadAllBytes("$root\tests\out\xbn\GAME.XBN")
$xbnBadMagic = $xbnGood.Clone(); $xbnBadMagic[0] = 0x5A                    # magic
[IO.File]::WriteAllBytes("$root\tests\out\xbn\BADMAGIC.XBN", $xbnBadMagic)
$xbnBadVer = $xbnGood.Clone(); $xbnBadVer[3] = 1                          # version 1: the pre-v2 header, now rejected
[IO.File]::WriteAllBytes("$root\tests\out\xbn\BADVER.XBN", $xbnBadVer)
$xbnBadRsv = $xbnGood.Clone(); $xbnBadRsv[3] = 2; $xbnBadRsv[10] = 1       # format 2 header with a nonzero reserved byte
[IO.File]::WriteAllBytes("$root\tests\out\xbn\BADRSV.XBN", $xbnBadRsv)
$xbnBadLine = $xbnGood.Clone(); $xbnBadLine[10] = 0xFF; $xbnBadLine[11] = 0xFF # format 3, lineEntry $FFFF: outside the binary
[IO.File]::WriteAllBytes("$root\tests\out\xbn\BADLINE.XBN", $xbnBadLine)
[IO.File]::WriteAllBytes("$root\tests\out\xbn\SHORTHDR.XBN", $xbnGood[0..11])  # shorter than the 14-byte header
$xbnBadSize = $xbnGood.Clone(); $xbnBadSize[8] = 0x01; $xbnBadSize[9] = 0x40 # size $4001
[IO.File]::WriteAllBytes("$root\tests\out\xbn\BADSIZE.XBN", $xbnBadSize)
[IO.File]::WriteAllBytes("$root\tests\out\xbn\TRUNC.XBN", $xbnGood[0..99])

# The corrupt/oversize variants are derived from the TEMPLATE image (as
# they always were - this read used to sit after the template's own
# template's own sd\GAME.DDB write and before any leg switch overwrote it).
$good = [System.IO.File]::ReadAllBytes("$root\tests\out\template.ddb")

$bad = [byte[]]$good.Clone()
$bad[0] = 9                                  # wrong version byte
[System.IO.File]::WriteAllBytes("$root\tests\out\corrupt.ddb", $bad)

$big = New-Object byte[] (140kb)             # over the 128K cap
[System.Array]::Copy($good, $big, $good.Length)
[System.IO.File]::WriteAllBytes("$root\tests\out\oversize.ddb", $big)

# Malformed-WAV fixture for suite check 69: 16 bytes of non-RIFF
# garbage staged as sd\099.WAV (suite runs with the emulator closed,
# same lock rules as all staging).
$badWav = [byte[]](1..16)
[System.IO.File]::WriteAllBytes("$root\tests\out\badwav.bin", $badWav)

# Truncated-WAV fixture for suite check 70: a byte-exact valid 44-byte
# RIFF+fmt+data header (PCM/mono/8-bit/15000Hz, data chunk promising
# 1000 bytes) with NO payload bytes written after it, staged as
# sd\098.WAV. aud_load_wav's RIFF/fmt probes pass; the streaming read
# then comes up short against the promised data size and must reject
# cleanly (short-read check), not hang.
$truncWav = New-Object System.Collections.Generic.List[byte]
$truncWav.AddRange([System.Text.Encoding]::ASCII.GetBytes("RIFF"))
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt32]1036))  # RIFF size (arbitrary)
$truncWav.AddRange([System.Text.Encoding]::ASCII.GetBytes("WAVE"))
$truncWav.AddRange([System.Text.Encoding]::ASCII.GetBytes("fmt "))
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt32]16))    # fmt chunk size
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt16]1))     # PCM
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt16]1))     # mono
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt32]15000)) # sample rate
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt32]15000)) # byte rate (unchecked)
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt16]1))     # block align (unchecked)
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt16]8))     # bits per sample
$truncWav.AddRange([System.Text.Encoding]::ASCII.GetBytes("data"))
$truncWav.AddRange([System.BitConverter]::GetBytes([UInt32]1000))  # data size (promised, not delivered)
[System.IO.File]::WriteAllBytes("$root\tests\out\truncwav.bin", $truncWav.ToArray())
Complete-Step $fxStep
}
else {
    # Skipped fixtures: the values staging reads, from their checked outputs.
    $templateXmb = Test-Path -LiteralPath "$root\tests\out\template.xmb"
    $bigLen = (Get-Item -LiteralPath "$root\tests\out\bigddb.ddb").Length
    $bigTokLen = (Get-Item -LiteralPath "$root\tests\out\bigddb-autotok.ddb").Length
    $accentTokBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\accents-autotok.ddb")
    $l2posBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\l2pos.ddb")
    $l2posWork = Join-Path $root 'tests\out\l2pos-work'
    $utoBuilt = Test-Path -LiteralPath "$root\tools\TEST.DSF"
}

# Text format 2 fixtures (-Text2 / -Text2Ctl / -Text2Wide / -Text2Bad only): the kit's
# ndrc has no -nxtext, so these need NEXTDAAD_NDRC=D:\NDRC\ndrc.exe (0.4.0+).
# tests\text2\OBJVERIF2.DSF = OBJVERIF plus unreachable prose, enough for
# -nxtext to choose format 2; -auto-tokens on the same source is the control.
# OBJVERIF3.DSF has more prose, enough for the 383-token alphabet.
# NEST4.DSF (reader nesting, XMESSAGE) compiles in its own folders: ndrc
# writes 0.XMB beside the DDB, one per format. One step ($t2Step); $text2Any
# is set with the step list above.
$t2BadDir = Join-Path $root 'tests\out\text2bad'
$rgBadDir = Join-Path $root 'tests\out\text2regbad'
# name, expected T2E_* code, patch (the patches run only when the step runs)
$t2BadSet = @(
    @('MAGIC', 1, { param($b) $b[$t2Blk + 1] = [byte][char]'3' }),
    @('FLAGS', 2, { param($b) $b[$t2Blk + 2] = [byte]($b[$t2Blk + 2] -bor 8) }),
    @('NTOK', 3, { param($b) $b[$t2Blk + 3] = 0; $b[$t2Blk + 4] = 0 }),
    @('FP', 4, { param($b) $b[$t2Blk + 5] = [byte]($b[$t2Blk + 5] -bxor 0xFF) }),
    @('EOM', 5, { param($b) Set-Text2Len $b 10 0; Set-Text2Fp $b 128 }),
    @('SYM', 6, { param($b) $b[$t2Blk + 3] = 1; $b[$t2Blk + 4] = 0 }),
    @('KRAFT', 7, { param($b) Set-Text2Len $b 10 1; Set-Text2Len $b 32 1; Set-Text2Len $b 101 1; Set-Text2Fp $b 128 })
)
if ($text2Any -and -not (Test-StepRun $t2Step)) {
    $rgNx = [System.IO.File]::ReadAllBytes("$root\tests\out\region-nx.ddb")
    $rgTok = [System.IO.File]::ReadAllBytes("$root\tests\out\region-tok.ddb")
    $rgA = $rgNx[0x20] + 256 * $rgNx[0x21]
}
elseif ($text2Any) {
    $t2Work = Join-Path $root 'tests\out\text2-work'
    Remove-Item $t2Work -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $t2Work | Out-Null
    Copy-Item "$PSScriptRoot\text2\OBJVERIF2.DSF" "$t2Work\OBJVERIF2.DSF" -Force
    Copy-Item "$PSScriptRoot\text2\OBJVERIF3.DSF" "$t2Work\OBJVERIF3.DSF" -Force
    Push-Location $t2Work
    try {
        & $ndrc @drcTarget EN OBJVERIF2.DSF OBJV2NX.DDB -nxtext
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (OBJVERIF2 -nxtext) - the -Text2* legs need an NDRC with -nxtext: set NEXTDAAD_NDRC=D:\NDRC\ndrc.exe" }
        & $ndrc @drcTarget EN OBJVERIF2.DSF OBJV2TOK.DDB -auto-tokens
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (OBJVERIF2 -auto-tokens)" }
        & $ndrc @drcTarget EN OBJVERIF3.DSF OBJV3NX.DDB -nxtext
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (OBJVERIF3 -nxtext)" }
        & $ndrc @drcTarget EN OBJVERIF3.DSF OBJV3TOK.DDB -auto-tokens
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (OBJVERIF3 -auto-tokens)" }
        Copy-Item OBJV3TOK.DDB "$root\tests\out\objverif3-tok.ddb" -Force
        foreach ($n4 in @(@('nx', '-nxtext'), @('tok', '-auto-tokens'))) {
            $n4Dir = Join-Path $t2Work "nest4-$($n4[0])"
            New-Item -ItemType Directory -Force $n4Dir | Out-Null
            Copy-Item "$PSScriptRoot\text2\NEST4.DSF" "$n4Dir\NEST4.DSF" -Force
            Push-Location $n4Dir
            try {
                & $ndrc @drcTarget EN NEST4.DSF NEST4.DDB $n4[1]
                if ($LASTEXITCODE -ne 0) { throw "ndrc failed (NEST4 $($n4[1]))" }
            }
            finally { Pop-Location }
            Copy-Item "$n4Dir\NEST4.DDB" "$root\tests\out\nest4-$($n4[0]).ddb" -Force
            Copy-Item "$n4Dir\0.XMB" "$root\tests\out\nest4-$($n4[0]).xmb" -Force
        }
        $paDir = Join-Path $t2Work 'parta'
        New-Item -ItemType Directory -Force $paDir | Out-Null
        Copy-Item "$PSScriptRoot\NDPARTA.DSF" "$paDir\NDPARTA.DSF" -Force
        Push-Location $paDir
        try {
            & $ndrc @drcTarget EN NDPARTA.DSF NDPARTA.DDB -v3 -auto-tokens
            if ($LASTEXITCODE -ne 0) { throw "ndrc failed (NDPARTA for -Text2XmbPart)" }
        }
        finally { Pop-Location }
        Copy-Item "$paDir\NDPARTA.DDB" "$root\tests\out\t2x2-parta.ddb" -Force
        Copy-Item "$paDir\0.XMB" "$root\tests\out\t2x2-parta.xmb" -Force
        Copy-Item OBJV2NX.DDB "$root\tests\out\objverif2-nx.ddb" -Force
        # Region fixtures: generated, not committed (tests\text2\gen_region.py, fixed seed).
        $rgDir = Join-Path $t2Work 'region'
        & python "$PSScriptRoot\text2\gen_region.py" $rgDir
        if ($LASTEXITCODE -ne 0) { throw "tests\text2\gen_region.py failed" }
        foreach ($rg in @(@('REGION', '-nxtext', 'region-nx'), @('REGIONC', '-auto-tokens', 'region-tok'), @('REGPART1', '-nxtext', 'regpart1-nx'))) {
            $rgSub = Join-Path $rgDir $rg[2]
            New-Item -ItemType Directory -Force $rgSub | Out-Null
            Move-Item (Join-Path $rgDir "$($rg[0]).DSF") "$rgSub\$($rg[0]).DSF" -Force
            Push-Location $rgSub
            try {
                & $ndrc @drcTarget EN "$($rg[0]).DSF" "$($rg[0]).DDB" $rg[1]
                if ($LASTEXITCODE -ne 0) { throw "ndrc failed ($($rg[0]) $($rg[1]))" }
            }
            finally { Pop-Location }
            Copy-Item "$rgSub\$($rg[0]).DDB" "$root\tests\out\$($rg[2]).ddb" -Force
        }
        if (Test-Path "$rgDir\region-nx\0.XMB") { throw "REGION.DSF produced a 0.XMB - TEXT2REGP stages no PART2\" }
        if (-not (Test-Path "$rgDir\regpart1-nx\0.XMB")) { throw "REGPART1.DSF produced no 0.XMB - XMESSAGE missing?" }
        Copy-Item "$rgDir\regpart1-nx\0.XMB" "$root\tests\out\regpart1-nx.xmb" -Force
        Copy-Item OBJV3NX.DDB "$root\tests\out\objverif3-nx.ddb" -Force
        Copy-Item OBJV2TOK.DDB "$root\tests\out\objverif2-tok.ddb" -Force
    }
    finally { Pop-Location }
    $t2Nx = [System.IO.File]::ReadAllBytes("$root\tests\out\objverif2-nx.ddb")
    $t2Tok = [System.IO.File]::ReadAllBytes("$root\tests\out\objverif2-tok.ddb")
    if ($t2Nx[0] -ne 0x82) { throw "objverif2-nx: header byte 0 is $('0x{0:X2}' -f $t2Nx[0]), expected 0x82 (text format 2, V2)" }
    if ($t2Tok[0] -ne 2) { throw "objverif2-tok: header byte 0 is $('0x{0:X2}' -f $t2Tok[0]), expected 0x02 (format 1)" }
    & python "$PSScriptRoot\text2\t2model.py" --err 0 "$root\tests\out\objverif2-nx.ddb"
    if ($LASTEXITCODE -ne 0) { throw "objverif2-nx: tests\text2\t2model.py refuses the block" }
    $t3Nx = [System.IO.File]::ReadAllBytes("$root\tests\out\objverif3-nx.ddb")
    $t3Blk = $t3Nx[0x20] + 256 * $t3Nx[0x21] + $t3Nx[8] + 256 * $t3Nx[9]   # region base + block offset
    if ($t3Nx[0] -ne 0x82 -or $t3Nx[$t3Blk + 2] -ne 1) { throw "objverif3-nx: expected header 0x82 and block flags 1 (383-token alphabet), got $('0x{0:X2}' -f $t3Nx[0]) / $($t3Nx[$t3Blk + 2])" }
    & python "$PSScriptRoot\text2\t2model.py" --err 0 "$root\tests\out\objverif3-nx.ddb"
    if ($LASTEXITCODE -ne 0) { throw "objverif3-nx: tests\text2\t2model.py refuses the block" }
    # every text of each format 2 build decodes to its control's (tests\text2\t2text.py)
    & python "$PSScriptRoot\text2\t2text.py" "$root\tests\out\objverif3-nx.ddb" "$root\tests\out\objverif3-tok.ddb"
    if ($LASTEXITCODE -ne 0) { throw "objverif3: format 2 texts differ from the -auto-tokens control" }
    $n4Nx = [System.IO.File]::ReadAllBytes("$root\tests\out\nest4-nx.ddb")
    $n4Xmb = [System.IO.File]::ReadAllBytes("$root\tests\out\nest4-nx.xmb")
    if ($n4Nx[0] -ne 0x82) { throw "nest4-nx: header byte 0 is $('0x{0:X2}' -f $n4Nx[0]), expected 0x82 (text format 2)" }
    if ($n4Xmb[0] -ne [byte][char]'X' -or $n4Xmb[1] -ne [byte][char]'2') { throw "nest4-nx.xmb: no X2 header" }
    & python "$PSScriptRoot\text2\t2text.py" "$root\tests\out\nest4-nx.ddb" "$root\tests\out\nest4-tok.ddb" --xmb "$root\tests\out\nest4-nx.xmb" "$root\tests\out\nest4-tok.xmb" --offs 0
    if ($LASTEXITCODE -ne 0) { throw "nest4: format 2 texts differ from the -auto-tokens control" }
    # -Text2XmbFp: "X2" intact, fingerprint word (bytes 2-3) XORed
    $n4Bad = [byte[]]$n4Xmb.Clone()
    $n4Bad[2] = [byte]($n4Bad[2] -bxor 0xFF)
    $n4Bad[3] = [byte]($n4Bad[3] -bxor 0xFF)
    [System.IO.File]::WriteAllBytes("$root\tests\out\nest4-nx-badfp.xmb", $n4Bad)

    # -Text2Bad: one patched copy per t2_build refusal (T2E_* in nextdaad.inc).
    function Get-Text2Crc([byte[]]$b, [int]$off, [int]$n) {
        $crc = 0xFFFF
        for ($i = 0; $i -lt $n; $i++) {
            $crc = $crc -bxor ([int]$b[$off + $i] -shl 8)
            for ($k = 0; $k -lt 8; $k++) {
                if ($crc -band 0x8000) { $crc = (($crc -shl 1) -bxor 0x1021) -band 0xFFFF }
                else { $crc = ($crc -shl 1) -band 0xFFFF }
            }
        }
        return $crc
    }
    $t2Blk = $t2Nx[0x20] + 256 * $t2Nx[0x21] + $t2Nx[8] + 256 * $t2Nx[9]   # region base + block offset
    function Set-Text2Len([byte[]]$b, [int]$sym, [int]$len) {
        $i = $t2Blk + 7 + [math]::Floor($sym / 2)
        if ($sym % 2) { $b[$i] = [byte](($b[$i] -band 0x0F) -bor ($len -shl 4)) }
        else { $b[$i] = [byte](($b[$i] -band 0xF0) -bor $len) }
    }
    function Set-Text2Fp([byte[]]$b, [int]$nbytes) {
        $c = Get-Text2Crc $b ($t2Blk + 7) $nbytes
        $b[$t2Blk + 5] = [byte]($c -band 0xFF)
        $b[$t2Blk + 6] = [byte]($c -shr 8)
    }
    # $t2BadSet and the two output folders are defined above the step guard.
    Remove-Item $t2BadDir -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $t2BadDir | Out-Null
    foreach ($v in $t2BadSet) {
        $b = [byte[]]$t2Nx.Clone()
        & $v[2] $b
        $f = Join-Path $t2BadDir "$($v[0]).DDB"
        [System.IO.File]::WriteAllBytes($f, $b)
        & python "$PSScriptRoot\text2\t2model.py" --err $v[1] $f
        if ($LASTEXITCODE -ne 0) { throw "text2bad $($v[0]): tests\text2\t2model.py does not refuse it with T2E $($v[1])" }
    }

    # Region fixtures: REGION -nxtext passes 64K with one location across file offset 65536.
    $rgNx = [System.IO.File]::ReadAllBytes("$root\tests\out\region-nx.ddb")
    $rgTok = [System.IO.File]::ReadAllBytes("$root\tests\out\region-tok.ddb")
    $rgP1 = [System.IO.File]::ReadAllBytes("$root\tests\out\regpart1-nx.ddb")
    $rgA = $rgNx[0x20] + 256 * $rgNx[0x21]
    if ($rgNx[0] -ne 0x82 -or $rgNx.Length -le 65535) { throw "region-nx: expected header 0x82 and over 65535 bytes, got $('0x{0:X2}' -f $rgNx[0]) / $($rgNx.Length)" }
    if ($rgTok[0] -ne 2 -or $rgTok.Length -gt 65535) { throw "region-tok: expected header 0x02 and at most 65535 bytes, got $('0x{0:X2}' -f $rgTok[0]) / $($rgTok.Length)" }
    if ($rgP1[0] -ne 0x82) { throw "regpart1-nx: header byte 0 is $('0x{0:X2}' -f $rgP1[0]), expected 0x82 (text format 2)" }
    & python "$PSScriptRoot\text2\t2model.py" --err 0 "$root\tests\out\region-nx.ddb"
    if ($LASTEXITCODE -ne 0) { throw "region-nx: tests\text2\t2model.py refuses the block" }
    $rgCross = & python "$PSScriptRoot\text2\t2text.py" "$root\tests\out\region-nx.ddb" --cross 65536
    if ($LASTEXITCODE -ne 0) { throw "region-nx: no text crosses file offset 65536" }
    $rgCross | Where-Object { $_ -match '^(format 2: file|crosses)' }
    if (-not ($rgCross -match '^crosses 65536: locations ')) { throw "region-nx: the text across file offset 65536 is not a location text" }
    # shared texts: all but messages 30+ (gen_region.py CTL_KEEP)
    & python "$PSScriptRoot\text2\t2text.py" "$root\tests\out\region-nx.ddb" "$root\tests\out\region-tok.ddb" --keep-msgs 30 | Where-Object { $_ -match '^(texts compared|DIFF)' }
    if ($LASTEXITCODE -ne 0) { throw "region: format 2 shared texts differ from the -auto-tokens control" }
    # every text, messages 30+ included, against the generator's own strings
    & python "$PSScriptRoot\text2\t2text.py" "$root\tests\out\region-nx.ddb" --gen | Where-Object { $_ -match '^(gen_region texts|GENDIFF)' }
    if ($LASTEXITCODE -ne 0) { throw "region-nx: decoded texts differ from tests\text2\gen_region.py" }
    & python "$PSScriptRoot\text2\t2text.py" "$root\tests\out\regpart1-nx.ddb" --xmb "$root\tests\out\regpart1-nx.xmb" --offs 0 | Where-Object { $_ -match '^XMB' }
    if ($LASTEXITCODE -ne 0) { throw "regpart1: 0.XMB is not X2 with the DDB's fingerprint" }

    # -Text2RegionBad: text2_load region refusals (T2E_REGION 9), plus a format 1 file over 64K.
    $rgBadSet = @(
        @('A59', { param($b) $b[0x20] = 59; $b[0x21] = 0 }),
        @('REGOVER', { param($b) $w = $b.Length - 65536; $b[0x20] = [byte]($w -band 0xFF); $b[0x21] = [byte]($w -shr 8) }),
        @('BLK2', { param($b) $b[8] = 2; $b[9] = 0 })
    )
    Remove-Item $rgBadDir -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $rgBadDir | Out-Null
    foreach ($v in $rgBadSet) {
        $b = [byte[]]$rgNx.Clone()
        & $v[1] $b
        $f = Join-Path $rgBadDir "$($v[0]).DDB"
        [System.IO.File]::WriteAllBytes($f, $b)
        & python "$PSScriptRoot\text2\t2model.py" --err 9 $f
        if ($LASTEXITCODE -ne 0) { throw "text2regbad $($v[0]): tests\text2\t2model.py does not refuse it with T2E 9" }
    }
    # F1BIG: the format 1 control with zero filler appended to 66560 bytes, header untouched
    $f1Big = New-Object byte[] 66560
    [Array]::Copy($rgTok, $f1Big, $rgTok.Length)
    [System.IO.File]::WriteAllBytes((Join-Path $rgBadDir 'F1BIG.DDB'), $f1Big)
    # F1EQ / F1P1: the same padded to the format 1 limit and one byte past it
    foreach ($f1 in @(@('F1EQ', 65536), @('F1P1', 65537))) {
        $f1b = New-Object byte[] $f1[1]
        [Array]::Copy($rgTok, $f1b, $rgTok.Length)
        [System.IO.File]::WriteAllBytes((Join-Path $rgBadDir "$($f1[0]).DDB"), $f1b)
    }
    "text2regbad: A59 REGOVER BLK2 (T2E 9), F1BIG ($($f1Big.Length) bytes), F1EQ (65536), F1P1 (65537), format 1"
    Complete-Step $t2Step
}

# ===================================================================
# STAGING - from here down, everything writes into $leg and nowhere else
# ===================================================================
# CSpect-lock (see header) is hoisted here too: the folder reset below
# is the first thing any run does to sd\, so the hazard applies before
# any per-switch guard would run. Per-switch guards below are kept as a
# marker at each site, not because they run first.
function Write-LegListing {
    $legFiles = @(Get-ChildItem -LiteralPath $leg -Force -Recurse -File | Sort-Object FullName)
    $legBytes = ($legFiles | Measure-Object -Property Length -Sum).Sum
    ""
    "=== sd\$legName\ - $($legFiles.Count) file(s), $legBytes bytes ==="
    foreach ($f in $legFiles) {
        $rel = $f.FullName.Substring($leg.Length + 1)
        "  {0,-18} {1,12}" -f $rel, $f.Length
    }
    "COPY   sd\$legName\  (the whole folder, to the card)"
    if ($Intro) {
        "LAUNCH SHOW.NEX  (from inside that folder - runs the scripted show, then hands off to the game; NEXTDAAD.NEX skips it)"
    }
    else {
        "LAUNCH NEXTDAAD.NEX  (from inside that folder - the game reads GAME.DDB and every asset from its own directory)"
    }
    "staged leg: sd\$legName"
}
# An unchanged leg whose folder still matches its stamp is left exactly as staged. Checked
# only now, after the fixture and self-test steps above wrote the outputs it copies.
$stepCheck[$legStep] = (Invoke-StampCheck $root @{ $legStep = $legSpec } -Full:$Full)[$legStep]
if (-not (Test-StepRun $legStep)) {
    Write-LegListing
    return
}
if (Test-SdCSpect) {
    throw "CSpect is running - close it before staging (locked sd\ files leave a partial leg folder)"
}
Reset-LegDir $legName
# Default active game = the template. Every leg switch below overwrites
# it with its own DDB, in the documented last-one-wins order.
Copy-Item "$root\tests\out\template.ddb" "$leg\GAME.DDB" -Force
# ...but its 0.XMB rides along ONLY where the template is actually the
# active game. In the shared root the template's XMB was staged
# unconditionally and every later leg inherited it (a foreign XMB beside
# a foreign DDB - harmless only because those fixtures happen not to
# call XMES). A self-contained folder should hold that leg's files and
# nothing else, and the legs with their own XMB (-Suite/-V3/-Part) stage
# it themselves below.
if ($templateXmb -and ($legName -in @('TEMPLATE', 'VID', 'VIDRAW', 'VIDRAW2', 'VIDSP', 'VIDSHP', 'NXBENCH'))) {
    Copy-Item "$root\tests\out\template.xmb" "$leg\0.XMB" -Force
    "staged tests\out\template.xmb -> sd\$legName\0.XMB"
}

if ($Suite) {
    # Suite semantics assume no sample/music/effects assets staged EXCEPT
    # the one 002.AYS stream check 76 loads - other residue would reroute
    # checks 66/69 through the sample path and an out-of-range AY effect,
    # and a stray 200.AYS would break check 75. sd\SUITE\ was emptied
    # above and only ever holds what this block puts in it, so no
    # per-kind stale-clean is needed (or possible to get wrong).
    Copy-Item "$root\tests\out\condacts.ddb" "$leg\GAME.DDB" -Force
    Copy-Item "$root\tests\out\truncwav.bin" "$leg\098.WAV" -Force
    Copy-Item "$root\tests\out\badwav.bin" "$leg\099.WAV" -Force
    Copy-Item "$root\tests\out\condacts.xmb" "$leg\0.XMB" -Force
    "staged tests\out\condacts.xmb -> sd\$legName\0.XMB"
    # Streamed-song fixture for check 76 (SFX 2 7). Optional: if the audio
    # export has not been run the check still passes as a clean no-op, so
    # warn and continue rather than fail the suite build.
    $ays2 = "$root\tools\audio_assets\002.AYS"
    if (Test-Path $ays2) {
        Copy-Item $ays2 "$leg\002.AYS" -Force
        "staged tools\audio_assets\002.AYS -> sd\$legName\002.AYS (check 76)"
    }
    else {
        "WARNING: $ays2 absent - check 76 will no-op (run the audio export / aysconv.ps1 to exercise the stream path)"
    }
}
if ($Err4) {
    Copy-Item "$root\tests\out\doallnest.ddb" "$leg\GAME.DDB" -Force
}

if ($BigDdb) {
    # Nothing to stage but the DDB - deliberately. The fixture is pure
    # text and processes, so a picture or a tune in the folder would only
    # add ways for the leg to fail for reasons that are not about reach.
    Copy-Item "$root\tests\out\bigddb.ddb" "$leg\GAME.DDB" -Force
    "staged tests\out\bigddb.ddb -> sd\$legName\GAME.DDB ($bigLen bytes - boot it and read the first line: MESSAGE 254 lives past 31744)"
}

if ($BigDdbTok) {
    # Same reasoning as -BigDdb: DDB only, nothing else to fail on.
    Copy-Item "$root\tests\out\bigddb-autotok.ddb" "$leg\GAME.DDB" -Force
    "staged tests\out\bigddb-autotok.ddb -> sd\$legName\GAME.DDB ($bigTokLen bytes, per-game token table - boot it and read the first line: MESSAGE 254 lives past 31744)"
}

$gmodeActive = $false
if ($GMode) {
    # SP16 Task 1 owner leg fixture: tests\gmodegate.dsf gates its
    # PICTURE/DISPLAY on HASAT GMODE (flag 29 bit 7), so the leg needs
    # exactly one Layer 2 picture staged at the player's location
    # number - the fixture starts the player at location 1, so
    # 001.NX2. Source is the Rabenstein art set (already converted,
    # 320-wide NX2), reused rather than converted here: this script has
    # no image-conversion step (see the -Rab block's own note).
    # CSpect-lock (see header): a partial copy here leaves a mixed
    # extension set the loader's probe chain resolves unpredictably.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial gmodegate fixture)"
    }
    Copy-Item "$root\tests\out\gmodegate.ddb" "$leg\GAME.DDB" -Force
    # No per-extension stale-clean: sd\GMODE\ was emptied at the top of
    # the staging section, so this 001.NX2 is the ONLY number-001 art in
    # the folder and the loader's probe chain has nothing else to find.
    $gmodeArt = "$root\tools\Rabenstein-master\nextdaad\1.NX2"
    if (Test-Path $gmodeArt) {
        Copy-Item $gmodeArt "$leg\001.NX2" -Force
        "staged tools\Rabenstein-master\nextdaad\1.NX2 -> sd\$legName\001.NX2 (gmodegate picture)"
    }
    else {
        # Not fatal: with the gate OPEN and no picture the fixture
        # prints its "gate open, picture missing" branch, which still
        # answers the question the leg is asking (is flag 29 bit 7
        # published?). Say so rather than throwing.
        "WARNING: $gmodeArt absent - gmodegate will report the gate result without a picture"
    }
    $gmodeActive = $true
}

$v3Active = $false
if ($V3) {
    # Make the V3 database the active game. CSpect-lock (see header): a
    # partial stage here means XMES reading a stale 0.XMB from another
    # fixture at the same offsets.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial v3probe fixture)"
    }
    Copy-Item "$root\tests\out\v3probe.ddb" "$leg\GAME.DDB" -Force
    # sd\V3\ holds this fixture's 0.XMB and no other - the stale-XMB
    # hazard the old per-file clean guarded against cannot arise in a
    # folder that was emptied at the top of the staging section.
    Copy-Item "$root\tests\out\v3probe.xmb" "$leg\0.XMB" -Force
    "staged tests\out\v3probe.xmb -> sd\$legName\0.XMB (XMES probe text)"
    $v3Active = $true
}

$xbnActive = $false
if ($Xbn) {
    # XBN extern support Task 1 owner leg fixture: tests\extern.dsf's
    # XREG/XCAL/XCNR/XTIK/XSVC/XABS verbs against tests\xbn\xbntest.asm.
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial XBN fixture)"
    }
    Copy-Item "$root\tests\out\extern.ddb" "$leg\GAME.DDB" -Force
    if ($XbnNoBin) {
        # XABS/no-XBN control: stage the DDB with NO GAME.XBN at all, so
        # the XABS entry's EXTERN must stay inert (flag 200 stays 0).
        "staged tests\out\extern.ddb -> sd\$legName\GAME.DDB (no GAME.XBN staged - -XbnNoBin)"
    }
    elseif ($XbnBad) {
        $xbnBadFile = @{ magic = 'BADMAGIC.XBN'; ver = 'BADVER.XBN'; rsv = 'BADRSV.XBN'; line = 'BADLINE.XBN'; shorthdr = 'SHORTHDR.XBN'; size = 'BADSIZE.XBN'; trunc = 'TRUNC.XBN' }[$XbnBad]
        Copy-Item "$root\tests\out\xbn\$xbnBadFile" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\$xbnBadFile -> sd\$legName\GAME.XBN (-XbnBad $XbnBad reject variant)"
    }
    elseif ($XbnTicker) {
        # Task 9 shipped worked example, staged as GAME.XBN INSTEAD of the
        # xbntest.asm fixture, so extern.dsf's XTCK verb has something to
        # drive. Assembled here from the SAME ticker.asm the example's own
        # build.ps1 uses (not forked) into a scratch cwd, so its
        # SAVEBIN "GAME.XBN" cannot collide with the fixture's own
        # tests\out\xbn\GAME.XBN, then moved to tests\out\xbn\TICKER.XBN so
        # the kit example directory stays build-artifact-free.
        $tickerSrcDir = Join-Path $root 'authoring-kit\externs\ticker'
        $tickerBuildDir = Join-Path $root 'tests\out\xbn\_tickerbuild'
        New-Item -ItemType Directory -Force $tickerBuildDir | Out-Null
        Push-Location $tickerBuildDir
        try {
            & "$root\tools\sjasmplus\sjasmplus.exe" --msg=war -I "$root\authoring-kit" "$tickerSrcDir\ticker.asm"
            if ($LASTEXITCODE -ne 0) { throw "authoring-kit\externs\ticker\ticker.asm assembly failed" }
            Move-Item "GAME.XBN" "$root\tests\out\xbn\TICKER.XBN" -Force
        }
        finally {
            Pop-Location
            Remove-Item $tickerBuildDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        # The kit SHIPS a prebuilt GAME.XBN beside the source (owner
        # decision 2026-08-14). This fresh assembly is the drift guard:
        # if the committed binary does not match the source byte for
        # byte, someone edited one without the other - fail loudly.
        $tickerShipped = Join-Path $tickerSrcDir 'GAME.XBN'
        $freshT = [IO.File]::ReadAllBytes("$root\tests\out\xbn\TICKER.XBN")
        $shipT = [IO.File]::ReadAllBytes($tickerShipped)
        if (-not [System.Linq.Enumerable]::SequenceEqual($freshT, $shipT)) {
            throw "authoring-kit\externs\ticker\GAME.XBN is STALE - rebuild it from ticker.asm (its build.ps1) and commit both together"
        }
        Copy-Item "$root\tests\out\xbn\TICKER.XBN" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\TICKER.XBN -> sd\$legName\GAME.XBN (-XbnTicker: authoring-kit ticker example, not the fixture; shipped prebuilt verified fresh)"
    }
    elseif ($XbnFade) {
        # Layer 2 fade worked example, staged as GAME.XBN INSTEAD of the
        # fixture, so extern.dsf's XFAD/XFDI verbs have something to
        # drive. Same scratch-cwd pattern as -XbnTicker above; also
        # stages the one Layer 2 picture XFAD draws, from the same
        # Rabenstein source the -GMode block reuses. CSpect-lock: see
        # header.
        if (Test-SdCSpect) {
            throw "CSpect is running - close it before staging (locked sd\ files cause a partial fade fixture)"
        }
        $fadeSrcDir = Join-Path $root 'authoring-kit\externs\fade'
        $fadeBuildDir = Join-Path $root 'tests\out\xbn\_fadebuild'
        New-Item -ItemType Directory -Force $fadeBuildDir | Out-Null
        Push-Location $fadeBuildDir
        try {
            & "$root\tools\sjasmplus\sjasmplus.exe" --msg=war -I "$root\authoring-kit" "$fadeSrcDir\fade.asm"
            if ($LASTEXITCODE -ne 0) { throw "authoring-kit\externs\fade\fade.asm assembly failed" }
            Move-Item "GAME.XBN" "$root\tests\out\xbn\FADE.XBN" -Force
        }
        finally {
            Pop-Location
            Remove-Item $fadeBuildDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        # Same shipped-prebuilt drift guard as -XbnTicker above.
        $fadeShipped = Join-Path $fadeSrcDir 'GAME.XBN'
        $freshF = [IO.File]::ReadAllBytes("$root\tests\out\xbn\FADE.XBN")
        $shipF = [IO.File]::ReadAllBytes($fadeShipped)
        if (-not [System.Linq.Enumerable]::SequenceEqual($freshF, $shipF)) {
            throw "authoring-kit\externs\fade\GAME.XBN is STALE - rebuild it from fade.asm (its build.ps1) and commit both together"
        }
        Copy-Item "$root\tests\out\xbn\FADE.XBN" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\FADE.XBN -> sd\$legName\GAME.XBN (-XbnFade: authoring-kit fade example, not the fixture; shipped prebuilt verified fresh)"
        $fadeArt = "$root\tools\Rabenstein-master\nextdaad\1.NX2"
        if (Test-Path $fadeArt) {
            Copy-Item $fadeArt "$leg\001.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\1.NX2 -> sd\$legName\001.NX2 (XFAD picture)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\1.NX2 missing - XFAD will have no picture to fade"
        }
        $fadeArt2 = "$root\tools\Rabenstein-master\nextdaad\2.NX2"
        if (Test-Path $fadeArt2) {
            Copy-Item $fadeArt2 "$leg\002.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\2.NX2 -> sd\$legName\002.NX2 (XFSC second scene)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\2.NX2 missing - XFSC will have no second scene"
        }
    }
    elseif ($XbnAll) {
        # Combined-collection binary, staged as GAME.XBN INSTEAD of the
        # fixture, so extern.dsf's XTCK/XFAD/XFDI/XFSC verbs chain-
        # dispatch through both modules. Same scratch-cwd pattern and
        # picture staging as -XbnFade above. CSpect-lock: see header.
        # -XbnHints/-XbnClock/-XbnTool below all stage this same binary
        # (same scratch-cwd build, drift guard and picture staging),
        # targeting different verb sets - reduced to a one-line note
        # each rather than repeating this block.
        if (Test-SdCSpect) {
            throw "CSpect is running - close it before staging (locked sd\ files cause a partial XBN fixture)"
        }
        $allSrcDir = Join-Path $root 'authoring-kit\externs\all'
        $allBuildDir = Join-Path $root 'tests\out\xbn\_allbuild'
        New-Item -ItemType Directory -Force $allBuildDir | Out-Null
        Push-Location $allBuildDir
        try {
            & "$root\tools\sjasmplus\sjasmplus.exe" --msg=war -I "$root\authoring-kit" "$allSrcDir\all.asm"
            if ($LASTEXITCODE -ne 0) { throw "authoring-kit\externs\all\all.asm assembly failed" }
            Move-Item "GAME.XBN" "$root\tests\out\xbn\ALL.XBN" -Force
        }
        finally {
            Pop-Location
            Remove-Item $allBuildDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        # Drift guard: the fresh build must match the shipped GAME.XBN.
        $allShipped = Join-Path $allSrcDir 'GAME.XBN'
        $freshA = [IO.File]::ReadAllBytes("$root\tests\out\xbn\ALL.XBN")
        $shipA = [IO.File]::ReadAllBytes($allShipped)
        if (-not [System.Linq.Enumerable]::SequenceEqual($freshA, $shipA)) {
            throw "authoring-kit\externs\all\GAME.XBN is STALE - rebuild it from all.asm (its build.ps1) and commit both together"
        }
        Copy-Item "$root\tests\out\xbn\ALL.XBN" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\ALL.XBN -> sd\$legName\GAME.XBN (-XbnAll: combined collection binary, not the fixture; shipped prebuilt verified fresh)"
        $allArt = "$root\tools\Rabenstein-master\nextdaad\1.NX2"
        if (Test-Path $allArt) {
            Copy-Item $allArt "$leg\001.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\1.NX2 -> sd\$legName\001.NX2 (XFAD picture)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\1.NX2 missing - XFAD will have no picture to fade"
        }
        $allArt2 = "$root\tools\Rabenstein-master\nextdaad\2.NX2"
        if (Test-Path $allArt2) {
            Copy-Item $allArt2 "$leg\002.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\2.NX2 -> sd\$legName\002.NX2 (XFSC second scene)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\2.NX2 missing - XFSC will have no second scene"
        }
        # ALL.XBN's hints module needs a hint file too - same pack as -XbnHints below.
        & "$root\authoring-kit\lib\hintpack.ps1" -In "$root\authoring-kit\STARTER\HINTS.TXT" -Out "$leg\GAME.HNT"
        "staged authoring-kit\STARTER\HINTS.TXT -> sd\$legName\GAME.HNT (packed)"
    }
    elseif ($XbnHints) {
        # Same as -XbnAll, targets XHNP/XHNQ/XHNA/XHNR/XHNT (hints module)
        # plus a packed GAME.HNT.
        if (Test-SdCSpect) {
            throw "CSpect is running - close it before staging (locked sd\ files cause a partial XBN fixture)"
        }
        $allSrcDir = Join-Path $root 'authoring-kit\externs\all'
        $allBuildDir = Join-Path $root 'tests\out\xbn\_allbuild'
        New-Item -ItemType Directory -Force $allBuildDir | Out-Null
        Push-Location $allBuildDir
        try {
            & "$root\tools\sjasmplus\sjasmplus.exe" --msg=war -I "$root\authoring-kit" "$allSrcDir\all.asm"
            if ($LASTEXITCODE -ne 0) { throw "authoring-kit\externs\all\all.asm assembly failed" }
            Move-Item "GAME.XBN" "$root\tests\out\xbn\ALL.XBN" -Force
        }
        finally {
            Pop-Location
            Remove-Item $allBuildDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        # Drift guard: see -XbnAll.
        $allShipped = Join-Path $allSrcDir 'GAME.XBN'
        $freshA = [IO.File]::ReadAllBytes("$root\tests\out\xbn\ALL.XBN")
        $shipA = [IO.File]::ReadAllBytes($allShipped)
        if (-not [System.Linq.Enumerable]::SequenceEqual($freshA, $shipA)) {
            throw "authoring-kit\externs\all\GAME.XBN is STALE - rebuild it from all.asm (its build.ps1) and commit both together"
        }
        Copy-Item "$root\tests\out\xbn\ALL.XBN" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\ALL.XBN -> sd\$legName\GAME.XBN (-XbnHints: combined collection binary, not the fixture; shipped prebuilt verified fresh)"
        $allArt = "$root\tools\Rabenstein-master\nextdaad\1.NX2"
        if (Test-Path $allArt) {
            Copy-Item $allArt "$leg\001.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\1.NX2 -> sd\$legName\001.NX2 (XFAD picture)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\1.NX2 missing - XFAD will have no picture to fade"
        }
        $allArt2 = "$root\tools\Rabenstein-master\nextdaad\2.NX2"
        if (Test-Path $allArt2) {
            Copy-Item $allArt2 "$leg\002.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\2.NX2 -> sd\$legName\002.NX2 (XFSC second scene)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\2.NX2 missing - XFSC will have no second scene"
        }
        & "$root\authoring-kit\lib\hintpack.ps1" -In "$root\authoring-kit\STARTER\HINTS.TXT" -Out "$leg\GAME.HNT"
        "staged authoring-kit\STARTER\HINTS.TXT -> sd\$legName\GAME.HNT (packed)"
    }
    elseif ($XbnClock) {
        # Same as -XbnAll, targets XCLK/XCLA/XCLS/XTMR/XTMI (clock/timer
        # modules), no hint packing.
        if (Test-SdCSpect) {
            throw "CSpect is running - close it before staging (locked sd\ files cause a partial XBN fixture)"
        }
        $allSrcDir = Join-Path $root 'authoring-kit\externs\all'
        $allBuildDir = Join-Path $root 'tests\out\xbn\_allbuild'
        New-Item -ItemType Directory -Force $allBuildDir | Out-Null
        Push-Location $allBuildDir
        try {
            & "$root\tools\sjasmplus\sjasmplus.exe" --msg=war -I "$root\authoring-kit" "$allSrcDir\all.asm"
            if ($LASTEXITCODE -ne 0) { throw "authoring-kit\externs\all\all.asm assembly failed" }
            Move-Item "GAME.XBN" "$root\tests\out\xbn\ALL.XBN" -Force
        }
        finally {
            Pop-Location
            Remove-Item $allBuildDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        # Drift guard: see -XbnAll.
        $allShipped = Join-Path $allSrcDir 'GAME.XBN'
        $freshA = [IO.File]::ReadAllBytes("$root\tests\out\xbn\ALL.XBN")
        $shipA = [IO.File]::ReadAllBytes($allShipped)
        if (-not [System.Linq.Enumerable]::SequenceEqual($freshA, $shipA)) {
            throw "authoring-kit\externs\all\GAME.XBN is STALE - rebuild it from all.asm (its build.ps1) and commit both together"
        }
        Copy-Item "$root\tests\out\xbn\ALL.XBN" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\ALL.XBN -> sd\$legName\GAME.XBN (-XbnClock: combined collection binary, not the fixture; shipped prebuilt verified fresh)"
        $allArt = "$root\tools\Rabenstein-master\nextdaad\1.NX2"
        if (Test-Path $allArt) {
            Copy-Item $allArt "$leg\001.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\1.NX2 -> sd\$legName\001.NX2 (XFAD picture)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\1.NX2 missing - XFAD will have no picture to fade"
        }
        $allArt2 = "$root\tools\Rabenstein-master\nextdaad\2.NX2"
        if (Test-Path $allArt2) {
            Copy-Item $allArt2 "$leg\002.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\2.NX2 -> sd\$legName\002.NX2 (XFSC second scene)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\2.NX2 missing - XFSC will have no second scene"
        }
    }
    elseif ($XbnTool) {
        # Same as -XbnAll, targets XTKP/XTKA/XTKO/XTKT/XSLT (toolkit
        # module), no hint packing.
        if (Test-SdCSpect) {
            throw "CSpect is running - close it before staging (locked sd\ files cause a partial XBN fixture)"
        }
        $allSrcDir = Join-Path $root 'authoring-kit\externs\all'
        $allBuildDir = Join-Path $root 'tests\out\xbn\_allbuild'
        New-Item -ItemType Directory -Force $allBuildDir | Out-Null
        Push-Location $allBuildDir
        try {
            & "$root\tools\sjasmplus\sjasmplus.exe" --msg=war -I "$root\authoring-kit" "$allSrcDir\all.asm"
            if ($LASTEXITCODE -ne 0) { throw "authoring-kit\externs\all\all.asm assembly failed" }
            Move-Item "GAME.XBN" "$root\tests\out\xbn\ALL.XBN" -Force
        }
        finally {
            Pop-Location
            Remove-Item $allBuildDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        # Drift guard: see -XbnAll.
        $allShipped = Join-Path $allSrcDir 'GAME.XBN'
        $freshA = [IO.File]::ReadAllBytes("$root\tests\out\xbn\ALL.XBN")
        $shipA = [IO.File]::ReadAllBytes($allShipped)
        if (-not [System.Linq.Enumerable]::SequenceEqual($freshA, $shipA)) {
            throw "authoring-kit\externs\all\GAME.XBN is STALE - rebuild it from all.asm (its build.ps1) and commit both together"
        }
        Copy-Item "$root\tests\out\xbn\ALL.XBN" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\ALL.XBN -> sd\$legName\GAME.XBN (-XbnTool: combined collection binary, not the fixture; shipped prebuilt verified fresh)"
        $allArt = "$root\tools\Rabenstein-master\nextdaad\1.NX2"
        if (Test-Path $allArt) {
            Copy-Item $allArt "$leg\001.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\1.NX2 -> sd\$legName\001.NX2 (XFAD picture)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\1.NX2 missing - XFAD will have no picture to fade"
        }
        $allArt2 = "$root\tools\Rabenstein-master\nextdaad\2.NX2"
        if (Test-Path $allArt2) {
            Copy-Item $allArt2 "$leg\002.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\2.NX2 -> sd\$legName\002.NX2 (XFSC second scene)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\2.NX2 missing - XFSC will have no second scene"
        }
    }
    elseif ($XbnTrans) {
        # `toolkit transcript` subset, staged as GAME.XBN INSTEAD of the
        # fixture, so extern.dsf's XTRS/XTRI/XTRD/XTRE/XTRQ/XTRL/XTR1/XTR2/
        # XTRF/XTRO verbs have the transcript module to drive (XTR2 needs
        # toolkit fn 70). Transcript left the combined collection binary,
        # so this subset is built fresh by xbnbuild.ps1 rather than staged
        # from all.asm - same scratch-cwd/CSpect-lock pattern as -XbnAll,
        # no shipped binary to drift-check against, no picture or hint
        # staging.
        if (Test-SdCSpect) {
            throw "CSpect is running - close it before staging (locked sd\ files cause a partial XBN fixture)"
        }
        $transOut = "$root\tests\out\xbn\TRANS.XBN"
        Remove-Item $transOut -ErrorAction SilentlyContinue
        $transBuildDir = Join-Path $root 'tests\out\xbn\_transbuild'
        New-Item -ItemType Directory -Force $transBuildDir | Out-Null
        Push-Location $transBuildDir
        try {
            $transBuildLog = & "$root\authoring-kit\lib\xbnbuild.ps1" toolkit transcript -SjasmPlus "$root\tools\sjasmplus\sjasmplus.exe" -Out $transOut
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path $transOut)) {
                throw "xbnbuild.ps1 toolkit transcript failed to produce TRANS.XBN (exit $LASTEXITCODE): $($transBuildLog -join "`n")"
            }
        }
        finally {
            Pop-Location
            Remove-Item $transBuildDir -Recurse -Force -ErrorAction SilentlyContinue
        }
        Copy-Item $transOut "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\TRANS.XBN -> sd\$legName\GAME.XBN (-XbnTrans: toolkit+transcript subset built by xbnbuild.ps1, not the fixture)"
    }
    else {
        Copy-Item "$root\tests\out\xbn\GAME.XBN" "$leg\GAME.XBN" -Force
        "staged tests\out\xbn\GAME.XBN -> sd\$legName\GAME.XBN"
        # XLD2: a v2 save file (no state-area tail), committed and staged
        # unmodified - regenerate with tests\xbn\mkv2sav.py if the
        # fixture's object list changes.
        $v2sav = "$root\tests\xbn\V2.SAV"
        if (Test-Path $v2sav) {
            Copy-Item $v2sav "$leg\V2.SAV" -Force
            "staged tests\xbn\V2.SAV -> sd\$legName\V2.SAV"
        }
        else {
            "WARNING: tests\xbn\V2.SAV missing - run tests\xbn\mkv2sav.py, XLD2 will fail to load"
        }
        # XPAL needs a picture on screen to read back. CSpect-lock: see
        # header.
        $palArt = "$root\tools\Rabenstein-master\nextdaad\1.NX2"
        if (Test-Path $palArt) {
            Copy-Item $palArt "$leg\001.NX2" -Force
            "staged tools\Rabenstein-master\nextdaad\1.NX2 -> sd\$legName\001.NX2 (XPAL picture)"
        }
        else {
            "WARNING: tools\Rabenstein-master\nextdaad\1.NX2 missing - XPAL will have no picture to read"
        }
    }
    $xbnActive = $true
}

$rabActive = $false
if ($Rab) {
    # CSpect-lock (see header): a partial copy here leaves a MIXED set
    # of shapes that the loader's probe chain resolves unpredictably
    # (NX2 variants win over NXI).
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause partial/mixed art sets)"
    }
    # The modernised, next-only DSF (tools\Rabenstein-master\nextdaad) compiles
    # under the bundled DRC with NO preprocessing - every MALUVA X-condact has
    # been removed at source (PICTURE/DISPLAY, SAVE/LOAD, EXIT for the Next
    # reset), so the old remap/grep-gate/MLV_NEXT.BIN shim is gone.
    $rabSrc = "$root\tools\Rabenstein-master\nextdaad"
    $rabensteinWork = Join-Path $root 'tests\out\rabenstein-work'
    Remove-Item $rabensteinWork -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $rabensteinWork | Out-Null
    Copy-Item "$rabSrc\rabenstein.dsf" "$rabensteinWork\NDRAB.DSF" -Force
    Push-Location $rabensteinWork
    try {
        & $ndrc @drcTarget EN NDRAB.DSF NDRAB.DDB -v3 -auto-tokens
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (rabenstein)" }
        Copy-Item NDRAB.DDB "$root\tests\out\rabenstein.ddb" -Force
        try {
            Copy-Item NDRAB.DDB "$leg\GAME.DDB" -Force
            $rabActive = $true
        }
        catch {
            "WARNING: could not copy to sd\$legName\GAME.DDB (likely locked by a running CSpect - close it and copy $rabensteinWork\NDRAB.DDB across manually): $_"
        }
    }
    finally { Pop-Location }

    # Stage the Layer 2 location art (names zero-padded to 3 digits, the
    # shape the interpreter's picture loader probes for). Source set:
    # N.NX2 (320-wide) by default, N.NXI (256-wide) with -Gfx256.
    # -GfxZx0 compresses each file at staging time with z88dk-zx0
    # (tools\z88dk\bin; -q quick mode keeps the pass to seconds, the
    # ratio difference does not matter for tests) into NNN.<ext>.ZX0
    # - a single whole-file ZX0 stream, which the interpreter's
    # gfx_depack accepts exactly like Gfx2Next's own two-stream output.
    # Gfx2Next itself only compresses at CONVERSION time, from an 8-bit
    # paletted source image:
    #   gfx2next -bitmap -pal-embed -zx0 pic.png N.NX2   -> N.NX2.zx0
    # (same for N.NXI; -zx0 APPENDS ".zx0" to the output name). This
    # script has no image-conversion step - the Rabenstein art ships
    # pre-converted - so -GfxZx0 compresses the shipped files instead.
    # No per-number stale-variant sweep any more: sd\RAB\ was emptied at
    # the top of the staging section, so exactly ONE shape per number
    # exists and the loader's probe chain (NX2.ZX0 -> N2Z -> NX2 ->
    # NXI.ZX0 -> NXZ -> NXI) has no leftover to pick up.
    $srcExt = if ($Gfx256) { 'NXI' } else { 'NX2' }
    $zx0 = "$root\tools\z88dk\bin\z88dk-zx0.exe"
    $staged = 0
    Get-ChildItem "$rabSrc\*.$srcExt" | Where-Object { $_.BaseName -match '^\d+$' } | ForEach-Object {
        $art = $_
        $padded = '{0:D3}' -f [int]$art.BaseName
        try {
            if ($GfxZx0) {
                & $zx0 -f -q $art.FullName "$leg\$padded.$srcExt.ZX0" | Out-Null
                if ($LASTEXITCODE -ne 0) { throw "z88dk-zx0 exited $LASTEXITCODE" }
            }
            else {
                Copy-Item $art.FullName "$leg\$padded.$srcExt" -Force
            }
            $staged++
        }
        catch {
            "WARNING: could not stage $($art.Name) (likely locked by a running CSpect - close it and retry): $_"
        }
    }
    $shape = $srcExt + $(if ($GfxZx0) { '.ZX0' } else { '' })
    "staged $staged Rabenstein art file(s) -> sd\$legName\NNN.$shape"
}

$uuActive = $false
if ($UU) {
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause partial/mixed art sets)"
    }
    # tools\urban-upstart\URBAN-UPSTART.DSF is OWNER-AUTHORED and the vendor
    # dir is untracked working material - never edit it here. Same shape as
    # the rabenstein block above: copy into a work dir, run ndrc with no
    # preprocessing, and let a DRC failure abort the script (its
    # error surfacing is the point - do not swallow it).
    # NOTE the HYPHEN. This read URBAN_UPSTART.DSF (underscore) from the
    # day it was written, which matches nothing in the vendor dir, so -UU
    # could never have staged - it died on a bare Copy-Item error that
    # named no cause. The only underscore file there is
    # "URBAN_UPSTART 0.1.DSF", a 16 KB 2020 relic; the real game is the
    # 124 KB hyphenated one. Do not "tidy" this back.
    $uuSrc = "$root\tools\urban-upstart"
    $uuDsf = "$uuSrc\URBAN-UPSTART.DSF"
    if (-not (Test-Path $uuDsf)) {
        $found = (Get-ChildItem "$uuSrc\*.DSF" -ErrorAction SilentlyContinue |
                  ForEach-Object { $_.Name }) -join ', '
        throw "-UU source missing: $uuDsf`n  .DSF files present in ${uuSrc}: $(if ($found) { $found } else { '(none)' })"
    }
    $urbanupstartWork = Join-Path $root 'tests\out\urbanupstart-work'
    Remove-Item $urbanupstartWork -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $urbanupstartWork | Out-Null
    Copy-Item $uuDsf "$urbanupstartWork\NDUU.DSF" -Force
    Push-Location $urbanupstartWork
    try {
        & $ndrc @drcTarget EN NDUU.DSF NDUU.DDB -v3 -auto-tokens
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (urbanupstart)" }
        Copy-Item NDUU.DDB "$root\tests\out\urbanupstart.ddb" -Force
        try {
            Copy-Item NDUU.DDB "$leg\GAME.DDB" -Force
            $uuActive = $true
        }
        catch {
            "WARNING: could not copy to sd\$legName\GAME.DDB (likely locked by a running CSpect - close it and copy $urbanupstartWork\NDUU.DDB across manually): $_"
        }
    }
    finally { Pop-Location }

    # Stage whatever location art exists in the vendor dir root (flat
    # N.NXI/N.NX2, no nextdaad-style subfolder). Prefer NX2 (320-wide) if
    # present, else NXI (256-wide) - today only the NXI set ships (~91
    # files, gaps in the numbering tolerated). No -Gfx256/-GfxZx0
    # modifiers: this corpus ships one art shape, so stage exactly what
    # exists. No stale-variant sweep for the same reason as -Rab: sd\UU\
    # was emptied at the top of the staging section, so a Rabenstein NX2
    # at the same number is not even in this folder.
    $uuExt = if (Get-ChildItem "$uuSrc\*.NX2" -ErrorAction SilentlyContinue) { 'NX2' } else { 'NXI' }
    $uuStaged = 0
    Get-ChildItem "$uuSrc\*.$uuExt" | Where-Object { $_.BaseName -match '^\d+$' } | ForEach-Object {
        $art = $_
        $padded = '{0:D3}' -f [int]$art.BaseName
        try {
            Copy-Item $art.FullName "$leg\$padded.$uuExt" -Force
            $uuStaged++
        }
        catch {
            "WARNING: could not stage $($art.Name) (likely locked by a running CSpect - close it and retry): $_"
        }
    }
    "staged $uuStaged Urban Upstart art file(s) -> sd\$legName\NNN.$uuExt"
}

$partActive = $false
if ($Part) {
    # Two-part fixture pair (four files across two DDBs). CSpect-lock:
    # see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause partial part staging)"
    }
    # sd\PART\ was emptied at the top of the staging section, so all four
    # files below are this run's own; only the PARTn\ shadow directory
    # has to be (re)created.
    New-Item -ItemType Directory -Force "$leg\PART2" | Out-Null

    # Part A (leg-folder root) -> GAME.DDB + 0.XMB. Part 1 is root-only
    # by design (h_xpart/xpart_build_name), and "root" here means the
    # directory the game was launched from - the leg folder - so this is
    # byte-identical to staging any other single-part DDB as the active
    # game.
    $partaWork = Join-Path $root 'tests\out\parta-work'
    Remove-Item $partaWork -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $partaWork | Out-Null
    Copy-Item "$PSScriptRoot\NDPARTA.DSF" "$partaWork\NDPARTA.DSF" -Force
    Push-Location $partaWork
    try {
        # Work dir is wiped at block start: a 0.XMB left by a run that
        # threw before the Move-Item must not be reused if this DSF ever
        # loses its XMESSAGE/XMES step (SP10 lesson, build.ps1/4a68620).
        & $ndrc @drcTarget EN NDPARTA.DSF NDPARTA.DDB -v3 -auto-tokens
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (NDPARTA)" }
        Move-Item NDPARTA.DDB "$leg\GAME.DDB" -Force
        Copy-Item "$leg\GAME.DDB" "$root\tests\out\parta.ddb" -Force
        # NDPARTA.DSF always uses XMESSAGE (its own header comment) -
        # no Test-Path guard, matching -Suite's own condacts.xmb
        # handling: an absence here is a real regression worth throwing
        # on, not a silently-tolerated gap like the plain template.
        if (-not (Test-Path '0.XMB')) { throw "NDPARTA.DSF produced no 0.XMB - XMESSAGE missing from the source?" }
        Move-Item '0.XMB' "$root\tests\out\parta.xmb" -Force
        Copy-Item "$root\tests\out\parta.xmb" "$leg\0.XMB" -Force
    }
    finally { Pop-Location }

    # Part 2 -> GAME2.DDB + PART2\0.XMB (the PARTn\ shadow the
    # interpreter's asset probe expects - SP11 Task 5).
    $partbWork = Join-Path $root 'tests\out\partb-work'
    Remove-Item $partbWork -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $partbWork | Out-Null
    Copy-Item "$PSScriptRoot\NDPARTB.DSF" "$partbWork\NDPARTB.DSF" -Force
    Push-Location $partbWork
    try {
        # Work dir is wiped at block start: a 0.XMB left by a run that
        # threw before the Move-Item must not be reused if this DSF ever
        # loses its XMESSAGE/XMES step (SP10 lesson, build.ps1/4a68620).
        & $ndrc @drcTarget EN NDPARTB.DSF NDPARTB.DDB -v3 -auto-tokens
        if ($LASTEXITCODE -ne 0) { throw "ndrc failed (NDPARTB)" }
        Move-Item NDPARTB.DDB "$leg\GAME2.DDB" -Force
        Copy-Item "$leg\GAME2.DDB" "$root\tests\out\partb.ddb" -Force
        if (-not (Test-Path '0.XMB')) { throw "NDPARTB.DSF produced no 0.XMB - XMES missing from the source?" }
        Move-Item '0.XMB' "$root\tests\out\partb.xmb" -Force
        Copy-Item "$root\tests\out\partb.xmb" "$leg\PART2\0.XMB" -Force
    }
    finally { Pop-Location }

    $partActive = $true
    $partaSize = (Get-Item "$leg\GAME.DDB").Length
    $partbSize = (Get-Item "$leg\GAME2.DDB").Length
    $partaXmbSize = (Get-Item "$leg\0.XMB").Length
    $partbXmbSize = (Get-Item "$leg\PART2\0.XMB").Length
    "staged NDPARTA -> sd\$legName\GAME.DDB ($partaSize bytes) + sd\$legName\0.XMB ($partaXmbSize bytes)"
    "staged NDPARTB -> sd\$legName\GAME2.DDB ($partbSize bytes) + sd\$legName\PART2\0.XMB ($partbXmbSize bytes)"
}

if ($Title) {
    # SP11 Task 1 owner leg fixture: title_present/title_boot (overlay2.asm)
    # probe DAAD.* at boot, so the owner-eye-leg needs one staged.
    # tools\demo-files\DAAD.NX2 is the owner-authored 320x256 title,
    # a gfx2next-converted Layer 2 picture (ADAPTIVE 256,
    # -bitmap -pal-embed; 82432 bytes = 512 pal + 320x256).
    # No DAAD.* variant sweep: the leg folder was emptied at the top of
    # the staging section, so exactly one title is present and the
    # NX2-first probe order is what the leg exercises. The flip side
    # matters more - a leg that does NOT pass -Title now gets no title
    # at all, where a survivor in the shared root used to starve the
    # graphics cache and silently turn burst picture draws into no-ops.
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial title fixture)"
    }
    Copy-Item "$root\tools\demo-files\DAAD.NX2" "$leg\DAAD.NX2" -Force
    "staged tools\demo-files\DAAD.NX2 -> sd\$legName\DAAD.NX2 (320x256 owner title)"
}

if ($Font) {
    # SP12 Task 2 owner leg fixture: font_load (overlay2.asm) probes
    # FONT.CHR at boot (and PARTn\FONT.CHR for parts >= 2), so the
    # owner-eye-leg needs one staged. tools\demo-files\fonts\Crews is a
    # 768-byte classic ZX charset (chars 32-127) - a bold, tilted,
    # graffiti-style face, visually distinctive from the interpreter's
    # plain embedded font at a glance. No test binary is committed
    # (authoring-kit hard rule for this task): fontconv.ps1 builds the
    # full 2048-byte FONT.CHR fresh each run from the .ch8 source
    # plus authoring-kit\lib\default.chr.
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial font fixture)"
    }
    # tools\demo-files\fonts\Crews ships as Crews.zip and is not always
    # extracted (owner-provisioned demo material, not this repo's to
    # unpack) - degrade to no custom font rather than let fontconv.ps1
    # throw on a missing source. That matches "Default (no -Font) stages
    # no font" above: without the archive, -Font stages nothing either,
    # just with a warning explaining why.
    $fontSrc = "$root\tools\demo-files\fonts\Crews\Spectrum\Crews.ch8"
    if (Test-Path $fontSrc) {
        & "$root\authoring-kit\lib\fontconv.ps1" -In $fontSrc -Out "$leg\FONT.CHR" | Out-Null
        $fontSize = (Get-Item "$leg\FONT.CHR").Length
        "staged tools\demo-files\fonts\Crews\Spectrum\Crews.ch8 -> sd\$legName\FONT.CHR ($fontSize bytes, via fontconv.ps1)"
    }
    else {
        "WARNING: $fontSrc absent (Crews.zip not extracted under tools\demo-files\fonts) - FONT.CHR not staged, the embedded font will show instead"
    }

    # SP12 Task 3 owner leg fixture: pointer_load (overlay0.asm) probes
    # POINTER.SPR at boot (and PARTn\POINTER.SPR for parts >= 2), so
    # the owner-eye-leg needs one staged alongside the font fixture just
    # above - same switch, no separate -Pointer flag. No binary is
    # committed (same policy as the font fixture): New-PointerFixture
    # (defined above) generates the 256 bytes right here, a 16x16 solid
    # square with a 2px $E3 (hardware transparent) border, a 1px $00
    # (black) outline, and a $1C (pure green, RGB332) fill - a shape and
    # colour obviously different from mouseArrow's own compiled-in
    # black/white diagonal arrow (overlay0.asm) at a glance.
    [System.IO.File]::WriteAllBytes("$leg\POINTER.SPR", (New-PointerFixture 0x1C))
    "staged a generated 16x16 green square (2px `$E3 border, `$00 outline) -> sd\$legName\POINTER.SPR (256 bytes)"
}

# Bump this whenever a silicon-settled constant OR output-shaping
# internal in nxv2enc.py changes (TMODEL_COEFFS,
# TMODEL_COMPOSITION_FACTOR, TMODEL_SILICON_R, palette/dither
# pipeline, etc) - see the -Vid header comment for why an arg-list
# hash can't catch this class of change. History: 'gap115' = the
# Card #5 gapped resettlement (factor 1.55 -> 1.15, commit
# 4814921); 'pal9' = the 2026-07-27 palette-collapse fix
# (display-lattice palettes + true 9th blue bit + ordered dither -
# wire output changes with identical CLI args); 'pal9b' = the
# palette-lattice review fix-wave (2026-07-27, commits dcc2230/
# 5b47727 review): nearest-level lattice snap (was truncating >>5)
# and DITHER_AMP corrected to the true lattice bin spacing (was ~12%
# narrow) - the pal9 encodes were never hardware-eyeballed, so one
# bump covers both the pal9 and pal9b output-shaping changes at once;
# 'pal9c' = the 2026-07-28 blue-noise dither wave: 32x32 void-and-
# cluster threshold tile replaces the 8x8 Bayer matrix and the default
# dither amplitude drops to 0.5 of a quantization step (videnc
# --dither knob) - every default-args encode's bytes change;
# 'pal9d' = the 2026-07-28 transparency-collision exclusion: palette
# entries packing to byte0 $FE (the player's NR $14 global
# transparency colour) rendered as transparent holes on real
# hardware - the two colliding lattice points (255,255,146)/
# (255,255,182) are excluded from the representable lattice.
# Used by BOTH -Vid and -VidLong cache names (the -VidLong per-entry
# 'tag' only fingerprints CLI operating points, so it is equally
# blind to this class).
# 'pal9e' = the 2026-07-28 SP17 copy-DMA T-model restoration: the
# decode-T model gained the mem-to-mem DMA copy term the task-2
# settlement measured (1091.8 T/chunk + 5.31 T/B) and had been dropped
# from the encoder, so every streamed encode re-derives its per-frame
# op budget. See $encoderGeneration 'pal9f' in authoring-kit/lib/video.ps1.
# 'pal9f' = the 2026-07-28 DMA threshold derivation: NXV2_RUN_DMA_MIN
# 64 -> 71 and NXV2_COPY_DMA_MIN 90 -> 74 (both re-derived as
# setup/(cpu_rate - dma_rate) from the task-2 coefficients), with the
# encoder's mirrors and _fill_t's chunk-and-gate moved to match, so the
# modelled cost of copies in the 74-89 B band and of every multi-chunk
# fill changes and streamed encodes re-derive their op budget. See
# $encoderGeneration 'pal9g' in authoring-kit/lib/video.ps1.
# NO BUMP for the SP17 Yliluoma wave (2026-07-28), deliberately: it
# ADDED an opt-in dither (videnc --dither-mode mixture) and left the
# default path untouched - all six fixtures re-encode SHA256-identical
# to the pre-wave encoder for the same arguments, verified, so a bump
# would have forced a full re-encode for no byte change. See the same
# note on $encoderGeneration in authoring-kit/lib/video.ps1.
# BUMP pal9f -> pal9h (Card #8 silicon re-fit, 2026-07-28): the
# composition factors were re-fitted on measured silicon (flat
# 1.00 -> 1.14, gapped 1.15 -> 1.41 - 003 was missing its frame period
# at the shipped value) and the streaming supply gate's busy term was
# corrected to true decode wall time with the omitted AUDIO phase
# added. TMODEL_COMPOSITION_FACTOR, TMODEL_SILICON_R and
# stream_supply_check all moved, so every leg fixture re-encodes.
# Tag jumps straight to pal9h to stay in step with
# $encoderGeneration in authoring-kit/lib/video.ps1.
# BUMP pal9h -> pal9i (SP17 T0 source retiming, 2026-07-30): videnc now
# BLENDS a source whose own frame rate differs from --fps to the target
# rate, where it used to take the nearest source frame (drop/duplicate).
# No CLI argument changes, so this tag is the only thing that can see
# it. Every fixture off a non-25p source re-encodes: Sintel is 24 fps
# (001/002/004/007/010), Big Buck Bunny 30 (003/008), Jellyfish 29.97
# (005/009). 006 and 011 come off tools\demo-files\1920x1080-25p.mp4 and
# are byte-identical - the filter is skipped outright at the target
# rate - but they re-encode anyway because the tag is in their cache
# name. See $encoderGeneration 'pal9i' in authoring-kit/lib/video.ps1.
# BUMP pal9i -> pal9j (SP17 adaptive tile ladder, 2026-07-30): the
# budget-bound delta schedule walks {32,64,128,256,band} per bound frame
# and keeps the finest rung that still spends >= 99% of the best rung's
# bytes; band importance stays sqrt(err2) - a same-sitting raw-err2
# experiment was reverted (net loss on fixture 008). Every fixture with
# a budget-bound frame re-encodes; 002/005/006 come out byte-identical
# (no bound frame, or no rung beats the band) but re-encode anyway
# because the tag is in their cache name. See $encoderGeneration
# 'pal9j' in authoring-kit/lib/video.ps1.
# BUMP pal9j -> pal9k (tile ladder RE-CUT, 2026-07-30): owner silicon read
# the pal9j ladder as displacement and tearing on 007 (mode-0). Sub-line
# rungs are struck - the ladder walks whole paint-order LINES now - and a
# finer rung must preserve the frame's modelled SUPPLY cost, not just its
# bytes, so it can no longer take decode-T that the auto-budget search
# then pays for in wire (007's budget went 0.64 -> 0.47 under pal9j).
# Every fixture with a budget-bound frame re-encodes; 002/005/006 come out
# byte-identical again but re-encode because the tag is in their cache
# name. See $encoderGeneration 'pal9k' in authoring-kit/lib/video.ps1.
# NO BUMP for the SP17 supply-slack knob (2026-07-30), deliberately: it
# ADDED an opt-in option (videnc --tile-slack, default 0.0 = off) and
# left the default path untouched - all 11 leg/long fixtures re-encode
# SHA256-identical to the pre-knob encoder for the same arguments,
# verified, so a bump would have forced a full re-encode for no byte
# change. See the same note on $encoderGeneration in
# authoring-kit/lib/video.ps1.
# BUMP pal9k -> pal9l (SP17 T8 wave copy-DMA threshold correction,
# 2026-08-01): NXV2_COPY_DMA_MIN 74 -> 81 on the NXBC C073/C074
# measurement (the kernel-only derivation missed the +128 T/op
# fast-handler -> slow-body path difference; measured break-even 81.4)
# with the encoder mirror (copy_dma_min + the new copy_dma_path_t term)
# moved in the same commit. 74-80 B copies re-price as LDI and every
# DMA-path copy op carries the path term, so the modelled decode-T
# changes and every streamed fixture re-derives its op budget. See
# $encoderGeneration 'pal9l' in authoring-kit/lib/video.ps1.
# BUMP pal9l -> pal9m (SP17 W4 encoder wave, 2026-08-02): keyframe-span
# peak pacing (chunks re-priced at the chunked-DMA rate, per-frame
# supply-bounded to 0.95 of the period - keyframe peaks no longer
# out-demand the wire at any budget), 5 s keyframe cadence default,
# drift/staleness triggers re-based on 4x4 local-mean PSNR, the
# NXBO/NXBC two-key dispatch split with the silicon_r density re-key
# and re-derived composition factors (flat 1.19 / gapped 1.46). Every
# fixture re-encodes; streamed fixtures re-derive their budgets ~2-4%
# tighter. See $encoderGeneration 'pal9m' in authoring-kit/lib/video.ps1.
# BUMP pal9m -> pal9n (direct-gate silicon re-fit, 2026-08-02): the
# direct-serve gate re-fitted from the NXBD re-run and the 056/057
# whole-frame playback pair (DIRECT_TRANSPORT_FACTOR 1.20 -> 1.00
# per-byte + the new fixed DIRECT_FRAME_OVERHEAD_MS 2.2). All 12 leg/
# long fixtures re-encode BYTE-IDENTICAL (the gate moves admission,
# not emitted bytes - 010/011 stay the 256x133 regression anchors,
# verified by SHA on the re-encode); the bump records which gate an
# encode was admitted under, since the direct envelope moved
# (25 fps stereo 256x133 -> 256x153; 320x256@12.5 stereo now legal).
# See $encoderGeneration 'pal9n' in authoring-kit/lib/video.ps1.
# BUMP pal9n -> pal9o (SP17 W5 cadence rolling refresh, 2026-08-02):
# the cadence keyframe span (owner silicon: a mid-clip paused frame -
# the span's paced repaint holds the visible surface until KFLIP) is
# replaced by a rolling refresh expressed as ordinary delta frames
# (forced-clean coverage inside the normal per-frame caps, carry-over
# under contention). Measured at the bump (SHA-verified): legs 001-006
# byte-identical (shorter than the 5 s window), 007 byte-identical
# (its cuts fire natural keyframes inside every window), direct
# 010/011 byte-identical; 008 re-encodes +3072 B and 009 -9728 B with
# roll traffic in place of their cadence keyframes (kf events 2 -> 1
# each). See $encoderGeneration 'pal9o' in authoring-kit/lib/video.ps1.
# BUMP pal9o -> pal9p (SP17 low-fps supply + roll guards, 2026-08-02):
# the streamed supply gate now prices the player's low-fps pace
# contention (room-limited T10 audio feed stealing the SD producer's
# only window - three 12.5 fps silicon rows over rate at gate 0.89-0.90)
# and the W5 rolling refresh gains its two corpus-sweep guards. Every
# leg/long fixture is 25 fps, where the contention term is EXACTLY zero,
# so the GATE change moves no fixture; what does move is the roll -
# 008/009 are the only fixtures whose cadence fires, and the guards
# change what their roll frames spend and when their window closes
# (009's window used to strand 12 positions for 124 frames). Measured at
# the bump, SHA-verified: see the table below. See $encoderGeneration
# 'pal9p' in authoring-kit/lib/video.ps1.
# BUMP pal9p -> pal9q (SP17 audio ring = the whole audio bank,
# 2026-08-02): the player's circular audio feed ring grows 2560 -> 8192
# bytes (the session audio bank was always an exclusive 8 KB page with
# 5632 bytes idle), which removes the low-fps pace contention pal9p had
# just priced, and the declarable per-frame audio bound moves
# 2544 -> 3072. Every leg/long fixture is 25 fps, where the contention
# term was ALREADY exactly zero and the audio layout is unchanged, so
# all twelve re-encode BYTE-IDENTICAL - SHA-verified against the pal9p
# caches. The tag moves because the encoder's constants did, which is
# this switch's whole discipline. See $encoderGeneration 'pal9q' in
# authoring-kit/lib/video.ps1.
# BUMP pal9q -> pal9r (SP17 provenance re-derivation, 2026-08-03): two
# silicon-settled constants in nxv2enc.py moved - merge_kstar is priced
# on the supply exchange rate (19.9 T/B) instead of fetch_long, and a
# 16-bit-operand COPY pays the measured slow-parser entry instead of
# copy_dma_path_t. Both are default-path, so this switch's rule fires.
# Measured at the bump, SHA-verified: see the table below.
# See $encoderGeneration 'pal9r' in authoring-kit/lib/video.ps1.
# BUMP pal9r -> pal9s (SP17 DMA DI-bracket fix, 2026-08-03): the
# player's audio-safety burst cap NXV2_DMA_CHUNK moved 256 -> 240 and
# the encoder's copy_dma_chunk/fill_dma_min moved with it, so every
# clip re-prices its DMA bodies ~0.6% dearer in decode-T and
# budget-bound frames admit marginally less. Default-path, so this
# switch's rule fires. This tag was left at 'pal9r' for one day after
# 446f33d bumped $encoderGeneration - see the sync assertion below,
# which exists so that cannot happen again.
# BUMP pal9s -> pal9t (Layer 2 transparency colour move to $E3, encoder
# side, 2026-08-07): build_palette_block's byte0 dodge and the older
# TRANSP_COLLISION/TRANSP_REMAP lattice exclusion (in snap_to_lattice)
# both moved from guarding the old cream $FE pair to the live $E3 pair
# ((255,0,219)/(255,0,255)) - default-path, so this switch's rule
# fires. See $encoderGeneration 'pal9t' in authoring-kit/lib/video.ps1
# for the full account.
# BUMP pal9t -> pal9u (Layer 2 dodge target move $E2 -> $E7,
# 2026-08-18): build_palette_block's collision nudge moved from
# byte0-1 to byte0+4 in lockstep with the interpreter dodge -
# default-path, so this switch's rule fires. See $encoderGeneration
# 'pal9u' in authoring-kit/lib/video.ps1 for the full account.
# BUMP pal9u -> pal9v (T model re-fit to the 8c0cb61 decode chunk-loop
# change, 2026-09-15): default-path, so this switch's rule fires. See
# $encoderGeneration 'pal9v' in authoring-kit/lib/video.ps1.
# Bytes at the bump (pal9u caches -> pal9v, no gate refusal): resident
# 001-006 shrank 5120-36352 B, streamed 007-009 (and 099) grew
# 7680-123392 B, direct 010/011 unchanged. The resident shrink comes from
# T-derived emission thresholds, which move even with no frame
# budget-bound (006: bound_fraction 0 in both eras): merge K* 24.0 ->
# 22.4 B, absorb_max 139 -> 94 B. Same-pipeline PSNR on 004/006/007: mean
# holds or rises, worst never falls - not a quality regression.
# 009 grew most and is content-limited at capacity (util 0.90, wrote OK):
# per the 007/0.981 precedent, a named by-eye check backing VSTR2 on the
# hardware sheet. 010/011 read audio_factor (direct_supply_check) but none
# of their constants moved; not immune in general - a change to
# audio_factor, DIRECT_TRANSPORT_FACTOR or DIRECT_FRAME_OVERHEAD_MS moves
# them.
# BUMP pal9v -> pal9w (sitting-5 model: COPY threshold 53, event-term
# pricing at file offset, re-fit terms, gapped-column direct model) -
# default-path, so this switch's rule fires. See $encoderGeneration
# 'pal9w' in authoring-kit/lib/video.ps1 for the full account.
# Bytes at the bump (pal9v cache -> pal9w re-encode, no gate refusal):
# resident 001-006 shrank 19456-47616 B, streamed 007-009 grew
# 83968-400896 B, direct 010-012 reshaped (Task 22, not model-
# isolated), 013/014 byte-identical.
# BUMP pal9w -> raw1 (--direct writes the raw layout, gated by the KS3
# raw bench fit): --direct output changed layout. 010-014 back the DS1
# rows and stay old-layout through tests\videnc_old_direct.py; delta
# encodes are unchanged. See $encoderGeneration 'raw1' in video.ps1.
# BUMP raw1 -> raw2 (raw gate refitted after the DMA sound and reader trims):
# admitted shapes and the auto sound form change. See $encoderGeneration
# 'raw2' in video.ps1.
# BUMP raw2 -> raw3: auto sound falls back to mono on close scene cuts; admitted clips byte-identical.
# BUMP raw3 -> sp1: the compressed route writes sparse clips; raw clips byte-identical.
# BUMP sp1 -> sp2: sparse timeline recalibrated to KS3 playback; raw and delta clips byte-identical.
# BUMP sp2 -> sp3: three-screen sparse clips (flags $73) with page steps; route default with the uncompressed fallback.
# BUMP sp3 -> sp4: refit of the KS3 bench 2026-11-30; uncompressed clips written as all-full sparse; fallback on rate or on-time share.
# BUMP sp4 -> sp5: all-full clips leave out the picture of a one-frame scene; PREDICT.TXT carries DEBUG figures.
$vidLegSettlementTag = 'sp5'

# INVARIANT: $vidLegSettlementTag MUST equal $encoderGeneration in
# authoring-kit/lib/video.ps1. They are one stamp with two homes - the
# kit's per-title encode-cache key and this harness's fixture-cache key
# - and both exist to force a re-encode when a silicon-settled constant
# in nxv2enc.py moves. If they drift, one side keeps serving a cache
# encoded under the OLD constants and nothing says so. Assert it at the
# point of use rather than at script load, so a desync fails the video
# staging switches and leaves the unrelated DDB fixtures alone.
function Assert-VidEraInSync {
    $videoPs1 = Join-Path $root 'authoring-kit\lib\video.ps1'
    if (-not (Test-Path -LiteralPath $videoPs1)) {
        throw "$videoPs1 missing - cannot verify the encoder era stamp"
    }
    # single-quoted pattern: the `$ must reach the regex engine as a
    # literal, and a double-quoted string would expand it away
    $m = [regex]::Match((Get-Content -LiteralPath $videoPs1 -Raw),
                        '(?m)^\s*\$encoderGeneration\s*=\s*''([^'']+)''')
    if (-not $m.Success) {
        throw "no `$encoderGeneration assignment found in $videoPs1 - the era-stamp sync check needs one"
    }
    if ($m.Groups[1].Value -ne $vidLegSettlementTag) {
        throw ("encoder era stamp DESYNC: video.ps1 `$encoderGeneration = '$($m.Groups[1].Value)' " +
               "but build-tests.ps1 `$vidLegSettlementTag = '$vidLegSettlementTag'. " +
               "Bump both together (they key two encode caches off the same encoder state) " +
               "and add the matching BUMP note in each file.")
    }
}

if ($Vid) {
    Assert-VidEraInSync
    # NXV v2 leg set fixtures - see the -Vid switch's own header comment
    # above for the shape/source/start/duration mapping. CSpect-lock:
    # see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial video fixture)"
    }
    # No stale-clean here: sd\VID\ is emptied once at the top of the
    # staging section and -Vid/-VidLong both fill it, which is why they
    # must be given TOGETHER for the 001-014+099 card (section 40.5).
    # The SP15 T5 per-file scoping this used to carry was a workaround
    # for the shared root and has no job left.
    $vidOutDir = Join-Path $root 'tests\out'
    New-Item -ItemType Directory -Force $vidOutDir | Out-Null
    # dest file -> (NXV v2 shape preset, source clip, --start, --duration)
    # - the leg-card values that reproduce the leg-staged bytes
    # byte-for-byte (the encoder is deterministic).
    $vidLegMap = [ordered]@{
        '001.VID' = @{ shape = 'full';         src = (Join-Path $root 'tools\demo-files\Sintel_1080_10s_30MB.mp4');         start = '00:00:00'; duration = '1.35' }
        '002.VID' = @{ shape = 'classic';      src = (Join-Path $root 'tools\demo-files\Sintel_1080_10s_30MB.mp4');         start = '00:00:00'; duration = '1.8' }
        '003.VID' = @{ shape = '16:9';         src = (Join-Path $root 'tools\demo-files\Big_Buck_Bunny_1080_10s_30MB.mp4'); start = '00:00:03'; duration = '1.0' }
        '004.VID' = @{ shape = 'scope';        src = (Join-Path $root 'tools\demo-files\Sintel_1080_10s_30MB.mp4');         start = '00:00:00'; duration = '1.7' }
        '005.VID' = @{ shape = 'classic-wide'; src = (Join-Path $root 'tools\demo-files\Jellyfish_1080_10s_30MB.mp4');      start = '00:00:04'; duration = '1.6' }
        '006.VID' = @{ shape = '16:9';         src = (Join-Path $root 'tools\demo-files\1920x1080-25p.mp4');                start = '00:00:00'; duration = '5.0' }
    }
    $vidStaged = 0
    foreach ($dest in $vidLegMap.Keys) {
        $shape = $vidLegMap[$dest].shape
        $src = $vidLegMap[$dest].src
        $start = $vidLegMap[$dest].start
        $duration = $vidLegMap[$dest].duration
        if (-not (Test-Path -LiteralPath $src)) {
            "WARNING: $src missing - sd\$legName\$dest not generated"
            continue
        }
        $shapeTag = $shape -replace ':', ''
        $cache = Join-Path $vidOutDir "$([IO.Path]::GetFileNameWithoutExtension($dest))_${shapeTag}_${vidLegSettlementTag}_leg_cache.vid"
        if (-not (Test-Path -LiteralPath $cache)) {
            "encoding sd\$legName\$dest (shape $shape, source $(Split-Path -Leaf $src), start $start dur $duration) via videnc_delta.py - slow, cached at tests\out\$(Split-Path -Leaf $cache) after this run..."
            # old delta layout through tests\videnc_delta.py (a plain videnc call writes sparse);
            # repo tools ffmpeg passed explicitly - the kit default is absent on a fresh clone
            & python "$PSScriptRoot\videnc_delta.py" $src $cache --shape $shape --fps 25 --start $start --duration $duration --ffmpeg "$root\tools\ffmpeg\bin\ffmpeg.exe"
            if ($LASTEXITCODE -ne 0) { throw "videnc_delta.py failed (exit $LASTEXITCODE) - sd\$legName\$dest not staged" }
        }
        if (Test-Path -LiteralPath $cache) {
            Copy-Item -LiteralPath $cache -Destination "$leg\$dest" -Force
            $vidStaged++
        }
    }
    "staged $vidStaged video fixture(s) -> sd\$legName\001.VID..006.VID (NXV v2 leg set: full/classic/16:9/scope/classic-wide/16:9-card)"
}

if ($VidLong) {
    Assert-VidEraInSync
    # SP15 3b STREAMING leg fixtures - full-duration research-clip
    # encodes bigger than the pool ring (see the -VidLong header
    # comment). Cached like -Vid, and shares sd\VID\ with it: give both
    # switches in one invocation for the full 001-014+099 card.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial video fixture)"
    }
    $vidOutDir = Join-Path $root 'tests\out'
    New-Item -ItemType Directory -Force $vidOutDir | Out-Null
    # extraArgs = the streaming-supply operating point (see the -VidLong
    # header comment); tag makes it part of the cache name so a changed
    # point re-encodes instead of silently reusing a stale cache
    $vidLongMap = [ordered]@{
        # 007's operating point RE-DERIVED at the pal9 palette-collapse
        # fix (2026-07-27): dithered display-lattice targets raise the
        # delta demand, the old default point now scores util 1.06 and
        # the gate refuses it; 0.85 is the gate's own named remedy but
        # landed at util 1.00 - AT the streaming ceiling, where the wire
        # bytes carried delta starvation (stale horizontal bands on
        # 123/250 frames at the delta byte ceiling, confirmed on real
        # hardware; player exonerated, zero underruns). Fix (2026-07-28,
        # owner-track): keep sb 0.85, lower dither demand with --dither
        # 0.25 - util 0.981 (below the ceiling), delta-p10 24.68 vs the
        # starved 23.37. Owner ruling 2026-07-28: 007 STAYS this
        # deliberate at-capacity stress fixture - it is still 36.4%
        # budget-bound and still bands on silicon, which is the
        # documented expected picture here (see the -VidLong header).
        # CARD #8 (2026-07-28): all three streamed operating points are
        # now AUTO-DERIVED. The corrected supply gate refuses every one
        # of the hand-pinned budgets below (007 sb0.85+d0.25, 008 sb0.51,
        # 009 sb0.54), and 008 is why: silicon underran it 914/1286 and
        # 1141/1508 frames on two runs with the ring pinned at a depth of
        # one sector, at a budget the OLD gate had passed at util 0.934.
        # Hand-picking a replacement would just be the same guess at a
        # moving target - the encoder's own search (SP17 T1, the shipping
        # default) lands each clip at the 0.90 target under whatever the
        # gate currently is, and re-derives itself when it next moves.
        '007.VID' = @{ shape = 'classic'; src = (Join-Path $root 'tools\demo-files\Sintel_1080_10s_30MB.mp4'); extraArgs = @('--dither', '0.25'); tag = 'autod025' }
        '008.VID' = @{ shape = 'full';    src = (Join-Path $root 'tools\demo-files\Big_Buck_Bunny_1080_10s_30MB.mp4'); extraArgs = @(); tag = 'auto' }
        # 009's operating point RE-DERIVED at the Card #5 gapped prices
        # (composition factor 1.55 -> 1.15, silicon_r gapped 1.20 -> 1.01):
        # the higher decode-T cap made 0.68 unstreamable (gate: util 1.58),
        # and 0.54 lands at util 0.892 - the same ~0.90 target the 3b
        # operating points were chosen against, now +0.63 dB richer
        '009.VID' = @{ shape = '16:9';    src = (Join-Path $root 'tools\demo-files\Jellyfish_1080_10s_30MB.mp4'); extraArgs = @(); tag = 'auto' }
        # 010-014 back the DS1 rows and the regression control: old direct
        # layout, encoded through tests\videnc_old_direct.py (oldDirect).
        # 010 = the DIRECT-SERVE leg (VDIR/VDIRL): all-literal, header hint set,
        # served SD-to-surface with no ring; shape = the fullrate route, 256x167@25
        # stereo (direct gate util 0.9996, the 25 fps 256-wide edge).
        '010.VID' = @{ shape = '256x167'; src = (Join-Path $root 'tools\demo-files\Sintel_1080_10s_30MB.mp4'); extraArgs = @('--direct'); tag = 'direct'; oldDirect = $true }
        # 011 = the DIRECT PACING CARD (DPACE/DPACL): 006's test card and 5.000 s
        # cut at 010's shape. The 256x167 side crop clips the banner's leading "f";
        # the frame number, pts time and seconds box stay inside.
        '011.VID' = @{ shape = '256x167'; src = (Join-Path $root 'tools\demo-files\1920x1080-25p.mp4'); extraArgs = @('--direct'); tag = 'directpace'; start = '00:00:00'; duration = '5.0'; oldDirect = $true }
        # 012 fullrate-wide 320x105@25 (util 0.993, the 320-wide edge); 013 action
        # 320x256@12.5 (0.937); 014 action-169 320x192@12.5 (0.812). 013/014's
        # 12.5 is a second --fps after the loop's --fps 25 (argparse keeps the last).
        '012.VID' = @{ shape = '320x105'; src = (Join-Path $root 'tools\demo-files\Sintel_1080_10s_30MB.mp4'); extraArgs = @('--direct'); tag = 'direct105'; oldDirect = $true }
        # 013/014 use the 011 test-card source/cut, not Sintel: direct-serve
        # cost is content-independent, and the static card keeps frames
        # 1-32 free of the palette re-declares real footage triggers.
        '013.VID' = @{ shape = '320x256'; src = (Join-Path $root 'tools\demo-files\1920x1080-25p.mp4'); extraArgs = @('--direct', '--fps', '12.5'); tag = 'directfull'; start = '00:00:00'; duration = '5.0'; oldDirect = $true }
        '014.VID' = @{ shape = '320x192'; src = (Join-Path $root 'tools\demo-files\1920x1080-25p.mp4'); extraArgs = @('--direct', '--fps', '12.5'); tag = 'direct169'; start = '00:00:00'; duration = '5.0'; oldDirect = $true }
    }
    $vidLongStaged = 0
    foreach ($dest in $vidLongMap.Keys) {
        $shape = $vidLongMap[$dest].shape
        $src = $vidLongMap[$dest].src
        if (-not (Test-Path -LiteralPath $src)) {
            "WARNING: $src missing - sd\$legName\$dest not generated"
            continue
        }
        $shapeTag = $shape -replace ':', ''
        $tag = $vidLongMap[$dest].tag
        if ($tag) { $shapeTag = "${shapeTag}_${tag}" }
        # settlement tag in the name for the same reason as -Vid: an
        # encoder-internal change re-shapes output with identical args
        $cache = Join-Path $vidOutDir "$([IO.Path]::GetFileNameWithoutExtension($dest))_${shapeTag}_${vidLegSettlementTag}_long_cache.vid"
        # optional cut (011, 013, 014 - exact 5.000 s slices of the 60 s test
        # card; everything else is a FULL-duration encode)
        $cut = @()
        if ($vidLongMap[$dest].start)    { $cut += @('--start', $vidLongMap[$dest].start) }
        if ($vidLongMap[$dest].duration) { $cut += @('--duration', $vidLongMap[$dest].duration) }
        if (-not (Test-Path -LiteralPath $cache)) {
            $vidEnc = if ($vidLongMap[$dest].oldDirect) { "$PSScriptRoot\videnc_old_direct.py" } else { "$PSScriptRoot\videnc_delta.py" }
            "encoding sd\$legName\$dest (shape $shape, source $(Split-Path -Leaf $src), $(if ($cut) { "cut $($vidLongMap[$dest].start) dur $($vidLongMap[$dest].duration)" } else { 'FULL duration' })) via $(Split-Path -Leaf $vidEnc) - slow, cached at tests\out\$(Split-Path -Leaf $cache) after this run..."
            & python $vidEnc $src $cache --shape $shape --fps 25 --ffmpeg "$root\tools\ffmpeg\bin\ffmpeg.exe" @($vidLongMap[$dest].extraArgs) @cut
            if ($LASTEXITCODE -ne 0) { throw "$(Split-Path -Leaf $vidEnc) failed (exit $LASTEXITCODE) - sd\$legName\$dest not staged" }
        }
        if (Test-Path -LiteralPath $cache) {
            Copy-Item -LiteralPath $cache -Destination "$leg\$dest" -Force
            $vidLongStaged++
        }
    }
    # 099.VID = a byte-copy of 007. (3c: the DEBUG deliberate-underrun
    # THROTTLE for video 99 is RETIRED - VSTRU is a plain streamed
    # regression leg now; the drill's verdict is on record in Cards
    # #3/#4 and git holds the lever.)
    if (Test-Path -LiteralPath "$leg\007.VID") {
        Copy-Item -LiteralPath "$leg\007.VID" -Destination "$leg\099.VID" -Force
        $vidLongStaged++
    }
    "staged $vidLongStaged long fixture(s) -> sd\$legName\007-014.VID + 099.VID (SP15 3b/3c streaming + direct leg set: VSTR0/VSTR1/VSTR2/VSTRU/VDIR/DPACE + 012-014 direct routes)"
}

if ($VidRawBench) {
    Assert-VidEraInSync
    # Raw direct video bench card - see the -VidRawBench header comment. CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial video fixture)"
    }
    $vrDir = Join-Path $root 'tests\out\vidraw'
    New-Item -ItemType Directory -Force $vrDir | Out-Null
    $vrFfmpeg = "$root\tools\ffmpeg\bin\ffmpeg.exe"
    # The tone source and its clips are keyed on mktoneclip.py's text (line endings normalised).
    $vrToneKey = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash(
        [Text.Encoding]::UTF8.GetBytes(([IO.File]::ReadAllText("$PSScriptRoot\mktoneclip.py")).Replace("`r`n", "`n")))).Replace('-', '').Substring(0, 8).ToLower()
    $vrTone = Join-Path $vrDir "tone8s_$vrToneKey.mp4"
    if (-not (Test-Path -LiteralPath $vrTone)) {
        & python "$PSScriptRoot\mktoneclip.py" --out $vrTone --ffmpeg $vrFfmpeg
        if ($LASTEXITCODE -ne 0) { throw "mktoneclip.py failed (exit $LASTEXITCODE)" }
    }
    $vrSrc = @{
        card   = Join-Path $root 'tools\demo-files\1920x1080-25p.mp4'          # 1 kHz beep each second, L/R alternating
        sintel = Join-Path $root 'tools\demo-files\Sintel_1080_10s_30MB.mp4'   # no audio stream
        sinsnd = Join-Path $root 'tools\demo-files\sintel sound.mp4'
        tone   = $vrTone
    }
    # real = sound bytes a frame (samples x channels); check = rawsound_check --expect
    $vrRaw = [ordered]@{
        '060' = @{ src = 'card';   w = 256; h = 192; fps = '25';            ch = 2; dur = '10.0'; real = 1250; check = 'beeps' }
        '061' = @{ src = 'card';   w = 320; h = 160; fps = '25';            ch = 2; dur = '10.0'; real = 1250; check = 'beeps' }
        '062' = @{ src = 'card';   w = 320; h = 192; fps = '25';            ch = 2; dur = '10.0'; real = 1250; check = 'beeps' }
        '063' = @{ src = 'card';   w = 280; h = 224; fps = '25';            ch = 2; dur = '10.0'; real = 1250; check = 'beeps' }
        '064' = @{ src = 'card';   w = 320; h = 240; fps = '16.67';         ch = 2; dur = '10.0'; real = 1874; check = 'beeps' }
        '065' = @{ src = 'card';   w = 256; h = 240; fps = '16.67';         ch = 2; dur = '10.0'; real = 1874; check = 'beeps' }
        '066' = @{ src = 'card';   w = 256; h = 192; fps = '25';            ch = 1; dur = '10.0'; real = 625;  check = 'monobeeps' }
        '067' = @{ src = 'card';   w = 320; h = 160; fps = '25';            ch = 1; dur = '10.0'; real = 625;  check = 'monobeeps' }
        '068' = @{ src = 'card';   w = 320; h = 192; fps = '25';            ch = 1; dur = '10.0'; real = 625;  check = 'monobeeps' }
        '069' = @{ src = 'card';   w = 280; h = 224; fps = '25';            ch = 1; dur = '10.0'; real = 625;  check = 'monobeeps' }
        '070' = @{ src = 'card';   w = 320; h = 240; fps = '16.67';         ch = 1; dur = '10.0'; real = 937;  check = 'monobeeps' }
        '071' = @{ src = 'card';   w = 256; h = 240; fps = '16.67';         ch = 1; dur = '10.0'; real = 937;  check = 'monobeeps' }
        '072' = @{ src = 'card';   w = 320; h = 256; fps = '12.5';          ch = 2; dur = '10.0'; real = 2500; check = 'beeps' }
        '073' = @{ src = 'sintel'; w = 256; h = 192; fps = '25';            ch = 2; dur = '10.0'; real = 1250; check = 'silent' }
        # 15625/1024 fps: 1024 mono bytes a frame, an exact multiple of 512 (section 1536)
        '074' = @{ src = 'card';   w = 256; h = 192; fps = '15.2587890625'; ch = 1; dur = '10.0'; real = 1024; check = 'monobeeps'; section = 1536 }
        '075' = @{ src = 'sinsnd'; w = 256; h = 192; fps = '25';            ch = 2; dur = '10.0'; real = 1250; check = 'sound' }
        '076' = @{ src = 'sinsnd'; w = 256; h = 192; fps = '25';            ch = 1; dur = '10.0'; real = 625;  check = 'sound' }
        '077' = @{ src = 'tone';   w = 256; h = 192; fps = '25';            ch = 2; dur = '8.0';  real = 1250; check = 'lr' }
        '078' = @{ src = 'tone';   w = 256; h = 192; fps = '25';            ch = 1; dur = '8.0';  real = 625;  check = 'monotones' }
        '079' = @{ src = 'card';   w = 320; h = 256; fps = '25';            ch = 2; dur = '10.0'; real = 1250; check = 'beeps' }
        # sitting 1b sound-term clips: mono pad 286 in a 3-sector section (074 pads 512),
        # 20 s so every armed card row runs; stereo pad 486 in a 4-sector section (064/065: 174)
        '088' = @{ src = 'card';   w = 256; h = 192; fps = '12.5';          ch = 1; dur = '20.0'; real = 1250; check = 'monobeeps'; section = 1536 }
        '089' = @{ src = 'card';   w = 256; h = 192; fps = '20';            ch = 2; dur = '10.0'; real = 1562; check = 'beeps'; section = 2048 }
    }
    $vrCache = @{}
    foreach ($clip in $vrRaw.Keys) {
        $e = $vrRaw[$clip]
        $srcTag = if ($e.src -eq 'tone') { "tone$vrToneKey" } else { $e.src }
        $name = "raw_${srcTag}_$($e.w)x$($e.h)_$($e.fps -replace '\.', 'p')_$(if ($e.ch -eq 2) { 'st' } else { 'mo' })_0-$([int][double]$e.dur)_$vidLegSettlementTag.vid"
        $cache = Join-Path $vrDir $name
        if (-not (Test-Path -LiteralPath $cache)) {
            "encoding $clip ($($e.w)x$($e.h) @ $($e.fps), $($e.ch) ch, $($e.src)) via mkrawclip.py -> tests\out\vidraw\$name"
            & python "$PSScriptRoot\mkrawclip.py" --src $vrSrc[$e.src] --shape "$($e.w)x$($e.h)" --fps $e.fps --channels $e.ch --start 00:00:00 --duration $e.dur --out "$cache.tmp"
            if ($LASTEXITCODE -ne 0) { throw "mkrawclip.py failed (exit $LASTEXITCODE) - $clip not staged" }
            Move-Item -LiteralPath "$cache.tmp" -Destination $cache -Force
        }
        # Header, byte level: the fields the player validates at open, the fps byte the DEBUG
        # NOM= is derived from, and frame 0's tag (last byte of its sound section: 1 = palette).
        $section = ([math]::Floor($e.real / 512) + 1) * 512
        $hb = New-Object byte[] (512 + $section)
        $fs = [IO.File]::OpenRead($cache)
        try { [void]$fs.Read($hb, 0, $hb.Length) } finally { $fs.Close() }
        $sw = if ($e.w -eq 256 -and $e.h -le 192) { 256 } else { 320 }
        $want = [ordered]@{
            magic = @([Text.Encoding]::ASCII.GetString($hb, 0, 5), 'NXVID'); version = @($hb[5], 2)
            'width code' = @($hb[6], [int]($sw -eq 320)); 'height byte' = @($hb[7], ($e.h % 256))
            'fps byte' = @($hb[8], [int][math]::Round([double]$e.fps * 10)); 'frame 0 tag' = @($hb[512 + $section - 1], 1)
            channels = @($hb[9], $e.ch); rate = @(($hb[10] + 256 * $hb[11]), 15625); flags = @($hb[12], 0x13)
            'sound bytes' = @(($hb[17] + 256 * $hb[18]), $e.real)
            cap = @(($hb[21] + 256 * $hb[22]), ([math]::Ceiling($e.w * $e.h / 512) + 1))
            'width word' = @(($hb[23] + 256 * $hb[24]), $(if ($sw -eq 256) { 256 } else { $e.w }))
        }
        foreach ($k in $want.Keys) {
            if ("$($want[$k][0])" -ne "$($want[$k][1])") { throw "-VidRawBench ${clip}: header $k = $($want[$k][0]), expected $($want[$k][1]) ($cache)" }
        }
        $frames = $hb[14] + 256 * $hb[15] + 65536 * $hb[16]
        $nominal = [math]::Round([double]$e.fps * [double]$e.dur)
        if ($frames -lt 33 -or [math]::Abs($frames - $nominal) -gt 2) { throw "-VidRawBench ${clip}: $frames frames, expected $nominal +- 2 (and at least 33 for NXBW)" }
        # Layout walk to EOF and the sound stimulus (pad and tag excluded).
        if ($e.section -and $e.section -ne $section) { throw "-VidRawBench ${clip}: table section $($e.section) disagrees with $section" }
        $chk = & python "$PSScriptRoot\rawsound_check.py" $cache --expect $e.check 2>&1 | ForEach-Object { "$_" }
        if ($LASTEXITCODE -ne 0) { throw "-VidRawBench ${clip}: rawsound_check --expect $($e.check) failed: $($chk -join ' | ')" }
        $m = [regex]::Match(($chk -join "`n"), 'frames=(\d+) channels=(\d+) sound=(\d+) section=(\d+)')
        if (-not $m.Success -or [int]$m.Groups[1].Value -ne $frames -or [int]$m.Groups[4].Value -ne $section) {
            throw "-VidRawBench ${clip}: walk disagrees with the header (frames $frames, section $section): $($chk -join ' | ')"
        }
        "VIDRAW $clip $($e.w)x$($e.h) @ $($e.fps) ch $($e.ch): header ok, frames $frames, section $section, $($e.check): $(($chk | Select-Object -Skip 1 | Select-Object -First 2) -join ' ')"
        $vrCache[$clip] = $cache
    }
    # Header-fault copies: each must differ from its parent only at the offsets mkrawbad printed,
    # and those must be exactly the fault's (offset=new byte).
    $vrBad = [ordered]@{
        '080' = @{ parent = '060'; fault = 'flags11';     want = '12=11' }
        '081' = @{ parent = '060'; fault = 'flags03mono'; want = '9=01 12=03' }
        '082' = @{ parent = '061'; fault = 'width322';    want = '23=42' }
        '083' = @{ parent = '061'; fault = 'width0';      want = '23=00 24=00' }
        '084' = @{ parent = '061'; fault = 'width6';      want = '23=06 24=00' }
        '085' = @{ parent = '060'; fault = 'capplus1';    want = '21=62' }
        '086' = @{ parent = '060'; fault = 'flags1b';     want = '12=1b' }
    }
    foreach ($clip in $vrBad.Keys) {
        $b = $vrBad[$clip]
        $par = $vrCache[$b.parent]
        # outside the leg stamp's cache glob: rewritten on every staging
        New-Item -ItemType Directory -Force (Join-Path $vrDir 'bad') | Out-Null
        $out = Join-Path $vrDir "bad\${clip}_$($b.fault).vid"
        $p = & python "$PSScriptRoot\mkrawbad.py" --in $par --out $out --fault $b.fault 2>&1 | ForEach-Object { "$_" }
        if ($LASTEXITCODE -ne 0) { throw "mkrawbad.py --fault $($b.fault) failed: $($p -join ' | ')" }
        $printed = @($p | ForEach-Object { if ($_ -match '^offset (\d+): [0-9a-f]{2} -> ([0-9a-f]{2})$') { "$($Matches[1])=$($Matches[2])" } })
        if (($printed -join ' ') -ne $b.want) { throw "-VidRawBench ${clip}: mkrawbad printed '$($printed -join ' ')', expected '$($b.want)'" }
        $d = & python "$PSScriptRoot\mkrawbad.py" --diff $par $out 2>&1 | ForEach-Object { "$_" }
        $offs = @($printed | ForEach-Object { $_.Split('=')[0] }) -join ' '
        $sizes = (Get-Item -LiteralPath $par).Length
        if ($LASTEXITCODE -ne 0 -or ($d -join "`n") -ne "differs at: $offs`nsizes: $sizes $sizes") {
            throw "-VidRawBench ${clip}: $out differs from $($b.parent) beyond offsets $offs`: $($d -join ' | ')"
        }
        "VIDRAW $clip = $($b.parent) with $($b.fault): differs only at $offs ($($printed -join ' '))"
        $vrCache[$clip] = $out
    }
    # 010: old-layout direct regression control (Sintel, 256x167 @ 25, as -VidLong 010).
    $old = Join-Path $vrDir "old_sintel_256x167_25_direct_$vidLegSettlementTag.vid"
    if (-not (Test-Path -LiteralPath $old)) {
        "encoding 010 (old-layout direct 256x167 @ 25, Sintel) via videnc_old_direct.py - slow"
        & python "$PSScriptRoot\videnc_old_direct.py" $vrSrc.sintel "$old.tmp" --shape 256x167 --fps 25 --direct --ffmpeg $vrFfmpeg
        if ($LASTEXITCODE -ne 0) { throw "videnc_old_direct.py failed (exit $LASTEXITCODE) - 010 not staged" }
        Move-Item -LiteralPath "$old.tmp" -Destination $old -Force
    }
    # 004: the -Vid delta clip (scope 320x144, Sintel 1.7 s, resident).
    $delta = Join-Path $root "tests\out\004_scope_${vidLegSettlementTag}_leg_cache.vid"
    if (-not (Test-Path -LiteralPath $delta)) {
        "encoding 004 (-Vid scope leg clip) via videnc_delta.py"
        & python "$PSScriptRoot\videnc_delta.py" $vrSrc.sintel $delta --shape scope --fps 25 --start 00:00:00 --duration 1.7 --ffmpeg $vrFfmpeg
        if ($LASTEXITCODE -ne 0) { throw "videnc_delta.py failed (exit $LASTEXITCODE) - 004 not staged" }
    }
    foreach ($ctl in @(@('010', $old, 0x03, 0, 167), @('004', $delta, 0x01, 1, 144))) {
        $hb = New-Object byte[] 512
        $fs = [IO.File]::OpenRead($ctl[1])
        try { [void]$fs.Read($hb, 0, 512) } finally { $fs.Close() }
        if ([Text.Encoding]::ASCII.GetString($hb, 0, 5) -ne 'NXVID' -or $hb[12] -ne $ctl[2] -or $hb[6] -ne $ctl[3] -or $hb[7] -ne $ctl[4] -or $hb[9] -ne 2) {
            throw "-VidRawBench $($ctl[0]): header flags $($hb[12]) width code $($hb[6]) height $($hb[7]) channels $($hb[9]), expected flags $($ctl[2]) code $($ctl[3]) height $($ctl[4]) stereo ($($ctl[1]))"
        }
        "VIDRAW $($ctl[0]): header ok (flags $('{0:X2}' -f $hb[12]), frames $($hb[14] + 256 * $hb[15]))"
        $vrCache[$ctl[0]] = $ctl[1]
    }
    foreach ($clip in ($vrCache.Keys | Sort-Object)) {
        Copy-Item -LiteralPath $vrCache[$clip] -Destination "$leg\$clip.VID" -Force
    }
    "staged $($vrCache.Count) clip(s) -> sd\$legName\ (raw 060-079 and 088-089, header faults 080-086, old direct 010, delta 004)"
}

if ($VidRaw) {
    Assert-VidEraInSync
    # Raw direct video playback card (sitting 2) - see the -VidRaw header comment. CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial video fixture)"
    }
    $v2Dir = Join-Path $root 'tests\out\vidraw2'
    $v2RawDir = Join-Path $root 'tests\out\vidraw'
    New-Item -ItemType Directory -Force $v2Dir, $v2RawDir, (Join-Path $v2Dir 'bad') | Out-Null
    $v2Ff = "$root\tools\ffmpeg\bin\ffmpeg.exe"
    # videnc with the raw direct layout (the kit's --direct writes all-full)
    $v2Enc = "$root\tests\videnc_raw_direct.py"
    $v2Demo = Join-Path $root 'tools\demo-files'
    function Get-V2Key([string]$Text) {
        [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash(
            [Text.Encoding]::UTF8.GetBytes($Text))).Replace('-', '').Substring(0, 8).ToLower()
    }
    # The tone source is -VidRawBench's, keyed on mktoneclip.py's text.
    $v2ToneKey = Get-V2Key ([IO.File]::ReadAllText("$PSScriptRoot\mktoneclip.py")).Replace("`r`n", "`n")
    $v2Tone = Join-Path $v2RawDir "tone8s_$v2ToneKey.mp4"
    if (-not (Test-Path -LiteralPath $v2Tone)) {
        & python "$PSScriptRoot\mktoneclip.py" --out $v2Tone --ffmpeg $v2Ff
        if ($LASTEXITCODE -ne 0) { throw "mktoneclip.py failed (exit $LASTEXITCODE)" }
    }
    # Built sources: (file, start s, length s) segments joined at 25 fps by ffmpeg's concat filter.
    function New-V2Source([string]$Name, [object[]]$Segs, [string]$Total) {
        $key = Get-V2Key ((($Segs | ForEach-Object { "$($_[0])@$($_[1])+$($_[2])" }) -join ';') + "/$Total")
        $out = Join-Path $v2Dir "${Name}_$key.mp4"
        if (Test-Path -LiteralPath $out) { return $out }
        $fa = @('-y', '-v', 'error'); $fc = ''; $i = 0
        foreach ($s in $Segs) {
            $fa += @('-ss', "$($s[1])", '-t', "$($s[2])", '-i', (Join-Path $v2Demo $s[0]))
            $fc += "[${i}:v]fps=25,scale=960:540,setsar=1,format=yuv420p[v$i];[${i}:a]aresample=48000,aformat=channel_layouts=stereo[a$i];"
            $i++
        }
        $fc += ((0..($i - 1) | ForEach-Object { "[v$_][a$_]" }) -join '') + "concat=n=${i}:v=1:a=1[v][a]"
        $fa += @('-filter_complex', $fc, '-map', '[v]', '-map', '[a]', '-t', $Total, '-c:v', 'libx264', '-crf', '18',
                 '-preset', 'fast', '-c:a', 'aac', '-b:a', '192k', "$out.tmp.mp4")
        Write-Host "building tests\out\vidraw2\$(Split-Path -Leaf $out) ($($Segs.Count) segments, $Total s) with ffmpeg"
        & $v2Ff @fa
        if ($LASTEXITCODE -ne 0) { throw "ffmpeg failed building $out (exit $LASTEXITCODE)" }
        Move-Item -LiteralPath "$out.tmp.mp4" -Destination $out -Force
        return $out
    }
    $v2LoopSegs = @()
    for ($i = 0; $i -lt 5; $i++) { foreach ($f in 'sintel', 'bunny', 'jellyfish') { $v2LoopSegs += , @("$f sound.mp4", 0, 10) } }
    $v2Loop = New-V2Source 'loop125' $v2LoopSegs '125'
    # Cuts at frames 75 and 225 (isolated) and 150/156 (a close pair); the encode's report is asserted below.
    $v2Cuts = New-V2Source 'cuts12' @(@('jellyfish sound.mp4', 0, 3), @('bunny sound.mp4', 1, 3), @('sintel sound.mp4', 7, 0.24),
                                     @('jellyfish sound.mp4', 5, 2.76), @('bunny sound.mp4', 5, 3)) '12'
    $v2Src = @{
        sintel = @((Join-Path $v2Demo 'Sintel_1080_10s_30MB.mp4'), 'sintel', 'Sintel_1080_10s_30MB.mp4 (silent)')
        sinsnd = @((Join-Path $v2Demo 'sintel sound.mp4'), 'sinsnd', 'sintel sound.mp4')
        jelsnd = @((Join-Path $v2Demo 'jellyfish sound.mp4'), 'jelsnd', 'jellyfish sound.mp4')
        tone   = @($v2Tone, "tone$v2ToneKey", (Split-Path -Leaf $v2Tone))
        loop   = @($v2Loop, [IO.Path]::GetFileNameWithoutExtension($v2Loop), "$(Split-Path -Leaf $v2Loop) (sintel, bunny, jellyfish sound x5)")
        cuts   = @($v2Cuts, [IO.Path]::GetFileNameWithoutExtension($v2Cuts), "$(Split-Path -Leaf $v2Cuts) (jellyfish, bunny, sintel 0.24 s, jellyfish, bunny sound)")
    }
    # Gate figures (nxv2enc): the height admitted up to h when lower is 1, the form the encode takes,
    # utilisation without / with a palette, frame program, sound bytes and frame cap.
    $v2GatePy = @(
        'import sys, io, json, contextlib',
        "sys.path.insert(0, r'$root\authoring-kit\lib')",
        'import nxv2enc as e',
        'w, h, fps, want, stall, lower = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6] == ''1''',
        'kw = dict(stall_budget=stall)',
        'forms = (''stereo'', ''mono'') if want == ''auto'' else (want,)',
        'tall = max(e.raw_max_height(w, ''auto'', fps, f, **kw) for f in forms)',
        'hh = min(h, tall) if lower else h',
        'out = dict(h=hh, tallest=tall)',
        'try:',
        '    if hh < 1:',
        '        raise SystemExit(''no height at %d wide and %g fps is admitted'' % (w, fps))',
        '    sw, _ = e.raw_surface(w, hh, ''auto'')',
        '    with contextlib.redirect_stdout(io.StringIO()):',
        '        form, chk = e.raw_pick_sound(w, hh, sw, fps, want, **kw)',
        'except SystemExit as x:',
        '    out[''refused''] = str(x)',
        'else:',
        '    ch = 2 if form == ''stereo'' else 1',
        '    lay = e.audio_layout(fps, ch, raw=True)',
        '    pal = e.raw_frame_t(w, hh, sw, fps, form, palette=True, **kw)[''total_t''] / chk[''period_t'']',
        '    out.update(form=form, ch=ch, surface=sw, px=chk[''utilization''], pal=pal, variant=e.raw_variant(w, hh, sw),',
        '               real=lay[2], padded=lay[3], cap=e.raw_layout(w, hh, sw)[''cap_blocks''])',
        'print(json.dumps(out))'
    ) -join "`n"
    function Get-V2Gate($W, $H, $Fps, $Want, $Stall, [bool]$Lower) {
        $j = & python -c $v2GatePy $W $H $Fps $Want $Stall $(if ($Lower) { '1' } else { '0' })
        if ($LASTEXITCODE -ne 0) { throw "-VidRaw: gate helper failed for ${W}x${H} @ $Fps ($Want, $Stall)" }
        return ($j | ConvertFrom-Json)
    }
    # One videnc.py --direct encode (the real CLI, gate in the loop) with its --report JSON beside it.
    function Invoke-V2Encode([string]$Src, [string]$Out, $W, $H, [string]$Fps, [string]$Dur, [string]$Want, [string]$Stall) {
        if ((Test-Path -LiteralPath $Out) -and (Test-Path -LiteralPath "$Out.json")) { return @{ ok = $true } }
        # a refusal is recorded beside the cache name and not re-encoded
        if (Test-Path -LiteralPath "$Out.refused") { return @{ ok = $false; text = (Get-Content -LiteralPath "$Out.refused" -Raw).Trim() } }
        $a = @($Src, "$Out.tmp", '--direct', '--shape', "${W}x${H}", '--fps', $Fps, '--start', '00:00:00', '--duration', $Dur,
               '--report', "$Out.json", '--ffmpeg', $v2Ff)
        if ($Want -ne 'auto') { $a += @('--direct-sound', $Want) }
        if ($Stall -ne 'off') { $a += @('--stall-budget', $Stall) }
        Write-Host "encoding ${W}x${H} @ $Fps ($Want, stall $Stall, $Dur s, $(Split-Path -Leaf $Src)) -> tests\out\vidraw2\$(Split-Path -Leaf $Out)"
        $o = @(& python $v2Enc @a 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) {
            Remove-Item -LiteralPath "$Out.tmp", "$Out.json" -Force -ErrorAction SilentlyContinue
            $msg = @($o | Where-Object { $_ -match '^error:' })
            if (-not $msg) { throw "videnc.py failed without a gate refusal: $($o[-1])" }
            [IO.File]::WriteAllText("$Out.refused", ($msg -join ' '))
            return @{ ok = $false; text = $msg -join ' ' }
        }
        # a scene-cut warning is recorded beside the cache and read back on cached runs
        $warn = @($o | Where-Object { $_ -match '^\s*warning:.*scene cut' } | ForEach-Object { $_.Trim() })
        if ($warn) { [IO.File]::WriteAllText("$Out.warned", ($warn -join ' ')) }
        Move-Item -LiteralPath "$Out.tmp" -Destination $Out -Force
        return @{ ok = $true }
    }
    function Get-V2Warned([string]$Out) {
        if (Test-Path -LiteralPath "$Out.warned") { return (Get-Content -LiteralPath "$Out.warned" -Raw).Trim() }
        return ''
    }
    # Pairs 100-111 (the Goals list order): A = stall budget off, B = measured, Sintel (silent), tallest admitted height up to T's.
    # Pair 106/107 is explicit stereo: Sintel's cuts outrun stereo at 280x224, so it encodes with the stutter warning.
    $v2Goals = @(@(256, 192, '25'), @(320, 160, '25'), @(320, 192, '25'), @(280, 224, '25', 'stereo'), @(320, 240, '16.67'), @(256, 240, '16.67'))
    $v2Clips = [ordered]@{}
    for ($n = 0; $n -lt $v2Goals.Count; $n++) {
        $g = $v2Goals[$n]
        foreach ($ab in @(@(0, 'A', 'off'), @(1, 'B', 'measured'))) {
            $v2Clips['{0:D3}' -f (100 + 2 * $n + $ab[0])] = @{ role = "pair $n $($ab[1])"; src = 'sintel'; w = $g[0]; h = $g[1]; fps = $g[2]
                want = $(if ($g.Count -gt 3) { $g[3] } else { 'auto' }); stall = $ab[2]; dur = '10.0'; lower = $true; check = 'silent' }
        }
    }
    $v2Clips['120'] = @{ role = 'long, budget off'; src = 'loop'; w = 256; h = 192; fps = '25'; want = 'stereo'; stall = 'off'; dur = '120.0'; lower = $true; check = 'sound'; runs = 5 }
    $v2Clips['121'] = @{ role = 'long, budget measured'; src = 'loop'; w = 256; h = 192; fps = '25'; want = 'stereo'; stall = 'measured'; dur = '120.0'; lower = $true; check = 'sound'; runs = 5 }
    $v2Clips['123'] = @{ role = 'fragmented (FRAG\)'; src = 'sinsnd'; like = '100'; fps = '25'; want = 'auto'; stall = 'off'; dur = '10.0'; check = 'sound'; dir = 'FRAG' }
    $v2Clips['125'] = @{ role = 'film sound stereo'; src = 'sinsnd'; like = '100'; fps = '25'; want = 'stereo'; stall = 'off'; dur = '10.0'; check = 'sound' }
    $v2Clips['126'] = @{ role = 'film sound mono'; src = 'sinsnd'; like = '100'; fps = '25'; want = 'mono'; stall = 'off'; dur = '10.0'; check = 'sound' }
    $v2Clips['127'] = @{ role = 'tones left/right'; src = 'tone'; like = '100'; fps = '25'; want = 'stereo'; stall = 'off'; dur = '8.0'; check = 'lr' }
    $v2Clips['128'] = @{ role = 'tones mono'; src = 'tone'; like = '100'; fps = '25'; want = 'mono'; stall = 'off'; dur = '8.0'; check = 'monotones' }
    $v2Clips['129'] = @{ role = 'film sound stereo'; src = 'sinsnd'; w = 320; h = 192; fps = '25'; want = 'stereo'; stall = 'off'; dur = '10.0'; check = 'sound' }
    # Sintel's cut spacing outruns stereo at 280x224 (106/107 carry the warning); jellyfish is cut-free.
    $v2Clips['130'] = @{ role = 'film sound stereo'; src = 'jelsnd'; w = 280; h = 224; fps = '25'; want = 'stereo'; stall = 'off'; dur = '10.0'; check = 'sound' }
    $v2Clips['131'] = @{ role = 'scene cuts'; src = 'cuts'; w = 320; h = 192; fps = '25'; want = 'stereo'; stall = 'off'; dur = '12.0'; check = 'sound'; cuts = $true }
    $v2Clips['132'] = @{ role = 'mono edge'; src = 'sinsnd'; w = 320; h = 208; fps = '25'; want = 'mono'; stall = 'off'; dur = '10.0'; check = 'sound' }
    $v2Clips['133'] = @{ role = 'mono edge'; src = 'sinsnd'; w = 280; h = 224; fps = '25'; want = 'mono'; stall = 'off'; dur = '10.0'; check = 'sound' }
    $v2Res = [ordered]@{}
    foreach ($clip in $v2Clips.Keys) {
        $e = $v2Clips[$clip]
        $asked = "$($e.w)x$($e.h)"
        if ($e.like) {
            $p = $v2Res[$e.like]
            if (-not $p.file) { $v2Res[$clip] = @{ e = $e; refused = "not encoded: clip $($e.like) was not staged" }; "VIDRAW2 $clip SKIPPED: clip $($e.like) was not staged"; continue }
            $e.w = $p.w; $e.h = $p.h; $asked = $p.asked
        }
        $g = Get-V2Gate $e.w $e.h $e.fps $e.want $e.stall ([bool]$e.lower)
        $h = [int]$g.h
        $enc = $null
        if (-not $g.refused) {
            $src = $v2Src[$e.src]
            $name = { param($hh) "${clip}_$($src[1])_$($e.w)x${hh}_$($e.fps -replace '\.', 'p')_$($e.want)_$($e.stall)_0-$([int][double]$e.dur)_$vidLegSettlementTag.vid" }
            $cache = Join-Path $v2Dir (& $name $h)
            $enc = Invoke-V2Encode $src[0] $cache $e.w $h $e.fps $e.dur $e.want $e.stall
            if (-not $enc.ok -and $e.lower -and $enc.text -match "plays these cuts is $($e.w)x(\d+)\.") {
                "VIDRAW2 $clip $($e.w)x$h refused by the scene-cut check, retrying at $($e.w)x$($Matches[1]): $($enc.text)"
                $h = [int]$Matches[1]
                $g = Get-V2Gate $e.w $h $e.fps $e.want $e.stall $false
                $cache = Join-Path $v2Dir (& $name $h)
                if (-not $g.refused) { $enc = Invoke-V2Encode $src[0] $cache $e.w $h $e.fps $e.dur $e.want $e.stall }
            }
        }
        if ($g.refused -or -not $enc.ok) {
            $why = if ($g.refused) { $g.refused } else { $enc.text }
            $v2Res[$clip] = @{ e = $e; w = $e.w; h = $h; asked = $asked; refused = $why }
            "VIDRAW2 $clip REFUSED ($($e.w)x$h @ $($e.fps), $($e.want), stall $($e.stall)): $why"
            continue
        }
        # Header, byte level: the fields the player validates at open, the fps byte and frame 0's tag.
        $section = [int]$g.padded
        $hb = New-Object byte[] (512 + $section)
        $fs = [IO.File]::OpenRead($cache)
        try { [void]$fs.Read($hb, 0, $hb.Length) } finally { $fs.Close() }
        $sw = [int]$g.surface
        $want = [ordered]@{
            magic = @([Text.Encoding]::ASCII.GetString($hb, 0, 5), 'NXVID'); version = @($hb[5], 2)
            'width code' = @($hb[6], [int]($sw -eq 320)); 'height byte' = @($hb[7], ($h % 256))
            'fps byte' = @($hb[8], [int][math]::Round([double]$e.fps * 10)); 'frame 0 tag' = @($hb[512 + $section - 1], 1)
            channels = @($hb[9], [int]$g.ch); rate = @(($hb[10] + 256 * $hb[11]), 15625); flags = @($hb[12], 0x13)
            'sound bytes' = @(($hb[17] + 256 * $hb[18]), [int]$g.real); cap = @(($hb[21] + 256 * $hb[22]), [int]$g.cap)
            'width word' = @(($hb[23] + 256 * $hb[24]), $(if ($sw -eq 256) { 256 } else { $e.w }))
        }
        foreach ($k in $want.Keys) {
            if ("$($want[$k][0])" -ne "$($want[$k][1])") { throw "-VidRaw ${clip}: header $k = $($want[$k][0]), expected $($want[$k][1]) ($cache)" }
        }
        $frames = $hb[14] + 256 * $hb[15] + 65536 * $hb[16]
        $nominal = [math]::Round([double]$e.fps * [double]$e.dur)
        if ([math]::Abs($frames - $nominal) -gt 2) { throw "-VidRaw ${clip}: $frames frames, expected $nominal +- 2" }
        # Layout walk to EOF and the sound stimulus (pad and tag excluded).
        $chk = @(& python "$PSScriptRoot\rawsound_check.py" $cache --expect $e.check 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidRaw ${clip}: rawsound_check --expect $($e.check) failed: $($chk -join ' | ')" }
        $m = [regex]::Match(($chk -join "`n"), 'frames=(\d+) channels=(\d+) sound=(\d+) section=(\d+) palettes=(\d+)')
        if (-not $m.Success -or [int]$m.Groups[1].Value -ne $frames -or [int]$m.Groups[2].Value -ne [int]$g.ch -or
            [int]$m.Groups[3].Value -ne [int]$g.real -or [int]$m.Groups[4].Value -ne $section) {
            throw "-VidRaw ${clip}: walk disagrees with the header (frames $frames, section $section): $($chk -join ' | ')"
        }
        $pals = [int]$m.Groups[5].Value
        $cutList = @((Get-Content -LiteralPath "$cache.json" -Raw | ConvertFrom-Json).scene_cuts | ForEach-Object { [int]$_ })
        if ($pals -ne $cutList.Count + 1) { throw "-VidRaw ${clip}: $pals palette sectors, the report lists $($cutList.Count) scene cut(s)" }
        $note = ''
        if ($e.cuts) {
            $edges = @(0) + $cutList + @($frames)
            $iso = @($cutList | Where-Object { $c = $_; -not ($edges | Where-Object { $_ -ne $c -and [math]::Abs($_ - $c) -lt 50 }) })
            $close = @(for ($i = 1; $i -lt $cutList.Count; $i++) { if ($cutList[$i] - $cutList[$i - 1] -lt 25) { "$($cutList[$i - 1])/$($cutList[$i])" } })
            if ($iso.Count -lt 2) { throw "-VidRaw ${clip}: cuts at $($cutList -join ' '), fewer than two isolated (50 frames from any other cut and the ends)" }
            $note = "cuts at frames $($cutList -join ' '); isolated $($iso -join ' '); close pair $(if ($close) { "$($close -join ' ') admitted" } else { 'none' })"
        }
        $len = (Get-Item -LiteralPath $cache).Length
        $runs = [int][math]::Ceiling($len / 512 / 65535)
        $wantRuns = if ($e.runs) { $e.runs } else { 1 }
        if ($runs -ne $wantRuns) { throw "-VidRaw ${clip}: $len bytes need $runs filemap entries in one piece, expected $wantRuns" }
        $warned = Get-V2Warned $cache
        $v2Res[$clip] = @{ e = $e; w = $e.w; h = $h; asked = $asked; file = $cache; g = $g; frames = $frames; pals = $pals; bytes = $len; runs = $runs; note = $note; warned = $warned
                          s = $(if ([int]$g.ch -eq 2) { 'S' } else { 'D' }); v = $(if ($g.variant -eq 'train') { 'T' } else { 'I' }) }
        "VIDRAW2 $clip $($e.w)x$h @ $($e.fps) $($g.form) stall $($e.stall): header ok, frames $frames, palettes $pals, util $('{0:F4}' -f [double]$g.px) / $('{0:F4}' -f [double]$g.pal), RUNS $runs, $($e.check): $(($chk | Select-Object -Skip 1 | Select-Object -First 1) -join ' ')$(if ($warned) { "; WARNED: $warned" })"
    }
    for ($n = 0; $n -lt $v2Goals.Count; $n++) {
        $a = $v2Res['{0:D3}' -f (100 + 2 * $n)]; $b = $v2Res['{0:D3}' -f (101 + 2 * $n)]
        if ($a.file -and $b.file -and $b.h -gt $a.h) { throw "-VidRaw pair ${n}: B is $($b.w)x$($b.h), taller than A $($a.w)x$($a.h)" }
    }
    # 134: raw width word 324 (over 320, a multiple of 4), a copy of 102 - the player answers VID FMT?.
    $v2Bad = $null
    if ($v2Res['102'].file -and $v2Res['102'].w -eq 320) {
        $v2Bad = Join-Path $v2Dir "bad\134_width324.vid"
        $p = @(& python "$PSScriptRoot\mkrawbad.py" --in $v2Res['102'].file --out $v2Bad --fault width324 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "mkrawbad.py --fault width324 failed: $($p -join ' | ')" }
        $printed = @($p | ForEach-Object { if ($_ -match '^offset (\d+): [0-9a-f]{2} -> ([0-9a-f]{2})$') { "$($Matches[1])=$($Matches[2])" } })
        if (($printed -join ' ') -ne '23=44') { throw "-VidRaw 134: mkrawbad printed '$($printed -join ' ')', expected '23=44'" }
        $d = @(& python "$PSScriptRoot\mkrawbad.py" --diff $v2Res['102'].file $v2Bad 2>&1 | ForEach-Object { "$_" })
        $sizes = (Get-Item -LiteralPath $v2Bad).Length
        if ($LASTEXITCODE -ne 0 -or ($d -join "`n") -ne "differs at: 23`nsizes: $sizes $sizes") { throw "-VidRaw 134: differs from 102 beyond offset 23: $($d -join ' | ')" }
        "VIDRAW2 134 = 102 with width324: differs only at 23 (23=44)"
    }
    else { "VIDRAW2 134 SKIPPED: clip 102 was not staged 320 wide" }
    # Old-layout controls: 010 direct (as -VidRawBench), 004 delta (as -Vid), 007 streamed delta (as -VidLong).
    $v2Old = Join-Path $v2RawDir "old_sintel_256x167_25_direct_$vidLegSettlementTag.vid"
    if (-not (Test-Path -LiteralPath $v2Old)) {
        "encoding 010 (old-layout direct 256x167 @ 25, Sintel) via videnc_old_direct.py - slow"
        & python "$PSScriptRoot\videnc_old_direct.py" $v2Src.sintel[0] "$v2Old.tmp" --shape 256x167 --fps 25 --direct --ffmpeg $v2Ff
        if ($LASTEXITCODE -ne 0) { throw "videnc_old_direct.py failed (exit $LASTEXITCODE) - 010 not staged" }
        Move-Item -LiteralPath "$v2Old.tmp" -Destination $v2Old -Force
    }
    $v2Delta = Join-Path $root "tests\out\004_scope_${vidLegSettlementTag}_leg_cache.vid"
    if (-not (Test-Path -LiteralPath $v2Delta)) {
        "encoding 004 (-Vid scope leg clip) via videnc_delta.py"
        & python "$PSScriptRoot\videnc_delta.py" $v2Src.sintel[0] "$v2Delta.tmp" --shape scope --fps 25 --start 00:00:00 --duration 1.7 --ffmpeg $v2Ff
        if ($LASTEXITCODE -ne 0) { throw "videnc_delta.py failed (exit $LASTEXITCODE) - 004 not staged" }
        Move-Item -LiteralPath "$v2Delta.tmp" -Destination $v2Delta -Force
    }
    $v2Strm = Join-Path $root "tests\out\007_classic_autod025_${vidLegSettlementTag}_long_cache.vid"
    if (-not (Test-Path -LiteralPath $v2Strm)) {
        "encoding 007 (-VidLong classic, Sintel full duration, --dither 0.25) via videnc_delta.py - slow"
        & python "$PSScriptRoot\videnc_delta.py" $v2Src.sintel[0] "$v2Strm.tmp" --shape classic --fps 25 --ffmpeg $v2Ff --dither 0.25
        if ($LASTEXITCODE -ne 0) { throw "videnc_delta.py failed (exit $LASTEXITCODE) - 007 not staged" }
        Move-Item -LiteralPath "$v2Strm.tmp" -Destination $v2Strm -Force
    }
    $v2Ctl = [ordered]@{}
    foreach ($ctl in @(@('010', $v2Old, 0x03, 0, 167, 'old direct 256x167@25, Sintel'), @('004', $v2Delta, 0x01, 1, 144, 'delta scope 320x144@25, Sintel 1.7 s'),
                       @('007', $v2Strm, 0x01, 0, 192, 'streamed delta classic 256x192@25, Sintel'))) {
        $hb = New-Object byte[] 512
        $fs = [IO.File]::OpenRead($ctl[1])
        try { [void]$fs.Read($hb, 0, 512) } finally { $fs.Close() }
        if ([Text.Encoding]::ASCII.GetString($hb, 0, 5) -ne 'NXVID' -or $hb[12] -ne $ctl[2] -or $hb[6] -ne $ctl[3] -or $hb[7] -ne $ctl[4] -or $hb[9] -ne 2) {
            throw "-VidRaw $($ctl[0]): header flags $($hb[12]) width code $($hb[6]) height $($hb[7]) channels $($hb[9]), expected flags $($ctl[2]) code $($ctl[3]) height $($ctl[4]) stereo ($($ctl[1]))"
        }
        $len = (Get-Item -LiteralPath $ctl[1]).Length
        $v2Ctl[$ctl[0]] = @{ file = $ctl[1]; what = $ctl[5]; bytes = $len; runs = [int][math]::Ceiling($len / 512 / 65535); frames = $hb[14] + 256 * $hb[15] }
        if ($v2Ctl[$ctl[0]].runs -ne 1) { throw "-VidRaw $($ctl[0]): $len bytes need more than one filemap entry" }
        "VIDRAW2 $($ctl[0]): header ok (flags $('{0:X2}' -f $hb[12]), frames $($v2Ctl[$ctl[0]].frames))"
    }
    # Stage: 123 and the card script in FRAG\ (kept off the card), the rest in the folder.
    New-Item -ItemType Directory -Force "$leg\FRAG" | Out-Null
    Copy-Item -LiteralPath "$PSScriptRoot\fragcard.ps1" -Destination "$leg\FRAG\fragcard.ps1" -Force
    $v2Staged = 0
    foreach ($clip in $v2Res.Keys) {
        $r = $v2Res[$clip]
        if (-not $r.file) { continue }
        $dest = if ($r.e.dir) { "$leg\$($r.e.dir)\$clip.VID" } else { "$leg\$clip.VID" }
        Copy-Item -LiteralPath $r.file -Destination $dest -Force
        $v2Staged++
    }
    if ($v2Bad) {
        Copy-Item -LiteralPath $v2Bad -Destination "$leg\134.VID" -Force
        $sb = [IO.File]::ReadAllBytes("$leg\134.VID")
        if ($sb[23] -ne 0x44 -or $sb[24] -ne 0x01 -or $sb[12] -ne 0x13 -or $sb[6] -ne 1) {
            throw "-VidRaw 134: staged file reads width word $($sb[23] + 256 * $sb[24]), flags $($sb[12]), code $($sb[6]); expected 324, 13, 1"
        }
        "VIDRAW2 134: staged file width word 324 (bytes 23-24 = 44 01)"
        $v2Staged++
    }
    foreach ($clip in $v2Ctl.Keys) { Copy-Item -LiteralPath $v2Ctl[$clip].file -Destination "$leg\$clip.VID" -Force; $v2Staged++ }
    # tests\out\vidraw-pairs.txt: every fixture, the cost of the stall budget, refusals.
    $L = New-Object System.Collections.Generic.List[string]
    $L.Add("# -VidRaw fixtures, sd\VIDRAW2 (encoder era $vidLegSettlementTag)")
    $L.Add('# util: gate figure on a frame without / with a palette sector. RUNS: ceil(file blocks / 65535), the RUNS= a card copy in one piece reads.')
    $L.Add('# s (DEBUG play log): S stereo or not raw, D mono from the zxnDMA (C after MCTC). v: T column train, I inline, - not raw.')
    $L.Add('')
    $L.Add(('{0,-5} {1,-24} {2,-8} {3,-6} {4,-7} {5,-9} {6,-7} {7,-7} {8,10} {9,6} {10,4} {11} {12} {13,6} {14,4}  {15}' -f
            'clip', 'role', 'shape', 'fps', 'sound', 'stall', 'util', 'pal', 'bytes', 'blocks', 'RUNS', 's', 'v', 'frames', 'pals', 'source'))
    foreach ($clip in $v2Res.Keys) {
        $r = $v2Res[$clip]
        if (-not $r.file) { continue }
        $L.Add(('{0,-5} {1,-24} {2,-8} {3,-6} {4,-7} {5,-9} {6,-7:F4} {7,-7:F4} {8,10} {9,6} {10,4} {11} {12} {13,6} {14,4}  {15}' -f
                $clip, $r.e.role, "$($r.w)x$($r.h)", $r.e.fps, $r.g.form, $r.e.stall, [double]$r.g.px, [double]$r.g.pal, $r.bytes,
                ($r.bytes / 512), $r.runs, $r.s, $r.v, $r.frames, $r.pals, $v2Src[$r.e.src][2]))
        if ($r.asked -ne "$($r.w)x$($r.h)") { $L.Add("      lowered from $($r.asked)") }
        if ($r.note) { $L.Add("      $($r.note)") }
        if ($r.warned) {
            $wf = if ($r.warned -match 'at frame (\d+) \(counting from 1\)') { $Matches[1] } else { '?' }
            $L.Add("      warned at frame ${wf}: $($r.warned)")
        }
    }
    if ($v2Bad) { $L.Add("134   raw width word 324       copy of 102, byte 23 = 44: expect VID FMT?, no report ($((Get-Item -LiteralPath $v2Bad).Length) bytes)") }
    foreach ($clip in $v2Ctl.Keys) {
        $c = $v2Ctl[$clip]
        $L.Add(('{0,-5} {1,-40} {2,10} bytes {3,6} blocks RUNS {4} s S v -  frames {5}' -f $clip, $c.what, $c.bytes, [math]::Ceiling($c.bytes / 512), $c.runs, $c.frames))
    }
    $L.Add('')
    $L.Add('Cost of the stall budget (A = off, B = measured)')
    $L.Add(('{0,-5} {1,-10} {2,-8} {3,-8} {4,10} {5,10} {6,9} {7,-7} {8,-7}' -f 'pair', 'target', 'A', 'B', 'A bytes', 'B bytes', 'B-A', 'A util', 'B util'))
    for ($n = 0; $n -lt $v2Goals.Count; $n++) {
        $g = $v2Goals[$n]; $a = $v2Res['{0:D3}' -f (100 + 2 * $n)]; $b = $v2Res['{0:D3}' -f (101 + 2 * $n)]
        if ($a.file -and $b.file) {
            $L.Add(('{0,-5} {1,-10} {2,-8} {3,-8} {4,10} {5,10} {6,9} {7,-7:F4} {8,-7:F4}' -f "$('{0:D3}' -f (100 + 2 * $n))/$('{0:D3}' -f (101 + 2 * $n))",
                    "$($g[0])x$($g[1])@$($g[2])", "$($a.w)x$($a.h)", "$($b.w)x$($b.h)", $a.bytes, $b.bytes, ($b.bytes - $a.bytes), [double]$a.g.px, [double]$b.g.px))
        }
        else { $L.Add("$('{0:D3}' -f (100 + 2 * $n))/$('{0:D3}' -f (101 + 2 * $n)) $($g[0])x$($g[1])@$($g[2]): not both staged") }
    }
    $L.Add('')
    $L.Add('Refused or skipped')
    $ref = @($v2Res.Keys | Where-Object { -not $v2Res[$_].file })
    if (-not $v2Bad) { $L.Add('134   skipped: clip 102 was not staged 320 wide') }
    if (-not $ref -and $v2Bad) { $L.Add('none') }
    foreach ($clip in $ref) { $r = $v2Res[$clip]; $L.Add("$clip  $($r.e.role), $($r.w)x$($r.h) @ $($r.e.fps), $($r.e.want), stall $($r.e.stall): $($r.refused)") }
    [IO.File]::WriteAllLines((Join-Path $root 'tests\out\vidraw-pairs.txt'), $L)
    "wrote tests\out\vidraw-pairs.txt"
    "staged $v2Staged clip(s) -> sd\$legName\ (pairs 100-111, 120-121, 123 in FRAG\, 125-133, 134, old-layout 010, 004, 007)"
}

if ($VidSparse) {
    Assert-VidEraInSync
    # Sparse video playback card - see the -VidSparse header comment. CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial video fixture)"
    }
    $spDir = Join-Path $root 'tests\out\vidsparse'
    New-Item -ItemType Directory -Force $spDir | Out-Null
    $spFf = "$root\tools\ffmpeg\bin\ffmpeg.exe"
    $spUU = Join-Path $root 'tools\urban-upstart\URBAN-UPSTART-DEMO\VIDEO'
    $spTc = Join-Path $root 'tools\demo-files\test-clips'
    $spRc = 'D:\Rollercoaster\authoring-kit\ADVENTURES-IN-VIDEOLAND\VIDEO\027.mp4'
    $spDf = Join-Path $root 'tools\demo-files'
    # Clip table (PICK nn): 040-052, 054, 055 sparse (--compressed, so the route default never
    # turns one uncompressed), 25 fps, first 10 s (or the whole source when shorter); 004 delta,
    # 129 raw and 100 raw 256x192 are the controls. expect = the property the clip is chosen for;
    # threshold / rateside = the clip's side of ROUTE_ON_TIME_MIN and of its best fit (asserted).
    #   040 UU 151 stereo          041 UU 151 mono            042 UU 152 stereo
    #   043 UU 152 mono            044 RC 027 full (stress)   045 fringe car chase (weakest)
    #   046 church (quiet)         047 plane strobe 9.6 s     048 RC 027 320x136 letterbox
    #   049 police car 5 s (loop)  050 UU 151 dither 0        051 UU 151 hold previous
    #   052 UU 151 auto sound      054 bunny sound (zoom)     055 sintel sound (scenes)
    # 056 old-format refusal; 057-059, 061, 062 all-full twins of 040, 045, 054, 044, 041
    # (--direct at the best fit); 063-066 all-full through --direct.
    # boat.mp4 has no sound stream, so the looping clip is police car.mp4 (continuous sound).
    # The three "sound" demo files carry one shared stereo track (not the films' own sound).
    $spClips = [ordered]@{
        '040' = @{ name = 'UU 151 stereo';          tag = 'uu151';  src = "$spUU\151.mp4"; sound = 'stereo'; threshold = 'above'; rateside = 'above' }
        '041' = @{ name = 'UU 151 mono';            tag = 'uu151';  src = "$spUU\151.mp4"; sound = 'mono' }
        '042' = @{ name = 'UU 152 stereo';          tag = 'uu152';  src = "$spUU\152.mp4"; sound = 'stereo' }
        '043' = @{ name = 'UU 152 mono';            tag = 'uu152';  src = "$spUU\152.mp4"; sound = 'mono' }
        '044' = @{ name = 'stress RC 027 full';     tag = 'rc027';  src = $spRc; sound = 'stereo'; expect = 'leftout'; threshold = 'above'; rateside = 'above' }
        '045' = @{ name = 'weakest car chase';      tag = 'chase';  src = "$spTc\fringe car chase.mp4"; sound = 'stereo'; expect = 'leftout'; threshold = 'below'; rateside = 'below' }
        '046' = @{ name = 'quiet church';           tag = 'church'; src = "$spTc\church.mp4"; sound = 'stereo'; expect = 'noleftout' }
        # 9.6 s: at 10 s the one-frame scene at frame 248 is left out, so no kind 1 opens it.
        '047' = @{ name = 'many cuts plane strobe'; tag = 'strobe'; src = "$spTc\fringe plane strobe.mp4"; sound = 'stereo'; expect = 'scenes'; dur = '9.6' }
        '048' = @{ name = 'letterbox RC 027';       tag = 'rc027';  src = $spRc; sound = 'stereo'; shape = '320x136' }
        '049' = @{ name = 'loop police car 5 s';    tag = 'police'; src = "$spTc\police car.mp4"; sound = 'stereo'; dur = '5' }
        '050' = @{ name = 'UU 151 dither 0';        tag = 'uu151';  src = "$spUU\151.mp4"; sound = 'stereo'; extra = @('--dither', '0') }
        '051' = @{ name = 'UU 151 hold previous';   tag = 'uu151';  src = "$spUU\151.mp4"; sound = 'stereo'; extra = @('--sparse-hold', 'previous') }
        '052' = @{ name = 'UU 151 auto sound';      tag = 'uu151';  src = "$spUU\151.mp4"; sound = 'auto' }
        '054' = @{ name = 'slow zoom bunny sound';  tag = 'bunny';  src = "$spDf\bunny sound.mp4"; sound = 'stereo'; expect = 'zoom'; threshold = 'below'; rateside = 'above' }
        '055' = @{ name = 'scenes sintel sound';    tag = 'sintel'; src = "$spDf\sintel sound.mp4"; sound = 'stereo'; expect = 'scenes' }
    }
    # One cached videnc.py encode: tests\out\vidsparse\<name>_<key>_<era>.vid (+ .json, .log),
    # keyed by source and options. Returns the cache path.
    function Get-SpEncode([string]$Clip, [string]$Name, [string]$Src, [string[]]$Opts) {
        $key = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes(
            "$Src|$($Opts -join ' ')"))).Replace('-', '').Substring(0, 8).ToLower()
        $cache = Join-Path $spDir "${Name}_${key}_$vidLegSettlementTag.vid"
        if (-not ((Test-Path -LiteralPath $cache) -and (Test-Path -LiteralPath "$cache.json") -and (Test-Path -LiteralPath "$cache.log"))) {
            Write-Host "encoding $Clip ($($Opts -join ' ')) -> tests\out\vidsparse\$(Split-Path -Leaf $cache)"
            $o = @(& python "$root\authoring-kit\lib\videnc.py" $Src "$cache.tmp" @Opts --report "$cache.json" --ffmpeg $spFf 2>&1 | ForEach-Object { "$_" })
            if ($LASTEXITCODE -ne 0) {
                Remove-Item -LiteralPath "$cache.tmp", "$cache.json" -Force -ErrorAction SilentlyContinue
                throw "-VidSparse ${Clip}: videnc.py failed (exit $LASTEXITCODE): $(($o | Select-Object -Last 3) -join ' | ')"
            }
            [IO.File]::WriteAllLines("$cache.log", [string[]]$o)
            Move-Item -LiteralPath "$cache.tmp" -Destination $cache -Force
        }
        return $cache
    }
    # Whether a source carries a sound stream (ffprobe), printed per clip for the run sheet.
    $spProbe = "$root\tools\ffmpeg\bin\ffprobe.exe"
    $spHasSound = @{}
    function Get-SpSound([string]$Src) {
        if (-not $spHasSound.ContainsKey($Src)) {
            # stdout only: ffprobe warns on stderr (Sintel_1080: a missing chapter track)
            $a = @(& $spProbe -v error -select_streams a -show_entries stream=index -of csv=p=0 $Src 2>$null)
            if ($LASTEXITCODE -ne 0) { throw "-VidSparse: ffprobe failed on $Src" }
            $spHasSound[$Src] = if (@($a | Where-Object { "$_".Trim() -match '^\d+$' }).Count) { 'sound stream' } else { 'no sound stream' }
        }
        return $spHasSound[$Src]
    }
    # PREDICT line (sparse_fixture_check.py FIELDS) -> @{ field = cell }
    $spFields = @('clip', 'name', 'route', 'sound', 'fps', 'frames', 'sections', 'pictures', 'avg_fps', 'on_time', 'left_out',
                  'forced_full', 'late', 'worst_late', 'direct', 'copper', 'next_window', 'screen_waits', 'palette_waits',
                  'uncompressed_fps', 'default', 'bytes', 'dbg_late', 'dbg_direct', 'dbg_copper', 'dbg_next_window',
                  'dbg_screen_waits', 'dbg_palette_waits')
    function Read-SpPredict([string]$Clip, [string[]]$Chk) {
        $pl = @($Chk | Where-Object { $_ -like "PREDICT`t*" })
        if ($pl.Count -ne 1) { throw "-VidSparse ${Clip}: no PREDICT line from sparse_fixture_check.py: $($Chk -join ' | ')" }
        $c = $pl[0].Split("`t")
        if ($c.Count -ne $spFields.Count + 1) { throw "-VidSparse ${Clip}: PREDICT line has $($c.Count - 1) fields, expected $($spFields.Count)" }
        $p = @{}
        for ($i = 0; $i -lt $spFields.Count; $i++) { $p[$spFields[$i]] = $c[$i + 1] }
        return @{ line = $pl[0].Substring(8); p = $p }
    }
    $spRes = [ordered]@{}
    foreach ($clip in $spClips.Keys) {
        $e = $spClips[$clip]
        if (-not (Test-Path -LiteralPath $e.src)) { throw "-VidSparse ${clip}: source $($e.src) missing" }
        $shape = if ($e.shape) { $e.shape } else { 'full' }
        $dims = if ($e.shape) { $e.shape } else { '320x256' }
        $dur = if ($e.dur) { $e.dur } else { '10' }
        $extra = @($e.extra | Where-Object { $_ })
        $opts = @('--shape', $shape, '--fps', '25', '--start', '00:00:00', '--duration', $dur, '--direct-sound', $e.sound) + $extra
        $cache = Get-SpEncode $clip "${clip}_$($e.tag)_${dims}_$($e.sound)_0-${dur}" $e.src (@('--compressed') + $opts)
        $ca = @($cache, "$cache.json", '--num', $clip, '--name', $e.name, '--sound', $e.sound, '--shape', $dims)
        if ($e.expect) { $ca += @('--expect', $e.expect) }
        if ($e.threshold) { $ca += @('--threshold', $e.threshold, '--rate-side', $e.rateside) }
        $chk = @(& python "$PSScriptRoot\sparse_fixture_check.py" @ca 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidSparse ${clip} ($($e.name)): $($chk -join ' | ')" }
        $pr = Read-SpPredict $clip $chk
        $mg = @($chk | Where-Object { $_ -like "MARGIN`t*" } | ForEach-Object { $_.Substring(7) -replace "`t", '; ' })
        $spRes[$clip] = @{ e = $e; file = $cache; opts = "--compressed $($opts -join ' ')"; optv = $opts; dims = $dims
                           line = $pr.line; p = $pr.p; rep = (Get-Content -LiteralPath "$cache.json" -Raw | ConvertFrom-Json)
                           margin = $(if ($mg) { $mg[0] } else { '' }); srcsnd = (Get-SpSound $e.src)
                           msgs = @(Get-Content -LiteralPath "$cache.log" | Where-Object { $_ -match '^\s+(sparse:|plays at|sound is|more frames)' } | ForEach-Object { $_.Trim() }) }
        "VIDSP $clip $($e.name): flags 73, $($pr.p.sound) sound, $(@($chk | Where-Object { $_ -like 'kinds *' })[0])$(if ($mg) { "; threshold $($e.threshold), rate $($e.rateside): $($mg[0])" })"
    }
    # 051 is 040 with --sparse-hold previous: the two files must differ.
    $h040 = (Get-FileHash -LiteralPath $spRes['040'].file -Algorithm SHA256).Hash
    $h051 = (Get-FileHash -LiteralPath $spRes['051'].file -Algorithm SHA256).Hash
    if ($h040 -eq $h051) { throw "-VidSparse 051: byte-identical to 040 - --sparse-hold previous changed nothing" }
    "VIDSP 051 differs from 040 (hold previous vs hidden)"
    # All-full twins: the sparse twin's source, shape and sound with --direct and no --fps,
    # written all-full at the best fit (nxv2enc.uncompressed_best_fit); default = the twin's own.
    $spAll = [ordered]@{}
    foreach ($t in @(@('057', '040'), @('058', '045'), @('059', '054'), @('061', '044'), @('062', '041'))) {
        $s = $spRes[$t[1]]
        $tv = @('--direct')
        for ($i = 0; $i -lt $s.optv.Count; $i++) { if ($s.optv[$i] -eq '--fps') { $i++ } else { $tv += $s.optv[$i] } }
        $f = Get-SpEncode $t[0] "$($t[0])_twin$($t[1])_$($s.e.tag)_$($s.dims)_$($s.e.sound)" $s.e.src $tv
        $chk = @(& python "$PSScriptRoot\sparse_fixture_check.py" $f "$f.json" --all-full --num $t[0] --name "twin of $($t[1])" `
                     --sound $s.e.sound --shape $s.dims --default $s.p.default 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidSparse $($t[0]) (twin of $($t[1])): $($chk -join ' | ')" }
        $pr = Read-SpPredict $t[0] $chk
        $spAll[$t[0]] = @{ of = $t[1]; file = $f; line = $pr.line; p = $pr.p; src = $s.e.src; srcsnd = $s.srcsnd
                           opts = "$($tv -join ' ')"; notes = @() }
        "VIDSP $($t[0]) twin of $($t[1]): all-full $($s.dims) at $($pr.p.fps) fps $($pr.p.sound) (best fit), late $($pr.p.late); sparse $($t[1]) averages $($s.p.avg_fps), on time $($s.p.on_time)"
    }
    # All-full through --direct: an author's rate (063, 064) or the automatic rate (065, 066).
    $spDirect = [ordered]@{
        '063' = @{ name = 'author rate bunny sound'; tag = 'bunny';  src = "$spDf\bunny sound.mp4"; shape = '320x240'; dims = '320x240'; fps = '16.67'; check = 'stereo' }
        '064' = @{ name = 'letterbox sintel sound';  tag = 'sinsnd'; src = "$spDf\sintel sound.mp4"; shape = '320x192'; dims = '320x192'; fps = '25'; sound = 'stereo' }
        '065' = @{ name = 'cuts plane strobe';       tag = 'strobe'; src = "$spTc\fringe plane strobe.mp4"; shape = 'full'; dims = '320x256'; dur = '9.6' }
        '066' = @{ name = 'classic Sintel';          tag = 'sintel'; src = "$spDf\Sintel_1080_10s_30MB.mp4"; shape = 'classic'; dims = '256x192' }
    }
    foreach ($clip in $spDirect.Keys) {
        $e = $spDirect[$clip]
        if (-not (Test-Path -LiteralPath $e.src)) { throw "-VidSparse ${clip}: source $($e.src) missing" }
        $dur = if ($e.dur) { $e.dur } else { '10' }
        $opts = @('--direct', '--shape', $e.shape) + @(if ($e.fps) { '--fps', $e.fps }) + @('--start', '00:00:00', '--duration', $dur) +
                @(if ($e.sound) { '--direct-sound', $e.sound })
        $f = Get-SpEncode $clip "${clip}_$($e.tag)_$($e.dims)_direct_0-$dur" $e.src $opts
        $want = if ($e.sound) { $e.sound } elseif ($e.check) { $e.check } else { 'auto' }
        $ca = @($f, "$f.json", '--all-full', '--num', $clip, '--name', $e.name, '--sound', $want, '--shape', $e.dims)
        if ($e.fps) { $ca += @('--fps', $e.fps) }
        $chk = @(& python "$PSScriptRoot\sparse_fixture_check.py" @ca 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidSparse ${clip} ($($e.name)): $($chk -join ' | ')" }
        $pr = Read-SpPredict $clip $chk
        $notes = @(Get-Content -LiteralPath "$f.log" | Where-Object { $_ -match '^\s+note:' } | ForEach-Object { $_.Trim() })
        $spAll[$clip] = @{ of = $null; file = $f; line = $pr.line; p = $pr.p; src = $e.src; srcsnd = (Get-SpSound $e.src)
                           opts = $opts -join ' '; notes = $notes }
        "VIDSP $clip $($e.name): all-full $($e.dims) at $($pr.p.fps) fps $($pr.p.sound), late $($pr.p.late), left out $($pr.p.left_out); $($chk[0])"
    }
    # 065 and 061 hold one-frame scenes: their pictures are left out (065 prints the cuts note).
    $cutNote = @($spAll['065'].notes | Where-Object { $_ -like '*frames, at scene cuts on consecutive frames or where a frame would be late.' })
    if (-not $cutNote -or [int]$spAll['065'].p.left_out -lt 1 -or [int]$spAll['061'].p.left_out -lt 1) {
        throw "-VidSparse 065, 061: expected one-frame scenes left out; 065 left out $($spAll['065'].p.left_out), note '$cutNote'; 061 left out $($spAll['061'].p.left_out)"
    }
    $spCutNote = $cutNote[0]
    "VIDSP 065 cuts note: $spCutNote"
    # Host checks, not staged: built with no route and no --fps (the kit default), 045 and 054 fall
    # back (058, 059 byte for byte), 040 and 044 stay compressed (themselves byte for byte).
    $spDefault = [ordered]@{}
    foreach ($d in @(@('045', '058', 'rate'), @('054', '059', 'on_time'), @('040', '040', $null), @('044', '044', $null))) {
        $s = $spRes[$d[0]]
        $dv = @()
        for ($i = 0; $i -lt $s.optv.Count; $i++) { if ($s.optv[$i] -eq '--fps') { $i++ } else { $dv += $s.optv[$i] } }
        $f = Get-SpEncode "$($d[0]) default" "$($d[0])d_$($s.e.tag)_$($s.dims)_$($s.e.sound)_default" $s.e.src $dv
        $dr = Get-Content -LiteralPath "$f.json" -Raw | ConvertFrom-Json
        $hd = (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash
        if ($d[2]) {
            if ($dr.route -ne 'allfull' -or -not $dr.route_fallback -or $dr.route_reason -ne $d[2]) {
                throw "-VidSparse $($d[0]) default: route $($dr.route) fallback $($dr.route_fallback) reason $($dr.route_reason), expected allfull by fallback on $($d[2])"
            }
            if ($hd -ne (Get-FileHash -LiteralPath $spAll[$d[1]].file -Algorithm SHA256).Hash) { throw "-VidSparse $($d[0]) default: fell back but differs from $($d[1])" }
            $spDefault[$d[0]] = "fell back on $($d[2]), byte-identical to $($d[1])"
        }
        else {
            if ($dr.route -ne 'sparse' -or $dr.route_fallback) { throw "-VidSparse $($d[0]) default: route $($dr.route) fallback $($dr.route_fallback), expected sparse with no fallback" }
            if ($hd -ne (Get-FileHash -LiteralPath $s.file -Algorithm SHA256).Hash) { throw "-VidSparse $($d[0]) default: stayed sparse but differs from $($d[0])" }
            $spDefault[$d[0]] = "stayed compressed, byte-identical to $($d[0])"
        }
        "VIDSP $($d[0]) default build: $($spDefault[$d[0]])"
    }
    # 045 with --fps 25 and no route: the rate is kept - compressed, byte for byte 045, one warning.
    $s = $spRes['045']
    $f = Get-SpEncode '045 typed' "045t_$($s.e.tag)_$($s.dims)_$($s.e.sound)_typed25" $s.e.src $s.optv
    $dr = Get-Content -LiteralPath "$f.json" -Raw | ConvertFrom-Json
    $tw = @(Get-Content -LiteralPath "$f.log" | Where-Object { $_ -match '^\s+warning: this clip cannot keep the 25 frames a second asked for' })
    if ($dr.route -ne 'sparse' -or $dr.route_fallback -or $dr.route_reason -ne 'fps' -or $dr.fps -ne 25 -or $tw.Count -ne 1) {
        throw "-VidSparse 045 typed: route $($dr.route) fallback $($dr.route_fallback) reason $($dr.route_reason) fps $($dr.fps), $($tw.Count) warning(s); expected sparse at 25 with one warning"
    }
    if ((Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $s.file -Algorithm SHA256).Hash) { throw "-VidSparse 045 typed: kept compressed but differs from 045" }
    $spDefault['045t'] = 'with --fps 25 kept compressed at 25, byte-identical to 045, warned'
    "VIDSP 045 with --fps 25: $($spDefault['045t']) - $($tw[0].Trim())"
    $spFalls = @($spRes.Keys | Where-Object { $spRes[$_].p.default -eq 'fallback' })
    "VIDSP fall back with no route under the shipped default: $(if ($spFalls) { $spFalls -join ' ' } else { 'none' })"
    # 056: a part 2 sparse clip (flags 33) the player must refuse; copied once from the last
    # sitting's leg folder and kept in the cache.
    $sp056 = Join-Path $spDir '056_old_sp2_046.vid'
    if (-not (Test-Path -LiteralPath $sp056)) {
        $o56 = Join-Path $root 'sd\LEGSPB2A\046.VID'
        if (-not (Test-Path -LiteralPath $o56)) { throw "-VidSparse 056: no cached $sp056 and no $o56 to copy it from" }
        Copy-Item -LiteralPath $o56 -Destination $sp056
    }
    $chk = @(& python "$PSScriptRoot\sparse_fixture_check.py" $sp056 --old 2>&1 | ForEach-Object { "$_" })
    if ($LASTEXITCODE -ne 0) { throw "-VidSparse 056: $($chk -join ' | ')" }
    "VIDSP 056 old format: flags 33 (refused by the player)"
    # Cache flush pair (FLUSH / KEEP in tests\test.dsf): 18 full-screen pictures 011-028 and the
    # 320x128 picture 030, from frames of demo clips through the kit's picture stage.
    $spArt = Join-Path $spDir 'flushart'
    New-Item -ItemType Directory -Force "$spArt\IMAGES", "$spArt\DATA" | Out-Null
    $grab = @{}
    foreach ($n in 11..28) { $grab[$n] = @("$spDf\1920x1080-25p.mp4", ('{0:0.00}' -f (0.2 + 0.4 * ($n - 11))), 'scale=320:256:flags=lanczos') }
    $grab[30] = @("$spDf\Big_Buck_Bunny_1080_10s_30MB.mp4", '2.00', 'scale=320:180:flags=lanczos,crop=320:128')
    foreach ($n in $grab.Keys) {
        $png = Join-Path $spArt ('IMAGES\{0:D3}.png' -f $n)
        if (Test-Path -LiteralPath $png) { continue }
        & $spFf -hide_banner -loglevel error -y -ss $grab[$n][1] -i $grab[$n][0] -frames:v 1 -vf "$($grab[$n][2]),split[a][b];[a]palettegen=max_colors=255:reserve_transparent=0[p];[b][p]paletteuse=dither=none" $png
        if ($LASTEXITCODE -ne 0) { throw "-VidSparse flush art: ffmpeg failed on $png" }
    }
    Push-Location $spArt
    try {
        $o = @(& pwsh -NoProfile -File "$root\authoring-kit\lib\assets.ps1" -Stage Pictures -Gfx "$root\tools\gfx2next\gfx2next.exe" -Src $spArt -Data "$spArt\DATA" 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidSparse flush art: assets.ps1 failed: $(($o | Select-Object -Last 3) -join ' | ')" }
    }
    finally { Pop-Location }
    $chk = @(& python "$PSScriptRoot\flush_fixture_check.py" "$root\tests\out\template.ddb" "$spArt\DATA" 2>&1 | ForEach-Object { "$_" })
    if ($LASTEXITCODE -ne 0) { throw "-VidSparse flush pair: $($chk -join ' | ')" }
    "VIDSP $($chk[-1])"
    # Controls, not re-encoded: raw 129 and raw 256x192 100 (-VidRaw) and delta 004 (-Vid), this
    # era's cache else raw3's (raw3 -> sp5 left raw and delta bytes unchanged).
    $spCtl = [ordered]@{}
    foreach ($c in @(@('129', 'tests\out\vidraw2\129_sinsnd_320x192_25_stereo_off_0-10_{0}.vid', 0x13, 1, 192, 'raw 320x192@25 stereo, sintel sound (-VidRaw 129)', "$spDf\sintel sound.mp4"),
                     @('100', 'tests\out\vidraw2\100_sintel_256x192_25_auto_off_0-10_{0}.vid', 0x13, 0, 192, 'raw 256x192@25 stereo on the 256 screen, Sintel (-VidRaw 100)', "$spDf\Sintel_1080_10s_30MB.mp4"),
                     @('004', 'tests\out\004_scope_{0}_leg_cache.vid', 0x01, 1, 144, 'delta scope 320x144@25, Sintel 1.7 s (-Vid 004)', $null))) {
        $f = @($vidLegSettlementTag, 'raw3') | ForEach-Object { Join-Path $root ($c[1] -f $_) } | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if (-not $f) { throw "-VidSparse control $($c[0]): no cached $($c[1] -f $vidLegSettlementTag) or raw3 copy - run -VidRaw (129) or -Vid (004) first" }
        $hb = New-Object byte[] 512
        $fs = [IO.File]::OpenRead($f)
        try { [void]$fs.Read($hb, 0, 512) } finally { $fs.Close() }
        if ([Text.Encoding]::ASCII.GetString($hb, 0, 5) -ne 'NXVID' -or $hb[12] -ne $c[2] -or $hb[6] -ne $c[3] -or $hb[7] -ne $c[4] -or $hb[9] -ne 2) {
            throw "-VidSparse control $($c[0]): header flags $($hb[12]) width code $($hb[6]) height $($hb[7]) channels $($hb[9]), expected flags $($c[2]) code $($c[3]) height $($c[4]) stereo ($f)"
        }
        $spCtl[$c[0]] = @{ file = $f; what = $c[5]; bytes = (Get-Item -LiteralPath $f).Length; srcsnd = $(if ($c[6]) { Get-SpSound $c[6] } else { '-' }) }
        "VIDSP control $($c[0]): header ok (flags $('{0:X2}' -f $hb[12])), $(Split-Path -Leaf $f)"
    }
    # PREDICT.TXT: one tab-separated line a sparse or all-full clip, every figure from its --report JSON.
    $spLines = [ordered]@{}
    foreach ($k in @($spRes.Keys) + @($spAll.Keys) | Sort-Object) { $spLines[$k] = $(if ($spRes.Contains($k)) { $spRes[$k] } else { $spAll[$k] }) }
    $L = New-Object System.Collections.Generic.List[string]
    $L.Add("# -VidSparse predictions, sd\VIDSP (encoder era $vidLegSettlementTag); the switch counts (direct, copper, next_window) are read on the DEBUG leg only")
    $L.Add('# late, direct, copper, next_window, screen_waits, palette_waits = the shipped (Release) build; dbg_* = the same for the DEBUG build - the DEBUG leg is compared against dbg_*')
    $L.Add('# route = sparse or allfull; fps = the header rate; frames = sections after the opening one; late = pictures painted past their due point (SPA middle field)')
    $L.Add('# on_time = share of pictures painted by their due time (sparse: unforced only); worst_late in periods')
    $L.Add('# direct / copper / next_window = disjoint switch counts (the DEBUG SW row prints the same three); screen_waits / palette_waits = pictures that waited')
    $L.Add('# uncompressed_fps = the best fit (nxv2enc.uncompressed_best_fit); default = what the shipped default route does with the clip (compressed or fallback)')
    $L.Add($spFields -join "`t")
    foreach ($k in $spLines.Keys) { $L.Add($spLines[$k].line) }
    $L.Add('# notes: 049 (LOOP) - the prediction is for pass 1 only (the loop seam is not modelled)')
    $L.Add("# notes: built with no route: $(($spDefault.Keys | ForEach-Object { "$_ $($spDefault[$_])" }) -join '; ')")
    $L.Add("# notes: 065 $spCutNote")
    $mute = @(@($spLines.Keys | Where-Object { $spLines[$_].srcsnd -eq 'no sound stream' }) + @($spCtl.Keys | Where-Object { $spCtl[$_].srcsnd -eq 'no sound stream' }) | Sort-Object)
    $L.Add("# notes: source with no sound stream (silent): $(if ($mute) { $mute -join ' ' } else { 'none' })")
    $spPredict = Join-Path $spDir 'PREDICT.TXT'
    [IO.File]::WriteAllLines($spPredict, $L)
    foreach ($clip in $spRes.Keys) { Copy-Item -LiteralPath $spRes[$clip].file -Destination "$leg\$clip.VID" -Force }
    foreach ($clip in $spCtl.Keys) { Copy-Item -LiteralPath $spCtl[$clip].file -Destination "$leg\$clip.VID" -Force }
    foreach ($clip in $spAll.Keys) { Copy-Item -LiteralPath $spAll[$clip].file -Destination "$leg\$clip.VID" -Force }
    Copy-Item -LiteralPath $sp056 -Destination "$leg\056.VID" -Force
    foreach ($n in $grab.Keys) { Copy-Item -LiteralPath (Join-Path $spArt ('DATA\{0:D3}.NX2' -f $n)) -Destination ("$leg\{0:D3}.NX2" -f $n) -Force }
    Copy-Item -LiteralPath $spPredict -Destination "$leg\PREDICT.TXT" -Force
    ''
    $fmt = '{0,-4} {1,-23} {2,-7} {3,-6} {4,5} {5,5} {6,7} {7,7} {8,4} {9,4} {10,6} {11,4} {12,4} {13,4} {14,4} {15,5} {16,-10} {17,9}  {18}'
    ($fmt -f 'clip', 'name', 'route', 'sound', 'fps', 'pics', 'avg fps', 'on time', 'left', 'late', 'direct', 'copp', 'next', 'scrW', 'palW', 'unc', 'default', 'bytes', 'source (sound stream) / options')
    foreach ($k in $spLines.Keys) {
        $r = $spLines[$k]; $p = $r.p
        ($fmt -f $k, $p.name, $p.route, $p.sound, $p.fps, $p.pictures, $p.avg_fps, $p.on_time, $p.left_out, $p.late, $p.direct, $p.copper,
            $p.next_window, $p.screen_waits, $p.palette_waits, $p.uncompressed_fps, $p.default, $p.bytes,
            "$(Split-Path -Leaf $(if ($r.e) { $r.e.src } else { $r.src })) ($($r.srcsnd)): $($r.opts)")
    }
    ('{0,-4} {1,-80} {2,10}' -f '056', 'old format (flags 33), part 2 copy of 046', (Get-Item -LiteralPath $sp056).Length)
    foreach ($clip in $spCtl.Keys) { ('{0,-4} {1,-80} {2,10}' -f $clip, "$($spCtl[$clip].what) ($($spCtl[$clip].srcsnd))", $spCtl[$clip].bytes) }
    "VIDSP 052 (auto sound) encoder lines: $($spRes['052'].msgs -join ' / ')"
    foreach ($k in @('063', '064', '065', '066')) { "VIDSP $k encoder notes: $(if ($spAll[$k].notes) { $spAll[$k].notes -join ' / ' } else { 'none' })" }
    "wrote tests\out\vidsparse\PREDICT.TXT"
    "staged $($spRes.Count + $spAll.Count + 1 + $spCtl.Count) clip(s), $($grab.Count) picture(s) + PREDICT.TXT -> sd\$legName\ (sparse 040-052, 054, 055, old 056, all-full 057-059, 061-066, controls raw 129, raw 100, delta 004, flush art 011-028, 030)"
}

if ($VidShape) {
    Assert-VidEraInSync
    # Pixel-shape card - see the -VidShape header comment. CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial video fixture)"
    }
    $shDir = Join-Path $root 'tests\out\vidshape'
    $shArt = Join-Path $shDir 'art'
    New-Item -ItemType Directory -Force "$shArt\IMAGES", "$shArt\DATA", "$shDir\preview" | Out-Null
    $shFf = "$root\tools\ffmpeg\bin\ffmpeg.exe"
    $shExe = "$root\authoring-kit\tools\vidtools\videnc.exe"
    $shExeKey = (Get-FileHash -LiteralPath $shExe -Algorithm SHA256).Hash.Substring(0, 8).ToLower()
    $o = @(& python "$PSScriptRoot\art\mkshapes.py" $shArt 2>&1 | ForEach-Object { "$_" })
    if ($LASTEXITCODE -ne 0) { throw "-VidShape art: mkshapes.py failed: $($o -join ' | ')" }
    # Sources: the square-pixel still with the dot orbiting for 8 s, then the same frames as
    # 720x576 at 64:45 - .mp4 with the codec's sample aspect, .mkv with codec 16:15 and the
    # container's 64:45 (the second "SAR a:b DAR c:d" on ffmpeg's stream line).
    $src1080 = "$shArt\circle1080.mp4"; $src576 = "$shArt\circle576.mp4"; $src576k = "$shArt\circle576.mkv"
    $orbit = "overlay=x='$(1920 / 2)+300*cos(2*PI*t/4)-24':y='$(1080 / 2)+300*sin(2*PI*t/4)-24'"
    $ffRuns = @(
        @('-loop', '1', '-framerate', '25', '-t', '8', '-i', "$shArt\frame1080.png", '-loop', '1', '-framerate', '25', '-t', '8', '-i', "$shArt\dot.png",
          '-filter_complex', "[0][1]$orbit,format=yuv420p,setsar=1", '-c:v', 'libx264', '-crf', '12', '-r', '25', '-t', '8', $src1080),
        @('-i', $src1080, '-vf', 'scale=720:576:flags=lanczos,setsar=64/45', '-c:v', 'libx264', '-crf', '12', $src576),
        @('-i', $src1080, '-vf', 'scale=720:576:flags=lanczos,setsar=16/15', '-c:v', 'libx264', '-crf', '12', "$shArt\tmp576.mkv"),
        @('-i', "$shArt\tmp576.mkv", '-c', 'copy', '-aspect', '16:9', $src576k))
    foreach ($a in $ffRuns) {
        & $shFf -hide_banner -loglevel error -y @a
        if ($LASTEXITCODE -ne 0) { throw "-VidShape source: ffmpeg failed making $($a[-1])" }
    }
    Remove-Item -LiteralPath "$shArt\tmp576.mkv" -Force
    foreach ($s in @(@($src1080, '1920x1080 \[SAR 1:1 DAR 16:9\]'), @($src576, '720x576 \[SAR 64:45 DAR 16:9\],'),
                     @($src576k, '720x576 \[SAR 16:15 DAR 4:3\], SAR 64:45 DAR 16:9'))) {
        $banner = (& $shFf -hide_banner -i $s[0] 2>&1 | ForEach-Object { "$_" }) -join "`n"
        if ($banner -notmatch $s[1]) { throw "-VidShape source: $(Split-Path -Leaf $s[0]) stream line lacks '$($s[1])'" }
        "VIDSHP source $(Split-Path -Leaf $s[0]): $($s[1] -replace '\\', '')"
    }
    # One cached videnc.exe encode: tests\out\vidshape\<clip>_<key>_<era>.vid (+ .json, .log),
    # keyed by the source's bytes, the options and the exe. Returns the cache path.
    function Get-ShEncode([string]$Clip, [string]$Src, [string[]]$Opts) {
        $sh = (Get-FileHash -LiteralPath $Src -Algorithm SHA256).Hash
        $key = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes(
            "$sh|$($Opts -join ' ')|$shExeKey"))).Replace('-', '').Substring(0, 8).ToLower()
        $cache = Join-Path $shDir "${Clip}_${key}_$vidLegSettlementTag.vid"
        if (-not ((Test-Path -LiteralPath $cache) -and (Test-Path -LiteralPath "$cache.json") -and (Test-Path -LiteralPath "$cache.log"))) {
            Write-Host "encoding $Clip ($($Opts -join ' ')) -> tests\out\vidshape\$(Split-Path -Leaf $cache)"
            $o = @(& $shExe $Src "$cache.tmp" @Opts --report "$cache.json" --ffmpeg $shFf 2>&1 | ForEach-Object { "$_" })
            if ($LASTEXITCODE -ne 0) {
                Remove-Item -LiteralPath "$cache.tmp", "$cache.json" -Force -ErrorAction SilentlyContinue
                throw "-VidShape ${Clip}: videnc.exe failed (exit $LASTEXITCODE): $(($o | Select-Object -Last 3) -join ' | ')"
            }
            [IO.File]::WriteAllLines("$cache.log", [string[]]$o)
            Move-Item -LiteralPath "$cache.tmp" -Destination $cache -Force
        }
        return $cache
    }
    $shSintel = "$root\tools\demo-files\Sintel_1080_10s_30MB.mp4"
    $shTc = "$root\tools\demo-files\test-clips"
    # Release clips (expect = the disc check: full = 4:3 crop of the 16:9 source, wide = nothing cut).
    $shClips = [ordered]@{
        '071' = @{ name = 'disc full';             src = $src1080;  opts = @('--shape', 'full');            expect = 'full' }
        '072' = @{ name = 'disc 16:9';             src = $src1080;  opts = @('--shape', '16:9');            expect = 'wide' }
        '073' = @{ name = 'disc 720x576 64:45 mp4'; src = $src576;  opts = @('--shape', '16:9');            expect = 'wide' }
        '074' = @{ name = 'disc 720x576 64:45 mkv'; src = $src576k; opts = @('--shape', '16:9');            expect = 'wide' }
        '075' = @{ name = 'Sintel full';           src = $shSintel; opts = @('--shape', 'full') }
        '076' = @{ name = 'Sintel classic';        src = $shSintel; opts = @('--shape', 'classic', '--direct') }
        # a clip's bare --width 256 as the kit build runs it (video.ps1 adds --direct and says so)
        '077' = @{ name = 'disc width 256';        src = $src1080;  opts = @('--width', '256', '--direct'); expect = 'wide' }
    }
    $shOut = [ordered]@{}
    foreach ($clip in $shClips.Keys) {
        $e = $shClips[$clip]
        if (-not (Test-Path -LiteralPath $e.src)) { throw "-VidShape ${clip}: source $($e.src) missing" }
        $f = Get-ShEncode $clip $e.src $e.opts
        $ca = if ($e.expect) { @('clip', $f, '--expect', $e.expect, '--preview', "$shDir\preview\$clip.png") } else { @('info', $f) }
        $chk = @(& python "$PSScriptRoot\shape_fixture_check.py" @ca 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidShape ${clip} ($($e.name)): $($chk -join ' | ')" }
        $rep = Get-Content -LiteralPath "$f.json" -Raw | ConvertFrom-Json
        $msgs = @(Get-Content -LiteralPath "$f.log" | Where-Object { $_ -match '^\s*(note:|warning:|source |plays at|compressed:|uncompressed|encoding )' } | ForEach-Object { $_.Trim() })
        $shOut[$clip] = @{ file = $f; name = $e.name; src = $e.src; opts = $e.opts; rep = $rep; msgs = $msgs }
        "VIDSHP $clip $($e.name): $(Split-Path -Leaf $e.src) $($e.opts -join ' ') -> route $($rep.route), $($rep.shape -join 'x'), fps $($rep.fps), avg $($rep.sparse_avg_fps), on time $($rep.sparse_on_time), left out $($rep.sparse_left_out), $((Get-Item -LiteralPath $f).Length) bytes"
        "VIDSHP $clip check: $($chk[-1])"
        foreach ($m in $msgs) { "VIDSHP $clip encoder: $m" }
    }
    # STARTER clips as committed (re-encoded with the 16:15 crop in the kit itself).
    foreach ($n in '001', '002') {
        $f = "$root\authoring-kit\STARTER\VIDEO\$n.vid"
        $chk = @(& python "$PSScriptRoot\shape_fixture_check.py" info $f 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidShape starter ${n}: $($chk -join ' | ')" }
        $shOut[$n] = @{ file = $f; name = "STARTER $n" }
        "VIDSHP $n STARTER (authoring-kit\STARTER\VIDEO\$n.vid, args $((Get-Content -LiteralPath "$f.args" -Raw).Trim())): $($chk[-1])"
    }
    # DEBUG play-log clips: the -VidSparse definitions of 065 (one-frame scenes between
    # scenes, left out), 045 (heaviest compressed) and 046 (quiet), encoded by the exe.
    $shDbg = [ordered]@{
        '081' = @{ name = 'one-frame scenes plane strobe (065)'; src = "$shTc\fringe plane strobe.mp4"
                   opts = @('--direct', '--shape', 'full', '--start', '00:00:00', '--duration', '9.6')
                   chk = @('--all-full', '--sound', 'auto', '--shape', '320x256') }
        '082' = @{ name = 'heavy car chase (045)'; src = "$shTc\fringe car chase.mp4"
                   opts = @('--compressed', '--shape', 'full', '--fps', '25', '--start', '00:00:00', '--duration', '10', '--direct-sound', 'stereo')
                   chk = @('--sound', 'stereo', '--shape', '320x256', '--expect', 'leftout', '--threshold', 'below', '--rate-side', 'below') }
        '083' = @{ name = 'quiet church (046)'; src = "$shTc\church.mp4"
                   opts = @('--compressed', '--shape', 'full', '--fps', '25', '--start', '00:00:00', '--duration', '10', '--direct-sound', 'stereo')
                   chk = @('--sound', 'stereo', '--shape', '320x256', '--expect', 'noleftout') }
    }
    $shFields = @('clip', 'name', 'route', 'sound', 'fps', 'frames', 'sections', 'pictures', 'avg_fps', 'on_time', 'left_out',
                  'forced_full', 'late', 'worst_late', 'direct', 'copper', 'next_window', 'screen_waits', 'palette_waits',
                  'uncompressed_fps', 'default', 'bytes', 'dbg_late', 'dbg_direct', 'dbg_copper', 'dbg_next_window',
                  'dbg_screen_waits', 'dbg_palette_waits')
    $shPred = [ordered]@{}
    foreach ($clip in $shDbg.Keys) {
        $e = $shDbg[$clip]
        if (-not (Test-Path -LiteralPath $e.src)) { throw "-VidShape ${clip}: source $($e.src) missing" }
        $f = Get-ShEncode $clip $e.src $e.opts
        $chk = @(& python "$PSScriptRoot\sparse_fixture_check.py" $f "$f.json" --num $clip --name $e.name @($e.chk) 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidShape ${clip} ($($e.name)): $($chk -join ' | ')" }
        $pl = @($chk | Where-Object { $_ -like "PREDICT`t*" })
        if ($pl.Count -ne 1 -or $pl[0].Split("`t").Count -ne $shFields.Count + 1) { throw "-VidShape ${clip}: no PREDICT line: $($chk -join ' | ')" }
        $rep = Get-Content -LiteralPath "$f.json" -Raw | ConvertFrom-Json
        $msgs = @(Get-Content -LiteralPath "$f.log" | Where-Object { $_ -match '^\s*(note:|warning:|source |plays at|compressed:|uncompressed)' } | ForEach-Object { $_.Trim() })
        $shOut[$clip] = @{ file = $f; name = $e.name; src = $e.src; opts = $e.opts; rep = $rep; msgs = $msgs }
        $shPred[$clip] = @{ line = $pl[0].Substring(8); left = @($rep.sparse_left_out_frames); cuts = @($rep.scene_cuts); fps = $rep.fps }
        "VIDSHP $clip $($e.name): $($pl[0].Substring(8) -replace "`t", ' ')"
        foreach ($m in $msgs) { "VIDSHP $clip encoder: $m" }
    }
    # 081 must leave out pictures of one-frame scenes inside the clip (cuts on consecutive frames).
    $mid = @($shPred['081'].left | Where-Object { $_ -gt 0 -and $shPred['081'].cuts -contains $_ -and $shPred['081'].cuts -contains ($_ + 1) })
    if ($mid.Count -lt 1) { throw "-VidShape 081: no one-frame scene left out between two scenes (left out: $($shPred['081'].left -join ' '))" }
    "VIDSHP 081 left out (frame: seconds): $(($shPred['081'].left | ForEach-Object { '{0}: {1:0.00}' -f $_, ($_ / $shPred['081'].fps) }) -join ', ')"
    # Ruler pictures through the kit's picture stage (gfx2next -bitmap -pal-embed).
    Push-Location $shArt
    try {
        $o = @(& pwsh -NoProfile -File "$root\authoring-kit\lib\assets.ps1" -Stage Pictures -Gfx "$root\tools\gfx2next\gfx2next.exe" -Src $shArt -Data "$shArt\DATA" 2>&1 | ForEach-Object { "$_" })
        if ($LASTEXITCODE -ne 0) { throw "-VidShape pictures: assets.ps1 failed: $(($o | Select-Object -Last 3) -join ' | ')" }
    }
    finally { Pop-Location }
    $chk = @(& python "$PSScriptRoot\shape_fixture_check.py" pictures "$shArt\IMAGES" "$shArt\DATA" 2>&1 | ForEach-Object { "$_" })
    if ($LASTEXITCODE -ne 0) { throw "-VidShape pictures: $($chk -join ' | ')" }
    foreach ($l in $chk) { "VIDSHP picture $l" }
    # PREDICT.TXT for the DEBUG play-log clips.
    $L = New-Object System.Collections.Generic.List[string]
    $L.Add("# -VidShape predictions, sd\VIDSHP (encoder era $vidLegSettlementTag, authoring-kit\tools\vidtools\videnc.exe $shExeKey); fields as -VidSparse PREDICT.TXT")
    $L.Add('# late, direct, copper, next_window, screen_waits, palette_waits = the shipped (Release) build; dbg_* = the same for the DEBUG build - the DEBUG leg is compared against dbg_*')
    $L.Add($shFields -join "`t")
    foreach ($k in $shPred.Keys) { $L.Add($shPred[$k].line) }
    $L.Add("# notes: 081 left out (frame: seconds): $(($shPred['081'].left | ForEach-Object { '{0}: {1:0.00}' -f $_, ($_ / $shPred['081'].fps) }) -join ', ')")
    $L.Add("# notes: 081 scene cuts (frames): $($shPred['081'].cuts -join ' ')")
    $shPredict = Join-Path $shDir 'PREDICT.TXT'
    [IO.File]::WriteAllLines($shPredict, $L)
    foreach ($clip in $shOut.Keys) { Copy-Item -LiteralPath $shOut[$clip].file -Destination "$leg\$clip.VID" -Force }
    foreach ($n in (Get-ChildItem -LiteralPath "$shArt\DATA" -File)) { Copy-Item -LiteralPath $n.FullName -Destination "$leg\$($n.Name)" -Force }
    Copy-Item -LiteralPath $shPredict -Destination "$leg\PREDICT.TXT" -Force
    "wrote tests\out\vidshape\PREDICT.TXT"
    "staged $($shOut.Count) clip(s), $(@(Get-ChildItem -LiteralPath "$shArt\DATA" -File).Count) picture(s) + PREDICT.TXT -> sd\$legName\ (disc 071-074, 077, Sintel 075-076, STARTER 001-002, DEBUG 081-083, rulers 101-103, 111-113)"
}

if ($NxBench) {
    # Decode-kernel bench payloads - see the -NxBench header comment
    # above. CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial bench fixture set)"
    }
    # NXB8's segment source is a dedicated classic encode built with
    # --no-merge (SP15): the gap-merge would collapse the dense small-op
    # stream that the dispatch bench row measures, so NXB8 must be cut from
    # a NON-merged encode to keep its worst-case op density (nxv2enc
    # bench-fixtures merge-bypass note). This is a SEPARATE cache from the
    # -Vid 002 production (merged) cache.
    $nxbCache = Join-Path $root 'tests\out\002_classic_nomerge_cache.vid'
    if (-not (Test-Path -LiteralPath $nxbCache)) {
        $nxbSrc = Join-Path $root 'tools\demo-files\1440x1080-25p.mp4'
        if (-not (Test-Path -LiteralPath $nxbSrc)) {
            throw "-NxBench: $nxbSrc missing and no cached classic encode exists - cannot build NXB8"
        }
        "encoding tests\out\002_classic_nomerge_cache.vid (shape classic, --no-merge) via videnc_delta.py - slow, cached after this run..."
        & python "$PSScriptRoot\videnc_delta.py" $nxbSrc $nxbCache --shape classic --fps 25 --no-merge --ffmpeg "$root\tools\ffmpeg\bin\ffmpeg.exe"
        if ($LASTEXITCODE -ne 0) { throw "videnc_delta.py failed (exit $LASTEXITCODE) - bench fixtures not staged" }
    }
    $nxbDir = Join-Path $root 'tests\out\nxbench'
    & python "$root\authoring-kit\lib\nxv2enc.py" --bench-fixtures $nxbDir --segment $nxbCache
    if ($LASTEXITCODE -ne 0) { throw "nxv2enc.py --bench-fixtures failed (exit $LASTEXITCODE)" }
    # No NXB*.BIN stale-clean: sd\NXBENCH\ was emptied at the top of the
    # staging section.
    $nxbStaged = 0
    Get-ChildItem "$nxbDir\NXB*.BIN" | ForEach-Object {
        Copy-Item $_.FullName "$leg\$($_.Name)" -Force
        $nxbStaged++
    }
    "staged $nxbStaged bench payload(s) -> sd\$legName\NXB0.BIN..NXB9.BIN (manifest: tests\out\nxbench\nxbench-manifest.txt)"
}

if ($Nxv2Test) {
    # SP15 T1 encoder/decoder selftest - plain python, no pytest dep.
    # Independent of sd\/the DAAD toolchain; slow (steps 4-7 run real
    # ffmpeg encodes against tools\demo-files\ - see tests\
    # nxv2_selftest.py's own header comment).
    & python "$root\tests\nxv2_selftest.py"
    if ($LASTEXITCODE -ne 0) { throw "nxv2_selftest.py failed (exit $LASTEXITCODE)" }
}

if ($Aud) {
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause partial audio sets)"
    }
    # No per-kind stale-audio cleanup: the leg folder was emptied at the
    # top of the staging section, so a song the current asset set no
    # longer provides cannot leak in from an earlier run.
    $audSrc = "$root\tools\audio_assets"
    $audFiles = @()
    if (Test-Path $audSrc) {
        $audFiles = @(Get-ChildItem "$audSrc\*.AKY", "$audSrc\GAME.SFB", "$audSrc\*.WAV", "$audSrc\*.AYS" -ErrorAction SilentlyContinue)
    }
    if ($audFiles.Count -gt 0) {
        $audFiles | ForEach-Object { Copy-Item $_.FullName "$leg\$($_.Name)" -Force }
        "staged $($audFiles.Count) audio asset(s) from tools\audio_assets -> sd\$legName\ ($(($audFiles | ForEach-Object Name) -join ', '))"
    }
    else {
        # tools\audio_assets is the audio export's output directory and does
        # not exist on every machine. Rather than stage nothing, fall back to
        # the equivalent material already in this repo, under the names the
        # template fixture's SFX verbs ask for, so the hardware audio sheets
        # need no files copied in by hand.
        "no tools\audio_assets on this machine - staging the equivalent set from this repo"
        # 001.WAV is generated, never committed: 48 KB of sine that is a
        # byte-exact function of four constants, as the SfxDi leg does it.
        $audTone = Join-Path $root 'tests\out\tone440_16k.wav'
        if (-not (Test-Path $audTone)) {
            & python (Join-Path $PSScriptRoot 'audio\mktone.py') (Join-Path $root 'tests\out')
            if ($LASTEXITCODE -ne 0) { throw "mktone.py failed" }
        }
        $audFallback = [ordered]@{
            '001.AKY'  = @((Join-Path $root 'tests\audio\L9.AKY'), 'MUSIC = SFX 1 7 needs it; 9 channels, so every PSG silence runs')
            'GAME.SFB' = @((Join-Path $root 'authoring-kit\RELEASE\STARTER\DATA\GAME.SFB'), 'AYFX = SFX 2 1 needs it; regenerate with the kit audio script')
            '001.WAV'  = @($audTone, 'SAMP = SFX 1 1 and SAMPL = SFX 1 2 need it; regenerate with the mktone script')
            '002.AYS'  = @((Join-Path $root 'tests\out\intro\out-011b-stream\MUSIC.AYS'), 'TUNE2 = SFX 2 7 needs it, the only route into the AYS stop; regenerate with the kit aysconv script')
        }
        foreach ($dest in $audFallback.Keys) {
            $asrc = $audFallback[$dest][0]
            if (Test-Path $asrc) {
                Copy-Item $asrc (Join-Path $leg $dest) -Force
                $note = ''
                if ($dest -eq '001.WAV') {
                    # The rate is taken verbatim from the fmt chunk and nothing
                    # resamples, so read it back rather than trust the name.
                    $wb = [System.IO.File]::ReadAllBytes($asrc)
                    $note = " $([System.BitConverter]::ToUInt32($wb, 24)) Hz"
                }
                "  staged $(Split-Path $asrc -Leaf) -> sd\$legName\$dest ($((Get-Item $asrc).Length) bytes$note)"
            }
            else {
                "  WARNING: no $dest - $asrc is missing. $($audFallback[$dest][1])"
            }
        }
    }
}

$audLadActive = $false
if ($AudLad) {
    # SP16 Task 7 owner leg fixture. Two jobs, both owned entirely by
    # this switch: make tests\audlad.dsf the active DDB, and stage the
    # five ladder songs tests\audio\mkladder.py generates.
    #
    # GAME.AKY is a COPY OF 001.AKY, not a sixth song. That identity
    # is the whole design of the #T7B STOPM leg: boot autoplay and the
    # LAD1 verb then play the same bytes, so a pitch difference between
    # them cannot be a difference in the material. Do not "tidy" this
    # into a distinct GAME.AKY.
    #
    # CSpect-lock (see header): a partial stage here leaves a partial
    # ladder whose missing rungs read as silent no-ops.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial ladder)"
    }
    Copy-Item "$root\tests\out\audlad.ddb" "$leg\GAME.DDB" -Force
    # sd\AUDLAD\ holds this ladder and nothing else - -Aud's own song set
    # under the same names, or a sample/stream the ladder never mentions,
    # is in a different folder entirely. The old cross-kind stale-clean
    # was the shared root's problem, not this switch's.
    $ladSrc = "$root\tests\audio"
    $ladMap = [ordered]@{ 'L1.AKY' = '001.AKY'; 'L3.AKY' = '002.AKY'; 'L6.AKY' = '003.AKY';
                          'L9.AKY' = '004.AKY'; 'L9Q.AKY' = '005.AKY' }
    $ladStaged = 0
    foreach ($src in $ladMap.Keys) {
        $p = Join-Path $ladSrc $src
        if (Test-Path $p) {
            Copy-Item $p "$leg\$($ladMap[$src])" -Force
            $ladStaged++
        }
        else {
            "WARNING: $p absent - rung $($ladMap[$src]) will be a silent no-op (run python tests\audio\mkladder.py)"
        }
    }
    # Rung R - the REAL material. The kit's own 9-channel tune, which is
    # what both parked SP14b sightings were actually heard on: the kit
    # builds RELEASE\GAME.AKY and RELEASE\001.AKY from the same source
    # (AUDIO\1.aks == AUDIO\STARTER.aks, lib\build.ps1), so they are
    # byte-identical, and boot autoplay + MUSIC 1 played the same bytes
    # at the 2026-07-23 STOPM sighting.
    #
    # Converted here from the TRACKED source rather than copied from the
    # kit's RELEASE\STARTER\DATA\ (which is gitignored build output and may be absent
    # or stale): SongToAky with the kit's own flags reproduces
    # RELEASE\STARTER\DATA\GAME.AKY byte for byte (verified, sha256 89ac228e8a7e3147,
    # 7487 bytes). authoring-kit\ is READ-ONLY here - the conversion
    # writes to tests\out\, never back into the kit.
    $realSrc = "$root\authoring-kit\STARTER\AUDIO\1.aks"
    $realOut = "$root\tests\out\real9.aky"
    $s2a = "$root\tools\ArkosTracker3\tools\SongToAky.exe"
    $realOk = $false
    if ((Test-Path $realSrc) -and (Test-Path $s2a)) {
        & $s2a -bin --encodingAddress 0xD800 $realSrc $realOut | Out-Null
        if ($LASTEXITCODE -eq 0 -and (Test-Path $realOut)) { $realOk = $true }
        else { "WARNING: SongToAky failed on $realSrc - rung R unavailable" }
    }
    if (-not $realOk -and (Test-Path "$root\authoring-kit\RELEASE\STARTER\DATA\GAME.AKY")) {
        # Fallback: the kit's own build output, if a build has been run.
        Copy-Item "$root\authoring-kit\RELEASE\STARTER\DATA\GAME.AKY" $realOut -Force
        $realOk = $true
        "rung R: SongToAky unavailable - used authoring-kit\RELEASE\STARTER\DATA\GAME.AKY instead"
    }
    if ($realOk) {
        Copy-Item $realOut "$leg\006.AKY" -Force
        $ladStaged++
    }
    else {
        "WARNING: no rung R material (need authoring-kit\STARTER\AUDIO\1.aks + SongToAky, or a kit build) - LADR and the #T7B STOPM leg will be silent no-ops"
    }
    # GAME.AKY is a copy of 006.AKY, NOT of a synthetic rung: boot
    # autoplay and LADR must play the same bytes, on the real material,
    # because that is the configuration the STOPM symptom was heard in.
    if (Test-Path "$leg\006.AKY") {
        Copy-Item "$leg\006.AKY" "$leg\GAME.AKY" -Force
        "staged $ladStaged ladder song(s) -> sd\$legName\001..006.AKY, GAME.AKY = 006.AKY (real material, STOPM control)"
    }
    else {
        "WARNING: no sd\$legName\006.AKY - boot autoplay and the #T7B STOPM leg have nothing to play"
    }
    foreach ($f in @('001.AKY', '002.AKY', '003.AKY', '004.AKY', '005.AKY', '006.AKY', 'GAME.AKY')) {
        $p = "$leg\$f"
        if (Test-Path $p) { "  sd\$legName\$f $((Get-Item $p).Length) bytes (song slot 10208)" }
    }
    $audLadActive = $true
}

$sfxDiActive = $false
if ($SfxDi) {
    # Sampled-SFX DMA pre-emption leg (rev 2). Three jobs, all owned
    # entirely by this switch: make tests\sfxdi.dsf the active DDB,
    # stage the two steady tones tests\audio\mktone.py generates, and
    # stage the Layer 2 corruption-detector card tests\art\mkl2card.py
    # generates as 001.NXI.
    #
    # THE CARD IS NOT OPTIONAL AND MUST BE .NXI. The detector card is
    # built for the row-major 256-wide surface (one blitter transfer of
    # row bytes per row); 320-wide art is written column-major, one
    # byte per column. gfxExtTab is what decides which: NX2 rows are
    # mode 1 / width 320, NXI rows mode 0 / width 256, and the NX2
    # variants probe FIRST. A leftover 001.NX2 from an earlier
    # -Rab/-GMode stage winning the chain, drawing in the other mode
    # and leaving the fixture exercising nothing IS WHAT HAPPENED
    # (2026-08-03, the vacuous run that motivated the leg folders).
    # sd\SFXDI\ is emptied at the top of the staging section and holds
    # this fixture's four files and nothing else, so no other art of
    # number 001 exists for the probe chain to find.
    #
    # NO SONG IS STAGED, DELIBERATELY. The AKY player masks the CTC feed
    # ~5500 T every frame while a song plays - a CONTINUOUS ~0.67% rate
    # error at 16 kHz that would sit under the reference phases as well
    # as the burst and blunt the very comparison this leg exists to
    # make. Do not "helpfully" add a GAME.AKY here.
    #
    # CSpect-lock (see header): a partial stage here leaves a missing
    # WAV reading as a silent no-op rather than an error.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial ear fixture)"
    }
    Copy-Item "$root\tests\out\sfxdi.ddb" "$leg\GAME.DDB" -Force
    # No cross-kind audio stale-clean: -Aud/-AudLad material under the
    # right name (001.WAV especially) and a stray autoplaying .AKY are
    # both in other folders now. Nothing this fixture does not stage is
    # in sd\SFXDI\.
    # Generated, not committed: 96 KB of pure sine that is a byte-exact
    # function of four constants. Same rule badwav/truncwav follow above.
    & python "$PSScriptRoot\audio\mktone.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\audio\mktone.py failed" }
    $toneMap = [ordered]@{ 'tone440_16k.wav' = '001.WAV'; 'tone440_20k.wav' = '002.WAV' }
    foreach ($src in $toneMap.Keys) {
        $p = "$root\tests\out\$src"
        if (-not (Test-Path $p)) { throw "mktone.py produced no $src" }
        # aud_load_wav takes the rate verbatim from the fmt chunk and
        # nothing in the pipeline resamples, so the staged header rate IS
        # the played rate - re-read it here rather than trusting the name.
        $wb = [System.IO.File]::ReadAllBytes($p)
        $wrate = [System.BitConverter]::ToUInt32($wb, 24)
        $wbits = [System.BitConverter]::ToUInt16($wb, 34)
        $wch = [System.BitConverter]::ToUInt16($wb, 22)
        if ($wch -ne 1 -or $wbits -ne 8) { throw "$src is not mono 8-bit (ch=$wch bits=$wbits) - aud_load_wav would reject it" }
        Copy-Item $p "$leg\$($toneMap[$src])" -Force
        "staged tests\out\$src -> sd\$legName\$($toneMap[$src])  $($wb.Length) bytes, $wrate Hz mono 8-bit"
    }
    # The Layer 2 card. Generated, not committed - a byte-exact function
    # of the constants in tests\art\mkl2card.py, same rule the tones and
    # the badwav/truncwav variants follow.
    & python "$PSScriptRoot\art\mkl2card.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkl2card.py failed" }
    $cardSrc = "$root\tests\out\l2card.nxi"
    if (-not (Test-Path $cardSrc)) { throw "mkl2card.py produced no l2card.nxi" }
    # gfx_derive_height reads the row count out of the FILE LENGTH -
    # (bytes - 512) / 256 - and rejects a partial trailing row or more
    # than 192 rows in 256-wide mode, so the size is the one thing that
    # has to be right for the card to load at all.
    $cardBytes = (Get-Item $cardSrc).Length
    if ((($cardBytes - 512) % 256) -ne 0) { throw "l2card.nxi is $cardBytes bytes - not 512 + a whole number of 256-byte rows" }
    $cardRows = ($cardBytes - 512) / 256
    if ($cardRows -lt 1 -or $cardRows -gt 192) { throw "l2card.nxi derives $cardRows rows - gfx_derive_height rejects anything outside 1..192 in 256-wide mode" }
    # No pixel may be index 255 (L2_TRANSP_INDEX, src\nextdaad.inc):
    # l2_palette_load's closing l2_pal9_stamp reserves it as the sole
    # transparent entry, so a card that used it would show holes on a
    # PERFECT copy and the red backdrop under it would read as damage.
    # mkl2card.py asserts the same thing from the generator side (it uses
    # indices 0..15); this is the independent half, from the staging side.
    $cardData = [System.IO.File]::ReadAllBytes($cardSrc)
    $bad255 = 0
    for ($i = 512; $i -lt $cardData.Length; $i++) { if ($cardData[$i] -eq 255) { $bad255++ } }
    if ($bad255 -ne 0) { throw "l2card.nxi uses palette index 255 in $bad255 pixel(s) - that index is reserved transparent, the card would show false holes" }
    Copy-Item $cardSrc "$leg\001.NXI" -Force
    "staged tests\out\l2card.nxi -> sd\$legName\001.NXI  $cardBytes bytes, 256x$cardRows, no pixel uses index 255"
    $sfxDiActive = $true
}

$sfxLongActive = $false
if ($SfxLong) {
    # SD-streamed sampled-effect wire fixture (SP18 item 7 Task 7).
    # Owned entirely by this switch: make tests\sfxlong.dsf the active
    # DDB, and generate + stage the three stimulus WAVs, the PIC verb's
    # picture and (opportunistically) the VID verb's clip - the last
    # three assets added by Task 14b.
    #
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\sfxlong.ddb" "$leg\GAME.DDB" -Force

    # Effect 1: 001.WAV, THE STREAMER. 200000 bytes of payload is
    # comfortably over SFX_WIN_BYTES (24576, src\nextdaad.inc) so
    # sfx_stream_open takes the STREAMING arm. 330 Hz over 200000 bytes
    # at 16000 Hz is 4125.0 whole cycles - New-SfxLongWav throws if that
    # is not exact, so a size/rate typo here is caught immediately
    # rather than shipping a clicking loop seam.
    $streamWav = New-SfxLongWav -Rate 16000 -ToneHz 330.0 -PayloadBytes 200000
    $streamPath = "$root\tests\out\sfxlong_stream.wav"
    [System.IO.File]::WriteAllBytes($streamPath, $streamWav)

    # Effect 2: 002.WAV, THE COMPLETE FILE. 16000 bytes of payload is
    # comfortably under SFX_WIN_BYTES so sfx_stream_open takes the
    # free-hybrid COMPLETE arm - no streaming, no refiller involvement.
    # 660 Hz (an octave above effect 1's tone, deliberately - the two
    # effects are audibly distinguishable on real hardware) over 16000
    # bytes at 16000 Hz is 660.0 whole cycles.
    $completeWav = New-SfxLongWav -Rate 16000 -ToneHz 660.0 -PayloadBytes 16000
    $completePath = "$root\tests\out\sfxlong_complete.wav"
    [System.IO.File]::WriteAllBytes($completePath, $completeWav)

    # Effect 3: 003.WAV, THE SECOND STREAMER (Task 14b). 100000 bytes of
    # payload is also over SFX_WIN_BYTES, taking the STREAMING arm - a
    # second, DISTINCT >24K number from effect 1, so a fresh full open
    # of this number can be contrasted against a cached rewind of effect
    # 1 without one disturbing the other's channel state. 440 Hz over
    # 100000 bytes at 16000 Hz is 2750.0 whole cycles.
    $stream2Wav = New-SfxLongWav -Rate 16000 -ToneHz 440.0 -PayloadBytes 100000
    $stream2Path = "$root\tests\out\sfxlong_stream2.wav"
    [System.IO.File]::WriteAllBytes($stream2Path, $stream2Wav)

    # aud_load_wav takes the rate/channels/bits verbatim from the fmt
    # chunk and rejects anything but mono 8-bit - re-read the generated
    # header rather than trusting the generator arguments, same rule
    # the -SfxDi tone staging follows.
    $wavMap = [ordered]@{ $streamPath = '001.WAV'; $completePath = '002.WAV'; $stream2Path = '003.WAV' }
    foreach ($src in $wavMap.Keys) {
        $wb = [System.IO.File]::ReadAllBytes($src)
        $wrate = [System.BitConverter]::ToUInt32($wb, 24)
        $wbits = [System.BitConverter]::ToUInt16($wb, 34)
        $wch = [System.BitConverter]::ToUInt16($wb, 22)
        if ($wch -ne 1 -or $wbits -ne 8) { throw "$src is not mono 8-bit (ch=$wch bits=$wbits) - aud_load_wav would reject it" }
        $dest = $wavMap[$src]
        # F_FSTAT reports the WHOLE FILE size (header included), and
        # that is exactly what sfx_stream_open compares against
        # SFX_WIN_BYTES (src\audio\streamfx.asm .lenok) - no header
        # adjustment on either side.
        $winBytes = 24576
        $arm = if ($wb.Length -gt $winBytes) { 'STREAMING' } else { 'COMPLETE' }
        Copy-Item $src "$leg\$dest" -Force
        "staged $src -> sd\$legName\$dest  $($wb.Length) bytes, $wrate Hz mono 8-bit, $arm arm"
    }

    # 001.NXI: the PIC verb's picture (Task 14b). Reuses
    # tests\art\mkl2card.py's generated Layer 2 corruption-detector card
    # byte-for-byte - the same deterministic file -SfxDi stages as its
    # own 001.NXI - rather than inventing a second generator; that
    # script's own header already documents the card as reusable by any
    # fixture that just needs "the ONE picture PICTURE 1 loads and
    # DISPLAY 0 blits". 256-wide (.NXI) and 128 rows, the smaller of the
    # two cards tests\art\ ships (tests\art\mkl2holes.py's card is
    # pinned to a full-screen 192 rows).
    & python "$PSScriptRoot\art\mkl2card.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkl2card.py failed" }
    $picSrc = "$root\tests\out\l2card.nxi"
    if (-not (Test-Path $picSrc)) { throw "mkl2card.py produced no l2card.nxi" }
    # gfx_derive_height reads the row count out of the FILE LENGTH -
    # (bytes - 512) / 256 - and rejects a partial trailing row or more
    # than 192 rows in 256-wide mode, so the size is the one thing that
    # has to be right for the card to load at all.
    $picBytes = (Get-Item $picSrc).Length
    if ((($picBytes - 512) % 256) -ne 0) { throw "l2card.nxi is $picBytes bytes - not 512 + a whole number of 256-byte rows" }
    $picRows = ($picBytes - 512) / 256
    if ($picRows -lt 1 -or $picRows -gt 192) { throw "l2card.nxi derives $picRows rows - gfx_derive_height rejects anything outside 1..192 in 256-wide mode" }
    Copy-Item $picSrc "$leg\001.NXI" -Force
    "staged tests\out\l2card.nxi -> sd\$legName\001.NXI  $picBytes bytes, 256x$picRows (PIC verb picture)"

    # 001.VID: the VID verb's clip (Task 14b). This task does not run
    # the video encoder (tools\ is read-only, and encoding is slow and
    # owner-gated) - it reuses whichever short leg-cache encode a prior
    # -Vid run already left in tests\out\, picking the smallest. Any
    # valid encode works regardless of the shape/number it was
    # originally cached under: the player reads geometry from the
    # file's own NXV v2 header, not from the SD file number that names
    # it (see the -VidLong staging block's own header-verification
    # comment above). Excludes -VidLong's *_long_cache.vid family
    # (multi-MB streaming clips - the wrong order of magnitude for this
    # verb). Sorted by Length then Name so the choice is deterministic
    # (does not depend on filesystem enumeration order) even when two
    # cached files tie on size.
    $vidSrc = Get-ChildItem "$root\tests\out\*_leg_cache.vid" -ErrorAction SilentlyContinue | Sort-Object Length, Name | Select-Object -First 1
    if ($vidSrc) {
        Copy-Item $vidSrc.FullName "$leg\001.VID" -Force
        "staged tests\out\$($vidSrc.Name) -> sd\$legName\001.VID  $($vidSrc.Length) bytes (smallest cached -Vid leg encode; VID verb)"
    }
    else {
        "WARNING: no tests\out\*_leg_cache.vid found - sd\$legName\001.VID NOT staged. Run 'tests\build-tests.ps1 -Vid' once to populate the cache (encodes and caches 001-006.VID), then re-run -SfxLong to pick it up. The VID verb (SFX 1 9) reports a clean miss with nothing staged, rather than failing."
    }

    $sfxLongActive = $true
}

$sfx2Active = $false
if ($Sfx2) {
    # Two-channel sampled-effect API fixture (SP18 item 7 Task 12). Two
    # jobs, both owned entirely by this switch: make tests\sfx2.dsf the
    # active DDB, and generate + stage the three stimulus WAVs.
    #
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\sfx2.ddb" "$leg\GAME.DDB" -Force

    # Effects 1 and 2 are BOTH under SFX_WIN_BYTES (24576,
    # src\nextdaad.inc) on purpose: that is the COMPLETE arm, which is
    # the only sampled path CSpect can run end to end, so the two
    # channels really do play together there. An octave apart so a
    # listener can tell which channel survived a steal. Effect 3 is over
    # the threshold and takes the STREAMING arm - it exists to be a
    # number NEITHER channel caches, which is what forces the allocator
    # past its two cheap cases into the steal/drop decision.
    # New-SfxLongWav throws unless the tone divides the payload into
    # whole cycles, so a size/rate typo here is caught immediately
    # rather than shipping a clicking loop seam.
    $sfx2Specs = @(
        @{ dest = '001.WAV'; hz = 440.0; len = 16000; path = "$root\tests\out\sfx2_e1.wav" },
        @{ dest = '002.WAV'; hz = 880.0; len = 12000; path = "$root\tests\out\sfx2_e2.wav" },
        @{ dest = '003.WAV'; hz = 220.0; len = 40000; path = "$root\tests\out\sfx2_e3.wav" }
    )
    foreach ($spec in $sfx2Specs) {
        $w = New-SfxLongWav -Rate 16000 -ToneHz $spec.hz -PayloadBytes $spec.len
        [System.IO.File]::WriteAllBytes($spec.path, $w)
    }
    # aud_load_wav takes the rate/channels/bits verbatim from the fmt
    # chunk and rejects anything but mono 8-bit - re-read each generated
    # header rather than trusting the generator arguments, the same rule
    # the -SfxDi and -SfxLong tone staging follow.
    foreach ($spec in $sfx2Specs) {
        $wb = [System.IO.File]::ReadAllBytes($spec.path)
        $wrate = [System.BitConverter]::ToUInt32($wb, 24)
        $wbits = [System.BitConverter]::ToUInt16($wb, 34)
        $wch = [System.BitConverter]::ToUInt16($wb, 22)
        if ($wch -ne 1 -or $wbits -ne 8) { throw "$($spec.path) is not mono 8-bit (ch=$wch bits=$wbits) - aud_load_wav would reject it" }
        # F_FSTAT reports the WHOLE FILE size (header included), and that
        # is exactly what sfx_stream_open compares against SFX_WIN_BYTES
        # (src\audio\streamfx.asm .lenok) - no header adjustment on
        # either side.
        $winBytes = 24576
        $arm = if ($wb.Length -gt $winBytes) { 'STREAMING' } else { 'COMPLETE' }
        Copy-Item $spec.path "$leg\$($spec.dest)" -Force
        "staged $($spec.path) -> sd\$legName\$($spec.dest)  $($wb.Length) bytes, $wrate Hz mono 8-bit, $($spec.hz) Hz, $arm arm"
    }
    # The two short effects MUST both take the COMPLETE arm or the leg
    # stops proving concurrent playback under CSpect, and effect 3 MUST
    # take the STREAMING arm or the steal case stops being a steal.
    $e1 = (Get-Item "$leg\001.WAV").Length
    $e2 = (Get-Item "$leg\002.WAV").Length
    $e3 = (Get-Item "$leg\003.WAV").Length
    if ($e1 -gt 24576 -or $e2 -gt 24576) {
        throw "sfx2: 001.WAV ($e1) and 002.WAV ($e2) must both be <= SFX_WIN_BYTES (24576) so both channels play COMPLETE"
    }
    if ($e3 -le 24576) {
        throw "sfx2: 003.WAV ($e3) must exceed SFX_WIN_BYTES (24576) - it is the uncached third effect the steal case needs"
    }
    $sfx2Active = $true
}

$sfxPartActive = $false
if ($SfxPart) {
    # Per-part sample fixture: a channel's cached sample number must load
    # the new part's PART2\NNN.WAV after a switch. Part 1 tones are 220 Hz,
    # part 2's 880 Hz, so a replayed part 1 sample is audible.
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    New-Item -ItemType Directory -Force "$leg\PART2" | Out-Null
    foreach ($p in @(@{ dsf = 'sfxparta.dsf'; name = 'NDSFXPA'; out = 'sfxparta.ddb'; dest = 'GAME.DDB' },
                     @{ dsf = 'sfxpartb.dsf'; name = 'NDSFXPB'; out = 'sfxpartb.ddb'; dest = 'GAME2.DDB' })) {
        $w = Join-Path $root "tests\out\$($p.name.ToLowerInvariant())-work"
        Remove-Item $w -Recurse -Force -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Force $w | Out-Null
        Copy-Item "$PSScriptRoot\$($p.dsf)" "$w\$($p.name).DSF" -Force
        Push-Location $w
        try {
            & $ndrc @drcTarget EN "$($p.name).DSF" "$($p.name).DDB" -v3 -auto-tokens
            if ($LASTEXITCODE -ne 0) { throw "ndrc failed ($($p.dsf))" }
            Copy-Item "$($p.name).DDB" "$root\tests\out\$($p.out)" -Force
            Copy-Item "$($p.name).DDB" "$leg\$($p.dest)" -Force
        }
        finally { Pop-Location }
    }
    # Compiled condacts as authored (SFX 18, EXTERN 61; three bytes each).
    $paBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\sfxparta.ddb")
    $pbBytes = [System.IO.File]::ReadAllBytes("$root\tests\out\sfxpartb.ddb")
    foreach ($c in @(@{ d = $paBytes; f = 'sfxparta'; n = 'SFX 1 1'; b = [byte[]]@(18, 1, 1) },
                     @{ d = $paBytes; f = 'sfxparta'; n = 'SFX 3 13'; b = [byte[]]@(18, 3, 13) },
                     @{ d = $paBytes; f = 'sfxparta'; n = 'SFX 2 2'; b = [byte[]]@(18, 2, 2) },
                     @{ d = $paBytes; f = 'sfxparta'; n = 'SFX 0 5'; b = [byte[]]@(18, 0, 5) },
                     @{ d = $paBytes; f = 'sfxparta'; n = 'EXTERN 2 4'; b = [byte[]]@(61, 2, 4) },
                     @{ d = $pbBytes; f = 'sfxpartb'; n = 'SFX 1 1'; b = [byte[]]@(18, 1, 1) },
                     @{ d = $pbBytes; f = 'sfxpartb'; n = 'SFX 3 13'; b = [byte[]]@(18, 3, 13) },
                     @{ d = $pbBytes; f = 'sfxpartb'; n = 'SFX 2 2'; b = [byte[]]@(18, 2, 2) },
                     @{ d = $pbBytes; f = 'sfxpartb'; n = 'SFX 0 5'; b = [byte[]]@(18, 0, 5) },
                     @{ d = $pbBytes; f = 'sfxpartb'; n = 'SFX 1 9'; b = [byte[]]@(18, 1, 9) },
                     @{ d = $pbBytes; f = 'sfxpartb'; n = 'EXTERN 1 4'; b = [byte[]]@(61, 1, 4) })) {
        if ($c.d[0] -ne 3) { throw "$($c.f): DDB header version byte is $($c.d[0]), expected 3 (-v3)" }
        if ((Find-ByteRuns $c.d $c.b).Count -ne 1) {
            throw "$($c.f): '$($c.n)' not present exactly once in tests\out\$($c.f).ddb - DRC did not emit the authored condact"
        }
    }
    "sfxparta.ddb / sfxpartb.ddb: v3, SFX 1 1 / 3 13 / 2 2 / 0 5 and EXTERN 2 4 / 1 4, SFX 1 9 each present once"
    # 001 fits SFX_WIN_BYTES (24576, COMPLETE), 003 does not (STREAMING).
    $partSpecs = @(
        @{ dest = '001.WAV'; hz = 220.0; len = 16000; path = "$root\tests\out\sfxpart_r1.wav" },
        @{ dest = '002.WAV'; hz = 440.0; len = 16000; path = "$root\tests\out\sfxpart_r2.wav" },
        @{ dest = '003.WAV'; hz = 220.0; len = 48000; path = "$root\tests\out\sfxpart_r3.wav" },
        @{ dest = 'PART2\001.WAV'; hz = 880.0; len = 16000; path = "$root\tests\out\sfxpart_p1.wav" },
        @{ dest = 'PART2\003.WAV'; hz = 880.0; len = 48000; path = "$root\tests\out\sfxpart_p3.wav" }
    )
    foreach ($spec in $partSpecs) {
        $wb = New-SfxLongWav -Rate 16000 -ToneHz $spec.hz -PayloadBytes $spec.len
        [System.IO.File]::WriteAllBytes($spec.path, $wb)
        if ([System.BitConverter]::ToUInt16($wb, 22) -ne 1 -or [System.BitConverter]::ToUInt16($wb, 34) -ne 8) {
            throw "$($spec.path) is not mono 8-bit - aud_load_wav would reject it"
        }
        $want = if ($spec.len -gt 24576) { 'STREAMING' } else { 'COMPLETE' }
        $arm = if ($wb.Length -gt 24576) { 'STREAMING' } else { 'COMPLETE' }
        if ($arm -ne $want) { throw "sfxpart: $($spec.dest) ($($wb.Length) bytes) takes the $arm arm, expected $want" }
        Copy-Item $spec.path "$leg\$($spec.dest)" -Force
        "staged $($spec.path) -> sd\$legName\$($spec.dest)  $($wb.Length) bytes, 16000 Hz mono 8-bit, $($spec.hz) Hz, $arm arm"
    }
    # The kit's starter clip is in the current video format.
    Copy-Item "$root\authoring-kit\STARTER\VIDEO\001.vid" "$leg\001.VID" -Force
    "staged authoring-kit\STARTER\VIDEO\001.vid -> sd\$legName\001.VID  $((Get-Item "$leg\001.VID").Length) bytes (CLIP verb)"
    $sfxPartActive = $true
}

$sfxStActive = $false
if ($SfxSt) {
    # Stereo sample, volume and pan fixture. Makes tests\sfxst.dsf the
    # active DDB and generates + stages seven stimulus WAVs.
    #
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\sfxst.ddb" "$leg\GAME.DDB" -Force

    # kind m = mono (New-SfxLongWav, whole cycles enforced), s = stereo
    # (New-SfxStereoWav, left/right Hz, 0 = held at $80). Stereo tones
    # are checked for whole cycles over the frame count here: a stereo
    # loop with a fractional cycle would click at the seam.
    $sfxStSpecs = @(
        @{ dest = '001.WAV'; kind = 'm'; rate = 20000; l = 440.0; r = 440.0; len = 24000 },
        @{ dest = '002.WAV'; kind = 's'; rate = 20000; l = 440.0; r = 0.0;   len = 80000 },
        @{ dest = '003.WAV'; kind = 's'; rate = 20000; l = 0.0;   r = 660.0; len = 80000 },
        @{ dest = '004.WAV'; kind = 's'; rate = 20000; l = 440.0; r = 440.0; len = 240000 },
        @{ dest = '005.WAV'; kind = 's'; rate = 15625; l = 440.0; r = 440.0; len = 15625 },
        @{ dest = '006.WAV'; kind = 'm'; rate = 15625; l = 440.0; r = 440.0; len = 15625 },
        @{ dest = '007.WAV'; kind = 's'; rate = 20000; l = 660.0; r = 660.0; len = 240000 }
    )
    foreach ($spec in $sfxStSpecs) {
        if ($spec.kind -eq 'm') {
            $w = New-SfxLongWav -Rate $spec.rate -ToneHz $spec.l -PayloadBytes $spec.len
        }
        else {
            # 005 is the odd-length refusal case: it is not a loop, so
            # the whole-cycle rule applies to the even-length files only.
            if (($spec.len -band 1) -eq 0) {
                $frames = $spec.len / 2
                foreach ($hz in @($spec.l, $spec.r)) {
                    $cyc = $hz * $frames / $spec.rate
                    if ([math]::Abs($cyc - [math]::Round($cyc)) -gt 1e-9) {
                        throw "sfxst: $($spec.dest) $hz Hz over $frames frames at $($spec.rate) Hz is $cyc cycles - not whole, the loop would click"
                    }
                }
            }
            $w = New-SfxStereoWav $spec.rate $spec.l $spec.r $spec.len
        }
        $path = "$root\tests\out\sfxst_$($spec.dest)"
        [System.IO.File]::WriteAllBytes($path, $w)
        # Re-read the header rather than trusting the generator arguments.
        $wb = [System.IO.File]::ReadAllBytes($path)
        $wch = [System.BitConverter]::ToUInt16($wb, 22)
        $wrate = [System.BitConverter]::ToUInt32($wb, 24)
        $wbits = [System.BitConverter]::ToUInt16($wb, 34)
        $wdata = [System.BitConverter]::ToUInt32($wb, 40)
        $wantCh = if ($spec.kind -eq 'm') { 1 } else { 2 }
        if ($wch -ne $wantCh -or $wbits -ne 8 -or $wrate -ne $spec.rate -or $wdata -ne $spec.len) {
            throw "sfxst: $($spec.dest) header is ch=$wch rate=$wrate bits=$wbits data=$wdata, expected ch=$wantCh rate=$($spec.rate) bits=8 data=$($spec.len)"
        }
        Copy-Item $path "$leg\$($spec.dest)" -Force
        "staged sd\$legName\$($spec.dest)  $($wb.Length) bytes, $wrate Hz, $wch ch, 8-bit, L $($spec.l) Hz R $($spec.r) Hz, data $wdata"
    }

    # Location pictures, both 256-wide .NXI (row-major surface) so they
    # sit on tilemap rows 4-19 above the text window (rows 20-29).
    # 001.NXI: mkl2card.py (256x128). 002.NXI: mkl2pos.py's plain 001.NXI
    # (mode 0, 256x96), a visibly different card. mkpalcard.py is not used:
    # it is a 320-wide .NX2 (scatter path) on rows 0-15.
    & python "$PSScriptRoot\art\mkl2card.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkl2card.py failed" }
    $stArt = "$root\tests\out\sfxst-art"
    & python "$PSScriptRoot\art\mkl2pos.py" $stArt
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkl2pos.py failed" }
    $stPics = @(
        @{ src = "$root\tests\out\l2card.nxi"; dest = '001.NXI'; rows = 128 },
        @{ src = "$stArt\001.NXI";            dest = '002.NXI'; rows = 96 }
    )
    foreach ($p in $stPics) {
        if (-not (Test-Path -LiteralPath $p.src)) { throw "sfxst: $($p.src) was not produced" }
        $pb = [System.IO.File]::ReadAllBytes($p.src)
        # gfx_derive_height: (bytes - 512) / 256 rows, 1..192 in 256-wide mode
        if ((($pb.Length - 512) % 256) -ne 0) { throw "sfxst: $($p.dest) is $($pb.Length) bytes - not 512 + whole 256-byte rows" }
        $rows = ($pb.Length - 512) / 256
        if ($rows -ne $p.rows) { throw "sfxst: $($p.dest) derives $rows rows, expected $($p.rows)" }
        # index 255 is the reserved transparent entry: a hole would show the tilemap
        $n255 = 0
        for ($i = 512; $i -lt $pb.Length; $i++) { if ($pb[$i] -eq 255) { $n255++ } }
        if ($n255 -ne 0) { throw "sfxst: $($p.dest) uses palette index 255 in $n255 pixel(s)" }
        Copy-Item -LiteralPath $p.src "$leg\$($p.dest)" -Force
        "staged $($p.src.Substring($root.Length + 1)) -> sd\$legName\$($p.dest)  $($pb.Length) bytes, 256x$rows, no pixel uses index 255"
    }

    # 001.VID for the VID verb: the smallest cached -Vid leg encode, same
    # rule as -SfxLong.
    $vidSrc = Get-ChildItem "$root\tests\out\*_leg_cache.vid" -ErrorAction SilentlyContinue | Sort-Object Length, Name | Select-Object -First 1
    if ($vidSrc) {
        Copy-Item $vidSrc.FullName "$leg\001.VID" -Force
        "staged tests\out\$($vidSrc.Name) -> sd\$legName\001.VID  $($vidSrc.Length) bytes (smallest cached -Vid leg encode; VID verb)"
    }
    else {
        "WARNING: no tests\out\*_leg_cache.vid found - sd\$legName\001.VID NOT staged. Run 'tests\build-tests.ps1 -Vid' once to populate the cache, then re-run -SfxSt. The VID verb (SFX 1 9) reports a clean miss without it."
    }
    # The folder holds exactly these (NEXTDAAD.NEX is copied after this block).
    $stWant = @('GAME.DDB', '001.WAV', '002.WAV', '003.WAV', '004.WAV', '005.WAV', '006.WAV', '007.WAV', '001.NXI', '002.NXI')
    if ($vidSrc) { $stWant += '001.VID' }
    $stHave = @(Get-ChildItem -LiteralPath $leg -File | ForEach-Object { $_.Name.ToUpper() })
    $stDiff = Compare-Object ($stWant | Sort-Object) ($stHave | Sort-Object)
    if ($stDiff) { throw "sfxst: sd\$legName holds [$($stHave -join ' ')], expected [$($stWant -join ' ')]" }
    "sfxst: sd\$legName holds the $($stWant.Count) expected files"
    $sfxStActive = $true
}

$aysRegActive = $false
if ($AysReg) {
    # AYS stream register-loss leg. Stages the fixture DDB, the two
    # generated streams, an AY effects bank and (optionally) a video.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\aysreg.ddb" "$leg\GAME.DDB" -Force
    $aysOut = "$root\tests\out\aysreg"
    & python "$root\tests\audio\mkays.py" $aysOut
    if ($LASTEXITCODE -ne 0) { throw "mkays.py failed" }
    Copy-Item "$aysOut\aysreg_steady.ays" "$leg\001.AYS" -Force
    Copy-Item "$aysOut\aysreg_wrap.ays" "$leg\002.AYS" -Force
    "staged tests\out\aysreg\aysreg_steady.ays -> sd\$legName\001.AYS, aysreg_wrap.ays -> 002.AYS"
    # Effects bank from the TRACKED kit source, converted exactly as
    # authoring-kit\lib\assets.ps1 does; written to tests\out, never into
    # the kit. Without it SFX 1 1 is a no-op and ZAP proves nothing.
    $fxSrc = "$root\authoring-kit\STARTER\AUDIO\STARTER_FX.aks"
    $fxOut = "$root\tests\out\aysreg_fx.sfb"
    $s2e = "$root\tools\ArkosTracker3\tools\SongToSoundEffects.exe"
    & $s2e -bin --encodingAddress 0xD000 $fxSrc $fxOut | Out-Null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $fxOut)) { throw "SongToSoundEffects failed on $fxSrc" }
    if ((Get-Item $fxOut).Length -gt 2048) { throw "$fxOut exceeds the 2048-byte effects bank" }
    Copy-Item $fxOut "$leg\GAME.SFB" -Force
    "staged $fxOut -> sd\$legName\GAME.SFB  $((Get-Item $fxOut).Length) bytes"
    # 001.VID for the MOVIE verb (silicon only), same source rule as
    # -SfxLong: the smallest cached -Vid leg encode.
    $vidSrc = Get-ChildItem "$root\tests\out\*_leg_cache.vid" -ErrorAction SilentlyContinue | Sort-Object Length, Name | Select-Object -First 1
    if ($vidSrc) {
        Copy-Item $vidSrc.FullName "$leg\001.VID" -Force
        "staged tests\out\$($vidSrc.Name) -> sd\$legName\001.VID  $($vidSrc.Length) bytes (MOVIE verb)"
    }
    else {
        "WARNING: no tests\out\*_leg_cache.vid found - sd\$legName\001.VID NOT staged (run 'tests\build-tests.ps1 -Vid' once); MOVIE is a clean miss"
    }
    $aysRegActive = $true
}

$l2holesActive = $false
if ($L2Holes) {
    # Layer 2 TRANSPARENCY / punch-out leg. Two jobs, both owned entirely
    # by this switch: make tests\l2holes.dsf the active DDB, and stage the
    # punch-out card tests\art\mkl2holes.py generates as 001.NXI.
    #
    # THE CARD IS NOT OPTIONAL AND MUST BE .NXI. gfxExtTab routes NXI rows
    # to mode 0 / width 256 and NX2 rows to mode 1 / width 320, and the
    # NX2 variants probe FIRST. A 320-wide surface would cover the control
    # margin this fixture reads its verdict from, so a leftover 001.NX2
    # winning the chain would not merely change the path (the -SfxDi
    # hazard) - it would move the picture out from under the ruler.
    # sd\L2HOLES\ is emptied at the top of the staging section and holds
    # this fixture's three files and nothing else, so no other art of
    # number 001 exists for the probe chain to find.
    #
    # CSpect-lock (see header): a missing 001.NXI here makes PICTURE
    # fail, so the fixture would report on staging rather than Layer 2.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files leave a partial leg folder)"
    }
    Copy-Item "$root\tests\out\l2holes.ddb" "$leg\GAME.DDB" -Force
    # Generated, not committed - a byte-exact function of the constants in
    # tests\art\mkl2holes.py, the same rule the tones and the -SfxDi card
    # follow. That script asserts its own invariants and decodes the file
    # back; the checks here are the independent half, from the staging
    # side, in the terms the interpreter will read it.
    & python "$PSScriptRoot\art\mkl2holes.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkl2holes.py failed" }
    $holeSrc = "$root\tests\out\l2holes.nxi"
    if (-not (Test-Path $holeSrc)) { throw "mkl2holes.py produced no l2holes.nxi" }
    $hole = [System.IO.File]::ReadAllBytes($holeSrc)
    # gfx_derive_height (src\overlay2.asm) takes the row count from the
    # FILE LENGTH alone - (bytes - 512) / 256 - and rejects anything
    # outside 1..192 in 256-wide mode, so the size is the one thing that
    # must be right for the card to load at all. Pinned to 192 here, not
    # merely bounded: this card must be full-screen or the holes near the
    # bottom edge would have no Layer 2 to punch through.
    if ((($hole.Length - 512) % 256) -ne 0) { throw "l2holes.nxi is $($hole.Length) bytes - not 512 + a whole number of 256-byte rows" }
    $holeRows = ($hole.Length - 512) / 256
    if ($holeRows -ne 192) { throw "l2holes.nxi derives $holeRows rows - this card must be the full-screen 192 (gfx_derive_height's mode 0 ceiling)" }
    # Exactly one non-255 palette entry may pack to $E3, and that entry IS
    # the collision-dodge test (l2_palette_load nudges any entry whose
    # byte0 equals L2_TRANSP_COLOUR to $E7): two would make a hole
    # ambiguous, none would make the E3 block a plain magenta rectangle
    # testing nothing.
    $e3 = @()
    for ($i = 0; $i -lt 256; $i++) { if ($hole[2 * $i] -eq 0xE3) { $e3 += $i } }
    if ($e3.Count -ne 1 -or $e3[0] -ne 14) {
        throw "l2holes.nxi: palette entries packing to `$E3 are ($($e3 -join ',')), expected exactly index 14 - the dodge test is not armed"
    }
    if ($hole[510] -eq 0xE3) {
        throw "l2holes.nxi: palette entry 255 packs to `$E3 - it must carry the bright-green stamp-failure signature instead (see the card's header)"
    }
    # Index 255 (L2_TRANSP_INDEX) must be PRESENT. This card is the exact
    # inverse of -SfxDi's l2card.nxi, which must contain none: there, an
    # index-255 pixel would be a false hole; here, no index-255 pixel at
    # all means nothing to see through and the fixture tests nothing.
    $holePixels = 0
    $maxIdx = 0
    for ($i = 512; $i -lt $hole.Length; $i++) {
        $v = $hole[$i]
        if ($v -eq 255) { $holePixels++ }
        elseif ($v -gt $maxIdx) { $maxIdx = $v }
    }
    if ($holePixels -lt 1) { throw "l2holes.nxi has no index-255 pixel - it would punch no holes and test nothing" }
    if ($maxIdx -gt 15) { throw "l2holes.nxi uses palette index $maxIdx, which has no colour" }
    Copy-Item $holeSrc "$leg\001.NXI" -Force
    "staged tests\out\l2holes.nxi -> sd\$legName\001.NXI  $($hole.Length) bytes, 256x$holeRows, $holePixels transparent pixel(s), index 14 = the `$E3 dodge entry, entry 255 = `$$('{0:X2}' -f $hole[510]) (green, must never be seen)"
    $l2holesActive = $true
}

$l2posActive = $false
if ($L2Pos -or $L2PosWide) {
    # Positioned-picture (NX3) leg: tests\l2pos.dsf + mkl2pos.py's art set
    # for one Layer 2 mode. expect_*.bin, l2pos_tags.txt and the walk json
    # stay in the art dir; only GAME.DDB, the pictures and the NEX go in.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files leave a partial leg folder)"
    }
    $l2posMode = if ($L2PosWide) { 1 } else { 0 }
    $l2posArt = Join-Path $root $(if ($l2posMode) { 'tests\out\l2pos-art-wide' } else { 'tests\out\l2pos-art' })
    Copy-Item "$root\tests\out\l2pos.ddb" "$leg\GAME.DDB" -Force
    if ($l2posMode) { & python "$PSScriptRoot\art\mkl2pos.py" $l2posArt --mode 1 }
    else { & python "$PSScriptRoot\art\mkl2pos.py" $l2posArt }
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkl2pos.py failed" }
    $l2posWalk = Get-Content "$l2posArt\l2pos_walk.json" -Raw | ConvertFrom-Json
    if ([int]$l2posWalk.set_mode -ne $l2posMode) { throw "l2pos: walk json is for mode $($l2posWalk.set_mode), expected $l2posMode" }

    # The walk is the authority: every step must compile as MES <its text>
    # followed by its condacts verbatim, contiguous in the DDB, and sit in
    # PRO 1 (step 1) or behind EQ 100 <fstep> in PRO 4.
    $l2pOps = @{ PICTURE = 84; DISPLAY = 28; WINDOW = 78; WINAT = 82; WINSIZE = 107; GFX = 87; PROCESS = 75 }
    $l2pJson = Get-Content "$l2posWork\NDL2POS.json" -Raw | ConvertFrom-Json
    $l2pMsg = @{}
    foreach ($m in $l2pJson.messages) { $l2pMsg[[string]$m.Text] = [int]$m.Value }
    $l2pProc = @{}
    foreach ($p in $l2pJson.processes) { $l2pProc[[int]$p.Value] = @($p.entries) }
    foreach ($st in $l2posWalk.steps) {
        if (-not $l2pMsg.ContainsKey([string]$st.text)) { throw "l2pos: step $($st.id) text '$($st.text)' is not a compiled message" }
        $run = [System.Collections.Generic.List[byte]]::new()
        $run.Add(77); $run.Add([byte]$l2pMsg[[string]$st.text])
        foreach ($c in $st.condacts) {
            $w = $c -split ' '
            if (-not $l2pOps.ContainsKey($w[0])) { throw "l2pos: step $($st.id) condact '$c' has no opcode in this check" }
            $run.Add([byte]$l2pOps[$w[0]])
            foreach ($a in @($w | Select-Object -Skip 1)) { $run.Add([byte][int]$a) }
        }
        if ((Find-ByteRuns $l2posBytes $run.ToArray()).Count -lt 1) {
            throw "l2pos: step $($st.id) (MES '$($st.text)' / $($st.condacts -join ' / ')) is not a contiguous run in tests\out\l2pos.ddb"
        }
        if ($null -eq $st.fstep) {
            $hit = @($l2pProc[1] | Where-Object { $_.condacts[0].Condact -eq 'MES' -and $_.condacts[0].Param1 -eq $l2pMsg[[string]$st.text] })
        }
        else {
            $hit = @($l2pProc[4] | Where-Object {
                    $_.condacts[0].Condact -eq 'EQ' -and $_.condacts[0].Param1 -eq 100 -and $_.condacts[0].Param2 -eq [int]$st.fstep -and
                    $_.condacts[1].Condact -eq 'MES' -and $_.condacts[1].Param1 -eq $l2pMsg[[string]$st.text] })
        }
        if ($hit.Count -ne 1) { throw "l2pos: step $($st.id) has $($hit.Count) matching entries, expected 1 ($(if ($null -eq $st.fstep) { 'PRO 1' } else { "PRO 4, EQ 100 $($st.fstep)" }))" }
        # Entry must end PLUS 100 1 / DONE (the ladder advance); step 1 in PRO 1 ends DONE.
        $eb = [System.Collections.Generic.List[byte]]::new()
        foreach ($c in $hit[0].condacts) {
            $eb.Add([byte]([int]$c.Opcode -bor $(if ($c.Indirection1) { 0x80 } else { 0 })))
            if ($c.NumParams -ge 1) { $eb.Add([byte]$c.Param1) }
            if ($c.NumParams -ge 2) { $eb.Add([byte]$c.Param2) }
        }
        $tail = if ($null -eq $st.fstep) { @(22) } else { @(49, 100, 1, 22) }
        $got = @($eb | Select-Object -Last $tail.Count)
        if (($got -join ',') -ne ($tail -join ',')) { throw "l2pos: step $($st.id) entry ends $($got -join ' '), expected $($tail -join ' ') (PLUS 100 1 / DONE)" }
    }
    "l2pos: $(@($l2posWalk.steps).Count) walk steps match the compiled DDB (text, condacts, ladder position)"

    $zx0 = "$root\tools\z88dk\bin\z88dk-zx0.exe"
    $zx0Tmp = "$root\tests\out\l2pos-zx0.tmp"
    # The walk json names the set: plain pictures, NX3 pictures, and the
    # fallback-stream pictures that stay uncompressed under -GfxZx0.
    $plains = @($l2posWalk.plain)
    $sw = if ($l2posMode) { 320 } else { 256 }
    Get-ChildItem $leg -File | Where-Object { $_.Name -match '^\d{3}\.(NXI|NX2|NX3)(\.ZX0)?$' } | Remove-Item -Force
    foreach ($name in $plains + @($l2posWalk.nx3)) {
        $src = Join-Path $l2posArt $name
        if (-not (Test-Path -LiteralPath $src)) { throw "mkl2pos.py produced no $name" }
        $b = [System.IO.File]::ReadAllBytes($src)
        if ($plains -contains $name) {
            if ($b.Length -le 512 -or (($b.Length - 512) % $sw) -ne 0) { throw "l2pos: $name is $($b.Length) bytes - not 512 + whole $sw-byte rows" }
            $desc = "$sw x $(($b.Length - 512) / $sw) plain"
        }
        else {
            # header: "NX3" 1, mode, floating, x16, y, w16, h (0 = 256), pal first/last, 0 0
            $wantMode = if ($name -eq '007.NX3') { 1 - $l2posMode } else { $l2posMode }
            if ([Text.Encoding]::ASCII.GetString($b, 0, 3) -ne 'NX3') { throw "l2pos: $name magic is not NX3" }
            if ($b[3] -ne 1) { throw "l2pos: $name version is $($b[3]), expected 1" }
            if ($b[4] -ne $wantMode) { throw "l2pos: $name mode byte is $($b[4]), expected $wantMode" }
            if ($b[5] -gt 1) { throw "l2pos: $name flags byte is $($b[5]), expected 0 or 1" }
            if ($b[14] -ne 0 -or $b[15] -ne 0) { throw "l2pos: $name reserved bytes 14-15 are $($b[14]) $($b[15]), expected 0 0" }
            $w = $b[9] + 256 * $b[10]
            $h = if ($b[11] -eq 0) { 256 } else { $b[11] }
            if ($b.Length -ne 16 + 512 + $w * $h) { throw "l2pos: $name is $($b.Length) bytes, header says 16 + 512 + $w x $h = $(16 + 512 + $w * $h)" }
            $desc = "mode $($b[4]) $w x $h at $($b[6] + 256 * $b[7]),$($b[8])$(if ($b[5]) { ' floating' })"
        }
        if ($GfxZx0 -and @($l2posWalk.raw_only) -notcontains $name.Substring(0, 3)) {
            # NX3: the interpreter reads 16 raw header bytes, then one ZX0
            # stream (palette + pixels). Plain files are one whole stream.
            $out = "$leg\$name.ZX0"
            if ($plains -contains $name) {
                & $zx0 -f -q $src $out | Out-Null
                if ($LASTEXITCODE -ne 0) { throw "z88dk-zx0 exited $LASTEXITCODE on $name" }
            }
            else {
                try {
                    [System.IO.File]::WriteAllBytes($zx0Tmp, [byte[]]$b[16..($b.Length - 1)])
                    & $zx0 -f -q $zx0Tmp "$zx0Tmp.zx0" | Out-Null
                    if ($LASTEXITCODE -ne 0) { throw "z88dk-zx0 exited $LASTEXITCODE on $name" }
                    $z = [System.IO.File]::ReadAllBytes("$zx0Tmp.zx0")
                    [System.IO.File]::WriteAllBytes($out, [byte[]]($b[0..15] + $z))
                }
                finally {
                    Remove-Item $zx0Tmp, "$zx0Tmp.zx0" -Force -ErrorAction SilentlyContinue
                }
            }
            "staged $name -> sd\$legName\$name.ZX0  $((Get-Item $out).Length) bytes ($($b.Length) raw, $desc)"
        }
        else {
            Copy-Item $src "$leg\$name" -Force
            "staged $name -> sd\$legName\$name  $($b.Length) bytes, $desc"
        }
    }
    "l2pos: expect_*.bin, l2pos_tags.txt and l2pos_walk.json stay in $l2posArt"
    $l2posActive = $true
}

$tmoverActive = $false
if ($TmOver) {
    # Transparent tilemap paper / layer order leg. Two jobs, both owned
    # entirely by this switch: make tests\tmover.dsf the active DDB, and
    # stage the full-frame card tests\art\mktmover.py generates as
    # 001.NXI.
    #
    # THE CARD IS NOT OPTIONAL AND MUST BE .NXI, for the same reason
    # -L2Holes' is: gfxExtTab routes NXI rows to mode 0 / width 256 and
    # NX2 rows to mode 1 / width 320, and the NX2 variants probe FIRST. A
    # 320-wide surface covers the whole 80x32 grid, including tilemap
    # rows 0..2 and 28..31 - which is exactly where this fixture puts its
    # status line and its prompt, the two things that must stay readable
    # in BOTH layer orders. A leftover 001.NX2 winning the chain would
    # take the readout away, not merely change the blit path.
    #
    # CSpect-lock (see header): a missing 001.NXI here makes PICTURE
    # fail, so the fixture would report on staging rather than layer order.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files leave a partial leg folder)"
    }
    Copy-Item "$root\tests\out\tmover.ddb" "$leg\GAME.DDB" -Force
    # Generated, not committed - a byte-exact function of the constants in
    # tests\art\mktmover.py, the same rule the -L2Holes and -Palette cards
    # follow. That script asserts its own invariants and decodes the file
    # back; the checks here are the independent half, from the staging
    # side, in the terms the interpreter will read it.
    & python "$PSScriptRoot\art\mktmover.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mktmover.py failed" }
    $tmoSrc = "$root\tests\out\tmover.nxi"
    if (-not (Test-Path $tmoSrc)) { throw "mktmover.py produced no tmover.nxi" }
    $tmo = [System.IO.File]::ReadAllBytes($tmoSrc)
    # gfx_derive_height (src\overlay2.asm) takes the row count from the
    # FILE LENGTH alone - (bytes - 512) / 256 - and rejects anything
    # outside 1..192 in 256-wide mode. Pinned to 192 here, not merely
    # bounded: the whole premise is a FULL-FRAME picture with text over
    # it, and a short card would leave rows of tilemap showing that no
    # layer order put there.
    if ((($tmo.Length - 512) % 256) -ne 0) { throw "tmover.nxi is $($tmo.Length) bytes - not 512 + a whole number of 256-byte rows" }
    $tmoRows = ($tmo.Length - 512) / 256
    if ($tmoRows -ne 192) { throw "tmover.nxi derives $tmoRows rows - this card must be the full-screen 192 (gfx_derive_height's mode 0 ceiling)" }
    # NO TRANSPARENT PIXEL. This is the assertion the whole leg rests on
    # and the exact inverse of the -L2Holes card's: a single index-255
    # pixel would let tilemap text show while the PICTURE is on top,
    # which is precisely the reading used to FAIL the layer order. The
    # fixture would then pass its headline check with the feature broken.
    $tmoHoles = 0
    $tmoMax = 0
    for ($i = 512; $i -lt $tmo.Length; $i++) {
        $v = $tmo[$i]
        if ($v -eq 255) { $tmoHoles++ }
        elseif ($v -gt $tmoMax) { $tmoMax = $v }
    }
    if ($tmoHoles -ne 0) { throw "tmover.nxi has $tmoHoles index-255 pixel(s) - this card must be opaque everywhere or text showing through it would be read as a layer-order pass" }
    if ($tmoMax -gt 15) { throw "tmover.nxi uses palette index $tmoMax, which has no colour" }
    # No palette entry may pack to $E3 either. l2_palette_load nudges any
    # such entry to $E7 before programming it, so an entry that collided
    # would render as a colour the file does not describe - and this card
    # is read as a colour key (which quadrant is which) as well as a
    # picture. The dodge itself is -L2Holes' test, not this one's.
    $tmoE3 = @()
    for ($i = 0; $i -lt 256; $i++) { if ($tmo[2 * $i] -eq 0xE3) { $tmoE3 += $i } }
    if ($tmoE3.Count -ne 0) {
        throw "tmover.nxi: palette entries packing to `$E3 are ($($tmoE3 -join ',')) - expected none, or the loader's dodge would change a colour this card is read by"
    }
    Copy-Item $tmoSrc "$leg\001.NXI" -Force
    "staged tests\out\tmover.nxi -> sd\$legName\001.NXI  $($tmo.Length) bytes, 256x$tmoRows, 0 transparent pixels (the card is opaque everywhere, by design)"
    $tmoverActive = $true
}

$tileSlackActive = $false
if ($TileSlack) {
    # --tile-slack A/B leg. Two jobs, both owned entirely by this switch:
    # make tests\tileslack.dsf the active DDB, and stage the four encodes
    # tests\video\tileslack_ab.py produces as 001-004.VID.
    #
    # THE ENCODES ARE NOT MADE HERE. That script owns the experiment -
    # it derives the stream budget on arm A, pins it on arm B, runs the
    # four encodes, and measures the manual's benchmark table off them.
    # Staging copies ITS OUTPUT, so the picture the owner judges is the
    # same bytes the table was measured from, not a second encode that
    # merely used the same arguments. It caches on the encoder hashes and
    # the source hash, so a re-stage after a completed measurement costs
    # file copies rather than four encodes.
    #
    # CSpect-lock (see header): a leg missing one arm of the A/B pair
    # cannot be noticed on the glass.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files leave a partial A/B - one arm of a pair missing is not detectable on screen)"
    }
    Copy-Item "$root\tests\out\tileslack.ddb" "$leg\GAME.DDB" -Force
    "running tests\video\tileslack_ab.py (four encodes, cached in tests\out\tileslack\ - slow the first time)..."
    & python "$root\tests\video\tileslack_ab.py"
    if ($LASTEXITCODE -ne 0) { throw "tests\video\tileslack_ab.py failed (exit $LASTEXITCODE) - sd\$legName\ not staged" }
    # dest -> the measurement script's own cache name (clip + slack)
    $tsMap = [ordered]@{
        '001.VID' = 'bunny_s000.vid'
        '002.VID' = 'bunny_s050.vid'
        '003.VID' = 'jellyfish_s000.vid'
        '004.VID' = 'jellyfish_s050.vid'
    }
    $tsWork = Join-Path $root 'tests\out\tileslack'
    $tsInfo = @()
    foreach ($dest in $tsMap.Keys) {
        $src = Join-Path $tsWork $tsMap[$dest]
        if (-not (Test-Path -LiteralPath $src)) {
            throw "tileslack: $($tsMap[$dest]) was not produced - an arm is missing and the pair cannot be judged (check the script's own output above; a supply-gate refusal is reported there, not here)"
        }
        # Independent header verification, from the staging side, in the
        # terms the PLAYER will read the file (nxv2enc.pack_header): magic
        # "NXVID", version 2, width code 1 = 320 (mode-1) and the height
        # sentinel 0 = 256 lines, FLAG_DELTA_STREAM set, stereo. A pair
        # whose two arms were encoded at different SHAPES would not be an
        # A/B at all, and nothing on screen would say so.
        $srcLen = (Get-Item $src).Length
        if ($srcLen -le 512) { throw "tileslack: $($tsMap[$dest]) is $srcLen bytes - header only or empty, the encode did not complete" }
        $h = [byte[]]::new(24)
        $fs = [System.IO.File]::OpenRead($src)
        try { [void]$fs.Read($h, 0, 24) } finally { $fs.Close() }
        if ([System.Text.Encoding]::ASCII.GetString($h, 0, 5) -ne 'NXVID') { throw "tileslack: $($tsMap[$dest]) has no NXVID magic" }
        if ($h[5] -ne 2) { throw "tileslack: $($tsMap[$dest]) is NXV version $($h[5]), expected 2" }
        if ($h[6] -ne 1) { throw "tileslack: $($tsMap[$dest]) width code is $($h[6]), expected 1 (320 wide, mode-1) - the manual's table is measured on 320x256" }
        if ($h[7] -ne 0) { throw "tileslack: $($tsMap[$dest]) height byte is $($h[7]), expected the 256-line sentinel 0" }
        if (($h[12] -band 1) -ne 1) { throw "tileslack: $($tsMap[$dest]) does not carry FLAG_DELTA_STREAM - the tile schedule this test is about only exists on the delta path" }
        if ($h[9] -ne 2) { throw "tileslack: $($tsMap[$dest]) declares $($h[9]) audio channels, expected 2" }
        $frames = $h[14] + 256 * $h[15] + 65536 * $h[16]
        Copy-Item -LiteralPath $src -Destination "$leg\$dest" -Force
        $tsInfo += , @{ dest = $dest; frames = $frames; bytes = $srcLen
                        hash = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash }
    }
    # THE TWO ARMS OF A PAIR MUST DIFFER, and must be the same clip. If a
    # pair's arms came out byte-identical the knob did nothing on that
    # content and there is NOTHING to see - the owner would stare at two
    # identical files and report "no difference", which would read as a
    # verdict on the picture instead of a fact about the encode. Said here,
    # loudly, rather than discovered on the glass.
    foreach ($p in @(@{ n = 'PAIR 1 bunny'; a = 0; b = 1 }, @{ n = 'PAIR 2 jellyfish'; a = 2; b = 3 })) {
        $x = $tsInfo[$p.a]; $y = $tsInfo[$p.b]
        if ($x.frames -ne $y.frames) {
            throw "tileslack: $($p.n) arms have $($x.frames) and $($y.frames) frames - they are not the same cut and cannot be compared"
        }
        if ($x.hash -eq $y.hash) {
            throw "tileslack: $($p.n) arms are BYTE-IDENTICAL - --tile-slack changed nothing on this content, so there is no A/B to run (that is a finding about the encoder, not a staging fault: report it and do not judge the picture)"
        }
        $d = 100.0 * ($y.bytes - $x.bytes) / $x.bytes
        "$($p.n): $($x.dest) $($x.bytes) B vs $($y.dest) $($y.bytes) B ($('{0:+0.00;-0.00;0.00}' -f $d)%), $($x.frames) frames each, arms differ"
    }
    "staged 4 tile-slack fixture(s) -> sd\$legName\001-004.VID (two A/B pairs: 001/002 the BUNNY clip, 003/004 the JELLYFISH clip - the authoring kit's own demo footage, 320x256 @25 mode-1; odd = --tile-slack 0.0, even = 0.5)"
    $tileSlackActive = $true
}

# Uto's compliance test. Nothing to stage but the DDB - deliberately:
# the fixture loads no picture, plays no sound, reads no 0.XMB and takes
# no typed input, so sd\UTO\ / sd\UTOV3\ hold exactly GAME.DDB and the
# .nex. Anything else in there would be residue.
#
# The DDB is a derivative of a GPL-3.0 source and sd\ is gitignored -
# it goes to the owner's card and nowhere else. Never commit it, and
# never publish sd\UTO\ / sd\UTOV3\ as a release artefact.
$utoActive = $false
$utoV3Active = $false
if ($Uto -or $UtoV3) {
    # Unreachable with the source absent - the compile section throws
    # first - but the guard keeps the staging half honest on its own.
    if (-not $utoBuilt) { throw "-Uto/-UtoV3: no utotest DDB was built (see the tools\TEST.DSF message above)" }
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files leave a partial leg folder)"
    }
    # -UtoV3 last-wins, matching the $legName order resolved at the top.
    if ($UtoV3) {
        Copy-Item "$root\tests\out\utotest_v3.ddb" "$leg\GAME.DDB" -Force
        $utoV3Active = $true
    }
    else {
        Copy-Item "$root\tests\out\utotest.ddb" "$leg\GAME.DDB" -Force
        $utoActive = $true
    }
}

$fontSwActive = $false
if ($FontSw) {
    # SP18 Task 5 owner leg fixture: tests\fontsw.dsf drives GFX n 16
    # (font switching) and MOUSE n 5 (pointer switching) end to end.
    # Unlike -Font (a modifier - see the header comment above - that only
    # ever decorates whichever leg is already active and never sets the
    # active GAME.DDB), this stimulus has to BE the game, so it gets its
    # own leg and its own folder, exactly as -GMode's does for
    # gmodegate.dsf.
    # CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\fontsw.ddb" "$leg\GAME.DDB" -Force

    # FONT.CHR: reuse -Font's own source (the Crews .ch8) when the demo
    # archive happens to be extracted; fall back to a plain copy of
    # authoring-kit\lib\default.chr otherwise, so this leg never fails on
    # an unextracted third-party archive. Either way GFX 0 16's revert-
    # to-base step (tests\fontsw.dsf MESSAGE 1) has a file to find - the
    # fallback is just not visually distinct from the embedded table
    # (default.chr IS that table, byte for byte - see fontconv.ps1's own
    # header note), which only affects the LOOK of the revert step, not
    # whether it runs cleanly.
    $fontSrc = "$root\tools\demo-files\fonts\Crews\Spectrum\Crews.ch8"
    if (Test-Path $fontSrc) {
        & "$root\authoring-kit\lib\fontconv.ps1" -In $fontSrc -Out "$leg\FONT.CHR" | Out-Null
        $fontSize = (Get-Item "$leg\FONT.CHR").Length
        "staged tools\demo-files\fonts\Crews\Spectrum\Crews.ch8 -> sd\$legName\FONT.CHR ($fontSize bytes, via fontconv.ps1)"
    }
    else {
        Copy-Item "$root\authoring-kit\lib\default.chr" "$leg\FONT.CHR" -Force
        "staged authoring-kit\lib\default.chr -> sd\$legName\FONT.CHR ($((Get-Item "$leg\FONT.CHR").Length) bytes, Crews.ch8 not extracted here - GFX 0 16 still has a base font file to find)"
    }

    # FONT2.CHR: the base font emboldened (each row OR'd with itself
    # shifted right 1px). Visibly heavier than FONT.CHR at a glance,
    # which is the whole job of the fixture - and derived, so no binary
    # is committed and no external font archive has to be extracted
    # first (GFX 2 16, tests\fontsw.dsf MESSAGE 0).
    $bold = [System.IO.File]::ReadAllBytes("$root\authoring-kit\lib\default.chr")
    for ($i = 0; $i -lt $bold.Length; $i++) {
        $bold[$i] = [byte](($bold[$i] -bor ($bold[$i] -shr 1)) -band 0xFF)
    }
    [System.IO.File]::WriteAllBytes("$leg\FONT2.CHR", $bold)
    "staged a generated emboldened default.chr -> sd\$legName\FONT2.CHR (2048 bytes)"

    # Deliberately NO FONT3.CHR staged: tests\fontsw.dsf's GFX 3 16 exists
    # to prove an absent numbered font is a silent no-op that leaves font
    # 0 showing and the game running (MESSAGE 2) - staging one here would
    # make that leg of the fixture vacuous.

    # Two colour-coded numbered pointer shapes (MOUSE 2 5 / MOUSE 1 5)
    # via New-PointerFixture (defined near Reset-LegDir above), so which
    # shape is live is answerable by eye: shape 1 red, shape 2 blue.
    #
    # Deliberately NO root POINTER.SPR staged, for the same reason there
    # is no FONT3.CHR above. Shape 0 is the BASE pointer, which means
    # POINTER.SPR when the game ships one and the interpreter's built-in
    # arrow when it does not - so staging one here would hide the
    # built-in arrow behind it and the fixture's MOUSE 0 5 step would
    # only ever prove that a file loads, which shapes 1 and 2 already
    # prove. Leaving it out makes that step show the built-in arrow,
    # which is what every game gets by default and is otherwise not
    # exercised anywhere in the harness. The POINTER.SPR-overrides-the-
    # arrow path stays covered by the -Font modifier leg, which stages
    # exactly that and no numbered shapes.
    [System.IO.File]::WriteAllBytes("$leg\POINTER1.SPR", (New-PointerFixture 0xE0))  # red
    [System.IO.File]::WriteAllBytes("$leg\POINTER2.SPR", (New-PointerFixture 0x03))  # blue
    "staged 2 generated pointer fixtures -> sd\$legName\POINTER1.SPR (red) / POINTER2.SPR (blue), 256 bytes each; no root POINTER.SPR, so MOUSE 0 5 shows the built-in arrow"

    $fontSwActive = $true
}

$txt40Active = $false
if ($Txt40) {
    # 40-column tilemap mode fixture leg: tests\txt40.dsf drives GFX 0/1
    # 18, WINAT/WINSIZE and CENTRE at both widths, and a synchronous
    # video play from 40-col. CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\txt40.ddb" "$leg\GAME.DDB" -Force

    # 001.VID: the VID verb's clip. No encoder run here - reuses the exact
    # cache file the -Vid leg itself stages as 001.VID (shape 'full',
    # current $vidLegSettlementTag). A "smallest cached *_leg_cache.vid"
    # heuristic used to sit here instead; it could pick up any stale-era
    # or wrong-shape leg cache left in tests\out\ by older -Vid runs,
    # which is not what the -Vid leg would ever stage as 001.VID.
    $txt40VidSrc = Join-Path $root "tests\out\001_full_${vidLegSettlementTag}_leg_cache.vid"
    if (-not (Test-Path -LiteralPath $txt40VidSrc)) {
        throw "no $txt40VidSrc - run 'tests\build-tests.ps1 -Vid' once to populate the cache (encodes and caches 001-006.VID), then re-run -Txt40 to pick it up"
    }
    Copy-Item -LiteralPath $txt40VidSrc "$leg\001.VID" -Force
    "staged tests\out\$(Split-Path -Leaf $txt40VidSrc) -> sd\$legName\001.VID  $((Get-Item -LiteralPath $txt40VidSrc).Length) bytes (-Vid leg source, shape full; VID verb)"

    $txt40Active = $true
}

$accentActive = $false
if ($Accent) {
    # Accented-glyph fixture leg: tests\accents.dsf drives both DRC
    # accent encodings, the uppercase triple sets, direct sharp-s, MODE 1
    # force-upper and More... paging across shifted words. Expected
    # glyph indices per check are asserted below. CSpect-lock: see header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\accents-autotok.ddb" "$leg\GAME.DDB" -Force
    "staged accents-autotok.ddb -> sd\$legName\GAME.DDB (per-game token table, the shipping configuration)"
    $accentActive = $true
}

if ($Palette) {
    Copy-Item "$root\tests\out\palette.ddb" (Join-Path $leg 'GAME.DDB') -Force
    "staged palette.ddb -> $leg\GAME.DDB"
    # The full-colour reference card. Generated, not committed - a
    # byte-exact function of the constants in tests\art\mkpalcard.py,
    # the same rule tests\art\mkl2card.py's card follows.
    #
    # .NX2, and 001 must be the only art in the folder. The picture
    # loader probes NNN.NX2 BEFORE NNN.NXI, so a leftover 001.NXI from
    # another leg cannot win the chain here - but a leftover 001.NX2
    # could, which is the vacuous-run failure the per-leg folders exist
    # to prevent. sd\PALETTE\ is emptied at the top of the staging
    # section, so nothing else of number 001 is reachable.
    #
    # 320-wide art also takes a different blit shape from the .NXI cards
    # elsewhere in the suite: each row is a 2D transfer of one byte per
    # column onto the column-major surface. Damage specific to that
    # shape shows up here.
    & python "$PSScriptRoot\art\mkpalcard.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkpalcard.py failed" }
    $palCardSrc = "$root\tests\out\palcard.nx2"
    if (-not (Test-Path $palCardSrc)) { throw "mkpalcard.py produced no palcard.nx2" }
    # gfx_derive_height reads the row count out of the FILE LENGTH -
    # (bytes - 512) / 320 for 320-wide art - and rejects a partial
    # trailing row or more than 256 rows, so the size is the one thing
    # that has to be right for the card to load at all.
    $palCardBytes = (Get-Item $palCardSrc).Length
    if ((($palCardBytes - 512) % 320) -ne 0) {
        throw "palcard.nx2 is $palCardBytes bytes - not 512 + a whole number of 320-byte rows"
    }
    $palCardRows = ($palCardBytes - 512) / 320
    if ($palCardRows -lt 1 -or $palCardRows -gt 256) {
        throw "palcard.nx2 is $palCardRows rows - 320-wide art must be 1 to 256"
    }
    Copy-Item $palCardSrc (Join-Path $leg '001.NX2') -Force
    "staged palcard.nx2 -> $leg\001.NX2  $palCardBytes bytes, 320x$palCardRows"
}

if ($Cycle) {
    Copy-Item "$root\tests\out\cycle.ddb" (Join-Path $leg 'GAME.DDB') -Force
    "staged cycle.ddb -> $leg\GAME.DDB"
    # The same 16 x 16 palette card the PALETTE leg draws: swatch n is
    # index n on the identity palette, so a cycling row is visible as
    # swatches marching. Generated, not committed.
    & python "$PSScriptRoot\art\mkpalcard.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkpalcard.py failed" }
    $cycCardSrc = "$root\tests\out\palcard.nx2"
    if (-not (Test-Path $cycCardSrc)) { throw "mkpalcard.py produced no palcard.nx2" }
    Copy-Item $cycCardSrc (Join-Path $leg '001.NX2') -Force
    "staged palcard.nx2 -> $leg\001.NX2"
    # S16 and S20 need the collection XBN (ticker fn 30, fade fns 40/41/43);
    # S19 needs one sprite set. Copied when present, warned about when not.
    $cycXbn = "$root\authoring-kit\externs\all\GAME.XBN"
    if (Test-Path $cycXbn) {
        Copy-Item $cycXbn (Join-Path $leg 'GAME.XBN') -Force
        "staged authoring-kit\externs\all\GAME.XBN -> $leg\GAME.XBN"
    } else { "WARNING: authoring-kit\externs\all\GAME.XBN missing - run sheet steps 16 and 20 cannot run" }
    $cycAni = "$root\tests\out\anipack\002.ANI"
    if (Test-Path $cycAni) {
        Copy-Item $cycAni (Join-Path $leg '002.ANI') -Force
        "staged 002.ANI -> $leg\002.ANI"
    } else { "WARNING: tests\out\anipack\002.ANI missing (run -Sprites once) - run sheet step 19 cannot run" }
    # S15 (silicon only) plays 001.VID: reuse the smallest cached -Vid
    # leg encode, as the SFXLONG leg does. No encoder runs here.
    $cycVid = Get-ChildItem "$root\tests\out\*_leg_cache.vid" -ErrorAction SilentlyContinue | Sort-Object Length, Name | Select-Object -First 1
    if ($cycVid) {
        Copy-Item $cycVid.FullName (Join-Path $leg '001.VID') -Force
        "staged tests\out\$($cycVid.Name) -> $leg\001.VID (S15, silicon only)"
    }
    else {
        "WARNING: no tests\out\*_leg_cache.vid - sd\CYCLE\001.VID NOT staged; S15 reports a clean miss. Run tests\build-tests.ps1 -Vid once to populate the cache."
    }
}

if ($Cursor) {
    Copy-Item "$root\tests\out\cursor.ddb" (Join-Path $leg 'GAME.DDB') -Force
    "staged cursor.ddb -> $leg\GAME.DDB"
    # TRANS floats a glyph cursor over art: the PALETTE leg's card.
    & python "$PSScriptRoot\art\mkpalcard.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkpalcard.py failed" }
    Copy-Item "$root\tests\out\palcard.nx2" (Join-Path $leg '001.NX2') -Force
    "staged palcard.nx2 -> $leg\001.NX2"
}

if ($KbLog) { Copy-Item "$root\tests\out\kblog.ddb" (Join-Path $leg 'GAME.DDB') -Force; "staged kblog.ddb -> $leg\GAME.DDB" }

if ($SprAud) {
    # Sprites under audio: four sets, the kit's 9-channel tune and two
    # sampled effects, one COMPLETE and one STREAMING. CSpect-lock: see
    # header.
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
    Copy-Item "$root\tests\out\spraud.ddb" (Join-Path $leg 'GAME.DDB') -Force
    "staged spraud.ddb -> $leg\GAME.DDB"
    # Sets: 002 torch (8-bit, block 15) and 006 (4-bit, blocks 1 and 2) from
    # the anipack selftest; 020 and 021 are byte copies of 002 so the scene
    # holds four records without a palette-block clash.
    $aniWork = "$root\tests\out\anipack"
    foreach ($n in @('002', '006')) {
        if (-not (Test-Path "$aniWork\$n.ANI")) { throw "no $aniWork\$n.ANI - the anipack selftest did not produce it" }
        Copy-Item "$aniWork\$n.ANI" (Join-Path $leg "$n.ANI") -Force
    }
    foreach ($n in @('020', '021')) { Copy-Item "$aniWork\002.ANI" (Join-Path $leg "$n.ANI") -Force }
    $a006 = [System.IO.File]::ReadAllBytes("$aniWork\006.ANI")
    if (($a006[3] -band 2) -eq 0) { throw '006.ANI is not 4-bit - the mixed-kind scene is not armed' }
    "staged 002/006.ANI and 020/021.ANI (copies of 002) -> $leg"
    # Effects: 001.WAV and 002.WAV under SFX_WIN_BYTES (COMPLETE arm), 003.WAV
    # over it (STREAMING arm - raw SD reads under the sprite tick and the
    # pattern DMA). Every sampled step is silicon-only (the fixture header
    # says why); the sizes are the -Sfx2 leg's three effects.
    $spraudWavs = @(
        @{ dest = '001.WAV'; hz = 440.0; len = 16000; path = "$root\tests\out\spraud_e1.wav"; arm = 'COMPLETE' },
        @{ dest = '002.WAV'; hz = 880.0; len = 12000; path = "$root\tests\out\spraud_e2.wav"; arm = 'COMPLETE' },
        @{ dest = '003.WAV'; hz = 220.0; len = 40000; path = "$root\tests\out\spraud_e3.wav"; arm = 'STREAMING' }
    )
    foreach ($spec in $spraudWavs) {
        $w = New-SfxLongWav -Rate 16000 -ToneHz $spec.hz -PayloadBytes $spec.len
        [System.IO.File]::WriteAllBytes($spec.path, $w)
        $wb = [System.IO.File]::ReadAllBytes($spec.path)
        if ([System.BitConverter]::ToUInt16($wb, 22) -ne 1 -or [System.BitConverter]::ToUInt16($wb, 34) -ne 8) {
            throw "$($spec.path) is not mono 8-bit - aud_load_wav would reject it"
        }
        $arm = if ($wb.Length -gt 24576) { 'STREAMING' } else { 'COMPLETE' }
        if ($arm -ne $spec.arm) { throw "$($spec.dest) is $($wb.Length) bytes and takes the $arm arm, expected $($spec.arm)" }
        Copy-Item $spec.path (Join-Path $leg $spec.dest) -Force
        "staged $($spec.dest)  $($wb.Length) bytes, $($spec.hz) Hz, $arm arm"
    }
    # Music: 006.AKY, the kit's 9-channel tune, converted from the tracked
    # source exactly as the -AudLad rung R is (SongToAky, encoding address
    # 0xD800), with the kit's own RELEASE\STARTER\DATA\GAME.AKY as the fallback.
    $spraudSong = "$root\tests\out\real9.aky"
    $s2a = "$root\tools\ArkosTracker3\tools\SongToAky.exe"
    $songOk = $false
    if ((Test-Path "$root\authoring-kit\STARTER\AUDIO\1.aks") -and (Test-Path $s2a)) {
        & $s2a -bin --encodingAddress 0xD800 "$root\authoring-kit\STARTER\AUDIO\1.aks" $spraudSong | Out-Null
        if ($LASTEXITCODE -eq 0 -and (Test-Path $spraudSong)) { $songOk = $true }
    }
    if (-not $songOk -and (Test-Path "$root\authoring-kit\RELEASE\STARTER\DATA\GAME.AKY")) {
        Copy-Item "$root\authoring-kit\RELEASE\STARTER\DATA\GAME.AKY" $spraudSong -Force
        $songOk = $true
    }
    if ($songOk) {
        Copy-Item $spraudSong (Join-Path $leg '006.AKY') -Force
        "staged 006.AKY $((Get-Item $spraudSong).Length) bytes (song slot 10208)"
    }
    else {
        "WARNING: no song material (need authoring-kit\STARTER\AUDIO\1.aks + SongToAky, or a kit build) - A2's music is a silent no-op"
    }
}

if ($Sprites) {
    Copy-Item "$root\tests\out\sprites.ddb" (Join-Path $leg 'GAME.DDB') -Force
    "staged sprites.ddb -> $leg\GAME.DDB"
    # The .ANI sets. tests\anipack-selftest.ps1 ran earlier in this same
    # invocation, so tests\out\anipack holds the packed 002/003/006 sets
    # and every sheet mkanisheets.py writes. 015 and 017 are packed HERE -
    # the selftest has no assertion of its own for either; they exist only
    # as this leg's block-2 conflict, two-bank and 4-bit composite stimuli.
    $aniWork = "$root\tests\out\anipack"
    $gfx2next = "$root\tools\gfx2next\gfx2next.exe"
    $anipack = "$root\authoring-kit\lib\anipack.ps1"
    foreach ($n in @('015', '017', '018')) {
        if (-not (Test-Path "$aniWork\$n.png")) { throw "no $aniWork\$n.png - the anipack selftest did not run" }
        Push-Location $aniWork
        try {
            & $gfx2next -sprites -pal-none "$aniWork\$n.png" | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "gfx2next failed on $n.png" }
        }
        finally { Pop-Location }
        & $anipack -Spr "$aniWork\$n.spr" -Txt "$aniWork\$n.txt" -Out "$aniWork\$n.ANI" -Png "$aniWork\$n.png" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "anipack failed on $n" }
    }
    # 015 must land in palette block 2 - (32,0,0) truncates to RGB332 $20 -
    # or S3's kind-conflict step is testing nothing.
    $a015 = [System.IO.File]::ReadAllBytes("$aniWork\015.ANI")
    $mask015 = [int]$a015[12] -bor ([int]$a015[13] -shl 8)
    if ($mask015 -ne 4) {
        throw "015.ANI blockMask is 0x$('{0:X4}' -f $mask015), expected 0x0004 (block 2 only) - the block-2 conflict stimulus is not armed"
    }
    # 017 must cross 16384 bytes or the loader's second-bank path - one
    # bank is 16K, read as two 8K pages - is never entered.
    $len017 = (Get-Item "$aniWork\017.ANI").Length
    if ($len017 -le 16384) {
        throw "017.ANI is $len017 bytes, not over 16384 - the two-bank load path is not armed"
    }
    # 018 must be a 4-bit 2x2 composite of eight distinct cells over at least
    # two palette blocks, or the relative half-slot path is never exercised.
    $a018 = [System.IO.File]::ReadAllBytes("$aniWork\018.ANI")
    if (($a018[3] -band 2) -eq 0) { throw '018.ANI is not 4-bit - the 4-bit relative stimulus is not armed' }
    if ($a018[4] -ne 2 -or $a018[5] -ne 2) { throw "018.ANI is $($a018[4])x$($a018[5]) cells, expected 2x2" }
    if ($a018[10] -ne 8) { throw "018.ANI has $($a018[10]) patterns, expected 8 (no cell may dedupe)" }
    if ($a018[11] -lt 2) { throw "018.ANI takes $($a018[11]) palette block(s), expected at least 2" }
    foreach ($n in @('002', '003', '006', '015', '017', '018')) {
        $src = "$aniWork\$n.ANI"
        if (-not (Test-Path $src)) { throw "no $src - the anipack selftest did not produce it" }
        Copy-Item $src (Join-Path $leg "$n.ANI") -Force
    }
    # 020-033 are byte copies of 002: fourteen distinct SET NUMBERS with one
    # record each. 020-028 is the eight-channel ceiling step; 029-032 push
    # the cache past its sixteen entries so a load has to evict, and 033
    # starts with four of them still live so the reader can NAME the victim.
    foreach ($n in 20..33) {
        Copy-Item "$aniWork\002.ANI" (Join-Path $leg ('{0:D3}.ANI' -f $n)) -Force
    }
    "staged 002/003/006/015/018.ANI (017.ANI $len017 bytes, two banks) and 020-033.ANI -> $leg"
    # A picture for the final PICTURE 1 step. Same generated 320-wide card
    # the -Palette leg uses, and the same size check on it.
    & python "$PSScriptRoot\art\mkpalcard.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkpalcard.py failed" }
    $palCardSrc = "$root\tests\out\palcard.nx2"
    if (-not (Test-Path $palCardSrc)) { throw "mkpalcard.py produced no palcard.nx2" }
    $palCardBytes = (Get-Item $palCardSrc).Length
    if ((($palCardBytes - 512) % 320) -ne 0) {
        throw "palcard.nx2 is $palCardBytes bytes - not 512 + a whole number of 320-byte rows"
    }
    Copy-Item $palCardSrc (Join-Path $leg '001.NX2') -Force
    "staged palcard.nx2 -> $leg\001.NX2  $palCardBytes bytes"
}

if ($Intro) {
    Copy-Item "$root\tests\out\condacts.ddb" (Join-Path $leg 'GAME.DDB') -Force
    "staged condacts.ddb -> $leg\GAME.DDB"
    # The art comes from tests\intro-selftest.ps1, which ran earlier in this
    # invocation and left tests\out\intro populated by tests\art\mkintro.py.
    $introWork = "$root\tests\out\intro"
    if (-not (Test-Path "$introWork\p320a.png")) { throw "no $introWork\p320a.png - the intro selftest did not run" }
    $nex = "$root\build\intro.nex"
    if (-not (Test-Path $nex)) { throw "no build\intro.nex - run build.ps1 first" }
    $body = [IO.File]::ReadAllText("$PSScriptRoot\intro\fixtures\harness.txt", [Text.Encoding]::GetEncoding(28591))
    $music = ''
    # A hashtable, not an array: array splatting binds POSITIONALLY (see
    # tests\intro-selftest.ps1's Compile helper for the same finding), so
    # a plain @('-S2A', path) array here would land in the wrong -params.
    $extra = @{ Gfx = "$root\tools\gfx2next\gfx2next.exe"; Palcheck = "$root\authoring-kit\lib\palcheck.ps1" }
    switch ($IntroMusic) {
        'aky' {
            Copy-Item "$root\authoring-kit\STARTER\AUDIO\STARTER.aks" "$introWork\theme.aks" -Force
            $music = "MUSIC AKY theme.aks`n"
            $extra['S2A'] = "$root\tools\ArkosTracker3\tools\SongToAky.exe"
        }
        'ays' {
            Copy-Item "$root\authoring-kit\STARTER\AUDIO\STARTER.aks" "$introWork\theme.aks" -Force
            $music = "MUSIC STREAM theme.aks`n"
            $extra['S2Y'] = "$root\tools\ArkosTracker3\tools\SongToYm.exe"
            $extra['Aysconv'] = "$root\authoring-kit\lib\aysconv.ps1"
        }
        'pcm' {
            $music = "MUSIC PCM tone.wav`n"
            $extra['Ffmpeg'] = "$root\tools\ffmpeg\bin\ffmpeg.exe"
        }
        'ndr' {
            $ndr = "$root\tools\NextDAW\DemoCode\z88dk_asm\Silver-Surfer.NDR"
            $bin = "$root\tools\NextDAW\RuntimePlayer\NextDAW_RuntimePlayer_E000.bin"
            if (-not ((Test-Path $ndr) -and (Test-Path $bin))) { throw "tools\NextDAW absent: -IntroMusic ndr needs the author's own NextDAW copy" }
            Copy-Item $ndr "$introWork\song.ndr" -Force
            $music = "MUSIC NDR song.ndr`n"
            $extra['NdawBin'] = $bin
        }
    }
    $scriptPath = "$introWork\harness-$IntroMusic.txt"
    [IO.File]::WriteAllText($scriptPath, $music + $body, [Text.Encoding]::GetEncoding(28591))
    & "$root\authoring-kit\lib\introc.ps1" -Script $scriptPath -Root $introWork -Out (Join-Path $leg 'INTRO') -Launcher $nex -LauncherOut (Join-Path $leg 'SHOW.NEX') @extra
    "staged intro ($IntroMusic) -> $leg\INTRO\ and $leg\SHOW.NEX"
    "LAUNCH SHOW.NEX to see the intro; NEXTDAAD.NEX skips it"
    if ($IntroMusic -eq 'ndr') {
        "NextDAW copies (NDAW.BIN, MUSIC.NDR) remain in $leg\INTRO\ until the next -Intro stage or Reset-LegDir; do not redistribute them"
        Remove-Item "$introWork\song.ndr" -Force
    }
}

# The interpreter itself, so the folder is genuinely self-contained -
# one folder to copy, one file to launch. Not a rebuild: whatever
# build\nextdaad.nex currently holds is what gets staged (build.ps1 is
# the only thing that makes it).
$nexSrc = "$root\build\nextdaad.nex"
if (Test-Path $nexSrc) {
    Copy-Item $nexSrc "$leg\NEXTDAAD.NEX" -Force
    "staged build\nextdaad.nex -> sd\$legName\NEXTDAAD.NEX ($((Get-Item $nexSrc).Length) bytes)"
}
else {
    "WARNING: no build\nextdaad.nex - sd\$legName\ has no interpreter to launch (run .\build.ps1)"
}

# -Text2 / -Text2Ctl / -Text2Wide / -Text2Bad (compiled above). -Text2Bad is one card
# per refusal: sd\TEXT2BAD\<name>\ holds NEXTDAAD.NEX + GAME.DDB; the leg
# root boots the MAGIC variant (the checks below read its GAME.DDB).
# CSpect-lock: see header.
if ($text2Any) {
    if (Test-SdCSpect) {
        throw "CSpect is running - close it before staging (locked sd\ files cause a partial fixture)"
    }
}
if ($legName -eq 'TEXT2') {
    Copy-Item "$root\tests\out\objverif2-nx.ddb" "$leg\GAME.DDB" -Force
    "staged objverif2-nx.ddb -> sd\$legName\GAME.DDB (text format 2, header 0x82)"
}
if ($legName -eq 'TEXT2C') {
    Copy-Item "$root\tests\out\objverif2-tok.ddb" "$leg\GAME.DDB" -Force
    "staged objverif2-tok.ddb -> sd\$legName\GAME.DDB (format 1 control, -auto-tokens)"
}
if ($legName -eq 'TEXT2W') {
    Copy-Item "$root\tests\out\objverif3-nx.ddb" "$leg\GAME.DDB" -Force
    "staged objverif3-nx.ddb -> sd\$legName\GAME.DDB (text format 2, 383-token alphabet)"
}
if ($legName -eq 'TEXT2WC') {
    Copy-Item "$root\tests\out\objverif3-tok.ddb" "$leg\GAME.DDB" -Force
    "staged objverif3-tok.ddb -> sd\$legName\GAME.DDB (format 1 control for TEXT2W, -auto-tokens)"
}
if ($legName -eq 'TEXT2N' -or $legName -eq 'TEXT2NC' -or $legName -eq 'TEXT2X') {
    $n4Ddb = if ($legName -eq 'TEXT2NC') { 'nest4-tok.ddb' } else { 'nest4-nx.ddb' }
    $n4X = if ($legName -eq 'TEXT2N') { 'nest4-nx.xmb' } else { 'nest4-tok.xmb' }
    Copy-Item "$root\tests\out\$n4Ddb" "$leg\GAME.DDB" -Force
    Copy-Item "$root\tests\out\$n4X" "$leg\0.XMB" -Force
    "staged $n4Ddb + $n4X -> sd\$legName\GAME.DDB + 0.XMB"
}
if ($legName -eq 'TEXT2X2') {
    Copy-Item "$root\tests\out\t2x2-parta.ddb" "$leg\GAME.DDB" -Force
    Copy-Item "$root\tests\out\t2x2-parta.xmb" "$leg\0.XMB" -Force
    Copy-Item "$root\tests\out\nest4-nx.ddb" "$leg\GAME2.DDB" -Force
    "staged NDPARTA (format 1) + its 0.XMB, nest4-nx.ddb -> sd\$legName\GAME2.DDB, no PART2\"
}
if ($legName -eq 'TEXT2X3') {
    Copy-Item "$root\tests\out\nest4-nx.ddb" "$leg\GAME.DDB" -Force
    Copy-Item "$root\tests\out\nest4-nx-badfp.xmb" "$leg\0.XMB" -Force
    "staged nest4-nx.ddb + nest4-nx-badfp.xmb -> sd\$legName\GAME.DDB + 0.XMB"
}
if ($legName -eq 'TEXT2REG') {
    Copy-Item "$root\tests\out\region-nx.ddb" "$leg\GAME.DDB" -Force
    "staged region-nx.ddb -> sd\$legName\GAME.DDB (text format 2, $($rgNx.Length) bytes, part A $rgA)"
}
if ($legName -eq 'TEXT2REGC') {
    Copy-Item "$root\tests\out\region-tok.ddb" "$leg\GAME.DDB" -Force
    "staged region-tok.ddb -> sd\$legName\GAME.DDB (format 1 control, -auto-tokens, $($rgTok.Length) bytes)"
}
if ($legName -eq 'TEXT2REGP') {
    Copy-Item "$root\tests\out\regpart1-nx.ddb" "$leg\GAME.DDB" -Force
    Copy-Item "$root\tests\out\regpart1-nx.xmb" "$leg\0.XMB" -Force
    Copy-Item "$root\tests\out\region-nx.ddb" "$leg\GAME2.DDB" -Force
    # picture 1: the synthetic -SfxDi card, 256x128 (tilemap rows 4-19; text window rows 20-31)
    & python "$PSScriptRoot\art\mkl2card.py" "$root\tests\out"
    if ($LASTEXITCODE -ne 0) { throw "tests\art\mkl2card.py failed" }
    Copy-Item "$root\tests\out\l2card.nxi" "$leg\001.NXI" -Force
    "staged regpart1-nx.ddb + .xmb + l2card.nxi -> sd\$legName\GAME.DDB + 0.XMB + 001.NXI, region-nx.ddb -> GAME2.DDB, no PART2\"
}
if ($legName -eq 'TEXT2REGBAD') {
    Copy-Item (Join-Path $rgBadDir 'A59.DDB') "$leg\GAME.DDB" -Force
    foreach ($n in @('A59', 'REGOVER', 'BLK2', 'F1BIG', 'F1EQ', 'F1P1')) {
        $card = Join-Path $leg $n
        New-Item -ItemType Directory -Force $card | Out-Null
        Copy-Item (Join-Path $rgBadDir "$n.DDB") "$card\GAME.DDB" -Force
        if (Test-Path $nexSrc) { Copy-Item $nexSrc "$card\NEXTDAAD.NEX" -Force }
        $why = if ($n -eq 'F1EQ') { 'format 1 at exactly 64K, expect it to load' }
               elseif ($n -like 'F1*') { 'format 1 over 64K, expect the DDB_E_SIZE boot error' }
               else { 'expect E5, text2Err = 9' }
        "staged text2regbad\$n.DDB -> sd\$legName\$n\GAME.DDB ($why)"
    }
}
if ($legName -eq 'TEXT2BAD') {
    Copy-Item (Join-Path $t2BadDir 'MAGIC.DDB') "$leg\GAME.DDB" -Force
    foreach ($v in $t2BadSet) {
        $card = Join-Path $leg $v[0]
        New-Item -ItemType Directory -Force $card | Out-Null
        Copy-Item (Join-Path $t2BadDir "$($v[0]).DDB") "$card\GAME.DDB" -Force
        if (Test-Path $nexSrc) { Copy-Item $nexSrc "$card\NEXTDAAD.NEX" -Force }
        "staged text2bad\$($v[0]).DDB -> sd\$legName\$($v[0])\GAME.DDB (expect E5, text2Err = $($v[1]))"
    }
}

$good = [System.IO.File]::ReadAllBytes("$leg\GAME.DDB")

"size=$($good.Length) (hex $('{0:X4}' -f $good.Length))"
"version=$($good[0]) target=$('{0:X2}' -f $good[1]) magic=$($good[2])"
$ptrs = for ($i = 8; $i -lt 34; $i += 2) { '{0:X4}' -f ($good[$i] + 256 * $good[$i+1]) }
"pointers: $($ptrs -join ' ')"

# EVERY database staged into the leg folder must carry the NEXTDAAD
# machine nibble. This line used to be PRINTED and nothing read it: a
# fixture compiled for the wrong target staged silently and surfaced
# only as "NextDAAD: DDB wrong machine - E4" on the glass, at which
# point it looks like an interpreter fault rather than a harness one.
#
# Scoped to the leg folder ON PURPOSE, not to tests\out\*.ddb. That
# directory legitimately holds classic databases - deliberate negative
# fixtures and one-off comparison builds - so a blanket sweep there
# would fail on files that are SUPPOSED to be machine 01. What must be
# true is narrower and stricter: whatever this run staged is what boots,
# and all of it must be this target.
#
# C1 (Spanish) is accepted as well as C0 (English) because the machine
# nibble is the target and the low nibble is the language - the two are
# independent, and refusing C1 here would encode an assumption the
# interpreter itself does not make.
foreach ($stagedDdb in Get-ChildItem -LiteralPath $leg -Filter '*.DDB' -File) {
    $sb = [System.IO.File]::ReadAllBytes($stagedDdb.FullName)
    if ($sb.Length -lt 3) { throw "$($stagedDdb.Name) is $($sb.Length) bytes - too short to be a database" }
    if (($sb[1] -band 0xF0) -ne 0xC0) {
        throw "sd\$legName\$($stagedDdb.Name) carries machine nibble $('0x{0:X2}' -f ($sb[1] -band 0xF0)), not 0xC0 (NEXTDAAD) - it was compiled for another target and will boot to E4. Check that its compile block passes the configured target."
    }
}
if ($xbnActive) { "active: extern (XBN extern support fixture$(if ($XbnNoBin) { ', no GAME.XBN staged' } elseif ($XbnBad) { ", GAME.XBN = $XbnBad reject variant" } elseif ($XbnTicker) { ', GAME.XBN = authoring-kit ticker example' }))" }
elseif ($Sprites) { "active: sprites (SP20 GFX 19/20/21 sprite-set fixture)" }
elseif ($fontSwActive) { "active: fontsw (SP18 font/pointer switching fixture)" }
elseif ($txt40Active) { "active: txt40 (40-column tilemap mode fixture)" }
elseif ($accentActive) { "active: accents (accented-glyph / charset-redirect fixture - verbs ACC PAGE FORCE OBJ R, accents-autotok.ddb $($accentTokBytes.Length) bytes, per-game token table)" }
elseif ($partActive) { "active: part 1 of 2 (NDPARTA/NDPARTB fixture pair - GAME2.DDB + PART2\0.XMB also staged)" }
elseif ($uuActive) { "active: urbanupstart" }
elseif ($UU) { "active: urbanupstart (GAME.DDB copy failed, see warning above - stale DDB still active)" }
elseif ($rabActive) { "active: rabenstein" }
elseif ($Rab) { "active: rabenstein (GAME.DDB copy failed, see warning above - stale DDB still active)" }
elseif ($v3Active) { "active: v3probe (SP16 DAAD V3 fixture - header version 3)" }
elseif ($gmodeActive) { "active: gmodegate (SP16 GMODE graphics-gate fixture)" }
elseif ($audLadActive) { "active: audlad (SP16 Task 7 AY ladder / STOPM / BEEP-scale fixture)" }
elseif ($sfxDiActive) { "active: sfxdi (sampled-SFX DI-exposure ear fixture)" }
elseif ($sfxLongActive) { "active: sfxlong (SD-streamed sampled-effect wire fixture - SP18 item 7 Task 7)" }
elseif ($sfx2Active) { "active: sfx2 (two-channel sampled-effect API fixture - SP18 item 7 Task 12)" }
elseif ($sfxStActive) { "active: sfxst (stereo sample, volume and pan fixture)" }
elseif ($sfxPartActive) { "active: sfxpart part 1 of 2 (per-part samples - GAME2.DDB, PART2\001.WAV + 003.WAV also staged)" }
elseif ($aysRegActive) { "active: aysreg (AYS stream register-loss fixture)" }
elseif ($l2holesActive) { "active: l2holes (Layer 2 transparency / punch-out fixture)" }
elseif ($l2posActive) { "active: l2pos (positioned pictures fixture, mode $l2posMode set$(if ($GfxZx0) { ', ZX0' }))" }
elseif ($tmoverActive) { "active: tmover (transparent tilemap paper / layer order fixture - four PAPER/INK bands over a full-frame card, four timed layer-order states)" }
elseif ($tileSlackActive) { "active: tileslack (--tile-slack A/B fixture, two pairs)" }
elseif ($utoV3Active) { "active: utotest V3 (Uto's THIRD-PARTY DAAD compliance test, header version 3 - self-scoring, 68 'OK' lines = full pass)" }
elseif ($utoActive) { "active: utotest V2 (Uto's THIRD-PARTY DAAD compliance test - self-scoring, 64 'OK' lines = full pass)" }
elseif ($Err4) { "active: doallnest (E04 demo)" }
elseif ($BigDdb) { "active: bigddb ($bigLen bytes, past the 31744 classic ceiling)" }
elseif ($legName -eq 'TEXT2') { "active: objverif2 text format 2 (-nxtext)" }
elseif ($legName -eq 'TEXT2W') { "active: objverif3 text format 2, 383-token alphabet (-nxtext)" }
elseif ($legName -eq 'TEXT2C') { "active: objverif2 format 1 control (-auto-tokens)" }
elseif ($legName -eq 'TEXT2WC') { "active: objverif3 format 1 control (-auto-tokens)" }
elseif ($legName -eq 'TEXT2N') { "active: nest4 text format 2 (-nxtext) + format 2 0.XMB" }
elseif ($legName -eq 'TEXT2NC') { "active: nest4 format 1 control (-auto-tokens) + its 0.XMB" }
elseif ($legName -eq 'TEXT2X2') { "active: NDPARTA format 1 -> part 2 NEST4 format 2 with only the root 0.XMB - READ in part 2 must give E5 (text2Err 8)" }
elseif ($legName -eq 'TEXT2X3') { "active: nest4 text format 2 with its 0.XMB, fingerprint XORed - READ must give E5 (text2Err 8)" }
elseif ($legName -eq 'TEXT2X') { "active: nest4 text format 2 with the format 1 0.XMB - READ must give E5 (text2Err 8)" }
elseif ($legName -eq 'TEXT2REG') { "active: region text format 2 (-nxtext), file over 64K" }
elseif ($legName -eq 'TEXT2REGC') { "active: region format 1 control (-auto-tokens, messages 30+ trimmed)" }
elseif ($legName -eq 'TEXT2REGP') { "active: REGPART1 format 2 (picture + XMESSAGE) -> part 2 REGION format 2 over 64K" }
elseif ($legName -eq 'TEXT2REGBAD') { "active: text2regbad - one card per refusal in sd\TEXT2REGBAD\<name>\" }
elseif ($legName -eq 'TEXT2BAD') { "active: text2bad - one card per refusal in sd\TEXT2BAD\<name>\, each boots to E5" }
elseif ($BigDdbTok) { "active: bigddb-autotok ($bigTokLen bytes, past the 31744 classic ceiling, per-game token table)" }
elseif ($Intro) { "active: intro (scripted show - LAUNCH SHOW.NEX)" }
elseif ($Suite) { "active: suite" }
else { "active: template" }

# ---- what to copy, what to launch ---------------------------------
Complete-Step $legStep
Write-LegListing
