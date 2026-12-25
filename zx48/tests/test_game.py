#!/usr/bin/env python3
"""The whole game from the tape to the night air, by keys only: every room must be won exactly at par.

test_game.py <folder with room-1.json ... from trace.mjs> [sk or en] [128 or "Didaktik M"]
Then the password of that game must open the same cellar on a machine that has just been switched on. Every key and every
screen goes to build/game-sk.json, where the second emulator (test_second.py) has to repeat them.
Nothing here prints how a room is solved (RULES.md, R6)."""
import json
import sys
from hashlib import md5
from pathlib import Path

from play import BUILD, EN, HERE, SK, Machine, password, said, text

sys.path.insert(0, str(HERE / 'tools'))
import texts  # noqa: E402
from build import rooms  # noqa: E402


class Player(Machine):
    """Remembers what was pressed and what was on the screen when all was calm again."""

    def __init__(self, kind):
        super().__init__(kind)
        self.tape: list[tuple[str, int, int, str]] = []

    def key(self, key, wait=25, down=3):
        self.tap(key, down=down, up=wait)
        self.tape.append((key, down, wait, md5(self.screen()).hexdigest()))


def check(what, seen, wanted):
    if seen != wanted:
        sys.exit(f'{what}: {seen!r} instead of {wanted!r}')


def lines(machine, *names, language, **numbers):
    """These texts must be on the screen, in this order, in rows that nothing else touches."""
    seen = [row for row in (text(machine, r) for r in range(24)) if row and '?' * 4 not in row]
    wanted = [line for line in (said(name, language, **numbers) for name in names) if line]
    check('the screen says', [row for row in seen if row in wanted], wanted)


def main():
    folder, language = Path(sys.argv[1]), EN if 'en' in sys.argv else SK
    kind = next((k for k in ('128', 'Didaktik M') if k in sys.argv), '48')
    m, pars = Player(kind), [room['par'] for room in rooms()]
    m.title()
    m.frames(10)
    title = m.screen()                                          # test_tape.py compares it with the original picture
    m.key('SE'[language])
    lines(m, 'KEYS', *(f'KEY{i}' for i in range(texts.KEYS)), 'ANYKEY', language=language)
    m.key('e')
    check('the map', [text(m, 2 + i)[4:24].rstrip() for i in range(18)], [said(f'NAME{i}', language) for i in range(18)])
    m.key('6')                                                  # the second room is still shut
    lines(m, 'LOCKED', language=language, before=1)
    m.key('e')
    lines(m, 'LOCKED', language=language, before=1)
    m.key('7')
    m.key('e')
    lines(m, 'STORY', *(f'TALE{i}' for i in range(texts.TALE)), 'ANYKEY', language=language)
    m.key('_')
    actions = 0
    for number, par in enumerate(pars, 1):
        check('the room', (m.v('room'), m.v('over'), m.word('beats')), (number - 1, 0, 0))
        check('its name', text(m, 22), f'{number:02} ' + said(f'NAME{number - 1}', language))
        steps = [step[0] for step in json.loads((folder / f'room-{number}.json').read_text())[0]['games'][-1]]
        for i, action in enumerate(steps):
            if 4 <= action < 8:
                m.key('X')
            last = i + 1 == len(steps)                          # the last key stays down: that must not skip the message
            m.key('QPAO'[action % 4] if action < 8 else 'Z_'[action - 8], down=60 if last and number % 2 else 3)
        actions += len(steps)
        check(f'room {number}: how it ended, beats', (m.v('over'), m.word('beats')), (3, par))
        check('and the text', [text(m, 22), text(m, 23)], [said('RESULT2', language, beats=par, par=par), said('RECORD', language)])
        m.key('Z')
        if number < 18:
            check('the medal and the record', text(m, 1 + number)[24:], f'{par:03} {par:03}★')
            check('the next room is marked', (m.v('pick'), m.memory[0x5800 + 32 * (2 + number)]), (number, 0x78))
            m.key('e')
    lines(m, 'ENDING', *(f'LAST{i}' for i in range(texts.LAST)), 'TOTAL', 'ANYKEY', language=language,
          total=sum(pars), totalpar=sum(pars))
    m.key('e')
    check('the title is the same as at first', md5(m.screen()).hexdigest(), md5(title).hexdigest())
    m.key('SE'[1 - language])                                   # the other language now, the medals stay
    m.key('e')
    check('eighteen best medals', [text(m, 2 + i)[24:] for i in range(18)], [f'{par:03} {par:03}★' for par in pars])
    word = text(m, 22).split()[-1]
    check('the password', word, password([3] * 18))
    new = Machine(kind)                                         # switched off and on, loaded once more
    new.start(language)
    new.password([3] * 18)
    check('the cellar after the password', [text(new, 2 + i)[24:] for i in range(18)], [f'{par:03} {par:03}★' for par in pars])
    if kind == '48':
        (BUILD / f"game-{'en' if language else 'sk'}.json").write_text(json.dumps(m.tape))
    print(json.dumps({'machine': kind, 'language': 'en' if language else 'sk', 'rooms_won_at_par': 18, 'actions': actions,
                      'played_s': round(m.sim.registers[25] / m.ms / 1000)}))


if __name__ == '__main__':
    main()
