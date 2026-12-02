; Object-name printing and the shared list engine moved pre-anchor to
; ddbtext.asm 2026-09 (resident ballast, engine.asm's flags ALIGN note).
; This file stays INCLUDEd here as their post-anchor home.

; Spanish substituted name, from objname_subst (ddbtext.asm): B = object,
; C = mode, D = 0, stream at the text start. Out: D = leading characters
; objname_print skips; BC preserved. PCDAAD ReplaceArticles
; (messages.pas:29-74): spaces dropped, "un " -> el/El, "un" + more -> l/L.
objname_es:
    call objname_article.nxt    ; folded: a space reads 0
    jr c, .done
    or a
    jr nz, .c0
    inc d
    jr objname_es
.c0:
    cp 'U'
    jr nz, .done
    call objname_article.nxt
    jr c, .done
    cp 'N'
    jr nz, .done
    call objname_article.nxt    ; third character; CF = text ended
    inc d
    inc d                       ; skip "un" (INC keeps CF)
    ld e, 'L'
    jr c, .one
    or a
    jr nz, .one                 ; una, unos, unas -> l/L + rest
    ld e, 'E'                   ; "un " -> el/El + rest
    call objname_art
    ld e, 'l'
.one:
    call objname_art
.done:
    push de
    call objname_article.no     ; rewind to the text start
    pop de
    ret
