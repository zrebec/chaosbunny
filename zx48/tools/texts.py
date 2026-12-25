"""Every word of the game, Slovak and English, in the order of their numbers.

{room} and the like are numbers that the game fills in, always with the same count of digits, so nothing on the line
moves; {beats.} with a dot leaves out the zeros at the beginning, for sentences. {w} {y} {c} {g} {r} are bright inks, {W} {G} {C} plain ones, from there to the end of the line or the next one.
Sentences marked WEB must say the same as src/stealth/strings.ts; tests/test_texts.py compares them. The web has no
diacritics, the Spectrum has.
"""
from __future__ import annotations

import re

NUMBERS = {'room': 2, 'beats': 3, 'par': 3, 'carrots': 1, 'sneak': 1, 'before': 2, 'caught': 3, 'line': 2, 'best': 3,
           'linepar': 3, 'total': 5, 'totalpar': 3}
INKS = {'W': 7, 'G': 4, 'C': 5, 'w': 15, 'y': 14, 'c': 13, 'g': 12, 'r': 10}
ROOMS = 18

def parts(text: str) -> list[tuple[str, str]]:
    """('text', 'PAR '), ('ink', 'w'), ('number', 'par') ..."""
    out, rest = [], text
    while rest:
        before, brace, after = rest.partition('{')
        if before:
            out.append(('text', before))
        if not brace:
            break
        name, _, rest = after.partition('}')
        out.append(('ink' if name in INKS else 'number', name))     # 'beats' or 'beats.'
    return out


def width(text: str) -> int:
    return sum(len(v) if kind == 'text' else NUMBERS[v.rstrip('.')] if kind == 'number' else 0 for kind, v in parts(text))


WEB: dict[str, str] = {}                    # name of the text: path in strings.ts
TEXTS: list[tuple[str, str, str]] = []


def add(name: str, sk: str, en: str, web: str = '') -> None:
    TEXTS.append((name, sk, en))
    if web:
        WEB[name] = web


def group(name: str, path: str, *pairs: tuple[str, str]) -> None:
    for i, (sk, en) in enumerate(pairs):
        add(f'{name}{i}', sk, en, path.replace('#', str(i)))


# the two lines under a room
add('STATUS', '{W}IZBA {w}{room} {W}BEAT {w}{beats} {W}PAR {w}{par} {W}MRKVA {w}{carrots}',
    '{W}R{w}{room}  {W}BEAT {w}{beats}  {W}PAR {w}{par}  {W}CARROT {w}{carrots}')
add('UP', '{c}Z:UŠI X:HOĎ U:SPÄŤ C:MAPA H:RADY', '{c}Z:EARS X:THROW U:UNDO C:MAP H:?')
add('DOWN', '{C}UŠI DOLE  EŠTE KROKOV:{w}{sneak}  {C}Z:HORE', '{C}EARS DOWN  STEPS LEFT:{w}{sneak}  {C}Z:UP')
add('AIM', '{y}KAM HODIŤ MRKVU? Q A O P  X:NIE', '{y}THROW IT WHERE? Q A O P  X:NO')
add('CAUGHT', '{w}U:BEAT SPÄŤ  INÁ KLÁVESA:ZNOVA', '{w}U:ONE BEAT BACK  ANY KEY:AGAIN')
add('WON', '{g}KLÁVESA: MAPA PIVNICE', '{g}ANY KEY: THE CELLAR MAP', 'again')
add('RECORD', '{y}NOVÝ REKORD! {g}KLÁVESA: MAPA', '{y}NEW BEST! {g}ANY KEY: THE MAP')
group('RESULT', '', ('{g}PREKĹZOL SI ZA {beats.}, PAR JE {par.}', '{g}SLIPPED OUT IN {beats.}, PAR IS {par.}'),
      ('{g}ZA {beats.} BEATOV, BLÍZKO PARU {par.}', '{g}OUT IN {beats.}, NEAR THE PAR {par.}'),
      ('{y}PREKĹZOL SI ZA {beats.} BEATOV NA PAR', '{y}SLIPPED OUT IN {beats.} - ON PAR!'))
