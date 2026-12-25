#!/usr/bin/env python3
"""The Spectrum must say the same as the web: src/stealth/strings.ts, which has no diacritics, against tools/texts.py."""
import json
import subprocess
import sys
import unicodedata

from play import BUILD, EN, HERE, SK

sys.path.insert(0, str(HERE / 'tools'))
from texts import CHARS, INDEX, TEXTS, WANT, WEB, WHY, parts  # noqa: E402

SCRIPT = "import(process.argv[1]).then(({ LOCALES }) => console.log(JSON.stringify(LOCALES, (k, v) => k === 'story' || k === 'ending' ? v(18) : v)))"


def bare(text: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', text) if not unicodedata.combining(c))


def main() -> None:
    web = json.loads(subprocess.run(['node', '-e', SCRIPT, (BUILD / 'rules.mjs').as_uri()], check=True, capture_output=True, text=True).stdout)
    wrong, same = [], 0
    for name, path in WEB.items():
        for language, locale in (SK, 'sk'), (EN, 'en'):
            key = {'caughtWhy': WHY, 'wants': WANT}.get(path.split('.')[0])
            here = bare(''.join(v for kind, v in parts(TEXTS[INDEX[name]][1 + language]) if kind == 'text')).strip()
            there = web[locale]
            for step in path.split('.'):
                there = there[int(step)] if isinstance(there, list) else there.get(key[int(step)] if key and step.isdigit() else step, f'no {step}')
            if here != there.strip():
                wrong.append(f'{name} {locale}: {here!r}, on the web {there!r}')
            same += 1
    used = {c for _, *both in TEXTS for text in both for kind, value in parts(text) if kind == 'text' for c in value}
    print(json.dumps({'texts': len(TEXTS), 'compared_with_the_web': same, 'letters_missing': sorted(used - set(CHARS))}))
    sys.exit('\n'.join(wrong) or bool(used - set(CHARS)))


if __name__ == '__main__':
    main()
