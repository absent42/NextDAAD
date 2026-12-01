"""Tag table: the single source of row meaning for CORE303 logs.

Calibration: per-unit T subtracts a calibration row's per-rep T at the row's
clock and speed. Tag.cal names that row; when it is None the default is CAL0
(S=3) / CAL1 (S=2) for C=W and B0CL (S=3) / B1CL (S=2) for C=L.
BENCH companion rows: a part 2 row whose batch runs a restore before every
workload names a companion that runs the same R x [restore] with an empty
workload, same speed, C=L. Its tag is the workload's with char 2 replaced by
'R' (B2HD and B3HD -> BRHD; the two are told apart by S). The companion's own
Tag has part "0" and no cal.
ISR rows (B2I0/B2IM/B2IS) are the exception: the companion runs the SAME
workload under DI, and per_frame makes the report give the ISR cost per frame,
(row T - companion T) / row F. A companion (any tag some Tag.cal names) is
never SHORT; plain calibration rows keep the CAL_MIN_FRAMES floor.
"""
from dataclasses import dataclass
from typing import Optional

CPU = "CPU"
DMA = "DMA"
BLT = "BLT"


@dataclass(frozen=True)
class Tag:
    part: str
    op: str
    method: str
    size: Optional[int]
    unit: str
    note: str = ""
    cal: Optional[str] = None
    per_frame: bool = False         # report (row T - cal T) / row F instead of T/unit
    counter: bool = False           # N is a count over F frames, not a timed body: no T

    @property
    def calibration(self):
        """Part 0: CAL0/CAL1, B0CL/B1CL and every BENCH companion row."""
        return self.part == "0"


# Part 1a notes: expected T per unit of the body as built (setup amortised, 2 dp).
# Old core at 28 MHz: +1 T per SRAM read cycle, fetches included (30205 zxnext.vhd:3471,3492).
TAGS = {
    "CAL0": Tag("0", "poll", CPU, None, "rep", "empty body, S=3"),
    "CAL1": Tag("0", "poll", CPU, None, "rep", "empty body, S=2"),
    "B0CL": Tag("0", "poll", CPU, None, "rep", "long clock, S=3"),
    "B1CL": Tag("0", "poll", CPU, None, "rep", "long clock, S=2"),
    # 1 fetch, 1 wait (30205 zxnext.vhd:3492)
    "P1NP": Tag("1a", "NOP", CPU, None, "NOP", "documented=4 old-core=5"),
    # fetch + read waits, LD HL,nn 3 over 2048 (30205 zxnext.vhd:3492)
    "P1RD": Tag("1a", "LD A,(HL)", CPU, None, "read", "documented=7.00 old-core=9.01"),
    # fetch waits; writes have cpu_rd_n = 1, no wait (30205 zxnext.vhd:3492)
    "P1WR": Tag("1a", "LD (HL),A", CPU, None, "write", "documented=7.00 old-core=8.01"),
    # ED, A0 fetch + read = 3 waits, write none (30205 zxnext.vhd:3492)
    "P1LI": Tag("1a", "LDI", CPU, None, "byte", "documented=16.02 old-core=19.03"),
    # each repeat refetches ED B0 (30205 t80n.vhd:656): 3 waits per byte (30205 zxnext.vhd:3492)
    "P1LR": Tag("1a", "LDIR", CPU, None, "byte", "documented=21.02 old-core=24.03"),
    # 3 waits per byte; the I/O write has no MREQ, so no memcycle (30205 zxnext.vhd:3460)
    "P1OT": Tag("1a", "OTIR $FE", CPU, None, "byte", "documented=21 old-core=24.01"),
    # 2 fetch waits; I/O read has no MREQ, ULA wait off above 3.5 MHz (30205 zxnext.vhd:3460,5027)
    "P1IN": Tag("1a", "IN A,(C) $FE", CPU, None, "IN", "documented=12.01 old-core=14.01"),
    # PUSH 1 fetch wait, POP fetch + 2 reads (30205 zxnext.vhd:3492)
    "P1PP": Tag("1a", "PUSH+POP", CPU, None, "pair", "documented=21 old-core=25"),
    # fetch + displacement read (30205 zxnext.vhd:3492)
    "P1JR": Tag("1a", "JR", CPU, None, "JR", "documented=12 old-core=14"),
    # pages 10/11 leave SRAM but cpu_bank5_sched waits each read (30205 zxnext.vhd:3377,3492,7220)
    "P1X5": Tag("1a", "NOP bank 5", CPU, None, "NOP", "documented=4 old-core=5"),
    # bank 5 read waits via cpu_bank5_sched, fetch in SRAM (30205 zxnext.vhd:3492,7220)
    "P1R5": Tag("1a", "LD A,(HL) bank 5", CPU, None, "read", "documented=7.00 old-core=9.01"),
    # page 14 is not SRAM (3377), no bank 7 wait term (3492), direct port (30205 zxnext.vhd:7330)
    "P1R7": Tag("1a", "LD A,(HL) bank 7", CPU, None, "read", "documented=7.00 old-core=8.01"),
    # cpu_speed /= "11": no wait (30205 zxnext.vhd:3492)
    "P1C1": Tag("1a", "NOP", CPU, None, "NOP", "documented=4 old-core=4"),
    # cpu_speed /= "11": no wait (30205 zxnext.vhd:3492)
    "P1C2": Tag("1a", "LDIR", CPU, None, "byte", "documented=21.02 old-core=21.02"),
    # Part 1b harness rows. D0DT: zxnddma_compare.asm probe, a 1-byte physical copy.
    "D0DT": Tag("1b", "zxnDDMA detect", BLT, None, "probe", "CK=5A00 OK = zxnDDMA present"),
    # NextDAAD dma_prog arm (overlay2.asm), cycle 2/2, quiet; op unique so no break-even pair
    "D0CP": Tag("1b", "copy smoke", DMA, 256, "byte", "smoke row, NextDAAD dma_prog"),
}