add('UNDONE', '{c}O BEAT SPÄŤ', '{c}ONE BEAT BACK', 'undone')
add('MUSIC0', '{c}HUDBA ZAP', '{c}MUSIC ON', 'musicOn')
add('MUSIC1', '{c}HUDBA VYP', '{c}MUSIC OFF', 'musicOff')
add('BLANK', '', '')

# why it ended, in the order of `why` in game.asm
group('WHY', 'caughtWhy.#',
      ('{r}TESNE PRED LÍŠKOU NIČ NESKRYJE', '{r}NOTHING HIDES YOU NOSE TO NOSE'),
      ('{r}LAMPA SVIETI NA TVOJ TIEŇ', '{r}THE LAMP LIGHTS YOUR SHADOW'),
      ('{r}UŠI DOLE KRYJE LEN TIEŇ ČI DEBNA', '{r}EARS DOWN NEED SHADOW OR A CRATE'),
      ('{r}V TIENI ŤA PREZRADILI UŠI HORE', '{r}IN SHADOW, EARS UP SHOW YOU'),
      ('{r}UŠI HORE TRČALI SPOZA DEBNY', '{r}OVER THE CRATE, EARS UP SHOW'),
      ('{r}ZBADANÝ ZNOVA HNEĎ PO ?', '{r}SEEN AGAIN RIGHT AFTER THE ?'),
      ('{r}STRETOL SI LÍŠKU NA JEDNEJ BUNKE', '{r}YOU AND A FOX MET ON ONE CELL'),
      ('{r}NETOPIER TI PRELETEL CEZ BUNKU', '{r}A BAT FLEW THROUGH YOUR CELL'),
      ('{r}VOŠIEL SI DO NETOPIERA', '{r}YOU WALKED INTO A BAT'))
WHY = ['front', 'litShadow', 'earsDownOpen', 'earsUpShadow', 'earsUpCover', 'seenAgain', 'bumped', 'batFlight', 'batBumped']

# what a room wants, said after the third time
group('WANT', 'wants.#',
      ('{y}TÁTO IZBA CHCE SKLOPENÉ UŠI', '{y}THIS ROOM WANTS YOUR EARS DOWN'),
      ('{y}TÁTO IZBA CHCE HOD MRKVOU', '{y}THIS ROOM WANTS A CARROT THROWN'),
      ('{y}TÁTO IZBA CHCE ZHASNUTÚ LAMPU', '{y}THIS ROOM WANTS THE LAMP OUT'),
      ('{y}TÁTO IZBA CHCE PÁKU', '{y}THIS ROOM WANTS THE LEVER'),
      ('{y}TÁTO IZBA CHCE MOKRÉ NOHY', '{y}THIS ROOM WANTS WET FEET'),
      ('{y}TÁTO IZBA CHCE LEN NAČASOVANIE', '{y}THIS ROOM WANTS ONLY TIMING'),
      ('{y}TÁTO IZBA MÁ VIAC CIEST', '{y}THIS ROOM HAS MORE THAN ONE WAY'))
WANT = ['dark', 'carrot', 'lampOut', 'lever', 'water', 'none', 'choice']

# the rules said once, in the order in which `hint` asks
group('HINT', '',
      ('{y}VŠIMOL SI ŤA - SKRY SA HNEĎ', '{y}SPOTTED - HIDE THIS BEAT'),
      ('{y}DEBNA KRYJE LEN SKLOPENÉ UŠI', '{y}A CRATE HIDES LOWERED EARS ONLY'),
      ('{y}OSVETLENÝ TIEŇ NESKRYJE NIKOHO', '{y}A LIT SHADOW HIDES NOBODY'),
      ('{y}DOSKA VŔZGNE TAK ČI TAK', '{y}A BOARD CREAKS EITHER WAY'),
      ('{y}PÁKU TIEŽ POČUŤ', '{y}THE HANDLE IS HEARD TOO'),
      ('{y}NETOPIER POČUJE, KEĎ SÚ UŠI HORE', '{y}THE BAT HEARS EARS-UP STEPS'),
      ('{y}BRODENIE STOJÍ DVA BEATY ZA KROK', '{y}WADING COSTS TWO BEATS A STEP'),
      ('{y}TIEŇ SKRYJE LEN SKLOPENÉ UŠI', '{y}THE DARK HIDES EARS DOWN ONLY'),
      ('{y}LETÍ 3, ALE POČUŤ JU NA 5', '{y}IT FLIES 3 AND IS HEARD 5'))
