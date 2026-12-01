; streamfx.asm - SP18 item 7: sampled-effect SD streaming machinery.
; Lives on SFX_PAGE (71, upper 8K of bank 35 - the same withdrawn bank
; VID_PAGE2 uses for its lower 8K, page 70). Mapped into MMU slot 7
; ($E000) by its callers, both of which are live: the mainline open and
; window staging (sfx_stream_open, reached through the resident
; sfx_open_tramp from overlay1's aud_load_wav) and the per-frame burst
; refiller (aud_sfx_refill, dispatched from im2_isr right after
; aud_tick).
;
; EVERYTHING here follows the video player's silicon-proven wire rules
; (video.asm's SD streaming cluster, the vid_*_h routines cloned below):
; 16 T-nominal $EB ($EB = PORT_SPI_DAT) spacing, ini trains with A as
; the outer counter, bounded polls only, Multiface disabled for the
; duration of an open window, interrupts stay ON throughout (no DI/EI
; anywhere in this file). Routine bodies are cloned byte-for-byte from
; video.asm with only the cell names changed (see each routine's header
; below for its source line range at commit 29be065) - do not "improve"
; any instruction sequence here: these are silicon-proven wire shapes
; and any deviation is a new shape needing its own bench row.
;
; MECHANISM DEVIATION FROM THE TASK BRIEF: the brief sketched a boot-
; time bank_alloc pin into a resident sfxPageVar cell. That does not
; match how the only other pool-excluded, content-bearing pages
; (VID_PAGE 59, VID_PAGE2 70) actually work: they are FIXED page
; numbers, excluded from the allocator by never being marked BT_FREE in
; bank_table_init (banks.asm), and their content reaches the built .nex
; only because SAVENEX AUTO (main.asm) bakes in any page with assembled
; bytes - no runtime allocation call, no pin, no resident page-number
; cell. Bank 35 is already wholly excluded from the pool that way
; (nextdaad.inc's own comment: bank 35 is "ALSO withdrawn" for
; VID_PAGE2's page 70 - the free-pool loop in bank_table_init starts at
; BANK_POOL_B=38), so this page's sibling upper 8K, page 71, is already
; unreachable to bank_alloc with ZERO further changes to banks.asm.
; SFX_PAGE is therefore a plain equ (nextdaad.inc), this file is
; included from main.asm exactly like video.asm, and there is no boot
; pin step, no sfxPageVar cell and no bank_alloc call - the page is
; permanent from assembly time on, same as VID_PAGE2.
    MMU 7, SFX_PAGE, OVL_ORG
sfx_page_base:

; --- per-channel stream cell group (SP18 item 7 Tasks 5/6, parameterised
; by Task 11) ----------------------------------------------------------
; One group per channel, both on this page. SMPB_STRM in the channel
; block holds the group's address (seeded by aud_sfx_init), and IY holds
; it for the duration of any routine here that touches per-channel state
; - which is how one body serves both channels rather than being forked.
;
; The group has two halves. The FRONT half is the channel's own stream
; bookkeeping. The BACK half (SFXS_CTX) is its RUN CONTEXT: the hot
; filemap plus the card-side cursor. That has to be per-channel because
; the two channels stream different files, but the SD routines below are
; byte-for-byte clones of the video player's silicon-proven bodies and
; address their cells absolutely - so instead of rewriting them, the
; refiller SWAPS one channel's context into those shared working cells
; for the duration of its leg and copies it back out (sfx_ctx_load /
; sfx_ctx_save). The working cells are therefore ISR-only scratch, and
; sfx_stream_open (mainline) writes the channel's context DIRECTLY, never
; through them - which is what keeps a mainline open on one channel from
; corrupting a live refill on the other.
SFX_HOT_ENT   equ 8              ; same streaming ceiling as video
SFXS_HANDLE   equ 0              ; db: open handle while a stream is
                                 ;     cached on this channel; $FF none
SFXS_KEEP     equ 1              ; db: effect number cached here
SFXS_FILEBLK  equ 2              ; dw: total card blocks in the file,
                                 ;     from F_FSTAT (16 bits covers any
                                 ;     file up to 32 MB; the open refuses
                                 ;     anything from 16 MB up as absurd)
SFXS_STAGED   equ 4              ; dw: blocks staged so far (producer)
SFXS_DATAOFF  equ 6              ; dw: file offset of the first payload
                                 ;     byte
SFXS_PROD     equ 8              ; db: window block (0-47) the producer
                                 ;     writes next; equals (consumer
                                 ;     block + DEPTH) mod 48 and staged
                                 ;     mod 48, both of which the credit
                                 ;     step keeps true
SFXS_SEEK     equ 9              ; db: 1 = the run cursor still has to be
                                 ;     seeked to SFXS_STAGED (set by the
                                 ;     open, whose staging bypassed the
                                 ;     run list)
SFXS_DELIV    equ 10             ; db: 1 = this stream has delivered at
                                 ;     least one block through the wire
SFXS_FAILCNT  equ 11             ; db: consecutive failed ticks
SFXS_KPART    equ 12             ; db: curPart when SFXS_KEEP's file opened;
                                 ;     a game trigger reuses the cache only
                                 ;     in that part (PARTn\NNN.WAV differs)
 IFDEF DEBUG
SFXS_BLKS     equ 13             ; dw: blocks refilled (SFX= row)
SFXS_FAILS    equ 15             ; db: failed ticks, saturating (SFX= row)
SFXS_CTX      equ 16
 ELSE
SFXS_CTX      equ 13
 ENDIF
; Run context, laid out to match the shared working cells EXACTLY (the
; swap is one LDIR each way, so the orders must not drift; the ASSERT at
; the working cells pins it).
SFXC_MAP      equ 0                    ; ds SFX_HOT_ENT*6
SFXC_IDX      equ SFX_HOT_ENT*6        ; db
SFXC_CNT      equ SFX_HOT_ENT*6+1      ; db
SFXC_ADDRLO   equ SFX_HOT_ENT*6+2      ; dw
SFXC_ADDRHI   equ SFX_HOT_ENT*6+4      ; dw
SFXC_BLK      equ SFX_HOT_ENT*6+6      ; dw
SFXC_FLAGS    equ SFX_HOT_ENT*6+8      ; db (card id + addressing unit)
SFX_CTX_SIZE  equ SFX_HOT_ENT*6+9
SFX_STRM_SIZE equ SFXS_CTX + SFX_CTX_SIZE
    ASSERT SFXS_CTX + SFXC_FLAGS < 128  ; IY displacements are signed

; Advance to the next hot filemap run. CF set = map exhausted.
; Corrupts AF, C, DE, HL.
; Clone of video.asm's vid_next_run_h (:2955-2988, commit 29be065).
; Cells: vidHotMap -> sfxHotMap, vidStrmEntryIdx/Cnt -> sfxRunIdx/Cnt,
; vidRunAddrLoH/HiH -> sfxRunAddrLo/Hi, vidStrmRunBlkH -> sfxRunBlk.
sfx_next_run:
    ld a, (sfxRunIdx)
    ld c, a
    ld a, (sfxRunCnt)
    cp c
    jr z, .out
    ld a, c
    add a, a
    add a, c                     ; idx * 3
    add a, a                     ; idx * 6 (<= 42: 8-entry hot map)
    ld hl, sfxHotMap
    add hl, a                    ; Z80N (doc 05)
    ld e, (hl)
    inc hl
    ld d, (hl)
    inc hl
    ld (sfxRunAddrLo), de
    ld e, (hl)
    inc hl
    ld d, (hl)
    inc hl
    ld (sfxRunAddrHi), de
    ld e, (hl)
    inc hl
    ld d, (hl)
    ld (sfxRunBlk), de
    ld a, c
    inc a
    ld (sfxRunIdx), a
    or a
    ret
.out:
    scf
    ret

; Ensure the CMD18 window is open at the hot run cursor (idempotent).
; CF set = command rejected (MF restored, card deselected). Corrupts
; AF, BC, DE, HL.
; Clone of video.asm's vid_win_open_h (:2993-3013, commit 29be065).
; Cells: vidRunAddrLoH/HiH -> sfxRunAddrLo/Hi, vidWinOpenH -> sfxWinOpen,
; vidCardFlagsH -> sfxCardFlags.
sfx_win_open:
    ld a, (sfxWinOpen)
    or a
    ret nz
    call sfx_mf_disable
    ld a, (sfxCardFlags)
    and 1                        ; Z = card select (sfx_sd_cmd reads)
    ld hl, (sfxRunAddrHi)
    ld de, (sfxRunAddrLo)
    ld a, CMD18_READ_MULTIPLE_BLOCK
    call sfx_sd_cmd
    jr nz, .rej
    ld a, 1
    ld (sfxWinOpen), a
    or a
    ret
.rej:
    call sfx_card_desel
    call sfx_mf_restore
    scf
    ret

; Close the window if open: CMD12 + flush + deselect + MF restore.
; Idempotent. Corrupts AF, BC, DE, HL.
; Clone of video.asm's vid_win_close_h (:3017-3033, commit 29be065).
; Cells: vidWinOpenH -> sfxWinOpen, vidCardFlagsH -> sfxCardFlags.
sfx_win_close:
    ld a, (sfxWinOpen)
    or a
    ret z
    ld a, (sfxCardFlags)
    and 1
    ld a, CMD12_STOP_TRANSMISSION
    call sfx_sd_cmd_np
    ld b, 8+1
.tail:
    in a, (PORT_SPI_DAT)
    djnz .tail
    call sfx_card_desel
    call sfx_mf_restore
    xor a
    ld (sfxWinOpen), a
    ret

; Clone of video.asm's vid_card_desel_h (:3035-3041, commit 29be065).
; No cells renamed.
sfx_card_desel:
    ld a, $FF
    out (PORT_SPI_CS), a
    in a, (PORT_SPI_DAT)
    nop
    in a, (PORT_SPI_DAT)
    ret

; SD SPI command (streaming clone of the video hot SD command; Z on
; entry = card select from the caller's `and 1`). Bounded R1 poll
; (rubric 6). Clone of video.asm's vid_sd_cmd_np_h/vid_sd_cmd_h
; (:3050-3083, commit 29be065 - the np entry immediately precedes at
; :3045-3049 and is cloned with it, since sfx_win_close needs the
; zeroed-HL/DE fallthrough exactly as vid_win_close_h does). No cells
; renamed (register-parameterised).
sfx_sd_cmd_np:
    ld h, 0
    ld l, 0
    ld d, 0
    ld e, 0
sfx_sd_cmd:
    ld b, $FF
    ld c, a
    ld a, SD_CS0
    jr z, .cs
    ld a, SD_CS1
.cs:
    out (PORT_SPI_CS), a
    in a, (PORT_SPI_DAT)
    ld a, c
    ld c, PORT_SPI_DAT
    out (c), a
    ld a, h
    out (c), a
    ld a, l
    out (c), a
    ld a, d
    out (c), a
    ld a, e
    out (c), a
    ld a, b
    out (c), a
    nop
    ld b, 0                      ; bounded R1 poll: 256 tries
.resp:
    in a, (PORT_SPI_DAT)
    inc a
    jr nz, .got
    djnz .resp
    or 1                         ; timeout: NZ (treated as reject)
    ret
.got:
    dec a                        ; Z iff R1 == 0
    ret

; Wait for the $FE data token (hot; bounded 65536 polls - rubric 6).
; CF set = bad/absent token. Corrupts AF, BC. Shared by every SFX
; block-read call site (only sfx_sd_blk, below - streamfx has no
; direct-serve variant). Clone of video.asm's vid_sd_tok_h
; (:3088-3137, commit 29be065). Cells: DEBUG counters vidTokPolls/Calls
; -> sfxTokPolls/Calls.
sfx_sd_tok:
    ld bc, 0                     ; bounded token wait: 65536 polls
.wt:
    in a, (PORT_SPI_DAT)
    inc a
    jr nz, .got
    dec bc
    ld a, b
    or c
    jr nz, .wt
    jr .bad
.got:
 IFDEF DEBUG
    ; SP18 item 7 TOKEN-POLL INSTRUMENT, cloned from the video player's
    ; SP17 bench row group 1a instrument (vid_sd_tok_h): the card's
    ; data-token wait is not timeable at raster resolution, but it IS
    ; exactly COUNTABLE - BC is the countdown from 0, so -BC is the
    ; number of poll iterations that returned $FF. Accumulated HERE, at
    ; .got, strictly OUTSIDE the poll loop: the loop itself is byte-
    ; identical to Release, so the counted quantity is undistorted.
    ; 16-bit accumulators: zeroed at bench entry. Polls per call =
    ; (accumulated) + 1 per call, since the successful poll does not
    ; decrement.
    push af
    push de
    push hl
    ld hl, 0
    or a
    sbc hl, bc                   ; HL = -BC = failed polls this call
    ex de, hl
    ld hl, (sfxTokPolls)
    add hl, de
    ld (sfxTokPolls), hl
    ld hl, (sfxTokCalls)
    inc hl
    ld (sfxTokCalls), hl
    pop hl
    pop de
    pop af
 ENDIF
    dec a
    cp $FE
    ret z                        ; CF clear from the cp
.bad:
    scf
    ret

; Read one 512-byte block into (HL) (hot clone; 32-ini sixteenths in
; both build variants - same shape as the video hot block reader it is
; cloned from, see video.asm's vid_sd_blk_h header for the tradeoff
; rationale). A is the outer counter (rubric 2 - ini consumes B). CF
; set = bad token. Clone of video.asm's vid_sd_blk_h (:3143-3158,
; commit 29be065). No cells renamed (HL dest).
sfx_sd_blk:
    call sfx_sd_tok
    ret c
    ld c, PORT_SPI_DAT
    ld a, 16                     ; sixteen 32-byte chunks
.blk:
    DUP 32
      ini
    EDUP
    dec a
    jp nz, .blk
    in a, (c)                    ; skip the 2-byte CRC
    nop
    in a, (c)
    or a
    ret

; Multiface disable/restore, SFX streaming clone. NR $06 audio-chip-
; mode note: see video.asm's vid_mf_disable_h/vid_mf_disable - the same
; %11110111 mask, same verdict applies here. Clone of video.asm's
; vid_mf_disable_h/vid_mf_restore_h (:3162-3172, commit 29be065). Cells:
; vidMfSaveH -> sfxMfSave.
sfx_mf_disable:
    NRGET NR_PERIPH2
    ld (sfxMfSave), a
    and %11110111
    nextreg NR_PERIPH2, a
    ret
sfx_mf_restore:
    ld a, (sfxMfSave)
    nextreg NR_PERIPH2, a
    ret

; ---------------------------------------------------------------------
; sfx_stream_open - opens a staged channel window from an already-open,
; already-header-validated WAV file (SP18 item 7 Task 5).
;
; Runs from mainline via the resident sfx_open_tramp (overlay1's
; aud_load_wav calls in, since overlay1 shares this slot-7 window).
; Slot 6 holds AUD_PAGE_LO on entry; borrowed for window pages while
; staging, restored on every exit path.
;
; In:  A  = effect number 1-254 (this channel's keep-last key)
;      L  = the open esxDOS handle
;      H  = payload length, bits 16-23 (the WAV data chunk's own size)
;      BC = payload length, bits 0-15
;      DE = data offset - the file offset of the FIRST PAYLOAD BYTE,
;           which overlay1's chunk walk tracked while it validated
;      IX = channel block (page 48)
; The payload length comes in because the staging loop reads the file's
; REAL size, not the data chunk's claimed size, so a lying chunk header
; can no longer be caught by a short read the way the old loader caught
; it. It is checked against F_FSTAT below instead.
; Out: CF clear = window staged, consumer anchored, flags committed.
;      CF set   = refused; the handle is closed and the block's cache
;                 bits (STREAMING, COMPLETE, REWIND) are all clear, so
;                 aud_load_wav falls back to the AY effect exactly as it
;                 always has.
; Corrupts everything.
;
; Staging is verbatim from file offset 0: the WAV header stages with
; the payload (the card reads fixed 512-byte blocks, no byte-shifting
; on the wire), and the consumer skips the header by starting at
; SFXW_STIDX instead.
;
; A file that fits the window stages whole, is flagged COMPLETE, and
; has its handle closed - a repeat trigger rewinds for free through the
; keep-last check. A larger file stages its first SFX_WIN_BYTES, is
; flagged STREAMING, and keeps its handle and hot filemap as this
; channel's cached stream for the refiller.
;
; Per-channel addressing (Task 11): every cell here lives in the
; channel's own group via SMPB_STRM, so one body serves both channels.
; IY is reloaded from sfxCellPtr after every esxDOS call (not
; guaranteed preserved); IX likewise from sfxChanPtr, since esxDOS uses
; IX as its buffer register. The handle is read from sfxNewHandle once
; adopted at .fresh, needing no live IY. Run context (hot filemap, run
; cursor) is written straight into the channel's group, never into the
; refiller's shared working cells: this runs from mainline with
; cardBusy clear between esxDOS calls, so a frame ISR can refill the
; OTHER channel mid-call.
sfx_stream_open:
    ld (sfxOpenNum), a
    ld a, (curPart)              ; aud_open just probed this part's PARTn\
    ld (sfxOpenPart), a
    ld (sfxChanPtr), ix
    ld (sfxPayLen), bc
    ld a, h
    ld (sfxPayLenHi), a
    ld a, l
    ld (sfxNewHandle), a
    ld l, (ix+SMPB_STRM)         ; IY = this channel's stream cell group
    ld h, (ix+SMPB_STRM+1)
    ld (sfxCellPtr), hl
    push hl
    pop iy
    ld (iy+SFXS_DATAOFF), e
    ld (iy+SFXS_DATAOFF+1), d
    ; cache eviction: a previous STREAMING open on this channel left its
    ; handle cached (one cached stream per channel). Close it before
    ; adopting the new one - esxDOS handles are a small pool and a
    ; re-trigger must not leak one per open.
    ld a, (iy+SFXS_HANDLE)
    inc a
    jr z, .fresh
    dec a
    call esx_fclose
    ld iy, (sfxCellPtr)
.fresh:
    ld a, (sfxNewHandle)
    ld (iy+SFXS_HANDLE), a
    ; --- filemap ritual, in the sector-cache ordering law's exact order:
    ; F_SEEK 0, a one-byte F_READ to prime the touched-file cache, F_SEEK
    ; 0 again, DISK_FILEMAP, and only THEN F_FSTAT. video.asm's
    ; vid_raw_setup / vid_stream_open_body are the proven template. Every
    ; esxDOS call goes through a file.asm wrapper, so cardBusy brackets
    ; the lot and the frame-ISR refiller can never overlap one.
    call sfx_seek0
    jp c, .refuse
    ld a, (sfxNewHandle)
    ld ix, sfxProbeByte
    ld bc, 1
    call esx_fread
    jp c, .refuse
    call sfx_seek0
    jp c, .refuse
    ld a, (sfxNewHandle)
    ld ix, sfxColdMap
    ld de, SFX_COLD_ENT
    call esx_filemap
    jp c, .refuse
    ld iy, (sfxCellPtr)
    ld (iy+SFXS_CTX+SFXC_FLAGS), a
    ld a, e
    or d
    jp z, .frag                  ; buffer full: completeness unprovable.
                                 ; The buffer holds one more entry than
                                 ; the 32-extent case, so a 32-extent
                                 ; file always leaves DE >= 1 and only
                                 ; 33+ extents land here
    ld de, sfxColdMap
    or a
    sbc hl, de                   ; HL = the byte span esx_filemap reported; the loop below refuses a non-x6 span
    jp z, .refuse                ; empty map: nothing to stream
    ld b, 0
    ld de, 6
.count:                          ; CF is clear here: the sbc above did not borrow
    inc b
    sbc hl, de                   ; and a non-borrow pass leaves it clear
    jp c, .frag                  ; count not a multiple of 6: refuse, never spin
    jr nz, .count                ; B = run count (1..SFX_COLD_ENT)
    ld a, b
    cp SFX_HOT_ENT+1
    jp nc, .frag                 ; more than 8 runs: refuse and let the
                                 ; caller fall back to the AY effect -
                                 ; the file stays playable by loading
                                 ; nothing, and authors defrag
    ld (iy+SFXS_CTX+SFXC_CNT), a
    xor a
    ld (iy+SFXS_CTX+SFXC_IDX), a
    ; the hot map is what the refiller walks: copy the runs into THIS
    ; channel's run context (never the shared working cells - see the
    ; routine header)
    ld a, b
    add a, a
    add a, b
    add a, a                     ; entries * 6 (<= 48)
    ld c, a
    ld b, 0
    push iy
    pop de
    ld hl, SFXS_CTX+SFXC_MAP
    add hl, de
    ex de, hl                    ; DE = this channel's hot filemap
    ld hl, sfxColdMap
    ldir
    ; F_FSTAT - legal only after the filemap, per the ordering law
    ld a, (sfxNewHandle)
    ld ix, sfxFstatBuf
    call esx_fstat
    jp c, .refuse
    ld iy, (sfxCellPtr)
    ld a, (sfxFstatBuf+10)       ; size >= 16 MB: absurd, refuse
    or a
    jp nz, .refuse
    ld hl, (sfxFstatBuf+7)
    ld a, (sfxFstatBuf+9)
    ld c, a
    or h
    or l
    jp z, .refuse                ; zero-length file
    ; total card blocks = ceil(size / 512). This is the CLAMP the
    ; refiller stops at: filemap runs cover whole FAT clusters and
    ; over-report the tail, so F_FSTAT's size is the authority.
    ld a, c
    ld de, 511
    add hl, de
    adc a, 0                     ; A:HL = size + 511 (24-bit)
    ld l, h
    ld h, a                      ; HL = (size + 511) >> 8
    srl h
    rr l                         ; HL = (size + 511) >> 9 (<= 32768)
    ld (iy+SFXS_FILEBLK), l
    ld (iy+SFXS_FILEBLK+1), h
    ; the consumer anchor has to land INSIDE the window: a WAV whose
    ; payload starts more than a whole window into the file (pathological
    ; leading chunks) cannot be played by a design that stages verbatim
    ; from offset 0. Refuse rather than index off the end of the list.
    ld l, (iy+SFXS_DATAOFF)
    ld h, (iy+SFXS_DATAOFF+1)
    ld de, SFX_WIN_BYTES
    or a
    sbc hl, de
    jp nc, .refuse
    ; PAYLOAD CONSISTENCY (Task 5 review I1): the data chunk's declared
    ; size has to fit inside the file that actually exists, i.e.
    ; dataOff + payload <= fileBytes. The old loader got this for free -
    ; it read exactly `payload` bytes and rejected the short read ("the
    ; data chunk lied"). The staging loop reads the file's REAL size
    ; instead, so its own short-read test can only catch a file that
    ; shrinks mid-load; without this test a WAV claiming 100000 bytes of
    ; payload in a 1000-byte file would stage COMPLETE and the pump would
    ; play 99000 bytes of stale window content. Refuse, exactly as
    ; before, which reaches the caller's AY fallback.
    add hl, de                   ; HL = dataOff again (DE still SFX_WIN_BYTES)
    ld bc, (sfxPayLen)
    add hl, bc
    ld a, (sfxPayLenHi)
    adc a, 0                     ; A:HL = dataOff + payload (24-bit)
    jp c, .refuse                ; carried out of 24 bits: absurd
    ld c, a
    ld a, (sfxFstatBuf+9)        ; fileBytes bits 16-23
    cp c
    jp c, .refuse                ; fileHi < endHi: payload runs past EOF
    jp nz, .lenok                ; fileHi > endHi: fits with room over
    ld de, (sfxFstatBuf+7)       ; equal high bytes: compare low words
    ex de, hl                    ; HL = fileLo, DE = endLo
    or a
    sbc hl, de
    jp c, .refuse                ; fileLo < endLo: runs past EOF
.lenok:
    ; stage min(fileBytes, SFX_WIN_BYTES) - the whole file when it fits
    ld a, (sfxFstatBuf+9)
    or a
    jr nz, .partial              ; >= 64K: far past the window
    ld hl, (sfxFstatBuf+7)
    ld de, SFX_WIN_BYTES+1
    or a
    sbc hl, de
    jr nc, .partial              ; fileBytes > SFX_WIN_BYTES
    add hl, de                   ; HL = fileBytes again (DE still SFX_WIN_BYTES+1)
    ld a, 1                      ; whole file: the free-hybrid path
    jr .setstage
.partial:
    ld hl, SFX_WIN_BYTES
    xor a
.setstage:
    ld (sfxWhole), a
    ld (sfxStageRem), hl
    ld (sfxStageLen), hl
    ; snapshot the window page list while page 48 is still in slot 6 -
    ; the staging loop below puts window pages there instead.
    ld ix, (sfxChanPtr)
    ld l, (ix+SMPB_WINTAB)
    ld h, (ix+SMPB_WINTAB+1)
    ld de, sfxWinPg
    ld bc, SFX_WIN_PAGES
    ldir
    ; --- staging: esxDOS F_READ, one 8K window page at a time through
    ; slot 6. Mainline esxDOS rather than raw CMD18 by design: nothing
    ; is playing yet so there is no jitter concern, it reuses the loader
    ; loop the sample engine has always used, and it keeps every effect
    ; that fits the window fully playable under CSpect, which has no raw
    ; SPI path at all. Only the in-playback refiller speaks CMD18.
    call sfx_seek0
    jp c, .refusemap
    xor a
    ld (sfxStgIdx), a
.stage:
    ld hl, (sfxStageRem)
    ld a, h
    or l
    jr z, .staged
    ld de, $2000
    or a
    sbc hl, de
    jr nc, .fullwin
    add hl, de                   ; partial final page: the remainder back
    jr .setwin
.fullwin:
    ex de, hl                    ; HL = $2000; DE is dead (reloaded before any read)
.setwin:
    ld (sfxStgWin), hl
    ld hl, sfxWinPg
    ld a, (sfxStgIdx)
    add hl, a                    ; Z80N (doc 05)
    ld a, (hl)
    call data_map_page           ; slot 6 <- this window page
    ld a, (sfxNewHandle)
    ld ix, DATA_WINDOW
    ld bc, (sfxStgWin)
    call esx_fread
    jp c, .refusemap
    ld hl, (sfxStgWin)
    or a
    sbc hl, bc                   ; requested - actually read
    jp nz, .refusemap            ; short read: the file lied about its
                                 ; own size between F_FSTAT and here
    ld hl, (sfxStageRem)         ; BC = bytes read = sfxStgWin (proved just above;
    or a                         ; cardBusy_clear touches only HL)
    sbc hl, bc
    ld (sfxStageRem), hl
    ld hl, sfxStgIdx
    inc (hl)
    jr .stage
.staged:
    ld a, AUD_PAGE_LO            ; slot 6 back for the block writes
    call data_map_page
    ld ix, (sfxChanPtr)
    ld iy, (sfxCellPtr)
    ; staged blocks = ceil(stagedBytes / 512) (<= SFX_WIN_BLKS)
    ld hl, (sfxStageLen)
    ld de, 511
    add hl, de
    ld l, h
    ld h, 0
    srl l                        ; HL = (stagedBytes + 511) >> 9
    ld (iy+SFXS_STAGED), l
    ld (iy+SFXS_STAGED+1), h
    ; DEPTH = staged blocks MINUS the whole blocks the consumer skips
    ; outright (its anchor sits past them - the WAV header). The block
    ; the anchor sits INSIDE is counted: it is debited when the consumer
    ; crosses the next 512 boundary, exactly like any other block. See
    ; the invariant stated in full at aud_smp_copy's debit site.
    ld a, (iy+SFXS_DATAOFF+1)
    srl a                        ; A = dataOff >> 9 = whole blocks
    ld e, a                      ;     skipped ((H:L) >> 9 == H >> 1)
    ld d, 0
    or a
    sbc hl, de
    jr nc, .depthok
    ld hl, 0                     ; anchor past everything staged: floor
.depthok:
    ld (ix+SMPB_DEPTH), l
    ld (ix+SMPB_DEPTH+1), h
    ld (sfxDepthTmp), hl         ; banked for the loop rewind: a COMPLETE
                                 ; window is permanent, so its rewind
                                 ; restores exactly this figure (it goes
                                 ; into the descriptor below, where the
                                 ; page-48 pump can reach it)
    ; consumer cursor AND the loop-rewind anchor: window page
    ; dataOff >> 13, offset dataOff & $1FFF. Both land in the window
    ; descriptor as well as the block, because the pump rewinds to them
    ; on every loop pass, long after this page is unmapped.
    ld e, (iy+SFXS_DATAOFF)
    ld d, (iy+SFXS_DATAOFF+1)
    ld a, d
    and $E0
    rlca
    rlca
    rlca                         ; A = dataOff >> 13
    ld c, a
    ld a, d
    and $1F
    ld d, a                      ; DE = dataOff & $1FFF
    ld (ix+SMPB_TABIDX), c
    ld (ix+SMPB_OFF), e
    ld (ix+SMPB_OFF+1), d
    ld l, (ix+SMPB_WINTAB)
    ld h, (ix+SMPB_WINTAB+1)
    add hl, SFXW_STIDX           ; Z80N: HL -> the descriptor's anchor bytes
    ld (hl), c                   ; C = TABIDX, set just above
    inc hl
    ld (hl), e
    inc hl
    ld (hl), d
    inc hl
    ld de, (sfxDepthTmp)         ; SFXW_DEPTH0 follows the anchor
    ld (hl), e
    inc hl
    ld (hl), d
    ; flags: bits 2-4 are the loader's and the refiller's, bits 0/1 the
    ; pump's. Nothing can be active here (aud_load_wav stops and waits
    ; before it calls in), but preserve bits 0/1 rather than assume. A
    ; fresh open always clears bit 4 REWIND: this window has just been
    ; staged, so the refiller owes it no re-stage.
    ld a, (ix+SMPB_FLAGS)
    and %11100011
    ld c, a
    ld a, (sfxWhole)
    or a
    jr z, .streaming
    ld a, c
    or %00001000                 ; COMPLETE: the whole file is resident
    ld (ix+SMPB_FLAGS), a
    ld a, (sfxNewHandle)         ; nothing more to read: release it
    call esx_fclose
    ld iy, (sfxCellPtr)
    ld (iy+SFXS_HANDLE), $FF
    ld a, (sfxOpenPart)
    ld (iy+SFXS_KPART), a
    ld a, (sfxOpenNum)
    ld (iy+SFXS_KEEP), a
    ld (ix+SMPB_KEEP), a         ; arm THIS CHANNEL's free rewind: with bit
                                 ; 3 COMPLETE just set above, a repeat
                                 ; trigger of this number on this channel
                                 ; costs zero card traffic (sfx_alloc's
                                 ; own test). The block copy is what the
                                 ; allocator reads - it runs on SFX_PAGE
                                 ; but is called from overlay1, which
                                 ; cannot see SFXS_KEEP
    or a
    ret
.streaming:
    ld a, c
    or %00000100                 ; STREAMING: the refiller owes blocks
    ld (ix+SMPB_FLAGS), a
    ; hand the refiller a virgin run cursor. Staging above went through
    ; esxDOS F_READ, not the run list, so the context's run address and
    ; block count mean nothing yet: SFXS_SEEK tells the first burst to
    ; seek the list to SFXS_STAGED before it opens a window.
    ; SFXS_DELIV/SFXS_FAILCNT are this stream's failure state (see
    ; aud_sfx_refill's header).
    ld (iy+SFXS_SEEK), 1
    ld (iy+SFXS_DELIV), 0
    ld (iy+SFXS_FAILCNT), 0
    ld a, (sfxOpenPart)
    ld (iy+SFXS_KPART), a
    ld a, (sfxOpenNum)
    ld (iy+SFXS_KEEP), a         ; handle + hot filemap stay open as this
    ld (ix+SMPB_KEEP), a         ; channel's cached stream (spec keep-open
                                 ; ruling), for the refiller, and the
                                 ; block copy tells the allocator which
                                 ; channel to prefer for a re-trigger of
                                 ; this number.
                                 ; NOT a free rewind: bit 3 COMPLETE is
                                 ; clear on this arm, and sfx_alloc's
                                 ; free-rewind test demands both. A repeat
                                 ; trigger of this number on this channel
                                 ; takes the CACHED REWIND instead
                                 ; (sfx_stream_rewind): the handle left
                                 ; held here and the hot filemap beside it
                                 ; are exactly what lets it skip F_OPEN,
                                 ; the chunk walk, DISK_FILEMAP and
                                 ; F_FSTAT and re-stage the window alone.
                                 ; A trigger of a DIFFERENT number re-runs
                                 ; the whole open, and the eviction at
                                 ; .fresh above closes this handle first,
                                 ; so re-opening leaks nothing.
    or a
    ret
.frag:
 IFDEF DEBUG
    ; inline marker, same idiom as h_sfx's unknown-sub-command block -
    ; the dbg_* helpers are resident, so they are as reachable from this
    ; page as they are from any overlay.
    ld b, 30
    ld c, 60
    call dbg_at
    ld hl, msgSfxFrag
    call dbg_puts
 ENDIF
.refusemap:
    ld a, AUD_PAGE_LO            ; a window page may still be in slot 6
    call data_map_page
.refuse:
    ld a, (sfxNewHandle)
    inc a
    jr z, .noclose
    dec a
    call esx_fclose
.noclose:
    ld iy, (sfxCellPtr)
    ld (iy+SFXS_HANDLE), $FF
    ld (iy+SFXS_KEEP), 0
    ld ix, (sfxChanPtr)
    ld (ix+SMPB_KEEP), 0         ; nothing cached on this channel
    ld a, (ix+SMPB_FLAGS)
    and %11100011                ; the refusal funnel is one of the two
    ld (ix+SMPB_FLAGS), a        ; cache invalidations: STREAMING,
                                 ; COMPLETE and REWIND all off (bit 5
                                 ; PINNED is the allocator's and stays)
    ld (ix+SMPB_DEPTH), 0
    ld (ix+SMPB_DEPTH+1), 0
    scf
    ret

; F_SEEK the handle this open is working with to absolute offset 0. Clone
; of the video player's vid_raw_seek0 - IXL is the seek-mode byte esxDOS
; reads; L is set belt-and-braces, matching that caller's posture.
; sfxNewHandle rather than the channel's own cell so this needs no live
; IY (see sfx_stream_open's header): from .fresh onward the two hold the
; same value, and every call site is past .fresh.
sfx_seek0:
    ld bc, 0
    ld de, 0
    ld l, 0
    ld ix, 0
    ld a, (sfxNewHandle)
    jp esx_fseek

 IFDEF DEBUG
msgSfxFrag: db "SFX FRAG?", 0
 ENDIF

; ---------------------------------------------------------------------
; sfx_stream_rewind - cached rewind of a STREAMED effect (owner ruling,
; SP18 item 7 Task 12 fix): a file that overflows the window used to
; pay the whole open ritual (F_OPEN, chunk walk, seeks, DISK_FILEMAP,
; F_FSTAT) on every re-trigger even though the channel still held its
; handle and hot filemap. This entry reuses both and pays only the
; window re-stage, rejoining the ordinary open at its staging loop -
; same code, not a copy.
;
; sfx_alloc gates entry: effect number matches the candidate channel's
; SMPB_KEEP, the channel is not COMPLETE (that has its own free rewind),
; and SFXS_HANDLE is not $FF. A held handle can only mean a cached
; STREAM on this channel (only .streaming leaves it held; COMPLETE and
; the refusal funnel both close it and write $FF), so the matching
; SMPB_KEEP guarantees the cached filemap belongs to the cached file;
; an evicted stream (refiller error path clears SMPB_KEEP) fails the
; number test and takes the full open instead. SFXS_FILEBLK and
; SFXS_DATAOFF are likewise still valid, so neither F_FSTAT nor the
; chunk walk needs re-running.
;
; Staging restarts at file offset 0 (blocks stage verbatim from 0; see
; sfx_stream_open), so sfx_seek0 is the correct seek and the consumer
; anchor rebuilds from SFXS_DATAOFF as on a fresh open.
;
; The caller must stop this channel and wait first (h_sfx calls
; sfx_stop_wait): the re-stage overwrites the window the pump reads,
; and the stop also clears STREAMING, shutting the refiller's gate
; until .streaming re-raises it after the last write.
;
; In:  A bit 0 = channel index (0 = channel 1). Slot 6 = AUD_PAGE_LO,
;      slot 7 = SFX_PAGE, mainline.
; Out: CF clear = window re-staged and STREAMING re-armed; the caller
;      files its normal start, and the refiller carries on from
;      SFXS_STAGED (SFXS_SEEK = 1 makes its first burst re-seek the run
;      cursor there through sfx_run_seek).
;      CF set = the re-stage failed. The refusal funnel has already
;      closed the handle and invalidated both keep cells, so THE CALLER
;      MUST RETRY THE FULL OPEN ONCE and only fall back to the AY effect
;      if that fails too - a card hiccup on the cached path must not cost
;      the effect. h_sfx implements exactly that retry shape.
; Corrupts everything.
sfx_stream_rewind:
    ld e, a
    call sfx_chan_block              ; IX = the channel A bit 0 names
    ld (sfxChanPtr), ix
    ld l, (ix+SMPB_STRM)
    ld h, (ix+SMPB_STRM+1)
    ld (sfxCellPtr), hl
    push hl
    pop iy
    ld a, (iy+SFXS_HANDLE)
    ld (sfxNewHandle), a             ; THE HELD HANDLE - no F_OPEN, and
                                     ; sfx_seek0 and the staging loop both
                                     ; read it from here, so they need no
                                     ; change at all
    ld a, (ix+SMPB_KEEP)
    ld (sfxOpenNum), a               ; the same number the tail re-writes
                                     ; into both keep cells
    ld a, (iy+SFXS_KPART)            ; same file, so the same part
    ld (sfxOpenPart), a
    ld hl, SFX_WIN_BYTES             ; a cached stream is over the window
    xor a                            ; by definition, so the stage length
                                     ; is the full window and sfxWhole is
                                     ; 0 - the .partial arm's own constants
    jp sfx_stream_open.setstage

; aud_ctc_params: DE = sample rate (validated AUD_RATE_MIN..MAX). Derives the
; CTC control word (audReqSmpCtrl) and time constant (audReqSmpTc) for the rate
; at the LIVE video-timing mode. The CTC input clock IS the FPGA system clock,
; 28-33 MHz (VGA0-6) by video mode (nextreg $11 bits 2:0), so a fixed constant
; would drift pitch across VGA modes - aud_clk16_tab holds clock/16 per mode (like
; em00k CTCAudio's table). Prescaler /16 for rate >= clk16>>8 (the PER-MODE
; crossover where the /16 TC would reach 256); else /256 (TC = (clk16>>4)/rate).
; TC is floored and clamped to 255 (the boundary rate that divides to 256 lands
; on 255, a <0.5% nudge); residual error is <= one TC step, largest at low rates
; on fast clocks (see the hardware checklist). Corrupts AF,BC,HL; preserves DE.
;
; MOVED HERE FROM OVERLAY1 (2026-08-10 fresh-TC ruling). Two callers: this
; page's own sfx_alloc (.hit, below - a plain same-page call, no hop needed)
; and overlay1's aud_load_wav, which reaches it through the resident
; sfx_page_call trampoline exactly as it reaches sfx_stream_open. Moving
; here rather than duplicating kept ONE derivation: overlay1 was the
; tightest code pool this sub-project touches and this page has thousands
; of bytes free, and a rewind re-commit runs with SFX_PAGE already mapped
; in slot 7 (sfx_alloc's own precondition), so a nested hop back out to
; overlay1 just to reach this would have been the ugly option.
aud_ctc_params:
    NRGET NR_VIDEO_TIMING       ; A = nextreg $11; DE (rate) untouched
    and $07                     ; video timing mode 0-6 (7 unreachable - a write
                                 ; of 7 to NR $11 stores 0 on core 3.02.04)
    ld l, a
    add a, a
    add a, l                    ; A = mode * 3 (3 bytes per clk16 entry)
    ld hl, aud_clk16_tab
    add hl, a                   ; Z80N: HL -> clk16[mode] (24-bit little-endian)
    ld a, (hl)                  ; byte0 (low)
    inc hl
    ld b, (hl)                  ; byte1 (mid)
    inc hl
    ld c, (hl)                  ; byte2 (high) -> C = dividend high
    ld h, b
    ld l, a                     ; HL = clk16 low 16 bits; C:HL = clk16 (24-bit)
    ; per-mode crossover = clk16 >> 8 (the rate at which the /16 TC reaches 256).
    ; A fixed constant only holds for VGA0; on faster clocks (28-33 MHz, VGA0-6)
    ; a 6836 crossover would leave a band where /16 TC overflows 255 and clamps
    ; sharply (+18% on VGA6). clk16 is in C:HL, so clk16 >> 8 = C:H.
    push hl                     ; protect clk16 low word (restored after the test)
    ld l, h
    ld h, c                     ; HL = C:H = clk16 >> 8 = crossover
    or a
    sbc hl, de                  ; crossover - rate: CF (borrow) when rate > crossover
    pop hl                      ; restore clk16 low16 (C:HL = clk16 again)
    jr c, .p16                  ; rate > crossover -> /16
    jr z, .p16                  ; rate == crossover -> /16 (TC 256 -> clamps to 255)
    ld a, AUD_CTC_CW256         ; /256: control word + dividend = clk16 >> 4
    ld (audReqSmpCtrl), a
    ld b, 4                     ; clk16 >> 4 (24-bit C:HL); B is re-seeded at .divide
.sh4:
    srl c
    rr h
    rr l
    djnz .sh4
    jr .divide
.p16:
    ld a, AUD_CTC_CW16
    ld (audReqSmpCtrl), a
.divide:
    ; TC = C:HL / DE (floor, clamp 255). 24-bit repeated subtraction, B counts.
    ld b, 0
.sub:
    or a
    sbc hl, de
    jr nc, .ok
    dec c
    bit 7, c                    ; borrowed past zero: dividend exhausted
    jr nz, .done
.ok:
    inc b
    jr nz, .sub
    ld b, 255                   ; 256 rounds (rate 6836 only): clamp to 255
.done:
    ld a, b
    ld (audReqSmpTc), a
    ret

; clock/16 per video-timing mode (nextreg $11 bits 2:0), 24-bit little-endian.
; System clock from the Next hardware / em00k CTCAudio table; /16 folds the
; prescaler in so the /16-prescaler divide is a plain clk16/rate (and /256 is
; clk16>>4 / rate). VGA1/VGA2 clocks are non-integer/16 - floored here, matching
; em00k's own inexact entries for those two modes.
aud_clk16_tab:
    db $F0,$B3,$1A              ; VGA0 28000000/16 = 1750000
    db $72,$3F,$1B              ; VGA1 28571429/16 = 1785714
    db $6D,$19,$1C              ; VGA2 29464286/16 = 1841517
    db $38,$9C,$1C              ; VGA3 30000000/16 = 1875000
    db $8C,$90,$1D              ; VGA4 31000000/16 = 1937500
    db $80,$84,$1E              ; VGA5 32000000/16 = 2000000
    db $A4,$78,$1F              ; VGA6 33000000/16 = 2062500
    db $CC,$BF,$19              ; index 7: HDMI 27000000/16 = 1687500 - a write
                                 ; of 7 to NR $11 stores 0 on core 3.02.04, so
                                 ; this entry is unreachable

; ---------------------------------------------------------------------
; sfx_mode_decide: IX = channel block, A = channel index, DE = rate (unused).
; SMPB_FLAGS bit 7 PAIR = STEREO or pan off centre. A flip on an ACTIVE
; channel files its stop first; bit 7 set/res in place (the ISR writes FLAGS).
; Tables rebuilt when the mode differs from sfxTabMode. Corrupts all but IX, IY.
sfx_mode_decide:
    ld e, a
    ld d, 0                      ; DE = channel index
    ld c, d                      ; C = 0 BYTE
    ld hl, sfxPan
    add hl, de
    ld a, (hl)
    cp 128
    jr nz, .pair                 ; pan off centre
    bit 6, (ix+SMPB_FLAGS)
    jr z, .cmp                   ; mono file, centred
.pair:
    inc c                        ; C = 1 PAIR
.cmp:
    ld a, (ix+SMPB_FLAGS)
    rlca
    and 1                        ; A = current bit 7
    cp c
    jr z, .tab
    bit 0, (ix+SMPB_FLAGS)
    jr z, .flip                  ; idle: CTC off, already stopped
    ld hl, audRequest
    ld a, e
    or a
    jr z, .stop                  ; channel 1
    ld hl, audRequest2
    set 2, (hl)                  ; channel 2's stop
    jr .flip
.stop:
    set 7, (hl)                  ; channel 1's stop
.flip:
    bit 0, c
    jr z, .byte
    set 7, (ix+SMPB_FLAGS)
    jr .tab
.byte:
    res 7, (ix+SMPB_FLAGS)
.tab:
    ld hl, sfxTabMode
    add hl, de
    ld a, c
    cp (hl)
    ret z                        ; built for this mode already
    ld (hl), a                   ; store first: sfx_tab_build reads it
    ld a, e
    jp sfx_tab_build

; ---------------------------------------------------------------------
; sfx_level_set: A = 0-3 (vol1 vol2 pan1 pan2), B = value. Stores it, then
; rebuilds that channel's tables unless no decide has run yet (mode $FF).
; Corrupts all but IX, IY.
sfx_level_set:
    ld e, a
    ld d, 0
    ld hl, sfxVol
    cp 2
    jr c, .st
    ld hl, sfxPan - 2
.st:
    add hl, de
    ld (hl), b
    ld a, e
    and 1
    jr sfx_level_chan

; sfx_level_reset: vol 255, pan 128 on both channels, tables rebuilt.
; Corrupts all but IX, IY.
sfx_level_reset:
    ld hl, sfxVol
    ld a, 255
    ld (hl), a
    inc hl
    ld (hl), a
    ld hl, sfxPan
    ld a, 128
    ld (hl), a
    inc hl
    ld (hl), a
    ld a, 1
    call sfx_level_chan
    xor a
; A = channel 0/1: build its tables if a decide has run (mode != $FF).
sfx_level_chan:
    ld e, a
    ld d, 0
    ld hl, sfxTabMode
    add hl, de
    ld a, (hl)
    inc a
    ret z                        ; never decided: the first decide builds
    ld a, e
    jp sfx_tab_build

; ---------------------------------------------------------------------
; Level tables. sfx_tab_build: rebuild channel A's tables (A = 0/1) from
; sfxVol/sfxPan/sfxTabMode (this page only) and set resident sfxTabOn[A].
; t[s] = (s*v)>>8 + 128 - ((128*v)>>8): t[128] = 128 at every level.
; A pan factor of 255 gives v = vol, and v = 255 is the exact identity.
; Tables first, flag last. Corrupts all but IX, IY.
sfx_tab_build:
    ld e, a
    ld d, 0                      ; DE = channel index
    ld hl, sfxVol
    add hl, de
    ld b, (hl)                   ; B = vol
    ld hl, sfxPan
    add hl, de
    ld c, (hl)                   ; C = pan
    ld hl, sfxTabMode
    add hl, de
    ld a, (hl)                   ; A = 1 PAIR (TL+TR), 0 BYTE (TM)
    push de
    push af
    ld a, e
    add a, a
    add a, SFX_TAB1_L >> 8
    ld h, a                      ; H = TL/TM page, TR = H+1
    pop af
    push af
    or a
    jr nz, .pair
    ld a, b                      ; BYTE: v = vol, pan ignored
    call sfx_tab_fill
    jr .flag
.pair:
    ld a, c
    cp 129
    ld a, b                      ; pan <= 128: panL = 255, vL = vol exactly
    jr c, .pl
    ld a, c
    cpl
    add a, a                     ; else panL = 2*(255-pan)
    ld d, b
    ld e, a
    mul d, e
    ld a, d                      ; vL = (vol*panL)>>8
.pl:
    call sfx_tab_fill
    inc h
    ld a, c
    cp 128
    ld a, b                      ; pan >= 128: panR = 255, vR = vol exactly
    jr nc, .pr
    ld a, c
    add a, a                     ; else panR = 2*pan
    ld d, b
    ld e, a
    mul d, e
    ld a, d                      ; vR = (vol*panR)>>8
.pr:
    call sfx_tab_fill
.flag:
    pop af                       ; A = mode
    pop de                       ; DE = channel index
    inc b
    jr nz, .on                   ; vol < 255
    or a
    jr z, .set                   ; BYTE at full volume: identity, A = 0
    ld a, c
    sub 128
    jr z, .set                   ; PAIR centred at full volume: A = 0
.on:
    ld a, 1
.set:
    ld hl, sfxTabOn
    add hl, de
    ld (hl), a
    ret

; One 256-byte table at H:00 for level A. (128*v)>>8 is v>>1. v = 255
; writes the identity (the formula would give t[0] = 1).
; Corrupts AF, DE, L; preserves BC, H.
sfx_tab_fill:
    ld l, 0
    cp 255
    jr z, .id
    push bc
    ld c, a                      ; C = v
    srl a
    neg
    add a, 128
    ld b, a                      ; B = 128 - ((128*v)>>8)
.lp:
    ld d, l
    ld e, c
    mul d, e                     ; D = (s*v)>>8
    ld a, d
    add a, b
    ld (hl), a
    inc l
    jr nz, .lp
    pop bc
    ret
.id:
    ld (hl), l                   ; t[s] = s
    inc l
    jr nz, .id
    ret

; ---------------------------------------------------------------------
; sfx_cp_fill: aud_smp_copy's hop (page 48 in slot 6, this page in slot 7).
; BYTE + identity tables returns at once; else fills via smpCp* with smpCpTo = 0.
; In: IX = channel block, B = DEBUG underrun marker. Corrupts all but IX, IY.
sfx_cp_fill:
 IFDEF DEBUG
    ld a, b
    ld (sfxCpUnd), a
    ld hl, (smpCpTo)
    ld (sfxCpTo0), hl            ; toFill before this page's clamps
 ENDIF
    push ix
    pop hl
    ld de, sfxChan1
    or a
    sbc hl, de
    ld a, 1
    jr z, .chan                  ; IX = sfxChan1: channel index 1
    xor a
.chan:
    ld (sfxCpChan), a
    ld hl, sfxTabOn
    add hl, a
    ld c, (hl)                   ; C = 1 tables on, 0 identity
    xor a
    ld (sfxCpX2), a
    ld a, (ix+SMPB_FLAGS)
    add a, a                     ; CF = PAIR, S = STEREO
    jr c, .pair
    ld hl, sfx_xfer_byte
    dec c
    jr z, .go                    ; BYTE, levels on: no clamp changes
 IFDEF DEBUG
    call sfx_cp_und
 ENDIF
    ret                          ; BYTE identity: page 48's LDIR loop
.pair:
    jp m, .stereo
    ld a, 1
    ld (sfxCpX2), a              ; mono-expand
    ld a, (ix+SMPB_RINGM)
    inc a
    ld h, a
    ld l, 0
    srl h
    rr l                         ; HALVED 1: seed = ring / 2
    ld de, (smpCpTo)
    call aud_min16
    ld (smpCpTo), hl
    call sfx_cp_free
    srl h
    rr l                         ; HALVED 2: (free-1) >> 1 source bytes
    ld de, sfx_xfer_expand
    jr .bp
.stereo:
    call sfx_cp_free
    res 0, l                     ; free-1 rounded down to a pair
    ld de, sfx_xfer_copy
    dec c
    jr nz, .bp                   ; identity: pairs copied verbatim
    ld de, sfx_xfer_pair
.bp:
    push de
    ld de, (smpCpTo)
    call aud_min16
    ld (smpCpTo), hl
    pop hl
.go:
    ld (.xcall+1), hl            ; this copy's transfer body
 IFDEF DEBUG
    call sfx_cp_und
 ENDIF
.fill:
    ld hl, (smpCpTo)
    ld a, h
    or l
    jp z, .done
    ld hl, (smpCpRemLo)
    ld a, (smpCpRemHi)
    or h
    or l
    jr nz, .seg
    ld a, (smpCpLoop)
    or a
    jp z, .done                  ; play-once drained
    call aud_smp_anchor          ; loop: rewind to the payload start
    ld (smpCpIdx), a
    ld (smpCpOff), hl
    call aud_smp_rewind_depth
    ld hl, (smpCpLen)
    ld (smpCpRemLo), hl
    ld a, (smpCpLenHi)
    ld (smpCpRemHi), a
    jr .fill
.seg:
    ; seg = min(toFill, srcRoom, dstRoom, remain), in source bytes
    ld hl, $2000
    ld de, (smpCpOff)
    or a
    sbc hl, de                   ; srcRoom
    ld de, (smpCpTo)
    call aud_min16
    push hl
    ld a, (ix+SMPB_RINGM)
    inc a
    ld h, a
    ld l, 0
    ld de, (smpCpDst)
    or a
    sbc hl, de                   ; dstRoom in ring bytes
    ld a, (sfxCpX2)
    or a
    jr z, .room
    srl h
    rr l                         ; HALVED 3: dstRoom >> 1 source bytes
.room:
    pop de
    call aud_min16
    ld a, (smpCpRemHi)
    or a
    jr nz, .segok
    ld de, (smpCpRemLo)
    call aud_min16
.segok:
    bit 6, (ix+SMPB_FLAGS)
    jr z, .segpair
    res 0, l                     ; stereo: whole pairs only (odd-offset guard)
    ld a, h
    or l
    jp z, .done                  ; no whole pair: end this copy, never BC = 0
.segpair:
    ld (smpCpSeg), hl
    ld b, h
    ld c, l                      ; BC = seg (>= 1)
    ld h, (ix+SMPB_RINGH)
    ld l, 0
    ld de, (smpCpDst)
    add hl, de
    ex de, hl                    ; DE = ring dest
    ld l, (ix+SMPB_WINTAB)
    ld h, (ix+SMPB_WINTAB+1)
    ld a, (smpCpIdx)
    add hl, a
    ld a, (sfxCpChan)
    ex af, af'                   ; A' = channel index
    ld a, (hl)                   ; A = source window page
    ld hl, (smpCpOff)            ; HL = source offset
.xcall:
    call sfx_xfer_byte           ; target patched at .go
    ; slot 6 is page 48 again: advance off (DEPTH debit, page roll),
    ; dstOff, toFill and remain exactly as aud_smp_copy does
    ld hl, (smpCpOff)
    ld a, h
    srl a
    ld (smpCpBlk), a
    ld de, (smpCpSeg)
    add hl, de
    ld (smpCpOff), hl
    ld a, h
    srl a
    ld hl, smpCpBlk
    sub (hl)                     ; 512-byte boundaries crossed
    call nz, aud_smp_debit
    ld hl, (smpCpOff)
    ld a, h
    cp $20
    jr c, .noroll
    sub $20
    ld h, a
    ld (smpCpOff), hl
    ld a, (smpCpIdx)
    inc a
    cp SFX_WIN_PAGES
    jr c, .idxok
    xor a
.idxok:
    ld (smpCpIdx), a
.noroll:
    ld bc, (smpCpSeg)
    ld hl, (smpCpDst)
    add hl, bc
    ld a, (sfxCpX2)
    or a
    jr z, .adv
    add hl, bc                   ; mono-expand: ring advances 2 x seg
.adv:
    ld a, h
    and (ix+SMPB_RINGM)          ; ring end -> 0; clears CF
    ld h, a
    ld (smpCpDst), hl
    ld hl, (smpCpTo)
    sbc hl, bc
    ld (smpCpTo), hl
    ld hl, (smpCpRemLo)
    or a
    sbc hl, bc
    ld (smpCpRemLo), hl
    ld a, (smpCpRemHi)
    sbc a, 0
    ld (smpCpRemHi), a
    jp .fill
.done:
    ; play-once drained in PAIR mode: silence pair at W (the tick pads W)
    ld a, (smpCpLoop)
    or a
    jr nz, .zero
    ld hl, (smpCpRemLo)
    ld a, (smpCpRemHi)
    or h
    or l
    jr nz, .zero
    bit 7, (ix+SMPB_FLAGS)
    jr z, .zero
    ld h, (ix+SMPB_RINGH)
    ld l, 0
    ld de, (smpCpDst)
    add hl, de
    ld (hl), DAC_SILENCE
    inc l                        ; W even: the pair shares one 256 page
    ld (hl), DAC_SILENCE
.zero:
    ld hl, 0
    ld (smpCpTo), hl             ; page 48 skips its loop to .filldone
    ret

; HL = free-1 for IX's ring: (ring-1) - ((W-P) mod ring). Corrupts AF, DE.
sfx_cp_free:
    ld l, (ix+SMPB_W)
    ld h, (ix+SMPB_W+1)
    ld e, (ix+SMPB_P)
    ld d, (ix+SMPB_P+1)
    or a
    sbc hl, de
    ld a, h
    and (ix+SMPB_RINGM)
    ld h, a
    ex de, hl                    ; DE = occupied
    ld h, (ix+SMPB_RINGM)
    ld l, $FF                    ; HL = ring-1
    or a
    sbc hl, de
    ret

 IFDEF DEBUG
; Count an underrun when page 48's frontier clamp bound (marker) and
; no clamp here cut toFill further. Corrupts AF, DE, HL.
sfx_cp_und:
    ld a, (sfxCpUnd)
    or a
    ret z
    ld hl, (sfxCpTo0)
    ld de, (smpCpTo)
    sbc hl, de                   ; CF clear from the or
    ret nz
    ld a, (sfxCpChan)
    add a, a
    ld hl, sfxUnderrun0
    add hl, a
    inc (hl)
    ret nz
    inc hl
    inc (hl)
    ret
 ENDIF

; ---------------------------------------------------------------------
; Transfer bodies. In: A = source window page, HL = offset in it
; (0-$1FFF), DE = ring dest, BC = source bytes (>= 1), A' = channel index.
; The source is read through slot 6, so nothing on page 48 is reachable
; until sfx_xp_done maps it back. Corrupts all but IX, IY.

; BYTE mode: ring[w] = TM[src]. Unrolled x2, odd count enters mid-pair.
sfx_xfer_byte:
    nextreg NR_MMU6, a
    inc bc
    srl b
    rr c                         ; BC = ceil(n/2), CF clear when n is odd
    push af
    call sfx_xp_setup
    pop af
    jr c, .lp
    exx
    jr .odd
.lp:
    exx
    ld a, (de)
    ld l, a
    ld a, (hl)
    ld (bc), a
    inc de
    inc bc
.odd:
    ld a, (de)
    ld l, a
    ld a, (hl)
    ld (bc), a
    inc de
    inc bc
    exx
    djnz .lp
    dec c
    jr nz, .lp
    jr sfx_xp_done

; PAIR stereo: ring[w], ring[w+1] = TL[src0], TR[src1]. BC even.
sfx_xfer_pair:
    nextreg NR_MMU6, a
    srl b
    rr c                         ; BC = pairs
    call sfx_xp_setup
.lp:
    exx
    ld a, (de)
    ld l, a
    ld a, (hl)
    ld (bc), a                   ; L
    inc e                        ; offset even: src0/src1 share a 256 page
    inc c                        ; ring dest even
    inc h
    ld a, (de)
    ld l, a
    ld a, (hl)
    dec h
    ld (bc), a                   ; R
    inc de
    inc bc
    exx
    djnz .lp
    dec c
    jr nz, .lp
    jr sfx_xp_done

; PAIR mono: ring[w], ring[w+1] = TL[src], TR[src]; 2 ring bytes per source.
sfx_xfer_expand:
    nextreg NR_MMU6, a
    call sfx_xp_setup
.lp:
    exx
    ld a, (de)
    ld l, a
    ld a, (hl)
    ld (bc), a                   ; L
    inc c                        ; ring dest even
    inc h
    ld a, (hl)
    dec h
    ld (bc), a                   ; R
    inc bc
    inc de
    exx
    djnz .lp
    dec c
    jr nz, .lp
    ; fall through

; Shared exit: back to the main set as entered, page 48 back in slot 6.
sfx_xp_done:
    exx
    nextreg NR_MMU6, AUD_PAGE_LO
    ret

; PAIR stereo, identity tables: pairs copied verbatim.
sfx_xfer_copy:
    nextreg NR_MMU6, a
    ld a, h
    or DATA_WINDOW >> 8
    ld h, a
    ldir
    nextreg NR_MMU6, AUD_PAGE_LO
    ret

; Body setup. In: HL = offset, DE = ring dest, BC = loop passes (>= 1),
; A' = channel index. Out, with the counter set active (B = first pass,
; 0 = 256; C = passes left): main set DE = $C000+offset, BC = ring dest,
; H = TL/TM page.
sfx_xp_setup:
    push bc
    exx
    pop bc
    ld d, c
    dec bc
    inc b
    ld c, b                      ; C' = outer passes
    ld b, d                      ; B' = first pass
    exx
    ld b, d
    ld c, e                      ; BC = ring dest
    ld a, h
    or DATA_WINDOW >> 8
    ld d, a
    ld e, l                      ; DE = source
    ex af, af'
    add a, a
    add a, SFX_TAB1_L >> 8
    ld h, a                      ; H = TL page, TR = H+1
    exx                          ; counter set active for the loop's exx
    ret

; ---------------------------------------------------------------------
; Channel allocator: serves every channel decision the SFX condact
; makes (auto-allocate for subs 1/2, pin/unpin for 11-16/5). Lives here
; rather than overlay1 for space; reached via sfx_page_call (main.asm)
; since overlay1 and this page share the slot-7 window.
;
; In:  A = request. 0 = auto-allocate, 1 = pin channel 1, 2 = pin
;          channel 2, 3 = unpin channel 1, 4 = unpin channel 2,
;          5 = unpin both.
;      B = effect number (1-254), for the play requests.
; Out: CF set   = the trigger is DROPPED. Both channels are pinned by
;                 the other subs and auto-allocation may not touch
;                 either, so there is nowhere to put this effect. A
;                 DEBUG marker says so; the condact is a no-op.
;      CF clear = allocated (or unpinned). A bit 0 = the channel index
;                 (0 = channel 1, 1 = channel 2), plus at most one of:
;                 bit 7 = FREE REWIND - that channel's window already
;                   holds this exact effect WHOLE (COMPLETE). No card
;                   traffic at all: the caller must NOT call
;                   aud_load_wav, it just files the start.
;                 bit 6 = CACHED REWIND - that channel is still holding
;                   the handle and hot filemap of this exact STREAMED
;                   file. The caller calls sfx_stream_rewind instead of
;                   aud_load_wav: no F_OPEN, no chunk walk, no
;                   DISK_FILEMAP, no F_FSTAT, only the window re-stage.
;                 On BOTH of those the shared audReqSmp* start parameters
;                 have already been re-committed here from the channel's
;                 own latches. Neither bit set = the ordinary full open.
; Preserves B. Corrupts AF, C, DE, HL, IX.
; Preconditions: slot 6 = AUD_PAGE_LO, slot 7 = SFX_PAGE, mainline
; context (does not halt; on a mode flip of an active channel .hit files
; a stop bit, which aud_tick consumes before the start in the same tick).
;
; Decision order: explicit (11-14) always takes the named channel and
; sets its pin. Auto (1/2) prefers, in order: (a) an unpinned channel
; already caching this effect, (b) an idle unpinned channel (a pin is
; a reservation, skipped even when idle), (c) steal an unpinned active
; channel - one-shot before loop, oldest SMPB_STAMP on a tie - or
; (d) drop with a DEBUG marker. Channel 1 wins ties in (a)/(b).
; Stealing files nothing here: the caller stops the victim through
; aud_load_wav and waits before staging, so stop and new start land in
; different frames.
sfx_alloc:
    ld c, b                          ; C = effect number; B is the
                                     ; caller's and must survive (its AY
                                     ; fallback still needs it)
    cp 3
    jp nc, .unpin
    or a
    jp nz, .explicit
    ; ---- (a) a channel that already caches this number ---------------
    ld hl, .cached
    call .both
    jp z, .take
    ; ---- (b) an idle, unpinned channel -------------------------------
    ld hl, .idle
    call .both
    jp z, .take
    ; ---- (c) steal ---------------------------------------------------
    ld d, 0                          ; D = the stealable mask
    ld ix, sfxChan0
    call .victim
    jr nz, .nv0
    inc d
.nv0:
    ld ix, sfxChan1
    call .victim
    jr nz, .nv1
    set 1, d
.nv1:
    ld a, d
    dec a
    jr z, .take0                     ; mask 1: only channel 1
    dec a
    jr z, .take1                     ; mask 2: only channel 2
    dec a
    jp nz, .drop                     ; mask 0: both pinned - dropped
    ; both stealable: a one-shot goes before a loop
    ld a, (sfxChan0+SMPB_FLAGS)
    and %00000010
    ld e, a
    ld a, (sfxChan1+SMPB_FLAGS)
    and %00000010
    cp e
    jr z, .oldest
    or a
    jr z, .take1                     ; channel 2 is the one-shot
    jr .take0
.oldest:
    ; age = frameCounter - stamp, unsigned, so the 16-bit wrap is
    ; handled by the subtraction itself. Bigger age = older = victim.
    ld hl, (frameCounter)
    ld de, (sfxChan0+SMPB_STAMP)
    or a
    sbc hl, de
    push hl
    ld hl, (frameCounter)
    ld de, (sfxChan1+SMPB_STAMP)
    or a
    sbc hl, de
    pop de                           ; DE = channel 1's age
    or a
    sbc hl, de                       ; channel 2's age - channel 1's
    jr c, .take0                     ; channel 2 is the younger, so
                                     ; channel 1 is the older victim
.take1:
    ld ix, sfxChan1
    ld e, 1
    jr .take
.take0:
    ld ix, sfxChan0
    ld e, 0
    jr .take
    ; ---- explicit pin (subs 11-14) -----------------------------------
.explicit:
    dec a                            ; 0 = channel 1, 1 = channel 2
    ld e, a
    call sfx_chan_block
.expin:
    set 5, (ix+SMPB_FLAGS)           ; the reservation. An explicit pin
                                     ; always takes its channel, so there
                                     ; is nothing to test first
    ; ---- commit: IX = the chosen block, E = its index ----------------
    ; Three outcomes, cheapest first. The number must match either way -
    ; a different effect always takes the full open, which evicts.
.take:
    ld a, (ix+SMPB_KEEP)
    cp c
    jr nz, .fresh
    ; Cached in another part: that part's PARTn\ file may differ, so a
    ; game trigger re-opens. A video resume (sfxTagSkip) keeps its loop.
    ld a, (sfxTagSkip)
    or a
    jr nz, .tagok
    ld l, (ix+SMPB_STRM)
    ld h, (ix+SMPB_STRM+1)
    ld a, SFXS_KPART
    add hl, a                        ; Z80N
    ld a, (curPart)
    cp (hl)
    jr nz, .fresh
.tagok:
    ld a, (ix+SMPB_FLAGS)
    and %00001000                    ; COMPLETE: the whole effect is
    ld a, $80                        ; already in this channel's window -
    jr nz, .hit                      ; a FREE REWIND, no card traffic
    ; not COMPLETE, but the number matches: this channel may still be
    ; holding the handle and hot filemap of that same file from a
    ; STREAMING open. SFXS_HANDLE is $FF unless it is (the COMPLETE arm
    ; and the refusal funnel both write $FF), so one test settles it -
    ; the full validity argument is at sfx_stream_rewind's header.
    ld l, (ix+SMPB_STRM)
    ld h, (ix+SMPB_STRM+1)
    ld a, (hl)                       ; SFXS_HANDLE is offset 0
    inc a
    jr z, .fresh                     ; $FF: nothing held, full open
    ld a, $40                        ; a CACHED REWIND: re-stage only
.hit:
    ld d, a                          ; the verdict bit survives the call
                                     ; and the parameter copy below
    ; Reached by BOTH rewind verdicts, and both need this. The audReqSmp*
    ; start parameters are SHARED by the two channels (aud_tick's header
    ; states the limitation), so the values standing in them may be the
    ; OTHER channel's last load. aud_load_wav is what would ordinarily
    ; re-commit them, and neither rewind goes through it - the free one
    ; touches nothing at all, the cached one enters the staging tail past
    ; the point where aud_ctc_params would have run. So re-commit here -
    ; but from this channel's OWN RATE (SMPB_RATE, aud_smp_start's own
    ; latch), re-derived through aud_ctc_params against the LIVE video
    ; mode, not by replaying the SMPB_CTCCTRL/CTCTC snapshot the effect's
    ; last start left behind (owner ruling 2026-08-10): a video-mode
    ; change between two triggers of the same effect must not replay at
    ; the old pitch. aud_ctc_params corrupts AF,BC,HL and preserves DE -
    ; B is the caller's effect number (sfx_alloc's own contract preserves
    ; it) and D/E are this verdict and the channel index, both still
    ; needed below, so all three are banked across the call.
    push bc
    push de
    ld e, (ix+SMPB_RATE)
    ld d, (ix+SMPB_RATE+1)
    call aud_ctc_params               ; sets audReqSmpCtrl + audReqSmpTc
    ld (audReqSmpRate), de            ; close the SAME round trip SMPB_LEN
                                       ; closes 3 lines below: aud_smp_start
                                       ; latches the MAILBOX's rate into
                                       ; SMPB_RATE unconditionally on every
                                       ; start (its own tail, symmetric with
                                       ; Ctrl/Tc), so leaving the mailbox
                                       ; holding a DIFFERENT channel's rate
                                       ; here would corrupt THIS channel's
                                       ; SMPB_RATE on the very start this
                                       ; re-commit is about to cause - DE
                                       ; still holds this channel's own rate
                                       ; (aud_ctc_params preserves DE)
    pop hl
    push hl
    ld a, l                          ; A = channel index (banked E)
    call sfx_mode_decide             ; DE = rate; corrupts all but IX, IY
    pop de
    pop bc
    ld a, (ix+SMPB_LEN)
    ld (audReqSmpLen), a
    ld a, (ix+SMPB_LEN+1)
    ld (audReqSmpLen+1), a
    ld a, (ix+SMPB_LEN+2)
    ld (audReqSmpLenHi), a
    ld a, d                          ; $80 free rewind / $40 cached rewind
    or e                             ; also clears CF
    ret
.fresh:
    ld a, e                          ; A = index, CF clear (ld sets none,
    or a                             ; but be explicit - the caller reads
    ret                              ; CF as the drop verdict)
.drop:
 IFDEF DEBUG
    ; inline marker, same idiom as .frag above and h_sfx's unknown
    ; sub-command block. B is the caller's effect number and is clobbered
    ; here, which is safe on exactly this path: a dropped trigger returns
    ; from h_sfx without reading it again.
    ld b, 30
    ld c, 50
    call dbg_at
    ld hl, msgSfxBusy
    call dbg_puts
 ENDIF
    scf
    ret
    ; ---- pin release (subs 15/16 and 5) ------------------------------
.unpin:
    sub 2                            ; 1 = channel 1, 2 = channel 2,
    ld e, a                          ; 3 = both
    bit 0, e
    jr z, .unp2
    ld hl, sfxChan0+SMPB_FLAGS
    res 5, (hl)
.unp2:
    bit 1, e
    jr z, .unpd
    ld hl, sfxChan1+SMPB_FLAGS
    res 5, (hl)
.unpd:
    or a                             ; A is the non-zero mask, so this
    ret                              ; clears CF: not a drop
; Z = this channel caches effect C and is not pinned. SMPB_KEEP 0 means
; "nothing cached" and effect numbers start at 1, so no special case.
.cached:
    ld a, (ix+SMPB_FLAGS)
    and %00100000
    ret nz
    ld a, (ix+SMPB_KEEP)
    cp c
    ret
; Z = this channel is ACTIVE and not pinned (a stealable victim).
.victim:
    call .idle
    dec a
    ret
; Z = this channel is idle and not pinned.
.idle:
    ld a, (ix+SMPB_FLAGS)
    and %00100001
    ret
; HL = predicate (.cached / .idle). Probe channel 1 (E = 0) then channel 2
; (E = 1). Out: Z with IX/E = the hit; NZ = neither. Corrupts AF, E, IX.
.both:
    ld ix, sfxChan0
    ld e, 0
    call .jphl
    ret z
    ld ix, sfxChan1
    inc e
.jphl:
    jp (hl)                     ; second probe: the predicate's ret returns to the site

 IFDEF DEBUG
msgSfxBusy: db "SFX BUSY?", 0
 ENDIF

; ---------------------------------------------------------------------
; sfx_vid_resume - video auto-resume (owner ruling, 2026-08-10): a
; LOOPING sampled effect restarts by itself when a cutscene ends, a
; one-shot stays stopped. video.asm captures which channels were
; looping before its teardown clears bits 0/1 and hops here with the
; mask.
;
; Restart is the ordinary re-trigger ladder: the allocator re-commits
; this channel's start parameters, a COMPLETE window rewinds free and
; a cached STREAM re-stages via sfx_stream_rewind - same as h_sfx's
; repeat-trigger path.
;
; One channel per tick: sfx_alloc derives Ctrl/Tc via aud_ctc_params
; into audReqSmpRate/Ctrl/Tc/Len/LenHi, which are shared across
; channels (aud_tick's header), so a second alloc before the first
; start is consumed would corrupt it. h_sfx's own .pend drain keeps
; the two restarts in different ticks.
;
; The pin is restored to its pre-video state (SMPB_FLAGS bit 5): not
; pinned before stays not pinned, pinned before stays pinned.
;
; A cached STREAM whose re-stage fails is left stopped rather than
; retried here (aud_load_wav is overlay1 code and overlay1 shares this
; page's slot-7 window); the cache is already invalidated, so the next
; trigger of that number takes a full open.
;
; In:  D = mask, bit 0 = channel 1, bit 1 = channel 2 - the channels that
;      were ACTIVE and LOOPING when vid_run captured them. Mainline,
;      interrupts on, slot 7 = SFX_PAGE (video.asm's .restore_tail hopped
;      here), any slot 6, card free.
; Out: plain ret - to the condact dispatcher, in the video's place.
;      Corrupts everything.
; ---------------------------------------------------------------------
sfx_vid_resume:
    ld a, (audEnable)
    or a
    ret z                            ; the tick is frozen: a start would
                                     ; never be consumed and the drain
                                     ; below would never end
    ld a, d
    ld (sfxResMask), a               ; sfx_alloc corrupts DE
    call data_save
    ld a, AUD_PAGE_LO                ; channel 1's block and both window
    call data_map_page               ; descriptors are page-48 data
    ld a, (sfxResMask)
    rrca                             ; channel 1's bit -> CF
    ld e, 0                          ; (ld writes no flag)
    call c, .chan
    ld a, (sfxResMask)
    rrca
    rrca                             ; channel 2's bit -> CF
    ld e, 1
    call c, .chan
    jp data_restore

; One channel. E = channel index (0 = channel 1), preserved.
.chan:
    call sfx_chan_block                      ; IX = this channel's block
    ld b, (ix+SMPB_KEEP)             ; the number its window holds
    ld a, b
    or a
    ret z                            ; nothing cached (a refiller error
                                     ; eviction clears it): nothing to
                                     ; resume
    ld a, (ix+SMPB_FLAGS)
    and %00100000
    ld (sfxResPin), a                ; the pin, as the video found it
    ; drain a start not yet consumed before sfx_alloc re-commits the
    ; shared parameter cells (the one-channel-per-tick rule above)
.pend:
    ld a, (audRequest)
    and %01000000
    ld c, a
    ld a, (audRequest2)
    and %00001000
    or c
    jr z, .go
    halt
    jr .pend
.go:
    ld a, 1
    ld (audReqSmpLoop), a            ; a resume is always a loop resume
    ld (sfxTagSkip), a               ; resume the loop even across a part switch
    ld a, e
    inc a                            ; request 1/2: THIS channel, named -
    push de                          ; auto-allocation could pick the
    call sfx_alloc                   ; other one, or the same one twice
    pop de
    ld c, a                          ; bit 7 free rewind / bit 6 cached
    xor a
    ld (sfxTagSkip), a
    call sfx_chan_block
    ld a, (sfxResPin)
    or a
    jr nz, .pinned
    res 5, (ix+SMPB_FLAGS)
.pinned:
    bit 7, c
    jr nz, .file                     ; COMPLETE: free rewind, no card
    bit 6, c
    ret z                            ; neither: the cache is gone and the
                                     ; full open is out of reach (header)
    ld a, e                          ; a cached STREAM: re-stage the
    push de                          ; window from the held handle and
    call sfx_stream_rewind           ; hot filemap
    pop de
    ret c                            ; re-stage failed - left stopped
.file:
    bit 0, e
    jr nz, .file2
    ld hl, audRequest
    set 6, (hl)                      ; channel 1's start
    ret
.file2:
    ld hl, audRequest2
    set 3, (hl)                      ; channel 2's start, the mirror
    ret
; IX = the block E bit 0 names (0 = channel 1). Corrupts F, IX.
sfx_chan_block:
    ld ix, sfxChan0
    bit 0, e
    ret z
    ld ix, sfxChan1
    ret

; ---------------------------------------------------------------------
; Refiller (SP18 item 7 Task 6): called once per frame from aud_tick,
; after the pump, via a dispatcher that maps this page into slot 7 and
; restores AUD_PAGE_HI after. Slot 6 stays AUD_PAGE_LO except around
; each block transfer, where a WINDOW page is mapped over it as the
; card's destination and restored immediately after.
;
; Per tick: at most SFX_BURST_CAP blocks per channel, SFX_TICK_CAP
; across all channels, inside one CMD18 window opened at the run
; cursor and closed before return - it never outlives the tick, so
; mainline always finds the card free at the next frame boundary.
;
; Wire rules match the video player: $EB touches go through the sfx_*
; clones above, interrupts stay on, ini trains use A as the outer
; counter, every poll is bounded. Multiface bracketing is not done
; here - sfx_win_open/close handle it, since a second sfx_mf_disable
; would save the already-masked NR $06 and leave it disabled for good.
;
; SMPB_DEPTH (a word) needs no lock: the pump and this refiller are
; both called from the same aud_tick chain and never run concurrently;
; the only interrupt nesting inside aud_tick is ctc_isr, which touches
; only the ring cursors and the DAC port.
;
; The video player cannot race this: it holds its own CMD18 window
; open from mainline, but it freezes audEnable for the whole session,
; so aud_tick (and this refiller) does not run while a video plays.
;
; sfx_stream_open cannot race this either: aud_load_wav stops the
; channel and waits before opening, and a stop clears bits 2 (STREAMING)
; and 4 (REWIND), so the channel gate below refuses for the whole open.
;
; A wire failure on a stream's FIRST block latches the fail counter
; straight to SFX_FAIL_LIMIT (CSpect has no SPI engine behind $EB, so
; every tick would otherwise pay the same bounded-poll cost for
; nothing); a failure after a block has been delivered is a genuine
; transient and retries up to SFX_FAIL_LIMIT consecutive ticks.
;
; On limit, the channel's stop is filed through the resident mailbox
; and the cache invalidated (bits 2/4 cleared, SFXS_KEEP zeroed).
; SFXS_HANDLE keeps the real handle - this runs in ISR context and
; esxDOS is mainline-only, so F_CLOSE happens later, at the next open.
SFX_TICK_CAP   equ 4             ; blocks per tick, all channels
SFX_BURST_CAP  equ 2             ; blocks per channel per tick
SFX_FAIL_LIMIT equ 8             ; consecutive failed ticks -> stop

aud_sfx_refill:
 IFDEF DEBUG
    call sfx_dbg_row
 ENDIF
    ld a, (cardBusy)
    or a
    ret nz                       ; mainline owns the card this tick
    ld a, SFX_TICK_CAP
    ld (sfxTickBudget), a        ; ONE budget for both channels; the
    ld ix, sfxChan0              ; per-channel SFX_BURST_CAP is re-armed
    call sfx_chan_refill         ; inside each leg. Channel 1 is served
    ld ix, sfxChan1              ; FIRST, so on a tick where the shared
    jp sfx_chan_refill           ; budget runs out it is channel 2 that
                                 ; waits - a fixed, stated priority
                                 ; rather than an emergent one

; One channel's leg. IX = channel block (sfxChan0 is page-48 data in
; slot 6, sfxChan1 is resident; both are reached IX-relative, so neither
; placement matters here).
;
; The gate is tested BEFORE the run context is swapped in, so an idle or
; COMPLETE channel costs three instructions and no copying. Everything
; past the gate runs with IY = this channel's stream cell group and its
; run context in the shared working cells; sfx_ctx_save on the way out is
; unconditional, which is why the body's every exit is a plain ret.
; Corrupts AF, BC, DE, HL, IY; preserves IX.
sfx_chan_refill:
    ld a, (ix+SMPB_FLAGS)
    and %00010100                ; STREAMING or REWIND owed?
    ret z
    ld l, (ix+SMPB_STRM)         ; IY = this channel's stream cell group
    ld h, (ix+SMPB_STRM+1)
    push hl
    pop iy
    call sfx_ctx_load
    call sfx_chan_body
    ; fall through to sfx_ctx_save

; The run-context swap. sfx_ctx_load copies this channel's saved context
; (hot filemap + card cursor) into the shared working cells the SD clones
; address absolutely; sfx_ctx_save copies whatever the leg left there
; back. The two layouts are identical by construction (the SFXC_* block
; at the top of this file, ASSERTed against the working cells), so each
; direction is one LDIR - 57 bytes, about 1.2k T. A tick in which BOTH
; channels are streaming therefore pays four of them, under 5k T, which
; is well inside 1% of a 28 MHz frame; a tick in which neither is pays
; none, because the gate is upstream.
; Corrupts AF, BC, DE, HL; preserves IX, IY.
sfx_ctx_save:
    push iy
    pop de
    ld hl, SFXS_CTX
    add hl, de
    ex de, hl                    ; DE = this channel's saved context
    ld hl, sfxHotMap
    ld bc, SFX_CTX_SIZE
    ldir
    ret
sfx_ctx_load:
    push iy
    pop hl
    ld de, SFXS_CTX
    add hl, de                   ; HL = this channel's saved context
    ld de, sfxHotMap
    ld bc, SFX_CTX_SIZE
    ldir
    ret

; The body of one channel's leg. IX = channel block, IY = stream cell
; group, run context already in the shared working cells.
; Corrupts AF, BC, DE, HL; preserves IX, IY.
sfx_chan_body:
    bit 4, (ix+SMPB_FLAGS)
    jr z, .cursor
    ; --- REWIND servicing (the Task 5 handoff at aud_smp_rewind_depth).
    ; A STREAMING loop rewind put the consumer back on the payload anchor
    ; and declared the window empty, because the producer had long since
    ; overwritten the payload start. Re-seek the run list to the anchor's
    ; file block, restart the producer there, and re-arm STREAMING. DEPTH
    ; is already 0; it is re-stated here so the two sides are committed
    ; together.
    call sfx_anchor_blk
    ld l, a
    ld h, 0
    push hl
    call sfx_run_seek
    pop hl
    jp c, .shortfile
    ld (iy+SFXS_STAGED), l
    ld (iy+SFXS_STAGED+1), h
    ld (iy+SFXS_PROD), l         ; window block == file block below 48,
                                 ; and the open refuses a larger anchor
    ld (ix+SMPB_DEPTH), 0
    ld (ix+SMPB_DEPTH+1), 0
    res 4, (ix+SMPB_FLAGS)
    set 2, (ix+SMPB_FLAGS)
    ld (iy+SFXS_SEEK), 0
    jr .burst
.cursor:
    ld a, (iy+SFXS_SEEK)
    or a
    jr z, .burst                 ; the cursor is where the last tick left it
    ; first burst of this stream: the open staged through esxDOS, not
    ; through the run list, so the card cursor has to be seeked to the
    ; block the staging stopped at before a window may be opened.
    ld l, (iy+SFXS_STAGED)
    ld h, (iy+SFXS_STAGED+1)
    call sfx_run_seek
    jp c, .shortfile
    ld l, (iy+SFXS_STAGED)
    ld h, (iy+SFXS_STAGED+1)
.mod:
    ld de, SFX_WIN_BLKS          ; producer window block = staged mod 48.
    or a                         ; Bounded: the open sets STREAMING only
    sbc hl, de                   ; after staging exactly one full window,
    jr nc, .mod                  ; so this runs at most twice.
    add hl, de
    ld (iy+SFXS_PROD), l
    ld (iy+SFXS_SEEK), 0
.burst:
    ld a, SFX_BURST_CAP
    ld (sfxBurstBudget), a
.blk:
    ; window room: SMPB_DEPTH counts blocks staged and not yet finished
    ; with, so the free part of the 48-block window is SFX_WIN_BLKS-DEPTH
    ; and the write frontier is (consumer block + DEPTH) mod 48, which is
    ; what SFXS_PROD tracks.
    ld a, (ix+SMPB_DEPTH+1)
    or a
    jp nz, .done                 ; DEPTH never exceeds 48 - belt and braces
    ld a, (ix+SMPB_DEPTH)
    cp SFX_WIN_BLKS
    jp nc, .done                 ; window full
    ; blocks left in the FILE. F_FSTAT's ceil(size/512) is the authority:
    ; filemap runs cover whole clusters and over-report the tail.
    ld l, (iy+SFXS_FILEBLK)
    ld h, (iy+SFXS_FILEBLK+1)
    ld e, (iy+SFXS_STAGED)
    ld d, (iy+SFXS_STAGED+1)
    or a
    sbc hl, de
    jp z, .eof
    jp c, .eof
    ld a, (sfxBurstBudget)
    or a
    jp z, .done
    ld a, (sfxTickBudget)
    or a
    jp z, .done
    ; run boundary: close the window, step the run list, reopen at the
    ; next run's card address (the video producer's own shape).
    ld hl, (sfxRunBlk)
    ld a, h
    or l
    jr nz, .open
    call sfx_win_close
    call sfx_next_run
    jp c, .shortfile             ; map exhausted with blocks still owed
.open:
    call sfx_win_open            ; CMD18 at the run cursor (idempotent)
    jp c, .wirefail
    ; destination: window page list[prod >> 4], byte (prod & 15) * 512.
    ; The page NUMBER is read out of the descriptor while page 48 is
    ; still in slot 6; only then is the window page mapped over it.
    ld a, (iy+SFXS_PROD)
    rrca
    rrca
    rrca
    rrca
    and 3                        ; prod < 48, so prod >> 4 is 0..2
    ld l, (ix+SMPB_WINTAB)
    ld h, (ix+SMPB_WINTAB+1)
    add hl, a                    ; Z80N (doc 05)
    ld a, (hl)
    nextreg NR_MMU6, a           ; window page over slot 6 (page 48 out)
    ld a, (iy+SFXS_PROD)
    and 15                       ; 16 blocks per 8K page - a block never
    add a, a                     ; straddles one, so block*512 is just a
    add a, DATA_WINDOW >> 8      ; high byte
    ld h, a
    ld l, 0
    call sfx_sd_blk              ; 512 bytes + CRC skip, interrupts ON
    nextreg NR_MMU6, AUD_PAGE_LO ; page 48 back before anything reads it;
    jp c, .wirefail              ; nextreg leaves F alone, so the CF from
                                 ; sfx_sd_blk survives the restore
    ; --- credit the block on both sides
    inc (ix+SMPB_DEPTH)
    jr nz, .dhi
    inc (ix+SMPB_DEPTH+1)
.dhi:
    ld l, (iy+SFXS_STAGED)
    ld h, (iy+SFXS_STAGED+1)
    inc hl
    ld (iy+SFXS_STAGED), l
    ld (iy+SFXS_STAGED+1), h
    ld hl, (sfxRunBlk)
    dec hl
    ld (sfxRunBlk), hl
    call sfx_addr_next
    ld a, (iy+SFXS_PROD)
    inc a
    cp SFX_WIN_BLKS
    jr c, .pok
    xor a                        ; the window is CIRCULAR
.pok:
    ld (iy+SFXS_PROD), a
    ld (iy+SFXS_DELIV), 1        ; this stream has now delivered a block
    ld (iy+SFXS_FAILCNT), 0      ; success ends any run of failed ticks
    ld hl, sfxBurstBudget
    dec (hl)
    ld hl, sfxTickBudget
    dec (hl)
 IFDEF DEBUG
    ld l, (iy+SFXS_BLKS)
    ld h, (iy+SFXS_BLKS+1)
    inc hl
    ld (iy+SFXS_BLKS), l
    ld (iy+SFXS_BLKS+1), h
 ENDIF
    jp .blk
.eof:
    ; every block of the file is staged and the window holds the tail, so
    ; the refiller owes this channel nothing more: clear bit 2. Bit 3
    ; COMPLETE is NOT set - the file never fitted the window, and the
    ; documented discrimination test still finds the cached stream by
    ; SFXS_HANDLE != $FF. Playback ends the usual way, off SMPB_REMAIN. A
    ; loop rewind raises bit 4 and the servicing above re-arms bit 2.
    res 2, (ix+SMPB_FLAGS)
.done:
    jp sfx_win_close             ; the window NEVER outlives the tick
.shortfile:
    ; the run list ran out with blocks still owed: the filemap and the
    ; F_FSTAT block count disagree (a stale map, or the file shrank).
    ; Nothing about that is retryable.
    ld (iy+SFXS_FAILCNT), SFX_FAIL_LIMIT
    jr .funnel
.wirefail:
    ld a, (iy+SFXS_DELIV)
    or a
    jr nz, .bump
    ld (iy+SFXS_FAILCNT), SFX_FAIL_LIMIT   ; first block of the
    jr .funnel                             ; stream: no raw SD path
                                           ; here (see the header)
.bump:
    inc (iy+SFXS_FAILCNT)
.funnel:
 IFDEF DEBUG
    inc (iy+SFXS_FAILS)
    jr nz, .nowrap
    dec (iy+SFXS_FAILS)          ; saturate rather than wrap to 0
.nowrap:
 ENDIF
    call sfx_win_close           ; a rejected open already deselected the
                                 ; card and restored MF, and this is
                                 ; idempotent, so it cannot double-restore
    ld a, (iy+SFXS_FAILCNT)
    cp SFX_FAIL_LIMIT
    ret c
    res 2, (ix+SMPB_FLAGS)       ; error eviction (see the header)
    res 4, (ix+SMPB_FLAGS)
    ; File the stop in THIS channel's mailbox bit - the existing resident
    ; path, consumed at the top of the next aud_tick: channel 1 is
    ; audRequest bit 7, channel 2 is audRequest2 bit 2. Which block IX
    ; points at is the only thing that distinguishes them, so compare it
    ; rather than infer anything from where the two blocks happen to sit.
    push ix
    pop hl
    ld de, sfxChan0
    or a
    sbc hl, de
    jr nz, .ev2
    ld hl, audRequest
    set 7, (hl)                  ; one instruction, so it cannot tear
    jr .evfiled                  ; against anything - the same discipline
.ev2:                            ; every other filer here uses
    ld hl, audRequest2
    set 2, (hl)
.evfiled:
    ld (iy+SFXS_KEEP), 0         ; no effect number is cached any more -
    ld (ix+SMPB_KEEP), 0         ; both copies, or the allocator would
                                 ; keep steering re-triggers at a channel
                                 ; whose stream has just been evicted
    ret

; A = the file block holding this channel's payload anchor. The anchor is
; SFXW_STIDX*$2000 + SFXW_STOFF and the block is that over 512, i.e.
; STIDX*16 + STOFF>>9 - and (H:L)>>9 == H>>1 for any STOFF below $2000.
; The open refuses an anchor outside the window, so the answer is 0..47,
; which makes it the WINDOW block index as well (blocks stage verbatim
; from file offset 0 into a 48-block circular window, so window block ==
; file block mod 48, and below 48 the two are the same number).
; Reads page-48 data. Corrupts AF, DE, HL; preserves BC, IX.
sfx_anchor_blk:
    ld l, (ix+SMPB_WINTAB)
    ld h, (ix+SMPB_WINTAB+1)
    ld de, SFXW_STIDX
    add hl, de
    ld a, (hl)
    swapnib                      ; STIDX * 16 (STIDX is 0..2: high nibble 0)
    inc hl
    inc hl                       ; -> SFXW_STOFF high byte
    ld e, (hl)
    srl e                        ; STOFF >> 9 (0..15)
    add a, e
    ret

; Advance the run cursor's card address by one 512-byte block.
; THE UNIT IS NOT FIXED: DISK_FILEMAP's returned flags byte carries it
; in bit 1 - clear means the card is BYTE addressed and one block is
; +512, set means it is BLOCK addressed and one block is +1. Bit 0 of
; the same byte is the card id, which is what the command helpers use to
; pick the chip select. The video player never needed this because its
; window stays open for a whole session and it only ever opens at run
; STARTS; this one closes every tick and must reopen mid-run.
; Corrupts AF, DE, HL.
sfx_addr_next:
    ld a, (sfxCardFlags)
    and 2
    ld de, 1                     ; bit 1 set: block addressing
    jr nz, .add
    ld de, 512                   ; bit 1 clear: byte addressing
.add:
    ld hl, (sfxRunAddrLo)
    add hl, de
    ld (sfxRunAddrLo), hl
    ret nc
    ld hl, (sfxRunAddrHi)
    inc hl
    ld (sfxRunAddrHi), hl
    ret

; Seek the hot run cursor so that the next block read off the card is
; file block HL: walk the run list from entry 0 skipping whole runs, then
; step the surviving run's card address over the remainder.
; CF set = the run list does not cover that block (short/stale filemap).
; Both callers seek at most SFX_WIN_BLKS blocks in - the open sets
; STREAMING only after staging exactly one window, and a payload anchor
; outside the window is refused - so the address walk below runs at most
; 48 times and the run walk at most SFX_HOT_ENT times.
; Corrupts AF, BC, DE, HL; preserves IX.
sfx_run_seek:
    ld (sfxSeekBlk), hl
    xor a
    ld (sfxRunIdx), a            ; always from the first run
.run:
    call sfx_next_run
    ret c
    ld hl, (sfxSeekBlk)
    ld de, (sfxRunBlk)
    or a
    sbc hl, de
    jr c, .inside
    ld (sfxSeekBlk), hl          ; the target lies past this whole run
    jr .run
.inside:
    ld hl, (sfxRunBlk)
    ld de, (sfxSeekBlk)
    or a
    sbc hl, de
    ld (sfxRunBlk), hl           ; blocks left from the seek position
    ld hl, (sfxSeekBlk)
.adv:
    ld a, h
    or l
    ret z                        ; CF clear from the or
    dec hl
    push hl
    call sfx_addr_next
    pop hl
    jr .adv

 IFDEF DEBUG
; SFX= report row: refilled blocks / consumer-clamp underruns / failed
; ticks, in the project's dbg_at + dbg_puts + dbg_hex idiom (the dbg_*
; helpers are resident, so they are as reachable from this page as the
; SFX FRAG marker above proves). Printed once per tick from the
; refiller's entry, and only once one of the six counters is nonzero, so
; a build that never streams keeps its screen. Every counter is
; accumulated strictly OUTSIDE the wire polls, so the instrument cannot
; distort a bounded wait. The underrun counters live on this page
; (sfx_cp_und writes them from the copy hop).
;
; The row is DUAL: "SFX=rrrr/uuuu/ff Bvvpp rrrr/uuuu/ff Pvvpp", channel 1
; then channel 2, 41 columns starting at column 39 so it ends at column
; 79 of an 80-column screen. Bvvpp = mode letter (B BYTE, P PAIR), volume
; and pan in hex. Row 31 is otherwise unused by the game.
;
; CURSOR DISCIPLINE. This is the first ISR-context user of the dbg_*
; console, and dbgX/dbgY are a SHARED cursor pair: a mainline dbg_puts
; in flight when the frame ISR lands would otherwise resume wherever
; this row left the cursor (row 31, past column 71) and wrap its text
; into this row. So the pair is saved on entry and restored on exit,
; taken/put as one 16-bit access because dbgY immediately follows dbgX.
; The .show path is the only one that moves the cursor, so the save sits
; there rather than at the counter gate.
sfx_dbg_row:
    ld hl, (sfxStrm0+SFXS_BLKS)
    ld a, h
    or l
    jr nz, .show
    ld hl, (sfxStrm1+SFXS_BLKS)
    ld a, h
    or l
    jr nz, .show
    ld hl, (sfxUnderrun0)
    ld a, h
    or l
    jr nz, .show
    ld hl, (sfxUnderrun1)
    ld a, h
    or l
    jr nz, .show
    ld a, (sfxStrm0+SFXS_FAILS)
    or a
    jr nz, .show
    ld a, (sfxStrm1+SFXS_FAILS)
    or a
    ret z
