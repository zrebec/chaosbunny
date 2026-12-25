#!/usr/bin/env python3
"""Machines without the AY: every sound must come out of the one-bit speaker, in tune and without slowing the game down.

test_speaker.py ["48" or "Didaktik M"], without a name both at once. Listens to the speaker bit, one entry for each OUT."""
import sys
from multiprocessing import Pool

from play import EN, HERE, KINDS, SYM, Machine, said, text

sys.path.insert(0, str(HERE / 'tools'))
from music import Player, Score, period  # noqa: E402

# what must have happened for each sound: over, events, events2, and the colour of the border
EFFECTS = {'s_caught': (2, 0, 0, 2), 's_won': (3, 0, 0, 4), 's_spot': (0, 16, 0, 6), 's_eat': (0, 64, 0, 0), 's_glass': (0, 0, 1, 0),
           's_lever': (0, 0, 4, 0), 's_wings': (0, 0, 16, 0), 's_creak': (0, 0, 2, 0), 's_water': (0, 0, 8, 0), 's_throw': (0, 4, 0, 0),
           's_pick': (0, 8, 0, 0), 's_ears': (0, 2, 0, 0), 's_step': (0, 1, 0, 0)}
DIRECT = 's_no', 's_undo', 's_move'                          # these are not made by a beat


class Wrong(Exception):
    pass


def check(what, seen, wanted=True):
    if seen != wanted:
        raise Wrong(f'{what}: {seen} instead of {wanted}')


def tone(entries: list[tuple[int, int]]) -> tuple[float, float]:
    """T-states of one period, and the part of it for which the speaker is on."""
    rises = [t for (_, a), (t, b) in zip(entries, entries[1:]) if b > a]
    if len(rises) < 2:
        return 0, 0
    whole = [bit for t, bit in entries if rises[0] <= t < rises[-1]]
    return (rises[-1] - rises[0]) / (len(rises) - 1), sum(whole) / len(whole)


def frames_of(machine: Machine, count: int) -> list[tuple[int, list, list]]:
    """The interrupt of each of the next frames: its start, the entries of its sound, the colours of the border."""
    out = []
    for _ in range(count):
        machine.until('isr')
        start = machine.sim.registers[25]
        machine.ports.speaker.clear()
        machine.ports.border.clear()
        machine.until('isr.end')
        entries, border = machine.ports.speaker[:], machine.ports.border[:]
        if len(entries) > 1 and entries[1][0] - entries[0][0] > 200:        # only the border going black
            entries, border = entries[1:], border[1:]
        out.append((start, entries, border))
    return out


def play(machine: Machine, name: str) -> None:
    """Call `sounds` from the main loop as if this had just happened."""
    machine.until('main')
    memory, registers = machine.memory, machine.sim.registers
    memory[SYM['over']], memory[SYM['events']], memory[SYM['events2']], _ = EFFECTS.get(name, (0, 0, 0, 0))
    registers[12] -= 2                                      # SP
    memory[registers[12]], memory[registers[12] + 1] = SYM['main'] & 255, SYM['main'] >> 8
    registers[24] = SYM['sounds' if name in EFFECTS else 'sound']           # PC
    registers[6], registers[7] = SYM[name] >> 8, SYM[name] & 255            # HL
    machine.until('main')
    memory[SYM['over']] = memory[SYM['events']] = memory[SYM['events2']] = 0


def share(machine: Machine, entries: list) -> float:
    return (entries[-1][0] - entries[0][0]) / machine.frame if entries else 0


def effects(kind: str) -> None:
    m = Machine(kind=kind)
    m.room(4)
    m.frames(20)
    check('silence between the sounds', frames_of(m, 20)[-1][1], [])
    for name in (*EFFECTS, *DIRECT):
        colour = EFFECTS[name][3] if name in EFFECTS else 0
        data, place = [], SYM[name]
        while m.memory[place + 3 * len(data)] != 255:
            at = place + 3 * len(data)
            data.append((m.memory[at] + 256 * m.memory[at + 1], m.memory[at + 2]))
        play(m, name)
        heard = frames_of(m, len(data) + 1)
        for i, ((start, entries, border), (period, volume)) in enumerate(zip(heard, data)):
            where, long = f'{name}, frame {i}', share(m, entries)
            check(f'{where}: the part of a frame that sounds, {long:.2f}', .44 < long < .55)
            check(f'{where}: the border', set(border), {colour if i < 5 else 0})
            length, on = tone(entries)
            if length:                                      # an octave above the AY, less a tone
                check(f'{where}: its pitch {length / (16 * period * 72 / 64):.3f}', abs(length / (16 * period * 72 / 64) - 1) < .02)
                check(f'{where}: its width {on:.2f}, volume {volume}', abs(on - volume / 32) < .05)
        check(f'{name}: silent afterwards', heard[-1][1], [])
        starts = [start for start, _, _ in heard]
        check(f'{name}: no interrupt is lost', {round((b - a) / m.frame, 2) for a, b in zip(starts, starts[1:])}, {1.0})
    m.ports.key = 'Z'
    m.until('hud')                                          # the third frame of this sound: the game already draws
    m.ports.key, drawing = '', share(m, frames_of(m, 1)[0][1])
    check(f'the part of a frame that sounds while the game draws, {drawing:.2f}', .28 < drawing < .34)
    m.until('main')
    answer = sum(m.act(8) for _ in range(20)) / 20 / m.ms
    check(f'an answer takes {answer:.0f} ms, with the AY it is 99', answer < 108)


