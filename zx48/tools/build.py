#!/usr/bin/env python3
"""Build the tape: data.inc from the rooms and tiles of the web game, then the binary, TAP, TZX and WAV.

    zx48/.venv/bin/python zx48/tools/build.py            needs `npm install` in the repository and skoolkit in the venv
"""
from __future__ import annotations

import base64
import json
import struct
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tools'))
import music  # noqa: E402
import texts  # noqa: E402
from zxasm import Assembler  # noqa: E402

BUNNY = HERE.parent
OUT = HERE / 'build'
ORIGIN, LIMIT = 0x8000, 0xD000                   # from LIMIT on the game keeps its working memory
KIND = {'#': 0, '~': 1, '/': 2, '.': 3, 'R': 3, 'c': 3, 's': 5, '=': 6, 'L': 7, '+': 8, 'w': 9, 'D': 10}
FACING = {'up': 0, 'right': 1, 'down': 2, 'left': 3}
ROOMS = 18

BLACK, BLUE, RED, MAGENTA, GREEN, CYAN, YELLOW, WHITE = range(8)
BRIGHT, FLASH = 64, 128


def rooms() -> list[dict]:
    return json.loads((OUT / 'rooms.json').read_text())


def web() -> None:
    """The rules, rooms and texts of the web game go to build/, where the assembler and the tests find them."""
    OUT.mkdir(exist_ok=True)
    subprocess.run([BUNNY / 'node_modules/.bin/rolldown', HERE / 'tools/rules.ts', '--file', OUT / 'rules.mjs', '--format', 'esm'],
                   check=True, capture_output=True, cwd=BUNNY)
    subprocess.run(['node', HERE / 'tools/rooms.mjs', OUT / 'rules.mjs', OUT / 'rooms.json'], check=True)


def db(data) -> str:
    data = list(data)
    return '\n'.join('        db ' + ','.join(str(b) for b in data[i:i + 16]) for i in range(0, len(data), 16))


def expand(points: list[list[int]]) -> list[tuple[int, int]]:
    cells = [tuple(points[0])]
    if len(points) == 1:
        return cells
    for i, (x, y) in enumerate(points):
        tx, ty = points[(i + 1) % len(points)]
        while (x, y) != (tx, ty):
            x += (tx > x) - (tx < x)
            y += (ty > y) - (ty < y)
            cells.append((x, y))
    return cells[:-1]


def room_record(room: dict) -> list[int]:
    rows = room['rows']
    flat = ''.join(rows)
    assert len(flat) == 176 and set(flat) <= set(KIND), room['name']
    for i, ch in enumerate(flat):
        border = i % 16 in (0, 15) or i < 16 or i >= 160
        assert not border or ch in '#D', f"{room['name']}: open floor on the border"
    spawn, items = flat.index('R'), [i for i, ch in enumerate(flat) if ch == 'c']
    bats = [y * 16 + x for x, y in room['bats']]
    assert len(items) <= 1 and len(bats) <= 1 and flat.count('L') <= 1 and len(room['patrols']) in (1, 2)
    assert room.get('carrots', 0) + len(items) <= 4
    data = [room['par'], room.get('carrots', 0), spawn, *(items or [0]), *(bats or [0])]
    data += [KIND[flat[i]] << 4 | KIND[flat[i + 1]] for i in range(0, 176, 2)]
    data.append(len(room['patrols']))
    for patrol in room['patrols']:
        cells = expand(patrol['route'])
        if 'turns' in patrol:                           # one entry a beat: where it stands, then where it looks
            looks = [FACING[d] for d in patrol['turns'] for _ in range(patrol.get('hold', 2))]
            data += [128 | looks[0], len(looks), *([cells[0][1] * 16 + cells[0][0]] * len(looks)), *looks]
            continue
        if len(cells) == 1:
            facing = FACING[patrol['facing']]
        else:
            step = (cells[1][0] - cells[0][0], cells[1][1] - cells[0][1])
            facing = [(0, -1), (1, 0), (0, 1), (-1, 0)].index(step)
        data += [facing, len(cells), *(y * 16 + x for x, y in cells)]
    return data


