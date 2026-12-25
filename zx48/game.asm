; Chaos Bunny for the ZX Spectrum 48K - eighteen rooms, the complete rulebook of src/stealth/beat.ts.
; Syntax: sjasmplus and tools/zxasm.py. No ROM call is made after loading.
; Every page-aligned buffer is indexed by one byte: cell = y*16+x.
;
; 0x4000 screen   0x6000 the worlds U goes back to   0x8000 program and data   0xD000 the rest
; The ULA slows down everything below 0x8000, so only what is used once a turn may lie there.

UNDO    equ 0x6000              ; 128 worlds of 64 bytes
PICTURE equ 0xD000              ; copy of the loading picture
MAP     equ 0xEB00              ; tile kinds, rows 11-15 stay wall so sight may wrap safely
DIST    equ 0xEC00              ; fox walking distances + 1
QUEUE   equ 0xED00
VIEW    equ 0xEE00              ; picture wanted in each cell
SHOWN   equ 0xEF00              ; picture on the screen, always the page after VIEW
BASE    equ 0xF000              ; empty room
FOXES   equ 0xF100
SPARE   equ 0xF140              ; copy of one fox for the "next two steps" marks
VARS    equ 0xF180
AYCOPY  equ 0xF200              ; what the AY has been told, by register
STACK   equ 0xFD00              ; and above it the jump and the table of the interrupt

; tile kinds: a fox walks 1-5, a bat crosses 3-6
WALL    equ 0
BOARD   equ 1
LEVER   equ 2
FLOOR   equ 3
LITSH   equ 4                   ; a shadow under the lamp hides nobody
SHADOW  equ 5
COVER   equ 6
LAMP    equ 7
GRATE   equ 8
WATER   equ 9
DOOR    equ 10

; pictures, in the order of data.inc: first the open tiles, kind - 1
P_BOARD equ 0
P_LEVER equ 1
P_FLOOR equ 2
P_SHAD  equ 4
P_CRATE equ 5
P_LAMP  equ 6
P_GRATE equ 7
P_WATER equ 8
P_DOOR  equ 9
P_TOP   equ 10
P_FACE  equ 11
P_CARR  equ 12
P_CONE  equ 13
P_NEXT1 equ 15
P_NEXT2 equ 16
P_AIM   equ 17
P_LAMPON equ 18
P_OPEN  equ 19
P_AIML  equ 20
P_WON   equ 21
P_ROOST equ 22                  ; animals from here to P_RANDY
P_ALERT equ 23
P_BAT   equ 24                  ; two wing positions
P_FOX   equ 26                  ; +facing
P_FEED  equ 30                  ; the more a fox matters, the higher its picture
P_SUSP  equ 31                  ; +facing
P_RANDY equ 35                  ; +facing, +4 ears down
P_HIT   equ 43                  ; caught: seen from afar, by a fox, by the bat
P_ROCK  equ 46
P_GUIDE equ 47                  ; the mark of the first two rooms; the pictures of the story follow
WATCHED equ 0x40                ; the same picture in the light of a fox
LIT     equ 0x80                ; the same picture in the light of the lamp
BOTH    equ WATCHED+LIT         ; an animal flashes, everything else lies in water

; fox record
CELL    equ 0
FACE    equ 1
MODE    equ 2
RESUME  equ 3
TIMER   equ 4
TARGET  equ 5
RIDX    equ 6
RLEN    equ 7
RLO     equ 8
RHI     equ 9
PFACE   equ 10
FOXSIZE equ 16

PATROL  equ 0
SUSPECT equ 1
DIVERT  equ 2
EAT     equ 3
RETURN  equ 4

randy   equ VARS+0              ; the first WORLD1 bytes are a part of the world that U brings back
ears    equ VARS+1
carrots equ VARS+2
sneak   equ VARS+3
beats   equ VARS+4              ; word
nfox    equ VARS+6
items   equ VARS+7              ; four cells, 0 = none
noise   equ VARS+11
events  equ VARS+12             ; 1 step 2 ears 4 throw 8 pickup 16 spotted 32 calm 64 eat
rface   equ VARS+13
WORLD1  equ 14
room    equ VARS+14
par     equ VARS+15
over    equ VARS+16             ; 0 playing, 2 caught, 3 won
aim     equ VARS+17
sighte  equ VARS+18             ; ears used by blocked
oldpos  equ VARS+19             ; Randy, fox 0, fox 1
sfxp    equ VARS+22             ; word
speed   equ VARS+24             ; frames in a row of the tune
mtick   equ VARS+25             ; and how many of them are left
playing equ VARS+26             ; number of the tune
acting  equ VARS+27             ; the key that went down last, while it stays down
held    equ VARS+28
quiet   equ VARS+29             ; 1 = no music, effects stay
queued  equ VARS+30             ; two presses that wait for their turn
flash   equ VARS+32             ; frames until the border is black again
grace   equ VARS+33             ; frames for which the end of a room cannot be skipped
speaker equ VARS+34             ; 0 = the AY plays, otherwise the processor does
MORE    equ VARS+40             ; cleared with every room
lamp    equ MORE+0              ; cell of the burning lamp, 0 = none; WORLD2 bytes from here belong to the world too
pulled  equ MORE+1
bat     equ MORE+2              ; cell, 0 = no bat here
batmode equ MORE+3
batgoal equ MORE+4
battime equ MORE+5
gpos    equ MORE+6              ; how far he has followed the marks, 0xFF = he has left them
WORLD2  equ 7
wading  equ MORE+7
range   equ MORE+8              ; first distance at which foxes miss (noise)
listen  equ MORE+9              ; 1 = the noise was under Randy's feet
bsound  equ MORE+10             ; what a bat could hear in this beat
events2 equ MORE+11             ; 1 lamp 2 creak 4 lever 8 splash 16 bat woke 32 bitten 64 a fox heard it
bathome equ MORE+12
batpath equ MORE+13             ; the cells it entered in this beat
batold  equ MORE+15
arrow   equ MORE+16             ; twice: cell of a guard about to turn, then where to
seer    equ MORE+20             ; cell of the fox that saw him, 0 = he was not seen
undop   equ MORE+21             ; where the next world goes
undon   equ MORE+22             ; how many there are
newrec  equ MORE+23
MORESIZE equ 24

SESSION equ VARS+72             ; lasts until the machine is switched off
lang    equ SESSION+0           ; word: the table of the texts
msg     equ SESSION+2           ; text in the upper line, 0 = the numbers of the room
action  equ SESSION+3
ev1     equ SESSION+4           ; events of a whole turn, two halves in water
ev2     equ SESSION+5
seerfox equ SESSION+6           ; word: the fox that saw him
pick    equ SESSION+8           ; room marked on the map
inroom  equ SESSION+9           ; 1 = the map was opened from a room, which waits
told    equ SESSION+10          ; the story, once
tuned   equ SESSION+11
said    equ SESSION+12          ; nine rules, 1 = said already
roomno  equ SESSION+21          ; numbers for the texts, see `numbers`
before  equ SESSION+22
lineno  equ SESSION+23
linecaught equ SESSION+24
linebest equ SESSION+25         ; word
linepar equ SESSION+27
total   equ SESSION+28          ; word
typed   equ SESSION+30
passcol equ SESSION+31
strip   equ SESSION+32          ; bit 4 = no digit but zeros yet

PROGRESS equ AYCOPY+16
medals  equ PROGRESS+0          ; 0 not escaped yet, 1 escaped, 2 near par, 3 on par
catches equ PROGRESS+18
best    equ PROGRESS+36         ; words, 0 = none, 0xFFFF = a password knows only the medal
pass    equ PROGRESS+72         ; nine letters as numbers 0-31
got     equ PROGRESS+81         ; medals out of a password

voices  equ PROGRESS+96         ; three times:
V_ORDER equ 0                   ; word: the place in the order of the patterns
V_READ  equ 2                   ; word: the place in the pattern
V_WAIT  equ 4                   ; rows until the next note
V_LONG  equ 5                   ; rows of a long note
V_SHIFT equ 6                   ; semitones for the whole pattern
V_TOOL  equ 7                   ; word: the instrument
V_FRAME equ 9                   ; word: the place in it
V_NOTE  equ 11                  ; 128 = silence
V_AGE   equ 12                  ; frames, for the sway
V_NEW   equ 13                  ; 1 = a note has begun, see tune48
VOICE   equ 14
FREE    equ voices+3*VOICE      ; from here to the stack nothing is used

ROOST   equ 0
FLY     equ 1
CIRCLE  equ 2
HOME    equ 3

GUIDED  equ 2                   ; rooms with marks
NUDGE   equ 3                   ; caught so many times, he is told what the room wants
ENTER   equ 0x80                ; keys of `whichkey` that print nothing
SHIFT   equ 0xFF

        org 0x8000

start:  di
        ld sp,STACK
        ld hl,0x4000            ; the loading picture waits for the next title
        ld de,PICTURE
        ld bc,6912
        ldir
        ld hl,VARS              ; variables, AYCOPY and PROGRESS
        ld de,VARS+1
        ld bc,255
        ld (hl),0
        ldir
        ld hl,texts0
        ld (lang),hl
        call setupint           ; the interrupt starts with the tune of the title

; ---------------------------------------------------------------- title, map, story
title:  ld hl,PICTURE
        ld de,0x4000
        ld bc,6912
        ldir
        ld a,TUNE_TITLE
        call play
        ld a,T_LANGUAGE
        ld b,23
        call row
.key:   call waitkey
        ld de,texts0
        cp C_S
        jr z,.go
        ld de,texts1
        cp C_E
        jr nz,.key
.go:    ld (lang),de
        call keyspage

hub:    call firstopen
        ld (pick),a
        xor a
        ld (inroom),a

cellar: call drawmap
.key:   call mapkey
        cp ENTER
        jr z,.enter
        cp SPACE
        jr z,.enter
        ld c,255
        cp C_Q
        jr z,.move
        cp 7
        jr z,.move
        ld c,1
        cp C_A
        jr z,.move
        cp 6
        jr z,.move
        cp C_C
        jr z,.back
        cp C_L
        jp z,password
        cp C_M
        jr z,.music
        cp C_H
        jr nz,.key
        call help
        jr cellar
.music: call hush
        jr .key
.back:  ld a,(inroom)
        or a
        jr z,title
        jp resume
.move:  push bc
        ld a,(pick)
        or a                    ; no carry: not the marked one any more
        call paint
        pop bc
        ld a,(pick)
        add a,c
        cp ROOMS
        jr c,.in
        ld a,0                  ; past the last room, or 255 before the first one
        jr z,.in
        ld a,ROOMS-1
.in:    ld (pick),a
        scf
        call paint
        call mapinfo
        ld hl,s_move
        call sound
        jr .key
.enter: ld a,(pick)
        call shut
        jr nc,.open
        ld hl,s_no
        call sound
        jr .key
.open:  ld a,(pick)
        ld (room),a
        or a
        jp nz,newroom
        ld a,(medals)           ; why he is down there: once, before the very first room
        ld hl,told
        or (hl)
        jp nz,newroom
        inc (hl)
        call story
        jp newroom

; Carry when room A is still shut.
shut:   or a
        ret z
        ld e,a
        ld d,0
        ld hl,medals-1
        add hl,de
        ld a,(hl)
        cp 1
        ret

; A = the first room without a medal, the first of all when there is none.
firstopen:
        ld hl,medals
        ld bc,ROOMS*256
.next:  ld a,(hl)
        or a
        ld a,c
        ret z
        inc hl
        inc c
        djnz .next
        xor a
        ret

