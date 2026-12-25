#!/usr/bin/env python3
"""What hands do and recorded games never try: held keys, two keys at once, presses during a turn, keys on the map."""
import sys

from play import EN, HERE, SK, SYM, Machine, password, said, text

sys.path.insert(0, str(HERE / 'tools'))

DIRECTIONS = (-16, 1, 16, -1)


class Hands(Machine):
    def __init__(self, room, kind='48'):
        super().__init__(kind)
        self.room(room)
        self.frames(20)
        self.turns, self.now = [], 0

    def hold(self, keys, frames):
        """These keys are down for so many frames. Remembers in which frame a turn was made."""
        self.ports.key = keys
        end = self.sim.registers[25] + frames * self.frame
        while self.sim.registers[25] < end:
            before = self.word('beats')
            self.frames(1)
            self.now += 1
            if self.word('beats') != before:
                self.turns.append(self.now)

    def tapped(self, *keys):
        for key in keys:
            self.hold(key, 3)
            self.hold('', 25)

    def open_ways(self):
        """Keys that lead from here to a free floor."""
        return [key for key, step in zip('QPAO', DIRECTIONS) if self.memory[SYM['MAP'] + self.v('randy') + step] in (3, 4, 5)]


def check(what, seen, wanted):
    if seen != wanted:
        sys.exit(f'{what}: {seen} instead of {wanted}')


for keys in 'QPAO', '7865':                                     # letters and the cursor keys: up, right, down, left
    for way, key in enumerate(keys):
        m = Hands(4)
        m.ports.key = key
        m.until('turn')
        check(f'{key} goes', m.sim.registers[0], way)

for key in 'Z_XM':                                              # only directions repeat
    m = Hands(4)
    m.hold(key, 100)
    check(f'{key} held for two seconds: beats, aim, music off', (m.word('beats'), m.v('aim'), m.v('quiet')), (key in 'Z_', key == 'X', key == 'M'))
    m.hold('', 5)
    m.hold(key, 5)
    m.hold('', 5)
    check(f'{key} pressed again', (m.word('beats'), m.v('aim'), m.v('quiet')), (2 * (key in 'Z_'), 0, 0))
m = Hands(4)
m.tapped('_', '_', '_')
m.hold('U', 100)
check('U held for two seconds takes back', m.word('beats'), 2)
m.hold('', 5)
m.tapped('U', 'U', 'U', 'U')
check('U at the beginning', (m.word('beats'), text(m, 22)), (0, said('UNDONE')))
m.hold('', 20)
m.ports.speaker.clear()
m.hold('U', 5)
check('U with nothing to take back is heard', any(bit for _, bit in m.ports.speaker), True)

m = Hands(4)                                                    # the last 128 worlds are kept, older ones are gone
for _ in range(140):
    m.act(9)
for _ in range(135):
    m.press('U', 'undo')
check('U after 140 beats', m.word('beats'), 12)
m = Hands(1)                                                    # the story is told only once
m.tapped('C', 'e')
check('room 1 again', text(m, 22), '01 ' + said('NAME0'))
m = Hands(1)                                                    # a held direction walks, but not at once
key = m.open_ways()[0]
back = 'AOQP'['QPAO'.index(key)]
m.hold(key, 10)
check('a short press', len(m.turns), 1)
m.hold('', 10)
m.hold(back, 10)
m.hold('', 10)
check('there and back', (len(m.turns), m.word('beats')), (2, 2))
m = Hands(14)                                                   # a long free corridor
m.hold('P', 100)
gaps = [b - a for a, b in zip(m.turns, m.turns[1:])]
if not (m.turns[0] <= 8 and 14 <= gaps[0] <= 24 and all(7 <= g <= 16 for g in gaps[1:]) and len(gaps) >= 4):
    sys.exit(f'a held key walks at frames {m.turns}')
walked = len(m.turns)
m.hold('P_', 40)                                                # the newest key counts, and only once
m.hold('P', 40)                                                 # the older one does not start again by itself
check('SPACE tapped while P is held', len(m.turns) - walked, 1)

m = Hands(4)                                                    # a tap during a turn is kept, also when keys overlap
first = m.open_ways()[0]
m.hold(first, 2)
m.hold(first + 'Z', 2)
m.hold('Z', 2)
m.hold('', 30)
check('step and ears pressed 40 ms apart', (m.word('beats'), m.v('ears')), (2, 1))
for frames in 1, 2:                                             # X and a direction in one quick move, during a turn
    m = Hands(4)
    m.hold('_', frames)
    m.hold('X', frames)
    m.hold('X' + first, frames)
    m.hold('', 40)
    check(f'wait, throw, {frames}/50 s apart', (m.word('beats'), m.v('carrots'), m.v('aim')), (2, 0, 0))
for pair, wanted in ('X' + first, (1, 0, 0, 0)), (first + 'Z', (2, 1, 0, 1)):   # both keys go down in the same 1/50 s
    m = Hands(4)
    m.hold(pair, 4)
    m.hold('', 40)
    check(f'{pair} at once: beats, carrots, aim, ears', (m.word('beats'), m.v('carrots'), m.v('aim'), m.v('ears')), wanted)
