/**
 * Beeper sound for the beat events — one short ZX blip per thing that happened.
 * The two that carry the game are `?` (two soft high ticks) and `!` (a sharp
 * falling pair): a player must be able to hear being noticed without looking.
 *
 * Three rules hold this together, and all three came out of the same complaint —
 * that a `?` could not be heard:
 *
 * 1. **A beat says at most {@link SOUNDS_PER_BEAT} things**, highest priority first
 *    ({@link orderEvents}). A step that picks up a carrot, creaks a board, is heard
 *    and gets noticed used to fire five blips at once; the one that mattered was
 *    buried under the four that did not. The hints already obey this rule — only one
 *    sentence fits in a beat — and the sound had no such rule at all.
 * 2. **A noise comes from where it happened** ({@link panFor}), panned relative to
 *    Randy: the plank that creaked to his left is heard on the left. The room is one
 *    screen, so this adds no information the player cannot already see — it only
 *    makes what he can see easier to find.
 * 3. **A warning ducks the hum** (`music.ts`), because the real question was never
 *    whether the blips are pretty but whether one cuts through the cellar.
 *
 * **Tuned by the owner's ear at the bench on 2026-12-11** (`S` on the loaded picture),
 * in two listens. Kept from the first guess: the step, the throw, the carrot landing,
 * the pickup, the `?`, the bat. Changed after the first listen and approved on the
 * second: the ears (an octave down and quieter — a ninja slipping out of sight, not an
 * announcement), the lamp (the glass alone), the creak (an octave down, more dread),
 * the lever (a flick, not a machine), being caught (a real "you got caught" phrase,
 * not a beep), the way out (a short fanfare) and the wade (only its start).
 */
import { beep, getAudioContext, resumeAudio, stopBeep } from 'zx-kit'
import type { BeatEvent, World } from './beat.js'
import type { Cell } from './grid.js'
import { CHAOSBUNNY_STEALTH_LOADING_SCR } from '../art/zx/chaosbunny-stealth-loading.js'
import { ATTRS_MS, PILOT_MS, PIXELS_MS } from './loader.js'
import { DUCK_MS, duckMusic } from './music.js'

/**
 * How many cells to the side a noise has to be to sit fully in one ear. Four, because
 * that is the width of a cone and the reach of a bat — beyond it the difference stops
 * being a direction and becomes "over there".
 */
export const PAN_SPREAD = 4

/** How many sounds a single beat may make. See the module header. */
export const SOUNDS_PER_BEAT = 3

/**
 * Which event wins when a beat holds several. The order is what a player needs to
 * hear, not what happened first: the room ending, then a warning, then the noises
 * Randy made himself, then the world answering, and a plain step last of all — it is
 * the most frequent sound in the game and the one that muddies every other.
 */
export const EVENT_PRIORITY: Readonly<Record<BeatEvent['type'], number>> = {
  caught: 100,
  bitten: 100,
  won: 95,
  suspicious: 90,
  lampOut: 80,
  lever: 75,
  creak: 70,
  batHeard: 65,
  heard: 60,
  wade: 55,
  pickup: 50,
  eat: 45,
  calm: 40,
  throw: 30,
  ears: 20,
  step: 10,
  wait: 0,
}

/** A tune for the beeper: each note is a pitch in Hz and a length in ms. */
type Tune = ReadonlyArray<readonly [freq: number, ms: number]>

/** The silence between two notes of a tune — enough for the ear to count them. */
const TUNE_GAP_MS = 10

/**
 * Being caught: the alarm stab the `!` always had, then a falling A-minor phrase that
 * lands low and stays there. The room is over and the player should hear it in the
 * stomach, not just notice a blip. It ends well inside the dimmed pause before the
 * room starts again (`CAUGHT_MS` in `main.ts`, 1.6 s).
 */
export const CAUGHT_TUNE: Tune = [
  [1800, 50], [900, 80],
  [659, 90], [523, 90], [440, 90], [330, 90], [220, 300],
]

/** The way out: three quick steps up, a top note, a breath, and the top note held. */
export const WON_TUNE: Tune = [
  [523, 60], [659, 60], [784, 60], [1047, 120], [784, 60], [1047, 240],
]

/** How long a tune takes from its first note to the end of its last. Pure. */
export function tuneMs(tune: Tune): number {
  return tune.reduce((sum, [, ms]) => sum + ms, 0) + Math.max(0, tune.length - 1) * TUNE_GAP_MS
}