; What the texts say about room A. Returns DE = A.
aboutroom:
        ld (before),a           ; counted from one this is the room before it
        ld e,a
        ld d,0
        inc a
        ld (lineno),a
        ld hl,catches
        add hl,de
        ld a,(hl)
        ld (linecaught),a
        call parof
        ld (linepar),a
        ld hl,best
        add hl,de
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld (linebest),hl
        ret

; A = par of room DE
parof:  ld hl,rooms
        add hl,de
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld a,(hl)
        ret

drawmap:
        call cls
        ld a,T_CELLAR
        ld b,0
        call row
        ld a,T_HEADS
        ld b,1
        call row
        xor a
.room:  push af
        call aboutroom
        ld a,e
        add a,2
        ld b,a
        ld c,1
        ld a,T_NUMBER
        call print
        ld c,4
        ld a,(before)
        add a,T_NAME0
        call print
        ld hl,(linebest)
        ld a,h
        or l
        jr z,.none              ; no record
        inc h
        jr z,.none              ; the password did not know it
        ld c,24
        ld a,T_BEST
        call print
.none:  ld c,28
        ld a,T_PARS
        call print
        ld a,(before)
        ld e,a
        ld d,0
        ld hl,medals
        add hl,de
        ld a,(hl)
        or a
        jr z,.bare
        add a,C_DONE-1
        ld c,31
        call glyph
.bare:  ld hl,pick
        ld a,(before)
        cp (hl)
        scf
        jr z,.marked
        or a
.marked:
        call paint
        pop af
        inc a
        cp ROOMS
        jr c,.room
        ld a,T_MAPKEYS
        ld b,23
        call row

; The two lines about the marked room and the password.
mapinfo:
        ld a,(pick)
        call aboutroom
        ld a,(pick)
        call shut
        ld a,T_LOCKED
        jr c,.say
        ld a,(linecaught)
        or a
        ld a,T_BLANK
        jr z,.say
        ld a,T_TIMES
.say:   ld b,21
        call row
        ld a,(medals)
        or a
        ret z
        call encode
        ld a,T_PASS
        ld bc,0x1602
        call print
        ld hl,pass
        ld d,9
.letter:
        push de
        push hl
        ld a,(hl)
        call letter
        pop hl
        pop de
        inc hl
        dec d
        jr nz,.letter
        ret

; Letter A of a password at B, C. C moves on.
letter: ld hl,alphabet
        add a,l
        ld l,a
        jr nc,.nc
        inc h
.nc:    ld a,(hl)
        call glyph
        inc c
        ret

; The colours of room A on the map: green behind him, white open, cyan shut. Carry: the marked one, inverted.
paint:  push af
        ld e,a
        ld d,0
        ld hl,medals
        add hl,de
        ld c,4
        ld a,(hl)
        or a
        jr nz,.ink
        ld c,7
        ld a,e
        call shut
        jr nc,.ink
        ld c,5                  ; blue would be hard to read on a television
.ink:   pop af
        push af
        jr nc,.plain
        ld a,c
        add a,a
        add a,a
        add a,a
        ld c,a
.plain: set 6,c
        pop af
        push af
        add a,2
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,0x5800
        add hl,de
        ld b,31
.fill:  ld (hl),c
        inc hl
        djnz .fill
        pop af
        jr c,.last
        ld e,a                  ; a medal has its own colour
        ld d,0
        push hl
        ld hl,medals
        add hl,de
        ld a,(hl)
        pop hl
        cp 2
        jr c,.last
        ld c,0x47
        jr z,.last
        dec c
.last:  ld (hl),c
        ret

; Text A as the title, then E texts from D on, in rows from H on, every L rows.
page:   push hl
        push de
        push af
        call cls
        pop af
        ld bc,0
        call print
        pop de
        pop hl
.line:  push hl
        push de
        ld a,d
        ld b,h
        ld c,0
        call print
        pop de
        pop hl
        inc d
        ld a,h
        add a,l
        ld h,a
        dec e
        jr nz,.line
        ret

keyspage:
        ld a,T_KEYS
        ld de,T_KEY0*256+KEYS
        ld hl,0x0302
        call page
anykey: ld a,T_ANYKEY
        ld b,23
        call row
        jp waitkey

help:   call keyspage
        ld a,T_RULES
        ld de,T_RULE0*256+RULES
        ld hl,0x0201
        call page
        jr anykey

story:  ld a,T_STORY
        ld de,T_TALE0*256+TALES
        ld hl,0x0902
        call page
        ld hl,scene0
        ld bc,48*256+16
        call scene
        jr anykey

ending: ld a,TUNE_NIGHT
        call play
        ld a,T_ENDING
        ld de,T_LAST0*256+LASTS
        ld hl,0x0D02
        call page
        ld hl,scene1
        ld bc,80*256+16
        call scene
        call sumup
        jr c,.key               ; a record is missing
        ld a,T_TOTAL
        ld bc,0x1500
        call print
.key:   call anykey
        jp title

; total = all records together. Carry when one is not known.
sumup:  ld hl,0
        ld (total),hl
        ld hl,best
        ld b,ROOMS
.next:  ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        or e
        scf
        ret z
        ld a,d
        cp 0xFF
        ccf
        ret c
        push hl
        ld hl,(total)
        add hl,de
        ld (total),hl
        pop hl
        djnz .next
        or a
        ret

; B pictures from HL on, from cell C on.
scene:  push bc
        push hl
        ld a,(hl)
        ld l,c
        call drawcell
        pop hl
        pop bc
        inc hl
        inc c
        djnz scene
        ret

; ---------------------------------------------------------------- password
; Nine letters of five bits. Each has the medals of two rooms and one bit of a sum over all of them, so one wrong
; letter, or two that changed places, never pass.
encode: ld hl,medals
        ld de,pass
        ld b,9
.pair:  ld a,(hl)
        inc hl
        add a,a
        add a,a
        add a,(hl)
        inc hl
        ld (de),a
        inc de
        djnz .pair
        call passsum
        ld de,pass
        ld bc,0x090B
.mix:   ld a,(de)
        srl h
        rr l
        jr nc,.zero
        or 16
.zero:  xor c
        ld (de),a
        inc de
        call nextmix
        djnz .mix
        ret

nextmix:
        ld a,c
        add a,13
        and 31
        ld c,a
        ret

; HL = the sum over the medals in pass
passsum:
        ld hl,0x01A5
        ld de,pass
        ld b,9
.next:  push bc
        ld b,h
        ld c,l
        add hl,hl               ; times 9: of all the factors tried the one that misses no typing error
        add hl,hl
        add hl,hl
        add hl,bc
        pop bc
        ld a,(de)
        and 15
        inc a
        add a,l
        ld l,a
        jr nc,.nc
        inc h
.nc:    inc de
        djnz .next
        ret

; The medals of the letters in pass go to got. Carry when it is no password.
decode: ld de,pass
        ld bc,0x090B
.mix:   ld a,(de)
        xor c
        ld (de),a
        inc de
        call nextmix
        djnz .mix
        call passsum
        ld de,pass
        ld b,9
        ld ix,got
.check: ld a,(de)
        inc de
        srl h
        rr l
        jr nc,.zero
        xor 16
.zero:  cp 16
        ccf
        ret c
        ld c,a
        and 3
        ld (ix+1),a
        ld a,c
        rrca
        rrca
        and 3
        ld (ix+0),a
        inc ix
        inc ix
        djnz .check
        ld hl,got               ; rooms open one after another: no medal behind a room without one
        ld bc,ROOMS*256+1
.row:   ld a,(hl)
        inc hl
        or a
        jr z,.empty
        dec c
        scf
        ret nz
        inc c
        jr .next
.empty: ld c,a
.next:  djnz .row
        or a
        ret

; Better medals from got are added. The password knows how many beats a room took only when that was par.
merge:  ld de,0
.room:  ld hl,medals
        add hl,de
        ld b,(hl)
        push hl
        ld hl,got
        add hl,de
        ld a,(hl)
        pop hl
        cp b
        jr c,.next
        jr z,.next
        ld (hl),a
        ld bc,0xFFFF
        cp 3
        jr nz,.unknown
        call parof
        ld c,a
        ld b,0
.unknown:
        ld hl,best
        add hl,de
        add hl,de
        ld (hl),c
        inc hl
        ld (hl),b
.next:  inc e
        ld a,e
        cp ROOMS
        jr c,.room
        ret

password:
        ld a,T_PASSKEYS
        ld b,23
        call row
.again: ld a,T_BLANK
        ld b,22
        call row
        ld a,T_PASS
        ld bc,0x1602
        call print
        ld a,c
        ld (passcol),a
        ld d,9
.line:  push de
        ld a,C_LINE
        call glyph
        pop de
        inc c
        dec d
        jr nz,.line
        xor a
        ld (typed),a
.key:   call mapkey
        cp SPACE
        jp z,cellar
        or a                    ; the key 0
        jr z,.delete
        ld hl,alphabet
        ld bc,32
        cpir
        jr nz,.key
        ld a,31
        sub c
        ld e,a                  ; its number
        call .place
        ld (hl),e
        ld a,e
        call letter
        ld hl,s_move
        call sound
        ld hl,typed
        inc (hl)
        ld a,(hl)
        cp 9
        jr c,.key
        call decode
        jr c,.wrong
        call merge
        ld hl,s_pick
        call sound
        jp hub
.wrong: ld a,T_WRONG
        ld b,22
        call row
        ld hl,s_no
        call sound
        call mapkey
        jp cellar
.delete:
        ld hl,typed
        ld a,(hl)
        or a
        jr z,.key
        dec (hl)
        call .place
        ld a,C_LINE
        call glyph
        jr .key
.place: ld a,(typed)            ; HL = where the next letter goes, B and C = where it is shown
        ld c,a
        ld b,0
        ld hl,pass
        add hl,bc
        ld a,(passcol)
        add a,c
        ld c,a
        ld b,22
        ret

; ---------------------------------------------------------------- a room
newroom:
        call fresh              ; what is pressed while the room is being drawn counts already
        ld a,(room)
        ld e,a
        ld d,0
        ld hl,roomtune
        add hl,de
        ld a,(hl)
        call play
        call loadroom
        call nudge
        jr nz,.greet
        ld a,(room)
        add a,T_NAME0
.greet: ld (msg),a
        jr shown
resume: call fresh
shown:  call redraw

main:   call getkey
        jr nz,.fresh
        ld a,(over)             ; the end of a room stays until a new press
        or a
        jr nz,.message
        ld a,(acting)           ; only the four directions repeat
        dec a
        cp 4
        jr nc,main
        ld hl,held              ; after 14 frames, then after 7
        dec (hl)
        jr nz,main
        ld (hl),7
        inc a
        jr .use
.fresh: ld hl,held
        ld (hl),14
.use:   ld b,a
        ld a,(over)
        or a
        jr z,.live
        ld a,(grace)
        or a
        jr nz,main
        ld a,b
        cp 13
        jr z,.help
        ld a,(over)
        cp 3
        jr z,.won
        ld a,b
        cp 10
        jr z,.map
        cp 12
        jr z,.undo
        cp 11
        jr z,.music
        jr newroom              ; caught: any other key tries again
.won:   ld a,(room)
        inc a
        cp ROOMS
        jp z,ending
        ld (pick),a
        xor a
        ld (inroom),a
        jp cellar
.message:
        ld hl,grace
        ld a,(hl)
        or a
        jr z,main
        dec (hl)
        jr main