def cones() -> list[list[int]]:
    """The sight table of src/stealth/rules.ts, rotated: offset, path length, path offsets."""
    half = [(1, 0, []), (2, 0, [(1, 0)]), (3, 0, [(1, 0), (2, 0)]), (4, 0, [(1, 0), (2, 0), (3, 0)]),
            (2, 1, [(1, 0), (1, 1)]), (3, 1, [(1, 0), (2, 0), (1, 1), (2, 1)]),
            (4, 1, [(1, 0), (2, 0), (2, 1), (3, 1)])]
    table = half + [(f, -s, [(a, -b) for a, b in path]) for f, s, path in half if s]
    out = []
    for fx, fy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        def offset(f: int, s: int) -> int:
            return ((fy * f + fx * s) * 16 + fx * f - fy * s) & 0xFF
        data = []
        for f, s, path in table:
            data += [offset(f, s), len(path), *(offset(a, b) for a, b in path)]
        out.append(data + [0])
    return out


def bits(rows: list[str], on: str) -> list[int]:
    """16 x 16 text to 32 bytes: top left, top right, bottom left, bottom right character."""
    assert len(rows) == 16 and all(len(r) == 16 for r in rows), rows
    return [sum((rows[y + r][x + c] in on) << (7 - c) for c in range(8))
            for y in (0, 8) for x in (0, 8) for r in range(8)]


def half(rows: list[str]) -> list[int]:
    assert len(rows) == 8 and all(len(r) == 16 for r in rows)
    return [sum((r[x + c] == '#') << (7 - c) for c in range(8)) for x in (0, 8) for r in rows]


def art() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in (HERE / 'art.txt').read_text().splitlines():
        if line.startswith('@'):
            out[current := line[1:]] = []
        elif line:
            out[current].append(line)
    return out