m = Hands(4)                                                    # CAPS SHIFT and SYMBOL SHIFT are no keys here
m.hold('cs', 40)
check('the shifts do nothing', (m.word('beats'), m.v('aim'), m.v('over')), (0, 0, 0))

m = Hands(4)                                                    # a step right after R counts
m.ports.key = 'R'
m.until('loadroom')
m.hold(first, 4)
m.hold('', 30)
check('a step right after R', m.word('beats'), 1)


def caught(room=4):
    """Runs into a fox, by keys, in whatever way this room offers."""
    for attempt in range(60):
        hands = Hands(room)
        hands.random.seed(attempt)
        for _ in range(50):
            hands.act(hands.random.choice((0, 0, 1, 2, 3)))
            if hands.v('over') == 2:
                return hands
            if hands.v('over'):
                break
    sys.exit('nobody caught him')


m = caught()
m.hold(first, 4)                                                # one more tap in the rhythm of the game
m.hold('', 4)
check('a quick tap does not skip the message', m.v('over'), 2)
m.hold('', 25)
m.hold(first, 100)                                              # the key that tries again does not walk, however long it is held
check('the key that starts again: beats, over', (m.word('beats'), m.v('over')), (0, 0))
m.hold('', 3)
m.hold(first, 4)
m.hold('', 30)
check('and pressed again', m.word('beats'), 1)
m = caught()
beats = m.word('beats')
m.hold('', 25)
m.tapped('U')
check('U after being caught', (m.v('over'), m.word('beats')), (0, beats - 1))
m = caught()
m.hold('', 25)
m.tapped('C')
check('C after being caught shows the map', (text(m, 0), text(m, 21)), (said('CELLAR'), said('TIMES', caught=1)))
m.tapped('C')
check('and back', (m.v('over'), text(m, 23)), (2, said('CAUGHT')))

m = Hands(4)                                                    # aiming survives ears and waiting, a new game ends it
m.tapped('X')
for key in 'Z_':
    m.tapped(key)
    check(f'aiming after {key}', m.v('aim'), 1)
m.tapped('R')
check('aiming in a new game', m.v('aim'), 0)

m = Hands(6)                                                    # the map and the help come in between, the room waits
m.tapped('_', 'Z', '_', 'X')
before = m.screen()
for keys in 'CC', 'Hee', 'CQAHeeC', 'CL_C', 'CLABC000_C':
    m.tapped(*keys)
    check(f'after {keys} he goes on where he was', m.screen() == before, True)
m.tapped('M')
check('M says it is off', text(m, 22), said('MUSIC1'))
m.tapped('M')
check('M says it is on', text(m, 22), said('MUSIC0'))

m = Machine()                                                   # the map: up and down around all rooms, shut ones stay shut
m.title()
m.tap('E', up=20)
for shift in 'c', 's', 'cs':
    m.tap(shift, up=20)
check('a shift is not any key', text(m, 23), said('ANYKEY', EN))
m.tap('M', up=20)
check('M is not any key either', (text(m, 23), m.v('quiet')), (said('ANYKEY', EN), 1))
m.tap('M', up=20)
m.tap('e', up=20)
rooms = []
for key in 'A' * 18 + 'Q' * 18 + '6' * 18 + '7' * 18:
    m.tap(key, down=2, up=8)
    rooms.append(m.v('pick'))
check('up and down', rooms, 2 * [*range(1, 18), 0, *range(17, -1, -1)])
for i, pause in enumerate(range(60, 130), 1):                   # the same key twice as fast as fingers can: none is lost
    for wait in pause, 200:
        m.ports.key = 'A'
        m.go(0x10000, 25)
        m.ports.key = ''
        m.go(0x10000, wait)
    check(f'A twice, {pause} ms apart', m.v('pick'), 2 * i % 18)
m.password([2, 1, 3] + 15 * [0])
check('after a password the next room is marked', (m.v('pick'), [text(m, 2 + i)[31:] for i in range(4)]), (3, ['☆', '✓', '★', '']))
check('its password', text(m, 22), '  ' + said('PASS', EN) + ' ' + password([2, 1, 3] + 15 * [0]))
m.tap('C', up=30)
check('C leads to the title', text(m, 23), said('LANGUAGE'))
m.tap('S', up=20)
m.tap('e', up=20)
check('and the medals stay', [text(m, 2 + i)[31:] for i in range(4)], ['☆', '✓', '★', ''])

m = Hands(1, '128')                                             # M: music off once, however long it is held, then on again
m.hold('M', 60)
m.hold('', 3)
m.ports.log.clear()
m.hold('', 50)
check('music that is off', [v for _, register, v in m.ports.log if register in (9, 10) and v], [])
m.hold('M', 5)
m.ports.log.clear()
m.hold('', 50)
check('music that is on again', any(register in (9, 10) and v for _, register, v in m.ports.log), True)

print('keys, map and music right')