.map:   ld a,(room)
        ld (pick),a
        ld a,1
        ld (inroom),a
        jp cellar
.help:  call help
        jp resume
.undo:  call undo
        jp main
.music: call hush
        ld a,(quiet)
        add a,T_MUSIC0
        ld (msg),a
        call hud
        jp main
.live:  ld a,b
        cp 8
        jp z,newroom            ; R
        cp 10
        jr z,.map
        cp 11
        jr z,.music
        cp 12
        jr z,.undo
        cp 13
        jr z,.help
        cp 9
        jp z,main
        cp 7
        jr z,.aim
        cp 5
        jr nc,.other
        dec a                   ; direction 0-3
        ld hl,aim
        ld b,(hl)
        ld (hl),0
        inc b
        dec b
        jr z,.act
        add a,4
        jr .act
.aim:   ld a,(carrots)
        or a
        jr nz,.has
        ld hl,s_no
        call sound
        jp main
.has:   ld a,(aim)
        xor 1
        ld (aim),a
        call hud
        call render
        jp main
.other: add a,3                 ; 5 -> 8 ears, 6 -> 9 wait
.act:   call turn
        ld a,20                 ; the end of a room stays 0.4 s at least, as in the original
        ld (grace),a
        ld a,(over)
        or a
        call nz,nokeys          ; a press made before the end was not an answer to it
        jp main

; A key that is still held from before does nothing until it is pressed again.
fresh:  halt
        call nokeys
        xor a
        ld (acting),a
        ret

redraw: call cls
        ld hl,SHOWN
        ld de,SHOWN+1
        ld bc,255
        ld (hl),0xFF
        ldir
        call hud
        jp render

; One player action with its sound, half step and picture. A = action.
turn:   ld (action),a
        call remember
        call mark
        ld a,(action)
        cp 8
        jr nc,.noface
        and 3
        ld (rface),a
        ld a,(action)
.noface:
        call beat
        cp 1
        jr nz,.taken
        ld hl,s_no
        call sound
        jr .show
.taken: push af
        call commit
        pop af
.shown: cp 2
        jr c,.sound
        ld (over),a
        call ended
.sound: ld hl,ev1
        ld a,(events)
        or (hl)
        ld (hl),a
        inc hl
        ld a,(events2)
        or (hl)
        ld (hl),a
        call sounds
        call halfstep
        ld a,(over)
        or a
        jr nz,.show
        ld a,(wading)
        or a
        jr z,.last
        call .show              ; in water everybody else moves twice
        call mark
        call second
        jr .shown
.last:  call hint
.show:  call hud
        jp render

mark:   ld hl,oldpos
        ld a,(randy)
        ld (hl),a
        inc hl
        ld a,(FOXES)
        ld (hl),a
        inc hl
        ld a,(FOXES+FOXSIZE)
        ld (hl),a
        ld a,(bat)
        ld (batold),a
        ret

; ---------------------------------------------------------------- U: the worlds before
; HL = place of world A
slot:   ld h,a
        ld l,0
        srl h
        rr l
        srl h
        rr l
        ld de,UNDO
        add hl,de
        ret

; The world goes to the next free place. It counts only when the action is taken, see `commit`.
remember:
        ld a,(undop)
        call slot
        ex de,hl
        ld hl,randy
        ld bc,WORLD1
        ldir
        ld hl,FOXES
        ld bc,2*FOXSIZE
        ldir
        ld hl,lamp
        ld bc,WORLD2
        ldir
        ret

; The action was taken: the world before it stays, and maybe it was the one the marks asked for.
commit: xor a
        ld (msg),a
        ld (ev1),a
        ld (ev2),a
        ld hl,undop
        ld a,(hl)
        inc a
        and 127
        ld (hl),a
        inc hl                  ; undon
        ld a,(hl)
        cp 128
        jr nc,.full
        inc (hl)
.full:  call guide
        cp 10
        ret nc
        ld hl,action
        cp (hl)
        ld hl,gpos
        jr z,.follows
        ld (hl),0xFE
.follows:
        inc (hl)
        ret

undo:   ld hl,undon
        ld a,(hl)
        or a
        ld hl,s_no
        jp z,sound
        ld hl,undon
        dec (hl)
        dec hl
        ld a,(hl)
        dec a
        and 127
        ld (hl),a
        call slot
        ld de,randy
        ld bc,WORLD1
        ldir
        ld de,FOXES
        ld bc,2*FOXSIZE
        ldir
        ld de,lamp
        ld bc,WORLD2
        ldir
        ld a,(over)
        cp 2
        ld a,0
        call z,nudge            ; only when he comes back from being caught
        or a
        jr nz,.say
        ld a,T_UNDONE
.say:   ld (msg),a
        xor a
        ld (over),a
        ld (aim),a
        ld (events2),a
        ld (seer),a
        call buildbase
        ld hl,s_undo
        call sound
        call hud
        jp render

; ---------------------------------------------------------------- the marks of the first two rooms
; A = the action they ask for, 0xFF when he has left them, 0xFE where there are none.
guide:  ld a,(room)
        cp GUIDED
        ld a,0xFE
        ret nc
        ld a,(gpos)
        cp 0xFF
        ret z
        ld e,a
        ld d,0
        ld a,(room)
        add a,a
        ld hl,guides
        add a,l
        ld l,a
        jr nc,.nc
        inc h
.nc:    ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        add hl,de
        ld a,(hl)
        ret

; The cell they point at.
nextmark:
        call guide
        cp 8
        ret nc
        cp 4
        jr nc,.throw
        call delta
        ld a,(randy)
        add a,(hl)
        jr .here
.throw: sub 4
        call landing            ; there is no lamp in these rooms
.here:  ld l,a
        ld a,P_GUIDE
        jp aims.mark

; ---------------------------------------------------------------- the end of a room, A = 2 caught, 3 won
ended:  ld hl,room
        ld e,(hl)
        ld d,0
        cp 3
        jr z,.won
        ld hl,catches
        add hl,de
        inc (hl)
        jr nz,.few
        dec (hl)
.few:   call why
        ld (msg),a
        ret
.won:   push de
        call medal
        pop de
        ld a,T_RESULT0-1
        add a,c
        ld (msg),a
        ld hl,medals
        add hl,de
        ld a,c
        cp (hl)
        ret c                   ; a better one is known
        ld (hl),a
        ld hl,best
        add hl,de
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        ld a,d
        or e
        ld bc,(beats)
        jr z,.first
        ex de,hl                ; HL = the old record
        scf
        sbc hl,bc               ; old - 1 - new
        ex de,hl
        ret c
.first: ld (hl),b
        dec hl
        ld (hl),c
        ld a,1
        ld (newrec),a
        ret

; C = 3 on par, 2 within a quarter of it, 1 escaped
medal:  ld c,3
        ld a,(par)
        ld e,a
        ld d,0
        ld hl,(beats)
        or a
        sbc hl,de
        ret z
        ret c
        dec c
        add hl,de
        add hl,hl
        add hl,hl
        push hl                 ; beats * 4
        ld h,d
        ld l,e
        add hl,hl
        add hl,hl
        add hl,de               ; par * 5
        pop de
        or a
        sbc hl,de
        ret nc
        dec c
        ret

; A = the text that says what gave him away. Every reason is tried, not guessed: the same fox looks again with his
; ears the other way (src/stealth/caught.ts).
why:    ld a,(events2)
        and 32
        jr z,.fox
        ld a,(batmode)
        or a
        ld a,T_WHY0+7
        ret nz
        inc a
        ret
.fox:   ld a,(randy)
        ld c,a
        call bumped
        ld a,T_WHY0+6
        ret z
        ld ix,(seerfox)
        call spots
        dec a
        ld a,T_WHY0
        ret z                   ; right in front of its nose
        ld a,(randy)
        ld l,a
        ld h,MAP/256
        ld b,(hl)
        ld a,(ears)
        or a
        jr z,.up
        ld a,b
        cp LITSH
        ld a,T_WHY0+1
        ret z
        inc a
        ret
.up:    push bc
        call lowered
        pop bc
        ld a,T_WHY0+5
        ret nz
        ld a,b
        cp SHADOW
        ld a,T_WHY0+3
        ret z
        ld a,b
        cp LITSH
        ld a,T_WHY0+3
        ret z
        inc a
        ret

; Would fox IX see him with his ears down? Z = no.
lowered:
        ld a,1
        ld (ears),a
        ld (sighte),a
        call spots
        push af
        xor a
        ld (ears),a
        ld (sighte),a
        pop af
        ret

; A = what this room wants when it has caught him three times, one thing after another. Z = nothing to say yet.
nudge:  ld a,(room)
        ld e,a
        ld d,0
        ld hl,catches
        add hl,de
        ld a,(hl)
        sub NUDGE
        jr nc,.stuck
        xor a
        ret
.stuck: ld hl,wants             ; five bytes a room: how many, which
        add hl,de
        add hl,de
        add hl,de
        add hl,de
        add hl,de
        ld b,(hl)
.mod:   sub b
        jr nc,.mod
        add a,b
        inc a
        ld e,a
        add hl,de
        ld a,(hl)
        add a,T_WANT0
        ret

; ---------------------------------------------------------------- the rules, said once
; Each at the moment it first matters, in the order in which a player needs them (src/stealth/main.ts, hint).
hint:   ld a,(FOXES+MODE)
        cp SUSPECT
        jr z,.seen
        ld a,(nfox)
        dec a
        jr z,.calm
        ld a,(FOXES+FOXSIZE+MODE)
        cp SUSPECT
        jr nz,.calm
.seen:  ld a,(room)             ; the second room cannot be crossed unseen, so there it is said every time
        cp GUIDED
        jr nc,.warn
        ld a,1
        ld (said),a
        ld a,T_SPOTTED
        ld (msg),a
        ret
.warn:  ld b,0
        call .once
.calm:  ld a,(ears)
        or a
        jr nz,.down
        call .dark
        jr z,.events
        ld ix,FOXES             ; does one see him only because his ears stick out?
        ld a,(nfox)
        ld b,a
.fox:   push bc
        call spots
        jr z,.next
        call lowered
        jr nz,.next
        ld b,1
        call .maybe
.next:  ld de,FOXSIZE
        add ix,de
        pop bc
        djnz .fox
        ld a,(msg)
        or a
        ret nz
        jr .events
.down:  call .dark
        cp LITSH
        ld b,2
        call z,.once
.events:
        ld a,(ev2)
        ld b,3
        bit 1,a
        call nz,.once
        ld a,(ev2)
        ld b,4
        bit 2,a
        call nz,.once
        ld a,(ears)
        ld hl,batmode
        or (hl)                 ; ears up and a bat asleep
        jr nz,.awake
        ld a,(bat)
        or a
        jr z,.awake
        ld d,a
        ld a,(randy)
        ld e,a
        call apart
        cp 5
        ld b,5
        call c,.once
.awake: ld a,(ev2)
        ld b,6
        bit 3,a
        call nz,.once
        ld a,(ears)
        or a
        jr nz,.carrot
        call .dark
        ld b,7
        call z,.once
.carrot:
        ld a,(ev1)
        bit 2,a
        ret z
        ld a,(ev2)
        ld b,8
        bit 6,a
        ret z
.maybe: ld hl,said              ; rule B, if it has not been said
        ld e,b
        ld d,0
        add hl,de
        ld a,(hl)
        or a
        ret nz
        inc (hl)
        ld a,T_HINT0
        add a,b
        ld (msg),a
        ret
.once:  call .maybe             ; the same, and then nothing else
        ld a,(msg)
        or a
        ret z
        pop hl
        ret