def pictures() -> list[tuple[list[int], list[int]]]:
    """(bitmap, four attributes) in the order of the P_ constants."""
    kit = json.loads((BUNNY / 'src/art/zx/room-kit.json').read_text())['tiles']
    own = art()
    mirror = lambda rows: [r[::-1] for r in rows]  # noqa: E731

    def tile(name: str, *attrs: int) -> tuple:
        """A tile of the original kit. In every character the darker of its two colours is the paper."""
        rows, order, data = kit[name], 'KUCRYWGB', []
        for y in (0, 8):
            for x in (0, 8):
                cell = [rows[y + r][x:x + 8] for r in range(8)]
                colours = sorted(set(''.join(cell)), key=order.index)
                assert len(colours) == 2, f'{name} needs {colours}'
                data += [sum((c == colours[1]) << (7 - i) for i, c in enumerate(row)) for row in cell]
        return data, list(attrs) * (4 // len(attrs))

    def plain(name: str, ink: int) -> tuple:
        return bits(own[name], '#'), [ink] * 4

    def halves(name: str, top: int, bottom: int) -> tuple:
        return bits(own[name], '#'), [top, top, bottom, bottom]

    def facing(prefix: str, suffix: str, attrs: list[int]) -> list[tuple]:
        side = own[f'{prefix}-side{suffix}']
        return [(bits(rows, '#'), attrs) for rows in
                (own[f'{prefix}-up{suffix}'], side, own[f'{prefix}-down{suffix}'], mirror(side))]

    leaf_top = [BRIGHT | YELLOW, BRIGHT | GREEN, BRIGHT | YELLOW, BRIGHT | YELLOW]
    floor = plain('floor', CYAN)
    out = [plain('board', YELLOW), tile('lever', WHITE, WHITE, BLUE, BLUE), floor, floor, tile('floor-shadow', BLUE),
           tile('crate', YELLOW), tile('lamp-off', WHITE), tile('grate-shut', WHITE), tile('water', CYAN | BLUE << 3),
           tile('door', BRIGHT | GREEN), tile('wall-top', WHITE), tile('wall-face', RED),
           (bits(own['carrot'], '#'), leaf_top),
           plain('cone', BRIGHT | YELLOW), plain('cone-dark', BRIGHT | YELLOW), plain('next1', BRIGHT | YELLOW),
           plain('next2', BRIGHT | YELLOW), plain('aim', BRIGHT | WHITE),
           tile('lamp-on', BRIGHT | YELLOW, BRIGHT | YELLOW, WHITE, WHITE),
           halves('grate-open', WHITE, CYAN),
           plain('aim', BRIGHT | YELLOW), plain('next1', BRIGHT | CYAN),
           plain('bat-roost', MAGENTA), halves('bat-roost', BRIGHT | MAGENTA, BRIGHT | YELLOW),
           plain('bat-down', BRIGHT | MAGENTA), plain('bat-up', BRIGHT | MAGENTA)]
    red, cyan, caught = BRIGHT | RED, BRIGHT | CYAN, FLASH | BRIGHT | CYAN
    out += facing('fox', '', [red] * 4)
    out.append((bits(own['fox-eat'], '#'), [red, red, BRIGHT | YELLOW, BRIGHT | GREEN]))
    out += facing('fox', '', [BRIGHT | YELLOW] * 4)
    out += facing('randy', '-up', [cyan] * 4) + facing('randy', '-down', [cyan] * 4)
    out += [plain('randy-down-down', caught), halves('hit-fox', red, caught), halves('hit-bat', BRIGHT | MAGENTA, caught)]
    out.append(([0] * 32, [0] * 4))
    slope = own['hill-left']
    out += [plain('aim', FLASH | BRIGHT | GREEN), plain('star-a', WHITE), plain('star-b', BRIGHT | WHITE),
            plain('moon', BRIGHT | YELLOW), plain('grass', GREEN), plain('hill-left', GREEN), (bits(mirror(slope), '#'), [GREEN] * 4)]
    assert len(out) == 47 + 1 + len('abmg/\\') <= 64
    return out


# the two pictures between the texts: a letter is a picture
SCENE = {'#': 10, 'F': 11, 'D': 9, '.': 2, 's': 4, 'l': 18, 'c': 12, 'R': 37, 'x': 26, 'y': 28, ' ': 46,
         'a': 48, 'b': 49, 'm': 50, 'g': 51, '/': 52, '\\': 53, 'r': 35}
STORY = ['################',
         'FFFFFFFDFFFFFFFF',
         '.s..c..R..s.c.s.']
ENDING = ['a  b   a    b  a',
          '  a  b    a m   ',
          'b      r     a b',
          ' a   /ggg\\  b   ',
          'gggggggggggggggg']


ROOM_TUNES = [tune for tune in ('tiptoe', 'waltz', 'deep', 'tiptoe', 'deep', 'waltz') for _ in range(3)]    # the water is in rooms 14 and 15


ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'          # of the passwords: no letter looks like a digit
PLACES = {'room': 'roomno', 'beats': 'beats', 'par': 'par', 'carrots': 'carrots', 'sneak': 'sneak', 'before': 'before',
          'caught': 'linecaught', 'line': 'lineno', 'best': 'linebest', 'linepar': 'linepar', 'total': 'total', 'totalpar': 'partotal'}
WORDS = {'beats', 'best', 'total', 'totalpar'}


def sfx(frames: list[tuple[int, int]]) -> list[int]:
    return [v for period, volume in frames for v in (period & 255, period >> 8, volume)] + [255]


def data_inc() -> str:
    index = {c: i for i, c in enumerate(texts.CHARS)}
    lines = ['; made by tools/build.py - do not edit', f'ROOMS equ {ROOMS}']

    def block(name: str, data) -> None:
        lines.extend([f'{name}:', db(data)])

    def words(name: str, labels: list[str]) -> None:
        lines.extend([f'{name}:', '        dw ' + ','.join(labels)])

    words('cones', [f'cone{i}' for i in range(4)])
    for i, table in enumerate(cones()):
        block(f'cone{i}', table)
    all_rooms = rooms()
    words('rooms', [f'room{i}' for i in range(ROOMS)])
    for i, room in enumerate(all_rooms):
        block(f'room{i}', room_record(room))
    seen: dict[tuple, str] = {}
    table, bitmaps = [], []
    for bitmap, attrs in pictures():
        key = tuple(bitmap)
        if key not in seen:
            seen[key] = f'gfx{len(seen)}'
            bitmaps.append((seen[key], bitmap))
        table.append((seen[key], attrs))
    lines.append('pictures:')
    for label, attrs in table:
        lines += [f'        dw {label}', '        db ' + ','.join(map(str, attrs)) + ',0,0']
    for label, bitmap in bitmaps:
        block(label, bitmap)
    block('font', texts.glyphs(json.loads((HERE / 'font.json').read_text())))

    # which character a key prints, half-row after half-row
    rows = ['^ZXCV', 'ASDFG', 'QWERT', '12345', '09876', 'POIUY', '\nLKJH', ' ^MNB']
    block('letters', [255 if c == '^' else 128 if c == '\n' else index[c] for row in rows for c in row])
    block('alphabet', [index[c] for c in ALPHABET])
    lines += [f'C_{c} equ {index[c]}' for c in 'ACEHLMQS'] + [f'SPACE equ {index[" "]}', f'C_DONE equ {index["✓"]}', f'C_LINE equ {index["_"]}']
    lines += [f'INK equ {texts.INK}', f'NUMBER equ {texts.NUMBER}']
    lines += [f'KEYS equ {texts.KEYS}', f'RULES equ {texts.RULES}', f'TALES equ {texts.TALE}', f'LASTS equ {texts.LAST}']
    lines += [f'T_{name} equ {number}' for name, number in texts.INDEX.items()]
    lines += ['numbers:', *(f'        dw {PLACES[n]}\n        db {digits | 128 * (n in WORDS)}' for n, digits in texts.NUMBERS.items())]
    block('partotal', [v for v in sum(room['par'] for room in all_rooms).to_bytes(2, 'little')])
    known: dict[tuple, str] = {}
    for language in (0, 1):
        table = []
        for _, *both in texts.TEXTS:
            code = tuple(texts.encode(both[language]))
            table.append(known.setdefault(code, f'say{len(known)}'))
        words(f'texts{language}', table)
    for code, label in known.items():
        block(label, code)
    block('wants', [v for room in all_rooms for v in [len(room['wants']), *room['wants'], 0, 0, 0, 0][:5]])
    guided = [room['marks'] for room in all_rooms if room['marks']]
    words('guides', [f'guide{i}' for i in range(len(guided))])
    for i, marks in enumerate(guided):
        block(f'guide{i}', marks)
    block('scene0', [SCENE[c] for row in STORY for c in row])
    block('scene1', [SCENE[c] for row in ENDING for c in row])
    block('arrows', [v for n in ('up', 'right', 'down', 'left') for v in half(art()[f'arrow-{n}'])])
    block('arrowink', [BRIGHT | YELLOW] * 2)
    score = music.Score()
    lines += score.assembler()
    block('roomtune', [list(score.tunes).index(tune) for tune in ROOM_TUNES])
    block('silence', [255])
    block('s_step', sfx([(420, 11), (520, 8), (640, 4)]))
    block('s_ears', sfx([(300, 9), (240, 9), (190, 6)]))
    block('s_throw', sfx([(p, 11) for p in range(150, 420, 30)]))
    block('s_pick', sfx([(214, 11), (170, 11), (143, 11), (107, 12), (107, 8)]))
    block('s_eat', sfx([(700, 11), (900, 2), (700, 11), (900, 2), (700, 11)]))
    block('s_spot', sfx([(90, 14)] * 3 + [(60, 14)] * 6 + [(60, 8)] * 2))
    block('s_caught', sfx([(200 + 40 * i, 15 - i // 2) for i in range(26)]))
    block('s_glass', sfx([(40, 14), (60, 13), (45, 12), (80, 10), (60, 8), (120, 5)]))
    block('s_lever', sfx([(900, 13), (600, 13), (900, 12), (400, 12), (700, 10), (500, 7)]))
    block('s_wings', sfx([(140, 9), (110, 9), (140, 7), (110, 6)]))
    block('s_creak', sfx([(500, 8), (470, 9), (440, 10), (470, 8)]))
    block('s_water', sfx([(300, 9), (380, 8), (460, 7), (560, 6), (680, 4)]))
    block('s_no', sfx([(1100, 9), (1300, 9), (1500, 6)]))
    block('s_move', sfx([(260, 8), (230, 5)]))
    block('s_undo', sfx([(520, 8), (420, 9), (340, 9), (270, 8), (214, 5)]))
    block('s_won', sfx([(n, 13) for n in (214, 170, 143, 107, 85) for _ in range(5)] + [(85, 7)] * 4))
    return '\n'.join(lines) + '\n'


# ---- tape -------------------------------------------------------------------------------------

def tap_block(flag: int, data: bytes) -> bytes:
    body = bytes([flag]) + data
    parity = 0
    for b in body:
        parity ^= b
    return body + bytes([parity])


def header(kind: int, name: str, length: int, a: int, b: int) -> bytes:
    return tap_block(0, struct.pack('<B10sHHH', kind, name.ljust(10).encode(), length, a, b))


def number(value: int) -> bytes:
    return str(value).encode() + b'\x0e\x00\x00' + struct.pack('<H', value) + b'\x00'


def line(n: int, body: bytes) -> bytes:
    body += b'\r'
    return struct.pack('>H', n) + struct.pack('<H', len(body)) + body


def basic() -> bytes:
    clear, load, usr, rand, border, paper, ink, show, at, code, screen = (
        b'\xfd', b'\xef', b'\xc0', b'\xf9', b'\xe7', b'\xda', b'\xd9', b'\xf5', b'\xac', b'\xaf', b'\xaa')
    # The ROM prints "Bytes: hra" one row below the last print position. Black on black in row 21
    # it costs the picture 17 single dots and nothing else.
    return line(10, border + number(0) + b':' + paper + number(0) + b':' + ink + number(7) + b':' + clear + number(32767)) \
        + line(20, load + b'""' + screen) \
        + line(30, ink + number(0) + b':' + show + at + number(20) + b',' + number(0) + b';:' + load + b'""' + code) \
        + line(40, rand + usr + number(ORIGIN))


def black_is_paper(screen: bytes) -> bytes:
    """The same picture with no black ink. The tape brings all pixels first and the colours after them, on a black
    screen with white ink: like this the drawing is seen in black and white while it loads."""
    out = bytearray(screen)
    for cell in range(768):
        colours = out[6144 + cell]
        ink, paper = colours & 7, colours >> 3 & 7
        if ink == 0:
            for y in range(8):
                at = (cell & 0x300) << 3 | y << 8 | cell & 255
                out[at] = out[at] ^ 255 if paper else 0
            out[6144 + cell] = colours & 0xC0 | (paper or 7)
    return bytes(out)


def tape_blocks(screen: bytes, code: bytes) -> list[bytes]:
    """The tape that the ROM loads: every shortcut of an emulator or a card works with it, so the TAP is made of it."""
    program = basic()
    return [header(0, 'ChaosBunny', len(program), 10, len(program)), tap_block(255, program),
            header(3, 'obraz', len(screen), 16384, 32768), tap_block(255, screen),
            header(3, 'hra', len(code), ORIGIN, 32768), tap_block(255, code)]


def striped_blocks(screen: bytes, code: bytes, place: Path = HERE) -> list[bytes]:
    """The tape with stripes in colours of its own. The ROM loads only the BASIC program, and the loader out of tape.asm
    that lies in its first line does the rest. It knows what is coming, so the picture and the game need no headers."""
    (place / 'build/tape.inc').write_text(f'LENGTH  equ {len(code)}\n')
    loader = Assembler(place / 'tape.asm')
    _, binary = loader.run()
    assert loader.symbols['HOME'] >= LIMIT, 'the game would be loaded over the loader'
    (place / 'build/tape-symbols.json').write_text(json.dumps(loader.symbols, indent=0))
    border, paper, ink, clear, rand, usr, peek, rem = b'\xe7', b'\xda', b'\xd9', b'\xfd', b'\xf9', b'\xc0', b'\xbe', b'\xea'
    program = line(1, rem + binary) \
        + line(10, border + number(0) + b':' + paper + number(0) + b':' + ink + number(7) + b':' + clear + number(32767)) \
        + line(20, rand + usr + b'(' + peek + number(23635) + b'+' + number(256) + b'*' + peek + number(23636) + b'+' + number(5) + b')')
    return [header(0, 'ChaosBunny', len(program), 10, len(program)), tap_block(255, program),
            tap_block(255, screen), tap_block(255, code)]


def tzx(blocks: list[bytes]) -> bytes:
    out = b'ZXTape!\x1a\x01\x14'
    for block in blocks:
        out += b'\x10' + struct.pack('<HH', 1000, len(block)) + block
    return out


def pulses(blocks: list[bytes]) -> list[int]:
    """Pulse lengths in T-states at 3.5 MHz, as the ROM writes them. Pauses are one long pulse."""
    out: list[int] = []
    for block in blocks:
        out += [2168] * (8063 if block[0] < 128 else 3223) + [667, 735]
        for byte in block:
            for bit in range(7, -1, -1):
                out += [1710 if byte >> bit & 1 else 855] * 2
        out += [945, 3_500_000]
    return out


def wav(path: Path, blocks: list[bytes], rate: int = 44100) -> float:
    samples, level, time, done = bytearray(), 1, 0.0, 0
    lead = rate // 2
    samples += b'\x80' * lead
    for pulse in pulses(blocks):
        time += pulse * rate / 3_500_000
        n = round(time) - done
        done += n
        samples += (b'\x80' if pulse > 100_000 else bytes([128 + 100 * level])) * n
        level = -level
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(1)
        f.setframerate(rate)
        f.writeframes(bytes(samples))
    return len(samples) / rate


def main() -> None:
    web()
    (OUT / 'data.inc').write_text(data_inc())
    assembler = Assembler(HERE / 'game.asm')
    origin, code = assembler.run()
    assert origin == ORIGIN and origin + len(code) <= LIMIT, hex(origin + len(code))
    (OUT / 'game.bin').write_bytes(code)
    (OUT / 'symbols.json').write_text(json.dumps(assembler.symbols, indent=0))
    screen = (HERE / 'loading.scr').read_bytes()
    assert screen == (BUNNY / 'src/art/zx/chaosbunny-stealth-loading.scr').read_bytes()
    blocks = tape_blocks(black_is_paper(screen), code)
    (OUT / 'chaosbunny48.tap').write_bytes(b''.join(struct.pack('<H', len(b)) + b for b in blocks))
    striped = striped_blocks(black_is_paper(screen), code)
    (OUT / 'chaosbunny48.tzx').write_bytes(tzx(striped))
    seconds = wav(OUT / 'chaosbunny48.wav', striped)
    page = (HERE / 'page/index.html').read_text()
    text = lambda data: base64.b64encode(data).decode()                                                     # noqa: E731
    for mark, part in {'/*z80.js*/': (HERE / 'page/z80.js').read_text(), '/*spectrum.js*/': (HERE / 'page/spectrum.js').read_text(),
                       '/*data*/': json.dumps({'game': text(code), 'screen': text(black_is_paper(screen))})}.items():
        page = page.replace(mark, part)
    (OUT / 'chaosbunny48.html').write_text(page)
    print(f'game {len(code)} B, free to {LIMIT:#x} {LIMIT - origin - len(code)} B, tape {seconds:.0f} s')


if __name__ == '__main__':
    main()