/**
 * How long each event pulls the hum down out of the way (`music.ts`). A warning is a
 * blip and needs a blip's worth; the two tunes need the hum gone for all of them.
 */
const DUCK_FOR: Partial<Record<BeatEvent['type'], number>> = {
  suspicious: DUCK_MS,
  caught: tuneMs(CAUGHT_TUNE),
  bitten: tuneMs(CAUGHT_TUNE),
  won: tuneMs(WON_TUNE),
}

/** How long a beat's events keep the hum down — 0 when none of them is a warning. Pure. */
export function duckMsFor(events: readonly BeatEvent[]): number {
  return Math.max(0, ...events.map((e) => DUCK_FOR[e.type] ?? 0))
}

/** `wait` is a beat with nothing to say; it must not spend one of the three slots. */
const SILENT: ReadonlySet<BeatEvent['type']> = new Set(['wait'])

/**
 * A noise's place in the stereo field, −1 left to +1 right, measured from Randy —
 * "where is it from here", not "where is it on the screen". Straight ahead or
 * straight behind is centre, which is the honest answer: the ear cannot tell those
 * apart either, and neither can Randy.
 *
 * Pure, so the arithmetic can be checked without an audio context.
 */
export function panFor(randy: Cell, at: Cell): number {
  const dx = (at.x - randy.x) / PAN_SPREAD
  return Math.max(-1, Math.min(1, dx))
}

/**
 * The events a beat actually plays: the loudest {@link SOUNDS_PER_BEAT}, in the order
 * they should be heard. Pure — the tests hold the priority without making a sound.
 */
export function orderEvents(events: readonly BeatEvent[]): BeatEvent[] {
  return events
    .filter((e) => !SILENT.has(e.type))
    .map((e, i) => ({ e, i })) // a stable sort by hand: equal priorities keep beat order
    .sort((a, b) => EVENT_PRIORITY[b.e.type] - EVENT_PRIORITY[a.e.type] || a.i - b.i)
    .slice(0, SOUNDS_PER_BEAT)
    .map(({ e }) => e)
}

/** Where an event happened, or `null` when it has no place in the room (a step, a win). */
export function eventCell(e: BeatEvent, world: World | null): Cell | null {
  switch (e.type) {
    case 'throw': return e.to
    case 'pickup':
    case 'creak':
    case 'wade':
    case 'lever':
    case 'lampOut':
      return e.at
    case 'eat': return e.at
    case 'heard':
    case 'suspicious':
    case 'calm':
    case 'caught':
      return world?.foxes[e.fox]?.cell ?? null
    case 'batHeard':
    case 'bitten':
      return world?.bats[e.bat]?.cell ?? null
    default:
      return null
  }
}

function blip(freq: number, ms: number, delayMs = 0, volume = 0.5, pan = 0): void {
  const ctx = getAudioContext()
  if (!ctx) return
  resumeAudio()
  beep(freq, ms, ctx.currentTime + delayMs / 1000, pan, volume)
}

/** Plays a {@link Tune}, note after note, {@link TUNE_GAP_MS} apart. */
function playTune(tune: Tune, volume: number, pan = 0): void {
  let at = 0
  for (const [freq, ms] of tune) {
    blip(freq, ms, at, volume, pan)
    at += ms + TUNE_GAP_MS
  }
}

/**
 * Plays a beat's sounds. `world` is the world *after* the beat — it is what turns a
 * `fox: 2` into a cell, and so into a direction; without one (the bench) everything
 * is centred.
 */