.show:
    ld hl, (dbgX)                ; dbgY follows dbgX: one word is the
    push hl                      ; whole mainline cursor
    ld b, 31
    ld c, 39
    call dbg_at
    ld hl, msgSfxRow
    call dbg_puts
    ld iy, sfxStrm0
    ld hl, sfxUnderrun0
    call .one
    xor a
    call .lvl
    ld a, ' '
    call dbg_putc
    ld iy, sfxStrm1
    ld hl, sfxUnderrun1
    call .one
    ld a, 1
    call .lvl
    pop hl
    ld (dbgX), hl                ; mainline resumes exactly where it was
    ret
; One channel's rrrr/uuuu/ff. IY = its stream cell group, HL = its
; underrun counter. The dbg_* helpers touch neither.
.one:
    push hl
    ld l, (iy+SFXS_BLKS)
    ld h, (iy+SFXS_BLKS+1)
    call dbg_hex16
    ld a, '/'
    call dbg_putc
    pop hl
    ld a, (hl)
    inc hl
    ld h, (hl)
    ld l, a
    call dbg_hex16
    ld a, '/'
    call dbg_putc
    ld a, (iy+SFXS_FAILS)
    jp dbg_hex8
; " Bvvpp" for channel A (0/1): mode letter, volume, pan.
.lvl:
    push af
    ld a, ' '
    call dbg_putc
    pop af
    push af
    ld e, a
    ld d, 0
    ld hl, sfxTabMode
    add hl, de
    ld a, (hl)
    cp 1
    ld a, 'B'
    jr nz, .lvm
    ld a, 'P'