def heard(entries: list, first: int) -> tuple[float, float]:
    """One of the two tones: T-states of its period and its width, counted in entries, 144 T from one to the next."""
    bits = [bit for _, bit in entries[first::2]]
    ends = [i for i, (a, b) in enumerate(zip(bits, bits[1:]), 1) if a > b]      # a louder tone begins sooner, but it ends when it always did
    most = max((b - a for a, b in zip(ends, ends[1:])), default=0)
    ends = [a for a, b in zip(ends, [*ends[1:], 1 << 30]) if b - a > most / 2]    # a tone that gets softer just as it begins, begins again
    if len(ends) < 2:
        return 0, sum(bits) / max(len(bits), 1)
    return 144 * (ends[-1] - ends[0]) / (len(ends) - 1), sum(bits[ends[0]:ends[-1]]) / (ends[-1] - ends[0])


def title(kind: str, passes: int = 1000) -> None:
    """The tune of the title against the score, one pass of 21 ms for each frame of the player."""
    m = Machine(kind=kind)
    m.until('title')
    check('the tune starts with the title', m.go(SYM['tune48.pass'], 500), True)
    marks = []
    for _ in range(passes + 2):
        marks.append((m.sim.registers[25], len(m.ports.speaker)))
        m.until('tune48.pass')
    player = Player(Score(), 'title')
    parts: list[list] = [[], []]                               # note, first pass, volumes
    for i in range(1, passes + 1):
        player.step()
        for k, voice in enumerate(player.voices[1:]):
            if voice.struck and player.tick == player.speed or i == 1:
                parts[k].append([voice.note, i, []])
            parts[k][-1][2].append(voice.volume)
    for k, which in enumerate(('the tune', 'the bass')):
        for note, first, volumes in parts[k][:-1]:
            entries = m.ports.speaker[marks[first][1]:marks[first + len(volumes)][1]]
            length, on = heard(entries, 1 - k)
            where = f'{which}, frames {first} to {first + len(volumes) - 1}'
            check(f'{where}: entries', len(entries), 1024 * len(volumes))
            if note is None:
                check(f'{where}: it rests', any(bit for _, bit in entries[1 - k::2]), False)
                continue
            wanted = 32 * period(note) * 72 / 64
            check(f'{where}: its pitch {length / wanted:.3f}', abs(length / wanted - 1) < .02)
            check(f'{where}: its width {on:.2f}', abs(on - sum(volumes) / len(volumes) / 32) < .06)
    long = sorted((b - a) / m.frame for (a, _), (b, _) in zip(marks[1:], marks[2:]))
    check(f'one pass for a frame, {long[0]:.2f} to {long[-1]:.2f} of it', kind != '48' or 1.04 < long[0] and long[-1] < 1.14)
    gaps = {'inside a note': [], 'at an empty row': [], 'at a note': []}
    row = Score().tunes['title'][0]
    for i, ((_, a), (_, b)) in enumerate(zip(marks[1:-1], marks[2:]), 1):
        gaps['at a note' if any(first == i for voice in parts for _, first, _ in voice) else 'inside a note' if (i - 1) % row else 'at an empty row'].append(
            (m.ports.speaker[a][0] - m.ports.speaker[a - 1][0]) / m.ms)
    for where, most in ('inside a note', .25), ('at an empty row', .7), ('at a note', 2.3):
        check(f'the longest silence {where}, {max(gaps[where]):.2f} ms', max(gaps[where]) < most)
    for loud in (False, True):
        m.tap('M', up=5)
        m.ports.speaker.clear()
        m.frames(30)
        check('M switches the tune', any(bit for _, bit in m.ports.speaker), loud)
    for i, pause in enumerate(range(60, 130), 1):           # the same key twice, while the processor plays: none is lost
        for wait in pause, 200:
            m.ports.key = 'M'
            m.go(0x10000, 25)
            m.ports.key = ''
            m.go(0x10000, wait)
        check(f'M twice, {pause} ms apart', m.v('quiet'), 0)
    m.tap('E', up=20)
    check('E starts the English game', text(m, 23), said('ANYKEY', EN))


def machine(kind: str) -> str:
    try:
        return listen(kind)
    except Wrong as error:                                  # sys.exit in a worker would leave the pool waiting
        return f'WRONG {kind}: {error}'


def listen(kind: str) -> str:
    m = Machine(kind=kind)
    m.until('title')
    check(f'{kind}: the chip is missing', m.v('speaker') > 0, kind != '128')
    if kind == '128':
        m.room(4)
        for name in EFFECTS:
            play(m, name)
            m.frames(30)
        check('128: the speaker is used', any(bit for _, bit in m.ports.speaker), False)
        return kind
    effects(kind)
    title(kind)
    return kind


if __name__ == '__main__':
    kinds = sys.argv[1:] or list(KINDS)
    with Pool(len(kinds)) as pool:
        results = pool.map(machine, kinds)
    wrong = [r for r in results if r.startswith('WRONG')]
    sys.exit('\n'.join(wrong) or print(*results, sep=', ', end=': the sound is right\n'))
