#!/usr/bin/env python3
"""A whole ZX Spectrum for the tests: the original ROM, the tape loaded with LOAD "", memory contention, interrupts, keys.

    play.py [48 or 128 or tap]     types LOAD "" and plays the whole tape at the speed of a real one, writes build/loaded48.z80
                                   48 and 128 hear the TZX with its own loader, tap is the TAP for the ROM on a 48K

Every test goes on from that snapshot, so what is tested is what the ROM made of the tape, and the only way into the
game is the keyboard. Machine(kind='128') is a 128K with the AY, 'Didaktik M' has 4 MHz and no contention.
"""
import contextlib
import io
import json
import os
import random
import sys
from pathlib import Path

import skoolkit
from skoolkit import CCMIOSimulator, CSimulator, tap2sna
from skoolkit.pagingtracer import SliceableMemory
from skoolkit.snapshot import Snapshot

HERE = Path(__file__).resolve().parents[1]
BUILD = Path(os.environ.get('ZX', HERE)) / 'build'          # test_sabotage.py plays a broken game from another folder
SYM = json.loads((BUILD / 'symbols.json').read_text())
CODE = (BUILD / 'game.bin').read_bytes()
ROM = (Path(skoolkit.__file__).parent / 'resources/48.rom').read_bytes()
# T-states of a frame, length of the interrupt, T-states of a millisecond
KINDS = {'48': (69888, 32, 3500), '128': (70908, 36, 3546.9), 'Didaktik M': (80000, 32, 4000)}
ROWS = {0xFE: 'cZXCV', 0xFD: 'ASDFG', 0xFB: 'QWERT', 0xF7: '12345', 0xEF: '09876', 0xDF: 'POIUY', 0xBF: 'eLKJH', 0x7F: '_sMNB'}
SK, EN = 0, 1


def load(kind='48', folder=None) -> Path:
    """The ROM reads every pulse of the tape, 2.5 minutes of machine time."""
    place = (folder or BUILD) / f'loaded{kind}.z80'
    machine, tape = ('48', 'tap') if kind == 'tap' else (kind, 'tzx')
    options = [f'machine={machine}', 'fast-load=0', 'accelerator=none', 'cmio=1']
    with contextlib.redirect_stdout(io.StringIO()):
        tap2sna.main([*(x for option in options for x in ('-c', option)), '-s', '32768', str(BUILD / f'chaosbunny48.{tape}'), str(place)])
    return place


class Ports:
    def __init__(self, chip):
        self.key, self.since, self.ay, self.log, self.border = '', 0, 0, [], [0]    # keys held, and from when
        self.chip, self.told, self.speaker, self.noise = chip, [0] * 16, [], random.Random(7)

    def read_port(self, registers, port, *_):
        value = 0xFF
        if port == 0xFFFD and self.chip:
            return self.told[self.ay & 15]
        if not port & 1:
            value ^= self.noise.getrandbits(1) << 6             # the EAR socket: nobody knows what it hears
            if registers[25] >= self.since:
                for high, keys in ROWS.items():
                    if not (port >> 8) & (~high & 0xFF):
                        for bit, key in enumerate(keys):
                            if key in self.key:
                                value &= ~(1 << bit)
        return value

    def write_port(self, registers, port, value, offset=0):
        if port == 0xFFFD:
            self.ay = value
        elif port == 0xBFFD:
            self.told[self.ay & 15] = value
            self.log.append((registers[25], self.ay, value))
        elif not port & 1:
            self.border.append(value & 7)
            self.speaker.append((registers[25], value >> 4 & 1))