export function playEvents(events: readonly BeatEvent[], world: World | null = null): void {
  const duck = duckMsFor(events)
  if (duck > 0) duckMusic(duck)
  for (const e of orderEvents(events)) {
    const at = eventCell(e, world)
    const pan = at && world ? panFor(world.randy.cell, at) : 0
    switch (e.type) {
      case 'step':
        blip(95, 12, 0, 0.15, pan)
        break
      case 'ears':
        // A ninja slipping out of sight, not an announcement: an octave below where
        // it started, half as loud, and fading as it goes. Down falls, up rises.
        if (e.down) { blip(330, 20, 0, 0.15, pan); blip(262, 20, 20, 0.12, pan); blip(220, 30, 40, 0.09, pan) }
        else { blip(220, 20, 0, 0.09, pan); blip(262, 20, 20, 0.12, pan); blip(330, 30, 40, 0.15, pan) }
        break
      case 'throw':
        // The arc, panned to where it is going: the ear follows the carrot.
        blip(1200, 20, 0, 0.3, pan); blip(900, 20, 30, 0.3, pan); blip(600, 30, 60, 0.3, pan)
        break
      case 'heard':
        blip(260, 35, 110, 0.4, pan) // the carrot landing, just after the throw
        break
      case 'lampOut':
        // Glass and nothing after it: three quick high shards, timed to land after the
        // throw's own arc. (A low thud followed them until 2026-12-11; the ear wanted
        // the glass alone.)
        blip(2600, 14, 95, 0.5, pan); blip(1900, 14, 113, 0.45, pan); blip(2300, 12, 131, 0.4, pan)
        break
      case 'wade':
        // A foot going in: low, wet, short, and not a warning. Only the start of what
        // it used to be — the tail of the water closing over it made it drag.
        // Heard by the player only — no fox in the cellar hears water (RULES.md §R2).
        blip(240, 40, 0, 0.3, pan); blip(180, 40, 40, 0.25, pan)
        break
      case 'creak':
        // Old wood bending in a house where someone is listening: an octave lower than
        // it began, a semitone sag and then a drop that does not resolve — dread, not
        // a door. Loud enough to worry; over before the next beat (220 ms).
        blip(95, 60, 0, 0.45, pan); blip(90, 50, 55, 0.45, pan); blip(67, 90, 100, 0.4, pan)
        break
      case 'lever':
        // A flick of the handle, not a machine: a click, then a two-step clunk — up when
        // it opens, down when it shuts. The grind that followed it was too long.
        blip(1800, 5, 0, 0.25, pan)
        if (e.open) { blip(140, 30, 5, 0.5, pan); blip(220, 35, 40, 0.45, pan) }
        else { blip(220, 30, 5, 0.5, pan); blip(140, 35, 40, 0.45, pan) }
        break
      case 'pickup':
        blip(880, 40, 0, 0.4, pan); blip(1320, 60, 45, 0.4, pan)
        break
      case 'eat':
        blip(200, 30, 0, 0.3, pan); blip(170, 30, 70, 0.3, pan)
        break
      case 'suspicious':
        // The warning, and the one sound the whole game is judged on. Two identical
        // ticks read as a clock, not as an alarm \u2014 so it is a rising minor third
        // struck twice, loud, and it arrives over a ducked hum. Panned to the fox
        // that did the noticing: on a beat with two of them, the ear says which.
        blip(1170, 30, 0, 0.5, pan); blip(1400, 45, 34, 0.5, pan)
        blip(1170, 30, 150, 0.4, pan); blip(1400, 55, 184, 0.4, pan)
        break
      case 'calm':
        blip(700, 40, 0, 0.2, pan)
        break
      case 'caught':
      case 'bitten':
        playTune(CAUGHT_TUNE, 0.55, pan)
        break
      case 'batHeard':
        // A squeak, from the bat rather than from the middle of the screen.
        blip(3200, 12, 0, 0.25, pan); blip(3600, 12, 40, 0.25, pan); blip(3200, 12, 80, 0.25, pan)
        break
      case 'won':
        playTune(WON_TUNE, 0.5)
        break
      case 'wait':
        break
    }
  }
}

/**
 * The sounds, one key each, for the screen that plays them back to back (`title.ts`,
 * mode `sound`). Tuning a beeper means hearing two of them next to each other, which
 * is hard to do while playing — so this is the tuning bench: every number that makes
 * a sound is in `playEvents` above, and this list is how you audition a change.
 */
export const SOUND_BENCH: ReadonlyArray<{ readonly key: string; readonly play: () => void }> = [
  { key: '1', play: () => playEvents([{ type: 'step' }]) },
  { key: '2', play: () => playEvents([{ type: 'ears', down: true }]) },
  { key: '3', play: () => playEvents([{ type: 'throw', from: { x: 0, y: 0 }, to: { x: 0, y: 0 } }]) },
  { key: '4', play: () => playEvents([{ type: 'heard', fox: 0 }]) },
  { key: '5', play: () => playEvents([{ type: 'lampOut', lamp: 0, at: { x: 0, y: 0 } }]) },
  { key: '6', play: () => playEvents([{ type: 'creak', at: { x: 0, y: 0 } }]) },
  { key: '7', play: () => playEvents([{ type: 'lever', at: { x: 0, y: 0 }, open: true }]) },
  { key: '8', play: () => playEvents([{ type: 'pickup', at: { x: 0, y: 0 } }]) },
  { key: '9', play: () => playEvents([{ type: 'suspicious', fox: 0 }]) },
  { key: '0', play: () => playEvents([{ type: 'caught', fox: 0, why: 'seen' }]) },
  { key: 'A', play: () => playEvents([{ type: 'batHeard', bat: 0 }]) },
  { key: 'B', play: () => playEvents([{ type: 'won' }]) },
  { key: 'C', play: () => playEvents([{ type: 'wade', at: { x: 0, y: 0 } }]) },
]