.dark:  ld a,(randy)            ; Z when he stands in a shadow, lit or not. A = the kind of the cell
        ld l,a
        ld h,MAP/256
        ld a,(hl)
        cp SHADOW
        ret z
        cp LITSH
        ret

; ---------------------------------------------------------------- rulebook
; A: 0-3 move, 4-7 throw, 8 ears, 9 wait. Returns A: 0 ok, 1 blocked, 2 caught, 3 won.
beat:   ld b,a
        xor a
        ld (events),a
        ld (events2),a
        ld (noise),a
        ld (bsound),a
        ld (listen),a
        ld (wading),a
        ld (seer),a
        ld h,a
        ld l,a
        ld (batpath),hl         ; a beat that ends at once must not repeat the last flight
        ld a,6
        ld (range),a
        ld a,b
        cp 4
        jr c,b_move
        cp 8
        jp c,b_throw
        jp nz,b_world
        ld hl,ears
        ld a,(hl)
        xor 1
        ld (hl),a
        ld a,2
        ld (sneak),a
        ld (events),a
        jp b_world

b_blocked:
        ld a,1
        ret

b_move: call delta
        ld a,(randy)
        add a,(hl)
        ld c,a
        ld l,a
        ld h,MAP/256
        ld a,(hl)
        or a
        jr z,b_blocked
        cp COVER
        jr z,b_blocked
        cp LAMP
        jr z,b_blocked
        cp GRATE
        jr nz,.way
        ld a,(pulled)
        or a
        jr z,b_blocked
.way:   ld a,(ears)
        or a
        jr z,.go
        ld a,(sneak)
        or a
        jr z,b_blocked
        dec a
        ld (sneak),a
.go:    ld a,c
        ld (randy),a
        ld a,1
        ld (events),a
        call bumped
        jp z,b_caught
        ld a,(bat)
        cp c
        jp z,b_bitten
        ld a,(ears)
        or a
        jr nz,.quiet
        ld a,c
        ld (bsound),a
.quiet: ld l,c
        ld h,MAP/256
        ld a,(hl)
        ld hl,events2
        cp WATER
        jr nz,.dry
        ld a,1
        ld (wading),a
        set 3,(hl)
        jr .soft
.dry:   cp FLOOR
        jr nc,.soft
        cp BOARD
        ld a,c                  ; a board or the lever: a noise under his own feet
        ld (noise),a
        ld (bsound),a
        ld a,1
        ld (listen),a
        jr nz,.lever
        ld a,4
        ld (range),a
        set 1,(hl)
        jr .soft
.lever: set 2,(hl)
        ld hl,pulled
        xor (hl)
        ld (hl),a
        push bc
        call buildbase
        pop bc
.soft:  ld a,c
        call finditem
        jr nz,.noitem
        ld (hl),0
        ld hl,carrots
        inc (hl)
        ld hl,events
        set 3,(hl)
.noitem:
        ld l,c
        ld h,MAP/256
        ld a,(hl)
        cp DOOR
        jr nz,b_world
        call incbeats
        ld a,3
        ret

b_throw:
        sub 4
        ld b,a
        ld a,(carrots)
        or a
        jp z,b_blocked
        ld a,b
        call landing
        jr c,.lamp
        jp z,b_blocked
        ld (noise),a
        ld c,a
        xor a
        call finditem           ; a free slot
        ld (hl),c
        jr .thrown
.lamp:  ld a,c                  ; the crash is heard from the foot of the lamp
        or a
        jr nz,.foot
        ld a,(randy)
.foot:  ld (noise),a
        xor a
        ld (lamp),a
        ld hl,events2
        set 0,(hl)
        call buildbase
.thrown:
        ld hl,carrots
        dec (hl)
        ld a,4
        ld (events),a
        ld a,(noise)
        ld (bsound),a

b_world:
        ld a,(noise)
        or a
        jr z,.bat
        ld ix,FOXES
        ld a,(nfox)
        ld b,a
.hear:  push bc
        call hears
        jr nc,.deaf
        ld hl,events2
        set 6,(hl)
        ld a,(noise)
        ld (ix+TARGET),a
        ld a,(listen)
        ld (ix+TIMER),a
        ld a,DIVERT
        call setmode
.deaf:  ld de,FOXSIZE
        add ix,de
        pop bc
        djnz .hear
.bat:   ld a,(bsound)
        or a
        jr z,.go
        ld e,a
        ld a,(bat)
        or a
        jr z,.go
        ld d,a
        call apart
        cp 5
        jr nc,.go
        ld a,e
        ld (batgoal),a
        ld a,FLY
        ld (batmode),a
        ld hl,events2
        set 4,(hl)
.go:    call incbeats
        jr world

; The second half of a step into water: nobody acts, everybody else moves.
second: xor a
        ld (wading),a
        ld (events),a
        ld (events2),a

; Everybody else moves, then contact and sight. Returns A: 0 ok, 2 caught.
world:  ld ix,FOXES
        ld a,(nfox)
        ld b,a
.walk:  push bc
        call advance
        ld de,FOXSIZE
        add ix,de
        pop bc
        djnz .walk
        call flybat
        ld a,(randy)
        ld c,a
        call bumped
        jr z,hit
        ld hl,(batpath)
        ld a,l
        cp c
        jr z,bite
        ld a,h
        cp c
        jr z,bite
        ld a,(ears)
        ld (sighte),a
        ld ix,FOXES
        ld a,(nfox)
        ld b,a
.look:  push bc
        ld a,(ix+MODE)
        cp EAT
        jr z,.next
        call spots              ; NZ = seen, A = 1 when right in front
        jr nz,.seen
        ld a,(ix+MODE)
        cp SUSPECT
        jr nz,.next
        ld a,(ix+RESUME)
        ld (ix+MODE),a
        ld hl,events
        set 5,(hl)
        jr .next
.seen:  dec a
        jr z,.caught
        ld a,(ix+MODE)
        cp SUSPECT
        jr z,.caught
        ld (ix+RESUME),a
        ld (ix+MODE),SUSPECT
        ld hl,events
        set 4,(hl)
.next:  ld de,FOXSIZE
        add ix,de
        pop bc
        djnz .look
        xor a
        ret
.caught:
        pop bc
        ld (seerfox),ix
        ld a,(ix+CELL)
        ld (seer),a
        jr hit

b_bitten:
        ld hl,events2
        set 5,(hl)
b_caught:
        call incbeats
hit:    ld a,2
        ret
bite:   ld hl,events2
        set 5,(hl)
        jr hit

incbeats:
        ld hl,(beats)
        inc hl
        ld a,(wading)           ; a step into water costs two
        or a
        jr z,.dry
        inc hl
.dry:   ld (beats),hl
        ret

; HL = address of the step for direction A
delta:  ld hl,deltas
        add a,l
        ld l,a
        ret nc
        inc h
        ret

; Z when a fox stands on cell C
bumped: ld a,(FOXES)
        cp c
        ret z
        ld a,(nfox)
        dec a
        jr z,.one
        ld a,(FOXES+FOXSIZE)
        cp c
        ret
.one:   inc a                   ; NZ
        ret

; Z and HL = slot when A is among the carrots on the floor
finditem:
        ld hl,items
        ld b,4
.loop:  cp (hl)
        ret z
        inc hl
        djnz .loop
        ret                     ; NZ from the last compare

; A = direction. Returns A = cell a thrown carrot reaches, Z = nowhere, C = the last cell it passed.
; Carry when it hits the burning lamp.
landing:
        call delta
        ld e,(hl)
        ld a,(randy)
        ld l,a
        ld h,MAP/256
        ld bc,0x0300
.fly:   ld a,l
        add a,e
        ld l,a
        ld a,(hl)
        or a
        jr z,.stop
        cp COVER
        jr z,.stop
        cp LAMP
        jr z,.lamp
        ld c,l
        djnz .fly
.stop:  ld a,c
        or a
        ret
.lamp:  ld a,(lamp)             ; one that is out is only a post
        cp l
        jr nz,.stop
        scf
        ret

; Carry when the fox IX hears (noise) and can walk there.
hears:  ld a,(ix+MODE)
        cp DIVERT
        jr z,.no
        cp EAT
        jr z,.no
        ld a,(noise)
        ld e,a
        ld d,(ix+CELL)
        call apart
        ld hl,range
        cp (hl)
        ret nc
        ld a,d
        cp e
        scf
        ret z
        call nextstep
        ccf
        ret
.no:    or a
        ret

; A = steps between the cells D and E, walls ignored.
apart:  ld a,e
        and 15
        ld c,a
        ld a,d
        and 15
        sub c
        jr nc,.x
        neg
.x:     ld c,a
        ld a,e
        and 0xF0
        ld b,a
        ld a,d
        and 0xF0
        sub b
        jr nc,.y
        neg
.y:     rrca
        rrca
        rrca
        rrca
        add a,c
        ret

; First cell of a shortest fox path from D to E in A. Carry = no path.
; Breadth first from the goal, stopping as soon as D is reached; ties up, right, down, left.
nextstep:
        ld a,d
        cp e
        scf
        ret z
        ld l,e
        ld h,MAP/256
        ld a,(hl)
        dec a
        cp 5
        ccf
        ret c
        ld bc,0x0501            ; kinds 1-5

; Breadth first from E until D turns up, through B kinds from C on. A = first cell from D, carry = no way.
flood:  ld a,c
        ld (floodgoal.low+1),a
        ld a,b
        ld (floodgoal.many+1),a
        call wipe
        jr floodgoal

wipe:   ld hl,DIST
        ld a,11
        ld b,0
.clear: ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        ld (hl),b
        inc l
        dec a
        jr nz,.clear
        ret

floodgoal:
        ld l,e
        ld (hl),1
        ld a,e
        ld (QUEUE),a
        ld bc,0x0001            ; B = head, C = tail
.loop:  ld a,b
        cp c
        scf
        ret z
        ld h,QUEUE/256
        ld l,b
        inc b
        ld l,(hl)
        ld h,DIST/256
        ld e,(hl)
        inc e
        ld a,l
        sub 16
        ld l,a
        call .try
        add a,17
        ld l,a
        call .try
        add a,15
        ld l,a
        call .try
        sub 17
        ld l,a
        call .try
        jr .loop
.try:   ld h,DIST/256
        ld a,(hl)
        or a
        ld a,l
        ret nz
        ld h,MAP/256
        ld a,(hl)
.low:   sub 1
.many:  cp 5
        ld a,l
        ret nc
        ld h,DIST/256
        ld (hl),e
        cp d
        jr z,.found
        ld h,QUEUE/256
        ld l,c
        ld (hl),a
        inc c
        ret
.found: pop hl                  ; drop the return into .loop
        dec e

; A = the first neighbour of D, up right down left, that is E steps away. No carry.
downhill:
        ld h,DIST/256
        ld a,d
        sub 16
        ld l,a
        ld a,(hl)
        cp e
        jr z,.this
        ld a,l
        add a,17
        ld l,a
        ld a,(hl)
        cp e
        jr z,.this
        ld a,l
        add a,15
        ld l,a
        ld a,(hl)
        cp e
        jr z,.this
        ld a,l
        sub 17
        ld l,a
.this:  ld a,l
        or a                    ; carry off
        ret

; One beat of the fox IX.
advance:
        ld a,(ix+MODE)
        or a
        jr z,patrolstep
        dec a
        ret z                   ; suspicious stands still
        dec a
        jr z,.divert
        dec a
        jr nz,returnstep
        ld a,(ix+TIMER)
        or a
        jr z,returnstep
