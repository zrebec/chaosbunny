import { describe, it, expect } from 'vitest'
import { CONTROLS_PROMPT, CONTROLS_STEP, CONTROLS_TOP, RULES_FOOTER, RULES_STEP, RULES_TOP } from '../../src/stealth/title.js'
import { LOCALES, roomLabel, STR, type Strings } from '../../src/stealth/strings.js'
import { ROOM_SOURCES } from '../../src/stealth/rooms/index.js'
import { pickLanguage } from '../../src/config.js'

/** Every line the game draws, with sample numbers where a line takes one. */
function lines(s: Strings): [string, string][] {
  const out: [string, string][] = []
  for (const [name, value] of Object.entries(s) as [string, unknown][]) {
    if (typeof value === 'string') out.push([name, value])
    else if (Array.isArray(value)) value.forEach((line, i) => out.push([`${name}[${i}]`, String(line)]))
    else if (typeof value === 'function') {
      const f = value as (n: number | boolean) => string | readonly string[]
      for (const [label, arg] of [['', 88], ['(true)', true], ['(false)', false]] as const) {
        const got = f(arg)
        if (typeof got === 'string') out.push([`${name}${label}`, got])
        else got.forEach((line, i) => out.push([`${name}${label}[${i}]`, line]))
      }
    }
  }
  return out
}

describe('the strings', () => {
  // Both tongues, not just the one the tests happen to pick: a line is only as wide as
  // its longest translation, and the untested half is where an overlong line hides.
  const every = Object.entries(LOCALES).flatMap(([code, s]) =>
    lines(s).map(([name, line]) => [`${code}.${name}`, line] as [string, string]))

  it('all fit the 32 columns of the screen, in both tongues', () => {
    for (const [name, line] of every) expect(line.length, `${name}: "${line}"`).toBeLessThanOrEqual(32)
  })

  it('use only glyphs the ROM font has — ASCII, no diacritics', () => {
    for (const [name, line] of every) expect(/^[\x20-\x7e]*$/.test(line), `${name}: "${line}"`).toBe(true)
  })

  it('says nothing twice: each key has its own line, in both tongues', () => {
    // Blank lines in a block of prose are spacing, not text. Both tongues, because which
    // one `STR` is depends on the machine the tests run on.
    for (const [code, s] of Object.entries(LOCALES)) {
      const strings = lines(s).filter(([name, line]) => !name.includes('(') && !name.includes('[') && line !== '')
      const seen = new Map<string, string>()
      for (const [name, line] of strings) {
        const clash = seen.get(line)
        expect(clash, `${code}: ${name} and ${clash} are both "${line}"`).toBeUndefined()
        seen.set(line, name)
      }
    }
  })
})

describe('which tongue the game speaks', () => {
  it('speaks Slovak to Slovaks and to Czechs, whatever the region', () => {
    expect(pickLanguage(['sk-SK'])).toBe('sk')
    expect(pickLanguage(['sk'])).toBe('sk')
    expect(pickLanguage(['cs-CZ'])).toBe('sk')
    expect(pickLanguage(['CS'])).toBe('sk')
  })

  it('speaks English to everyone else', () => {
    expect(pickLanguage(['en-US'])).toBe('en')
    expect(pickLanguage(['de-DE'])).toBe('en')
    expect(pickLanguage(['ja'])).toBe('en')
    expect(pickLanguage([])).toBe('en')
  })

  it('follows the order the player set: the first tongue the game knows decides', () => {
    expect(pickLanguage(['en-GB', 'sk'])).toBe('en')
    expect(pickLanguage(['cs', 'en'])).toBe('sk')
    expect(pickLanguage(['de', 'sk', 'en'])).toBe('sk')
    expect(pickLanguage(['de', 'en', 'sk'])).toBe('en')
  })

  it('reads only the language, not the region or the separator', () => {
    expect(pickLanguage(['sk_SK'])).toBe('sk')
    expect(pickLanguage([' en-US '])).toBe('en')
    // "sko" is not Slovak: the match is on the whole first part, not its start.
    expect(pickLanguage(['sko', 'csb'])).toBe('en')
  })
})

describe('the keys screen', () => {
  it('leaves a margin either side: no line wider than 30 columns', () => {
    for (const [code, str] of Object.entries(LOCALES)) {
      for (const line of str.controls) expect(line.length, `${code}: "${line}"`).toBeLessThanOrEqual(30)
    }
  })

  it('fits every key above its prompt, in both tongues', () => {
    for (const [code, str] of Object.entries(LOCALES)) {
      const bottom = CONTROLS_TOP + (str.controls.length - 1) * CONTROLS_STEP + 8
      expect(bottom, `${code}: ${str.controls.length} lines reach ${bottom}px`).toBeLessThanOrEqual(CONTROLS_PROMPT - 4)
    }
  })

  it('names the sound bench, the rules and the full screen, so a player can find them', () => {
    for (const str of Object.values(LOCALES)) {
      expect(str.controls.some((l) => l.startsWith('S '))).toBe(true)
      expect(str.controls.some((l) => l.startsWith('H '))).toBe(true)
      expect(str.controls.some((l) => l.startsWith('F '))).toBe(true)
    }
  })
})

describe('the screens at either end', () => {
  it('both fit above the prompt, however long the tale is', () => {
    const storyBottom = 56 + (STR.story(12).length - 1) * 14 + 8
    expect(storyBottom, `story: ${STR.story(12).length} lines reach ${storyBottom}px`).toBeLessThan(176)
    // The ending carries three more lines under it: the whole cellar's beats, its par and
    // its score (`title.ts`), 14 px apart.
    const endBottom = 56 + STR.ending(12).length * 14 + 8 + 28 + 8
    expect(endBottom, `ending: ${STR.ending(12).length} lines reach ${endBottom}px`).toBeLessThan(176)
  })
})

describe('the cellar has names', () => {
  it('names every room that ships, in both tongues', () => {
    for (const [code, s] of Object.entries(LOCALES)) {
      expect(s.roomNames.length, `${code} names`).toBe(ROOM_SOURCES.length)
      for (const [i, name] of s.roomNames.entries()) expect(name.length, `${code} ${i}`).toBeGreaterThan(2)
    }
  })

  it('fits a name and its number across the screen', () => {
    for (const [code, s] of Object.entries(LOCALES)) {
      for (let i = 0; i < s.roomNames.length; i++) {
        const label = roomLabel(s, i)
        expect(label.length, `${code}: "${label}"`).toBeLessThanOrEqual(32)
      }
    }
  })

  it('falls back to the number when a room has outgrown the names', () => {
    expect(roomLabel(STR, 99)).toBe(STR.roomToast(100))
  })
})

/**
 * The rules screen is the one place every rule is written down, so it grows whenever the
 * game learns to say something new — and it grew tonight, from eleven lines to twelve.
 * At the old spacing the twelfth sat on top of the "back" footer. Nothing would have
 * failed; it would just have looked broken to the one player who opened it while stuck.
 */
describe('the rules screen fits on the screen', () => {
  it.each(Object.entries(LOCALES))('%s: the last rule clears the footer', (_lang, str) => {
    const bottom = RULES_TOP + (str.rules.length - 1) * RULES_STEP + 8 // 8 rows a glyph
    expect(bottom, `${str.rules.length} rules reach row ${bottom}, the footer is at ${RULES_FOOTER}`)
      .toBeLessThanOrEqual(RULES_FOOTER - 4)
  })

  it('says the same number of rules in both tongues', () => {
    expect(LOCALES.sk.rules.length).toBe(LOCALES.en.rules.length)
  })
})