# Part 2 BENCH rows (src/bench.asm, fixture tests/core303/fixture/bench.dsf): B2xx at
# S=3, B3xx the same workload at S=2, BRxx the companion at the row's speed.
B2 = {
    # Harness T per char, not subtracted: hd_body jr c/ld (bc),a/inc bc/jr; pr_body
    # ld c,(hl)/push/pop/inc/ld de,nn/or/sbc/add/jr (old core: +1 per fetch and read).
    "HD": ("Huffman decode", "char", "message 0, 114 chars, txt_next_decoded to a buffer; "
           "harness documented=32 old-core=38 T/char included", "restore: msg_seek"),
    "PR": ("print", "char", "message 0 through prn_char + prn_flush, 80x14 window; "
           "harness documented=86 old-core=102 T/char included",
           "restore: window record, 2 rows"),
    "SC": ("window scroll", "scroll", "tm_scroll_rect, 80x14 window (13 rows moved)",
           "restore: 14 rows"),
    "PB": ("NX3 blit", "picture", "256x96, gfx_blit_pos buffer mode, no frame gate",
           "restore: reveal state"),
    "PL": ("NX3 SD load", "picture", "gfx_load, cold cache, 25104 B after 8 missed probes",
           "restore: cache emptied"),
    "I0": ("frame ISR idle", "rep", "spin + poll, interrupts on; companion under DI",
           "DI twin, idle"),
    "IM": ("frame ISR AKY", "rep", "spin + poll, 9-channel song; companion under DI",
           "DI twin, AKY"),
    "IS": ("frame ISR SFX", "rep", "spin + poll, streamed SFX loop; companion under DI; "
           "per frame also holds the 15.6 kHz CTC DAC ISR (about 312 calls a frame) "
           "and the SD burst refill, not only the frame ISR", "DI twin, SFX"),
    # bench_turn: 16 eng_steps, push/call/pop + stop check each, vs eng_run's 29 T/step.
    "GT": ("game turn", "turn", "EXAMINE LAMP injected, PARSE 0 through PRO 1 and PRO 5 "
           "(MES 3, DONE) to REDO; harness documented=1896 old-core=2333 T/turn included",
           "restore: flags, object locations, window record, PRO 1 record, inject"),
}
for _k, (_op, _unit, _note, _rnote) in B2.items():
    TAGS["BR" + _k] = Tag("0", _op, CPU, None, "rep", _rnote)
    TAGS["B2" + _k] = Tag("2", _op, CPU, None, _unit, _note, cal="BR" + _k,
                          per_frame=_k in ("I0", "IM", "IS"))
    if _k in ("HD", "PR", "SC", "PB", "GT"):
        TAGS["B3" + _k] = Tag("2", _op, CPU, None, _unit, _note + ", 14 MHz", cal="BR" + _k)