HINT = ['spotted', 'crate', 'lamp', 'board', 'lever', 'bat', 'water', 'shadow', 'carrot']
WEB |= {f'HINT{i}': f'{name}Hint' for i, name in enumerate(HINT)}
add('SPOTTED', '{y}? NIE JE CHYTENIE - SKRY SA', '{y}A ? IS NOT A CATCH - HIDE NOW', 'guideSpotted')

# the first two rooms show the next move
add('GSTEP', '{g}CHOĎ NA ZNAČKU: Q A O P', '{g}GO TO THE MARK: Q A O P')
add('GTHROW', '{g}HOĎ MRKVU NA ZNAČKU: X A SMER', '{g}THROW IT AT THE MARK: X, THEN GO')
add('GDOWN', '{g}SKLOP UŠI: Z', '{g}PUT YOUR EARS DOWN: Z')
add('GUP', '{g}ZDVIHNI UŠI: Z', '{g}PUT YOUR EARS UP: Z')
add('GWAIT', '{g}POČKAJ BEAT: SPACE', '{g}WAIT A BEAT: SPACE')
add('GOFF', '{c}BEZ ZNAČKY. U:BEAT SPÄŤ R:ZNOVA', '{c}OFF THE MARKS. U:BACK  R:AGAIN')

# the map
add('CELLAR', '{c}PIVNICA         {W}Q:HORE A:DOLE', '{c}THE CELLAR           {W}Q:UP A:DOWN')
add('HEADS', '{W}                        REK PAR', '{W}                        TOP PAR')
add('NUMBER', '{w}{line}', '{w}{line}')
add('BEST', '{w}{best}', '{w}{best}')
add('PARS', '{W}{linepar}', '{W}{linepar}')
add('TIMES', '{w}CHYTENÝ: {caught.}', '{w}CAUGHT: {caught.}')
add('LOCKED', '{w}ZAMKNUTÁ: PREJDI IZBU {before.}', '{w}LOCKED: ESCAPE ROOM {before.} FIRST')
add('PASS', '{y}HESLO: ', '{y}PASSWORD: ')
add('MAPKEYS', '{c}ENTER:DNU C:SPÄŤ L:HESLO H:RADY', '{c}ENTER:IN C:BACK L:PASSWORD H:?')
add('PASSKEYS', '{c}PÍŠ HESLO.  0:ZMAŽ  SPACE:NECHAJ', '{c}TYPE IT.  0:DELETE  SPACE:LEAVE')
add('WRONG', '{r}TOTO HESLO NEPLATÍ', '{r}THIS PASSWORD IS WRONG')

# whole screens
add('KEYS', '{y}OVLÁDANIE', '{y}THE KEYS', 'controlsTitle')
group('KEY', '',
      ('{w}Q A O P  {C}KROK - POHNÚ SA VŠETCI', '{w}Q A O P  {C}STEP - EVERYONE MOVES'),
      ('{w}7 6 5 8  {C}TO ISTÉ, ŠÍPKY', '{w}7 6 5 8  {C}THE SAME, THE ARROWS'),
      ('{w}Z        {C}UŠI HORE / DOLE', '{w}Z        {C}EARS UP / DOWN'),
      ('{w}X        {C}MIERIŤ A HODIŤ MRKVU', '{w}X        {C}AIM, A DIRECTION THROWS'),
      ('{w}SPACE    {C}POČKAŤ BEAT', '{w}SPACE    {C}WAIT A BEAT'),
      ('{w}U        {C}O BEAT SPÄŤ', '{w}U        {C}ONE BEAT BACK'),
      ('{w}R        {C}IZBA ODZNOVA', '{w}R        {C}START THE ROOM AGAIN'),
      ('{w}C        {C}MAPA PIVNICE', '{w}C        {C}THE CELLAR MAP'),
      ('{w}H        {C}ČO VIE PIVNICA', '{w}H        {C}WHAT THE CELLAR KNOWS'),
      ('{w}M        {C}HUDBA ZAP / VYP', '{w}M        {C}MUSIC ON / OFF'))