.wait:  dec (ix+TIMER)
        ret
.divert:
        ld a,(ix+TIMER)         ; it stands and listens first
        or a
        jr nz,.wait
        ld d,(ix+CELL)
        ld e,(ix+TARGET)
        ld a,d
        cp e
        jr z,.there
        call nextstep
        jr c,returnstep
        call moveto
        cp (ix+TARGET)
        ret nz
        call finditem
        jr z,.bite
        ld a,RETURN
        jr setmode
.there: call finditem
        jr nz,returnstep
.bite:  ld (hl),0
        ld (ix+TIMER),1
        ld hl,events
        set 6,(hl)
        ld a,EAT
setmode:
        ld (ix+MODE),a
        ld (ix+RESUME),a
        ret

returnstep:
        ld l,(ix+RLO)
        ld h,(ix+RHI)
        ld e,(ix+RIDX)
        ld d,0
        add hl,de
        ld e,(hl)               ; home
        ld d,(ix+CELL)
        ld a,d
        cp e
        jr z,patrolstep
        push de
        call nextstep
        pop de
        jr c,.stay
        call moveto
        cp e
        ld a,PATROL
        jr z,setmode
.stay:  ld a,RETURN
        jr setmode

patrolstep:
        ld a,(ix+RLEN)
        dec a
        jr nz,.walks
        ld a,(ix+PFACE)
        ld (ix+FACE),a
        xor a
        jr setmode
.walks: ld a,(ix+RIDX)
        inc a
        cp (ix+RLEN)
        jr c,.ok
        xor a
.ok:    ld (ix+RIDX),a
        ld l,(ix+RLO)
        ld h,(ix+RHI)
        ld e,a
        ld d,0
        add hl,de
        bit 7,(ix+PFACE)
        jr nz,.turns
        ld a,(hl)
        call moveto
        xor a
        jp setmode
.turns: ld e,(ix+RLEN)          ; a guard on the spot: where it looks stands behind its cells
        add hl,de
        ld a,(hl)
        ld (ix+FACE),a
        xor a
        jp setmode

; One beat of the bat: up to two cells, kept in batpath for the bite.
flybat: ld hl,0
        ld (batpath),hl
        ld a,(bat)
        or a
        ret z
        ld d,a
        ld a,(batmode)
        or a
        ret z
        dec a
        jr z,.fly
        dec a
        jr nz,.home
        ld hl,battime
        ld a,(hl)
        or a
        jr z,.home
        dec (hl)
        ret
.fly:   ld a,(batgoal)
        call .wings
        jr c,.home              ; no way to the sound
        ret nz
        ld a,1
        ld (battime),a
        inc a                   ; CIRCLE
        jr .mode
.home:  ld a,HOME
        ld (batmode),a
        ld a,(bathome)
        call .wings
        ret c
        ret nz
        xor a                   ; ROOST
.mode:  ld (batmode),a
        ret
.wings: ld e,a                  ; from D to E: Z = there, NZ = on the way, carry = no way
        ld a,d
        cp e
        ret z
        push de
        ld bc,0x0403            ; kinds 3-6
        call flood
        pop bc                  ; C = goal
        ret c
        ld (batpath),a
        ld (bat),a
        cp c
        ret z
        ld d,a
        dec e
        call downhill
        ld (batpath+1),a
        ld (bat),a
        cp c
        ret z
        or c
        ret

; Fox IX steps to cell A and faces that way. Keeps A and E.
moveto: ld b,a
        sub (ix+CELL)
        ld (ix+CELL),b
        ld c,0
        cp 0xF0
        jr z,.set
        inc c
        cp 1
        jr z,.set
        inc c
        cp 16
        jr z,.set
        inc c
        cp 0xFF
        jr nz,.keep
.set:   ld (ix+FACE),c
.keep:  ld a,b
        ret

; NZ when the fox IX sees Randy; A = 1 right in front, 2 further away.
spots:  ld a,(randy)
        sub (ix+CELL)
        ld c,a
        call cone
.find:  ld a,(hl)               ; offset, path length, path cells
        inc hl
        or a
        ret z                   ; end of the table: not in the cone
        cp c
        ld b,(hl)
        inc hl
        jr z,.in
        ld a,b
        add a,l
        ld l,a
        jr nc,.find
        inc h
        jr .find
.in:    ld a,b
        or a
        jr z,.front
        call blocked
        ret z
        ld a,(ears)
        or a
        jr z,.far
        ld a,(randy)
        ld l,a
        ld h,MAP/256
        ld a,(hl)
        cp SHADOW
        ret z                   ; hidden in the dark
.far:   ld a,2
        or a
        ret
.front: inc a
        ret

; HL = sight table for the way fox IX faces
cone:   ld a,(ix+FACE)
        add a,a
        ld hl,cones
        add a,l
        ld l,a
        jr nc,.nc
        inc h
.nc:    ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret

; B path cells at HL seen from fox IX. Z = something blocks. HL ends behind the path.
blocked:
        ld d,MAP/256
        push bc
        ld c,0
.loop:  ld a,(hl)
        inc hl
        add a,(ix+CELL)
        ld e,a
        ld a,(de)
        or a
        jr z,.stop
        cp COVER
        jr nz,.pass
        ld a,(sighte)
        or a
        jr z,.pass
.stop:  ld c,1
.pass:  djnz .loop
        ld a,c
        pop bc
        xor 1
        ret

; ---------------------------------------------------------------- room
loadroom:
        xor a
        ld hl,VARS
        ld b,WORLD1
.zero:  ld (hl),a
        inc hl
        djnz .zero
        ld hl,MORE
        ld b,MORESIZE
.more:  ld (hl),a
        inc hl
        djnz .more
        ld (over),a
        ld (aim),a
        ld a,2
        ld (sneak),a
        ld (rface),a
        ld hl,MAP
        ld de,MAP+1
        ld bc,255
        ld (hl),0
        ldir
        ld a,(room)
        inc a
        ld (roomno),a
        dec a
        add a,a
        ld hl,rooms
        ld e,a
        ld d,0
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        ex de,hl                ; HL = room record: par, carrots, Randy, carrot on the floor, bat
        ld a,(hl)
        ld (par),a
        inc hl
        ld a,(hl)
        ld (carrots),a
        inc hl
        ld a,(hl)
        ld (randy),a
        inc hl
        ld a,(hl)
        ld (items),a
        inc hl
        ld a,(hl)
        ld (bat),a
        ld (bathome),a
        inc hl
        ld de,MAP               ; 88 bytes, high nibble is the left cell
        ld b,88
.unpack:
        ld a,(hl)
        rrca
        rrca
        rrca
        rrca
        call .tile
        ld a,(hl)
        inc hl
        call .tile
        djnz .unpack
        ld a,(hl)
        inc hl
        ld (nfox),a
        ld b,a
        ld ix,FOXES
        ld (ix+FOXSIZE),0
.fox:   push bc
        ld a,(hl)
        ld (ix+PFACE),a
        and 3
        ld (ix+FACE),a
        inc hl
        ld b,(hl)
        ld (ix+RLEN),b
        inc hl
        ld (ix+RLO),l
        ld (ix+RHI),h
        ld a,(hl)
        ld (ix+CELL),a
        xor a
        ld (ix+MODE),a
        ld (ix+RESUME),a
        ld (ix+TIMER),a
        ld (ix+TARGET),a
        ld (ix+RIDX),a
        ld e,b
        ld d,a
        add hl,de
        bit 7,(ix+PFACE)
        jr z,.walks
        add hl,de               ; its facings
.walks: ld de,FOXSIZE
        add ix,de
        pop bc
        djnz .fox
        jr buildbase
.tile:  and 15
        ld (de),a
        cp LAMP
        jr nz,.post
        ld a,e
        ld (lamp),a
.post:  inc e
        ret

; BASE from MAP: walls, the light of the lamp, an open grate. The light goes three steps through anything
; but a wall, and takes the shadow away. Runs again when the lamp breaks and when the lever moves.
buildbase:
        ld a,(lamp)
        or a
        jr nz,.burns
        call wipe
        jr .start
.burns: ld e,a
        ld d,0                  ; nobody to find: flood all of it
        ld bc,0xFF01
        call flood              ; DIST = steps from the lamp + 1
.start: ld hl,MAP
.cell:  ld a,(hl)
        or a
        jr z,.wall
        ld c,a
        call .light
        ld b,a                  ; LIT or 0
        ld a,c
        cp SHADOW
        jr z,.shade
        cp LITSH
        jr nz,.solid
.shade: ld c,SHADOW
        bit 7,b
        jr z,.dark
        dec c
.dark:  ld (hl),c
.solid: ld a,c
        dec a
        cp P_DOOR               ; the way out keeps its own green
        jr z,.put
        cp P_LAMP
        jr nz,.grate
        ld a,(lamp)
        cp l
        ld a,P_LAMP
        jr nz,.put
        ld a,P_LAMPON
        jr .put
.grate: cp P_GRATE
        jr nz,.lit
        ld a,(pulled)
        or a
        ld a,P_GRATE
        jr z,.lit
        ld a,P_OPEN
.lit:   or b
.put:   ld h,BASE/256
        ld (hl),a
        ld h,MAP/256
        inc l
        ld a,l
        cp 176
        jr c,.cell
        ret
.wall:  ld de,deltas            ; the four sides, then the corners
        ld bc,0x0800            ; C: bit 7 = light falls on it, bit 0 = touches the room
.near:  ld a,(de)
        inc de
        push hl
        add a,l
        ld l,a
        ld a,(hl)
        or a
        jr z,.n
        set 0,c
        ld a,b
        cp 5
        jr c,.n
        call .light
        or c
        ld c,a
.n:     pop hl
        djnz .near
        ld a,c
        and LIT
        ld b,a
        ld a,P_ROCK
        bit 0,c
        jr z,.put
        ld a,l                  ; bricks show where the cell below is open
        add a,16
        ld e,a
        ld d,h
        ld a,(de)
        or a
        ld a,P_TOP
        jr z,.lit
        ld a,P_FACE
        jr .lit
.light: ld h,DIST/256           ; A = LIT when the lamp reaches cell L
        ld a,(hl)
        ld h,MAP/256
        sub 2
        cp 3
        ld a,0
        ret nc
        ld a,LIT
        ret

; ---------------------------------------------------------------- picture
render: ld hl,BASE
        ld de,VIEW
        ld bc,176
        ldir
        ld de,items
        ld b,4
.item:  ld a,(de)
        inc de
        or a
        jr z,.none
        ld l,a
        ld a,P_CARR
        call put
.none:  djnz .item
        ld h,b
        ld l,b
        ld (arrow),hl
        ld (arrow+2),hl
        ld a,(over)
        or a
        jr nz,.actors
        ld a,(ears)
        or a
        call z,intel
.actors:
        ld ix,FOXES
        ld a,(nfox)
        ld b,a
.fox:   push bc
        call foxpic
        ld e,a
        ld l,(ix+CELL)
        ld h,VIEW/256
        ld a,(hl)
        sub P_FEED              ; two on one cell: 0 the first one eats, 1-4 it is suspicious
        cp 5
        jr nc,.mine
        or a
        ld a,P_FEED
        jr z,.than
        inc a
.than:  cp e                    ; the one that matters more is seen, of equal ones the later
        jr z,.mine
        jr nc,.first