# Part 1b operation rows: tag D<op><method><size index>, method C (CPU), Z (zxnDMA),
# B (blitter). Size grids as bench/ops.asm rectTab0/C/K, fillTab, scrollTab, vidTab.
SIZE_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RECT256 = [(16, 16), (32, 32), (64, 64), (128, 96), (256, 192)]
RECT320 = [(16, 16), (64, 64), (160, 128), (320, 256)]
FILL = [64, 256, 1024, 4096, 16384]
SCROLL = [8, 24]            # window rows, 80 columns x 2 bytes (nextdaad.inc TM_MAP); moves rows - 1
SCROLL_STRIDE = 160
VCOPY = [1, 4, 8, 16, 53, 71, 128, 240]
SETUP = ["full program", "short reload"]
GFX_DMA_MIN_LEN = 64        # src/nextdaad.inc: gfx_copy uses LDIR below this width
REF = "reference, not shipping"

OPS = {
    "R": "rect 256x192 mode",
    "C": "rect 320 row-major source",
    "K": "rect 320 col-major source",
    "T": "transparent rect",
    "F": "fill",
    "S": "tilemap scroll",
    "V": "video COPY",
    "U": "setup",
}


def _op_tags():
    out = {}

    def add(op, m, i, method, size, note):
        out["D%s%s%s" % (op, m, SIZE_CHARS[i])] = Tag("1b", OPS[op], method, size, "byte", note)

    for i, (w, h) in enumerate(RECT256):
        g = "%dx%d" % (w, h)
        cpu = "LDIR a row, gfx_copy shape" if w < GFX_DMA_MIN_LEN else "LDIR a row, " + REF
        add("R", "C", i, CPU, w * h, "%s, %s" % (g, cpu))
        add("R", "Z", i, DMA, w * h, "%s, dma_copy a row" % g)
        add("R", "B", i, BLT, w * h, "%s, 2D X,Y, 7-byte reload" % g)
        add("T", "C", i, CPU, w * h, "%s, LDIRX a row, %s" % (g, REF))
        add("T", "B", i, BLT, w * h, "%s, 2D X,Y transparent, 7-byte reload" % g)
    for i, (w, h) in enumerate(RECT320):
        g = "%dx%d" % (w, h)
        add("C", "C", i, CPU, w * h, "%s, LDWS scatter, gfx_pos_row_write320 shape" % g)
        add("C", "B", i, BLT, w * h, "%s, a 2D transfer of 1-byte rows a pixel row" % g)
        add("K", "C", i, CPU, w * h, "%s, LDIR a column, %s (hypothetical format)" % (g, REF))
        add("K", "Z", i, DMA, w * h, "%s, dma_copy a column (hypothetical format)" % g)
        whole = "one transfer" if w * h <= 0xFFFF else "two transfers of %d columns" % (w // 2)
        add("K", "B", i, BLT, w * h, "%s, 2D X,Y, %s (hypothetical format)" % (g, whole))
    for i, n in enumerate(FILL):
        add("F", "C", i, CPU, n, "vid_fill_cpu, 240-byte chunks")
        add("F", "Z", i, DMA, n, "vid_fill_dma, 240-byte chunks")
        add("F", "B", i, BLT, n, "fill mode, physical, one transfer")
    for i, rows in enumerate(SCROLL):
        n = (rows - 1) * SCROLL_STRIDE
        g = "%d rows" % rows
        add("S", "C", i, CPU, n, "%s, tm_scroll_rect LDIR shape" % g)
        add("S", "Z", i, DMA, n, "%s, dma_copy a row" % g)
        add("S", "B", i, BLT, n, "%s, 2D through the MMU, short reload" % g)
    for i, n in enumerate(VCOPY):
        add("V", "C", i, CPU, n, "vid_copy_ldi")
        add("V", "Z", i, DMA, n, "vid_copy_dma")
        add("V", "B", i, BLT, n, "physical, 10-byte reload with length")
    add("U", "Z", 0, DMA, 1, "full program: vidDmaInit + dma_prog arm, 1 byte")
    add("U", "Z", 1, DMA, 1, "short reload: dma_prog arm, 1 byte")
    add("U", "B", 0, BLT, 1, "full program, zxnddma.gde 2.8, 1 byte")
    add("U", "B", 1, BLT, 1, "short reload, zxnddma.gde 2.9 note 1, 1 byte")
    return out


TAGS.update(_op_tags())

# P3 Z80-cost rows (tests/core303/pi/next/pi303.asm, PI303.LOG): P3xx under QUIET (zero
# SPI), then <target>3xx while the Pi streams: U an unrelated scratch page, S the row's own
# bytes rewritten unchanged, B bank 7. Pi traffic cost = loaded row minus P3 row.
P3_ROWS = {
    "NP": ("NOP", CPU, "NOP", "4096 NOPs in their own declared page"),
    "RS": ("LD A,(HL) SRAM", CPU, "read", "ld a,(hl) / inc hl over a 2048-byte buffer"),
    "R5": ("LD A,(HL) bank 5", CPU, "read", "ld a,(hl) / inc hl over 2048 bank 5 bytes"),
    "LR": ("LDIR SRAM", CPU, "byte", "1024-byte SRAM to SRAM LDIR"),
    "BF": ("blitter fill", BLT, "byte", "4096-byte fill, physical, cycle 2/2"),
}
P3_TARGETS = {
    "P": "QUIET baseline",
    "U": "Pi stream to scratch",
    "S": "Pi stream rewriting the row's own bytes",
    "B": "Pi stream to bank 7",
}
for _code, (_op, _m, _unit, _note) in P3_ROWS.items():
    for _t, _tnote in P3_TARGETS.items():
        _ck = "; CK = bytes changed vs the pre-stream copy" \
            if _t == "S" and _code in ("NP", "RS", "LR") else ""
        TAGS[_t + "3" + _code] = Tag("P3", _op, _m, None, _unit, "%s, %s%s" % (_note, _tnote, _ck))
TAGS["P3B7"] = Tag("P3", "bank 7 restore", CPU, None, "byte",
                   "exit restore, 1024 B a rep; CK = ck16, OK = the startup checksum")
TAGS["P3B5"] = Tag("P3", "bank 5 restore", CPU, None, "byte",
                   "exit restore of the S3R5 region, 1024 B a rep; CK = ck16, OK = the startup checksum")

# P4 rows (tests/core303/pi/next/pi303v.asm, PI303V.LOG) in the CORE303 grammar. P4NX and
# P4HB: R=1, F = frame interrupts from state 1 through exit, D=0, N = the count.
TAGS["P4NX"] = Tag("P4", "Pi flips seen", CPU, None, "flip",
                   "N = frames_seen, NR $12 changes seen at frame interrupts, mod 65536; "
                   "F = frame interrupts from state 1 through exit, the settle included, "
                   "mod 65536; CK = unknown commands acked, OK = none", counter=True)
TAGS["P4HB"] = Tag("P4", "load steps", CPU, None, "step",
                   "N = hb_next at exit (LOAD 0 and 6 steps), mod 65536; "
                   "F = frame interrupts from state 1 through exit, mod 65536", counter=True)
TAGS["P4B5"] = Tag("P4", "bank 5 restore", CPU, None, "byte",
                   "exit restore of the LOAD 6 bank 5 region, 256 B; CK = ck16, OK = the startup checksum")

# BLT303 rows (tests/core303/blit, BLT303.LOG): the transfers src/overlay2.asm sends, per
# span length. State by first letter: X quiet; Y frame + CTC 0 at 15625 Hz, ISR 150 T (the
# video session's load); Z frame + CTC 0 and 1 at 1344 T, ISR 250 T each (the load DDMA_PAD
# is sized for). A state's CPU rows run under its interrupts: BREAK-EVEN is like for like.
BLT_SIZES = (1, 4, 8, 16, 53, 71, 128, 240)
_BLT_FAM = (("CP", CPU, "LDI copy, src/video.asm vid_copy_ldi"),
            ("LN", "BLT linear", "full program, pad for the span"),
            ("RF", "BLT row", "2D, row length n, 1 row; full program"),
            ("RR", "BLT row reload", "2D, row length n, 1 row; 14-byte reload"),
            ("KF", "BLT column", "2D, row length 1, n rows 256 apart; full program"),
            ("KR", "BLT column reload", "2D, row length 1, n rows 256 apart; 14-byte reload"))
_BLT_SP = ("row 256, reload, pad 320", "block 256x16, reload, pad 4096",
           "block 256x16, full program, pad 4096", "column 320, reload, pad 320",
           "column 320, full program, pad 320", "row 256, full program, pad 320")
_BLT_PF = ("block 256x16, full program", "block 256x16, reload", "row 256, reload",
           "column 320, reload", "column 320, full program")
for _s in "XYZ":
    for _f, _m, _note in _BLT_FAM:
        for _k, _n in enumerate(BLT_SIZES):
            assert "%s%s%d" % (_s, _f, _k) not in TAGS
            TAGS["%s%s%d" % (_s, _f, _k)] = Tag("3" + _s, "span", _m, _n, "byte", _note)
    for _k, _op in enumerate(_BLT_SP):
        TAGS["%sSP%d" % (_s, _k)] = Tag("3" + _s, _op, BLT, None, "byte",
                                        "as src/overlay2.asm sends it")
    if _s != "X":
        for _k, _op in enumerate(_BLT_PF):
            TAGS["%sPF%d" % (_s, _k)] = Tag(
                "3" + _s, "pad proof: " + _op, BLT, None, "byte",
                "CK = reps whose last byte had not landed after the pad; T is not a figure")

# NXB session RW1 (src/video.asm nxbSesRw1, verb NXBW) on a raw direct clip: the printed
# rows, in the NXB screen grammar (parse.parse_nxb), not in TAGS. The log step then appends
# "#HIST <tag>" and NXB_HIST_BINS 4-digit words per histogram row (parse.parse_hist): bin k
# counts the data-token waits whose number n of $FF polls has bit length k (bin 9: n = 256,
# the djnz loop's last poll, or longer: the mirror counts a wait through vid_sd_tok_h, 257
# polls and up, as 256); n >= 1 polls wait NXB_HIST_POLL1_T + NXB_HIST_POLL_T x (n - 1) T at
# 28 MHz (nxb_rh_sec, vr_sector_n's inline wait). RHST/AHST read poll 1 at the production
# spacing after CRC 2 (11 + 7 x VR_POLL_PAD_N T, 18), RH39/AH39 at the prototype's 39 T
# (nxb_rh_sec39); from poll 1 on the two share the code. ARM1/ARM2/ARMO and DSRM print
# nothing. On the frame and card rows (NXB_RW1_MARKED) O = 01 marks a run walk (CMD12,
# CMD18, a first token) inside the row: its T is not a figure, re-run.
NXB_RW1 = {
    "IDEN": "O = delivery (02), + 10 when the frame program is the column train (else the "
            "inline program); R = frames, F = picture width, D = height byte",
    "RFR0": "frame 0: nxb_rw_feed + raw decode, its palette sector included; unarmed, R = 1",
    "RSWP": "frames 1-16 on one clock, each nxb_rw_feed + raw decode; unarmed",
    "ARSW": "frames 17-32 as RSWP, the session's raw handler armed",
    "RSEC": "vr_sector_n + one 512-byte slide read into VR_SCRATCH; a sector a rep",
    "RCOL": "RSEC's sector as 8 reads of 64, each followed by ld l,0 / inc h",
    "RHST": "RSEC with the token wait binned; T is not a figure, see #HIST",
    "RH39": "RHST with poll 1 39 T after CRC 2; T is not a figure, see #HIST",
    "SPN0": "a 2000-pass count loop, no card",
    "ARSE": "RSEC, raw handler armed",
    "ARCO": "RCOL, raw handler armed",
    "AHST": "RHST, raw handler armed",
    "AH39": "RH39, raw handler armed",
    "ASPN": "SPN0, raw handler armed",
    "OSPN": "SPN0, video_ctc_isr_stereo (IX play pointer) armed",
}
NXB_RW1_MARKED = ("RFR0", "RSWP", "ARSW", "RSEC", "RCOL", "RHST", "RH39", "ARSE", "ARCO",
                  "AHST", "AH39")
NXB_RW1_WALK_O = 1
# A refused card row prints "TAG <marker>" in place of its row (nxb_rw_charge), by cause.
NXB_RW1_REFUSALS = {
    "NXB SHORT": "fewer than NXB_RW_MIN blocks left in the clip at this row",
    "NXB RUN": "the row would cross the end of a filemap run: the clip file is fragmented "
               "on the card (re-stage it contiguous)",
}
NXB_HIST_TAGS = ("RHST", "RH39", "AHST", "AH39", "MHST")
NXB_RW1_HIST_TAGS = ("RHST", "RH39", "AHST", "AH39")
NXB_RD1_HIST_TAGS = ("MHST", "RHST")
# IDEN's O on a raw clip: the delivery in bits 3:0, bit 4 = the frame rows ran the column
# train (vidRawVar), clear = the inline program. A frame row with O = 01 crossed a run and
# took the classic schedule.
NXB_IDEN_TRAIN = 0x10

# NXB session RD1 (nxbSesRd1, verb NXBM) on a raw one-channel clip: mono sound from the
# zxnDMA. MLD1/MLD2 (the sound program loaded, not enabled), MGO1 (its enable) and
# MOF1/MOF2 (the teardown) print nothing; the session starts on the CTC path's state. Rows
# between MGO1 and MOF1 run with the DMA playing. A counted row reads the play pointer at the
# end of every rep (and once before rep 1): the MCN row after it prints the samples played
# from that first read to the last, so sample T = row T / count. #HIST lines: MHST, RHST.
NXB_RD1 = {
    "IDEN": "as RW1",
    "CPY0": "128 zxnDMA copies of 256 bytes, the engine as vidDmaInit leaves it",
    "RFR0": "frame 0 as RW1's (the pointer read on HL'); not a figure",
    "SPN0": "the counted spin rep (spin, pointer read), the DMA loaded and idle",
    "MRSW": "frames 1-16 under the DMA, counted: the frame row of the DMA form",
    "MCN1": "MRSW's samples: O = flags, R = count bits 15:0, F = bits 23:16",
    "MSPN": "SPN0 under the DMA",
    "MCN2": "MSPN's samples",
    "MHST": "the counted histogram rep (binned open, slide, pointer read) under the DMA",
    "MCN3": "MHST's samples",
    "MSUM": "4096 sectors read under the DMA and summed: R = sum bits 15:0, F = bits 31:16",
    "MPTR": "65535 raw pointer reads under the DMA: O = flags, R = reads that retried, F = "
            "steps other than 0-2 forward, D = reads torn four times",
    "MTCK": "250 raster wraps under the DMA: R = frameCounter's change, F = the wraps",
    "MCPY": "CPY0 straight after a teardown that leaves the prescaler to the reset",
    "RHST": "MHST's rep, the DMA loaded and idle",
}
NXB_RD1_MARKED = ("RFR0", "MRSW", "MHST", "MSUM", "RHST")
# O of MCN1-3 and MPTR: bit 0 = a pointer read before the enable gave the ring base (MLD);
# MPTR adds bit 1 = $8000 was read, bit 2 = a value outside $6000-$8000.
NXB_RD1_FLAG_BASE = 1
NXB_RD1_FLAG_END = 2
NXB_RD1_FLAG_RANGE = 4
NXB_RD1_COUNTS = {"MCN1": "MRSW", "MCN2": "MSPN", "MCN3": "MHST"}

# NXB session RT1 (nxbSesRt1, verb NXBP) on a raw clip: NR $07 bit 2 (turbo) at 28 MHz.
# ARM1 and DSRM print nothing. TCHK decides whether turbo is there (NXB_RT1 "TCHK"); when
# it is not, the next row prints "SPN0 NXB NOTURBO" and the session ends. Card rows read no
# frames: the wire starts at frame 0's first sound sector.
NXB_RT1 = {
    "IDEN": "as RW1",
    "TCHK": "O = NR $07 read back after writing s + 4, R = raster lines of 64 spin reps at "
            "s, F = the same at s + 4, D = s; active when O bit 2 is set or F <= R - R / 16",
    "SPN0": "the counted spin rep at s",
    "TSPN": "SPN0 in turbo",
    "TCTC": "TSPN with the session's raw handler armed (the count is HL')",
    "TCN1": "TCTC's ring bytes played (two a period on a stereo clip): R, F as MCN1",
    "NSEC": "RSEC's sector through nxb_rt_body, turbo off",
    "NSM0": "1024 sectors summed, turbo off: R = sum bits 15:0, F = bits 31:16",
    "TSTR": "2048 sectors summed, the open at s and the 512-ini slide in turbo (15 T a byte)",
    "TSLO": "1024 sectors summed, the open and an ini / jp nz loop in turbo (25 T a byte)",
    "TSUM": "4096 sectors summed, the open and the slide in turbo",
    "TSEC": "NSEC in turbo",
}
NXB_RT1_MARKED = ("NSEC", "NSM0", "TSTR", "TSLO", "TSUM", "TSEC")
NXB_RT1_SUMS = ("NSM0", "TSTR", "TSLO", "TSUM")
NXB_RT1_REFUSALS = {"NXB NOTURBO": "TCHK found no turbo: no further row ran"}

# NXB session RS1 (nxbSesRs1, verb NXBS) on a sparse bench clip (tests/sparse_bench_clip.py):
# tag S<slot><decoder><row>, slots 1-4 real frame pairs (the builder's --frame specs, in
# order), Y tiny, G big (synthetic); decoder Q = vid_spa_kq (Format lists with page ops; relq
# lists and R = the retired KR on rel lists in sitting SPA1's log only: NXB_RS1_SPA1); row U
# sum, T timed, A timed with the
# clip's sound armed. No IDEN row; ARMS
# and DSRM print nothing. Every sector the decoders open goes through
# the counted open (SPA_CROSS_T over the fast one). O = filemap runs entered in the row: 01 on a
# sum or timed row marks a walk (not a figure, re-run). A clip whose classic schedule reaches
# the decoders' block prints NXB SHORT in place of the rows and runs none.
_RS1_FRAMES = (("1", "slot 1"), ("2", "slot 2"), ("3", "slot 3"), ("4", "slot 4"),
               ("Y", "tiny"), ("G", "big"))
NXB_RS1_SPA1 = {}
for _f, _name in _RS1_FRAMES:
    for _d, _dec in (("R", "KR"), ("Q", "KQ")):
        NXB_RS1_SPA1["S%s%sU" % (_f, _d)] = (
            "%s pair: prev read as a raw frame, the frame once through %s; R = the hidden "
            "surface's 16-bit byte sum (sparse_bench_clip.expected_sums), F/D the untimed rep"
            % (_name, _dec))
        NXB_RS1_SPA1["S%s%sT" % (_f, _d)] = "%s frame through %s, R reps on one clock" % (
            _name, _dec)
for _f, _d in (("2", "R"), ("2", "Q"), ("Y", "R"), ("Y", "Q")):
    NXB_RS1_SPA1["S%s%sA" % (_f, _d)] = "S%s%sT under the clip's sound" % (_f, _d)
NXB_RS1 = {t: v for t, v in NXB_RS1_SPA1.items() if t[2] == "Q"}
NXB_RS1_SUMS = tuple(t for t in NXB_RS1 if t[3] == "U")
NXB_RS1_MARKED = tuple(NXB_RS1_SPA1)            # the SPA1 log's KR rows stay walk-marked
NXB_WALK_MARKED = tuple(dict.fromkeys(NXB_RW1_MARKED + NXB_RD1_MARKED + NXB_RT1_MARKED
                                      + NXB_RS1_MARKED))
NXB_HIST_BINS = 17
NXB_HIST_POLL1_T = 22
NXB_HIST_POLL_T = 47

# Pi log tags (#PI303 logs, parse.parse_pilog); disjoint from TAGS: neither grammar accepts
# the other's tags.
PI_TAGS = ("P0IM P0NR P0RW P0VR P2CV P2JD P2PY P2RD P2SH P2SM P2SP P3CH P3CP "
           "P3FR P3P4 P3RD P3SC P3SV P3TE P3WB P3WP P3WS P4SK "
           "P4TF P4TS P4VF P4VS BUSY").split()   # BUSY: lock-timeout #SKIP tag
# pi303_spi: effective rate, ceilings, handover QUIET/STREAM rows and skips, starvation
# search per rate, no mailbox, result fetch; PIST state != 1 mid-run, PI3S final state 3.
PI_TAGS += "P3EF P3CE P3HQ P3HS P3HO P3SR P3MB P3RF PIST PI3S".split()
# pi303_video: per-frame row (pass 0 tf, 1 ts, 2 vf, 3 vs), result fetch, no mailbox.
# P4SK mis = transactions with a tail mismatch (not bytes, unlike P3). P4TF/P4TS ns = wall
# time, first push to last flip, Python gate/hb/poll time included; P4FR ns = C push time.
PI_TAGS += "P4FR P4RF P4MB".split()
# spi303 stdout rows (tests/core303/pi/c): passes, per-tx losses, end, heartbeat, stream,
# self-test, error, spidev settings saved/restored.
PI_TAGS += "C3WP C3BP C3RP C3TX C3EN C3HB C3SM C3ST C3ER C3MX".split()