KEYS = 10
add('RULES', '{y}ČO VIE PIVNICA', '{y}WHAT THE CELLAR KNOWS', 'rulesTitle')
RULE = [('{w}UŠI HORE: VIDÍŠ KUŽELE', '{w}EARS UP: YOU SEE THE CONES'),
        ('{w}UŠI DOLE: TMA ŤA SKRYJE,', '{w}EARS DOWN: THE DARK HIDES YOU'),
        ('{w}ALE LEN NA DVA KROKY', '{w}BUT ONLY FOR TWO STEPS'),
        ('{w}? JE VAROVANIE. DRUHÉ ZBADANIE', '{w}A ? IS A WARNING. A SECOND'),
        ('{w}HNEĎ PO ŇOM JE KONIEC', '{w}SIGHTING IN A ROW IS THE END'),
        ('{w}DEBNA KRYJE LEN SKLOPENÉ UŠI', '{w}A CRATE HIDES LOWERED EARS ONLY'),
        ('{w}MRKVA LETÍ 3, POČUŤ JU NA 5', '{w}A CARROT FLIES 3, IS HEARD 5'),
        ('{w}SVETLO RUŠÍ TIEŇ', '{w}LIGHT KILLS SHADOW'),
        ('{w}DOSKA VŔZGNE TAK ČI TAK', '{w}A BOARD CREAKS EITHER WAY'),
        ('{w}PÁKU TIEŽ POČUŤ', '{w}THE HANDLE IS HEARD TOO'),
        ('{w}NETOPIER POČUJE UŠI HORE', '{w}A BAT HEARS EARS-UP STEPS'),
        ('{w}VODA STOJÍ DVA BEATY ZA KROK', '{w}WATER COSTS TWO BEATS A STEP')]
RULES = 0
for i, (sk, en) in enumerate(RULE):             # a free line between two sentences, the second lines of long ones follow at once
    if i not in (0, 2, 4):
        add(f'RULE{RULES}', '', '')
        RULES += 1
    add(f'RULE{RULES}', sk, en, f'rules.{i}')
    RULES += 1
add('STORY', '{y}POD KOPCOM', '{y}UNDER THE HILL', 'storyTitle')
group('TALE', 'story.#',
      ('{w}LÍŠKY MAJÚ SPÍŽ HLBOKO POD', '{w}THE FOXES KEEP THEIR LARDER'),
      ('{w}KOPCOM. RANDY ŠIEL DNU PRE', '{w}DEEP UNDER THE HILL. RANDY'),
      ('{w}JEDNU MRKVU A DVERE SA ZA', '{w}WENT IN FOR ONE CARROT AND'),
      ('{w}NÍM ZAVRELI.', '{w}THE DOOR SHUT BEHIND HIM.'),
      ('', ''),
      (f'{{w}}{ROOMS} PIVNÍC K NOČNÉMU VZDUCHU.', f'{{w}}{ROOMS} CELLARS TO THE NIGHT AIR.'),
      ('{w}NIKTO HO NESMIE VIDIEŤ ODÍSŤ.', '{w}NOBODY MUST SEE HIM GO.'))
TALE = 7
add('ENDING', '{y}NOČNÝ VZDUCH', '{y}THE NIGHT AIR', 'endingTitle')
group('LAST', 'ending.#',
      ('{w}RANDY VYLIEZOL DO TRÁVY ZA', '{w}RANDY CAME UP INTO THE GRASS'),
      (f'{{w}}KOPCOM. POD NÍM {ROOMS} TICHÝCH', '{w}BEHIND THE HILL.'),
      ('{w}PIVNÍC - A JEDNA MRKVA, KTORÚ', f'{{w}}{ROOMS} QUIET CELLARS BELOW HIM -'),
      ('{w}NIKDY NENAŠIEL.', '{w}AND THE CARROT HE NEVER FOUND.'))
LAST = 4
add('TOTAL', '{g}CELÁ PIVNICA: {total.}, PAR {totalpar.}', '{g}THE WHOLE CELLAR: {total.}, PAR {totalpar.}')
add('ANYKEY', '{c}STLAČ KLÁVESU', '{c}PRESS ANY KEY', 'startPrompt')
add('LANGUAGE', '{w}S:SLOVENSKY           E:ENGLISH', '{w}S:SLOVENSKY           E:ENGLISH')

