#!/usr/bin/env python3
"""A real Spectrum wakes up with rubbish in its memory, and the game may use only what is its own.

The same keys with four different contents of the RAM must give the same screens, the program must not change where it is
not meant to, and nothing may be written into the last bytes of the stack."""
import json
import random
import sys
from hashlib import md5

from play import CODE, SYM, Machine

START, STACK = 0x8000, 0xFD00
KEYS = 'S e H e e e _ Z X Q A O P U U C 6 e L ABC _ 7 e R Z _ _ A X P U M M'.split()


def main() -> None:
    results, depth = [], 0
    for seed in range(4):
        m, dice = Machine(), random.Random(seed)
        if seed:                                                # the tape has filled the screen and the program, the rest is left
            for place in (*range(0x5B00, START), *range(START + len(CODE), 0x10000)):
                if not m.sim.registers[12] - 64 <= place < m.sim.registers[12] + 64:
                    m.memory[place] = dice.randrange(256)
        m.title()
        for place in range(SYM['FREE'], m.sim.registers[12] - 32):
            m.memory[place] = 0xA5
        shots = []
        for keys in KEYS:
            for key in keys:
                m.tap(key, up=25)
            shots.append(md5(m.screen()).hexdigest())
        results.append(shots)
        used = next(p for p in range(SYM['FREE'], STACK) if m.memory[p] != 0xA5)
        depth = max(depth, STACK - used)
        changed = [place for place, byte in enumerate(CODE, START) if m.memory[place] != byte]
        names = sorted({max((at, name) for name, at in SYM.items() if at <= place)[1] for place in changed})
    if results.count(results[0]) != 4:
        where = [i for i in range(len(KEYS)) if len({shots[i] for shots in results}) > 1]
        sys.exit(f'the game depends on what was in the memory before: after {[KEYS[i] for i in where]}, places {where} of {len(KEYS)}')
    free = STACK - (SYM['FREE'])
    print(json.dumps({'keys': sum(map(len, KEYS)), 'machines': 4, 'stack_used': depth, 'stack_free': free - depth, 'changes_itself_at': names}))
    sys.exit(free - depth < 256)


if __name__ == '__main__':
    main()
