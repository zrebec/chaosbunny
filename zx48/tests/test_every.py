#!/usr/bin/env python3
"""Every position a room can get into, and every action in it: the Z80 must answer like the original game.

node trace.mjs <rules.mjs> - every 7 | test_every.py 7"""
import json
import sys

from test_rules import Rules


def put(z: Rules, state: list, lamp: int) -> None:
    randy, ears, carrots, sneak, beats, items, foxes, lamps, pulled, bats = state
    m, at = z.m, z.sym
    for i, value in enumerate((randy, ears, carrots, sneak, beats & 255, beats >> 8)):
        m[at['randy'] + i] = value
    for i in range(4):
        m[at['items'] + i] = items[i] if i < len(items) else 0
    for i, (cell, facing, mode, resume, step, timer, target) in enumerate(foxes):
        for k, value in enumerate((cell, facing, mode, resume, timer, target, step)):
            m[at['FOXES'] + 16 * i + k] = value
    for cell, mode, goal, timer in bats:
        m[at['bat']], m[at['batmode']], m[at['batgoal']], m[at['battime']] = cell, mode, goal, timer
    if [m[at['lamp']], m[at['pulled']]] != [lamp * lamps, pulled]:
        m[at['lamp']], m[at['pulled']] = lamp * lamps, pulled
        z.call('buildbase')                                     # the light moves the shadows in the map


def main() -> None:
    z, room = Rules(), int(sys.argv[1])
    z.m[z.sym['room']] = room - 1
    z.call('loadroom')
    lamp, positions, worst, slow = z.v('lamp'), 0, 0, 0
    for line in sys.stdin:
        before, after = json.loads(line)
        positions += 1
        for action, wanted in enumerate(after):
            put(z, before, lamp)
            outcome, cost, _ = z.beat(action)
            if [outcome, now := z.state()] != wanted:
                sys.exit(f'room {room}, {before} action {action}\n Z80 {outcome} {now}\n TS  {wanted}')
            worst, slow = max(worst, cost), slow + (cost > z.ms)
    print(json.dumps({'room': room, 'positions': positions, 'actions': 10 * positions, 'beat_ms_max': round(worst / z.ms, 1),
                      'beats_over_1_ms': round(slow / positions / 10, 3)}))
    sys.exit(not positions)


if __name__ == '__main__':
    main()