NAMES = [('SPÍŽOVÁ CHODBA', 'THE PANTRY CORRIDOR'), ('PRECHOD', 'THE CROSSING'), ('KROK V TME', 'THE DARK STEP'),
         ('TIENISTÁ POLICA', 'THE SHADOW SHELF'), ('TMAVÁ CHODBA', 'THE DARK CORRIDOR'), ('KRIŽOVATKA', 'THE JUNCTION'),
         ('NETOPIERIA KOMORA', "THE BAT'S LARDER"), ('NETOPIERIA SIEŇ', "THE BAT'S HALL"), ('STRÁŽNIK', 'THE SENTRY'),
         ('OSVETLENÝ KÚT', 'THE LIT CORNER'), ('DOSKA', 'THE PLANK'), ('PÁKA', 'THE HANDLE'),
         ('OKĽUKA', 'THE LONG WAY ROUND'), ('BROD', 'THE WADE'), ('ZÁPLAVA', 'THE FLOOD'), ('RÁZCESTIE', 'THE FORK'),
         ('HNIEZDO', 'THE ROOST'), ('OKNO', 'THE WINDOW')]
assert len(NAMES) == ROOMS
group('NAME', 'roomNames.#', *NAMES)

CENTRED = re.compile(r'(KEYS|RULES|STORY|ENDING|ANYKEY|TOTAL|TALE\d|LAST\d)$')
TEXTS = [(name, *(' ' * ((32 - width(t)) // 2 if t and CENTRED.match(name) else 0) + t for t in both)) for name, *both in TEXTS]
INDEX = {name: i for i, (name, _, _) in enumerate(TEXTS)}
assert len(INDEX) == len(TEXTS) < 256

LETTERS = ' ABCDEFGHIJKLMNOPQRSTUVWXYZ.,!-:/?\''
ACCENTS = {'Á': "A'", 'Í': "I'", 'Ý': "Y'", 'É': "E'", 'Ú': "U'", 'Ĺ': "L'", 'Ŕ': "R'", 'Š': 'Sv', 'Č': 'Cv', 'Ť': 'Tv',
           'Ž': 'Zv', 'Ľ': 'Lv', 'Ď': 'Dv', 'Ň': 'Nv', 'Ä': 'A"'}
SIGNS = {                                   # escaped at all, near par, on par; the letter still to be typed
    '✓': ['........', '.......#', '......##', '.#...##.', '.##.##..', '..###...', '...#....', '........'],
    '☆': ['........', '...#....', '...#....', '.##.##..', '..#.#...', '.#...#..', '........', '........'],
    '★': ['...#....', '...#....', '..###...', '#######.', '.#####..', '..###...', '.##.##..', '.#...#..'],
    '_': ['........', '........', '........', '........', '........', '........', '.######.', '........'],
}
CHARS = '0123456789' + LETTERS + ''.join(ACCENTS) + ''.join(SIGNS)
END, INK, NUMBER = 0xFF, 0xD0, 0xE0


def glyphs(rom: dict[str, list[int]]) -> list[int]:
    """The characters of the ROM, the accented ones with the letter moved down, and the signs."""
    marks = {"'": (0x08, 0x10), 'v': (0x28, 0x10), '"': (0x24, 0x00)}
    out = []
    for ch in CHARS:
        if ch in ACCENTS:
            base, mark = ACCENTS[ch]
            out += [*marks[mark], *rom[base][1:7]]
        elif ch in SIGNS:
            out += [sum((c == '#') << (7 - i) for i, c in enumerate(row)) for row in SIGNS[ch]]
        else:
            out += rom[ch]
    return out


def encode(text: str) -> list[int]:
    out = []
    for kind, value in parts(text):
        if kind == 'text':
            out += [CHARS.index(c) for c in value]
        elif kind == 'ink':
            out.append(INK + INKS[value])
        else:
            out.append(NUMBER + [*NUMBERS].index(value.rstrip('.')) + 16 * value.endswith('.'))
    return [*out, END]


for _name, *_both in TEXTS:
    for _text in _both:
        assert width(_text) <= 32, (_name, _text, width(_text))
