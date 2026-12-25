#!/usr/bin/env python3
"""Break one thing in the Z80 game at a time: the tests must notice every one, or they prove nothing.

test_sabotage.py <folder with room-1.json ... room-18.json and fuzz-1.json ... fuzz-5.json from trace.mjs> [part of a name]"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tools'))
import build  # noqa: E402
from zxasm import Assembler  # noqa: E402

SOURCE = (HERE / 'game.asm').read_text()
TAPE = (HERE / 'tape.asm').read_text()
NOP = '        nop\n'
KEYS, GAME, SPEAKER, MUSIC, PASSWORD, MEMORY, SCREEN = 'keys', 'game', 'speaker', 'music', 'password', 'memory', str     # a room for test_session.py
#                                 a number is a room for test_rules.py, below zero one of the files with random rooms
BROKEN = {                      # what is wrong: (right code, wrong code, tests that must see it)
    # rules
    'a bat hears five cells away': ('call apart\n        cp 5\n        jr nc,.go', 'call apart\n        cp 6\n        jr nc,.go', [7]),
    'a bat flies one cell a beat': ('        ret z\n        ld d,a\n        dec e\n', '        ret z\n        or c\n        ret\n', [7]),
    'a bat never circles': ('        ld a,1\n        ld (battime),a\n        inc a ', '        xor a\n        ld (battime),a\n        ld a,2', [7]),
    'a bat in flight does not bite': ('        ld a,l\n        cp c\n        jr z,bite', '        ld a,l\n        cp c\n        nop\n        nop', [7, 17]),
    'a bat cannot cross a crate': ('ld bc,0x0403', 'ld bc,0x0303', [-1]),
    'a bat is deaf to steps': ('        jr nz,.quiet\n', '        jr .quiet\n', [7]),
    'the lamp shines two steps': ('        sub 2\n        cp 3\n', '        sub 2\n        cp 2\n', [10]),
    'the lamp shines four steps': ('        sub 2\n        cp 3\n', '        sub 2\n        cp 4\n', [10]),
    'the lamp never breaks': ('        xor a\n        ld (lamp),a\n        ld hl,events2', '        nop\n        ld hl,events2', [10]),
    'the crash comes from the lamp': ('.lamp:  ld a,c ', '.lamp:  nop    ', [17]),
    'a board is heard four cells away': ('        ld a,4\n        ld (range),a', '        ld a,5\n        ld (range),a', [16]),
    'nobody stops to listen': ('        ld a,1\n        ld (listen),a\n', '        ld a,0\n        ld (listen),a\n', [11, 12]),
    'the lever works once': ('        xor (hl)\n        ld (hl),a\n        push bc\n', '        or (hl)\n        ld (hl),a\n        push bc\n', [12]),
    'the grate is always open': ('.way\n        ld a,(pulled)\n        or a\n        jr z,b_blocked', '.way\n        ld a,(pulled)\n        or a\n        nop\n        nop', [12]),
    'water costs one beat': ('two\n        or a\n        jr z,.dry', 'two\n        or a\n        jr .dry', [14]),
    'nobody moves twice in water': ('second: xor a\n        ld (wading),a\n', 'second: xor a\n        ld (wading),a\n        ret\n', [15]),
    'a guard turns one beat early': ('.turns: ld e,(ix+RLEN)', '.turns: inc hl\n        ld e,(ix+RLEN)', [9]),
    'a fox walks through the grate': ('ld bc,0x0501', 'ld bc,0x0801', [18]),
    'three steps with the ears down': ('        ld a,2\n        ld (sneak),a\n        ld (events),a\n', '        ld a,3\n        ld (sneak),a\n        ld (events),a\n', [1]),
    'a carrot is heard six cells away': ('        ld a,6\n        ld (range),a\n', '        ld a,7\n        ld (range),a\n', [4]),
    'a carrot flies four cells': ('        ld bc,0x0300\n', '        ld bc,0x0400\n', [4]),
    'a fox eats one beat less': ('        ld (ix+TIMER),1\n', '        ld (ix+TIMER),0\n', [4]),
    'a crate never hides': ('        ld a,(sighte)\n        or a\n        jr z,.pass\n', '        ld a,(sighte)\n        or a\n        jr .pass\n', [1]),
    'the shadow does not hide': ('        cp SHADOW\n        ret z ', '        cp SHADOW\n        nop   ', [2, 3]),
    'a calm fox forgets the carrot': ('        ld a,(ix+RESUME)\n        ld (ix+MODE),a\n', '        ld a,0\n        nop\n        ld (ix+MODE),a\n', [5, 6, 8]),
    'foxes prefer left and right': ('        ld a,(hl)\n        cp e\n        jr z,.this\n        ld a,l\n        add a,17\n', '        ld a,(hl)\n        cp e\n        nop\n        nop\n        ld a,l\n        add a,17\n', [4, 6]),
    # the picture of a cell
    'foxes are invisible': ('.mine:  ld (hl),e\n', '.mine:  nop\n', [1]),
    'a calm fox hides a hungry one': ('sub P_FEED              ; two on one cell: 0 the first one eats, 1-4 it is suspicious\n        cp 5\n', 'sub P_FEED\n        cp 0\n', [6, 4]),
    'the bat hides a suspicious fox': ('matters more than the bat\n        cp 4\n', 'matters more than the bat\n        cp 0\n', [-4]),
    'his ears look up all the time': ('        ld a,P_RANDY+4\n', '        ld a,P_RANDY\n', [1]),
    'carrots are invisible': ('        ld a,P_CARR\n        call put\n', '        ld a,P_CARR\n' + 3 * NOP, [5]),
    'the light shows with ears down': ('        call z,intel\n', '        call intel\n', [1]),
    'only one guard has an arrow': ('        ld (arrow+2),hl\n        ld h,a\n', 3 * NOP + '        ld h,a\n', [9, 6]),
    'no marks where a carrot lands': ('        call nz,aims ', 3 * NOP + '     ', [4]),
    'a mark hides an animal': ('        jp nc,blink\n', 3 * NOP, [1]),
    'the fox that saw him is calm': ('        call nz,blink\n', 3 * NOP, [1]),
    'caught, he looks as usual': ('        cp 2\n        jr z,.hit\n', '        cp 2\n' + 2 * NOP, [1]),
    'a fox instead of the bat': ('        ld a,P_HIT+2\n', '        ld a,P_HIT+1\n', [7, 17]),
    'no water around him': ('        jr nz,.dry\n        or BOTH\n', '        jr .dry\n        or BOTH\n', [14]),
    'the bat listens nine cells away': ('        cp 5\n        ld a,P_ROOST\n', '        cp 10\n        ld a,P_ROOST\n', [7]),
    'the lamp does not light the walls': ('        ld a,c\n        and LIT\n', '        ld a,c\n        and 0\n', [10]),
    'a broken lamp still burns': ('        ld a,P_LAMP\n        jr nz,.put\n', '        ld a,P_LAMP\n' + 2 * NOP, [10]),
    'an open grate looks shut': ('        ld a,P_GRATE\n        jr z,.lit\n', '        ld a,P_GRATE\n        jr .lit\n', [12]),
    # the screen, the texts, the border
    'no half step': ('halfstep:\n        ld hl,(batpath)\n', 'halfstep:\n        jp .wait\n', [SCREEN(1)]),
    'half way they are in two places': ('        ld hl,.lift\n        call .all\n', 6 * NOP, [SCREEN(1)]),
    'a fox that stays vanishes': ('.stay:  cp (ix+CELL)\n', '.stay:  ret\n        nop\n        nop\n', [SCREEN(4), SCREEN(6), SCREEN(8)]),
    'half way is already there': ('.mid:   ld a,b ', '.mid:   ld b,c\n        ld a,b ', [SCREEN(1)]),
    'a stale flight is shown again': ('        ld (batpath),hl         ; a beat', 3 * NOP + '        ; a beat', [SCREEN(7)]),
    'flashing is water': ('        ld hl,0x80FF ', '        ld hl,0x08FF ', [SCREEN(1)]),
    'numbers keep their zeros': ('        bit 4,(hl)\n        jr nz,.skip\n', '        bit 4,(hl)\n' + 2 * NOP, [SCREEN(1)]),
    'every text is English': ('        ld de,(lang)\n', '        ld de,texts1\n', [SCREEN(1)]),
    'the rest of an old text stays': ('.pad:   ld a,c\n        cp 32\n        ret nc\n', '.pad:   ret\n', [SCREEN(1)]),
    'every text is black': ('.attr:  ld (hl),7\n', '.attr:  ld h,7\n', [SCREEN(1)]),
    'the bat is blamed on a fox': ('why:    ld a,(events2)\n        and 32\n', 'why:    ld a,(events2)\n        and 0\n', [7, 17]),
    'he bumped into a sleeping bat, it says it flew': ('        ld a,T_WHY0+7\n        ret nz\n        inc a\n', '        ld a,T_WHY0+7\n        ret nz\n' + NOP, [7]),
    'his ears are never blamed': ('        call lowered\n        pop bc\n        ld a,T_WHY0+5\n        ret nz\n', '        call lowered\n        pop bc\n        ld a,T_WHY0+5\n        ret\n', [2, 3]),
    'the wrong fox is asked why': ('        ld (seerfox),ix\n', 4 * NOP, [6, -1, -2]),
    'a rule is said again and again': ('        inc (hl)\n        ld a,T_HINT0\n', NOP + '        ld a,T_HINT0\n', [1, 5, 8]),
    'the crate is never explained': ('        ld b,1\n        call .maybe\n', '        ld b,1\n' + 3 * NOP, [1, 5]),
    'a carrot nobody heard is explained': ('        ld b,8\n        bit 6,a\n        ret z\n', '        ld b,8\n        bit 6,a\n' + NOP, [4, 5]),
    'near par is a quarter too generous': ('        add hl,hl\n        add hl,hl\n        add hl,de               ; par * 5\n', '        add hl,hl\n        add hl,hl\n        add hl,de\n        add hl,de\n', [1, 2]),
    'the marks go on when he has left them': ('        ld (hl),0xFE\n.follows:\n', NOP + NOP + '.follows:\n', [1]),
    'the nudge comes too late': ('NUDGE   equ 3 ', 'NUDGE   equ 4 ', [SCREEN(1)]),
    'the nudge never moves on': ('        add a,b\n        inc a\n        ld e,a\n', '        ld a,1\n        ld e,a\n', [SCREEN(6), SCREEN(5), SCREEN(8)]),
    'a tie is a new record': ('        scf\n        sbc hl,bc               ; old', '        or a\n        sbc hl,bc               ; old', [SCREEN(13), SCREEN(1)]),
    'any end is a record': ('        ex de,hl\n        ret c\n.first:', '        ex de,hl\n        nop\n.first:', [SCREEN(13), SCREEN(1)]),
    # U
    'U forgets the bat and the lamp': ('        ld de,lamp\n        ld bc,WORLD2\n        ldir\n', '', [7, 10]),
    'U forgets the foxes': ('        ld de,FOXES\n        ld bc,2*FOXSIZE\n        ldir\n        ld de,lamp\n', '        ld bc,2*FOXSIZE\n        add hl,bc\n        ld de,lamp\n', [1]),
    'U leaves the light as it is': ('        ld (seer),a\n        call buildbase\n', '        ld (seer),a\n' + 3 * NOP, [SCREEN(10), SCREEN(18), SCREEN(17)]),
    'U goes on beyond the beginning': ('        ld a,(hl)\n        or a\n        ld hl,s_no\n        jp z,sound\n', '        ld a,(hl)\n        or a\n        ld hl,s_no\n' + 3 * NOP, [1]),
    'U remembers only 64 beats': ('        inc a\n        and 127\n        ld (hl),a\n        inc hl ', '        inc a\n        and 63\n        ld (hl),a\n        inc hl ', [KEYS]),
    'a refused step is a world for U': ('        cp 1\n        jr nz,.taken\n', '        cp 1\n        call z,commit\n        cp 1\n        jr nz,.taken\n', [SCREEN(1)]),
    'still caught after U': ('.say:   ld (msg),a\n        xor a\n        ld (over),a\n', '.say:   ld (msg),a\n        xor a\n' + 3 * NOP, [1]),
    # the map and the passwords
    'every room is open': ('        ld a,(hl)\n        cp 1\n        ret\n', '        ld a,(hl)\n        or a\n        ret\n', [GAME]),
    'the story is told every time': ('        inc (hl)\n        call story\n', '        nop\n        call story\n', [KEYS]),
    'the wrong room is marked after a victory': ('        ld (pick),a\n        xor a\n        ld (inroom),a\n        jp cellar\n.message:', '        nop\n        xor a\n        ld (inroom),a\n        jp cellar\n.message:', [GAME]),
    'the last room has no end': ('        cp ROOMS\n        jp z,ending\n', '        cp ROOMS\n        jp z,hub\n', [GAME]),
    'the sum of the records is wrong': ('        ld (total),hl\n        pop hl\n', '        nop\n        pop hl\n', [GAME]),
    'a password with swapped letters passes': ('        add hl,hl               ; times 9', '        nop                     ; times 9', [PASSWORD]),
    'every password passes': ('.zero:  cp 16\n        ccf\n        ret c\n', '.zero:  and 15\n' + 2 * NOP, [PASSWORD]),
    'a password may skip rooms': ('        dec c\n        scf\n        ret nz\n', '        dec c\n        scf\n        nop\n', [PASSWORD]),
    'a password takes medals away': ('        cp b\n        jr c,.next\n        jr z,.next\n        ld (hl),a\n', '        cp b\n        jr z,.next\n        ld (hl),a\n', [PASSWORD]),
    'the old memory counts': ('        ld hl,VARS              ; variables, AYCOPY and PROGRESS\n        ld de,VARS+1\n        ld bc,255\n', '        ld hl,VARS\n        ld de,VARS+1\n        ld bc,64\n', [MEMORY]),
    'the border stays red': ('        xor a\n        out (0xFE),a\n', '        xor a\n' + 2 * NOP, [SCREEN('1 128')]),
    # sounds and keys
    'winning sounds like being caught': ('        ld hl,s_won\n', '        ld hl,s_caught\n', [1]),
    'the drum moves with the chords': ('        jr nz,.drum             ; it', '        nop\n        nop                     ; it', [MUSIC]),
    'a chord stays where it is': ('        add a,(ix+V_SHIFT)\n', 3 * NOP, [MUSIC]),
    'no note sways': ('        sub e\n        jr c,.steady\n', '        sub e\n        jr .steady\n', [MUSIC]),
    'the periods are not rounded': ('        jr nc,.exact\n        inc hl\n', '        jr nc,.exact\n' + NOP, [MUSIC]),
    'an effect hisses like the drum under it': ('        ld a,0x38               ; three tones, no noise\n        ld (AYCOPY+7),a\n', 5 * NOP, [MUSIC]),
    'every room has the same tune': ('        ld hl,roomtune\n        add hl,de\n', '        ld hl,roomtune\n' + NOP, [MUSIC]),
    'the end has the tune of the last room': ('ending: ld a,TUNE_NIGHT\n        call play\n', 'ending:\n', [MUSIC]),
    'the tune starts again with every room': ('        cp (hl)\n        ret z\n        ld (hl),a\n        ld e,a\n        ld hl,tunes\n', '        cp (hl)\n        nop\n        ld (hl),a\n        ld e,a\n        ld hl,tunes\n', [MUSIC]),
    'cursor up goes down': ('0xEF,8,1,0', '0xEF,8,3,0', [KEYS]),
    'a held key runs': ('        ld (hl),7\n        inc a\n', '        ld (hl),1\n        inc a\n', [KEYS]),
    'ears repeat': ('        dec a\n        cp 4\n        jr nc,main\n', '        dec a\n        cp 5\n        jr nc,main\n', [KEYS]),
    'only one press waits': ('        jr z,.free\n        inc hl\n', '        jr z,.free\n' + NOP, [KEYS]),
    'the second of two keys is lost': ('        ld a,b                  ; the second new', '        jr .next\n        ld a,b                  ; the second new', [KEYS]),
    'F and a direction are a step': ('        jr z,.first\n        ld a,b ', '        jr z,.first\n        jr .first\n        ld a,b ', [KEYS]),
    'a press right after R is lost': ('shown:  call redraw\n', 'shown:  call redraw\n        call nokeys\n', [KEYS]),
    'a held key walks into a new game': ('        call nokeys\n        xor a\n        ld (acting),a\n', '        call nokeys\n        xor a\n' + 3 * NOP, [KEYS]),
    'a quick tap skips the message': ('        ld a,(grace)\n        or a\n        jr nz,main\n', 4 * NOP, [KEYS]),
    'a shift is any key': ('        cp SHIFT\n        jr nz,.got\n', '        cp SHIFT\n        jr .got\n', [KEYS]),
    'M is any key': ('        cp C_M\n        ret nz\n        call hush\n', '        ret\n' + 3 * NOP, [KEYS]),
    'one held key is many on the map': ('.up:    halt\n        call anydown\n        jr nz,.again\n', '.up:    halt\n        call anydown\n' + 2 * NOP, [KEYS]),
    'the EAR socket is a key': ('        cpl\n        and 31\n        ret\n', '        cpl\n        nop\n        ret\n', [KEYS]),
    'the chip is never found': ('.none:  ld a,e\n', '.none:  ld a,1\n', [SPEAKER]),
    'the chip is always found': ('.none:  ld a,e\n', '.none:  xor a\n', [SPEAKER]),
    'the speaker is as low as the AY': ('        push af\n        ld bc,0x0800\n        call voice\n        ld bc,0x0800\n',
                                       '        push af\n        ld bc,0x0400\n        call voice\n        ld bc,0x0400\n', [SPEAKER]),
    'the speaker knows no volume': ('        ld c,a\n        exx\n', '        ld c,120\n        exx\n', [SPEAKER]),
    'the two tones are out of step': ('        call voice\n        pop af\n', '        call voice\n        ld h,128\n        pop af\n', [SPEAKER]),
    'a sound turns the border black': ('        ld (buzz.edge+1),a\n        ld a,6\n', '        ld a,6\n', [SPEAKER]),
    'a sound keeps the border coloured': ('        ld (buzz.edge+1),a\n.black:', '.black:', [SPEAKER]),
    'drawing waits for the sound': ('        ld b,160\n', '        ld b,0\n', [SPEAKER]),
    'the half step waits for the sound': ('        or a                    ; the next picture as soon as with the AY\n        ret nz\n', '        or a\n', [SPEAKER]),
    'the title is silent without the AY': ('tune48: halt\n', 'tune48: halt\n        ret\n', [SPEAKER]),
    'the interrupt cuts the tune': ('        di\n        ld a,1\n', '        ld a,1\n', [SPEAKER]),
    'the tune has no bass': ('        ld bc,0x0404\n', '        ld bc,0x0402\n', [SPEAKER]),
    'the tune never fades': ('.old:   ld a,(AYCOPY+9)\n', '.old:   ld a,6\n', [SPEAKER]),
    'a rest is not silent': ('        ld b,128\n        ld hl,nothing\n', '        ld b,128\n' + 3 * NOP, [SPEAKER]),
    'ears end the aiming': ('.other: add a,3 ', '.other: ld hl,aim\n        ld (hl),0\n        add a,3 ', [KEYS]),
    'a new game still aims': ('        ld (over),a\n        ld (aim),a\n        ld a,2\n', '        ld (over),a\n' + 3 * NOP + '        ld a,2\n', [KEYS]),
}


BROKEN_TAPE = {                 # the same for the loader with the stripes: (right code, wrong code), test_stripes.py must see it
    'the tone is red and cyan': ('TONE    equ 0 ', 'TONE    equ 2 '),
    'the tone is black and red': ('OTHER   equ 3', 'OTHER   equ 2'),
    'the data are blue and yellow': ('DATA    equ 5', 'DATA    equ 1'),
    'the stripes stay the same in the data': ('        ld a,c\n        xor DATA\n        ld c,a\n', '        ld a,c\n        nop\n        nop\n        ld c,a\n'),
    'a damaged byte is loaded': ('        ld a,h\n        cp 1\n        ret\n', '        ld a,h\n        scf\n        ret\n'),
    'any flag will do': ('        inc a                   ; 0xFF, or it is not a block of ours\n        ret nz\n', '        xor a\n        nop\n'),
    'an error starts the game': ('        ret c\n        rst 8\n', '        ret\n        rst 8\n'),
    'SPACE does not stop it': ('        ret nc                  ; SPACE\n', '        nop\n'),
    'one byte of the game is missing': ('        ld de,LENGTH\n', '        ld de,LENGTH-1\n'),
    'long bits are heard as short ones': ('        ld a,0xCB\n', '        ld a,0xE5\n'),
    'the border keeps its last stripe': ('        ld hl,0x053F            ; the ROM', '        ld hl,0x0552            ; the ROM'),
}


def attempt_tape(item: tuple) -> tuple[str, str]:
    name, (right, wrong) = item
    assert TAPE.count(right) == 1, f'{name}: {TAPE.count(right)} places'
    with tempfile.TemporaryDirectory() as place:
        folder = Path(place)
        (folder / 'build').mkdir()
        (folder / 'tape.asm').write_text(TAPE.replace(right, wrong))
        for file in 'symbols.json', 'game.bin':
            (folder / 'build' / file).symlink_to(HERE / 'build' / file)
        blocks = build.striped_blocks(build.black_is_paper((HERE / 'loading.scr').read_bytes()), (HERE / 'build/game.bin').read_bytes(), folder)
        (folder / 'build/chaosbunny48.tzx').write_bytes(build.tzx(blocks))
        run = subprocess.run([sys.executable, HERE / 'tests/test_stripes.py'], capture_output=True, text=True,
                             env={**os.environ, 'ZX': str(folder)}, timeout=240)
        assert 'Traceback' not in run.stderr, f'{name}: {run.stderr}'
        return name, 'the loader: ' + ', '.join(json.loads(run.stdout)['wrong']) if run.returncode else ''


def attempt(item: tuple) -> tuple[str, str]:
    name, (right, wrong, tests) = item
    assert SOURCE.count(right) == 1, f'{name}: {SOURCE.count(right)} places'
    traces = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as place:
        folder = Path(place)
        (folder / 'build').mkdir()
        (folder / 'game.asm').write_text(SOURCE.replace(right, wrong))
        (folder / 'build/data.inc').write_text((HERE / 'build/data.inc').read_text())
        (folder / 'build/rules.mjs').symlink_to(HERE / 'build/rules.mjs')
        assembler = Assembler(folder / 'game.asm')
        (folder / 'build/game.bin').write_bytes(assembler.run()[1])
        (folder / 'build/symbols.json').write_text(json.dumps(assembler.symbols))
        for test in tests:
            if test == KEYS:
                job, where = ['test_keys.py'], 'the keys'
            elif test == SPEAKER:
                job, where = ['test_speaker.py'], 'the speaker'
            elif test == MUSIC:
                job, where = ['test_music.py'], 'the music'
            elif test == GAME:
                job, where = ['test_game.py', traces], 'the whole game'
            elif test == PASSWORD:
                job, where = ['test_password.py'], 'the passwords'
            elif test == MEMORY:
                job, where = ['test_memory.py'], 'the memory'
            elif isinstance(test, str):
                job, where = ['test_session.py', traces / f'room-{test.split()[0]}.json', test.split()[0], '1500', *test.split()[1:]], f'the screen of room {test}'
            else:
                trace, where = (f'room-{test}.json', f'room {test}') if test > 0 else (f'fuzz-{-test}.json', 'a random room')
                job = ['test_rules.py', traces / trace, str(max(test, 0))]
            try:
                run = subprocess.run([sys.executable, HERE / 'tests' / job[0], *job[1:]], capture_output=True, text=True,
                                     env={**os.environ, 'ZX': str(folder)}, timeout=120)
            except subprocess.TimeoutExpired:
                return name, f'{where}, it hangs'
            if run.returncode:
                assert 'Traceback' not in run.stderr or 'AssertionError' in run.stderr, f'{name}: {run.stderr}'
                return name, where
    return name, ''


def main() -> None:
    with ThreadPoolExecutor(6) as pool:
        chosen = lambda broken: [item for item in broken.items() if sys.argv[2:] == [] or sys.argv[2] in item[0]]   # noqa: E731
        found = {**dict(pool.map(attempt_tape, chosen(BROKEN_TAPE))), **dict(pool.map(attempt, chosen(BROKEN)))}
    for name, where in found.items():
        print(f'{name:<47}', f'noticed in {where}' if where else 'NOT NOTICED')
    print(f'{sum(map(bool, found.values()))} of {len(found)} noticed')
    sys.exit(not all(found.values()))


if __name__ == '__main__':
    main()
