#!/usr/bin/env python3
"""Recorded games on the whole machine, by keys only. test_session.py <trace.json> <room 1-18> <actions> [sk or en] [128]

After every action the screen must equal, byte for byte, the pictures the rules ask for, and both lines of text must say
the truth: numbers, rules said for the first time, reasons, nudges, records. Half way through a hop the picture must stand
exactly between its two cells and every 8 x 8 character must be a whole quarter of one picture: bitmap and attribute from
the same owner. So colours never clash. U must bring back the screen that was there before, to the last dot.
"""
import json
import random
import sys
from pathlib import Path

from play import EN, HERE, SK, SYM, Machine, said, text

sys.path.insert(0, str(HERE / 'tools'))
from build import rooms  # noqa: E402
from texts import WANT  # noqa: E402, F401

PICTURES, WATCHED, LIT, BOTH = 48, 64, 128, 192                 # those that a room can show
ROOST, BAT, FOX, FEED, SUSP, RANDY, ROCK = 22, 24, 26, 30, 31, 35, 46
WATER, NUDGE = 9, 3


def quarter(m, picture, i):
    """Attribute and eight rows of quarter i of a picture. Light of a fox or the lamp, water around it, or flashing."""
    p = SYM['pictures'] + 8 * (picture & 63)
    gfx, attr = m[p] + 256 * m[p + 1] + 8 * i, m[p + 2 + i]
    if picture & BOTH == BOTH:
        attr |= 128 if ROOST <= picture & 63 < RANDY else 8
    elif picture & BOTH:
        attr = attr & (0x38 if picture & WATCHED else 0xFF) | 0x46
    return (attr, *(m[gfx + n] for n in range(8)))


def on_screen(m, r, c):
    base = 0x4000 | (r & 0x18) << 8 | (r & 7) << 5 | c
    return (m[0x5800 + r * 32 + c], *(m[base + 256 * n] for n in range(8)))


def fox(machine, i):
    record = machine.memory[SYM['FOXES'] + 16 * i:SYM['FOXES'] + 16 * i + 3]
    return FEED if record[2] == 3 else record[1] + (SUSP if record[2] == 1 else FOX)


def movers(machine):
    """Who is drawn in this half step, in this order: from, to, picture. The bat crosses two cells, half way it is over the first."""
    m, v, out = machine.memory, machine.v, []
    old, new = m[SYM['oldpos']], m[SYM['randy']]
    if old != new:
        both = m[SYM['MAP'] + old] == m[SYM['MAP'] + new] == WATER
        out.append((old, new, RANDY + 4 * v('ears') + v('rface') | BOTH * both))
    for i in range(v('nfox')):
        old, new = m[SYM['oldpos'] + 1 + i], m[SYM['FOXES'] + 16 * i]
        if old != new:
            out.append((old, new, fox(machine, i)))
    first, second = m[SYM['batpath']], m[SYM['batpath'] + 1]
    return out + [(first if second else v('batold'), first, BAT + 1)] * flew(machine)


def flew(machine):
    return machine.v('bat') != machine.v('batold')


class Session:
    """What the two lines must say, from the facts in the trace and nothing else."""

    def __init__(self, number: int, room: dict, language: int):
        self.number, self.room, self.language = number, room, language
        self.told, self.catches, self.best = set(), 0, 0
        self.again()

    def nudge(self) -> str:
        wants = self.room['wants']
        return f'WANT{wants[(self.catches - NUDGE) % len(wants)]}' if self.catches >= NUDGE else ''

    def again(self) -> None:
        self.over, self.aim, self.record, self.marks = 0, False, False, list(self.room['marks'])
        self.guided, self.message = bool(self.marks), self.nudge() or 'NAME'
        self.history = []

    def beat(self, action: int, outcome: int, state: list, why) -> None:
        self.aim = False
        if outcome == 1:
            return
        self.history.append(list(self.marks))
        self.marks = self.marks[1:] if self.marks and self.marks[0] == action else []
        self.over, self.message = outcome if outcome > 1 else 0, ''
        if outcome == 2:
            self.message, self.catches = f'WHY{why}', self.catches + 1
        elif outcome == 3:
            beats, par = state[4], self.room['par']
            self.message = 'RESULT' + ('2' if beats <= par else '1' if beats * 4 <= par * 5 else '0')
            self.record = not self.best or beats < self.best
            self.best = beats if self.record else self.best
        elif self.guided and 0 in why:
            self.told.add(0)
            self.message = 'SPOTTED'
        elif new := [number for number in why if number not in self.told]:
            self.told.add(new[0])
            self.message = f'HINT{new[0]}'

    def undo(self) -> None:
        self.message = self.over == 2 and self.nudge() or 'UNDONE'
        self.marks, self.over, self.aim = self.history.pop(), 0, False

    def lines(self, state: list) -> list[str]:
        say = lambda name: said(name, self.language, room=self.number, beats=state[4], par=self.room['par'], carrots=state[2],  # noqa: E731
                                sneak=state[3], line=self.number)
        top = f'{self.number:02} ' + said(f'NAME{self.number - 1}', self.language) if self.message == 'NAME' else say(self.message or 'STATUS')
        mark = self.marks[0] if self.marks else -1
        low = ('CAUGHT' if self.over == 2 else 'RECORD' if self.over and self.record else 'WON' if self.over else 'AIM' if self.aim
               else ('GOFF' if mark < 0 else 'GSTEP' if mark < 4 else 'GTHROW' if mark < 8 else 'GWAIT' if mark > 8 else 'GUP' if state[1] else 'GDOWN')
               if self.guided else 'DOWN' if state[1] else 'UP')
        return [top, say(low)]