.lvm:
    call dbg_putc
    pop af
    push af
    ld e, a
    ld d, 0
    ld hl, sfxVol
    add hl, de
    ld a, (hl)
    call dbg_hex8
    pop af
    ld e, a
    ld d, 0
    ld hl, sfxPan
    add hl, de
    ld a, (hl)
    jp dbg_hex8
msgSfxRow: db "SFX=", 0
 ENDIF

; Seed the channels' CONSTANT block members (SP18 item 7 Task 2, moved
; here from page 48 by Task 11): ring base/mask, the resident cursor
; addresses, the CTC port, the DAC ports, the feeder vector cell, the
; window descriptor and the stream cell group. These never change across
; a start/stop cycle (unlike FLAGS/TABIDX/OFF/P/W/LEN/REMAIN, which aud_smp_start
; reinitialises every call) and CTCCTRL/CTCTC (which aud_smp_start
; latches from the mailbox every call), so a one-shot seed at boot is
; enough.
;
; WHY IT LIVES ON SFX_PAGE. It is cold, boot-only code - it runs once per
; (warm or cold) boot and never again - and page-48 code space is the
; binding budget of this sub-project, competed for by the per-frame pump.
; This page has thousands of bytes free. The cost is the resident
; sfx_page_call trampoline (main.asm, shared with sfx_alloc and
; sfx_stream_rewind since Task 12), needed because overlay1's
; aud_boot_probe is the only caller here and overlay1 shares the slot-7
; window with this page.
;
; Called with slot 6 = AUD_PAGE_LO (channel 1's block and both window
; descriptors are page-48 data) and slot 7 = SFX_PAGE. Runs with
; interrupts enabled, mainline context. Corrupts AF, BC, DE, HL, IX.
aud_sfx_init:
    ld ix, sfxChan0
    ld (ix+SMPB_RINGH), AUD_STAGE0 >> 8
    ld (ix+SMPB_RINGM), (AUD_STAGE_RING-1) >> 8
    ld hl, smpPlayPtr
    ld (ix+SMPB_PLAYPTR), l
    ld (ix+SMPB_PLAYPTR+1), h
    ld hl, smpWritePtr
    ld (ix+SMPB_WRITEPTR), l
    ld (ix+SMPB_WRITEPTR+1), h
    ld hl, AUD_CTC_PORT
    ld (ix+SMPB_CTCPORT), l
    ld (ix+SMPB_CTCPORT+1), h
    ld (ix+SMPB_DACPORT), DAC_PORT
    ld (ix+SMPB_DACL), DAC1_L_PORT
    ld (ix+SMPB_DACR), DAC1_R_PORT
    ld hl, IM2_CTC_STUB+1            ; feeder vector cell: the stub's JP target
    ld (ix+SMPB_VEC), l
    ld (ix+SMPB_VEC+1), h
    ld hl, sfxWin0                   ; this channel's window descriptor
    ld (ix+SMPB_WINTAB), l
    ld (ix+SMPB_WINTAB+1), h
    ld hl, sfxStrm0                  ; and its stream cell group, on this
    ld (ix+SMPB_STRM), l             ; page - every per-channel stream
    ld (ix+SMPB_STRM+1), h           ; access is made through this pointer
    ld (ix+SMPB_DEPTH), 0            ; nothing staged until a load runs
    ld (ix+SMPB_DEPTH+1), 0
    ld (ix+SMPB_KEEP), 0             ; and nothing cached: a warm re-entry
                                     ; must not offer a free rewind into a
                                     ; window this boot never staged
    ; Channel 2 (SP18 item 7 Task 11), the same members with its own
    ; hardware and its own window/cells: the AUD_STAGE2 ring (same 2K
    ; power-of-two shape, so the same wrap mask), the smp2* resident
    ; cursors ctc2_isr plays, CTC channel 1 and DAC2_PORT ($B3, DACs
    ; B+C), window descriptor sfxWin1 (pages 53/54/55) and cell group
    ; sfxStrm1. SMPB_FLAGS is cleared here for the same reason
    ; aud_boot_probe clears channel 1's: the block is RESIDENT, so a warm
    ; re-entry (nextreg 2,1 with dirty RAM) would otherwise resurrect a
    ; stale active or looping bit against a rebuilt bank table.
    ld ix, sfxChan1
    ld (ix+SMPB_FLAGS), 0
    ld (ix+SMPB_RINGH), AUD_STAGE2 >> 8
    ld (ix+SMPB_RINGM), (AUD_STAGE2_RING-1) >> 8
    ld hl, smp2PlayPtr
    ld (ix+SMPB_PLAYPTR), l
    ld (ix+SMPB_PLAYPTR+1), h
    ld hl, smp2WritePtr
    ld (ix+SMPB_WRITEPTR), l
    ld (ix+SMPB_WRITEPTR+1), h
    ld hl, AUD_CTC2_PORT
    ld (ix+SMPB_CTCPORT), l
    ld (ix+SMPB_CTCPORT+1), h
    ld (ix+SMPB_DACPORT), DAC2_PORT
    ld (ix+SMPB_DACL), DAC2_L_PORT
    ld (ix+SMPB_DACR), DAC2_R_PORT
    ld hl, IM2_TABLE + IM2_CTC2_VEC  ; feeder vector cell: the table entry
    ld (ix+SMPB_VEC), l
    ld (ix+SMPB_VEC+1), h
    ld hl, sfxWin1
    ld (ix+SMPB_WINTAB), l
    ld (ix+SMPB_WINTAB+1), h
    ld hl, sfxStrm1
    ld (ix+SMPB_STRM), l
    ld (ix+SMPB_STRM+1), h
    ld (ix+SMPB_DEPTH), 0
    ld (ix+SMPB_DEPTH+1), 0
    ld (ix+SMPB_KEEP), 0
    ; SFXS_HANDLE cold-reset hardening (final review Minor 3): sfxStrm0/1's
    ; SFXS_HANDLE start at $FF via the assembly-time initialiser (below),
    ; which only applies to a true cold load - a warm re-entry (nextreg
    ; 2,1, dirty RAM) leaves whatever handle number the previous session
    ; last held. A stale handle here can alias an incoming one, and the
    ; eviction at sfx_stream_open:.fresh would then close the FRESH handle
    ; instead of the stale one. Poison both explicitly, every boot, for
    ; the same reason SMPB_FLAGS/KEEP are cleared above.
    ld a, $FF
    ld (sfxStrm0+SFXS_HANDLE), a
    ld (sfxStrm1+SFXS_HANDLE), a
    ; Withdraw the audio floor from the bank allocator, once, at boot.
    ; Banks 25-27 are the two channels' effect windows PERMANENTLY as of
    ; SP18 item 7 Task 5; before that they were a first-come floor
    ; aud_banks_claim handed to whichever audio client asked first. The
    ; AYS stream client still calls aud_banks_claim, whose floor pass
    ; takes any bank still marked BT_RESERVED - so mark all three
    ; BT_USED here and that pass finds them taken and falls through to
    ; the pool, which is exactly its own documented "already claimed by
    ; the other client: skip" path. This runs from aud_boot_probe,
    ; before the GAME.AYS probe, and bank_table_init has already reset
    ; the table by then on every (warm or cold) boot. bankTable is
    ; resident, so it is writable from this page with no mapping.
    ; THIS PIN IS THE ONLY THING KEEPING THE WINDOWS OUT OF THE
    ; ALLOCATOR: nothing may hand banks 25-27 back to BT_RESERVED or
    ; BT_FREE while the interpreter runs. aud_banks_release's old floor
    ; branch, which did exactly that, is deleted for this reason
    ; (overlay1.asm).
    ld hl, bankTable+SMP_FLOOR_FIRST
    ld b, SMP_FLOOR_LAST-SMP_FLOOR_FIRST+1
    ld a, BT_USED