.mine:  ld (hl),e
.first: ld de,FOXSIZE
        add ix,de
        pop bc
        djnz .fox
        ld a,(events2)          ; the bat that bit him is in his own picture
        and 32
        jr nz,.nobat
        ld a,(bat)
        or a
        jr z,.nobat
        ld e,a
        ld a,(batmode)
        or a
        ld a,P_BAT
        jr nz,.wings
        ld a,(randy)            ; asleep, but does it hear a step from here?
        ld d,a
        call apart
        cp 5
        ld a,P_ROOST
        jr nc,.wings
        inc a
.wings: ld c,a
        ld l,e
        ld h,VIEW/256
        ld a,(hl)
        sub P_SUSP              ; only a suspicious fox matters more than the bat
        cp 4
        jr c,.nobat
        ld (hl),c
.nobat: ld a,(seer)             ; the fox that saw him flashes
        or a
        call nz,blink
        ld a,(over)
        cp 2
        jr z,.hit
        call randypic
        jr .stand
.hit:   ld hl,(randy)
        ld c,l
        call bumped
        ld a,P_HIT+1
        jr z,.stand
        ld a,(events2)
        and 32
        ld a,P_HIT+2
        jr nz,.stand
        ld a,P_HIT
.stand: ld hl,(randy)
        call put
        ld a,(over)
        or a
        jr nz,.ready
        ld a,(aim)
        or a
        call nz,aims            ; on top of everybody
        call nextmark
.ready: halt
        ld l,0                  ; draw only what changed
.diff:  ld h,VIEW/256
        ld a,(hl)
        inc h
        cp (hl)
        jr z,.same
        ld (hl),a
        push hl
        call drawcell
        pop hl
.same:  inc l
        ld a,l
        cp 176
        jr c,.diff
        ld hl,(arrow+2)         ; next to a guard about to turn: which way
        call .turn
        ld hl,(arrow)
.turn:  ld a,l
        or a
        ret z
        push hl
        sub 16
        ld l,a
        ld h,VIEW/256
        ld a,(hl)
        and 63
        sub P_ROOST
        cp P_ROCK-P_ROOST
        ld a,1                  ; the lower half of the cell above the guard
        jr nc,.above
        ld a,l                  ; somebody stands there: the upper half of the cell below
        add a,32
        ld l,a
        xor a
.above: ld h,SHOWN/256
        ld (hl),0xFF
        push af
        call drawcell.place
        pop af
        add a,b
        ld b,a
        pop af                  ; the way
        add a,a
        add a,a
        add a,a
        add a,a
        ld e,a
        ld d,0
        ld hl,arrows
        add hl,de
        ex de,hl
        ld hl,arrowink
        jp drawat.pair

; Picture A goes to cell L. What lies in water keeps the blue around it.
put:    ld c,a
        ld h,MAP/256
        ld a,(hl)
        cp WATER
        ld a,c
        jr nz,.dry
        or BOTH
.dry:   ld h,VIEW/256
        ld (hl),a
        ret

; The animal on cell A flashes.
blink:  ld l,a
        ld h,VIEW/256
        ld a,(hl)
        or BOTH
        ld (hl),a
        ret

foxpic: ld a,(ix+MODE)
        cp EAT
        ld a,P_FEED
        ret z
        ld a,(ix+MODE)
        dec a                   ; SUSPECT is 1
        ld a,P_SUSP
        jr z,.a
        ld a,P_FOX
.a:     add a,(ix+FACE)
        ret

randypic:
        ld a,(ears)
        or a
        ld a,P_RANDY
        jr z,.a
        ld a,P_RANDY+4
.a:     ld hl,rface
        add a,(hl)
        ret

; With the ears up Randy hears where every fox looks and where it goes next.
intel:  xor a
        ld (sighte),a
        ld ix,FOXES
        ld a,(nfox)
        ld b,a
.fox:   push bc
        ld a,(ix+MODE)
        cp EAT
        jp z,.skip
        call cone
.cell:  ld a,(hl)
        inc hl
        or a
        jr z,.steps
        add a,(ix+CELL)
        ld c,a
        ld b,(hl)
        inc hl
        ld a,b
        or a
        jr z,.free
        call blocked
        jr z,.cell
.free:  ld e,c
        ld d,VIEW/256
        ld a,(de)
        and 0x7F
        cp P_FLOOR
        jr c,.tint              ; a board, the lever
        cp P_SHAD+1
        jr nc,.high
        cp P_SHAD
        ld a,P_CONE
        jr nz,.put
        inc a
        jr .put
.high:  cp P_OPEN
        jr z,.tint
        cp P_GRATE
        jr c,.cell              ; a crate, the lamp
        cp P_DOOR+1
        jr nc,.cell             ; a carrot or a mark
.tint:  or WATCHED
.put:   ld (de),a
        jr .cell
.steps: push ix
        pop hl
        ld de,SPARE
        ld bc,FOXSIZE
        ldir
        push ix
        ld hl,(items)
        push hl
        ld hl,(items+2)
        push hl
        ld a,(events)
        push af
        ld ix,SPARE
        ld b,(ix+CELL)
        ld c,(ix+FACE)
        push bc
        call advance
        pop bc
        ld a,b
        cp (ix+CELL)
        jr nz,.moves
        ld a,(ix+FACE)
        cp c
        jr z,.moves
        ld hl,(arrow)           ; the arrow of the first guard moves to the second place
        ld (arrow+2),hl
        ld h,a
        ld l,b
        ld (arrow),hl
.moves: ld c,P_NEXT1
        call .mark
        call advance
        ld c,P_NEXT2
        call .mark
        pop af
        ld (events),a
        pop hl
        ld (items+2),hl
        pop hl
        ld (items),hl
        pop ix
.skip:  ld de,FOXSIZE
        add ix,de
        pop bc
        dec b
        jp nz,.fox
        ret
.mark:  ld l,(ix+CELL)
        ld h,VIEW/256
        ld a,(hl)
        cp P_CARR
        ret z
        cp P_NEXT1
        ret z
        ld (hl),c
        ret

aims:   ld b,4
.dir:   push bc
        ld a,b
        dec a
        call landing
        jr c,.lamp
        jr z,.no
        ld l,a
        ld a,P_AIM
        call .mark
        jr .no
.lamp:  ld l,a
        ld a,P_AIML
        call .mark
        ld l,0
.won:   ld h,MAP/256            ; the shadows this carrot would buy
        ld a,(hl)
        cp LITSH
        jr nz,.w
        call .taken
        jr nc,.w
        cp P_AIM                ; where a carrot can land matters more
        jr z,.w
        ld (hl),P_WON
.w:     inc l
        jr nz,.won
.no:    pop bc
        djnz .dir
        ret
.mark:  ld c,a                  ; an animal on the cell flashes instead
        call .taken
        ld a,l
        jp nc,blink
        ld a,c
        jp put
.taken: ld h,VIEW/256           ; NC: somebody stands on cell L
        ld a,(hl)
        and 63
        cp P_ROOST
        ret

; Everybody who moved is shown once half way: 8 pixels, exactly one attribute cell. First all of them leave
; their cells, then all are drawn, so nobody cuts anybody.
halfstep:
        ld hl,(batpath)
        ld a,(batold)
        ld b,a
        ld c,l
        ld a,l
        or a
        call nz,.lift
        ld hl,.lift
        call .all
        ld ix,FOXES             ; the fox that stays where the other one or the bat has just left
        ld a,(oldpos+1)
        call .stay
        ld ix,FOXES+FOXSIZE
        ld a,(oldpos+2)
        call .stay
        ld hl,.mid
        call .all
        ld hl,(batpath)
        ld a,l
        or a
        jr z,.wait
        ld c,l
        ld b,l                  ; two cells: exactly over the first
        ld a,h
        or a
        jr nz,.wings
        ld a,(batold)           ; one cell: half way
        ld b,a
.wings: ld e,P_BAT+1
        call .mid
.wait:  halt
        halt
        ld a,(speaker)          ; the sound of this frame has taken half of it: the texts must start now to have
        or a                    ; the next picture as soon as with the AY
        ret nz
        halt
        ret
.stay:  cp (ix+CELL)
        ret nz
        ld l,a
        ld h,SHOWN/256
        ld a,(hl)
        inc a                   ; 0xFF: somebody has left it
        ret nz
        call foxpic
        jp drawcell
.all:   ld (.do+1),hl
        ld a,(oldpos)
        ld b,a
        ld a,(randy)
        ld c,a
        call randypic
        ld e,a
        ld h,MAP/256
        ld l,b
        ld a,(hl)
        ld l,c
        cp (hl)
        jr nz,.land
        cp WATER
        jr nz,.land
        ld a,e                  ; from water to water
        or BOTH
        ld e,a
.land:  call .walk
        ld ix,FOXES
        ld a,(oldpos+1)
        call .fox
        ld ix,FOXES+FOXSIZE
        ld a,(oldpos+2)
.fox:   ld b,a
        call foxpic
        ld e,a
        ld c,(ix+CELL)
.walk:  ld a,b                  ; picture E walks from B to C
        cp c
        ret z
.do:    jp .lift
.mid:   ld a,b                  ; column = x1+x2, row = y1+y2
        and 15
        ld l,a
        ld a,c
        and 15
        add a,l
        ld l,a
        ld a,b
        and 0xF0
        ld h,a
        ld a,c
        and 0xF0
        rrca
        srl h
        add a,h
        rrca
        rrca
        rrca
        ld b,a
        ld c,l
        ld a,e
        jr drawat
.lift:  push hl                 ; both cells will need a new picture, B shows the empty room now
        push de
        push bc
        ld h,SHOWN/256
        ld l,c
        ld (hl),0xFE
        ld l,b
        ld (hl),0xFF
        ld h,BASE/256
        ld a,(hl)
        call drawcell
        pop bc
        pop de
        pop hl
        ret

; Picture A in cell L
drawcell:
        ld e,a
        call .place
        ld a,e
        jr drawat
.place: ld a,l
        and 15
        add a,a
        ld c,a
        ld a,l
        rrca
        rrca
        rrca
        and 0x1E
        ld b,a
        ret

; Picture A at character row B, column C. 2 x 2 characters, each with its own attribute.
drawat: ld hl,0x00FF            ; attribute: keep the L bits, add the H bits
        cp WATCHED
        jr c,.plain
        ld h,0x46
        bit 6,a
        jr z,.plain
        ld l,0x38
        bit 7,a
        jr z,.plain
        ld hl,0x80FF            ; both: an animal flashes,
        cp BOTH+P_ROOST
        jr c,.water
        cp BOTH+P_RANDY
        jr c,.plain
.water: ld h,8                  ; everything else has blue water around it
.plain: ld (.mask+1),hl
        and 0x3F
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,pictures
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl                  ; HL = 4 attributes, DE = 32 bytes
        call .half
        inc b
        jr .half
.pair:  push hl                 ; the same for two characters in their own colours
        ld hl,0x00FF
        ld (.mask+1),hl
        pop hl
.half:  push bc
        push hl
        ld a,b
        rrca
        rrca
        rrca
        ld l,a
        and 3
        or 0x58
        ld h,a
        ld a,l
        and 0xE0
        or c
        ld l,a                  ; HL = attribute address
        ex (sp),hl
        push bc
.mask:  ld bc,0x00FF
        ld a,(hl)
        inc hl
        and c
        or b
        ex af,af'
        ld a,(hl)
        inc hl
        and c
        or b
        pop bc
        ex (sp),hl
        inc l
        ld (hl),a
        dec l
        ex af,af'
        ld (hl),a
        ld a,b
        and 0x18
        or 0x40
        ld h,a                  ; HL = bitmap address
        call .char
        inc l
        call .char
        pop hl
        pop bc
        ret