def main():
    games = json.loads(Path(sys.argv[1]).read_text())[0]['games']
    room, actions, language, machine = int(sys.argv[2]), int(sys.argv[3]), EN if 'en' in sys.argv else SK, Machine('128' if '128' in sys.argv else '48')
    dice = random.Random(room)
    dice.shuffle(games)
    machine.room(room, language)
    m, session = machine.memory, Session(room, rooms()[room - 1], language)
    arrow = lambda way, side: (0x46, *(m[SYM['arrows'] + 16 * way + 8 * side + n] for n in range(8)))  # noqa: E731
    whole = {quarter(m, p | light, i) for p in range(PICTURES) for light in (0, WATCHED, LIT, BOTH) for i in range(4)}
    whole |= {arrow(way, side) for way in range(4) for side in (0, 1)}
    flying = {quarter(m, BAT + 1, i) for i in range(4)}
    times, checked, halves, flights, arrows, refused, colours, undone, lines = [], 0, 0, 0, 0, 0, 0, 0, set()
    first = [0, 0, rooms()[room - 1]['carrots'], 2, 0]

    def look(state):
        lines.add(session.message)
        if [text(machine, 22), text(machine, 23)] != (wanted := session.lines(state)):
            sys.exit(f'{where}: the text says {text(machine, 22)!r} {text(machine, 23)!r} instead of {wanted}')

    def half():
        nonlocal halves, flights
        for r in range(22):
            for c in range(32):
                if on_screen(m, r, c) not in whole:
                    sys.exit(f'room {room}: half step, character {r},{c} belongs to nobody')
        if not flew(machine) and any(on_screen(m, r, c) in flying for r in range(22) for c in range(32)):
            sys.exit(f'room {room}: half step, a bat that stays where it was is shown in flight')
        if outcome == 1 or not (moves := movers(machine)):
            return
        shown = {}                                              # a later one may cover an earlier one, nothing else may
        for old, new, picture in moves:
            shown |= {(old // 16 + new // 16 + i // 2, old % 16 + new % 16 + i % 2): quarter(m, picture, i) for i in range(4)}
        for (r, c), want in shown.items():
            if on_screen(m, r, c) != want:
                sys.exit(f'{where}: half step, character {r},{c} of somebody who moves is missing')
        for old, _, picture in moves:                           # the cell they left is empty, or a fox stays there
            cell = machine.v('batold') if picture == BAT + 1 else old
            stays = [fox(machine, i) for i in range(machine.v('nfox')) if m[SYM['FOXES'] + 16 * i] == m[SYM['oldpos'] + 1 + i] == cell]
            for i in range(4):
                at = cell // 16 * 2 + i // 2, cell % 16 * 2 + i % 2
                if at not in shown and on_screen(m, *at) != quarter(m, [m[SYM['BASE'] + cell], *stays][-1], i):
                    sys.exit(f'{where}: half step, character {at[0]},{at[1]} of a cell that somebody left is wrong')
        halves += 1
        flights += flew(machine)

    where = f'room {room}, the beginning'
    for number, steps in enumerate(games):
        if checked >= actions:
            break
        if number and session.over == 3:                        # any key leaves for the map, and from there back here
            machine.tap('_', up=25)
            if room == 18:                                      # but after the last room there is the end of the story
                for key in 'e', 'SE'[language], 'e':
                    machine.tap(key, up=30)
            machine.tap('Q', up=20)
            machine.press('e', 'loadroom')
        elif number:
            machine.press('R', 'loadroom')
        if number:
            session.again()
        look(first)
        past = [(machine.screen(), first)]
        for action, outcome, state, _, _, events, _, why in steps:
            if 4 <= action < 8 and not machine.v('carrots'):    # X does nothing with empty hands
                break
            where = f'room {room} game {number} action {checked}'
            if 4 <= action < 8:
                machine.press('X', 'hud')
                session.aim = True
                look(past[-1][1])
                machine.press('X', 'hud')                       # changed his mind, twice
                session.aim = False
                look(past[-1][1])
            machine.ports.border.clear()
            took = machine.act(action, half)
            times += [took] * (outcome != 1)
            if (machine.v('over'), machine.v('randy')) != (outcome if outcome > 1 else 0, state[0]):
                sys.exit(f'{where}: the keys did something else than the rules')
            session.beat(action, outcome, state, why)
            machine.frames(4)
            colour = {2: 2, 3: 4}.get(outcome, 6 if 'suspicious' in events else 0)
            if (seen := set(machine.ports.border) - {0}) != {colour} - {0} or machine.ports.border[-1:] not in ([], [0]):
                sys.exit(f'{where}: the border was {seen} instead of {colour}')
            colours += colour > 0
            look(state)
            signs = {}                                          # the arrow of a guard: above it, under it when somebody is there
            for i in (2, 0):
                guard, way = m[SYM['arrow'] + i], m[SYM['arrow'] + i + 1]
                if guard:
                    busy = ROOST <= m[SYM['VIEW'] + guard - 16] & 63 < ROCK
                    signs[(guard + 16, 0) if busy else (guard - 16, 1)] = way
            arrows += len(signs)
            for r in range(22):
                for c in range(32):
                    cell = (r // 2) * 16 + c // 2
                    want = m[SYM['VIEW'] + cell]
                    sign = signs.get((cell, r % 2))
                    if on_screen(m, r, c) != (quarter(m, want, r % 2 * 2 + c % 2) if sign is None else arrow(sign, c % 2)):
                        sys.exit(f'{where}: character {r},{c} should show picture {want}')
            checked, refused = checked + 1, refused + (outcome == 1)
            past = past[:-1] if outcome == 1 else past          # a refused step still turns his head
            past.append((machine.screen(), state))
        machine.frames(25)                                      # the end of a room cannot be skipped at once
        for _ in range(min(dice.choice((0, 1, 2, 99)), len(past) - 1) if session.over != 3 else 0):
            machine.press('U', 'undo')
            session.undo()
            past.pop()
            where = f'room {room} game {number}, U back to beat {past[-1][1][4]}'
            look(past[-1][1])
            now, then = machine.screen(), past[-1][0]
            if any(now[i] != then[i] for i in range(6912) if (i < 4096 or i % 256 < 192) if i < 0x1800 + 22 * 32):
                cells = {(i >> 11) * 8 + (i >> 5 & 7) if i < 6144 else i - 6144 >> 5 for i in range(6912) if now[i] != then[i]}
                sys.exit(f'{where}: another picture than before in rows {sorted(cells)}')
            undone += 1
    if session.over != 3 or room < 18:
        machine.tap('C', up=25)                                 # what the map says about it
        if session.over == 3:                                   # it has moved on to the next room
            machine.tap('Q', up=20)
        row, best = text(machine, 1 + room), f'{session.best:03}' if session.best else ''
        if (row[24:27].strip(), row[31:]) != (best, '✓☆★'[(session.best <= session.room['par']) + (session.best * 4 <= session.room['par'] * 5)] if best else ''):
            sys.exit(f'room {room}: the map says {row!r}, the record is {best}')
        wanted = said('TIMES', language, caught=session.catches) if session.catches else ''
        if text(machine, 21) != wanted:
            sys.exit(f'room {room}: the map says {text(machine, 21)!r} instead of {wanted!r}')
    ms = lambda t: round(t / machine.ms)                        # noqa: E731
    print(json.dumps({'room': room, 'screens': checked, 'beats': checked - refused, 'half_steps': halves, 'flights': flights,
                      'arrows': arrows, 'border': colours, 'undone': undone, 'caught': session.catches, 'best': session.best,
                      'lines': len(lines), 'ms_mean': ms(sum(times) / len(times)), 'ms_max': ms(max(times)),
                      'frames_max': round(max(times) / machine.frame, 1)}))


if __name__ == '__main__':
    main()