.floor:
    ld (hl), a
    inc hl
    djnz .floor
    ret

; --- refiller cells (SP18 item 7 Task 6) ------------------------------
; Channel-independent scratch only. Everything that used to live here per
; channel (producer block, seek/deliver/fail state, the DEBUG counters)
; moved into the per-channel groups below when Task 11 parameterised the
; refiller.
sfxSeekBlk:     dw 0             ; sfx_run_seek working block counter
sfxTickBudget:  db 0             ; blocks left this tick, all channels
sfxBurstBudget: db 0             ; blocks left this channel this tick
sfxCellPtr:     dw 0             ; the current channel's stream cell group
                                 ; (IY), parked here so it can be reloaded
                                 ; after an esxDOS call - see the reload
                                 ; note at sfx_stream_open
sfxResMask:     db 0             ; sfx_vid_resume: the channels to restart
sfxResPin:      db 0             ; and the pin state of the one in hand -
                                 ; both in cells because sfx_alloc and
                                 ; sfx_stream_rewind corrupt DE

; Level-table inputs, index 0 = channel 1 (sfx_tab_build). Laid out
; vol, pan, mode so one channel index reaches all three.
sfxVol:         db 255, 255      ; 0-255, 255 = full
sfxPan:         db 128, 128      ; 0 left, 128 centre, 255 right
sfxTabMode:     db $FF, $FF      ; 0 BYTE (TM only), 1 PAIR (TL and TR),
                                 ; $FF never built: the first decide builds
