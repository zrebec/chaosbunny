#!/usr/bin/env python3
"""Run every recorded beat of the web game through the real Z80 code: the whole state must be the same, and so must the
picture of every cell, the sound, the reason why he was caught, the rule said for the first time and the worlds that U
brings back. test_rules.py <trace.json> [room 1-18]"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from random import Random

from play import HERE, SYM, Machine

sys.path.insert(0, str(HERE / 'tools'))
import texts  # noqa: E402
from build import KIND, room_record, rooms  # noqa: E402

RETURN, STACK, SPARE_RAM = 0x0066, 0xFD00, 0xE000          # the copy of the title is not needed here
ANYWHERE = 3                                                # random rooms take the place of this one, it has no marks
SUSPECT, DIVERT, EAT = 1, 2, 3

# numbers of the pictures, written down here once more on purpose
FLOOR, SHADE, LAMP, SHUT, DOOR, TOP, FACE, CARROT, CONE, NEXT1, NEXT2 = (2, 3), 4, 6, 7, 9, 10, 11, 12, 13, 15, 16
AIM, LAMPON, OPEN, AIMLAMP, WON, ROOST, BAT, FOX, FEED, SUSP, RANDY, HIT, ROCK, GUIDE = 17, 18, 19, 20, 21, 22, 24, 26, 30, 31, 35, 43, 46, 47
WATCHED, LIT, BOTH = 64, 128, 192
NEAR = [(x, y) for y in (-1, 0, 1) for x in (-1, 0, 1)]
LOUD = [('suspicious', 's_spot'), ('eat', 's_eat'), ('lampOut', 's_glass'), ('lever', 's_lever'), ('batHeard', 's_wings'),
        ('creak', 's_creak'), ('wade', 's_water'), ('throw', 's_throw'), ('pickup', 's_pick'), ('ears', 's_ears'), ('step', 's_step')]


def wanted(tiles: str, lit: set[int], signs: list | None, state: list, outcome: int, who: int | None, way: int, aim: bool,
           mark: int) -> list[int]:
    """The picture of every cell, from the state of the ORIGINAL game only. `way` is where Randy last stepped or threw,
    `mark` the action that the first two rooms ask for, or -1."""
    randy, ears, _, _, _, items, foxes, lamp, pulled, bats = state
    at = lambda x, y: tiles[y * 16 + x] if 0 <= x < 16 and 0 <= y < 11 else '#'  # noqa: E731
    view = []
    for c, tile in enumerate(tiles):
        x, y, light = c % 16, c // 16, LIT if c in lit else 0
        if tile == '#':                                         # rock inside a wall, bricks where the cell below is open
            light = LIT if any(0 <= x + i < 16 and (y + j) * 16 + x + i in lit for i, j in NEAR if not i or not j) else 0
            view.append(ROCK if all(at(x + i, y + j) == '#' for i, j in NEAR) else light | (TOP if at(x, y + 1) == '#' else FACE))
        else:
            view.append({'D': DOOR, 'L': LAMPON if lamp else LAMP, '+': light | (OPEN if pulled else SHUT)}.get(
                tile, light | (3 if tile == 's' and light else KIND[tile] - 1)))

    def put(cell: int, picture: int) -> None:                   # in water the blue stays around it
        view[cell] = picture | BOTH * (tiles[cell] == 'w')
    somebody = lambda c: ROOST <= view[c] & 63 < ROCK           # noqa: E731
    for c in items:
        put(c, CARROT)
    if signs is not None and outcome < 2:                       # the ears are up: cones, then the next two steps
        for c in {c for s in signs for c in s[0]} - set(items):
            floor = view[c] & ~LIT
            view[c] = CONE if floor in FLOOR else CONE + 1 if floor == SHADE else floor | WATCHED
        for step, dots in (2, NEXT2), (1, NEXT1):
            for c in {s[step] for s in signs} - set(items):
                view[c] = dots
    rank = lambda p: 2 if SUSP <= p < SUSP + 4 else p == FEED   # noqa: E731
    for cell, facing, mode, *_ in foxes:                        # two on one cell: the one that matters more
        picture = FEED if mode == EAT else facing + (SUSP if mode == SUSPECT else FOX)
        if not FOX <= view[cell] < RANDY or rank(picture) >= rank(view[cell]):
            view[cell] = picture
    contact = randy in [f[0] for f in foxes]
    for cell, mode, *_ in bats if who != -1 else []:            # the one that bit him is in his own picture
        if not SUSP <= view[cell] < SUSP + 4:
            view[cell] = BAT if mode else ROOST + (abs(cell % 16 - randy % 16) + abs(cell // 16 - randy // 16) < 5)
    if outcome == 2 and who >= 0 and not contact:               # the fox that saw him flashes
        view[foxes[who][0]] |= BOTH
    put(randy, RANDY + way + 4 * ears if outcome != 2 else HIT + 1 if contact else HIT + 2 if who == -1 else HIT)
    def fly(way_out: int) -> tuple[int, int]:                   # where a carrot lands, and what stopped it
        c, land = randy + way_out, 0
        for _ in range(3):
            if not 0 <= c < 176 or tiles[c] in '#=L':
                return land, c
            land, c = c, c + way_out
        return land, 0
    for way_out in (-1, 16, 1, -16) if aim else ():             # X: where a carrot would land, or what the dark would buy
        land, c = fly(way_out)
        if 0 < c < 176 and tiles[c] == 'L' and lamp:
            view[c] = AIMLAMP
            for shade in lit:
                if tiles[shade] == 's' and not somebody(shade) and view[shade] & 63 != AIM:
                    view[shade] = WON
        elif land and somebody(land):
            view[land] |= BOTH
        elif land:
            put(land, AIM)
    if 0 <= mark < 8:
        ahead = (-16, 1, 16, -1)[mark % 4]
        cell = randy + ahead if mark < 4 else fly(ahead)[0]
        if somebody(cell):
            view[cell] |= BOTH
        else:
            put(cell, GUIDE)
    return view


class Rules(Machine):
    """The machine after LOAD "" and the first two screens. From there its routines are called one by one."""

    def __init__(self) -> None:
        super().__init__()
        self.start()
        self.sym, self.m = SYM, self.memory
        assert self.m[SYM['render.ready']] == 0x76              # render waits for the frame, but no interrupts run here
        self.m[SYM['render.ready']] = 0
        self.sounds = {SYM[name]: name for name in SYM if name.startswith('s_')}

    def call(self, name: str, a: int = 0) -> int:
        m, reg = self.m, self.sim.registers
        m[STACK - 2], m[STACK - 1] = RETURN & 255, RETURN >> 8
        reg[12], reg[0] = STACK - 2, a
        before = reg[25]
        self.sim.run(self.sym[name], RETURN)
        return reg[25] - before

    def v(self, name: str, offset: int = 0) -> int:
        return self.m[self.sym[name] + offset]

    def beat(self, action: int) -> tuple[int, int, str]:
        """Outcome, the longest wait and the sound. A step into water is two turns with a picture between them."""
        self.m[self.sym['action']] = action
        self.call('remember')
        cost = self.call('beat', action)
        outcome = self.sim.registers[0]
        if outcome != 1:
            self.call('commit')
        self.happened()
        wading = outcome == 0 and self.v('wading')
        self.m[self.sym['over']] = outcome if outcome > 1 else 0
        self.m[self.sym['sfxp']] = self.m[self.sym['sfxp'] + 1] = 0
        if outcome != 1:
            self.call('sounds')
        sound = self.sounds.get(self.v('sfxp') + 256 * self.v('sfxp', 1), '')
        if wading:
            cost = max(cost, self.call('second'))
            outcome, sound = self.sim.registers[0], 'two sounds'
            self.happened()
        return outcome, cost, sound

    def happened(self) -> None:
        for name, new in ('ev1', 'events'), ('ev2', 'events2'):
            self.m[self.sym[name]] |= self.v(new)

    def said(self, outcome: int) -> str:
        """The text that this beat puts into the upper line."""
        self.call(*(('ended', outcome) if outcome > 1 else ('hint',)))
        return texts.TEXTS[self.v('msg')][0] if self.v('msg') else ''

    def state(self) -> list:
        v, m, foxes, bats = self.v, self.m, [], []
        for i in range(v('nfox')):
            f = self.sym['FOXES'] + 16 * i
            busy = (m[f + 2], m[f + 3])
            foxes.append([m[f], m[f + 1], *busy, m[f + 6], m[f + 4] if DIVERT in busy or EAT in busy else 0,
                          m[f + 5] if DIVERT in busy else 0])
        if v('bathome'):
            mode = v('batmode')
            bats = [[v('bat'), mode, v('batgoal') if mode in (1, 2) else 0, v('battime') if mode == 2 else 0]]
        items = sorted(c for c in (v('items', i) for i in range(4)) if c)
        return [v('randy'), v('ears'), v('carrots'), v('sneak'), v('beats') + 256 * v('beats', 1), items, foxes,
                1 if v('lamp') else 0, v('pulled'), bats]

    def shown(self, tiles: str, lit: list[int], signs: list | None, state: list, outcome: int, who: int | None, way: int,
              mark: int) -> str:
        """What is wrong with the picture of this beat, or nothing."""
        self.m[self.sym['rface']], self.m[self.sym['over']] = way, outcome if outcome > 1 else 0
        for aim in (0, 1) if state[2] and outcome < 2 else (0,):
            self.m[self.sym['aim']] = aim
            self.call('render')
            want = wanted(tiles, set(lit), signs, state, outcome, who, way, bool(aim), mark if outcome < 2 else -1)
            for c in range(176):
                if self.v('VIEW', c) != want[c]:
                    return f"picture {self.v('VIEW', c)} instead of {want[c]} at {c}{' while aiming' * aim}"
        self.m[self.sym['aim']] = 0
        arrows = sorted([self.v('arrow', i), self.v('arrow', i + 1)] for i in (0, 2) if self.v('arrow', i))
        turning = sorted(s[3] for s in signs or () if s[3] and outcome < 2)
        return '' if arrows == turning else f'arrows {arrows}, turning {turning}'


def told(outcome: int, state: list, par: int, why, said: set[int], guided: bool) -> str:
    """The text the web game would say after this beat, from the facts in the trace."""
    if outcome == 2:
        return f'WHY{why}'
    if outcome == 3:
        return 'RESULT' + ('2' if state[4] <= par else '1' if state[4] * 4 <= par * 5 else '0')
    if outcome == 1:
        return ''
    if guided and 0 in why:
        said.add(0)
        return 'SPOTTED'
    new = next((number for number in why if number not in said), None)
    said.add(new)
    return '' if new is None else f'HINT{new}'


def main() -> None:
    trace, number = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 0
    z, random = Rules(), Random(number)
    beats = games = pictures = worst = total = undone = 0
    lines: Counter[str] = Counter()
    for case in json.loads(trace.read_text()):
        source = rooms()[number - 1] if number else {**case['source'], 'marks': []}
        place = number or ANYWHERE
        if not number:                                          # a random room takes the place of a real one
            record, pointer = room_record(source), SYM['rooms'] + 2 * (ANYWHERE - 1)
            z.m[SPARE_RAM:SPARE_RAM + len(record)] = record
            z.m[pointer], z.m[pointer + 1] = SPARE_RAM & 255, SPARE_RAM >> 8
        tiles = ''.join(source['rows'])
        for game, steps in enumerate(case['games']):
            z.m[SYM['room']], z.m[SYM['over']] = place - 1, 0
            z.call('loadroom')
            for i in range(9):
                z.m[SYM['said'] + i] = 0
            way, said, marks, past = 2, set(), list(source['marks']), [z.state()]
            for i, (action, outcome, expected, lit, signs, events, who, why) in enumerate(steps):
                way = action & 3 if action < 8 else way
                got, cost, sound = z.beat(action)
                where = f"{trace.name} room {number or source['rows']} game {game} beat {i} action {action}"
                if [got, now := z.state()] != [outcome, expected]:
                    sys.exit(f'{where}\n Z80 {got} {now}\n TS  {outcome} {expected}')
                heard = ('s_caught' if outcome == 2 else 's_won' if outcome == 3 else '' if outcome == 1
                         else next((s for e, s in LOUD if e in events), ''))
                if sound not in (heard, 'two sounds'):
                    sys.exit(f'{where}: plays {sound or "nothing"} instead of {heard or "nothing"}, events {events}')
                if outcome != 1:                                    # a refused step changes nothing
                    marks = marks[1:] if marks and marks[0] == action else []
                    text, wanted_text = z.said(outcome), told(outcome, expected, source['par'], why, said, bool(source['marks']))
                    if text != wanted_text:
                        sys.exit(f'{where}: says {text or "nothing"} instead of {wanted_text or "nothing"}')
                    lines[text.rstrip('012345678') if text[:4] == 'HINT' else text] += bool(text)
                    if wrong := z.shown(tiles, lit, signs, expected, outcome, who, way, marks[0] if marks else -1):
                        sys.exit(f'{where}: {wrong}')
                    pictures += 1
                    past.append(expected)
                beats, worst, total = beats + 1, max(worst, cost), total + cost
            for back in range(random.choice((0, 1, 3, 999))):       # U, also after the end and past the beginning
                z.call('undo')
                z.m[SYM['render.ready']] = 0
                if len(past) > 1:
                    past.pop()
                if (now := z.state()) != past[-1] or z.v('over'):
                    sys.exit(f'{where}: U number {back + 1}\n Z80 {now}\n TS  {past[-1]}')
                undone += 1
                if back > 85:
                    break
            games += 1
        if number:
            assert outcome == 3 and expected[4] == case['best'] == source['par'], 'the solver must win at par'
    print(json.dumps({'games': games, 'actions': beats, 'beats': pictures, 'undone': undone, 'beat_ms_max': round(worst / z.ms, 1),
                      'beat_ms_mean': round(total / beats / z.ms, 2), 'won_at_par': bool(number), 'said': lines}))


if __name__ == '__main__':
    main()