.char:  ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        inc h
        ld a,(de)
        ld (hl),a
        inc de
        ld a,h
        sub 7
        ld h,a
        ret

cls:    ld hl,0x4000
        ld de,0x4001
        ld bc,6143
        ld (hl),l
        ldir
        ld hl,0x5800
        ld de,0x5801
        ld bc,767
        ld (hl),0
        ldir
        ret

; ---------------------------------------------------------------- texts
hud:    ld a,(msg)
        ld b,22
        cp T_NAME0
        jr c,.upper
        push af                 ; the name of a room has its number in front
        ld a,(roomno)
        ld (lineno),a
        ld a,T_NUMBER
        ld c,0
        call print
        inc c
        pop af
        call row.on
        jr .lower
.upper: call row
.lower: ld a,(over)
        cp 2
        ld a,T_CAUGHT
        jr z,.say
        jr c,.plays
        ld a,(newrec)
        or a
        ld a,T_WON
        jr z,.say
        ld a,T_RECORD
        jr .say
.plays: ld a,(aim)
        or a
        ld a,T_AIM
        jr nz,.say
        call guide
        cp 0xFE
        jr z,.keys
        ld e,T_GOFF
        jr nc,.tell
        ld e,T_GSTEP
        cp 4
        jr c,.tell
        inc e
        cp 8
        jr c,.tell
        ld e,T_GWAIT
        jr nz,.tell
        ld e,T_GDOWN
        ld a,(ears)
        or a
        jr z,.tell
        inc e
.tell:  ld a,e
        jr .say
.keys:  ld a,(ears)
        or a
        ld a,T_UP
        jr z,.say
        ld a,T_DOWN
.say:   ld b,23

; Text A alone in row B.
row:    ld c,0
.on:    call print
.pad:   ld a,c
        cp 32
        ret nc
        ld a,SPACE
        call glyph
        inc c
        jr .pad

; Text A at row B, column C. C moves behind it.
print:  ld l,a
        ld h,0
        add hl,hl
        ld de,(lang)
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld a,0x47
.ink:   ld (glyph.attr+1),a
.next:  ld a,(hl)
        inc hl
        cp INK
        jr nc,.special
        push hl
        call glyph
        pop hl
        inc c
        jr .next
.special:
        cp 0xFF
        ret z
        cp NUMBER
        jr nc,.number
        and 15                  ; 0-7 a colour, 8-15 a bright one
        bit 3,a
        jr z,.ink
        xor 0x48
        jr .ink
.number:
        push hl
        ld hl,strip             ; from 0xF0 on without the zeros at the beginning
        ld (hl),a
        and 15
        ld e,a
        add a,a
        add a,e
        ld e,a
        ld d,0
        ld hl,numbers
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(hl)               ; how many digits, bit 7 = the value is a word
        ex de,hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        ex de,hl
        bit 7,a
        jr nz,.word
        ld h,0
.word:  and 7
        call number
        pop hl
        jr .next

; HL with A digits at B, C. Three digits stop at 999.
number: cp 3
        jr nz,.next
        ld de,1000
        or a
        sbc hl,de
        add hl,de
        jr c,.next
        ld hl,999
.next:  dec a
        jr z,.last
        push af
        push hl
        add a,a
        ld e,a
        ld d,0
        ld hl,powers-2
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        pop hl
        xor a
.sub:   or a
        sbc hl,de
        jr c,.done
        inc a
        jr .sub
.done:  add hl,de
        push hl
        ld hl,strip
        or a
        jr nz,.show
        bit 4,(hl)
        jr nz,.skip
.show:  ld (hl),0
        call glyph
        inc c
.skip:  pop hl
        pop af
        jr .next
.last:  ld a,l
        call glyph
        inc c
        ret
powers: dw 10,100,1000,10000

; Character A at row B, column C.
glyph:  push bc
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,font
        add hl,de
        ex de,hl
        ld a,b
        rrca
        rrca
        rrca
        ld l,a
        and 3
        or 0x58
        ld h,a
        ld a,l
        and 0xE0
        or c
        ld l,a
.attr:  ld (hl),7
        ld a,b
        and 0x18
        or 0x40
        ld h,a
        call drawat.char
        pop bc
        ret

; ---------------------------------------------------------------- keys
; Outside the rooms: the next key that goes down. A = its character, ENTER or a number of the font.
; The same key counts again only after two frames without any, a worn keyboard may bounce that long.
; waitkey plays the tune meanwhile where the processor has to, and M switches it.
mapkey: xor a
        jr waitkey.both
waitkey:
        ld a,1
.both:  ld (tuned),a
.again: ld b,2
.up:    halt
        call anydown
        jr nz,.again
        djnz .up
.wait:  ld a,(tuned)
        or a
        jr z,.frame
        call tune48
        jr .look
.frame: halt
.look:  call whichkey
        jr c,.wait
        ld b,a
        ld a,(tuned)
        or a
        ld a,b
        ret z
        cp C_M
        ret nz
        call hush
        jr .again

anydown:
        xor a
        in a,(0xFE)
        cpl
        and 31
        ret

; A = the character of a key that is down, carry = none. A shift alone is none.
whichkey:
        ld bc,0xFEFE
        ld hl,letters
.row:   in a,(c)
        cpl
        ld d,5
.bit:   rrca
        ld e,a
        jr nc,.next
        ld a,(hl)
        cp SHIFT
        jr nz,.got
.next:  inc hl
        ld a,e
        dec d
        jr nz,.bit
        rlc b
        jr c,.row
        scf
        ret
.got:   or a
        ret

; In a room: 1 up 2 right 3 down 4 left 5 ears 6 wait 7 throw 8 again 9 enter 10 map 11 music 12 back 13 help
; The interrupt looks 50 times a second, so a press made while the foxes think is not lost.
scan:   ld hl,keys
        ld de,0                 ; D = a key that has just gone down, E = the acting one is still down
.next:  ld b,(hl)               ; half-row
        inc b
        dec b
        jr z,.end
        inc hl
        ld c,0xFE
        in a,(c)
        cpl
        and (hl)                ; the flags stay until the jump below
        inc hl
        ld b,(hl)               ; meaning
        inc hl
        ld c,(hl)               ; was it down the last time?
        ld (hl),a
        inc hl
        jr z,.next
        ld a,(acting)
        cp b
        jr nz,.other
        ld e,b
.other: ld a,c
        or a
        jr nz,.next
        or d
        jr z,.first
        ld a,b                  ; the second new key of one frame counts in the next one, the commands from R on do not
        cp 7
        jr nc,.next
        dec hl
        ld (hl),0
        inc hl
        jr .next
.first: ld d,b
        jr .next
.end:   ld a,d
        or a
        jr z,.old
        ld e,a
        ld hl,queued            ; the first free place of two, then the second one again
        ld a,(hl)
        or a
        jr z,.free
        inc hl
.free:  ld (hl),e
.old:   ld a,e
        ld (acting),a
        ret

; The next press in A, Z when there is none. Once a frame, right after the interrupt.
getkey: halt
.now:   ld hl,(queued)
        ld a,h
        ld (queued),a
        xor a
        ld (queued+1),a
        or l
        ret

nokeys: ld hl,0
        ld (queued),hl
        ret

keys:   db 0xFE,4,7,0           ; X first: together with a direction it is a throw
        db 0xFB,1,1,0, 0xEF,8,1,0, 0xDF,1,2,0, 0xEF,4,2,0, 0xFD,1,3,0, 0xEF,16,3,0
        db 0xDF,2,4,0, 0xF7,16,4,0, 0xFE,2,5,0, 0x7F,1,6,0, 0xFB,8,8,0, 0xBF,1,9,0
        db 0xFE,8,10,0, 0x7F,4,11,0, 0xDF,8,12,0, 0xBF,16,13,0, 0

; ---------------------------------------------------------------- sound, 50 times a second
setupint:
        ld hl,0xFE00
        ld de,0xFE01
        ld bc,256
        ld (hl),0xFD
        ldir
        ld a,0xC3
        ld (0xFDFD),a
        ld hl,isr
        ld (0xFDFE),hl
        ld hl,silence
        ld (sfxp),hl
        xor a
        ld (quiet),a
        ld (acting),a
        ld (flash),a
        dec a
        ld (playing),a          ; none yet
        ld a,0xFE
        ld i,a
        im 2

; The chip gives back what it was told. Where nothing does so 255 times, there is no chip.
probe:  ld de,0x0001
.ask:   call ay
        ld b,0xFF
        in a,(c)
        cp e
        jr nz,.none
        inc e
        jr nz,.ask
.none:  ld a,e
        ld (speaker),a
        ret

ay:     ld bc,0xFFFD
        out (c),d
        ld b,0xBF
        out (c),e
        ret

; The music stops and goes on from the same place.
hush:   ld hl,quiet
        ld a,(hl)
        xor 1
        ld (hl),a
        ret

isr:    push af
        push bc
        push de
        push hl
        call scan
        ld hl,flash
        ld a,(hl)
        or a
        jr z,.black
        dec (hl)
        jr nz,.black
        xor a
        out (0xFE),a
        ld (buzz.edge+1),a
.black: ld a,(speaker)
        or a
        call z,music            ; without the chip the tune has to wait for tune48
        ld hl,(sfxp)            ; an effect takes channel A away from it: low, high, volume per frame
        ld a,(hl)
        inc a
        jr z,.over
        dec a
        ld (AYCOPY),a
        inc hl
        ld a,(hl)
        ld (AYCOPY+1),a
        inc hl
        ld a,(hl)
        ld (AYCOPY+8),a
        inc hl
        ld (sfxp),hl
        ld a,0x38               ; three tones, no noise
        ld (AYCOPY+7),a
        call sfx48
.over:  ld a,(speaker)
        or a
        jr nz,.end
        ld hl,AYCOPY+10
        ld a,10
.tell:  ld bc,0xFFFD
        out (c),a
        ld b,0xBF
        ld e,(hl)
        out (c),e
        dec hl
        dec a
        jp p,.tell
.end:   pop hl
        pop de
        pop bc
        pop af
        ei
        ret

; ---------------------------------------------------------------- the player of music.txt, see tools/music.py
; Tune A from its beginning, but the one that is playing already just goes on. Changes IX.
play:   ld hl,playing
        cp (hl)
        ret z
        ld (hl),a
        ld e,a
        ld hl,tunes
        call entry
        di
        ld a,(hl)
        inc hl
        ld (speed),a
        ld a,1
        ld (mtick),a
        ld ix,voices
        ld b,3
.voice: ld a,(hl)
        inc hl
        ld (ix+V_ORDER),a
        ld a,(hl)
        inc hl
        ld (ix+V_ORDER+1),a
        ld de,nothing
        ld (ix+V_READ),e
        ld (ix+V_READ+1),d
        ld (ix+V_WAIT),1
        ld (ix+V_SHIFT),0
        ld (ix+V_NOTE),128
        inc de
        ld (ix+V_FRAME),e
        ld (ix+V_FRAME+1),d
        ld de,VOICE
        add ix,de
        djnz .voice
        ei
        ret

; HL = word number E of the table HL
entry:  ld d,0
        add hl,de
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret

; One fiftieth of a second of the tune, into AYCOPY.
music:  ld a,(quiet)
        or a
        jr nz,.mute
        push ix
        ld a,0x38
        ld (AYCOPY+7),a
        ld hl,mtick
        dec (hl)
        jr nz,.sound
        ld a,(speed)
        ld (hl),a
        ld hl,nextrow
        call .each