sfxCpChan:      db 0             ; sfx_cp_fill: this copy's channel index
sfxCpX2:        db 0             ; sfx_cp_fill: 1 = mono-expand
 IFDEF DEBUG
sfxCpUnd:       db 0             ; page 48's frontier-bound marker
sfxCpTo0:       dw 0             ; toFill as page 48 left it
; SFX= row underrun counters: copies where the streaming frontier clamp
; was the binding limit. Written by sfx_cp_und.
sfxUnderrun0:   dw 0
sfxUnderrun1:   dw 0
    ASSERT sfxUnderrun1 == sfxUnderrun0 + 2
 ENDIF

; --- streaming cells (SP18 item 7 Task 3) -----------------------------
; sfxHotMap through sfxCardFlags are the SHARED RUN-CONTEXT WORKING SET:
; the SD clones below address them absolutely, so only one channel's
; context can be in them at a time. The refiller owns them - it swaps the
; channel it is about to serve in at the top of that channel's leg and
; back out at the bottom (sfx_ctx_load / sfx_ctx_save), so nothing
; outside a leg may rely on their contents. Their order and total size
; MUST match the SFXC_* layout above; the ASSERT below pins that.
; sfxWinOpen and sfxMfSave are deliberately OUTSIDE the swapped block:
; they describe the CARD, not a channel (one CMD18 window and one
; Multiface state exist at a time, and every leg closes its window before
; it returns), so swapping them would be wrong as well as wasteful.
sfxHotMap:    ds SFX_HOT_ENT*6   ; 6-byte runs: addrLo(2) addrHi(2) blocks(2)
sfxRunIdx:    db 0
sfxRunCnt:    db 0
sfxRunAddrLo: dw 0
sfxRunAddrHi: dw 0
sfxRunBlk:    dw 0               ; blocks left in the open/current run
sfxCardFlags: db 0
    ASSERT $ - sfxHotMap == SFX_CTX_SIZE
    ASSERT sfxRunIdx - sfxHotMap == SFXC_IDX
    ASSERT sfxRunCnt - sfxHotMap == SFXC_CNT
    ASSERT sfxRunAddrLo - sfxHotMap == SFXC_ADDRLO
    ASSERT sfxRunAddrHi - sfxHotMap == SFXC_ADDRHI
    ASSERT sfxRunBlk - sfxHotMap == SFXC_BLK
    ASSERT sfxCardFlags - sfxHotMap == SFXC_FLAGS
