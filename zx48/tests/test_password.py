#!/usr/bin/env python3
"""Passwords: the Z80 must write the same as the Python in play.py, read its own, and refuse every typing error."""
import json
import random
import sys

from play import SYM, password
from test_rules import Rules

LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


class Passwords(Rules):
    def encode(self, medals: list[int]) -> str:
        for i, medal in enumerate(medals):
            self.m[SYM['medals'] + i] = medal
        self.call('encode')
        return ''.join(LETTERS[self.v('pass', i)] for i in range(9))

    def decode(self, word: str):
        """The medals, or nothing when the game refuses it."""
        for i, letter in enumerate(word):
            self.m[SYM['pass'] + i] = LETTERS.index(letter)
        self.call('decode')
        return None if self.sim.registers[1] & 1 else [self.v('got', i) for i in range(18)]


def main() -> None:
    z, dice, typos, swaps = Passwords(), random.Random(5), 0, 0
    games = [[3] * 18, [1] * 18, [1] + [0] * 17]
    while len(games) < 150:
        done = dice.randint(1, 18)
        games.append([dice.randint(1, 3) for _ in range(done)] + [0] * (18 - done))
    for medals in games:
        word = z.encode(medals)
        if word != password(medals) or z.decode(word) != medals:
            sys.exit(f'{medals}: the Z80 writes {word} and reads {z.decode(word)}, it should be {password(medals)}')
        for i in range(9):
            for letter in LETTERS.replace(word[i], ''):
                typos += 1
                if z.decode(wrong := word[:i] + letter + word[i + 1:]):
                    sys.exit(f'{wrong} is accepted instead of {word}')
        for i in range(8):
            if word[i] != word[i + 1]:
                swaps += 1
                if z.decode(wrong := word[:i] + word[i + 1] + word[i] + word[i + 2:]):
                    sys.exit(f'{wrong} is accepted instead of {word}')
        hole = dice.randrange(17)
        gap = [0 if i == hole else medal for i, medal in enumerate(medals)]
        if gap != sorted(gap, key=lambda medal: not medal) and z.decode(password(gap)):
            sys.exit(f'{password(gap)} is accepted, but nobody gets a medal behind a shut room')
    guesses = 40000
    lucky = sum(z.decode(''.join(dice.choices(LETTERS, k=9))) is not None for _ in range(guesses))
    # a password never takes a better medal or a record away, and knows how many beats only where the medal says par
    z.m[SYM['best']], z.m[SYM['best'] + 1], z.m[SYM['best'] + 2], z.m[SYM['best'] + 3] = 13, 0, 99, 0
    for i in range(18):
        z.m[SYM['medals'] + i], z.m[SYM['got'] + i] = (3, 1, 0)[min(i, 2)], (1, 2, 3, 1, 0)[min(i, 4)]
        if i > 1:
            z.m[SYM['best'] + 2 * i] = z.m[SYM['best'] + 2 * i + 1] = 0
    z.call('merge')
    medals, best = [z.v('medals', i) for i in range(5)], [z.v('best', 2 * i) + 256 * z.v('best', 2 * i + 1) for i in range(5)]
    par = z.m[z.m[SYM['rooms'] + 4] + 256 * z.m[SYM['rooms'] + 5]]
    if medals != [3, 2, 3, 1, 0] or [best[0], *best[2:]] != [13, par, 0xFFFF, 0]:
        sys.exit(f'after a password: medals {medals}, records {best}')
    print(json.dumps({'passwords': len(games), 'typing_errors_refused': typos, 'swaps_refused': swaps,
                      'blind_guesses': guesses, 'lucky': lucky}))


if __name__ == '__main__':
    main()