.sound: ld hl,frame
        call .each
        pop ix
        ret
.mute:  ld hl,0
        ld (AYCOPY+8),hl
        ld (AYCOPY+9),hl
        ret
.each:  ld ix,voices            ; HL for every voice, C = its register of volume
        ld c,8
        ld a,(speaker)
        or a
        jr nz,.next             ; the speaker has no voice A
.voice: push hl
        push bc
        call .jump
        pop bc
        pop hl
.next:  ld de,VOICE
        add ix,de
        inc c
        ld a,c
        cp 11
        jr nz,.voice
        ret
.jump:  jp (hl)

; The next row of voice IX.
nextrow:
        dec (ix+V_WAIT)
        ret nz
        ld l,(ix+V_READ)
        ld h,(ix+V_READ+1)
.read:  ld a,(hl)
        inc hl
        ld c,a
        and 3
        ld b,a                  ; how many rows
        xor c
        rrca
        rrca
        cp COMMAND
        jr nz,.note
        ld a,b
        or a
        jr z,.pattern
        ld e,(hl)
        inc hl
        dec a
        jr z,.tool
        ld (ix+V_LONG),e
        jr .read
.tool:  push hl
        ld hl,instruments
        call entry
        ld (ix+V_TOOL),l
        ld (ix+V_TOOL+1),h
        pop hl
        jr .read
.pattern:
        ld l,(ix+V_ORDER)
        ld h,(ix+V_ORDER+1)
.next:  ld a,(hl)
        inc hl
        ld e,a
        add a,a
        jr nc,.found
        inc e
        jr z,.again
        ld a,e
        sub PLAIN+1
        ld (ix+V_SHIFT),a
        jr .next
.again: call entry              ; E = 0: back to the beginning
        jr .next
.found: ld (ix+V_ORDER),l
        ld (ix+V_ORDER+1),h
        ld hl,patterns
        call entry
        jr .read
.note:  ld e,a
        ld a,b
        or a
        jr nz,.short
        ld a,(ix+V_LONG)
.short: ld (ix+V_WAIT),a
        ld (ix+V_READ),l
        ld (ix+V_READ+1),h
        ld a,e
        cp HOLD
        ret z
        ld l,(ix+V_TOOL)
        ld h,(ix+V_TOOL+1)
        bit 7,(hl)
        jr nz,.drum             ; it stays where it is
        add a,(ix+V_SHIFT)
.drum:  ld b,a
        ld a,e
        cp REST
        jr nz,.tone
        ld b,128
        ld hl,nothing
.tone:  ld (ix+V_NOTE),b
        inc hl
        ld (ix+V_FRAME),l
        ld (ix+V_FRAME+1),h
        ld (ix+V_AGE),0
        ld (ix+V_NEW),1
        ret

; The next frame of voice IX.
frame:  ld b,AYCOPY/256
        ld a,(ix+V_NOTE)
        sub 128
        jr nz,.on
        ld (bc),a
        ret
.on:    ld l,(ix+V_FRAME)
        ld h,(ix+V_FRAME+1)
        ld a,(hl)
        or a
        jp p,.byte
        and 127                 ; so many bytes back
        ld e,a
        ld d,0
        sbc hl,de
        ld a,(hl)
.byte:  inc hl
        ld d,a
        and 15
        ld (bc),a
        bit 4,d                 ; only voice A has noise
        jr z,.tone
        ld a,0x39
        ld (AYCOPY+7),a
.tone:  bit 5,d
        jr z,.clean
        ld a,(hl)
        inc hl
        ld (AYCOPY+6),a
        ld a,(AYCOPY+7)
        xor 8
        ld (AYCOPY+7),a
.clean: ld e,0
        bit 6,d
        jr z,.same
        ld e,(hl)               ; semitones
        inc hl
.same:  ld (ix+V_FRAME),l
        ld (ix+V_FRAME+1),h
        ld a,(speaker)
        or a
        jr z,.pitch
        ld a,(ix+V_NEW)         ; the speaker plays the plain note, to work out more would be heard
        or a
        ret z
        ld e,0
.pitch: ld a,(ix+V_NOTE)
        add a,e
        add a,12
        ld b,1
.octave:
        sub 12
        jr c,.lowest
        inc b
        jr .octave
.lowest:
        add a,12
        add a,a
        ld hl,periods
        add a,l
        ld l,a
        jr nc,.near
        inc h
.near:  ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        or a
        jr .test
.half:  srl h
        rr l
.test:  djnz .half
        jr nc,.exact
        inc hl
.exact: ld e,(ix+V_TOOL)
        ld d,(ix+V_TOOL+1)
        ld a,(de)               ; so old the note begins to sway
        and 127
        jr z,.steady
        ld e,a
        ld a,(ix+V_AGE)
        inc a
        jr nz,.young
        ld a,248
.young: ld (ix+V_AGE),a
        sub e
        jr c,.steady
        and 7
        ld de,sway
        add a,e
        ld e,a
        jr nc,.there
        inc d
.there: ld a,(de)
        ld b,a
        ld a,l                  ; by a 128th of the period
        add a,a
        ld a,h
        adc a,a
        ld e,a
        ld d,0
        ld a,b
        or a
        jr z,.steady
        jp m,.higher
.lower: add hl,de
        dec a
        jr nz,.lower
        jr .steady
.higher:
        sbc hl,de
        inc a
        jr nz,.higher
.steady:
        ld a,c
        sub 8
        add a,a
        ld c,a
        ld b,AYCOPY/256
        ld a,l
        ld (bc),a
        inc c
        ld a,h
        ld (bc),a
        ret
sway:   db 0,1,2,1,0,-1,-2,-1
nothing: db 4*COMMAND,0,129     ; a pattern with nothing but its end, and an instrument without a sound

; The loudest event of the beat chooses the effect. The three that matter most also colour the border
; for a moment: red caught, green out, yellow spotted.
sounds: ld a,(over)
        ld hl,s_caught
        ld e,2
        cp e
        jr z,.border
        ld hl,s_won
        ld e,4
        jr nc,.border
        ld a,(events)
        ld b,a
        ld a,(events2)
        ld c,a
        ld a,b
        ld hl,s_spot
        ld e,6
        bit 4,a
        jr nz,.border
        ld hl,s_eat
        bit 6,a
        jr nz,sound
        ld hl,s_glass
        bit 0,c
        jr nz,sound
        ld hl,s_lever
        bit 2,c
        jr nz,sound
        ld hl,s_wings
        bit 4,c
        jr nz,sound
        ld hl,s_creak
        bit 1,c
        jr nz,sound
        ld hl,s_water
        bit 3,c
        jr nz,sound
        ld hl,s_throw
        bit 2,a
        jr nz,sound
        ld hl,s_pick
        bit 3,a
        jr nz,sound
        ld hl,s_ears
        bit 1,a
        jr nz,sound
        ld hl,s_step
        bit 0,a
        ret z
        jr sound
.border:
        ld a,e
        out (0xFE),a
        ld (buzz.edge+1),a
        ld a,6
        ld (flash),a

; The effect HL starts with the next frame.
sound:  di
        ld (sfxp),hl
        ei
        ret

; ---------------------------------------------------------------- the same sounds without the AY
; Two tones on the one-bit speaker: each is on for a part of its period, the longer the louder, and they take turns
; so fast that both are heard. One pass has 72 T, a multiple of 8, so the ULA delays none of them more than another.

; One frame. With the AY that is all. Without it the processor plays the tune until a key goes down, with the
; interrupt off, because even its 0.8 ms would be heard 50 times a second.
tune48: halt
        ld a,(speaker)
        or a
        ret z
        ld hl,(sfxp)            ; the end of an effect comes first
        ld a,(hl)
        inc a
        ret nz
        call anydown
        ret nz
        di
        ld a,1
        ld (voices+VOICE+V_NEW),a
        ld (voices+2*VOICE+V_NEW),a
.pass:  ld a,(voices+VOICE+V_NEW)
        or a
        jr z,.old
        ld bc,0x0402
        call voice
        exx
        xor a
        ld (voices+VOICE+V_NEW),a
.old:   ld a,(AYCOPY+9)
        call voice.width
        ld a,(voices+2*VOICE+V_NEW)
        or a
        jr z,.low
        ld bc,0x0404
        call voice
        exx
        xor a
        ld (voices+2*VOICE+V_NEW),a
.low:   ld a,(AYCOPY+10)
        call voice.width
        call buzz4
        call anydown
        jr nz,.key
        push hl
        push de
        push bc
        call .step
        pop bc
        pop de
        pop hl
        jr .pass
.key:   ei
        ret

; Every microsecond in here is silence in the middle of a tone, so between two rows only the volumes are read.
.step:  ld a,(quiet)
        or a
        jp nz,music
        ld a,(mtick)
        dec a
        jp z,music
        ld (mtick),a
        ld hl,(voices+VOICE+V_FRAME)
        call .volume
        ld (AYCOPY+9),a
        ld (voices+VOICE+V_FRAME),hl
        ld hl,(voices+2*VOICE+V_FRAME)
        call .volume
        ld (AYCOPY+10),a
        ld (voices+2*VOICE+V_FRAME),hl
        ret
.volume:
        ld a,(hl)
        or a
        jp p,.byte
        and 127
        ld e,a
        ld d,0
        sbc hl,de
        ld a,(hl)
.byte:  inc hl
        bit 6,a
        jr z,.plain
        inc hl
.plain: and 15
        ret

; An effect sounds from the interrupt: half of a frame when the program was only waiting for it, a third when it
; was thinking or drawing. An octave higher than the AY, because a small speaker is weak in the bass.
sfx48:  ld a,(speaker)
        or a
        ret z
        ld hl,10
        add hl,sp
        ld e,(hl)
        inc hl
        ld d,(hl)
        dec de
        ld a,(de)
        cp 0x76                 ; HALT
        push af
        ld bc,0x0800
        call voice
        ld bc,0x0800
        call voice
        pop af
        jr z,buzz
        ld b,160
        jr buzz

; Each set of registers has HL = phase, DE = step, C = width, B = passes. The first of them to use up its passes ends
; the tone. From two zeros that takes 511 passes, then 1: four runs are 1024, 21 ms, and end where they began.
buzz4:  call .two
.two:   call buzz
buzz:   exx
        add hl,de
        ld a,h
        cp c
        sbc a,a
        and 0x10
.edge:  or 0                    ; the colour of the border
        out (0xFE),a
        nop
        dec b
        jr nz,buzz
        ret

; Registers for one tone from AY register C and the next one. DE = B * 65536 / period, which turns the phase as fast
; as the AY does with B = 4, less a tone for the 72 T. The bits come out inverted: it turns backwards, that is all.
voice:  ld h,AYCOPY/256
        ld l,c
        ld e,(hl)
        inc l
        ld d,(hl)
        srl l
        set 3,l
        ld a,(hl)
        push af
        ld l,b
        ld h,0
        ld a,16
.bit:   add hl,hl
        sbc hl,de
        jr nc,.fits
        add hl,de
.fits:  rl c
        rl b
        dec a
        jr nz,.bit
        ld d,b
        ld e,c
        ld b,a
        ld h,a
        ld l,a
        pop af
.width: add a,a                 ; volume 0-15, at 15 the tone is on for almost half of its period
        add a,a
        add a,a
        ld c,a
        exx
        ret

deltas: db -16,1,16,-1
        db -17,-15,15,17        ; the corners, for buildbase

        include "build/data.inc"
codeend:
