# Chaos Bunny for the ZX Spectrum 48K

The whole game of this repository - eighteen rooms, the complete rulebook of `src/stealth/beat.ts` - written again in Z80
assembler for a real, unexpanded 48K Spectrum. One tape, one load, Slovak and English.

| File in `build/` | What for |
|---|---|
| `chaosbunny48.tzx` | emulators, TZXDuino and the like; has a loader of its own, which draws the stripes in other colours |
| `chaosbunny48.wav` | the same tape as sound: a tape recorder or a phone, into the EAR socket of the real machine |
| `chaosbunny48.tap` | the same game for the loader in the ROM; for cards like the divMMC and for fast loading |
| `chaosbunny48.html` | the game with a small emulator in one file, to try it in a browser; a button changes the chip for the speaker |

On the machine: `LOAD ""` (keys `J`, then SYMBOL SHIFT with `P` twice), ENTER, start the tape. It takes a little
less than three minutes and starts by itself.

## The keys

They are those of the web game: `Q A O P` or `7 6 5 8` step, `Z` ears, `X` and a direction throws, `SPACE` waits, `U` one beat
back, `R` the room again, `C` the map, `H` the keys and the rules, `M` music. On the map `L` takes a password; the
password of your own progress stands above it, because a tape cannot save records.

## What is different from the web

- No points, no replay (`P`, `B`), no mirrored cellar, no gamepad.
- Records last until the machine is switched off. A password keeps the medals, not the number of beats.
- One line for messages: the reason why he was caught comes before a rule said for the first time.
- `U` goes back 128 beats.
- It has music of its own, five tunes: the title, three for the rooms and one for the end. They need an AY chip on the ports of
  the 128K. Without the chip the speaker plays the melody and the bass, but only on the title and the pages of text; in the
  rooms there are just the effects.

## Building

    python3 -m venv zx48/.venv && zx48/.venv/bin/pip install skoolkit pillow numpy
    npm install
    zx48/.venv/bin/python zx48/tools/build.py

Rooms, pars, marks of the first two rooms and tiles come from the web game when the tape is built, so a changed room gets to the
Spectrum by itself. `build/` is ignored by git: it holds the ways through the rooms (`RULES.md`, R6).

| | |
|---|---|
| `game.asm` | the program, sjasmplus syntax |
| `tape.asm` | the loader of the TZX and the WAV; the three colours are at its beginning |
| `art.txt`, `font.json`, `loading.scr` | small pictures, the characters, the loading picture |
| `music.txt` | the notes and the instruments, its first lines say how to read them |
| `tools/music.py` | makes data of them; `music.py listen <folder>` writes a WAV of every tune |
| `tools/texts.py` | every word in both languages |
| `tools/build.py`, `tools/zxasm.py` | data, tape, WAV; the assembler |

Memory: `0x6000` worlds for `U`, `0x8000` program and data, `0xD000` a copy of the title picture, `0xEB00` maps and
variables, `0xFD00` the stack, `0xFE00` the table of the interrupt. While the tape runs, the loader sits at `0xD000`.

## Tests

    zx48/tests/all.sh

Everything runs in an emulated 48K that starts with the original ROM and loads the whole tape at full length, with the delays
of the ULA. The tests press keys and read the screen.

- **Rules** (`test_rules.py`, `test_every.py`): recorded games of the web, random rooms, and every position that a room can get
  into with every action. State, picture, sound, reason, rule and `U` must agree with the TypeScript.
- **The whole machine** (`test_session.py`, `test_game.py`, `test_keys.py`): by keys only, both lines of text read from
  the pixels, no clash of colours, all rooms on par from the tape to the end of the story, also on a 128K and a Didaktik M.
- **Music** (`test_music.py`): every frame of every tune, as the chip is told it, against a second player written in Python.
- **The tape** (`test_rom.py`, `test_stripes.py`, `test_tape.py`): the ROM loads the TZX and the TAP to the last byte, every edge
  draws the right stripe, a damaged tape and `SPACE` end with a message.
- **The rest**: speaker, passwords with typing errors, rubbish in the memory, the WAV after damage by a cable, texts
  against `strings.ts`.
- **A second emulator** (`test_second.py`): [chips](https://github.com/floooh/chips) loads the WAV through EAR and must show the
  same screens. Its headers `z80 beeper ay38910 mem kbd clk chips_common` (from `chips/`) and `zx` (from `systems/`) go to
  `build/chips/`. `test_page.mjs` does the same with the emulator in the HTML file.
- **Sabotage** (`test_sabotage.py`): breaks the game in more than a hundred places; a test has to notice each of them.

Not tested yet: a real Spectrum, a real tape recorder, and how it all looks on a television.