class Machine:
    def __init__(self, kind='48', snapshot=None):
        self.frame, interrupt, self.ms = KINDS[kind]
        if snapshot is None and 'ZX' not in os.environ:
            snapshot = BUILD / f"loaded{'128' if kind == '128' else '48'}.z80"
            assert snapshot.stat().st_mtime >= (BUILD / 'chaosbunny48.tzx').stat().st_mtime, 'the tape is newer: run play.py'
        if snapshot:
            state = Snapshot.get(str(snapshot))
            ram = state.ram(-1)
            assert state.pc == 0x8000
        else:                                           # a broken game was never on a tape
            state = Snapshot.get(str(HERE / 'build/loaded48.z80'))
            ram = state.ram(-1)
            ram[0x4000:0x4000 + len(CODE)] = CODE
        if len(ram) > 0xC000:
            memory = SliceableMemory(tuple(list(ram[i * 0x4000:(i + 1) * 0x4000]) for i in range(8)), 16)
        else:
            memory = [*ROM, *ram]
        self.ports = Ports(kind == '128')
        simulator = CSimulator if kind == 'Didaktik M' else CCMIOSimulator
        self.sim = simulator(memory, state={'iff': state.iff1, 'im': state.im},
                             config={'frame_duration': self.frame, 'int_active': interrupt})
        self.sim.set_tracer(self.ports)
        self.sim.registers[12], self.sim.registers[24] = state.sp, 0x8000
        self.memory = self.sim.memory
        self.random = random.Random(1)

    def go(self, place, ms):
        """Runs to this address, but not longer than ms. Did it get there?"""
        now = self.sim.registers
        self.sim.trace(now[24], place, 0, now[25] + round(ms * self.ms), True, None, None, None, None, None)
        return now[24] == place

    def until(self, name, ms=3000):
        assert self.go(SYM[name], ms), f'{name} was not reached in {ms} ms'

    def frames(self, n):
        self.go(0x10000, n * self.frame / self.ms)

    def tap(self, key, down=3, up=4):
        """A finger: so many frames down, then up."""
        self.ports.key = key
        self.frames(down)
        self.ports.key = ''
        self.frames(up)

    def title(self):
        self.until('title.key')
        self.frames(6)

    def start(self, language=SK):
        """Title, language, the screen with the keys: to the map."""
        self.title()
        self.tap('SE'[language], up=20)
        self.tap('e', up=20)

    def room(self, number, language=SK):
        """To a room 1-18. Those before it are opened with a password typed on the keyboard, like by a player."""
        self.start(language)
        if number > 1:
            self.password([1] * (number - 1) + [0] * (19 - number))
        self.tap('e', up=20)
        if number == 1:                                         # the story
            self.tap('e', up=20)
        assert (self.v('room'), self.v('over')) == (number - 1, 0)

    def password(self, medals):
        self.tap('L', up=10)
        for letter in password(medals):
            self.tap(letter, up=5)
        self.frames(25)

    def press(self, key, *places, half=None):
        """Holds a key from any moment of a frame until the program has gone through these places and waits in `main`
        again. T-states from the key to the finished picture. `half` is called while a half step is shown."""
        start = self.sim.registers[25] + self.random.randrange(self.frame)
        self.ports.key, self.ports.since = key, start
        for place in places:
            self.until(place)
        for _ in range(2 if half else 0):                       # a step into water has two half steps
            self.until('hud')
            half()
            if not self.v('wading') or self.v('over'):
                break
            self.until('render')
        self.until('main')
        taken = self.sim.registers[25] - start
        self.ports.key, self.ports.since = '', 0
        self.frames(4)
        return taken

    def act(self, action, half=None):
        """Action number of the rules: 0-3 step, 4-7 throw, 8 ears, 9 wait."""
        if 4 <= action < 8:
            self.press('X', 'hud')
        return self.press('QPAO'[action % 4] if action < 8 else 'Z_'[action - 8], 'turn', half=half)

    def v(self, name, offset=0):
        return self.memory[SYM[name] + offset]

    def word(self, name):
        return self.v(name) + 256 * self.v(name, 1)

    def screen(self):
        return bytes(self.memory[0x4000:0x5B00])


def password(medals: list[int]) -> str:
    """The password of these medals, worked out once more, not taken from the program."""
    pairs = [4 * medals[2 * i] + medals[2 * i + 1] for i in range(9)]
    total = 0x1A5
    for pair in pairs:
        total = total * 9 + pair + 1
    return ''.join('ABCDEFGHJKLMNPQRSTUVWXYZ23456789'[(pair | (total >> i & 1) << 4) ^ (11 + 13 * i) % 32] for i, pair in enumerate(pairs))


def glyphs() -> dict[tuple, str]:
    sys.path.insert(0, str(HERE / 'tools'))
    from texts import CHARS
    return {tuple(CODE[SYM['font'] - 0x8000 + 8 * i + n] for n in range(8)): ch for i, ch in reversed([*enumerate(CHARS)])}


GLYPHS = glyphs()


def text(machine, row) -> str:
    """A row of text read from the pixels of the screen. ? is something else, _ is a letter nobody can see."""
    m, out = machine.memory, ''
    base = 0x4000 | (row & 0x18) << 8 | (row & 7) << 5
    for c in range(32):
        cell, attr = tuple(m[base + c + 256 * n] for n in range(8)), m[0x5800 + row * 32 + c]
        ch = GLYPHS.get(cell, '?')
        out += '_' if ch != ' ' and attr & 7 == attr >> 3 & 7 else ch
    return out.rstrip()


def said(name: str, language=SK, **numbers) -> str:
    """What this text looks like on the screen with these numbers in it."""
    from texts import INDEX, NUMBERS, TEXTS, parts
    out = ''
    for kind, value in parts(TEXTS[INDEX[name]][1 + language]):
        if kind == 'text':
            out += value
        elif kind == 'number':                                  # with a dot: no zeros at the beginning
            out += str(numbers[value[:-1]]) if value[-1] == '.' else f'{numbers[value]:0{NUMBERS[value]}}'
    return out.rstrip()


def photo(screen: bytes, place, scale=2, flash=False) -> None:
    from PIL import Image
    palette = [tuple((255 if bright else 215) * (i >> bit & 1) for bit in (1, 2, 0)) for bright in (0, 1) for i in range(8)]
    image = Image.new('RGB', (256, 192))
    px = image.load()
    for y in range(192):
        for col in range(32):
            byte = screen[(y & 0xC0) << 5 | (y & 7) << 8 | (y & 0x38) << 2 | col]
            attr = screen[0x1800 + (y >> 3) * 32 + col]
            bright = attr >> 3 & 8
            for bit in range(8):
                on = (byte >> (7 - bit) & 1) ^ (flash and attr >> 7)
                px[col * 8 + bit, y] = palette[(attr & 7 if on else attr >> 3 & 7) + bright]
    image.resize((256 * scale, 192 * scale), Image.NEAREST).save(place)


if __name__ == '__main__':
    for machine_kind in sys.argv[1:] or ['48']:
        print(load(machine_kind))