/** A step into a wall, or a throw with nowhere to go: a dull knock, and no beat. */
export function playBlocked(): void {
  blip(110, 40, 0, 0.3)
}

/** A beat taken back: the step blip played backwards — quiet, and rising. */
export function playUndo(): void {
  blip(300, 18, 0, 0.25)
  blip(450, 18, 22, 0.25)
  blip(620, 22, 44, 0.2)
}

/** Milliseconds between two data pulses of the tape. */
const TAPE_PULSE_MS = 9

/**
 * How long the ROM's two bits take on tape: a 0 is two pulses of 855 T-states and a 1
 * two of 1710, at 3.5 MHz. The frequency you hear is one over that.
 */
export const ZERO_BIT_MS = (2 * 855) / 3500
export const ONE_BIT_MS = (2 * 1710) / 3500

/** How many bits one pulse of our tape sound averages over (~9 ms of real tape). */
const BITS_PER_PULSE = 12

const SCREEN_BITS = CHAOSBUNNY_STEALTH_LOADING_SCR.length * 8
const DATA_MS = PIXELS_MS + ATTRS_MS

/**
 * The tone of the tape `ms` into the data — read from **the picture's own bytes**, not
 * from a random seed.
 *
 * This is why the colouring at the end sounds different from the picture before it, and
 * the owner remembered that it did: attribute bytes repeat themselves (a room of one
 * ink over one paper is the same byte again and again), so their pulses settle into a
 * steady high tone, while bitmap data jumps between the two bit lengths and warbles.
 * Measured on this screen: the bitmap averages ~1450 Hz and wanders, the attributes
 * ~1700 Hz and hold still.
 *
 * Pure, so the difference can be tested rather than trusted.
 */
export function tapeToneAt(ms: number): number {
  const at = Math.min(0.999999, Math.max(0, ms / DATA_MS))
  const first = Math.floor(at * SCREEN_BITS)
  let total = 0
  let bits = 0
  for (let i = first; i < Math.min(SCREEN_BITS, first + BITS_PER_PULSE); i++) {
    const byte = CHAOSBUNNY_STEALTH_LOADING_SCR[i >> 3]!
    total += (byte >> (7 - (i & 7))) & 1 ? ONE_BIT_MS : ZERO_BIT_MS
    bits++
  }
  return bits === 0 ? 1000 / ONE_BIT_MS : Math.round(1000 / (total / bits))
}
/** How far ahead of the audio clock {@link tickTape} schedules pulses. */
const TAPE_LOOKAHEAD_S = 0.3

/** The tape in progress: when it started and the next pulse to schedule. */
let tape: { t0: number; next: number } | null = null

/**
 * A tape loading: the 808 Hz pilot tone, then data — a stream of short pulses at
 * the two bit frequencies, drawn from a fixed seed so every load sounds the same.
 * Quiet on purpose: it is atmosphere, and a key cuts it short ({@link stopTape}).
 *
 * A real load is forty-odd seconds of data, thousands of pulses: they are scheduled
 * a moment ahead by {@link tickTape} each frame rather than all at once. What each
 * pulse sounds like comes from the picture itself ({@link tapeToneAt}).
 */
export function playTape(): void {
  const ctx = getAudioContext()
  if (!ctx) return
  resumeAudio()
  const t0 = ctx.currentTime
  beep(808, PILOT_MS - 20, t0, 0, 0.1)
  tape = { t0, next: 0 }
}

/** Schedules the next stretch of data pulses; call it every frame while the tape runs. */
export function tickTape(): void {
  const ctx = getAudioContext()
  if (!ctx || !tape) return
  const until = ctx.currentTime + TAPE_LOOKAHEAD_S
  while (tape.next < PIXELS_MS + ATTRS_MS) {
    const at = tape.t0 + (PILOT_MS + tape.next) / 1000
    if (at > until) return
    beep(tapeToneAt(tape.next), 6, at, 0, 0.06)
    tape.next += TAPE_PULSE_MS
  }
  tape = null
}

export function stopTape(): void {
  tape = null
  stopBeep()
}