sfxWinOpen:   db 0
sfxMfSave:    db 0

; --- open-ritual cells (SP18 item 7 Task 5) ---------------------------
SFX_COLD_ENT  equ 33             ; cold filemap capacity, 6 bytes/entry
                                 ; (198 B). One MORE than the 32-extent
                                 ; case, so a full buffer always means
                                 ; "33 runs or more" and never a false
                                 ; reject - the same sizing (and the same
                                 ; reasoning) as the video player's own
                                 ; filemap buffer. This buffer is the
                                 ; DISK_FILEMAP destination and so must
                                 ; sit at $4000 or above: it does, at
                                 ; $E000+, exactly as the video one does.
sfxColdMap:   ds SFX_COLD_ENT*6
sfxFstatBuf:  ds 11              ; F_FSTAT: +7 (4 bytes LE) = file size
sfxProbeByte: db 0               ; one-byte sector-cache primer target
sfxWinPg:     ds SFX_WIN_PAGES   ; window page list, snapshotted out of
                                 ; page 48 before staging borrows slot 6
sfxChanPtr:   dw 0               ; caller's channel block (IX is the
                                 ; esxDOS buffer register, so it cannot
                                 ; survive the reads)
sfxOpenNum:   db 0               ; effect number this open is for
sfxOpenPart:  db 0               ; part its file belongs to (SFXS_KPART)
sfxTagSkip:   db 0               ; 1 = sfx_alloc ignores SFXS_KPART (resume)
sfxNewHandle: db 0               ; incoming handle, held across the
                                 ; stale-handle eviction
