#!/usr/bin/env python3
"""The music: every frame of every tune, as the program tells it to the chip, against the second player in tools/music.py.

test_music.py [tune ...]      whole tunes and the beginning of the second time round, on a 128K; without a name also the effects
that sound over the music, and which tune belongs where."""
import json
import sys
from multiprocessing import Pool

from play import BUILD, HERE, SYM, Machine

sys.path.insert(0, str(HERE / 'tools'))
from music import Player, Score  # noqa: E402


def told(machine: Machine, frames: int) -> list[list[int]]:
    """Registers 0-10 at the end of each interrupt."""
    out = []
    for _ in range(frames):
        machine.until('isr.end')
        out.append(machine.ports.told[:11])
        machine.until('isr')
    return out


def call(machine: Machine, name: str, a: int = 0, hl: int = 0) -> None:
    registers = machine.sim.registers
    back = registers[24]
    registers[12] -= 2                                          # SP
    machine.memory[registers[12]], machine.memory[registers[12] + 1] = back & 255, back >> 8
    registers[0], registers[6], registers[7], registers[24] = a, hl >> 8, hl & 255, SYM[name]


def effects() -> str:
    """Every effect over the tune of the title: channel A belongs to it for as long as it lasts, the others play on."""
    score, m = Score(), Machine('128')
    m.title()
    m.until('whichkey')
    m.memory[SYM['playing']] = 255
    call(m, 'play', a=0)
    m.until('isr')
    player = Player(score, 'title')
    player.hiss = m.v('AYCOPY', 6)
    names = sorted(name for name in SYM if name.startswith('s_') and '.' not in name)
    for name in names * 4:
        place, data = SYM[name], []
        while m.memory[place + 3 * len(data)] != 255:
            data.append([m.memory[place + 3 * len(data) + k] for k in range(3)])
        m.until('isr.end')
        m.until('whichkey')
        player.step()
        call(m, 'sound', hl=place)
        m.until('isr')
        for i, heard in enumerate(told(m, len(data) + 9)):
            wanted = player.step()
            if i < len(data):
                wanted[0], wanted[1], wanted[8], wanted[7] = *data[i], 0x38
            if heard != wanted:
                return f'WRONG {name}, frame {i}: {heard} instead of {wanted}'
    return f'{len(names)} effects over the music'


def places() -> str:
    """Which tune plays where. A room that has the same as the one before does not start it again."""
    names, m = list(Score().tunes), Machine('128')
    now = lambda: names[m.v('playing')]                                                                     # noqa: E731
    m.title()
    seen = [now()]
    for number in range(1, 19):
        m = Machine('128')
        m.room(number)
        seen.append(now())
        if number == 1:
            m.frames(400)
            before = m.word('voices')
            m.tap('R', up=9)                                    # the room again: the tune just goes on
            if m.word('voices') < before:
                return 'WRONG: R starts the tune again'
    m.until('main')
    call(m, 'ending')
    m.frames(20)
    seen.append(now())
    wanted = ['title', *(t for t in ('tiptoe', 'waltz', 'deep', 'tiptoe', 'deep', 'waltz') for _ in range(3)), 'night']
    return 'the right tune in 20 places' if seen == wanted else f'WRONG tunes: {seen}'


def job(name: str) -> str:
    return effects() if name == '+effects' else places() if name == '+places' else tune(name)


def tune(name: str) -> str:
    score = Score()
    m = Machine('128')
    m.title()
    m.until('whichkey')
    m.memory[SYM['playing']] = 255
    call(m, 'play', a=list(score.tunes).index(name))
    m.until('isr')
    frames = round(score.seconds(name) * 50)
    player = Player(score, name)
    player.hiss = m.v('AYCOPY', 6)                              # left by the tune before
    log = []
    for i, heard in enumerate(told(m, frames + 400)):
        wanted = player.step()
        if heard != wanted:
            return f'WRONG {name}, frame {i} (row {i // player.speed}): {heard} instead of {wanted}'
        log.append(wanted)
    if name == 'title':                                         # for test_page.mjs
        (BUILD / 'title.json').write_text(json.dumps(log))
    return f'{name}: {frames} frames and 400 of the next round'


if __name__ == '__main__':
    names = sys.argv[1:] or ['+places', '+effects', *Score().tunes]
    with Pool(min(4, len(names))) as pool:
        results = pool.map(job, names, 1)
    print(*results, sep='\n')
    sys.exit(any(r.startswith('WRONG') for r in results))