sfxPayLen:    dw 0               ; WAV data chunk size, bits 0-15 (from
sfxPayLenHi:  db 0               ; overlay1) and bits 16-23 - checked
                                 ; against the real file size, since the
                                 ; staging loop no longer reads exactly
                                 ; this many bytes
sfxDepthTmp:  dw 0               ; DEPTH at the anchor, on its way into
                                 ; the descriptor's SFXW_DEPTH0
sfxWhole:     db 0               ; 1 = the whole file fits the window
sfxStageLen:  dw 0               ; bytes this open stages (<= window)
sfxStageRem:  dw 0               ; staging loop: bytes still to read
sfxStgWin:    dw 0               ; staging loop: this page's byte count
sfxStgIdx:    db 0               ; staging loop: window page index

; The two per-channel stream cell groups. SMPB_STRM in each channel block
; points at its own group (seeded by aud_sfx_init) and every access here
; is IY-relative through that pointer, so one body serves both channels.
; Layout: the SFXS_*/SFXC_* equates at the top of this file.
; Assembly-time initialisers for the true cold load: $FF in SFXS_HANDLE is
; "no cached stream", the correct cold state, and everything else is
; zero. aud_sfx_init ALSO pokes SFXS_HANDLE to $FF explicitly on every
; boot (warm included) - the assembly-time value alone survives a true
; cold load but not a warm re-entry's dirty RAM, and a stale handle here
; could alias an incoming one (final review Minor 3).
sfxStrm0:
    db $FF                       ; SFXS_HANDLE
    db 0                         ; SFXS_KEEP
    dw 0, 0, 0                   ; SFXS_FILEBLK / SFXS_STAGED / SFXS_DATAOFF
    db 0, 0, 0, 0                ; SFXS_PROD / SEEK / DELIV / FAILCNT
    db 0                         ; SFXS_KPART
 IFDEF DEBUG
    dw 0                         ; SFXS_BLKS
    db 0                         ; SFXS_FAILS
 ENDIF
    ASSERT $ - sfxStrm0 == SFXS_CTX
    ds SFX_CTX_SIZE              ; SFXS_CTX: this channel's run context
                                 ; (hot filemap + card cursor), swapped
                                 ; into the shared working cells above
                                 ; for the duration of its refiller leg
    ASSERT $ - sfxStrm0 == SFX_STRM_SIZE
sfxStrm1:
    db $FF
    db 0
    dw 0, 0, 0
    db 0, 0, 0, 0
    db 0
 IFDEF DEBUG
    dw 0
    db 0
 ENDIF
    ds SFX_CTX_SIZE
    ASSERT sfxStrm1 - sfxStrm0 == SFX_STRM_SIZE

 IFDEF DEBUG
; Token-poll instrument accumulators (sfx_sd_tok, above).
sfxTokPolls: dw 0
sfxTokCalls: dw 0
 ENDIF

    ASSERT $ <= OVL_ORG + $1800   ; stay inside the mapped 6K of the page
    DISPLAY "streamfx ends at ", $, " headroom ", /D, OVL_ORG + $1800 - $
