// Plays the ORIGINAL TypeScript rules and records the state after every beat.
//   node trace.mjs <rules.mjs> <out.json> room <1-18>        random players in a real room, half of them starting on a winning run
//   node trace.mjs <rules.mjs> <out.json> fuzz <seed> <n>    n random rooms where every mechanic meets every other
//   node trace.mjs <rules.mjs> - every <1-18>                every position the room can get into, and every action in it
// Never prints how a room is solved (chaosbunny RULES.md R6).
import fs from 'node:fs'
import { pathToFileURL } from 'node:url'
const [, , bundle, target, kind, first, many] = process.argv
const R = await import(pathToFileURL(bundle))
const DIR = ['up', 'right', 'down', 'left'], MODE = ['patrol', 'suspicious', 'divert', 'eat', 'return'], WING = ['roost', 'fly', 'circle', 'home']
const OUT = ['ok', 'blocked', 'caught', 'won']
let seed = 20261222 + 7919 * first
const rnd = (n) => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return Math.floor((seed / 2 ** 32) * n) }
const cell = (c) => c ? c.y * 16 + c.x : 0
const action = (a) => a < 4 ? { kind: 'move', dir: DIR[a] } : a < 8 ? { kind: 'throw', dir: DIR[a - 4] } : a === 8 ? { kind: 'ears' } : { kind: 'wait' }
const number = (a) => a.kind === 'move' ? DIR.indexOf(a.dir) : a.kind === 'throw' ? 4 + DIR.indexOf(a.dir) : a.kind === 'ears' ? 8 : 9
const cells = (list) => [...list].sort((a, b) => a - b)
const seen = {}

// The whole world as numbers. Timers and goals count only while somebody uses them.
const state = (room, w) => [cell(w.randy.cell), +w.randy.earsDown, w.randy.carrots, w.randy.sneakLeft, w.beats, cells(w.items.map(cell)),
  w.foxes.map((f) => {
    const busy = [f.mode, f.resume], goes = busy.includes('divert')
    return [cell(f.cell), DIR.indexOf(f.facing), MODE.indexOf(f.mode), MODE.indexOf(f.resume), room.patrols[f.patrol].turns ? f.phase : f.routeIndex,
      goes || busy.includes('eat') ? f.timer : 0, goes ? cell(f.target) : 0]
  }), w.lamps, +w.pulled,
  w.bats.map((b) => [cell(b.cell), WING.indexOf(b.mode), b.mode === 'fly' || b.mode === 'circle' ? cell(b.target) : 0, b.mode === 'circle' ? b.timer : 0])]

// Which rules the game would say now, if it had not said them yet, in the order of `hint` in main.ts. Number 0 is the
// question mark; in the first two rooms it is said every time, so nothing comes after it there.
const hints = (room, w, events) => {
  const r = w.randy, lit = R.litCells(room, w.lamps), dark = R.tileAt(room, r.cell) === 'shadow', did = (type) => events.some((e) => e.type === type)
  const seen = (f, down) => R.spots(room, f.cell, f.facing, r.cell, down, lit) !== null
  return [w.foxes.some((f) => f.mode === 'suspicious'),
    !r.earsDown && !dark && w.foxes.some((f) => seen(f, false) && !seen(f, true)),
    r.earsDown && dark && lit.has(R.cellIndex(room, r.cell)), did('creak'), did('lever'),
    !r.earsDown && w.bats.some((b) => b.mode === 'roost' && R.manhattan(b.cell, r.cell) <= R.BAT_HEARING),
    did('wade'), !r.earsDown && dark, did('throw') && did('heard')].flatMap((yes, i) => yes ? [i] : [])
}

// What raised ears show (view.ts, drawIntel): cells in the cone, the next two steps, and where a turning guard looks next.
const signs = (room, w) => w.randy.earsDown ? null : w.foxes.filter((f) => f.mode !== 'eat').map((f) => {
  const one = R.advanceFox(room, f, w.items).fox, two = R.advanceFox(room, one, w.items).fox
  return [R.visibleCells(room, f.cell, f.facing, false).map((s) => cell(s.cell)), cell(one.cell), cell(two.cell),
    cell(one.cell) === cell(f.cell) && one.facing !== f.facing ? [cell(f.cell), DIR.indexOf(one.facing)] : null]
})

const play = (room, limit, next) => {
  let w = R.startWorld(room), last = rnd(4)
  const steps = []
  for (let i = 0; i < limit; i++) {
    const a = next(i, last, w)
    if (a === undefined) break
    const r = R.beat(room, w, action(a))
    w = r.world
    if (a < 4) last = a
    for (const e of r.events) { const k = e.why ?? e.type; seen[k] = (seen[k] ?? 0) + 1 }
    const end = r.events.find((e) => e.type === 'caught' || e.type === 'bitten')
    steps.push([a, OUT.indexOf(r.outcome), state(room, w), cells(R.litCells(room, w.lamps)), signs(room, w),
      r.events.map((e) => e.type), end ? end.fox ?? -1 : null,
      end ? R.CAUGHT_REASONS.indexOf(R.caughtReason(room, w, r.events)) : r.outcome === 'ok' ? hints(room, w, r.events) : null])               // who caught him: number of the fox, -1 the bat
    if (r.outcome === 'caught' || r.outcome === 'won') break
  }
  return steps
}
const player = (room) => {
  const nerve = rnd(4)                              // some players run, some hide and wait
  return (i, last, w) => {
    if (w.randy.carrots && w.lamps && !rnd(3))
      for (let d = 0; d < 4; d++) if (R.throwAt(room, w.randy.cell, DIR[d], w.lamps)?.kind === 'lamp') return 4 + d
    const k = rnd(20)
    return k < 2 ? 4 + rnd(4) : k < 3 + nerve ? 8 : k < 5 + 2 * nerve ? 9 : rnd(3) ? last : rnd(4)
  }
}

const randomRoom = () => {
  const g = Array.from({ length: 11 }, (_, y) => Array.from({ length: 16 }, (_, x) => x % 15 === 0 || y % 10 === 0 ? '#'
    : rnd(100) < 22 ? '#' : rnd(100) < 7 ? '=' : rnd(100) < 22 ? 's' : rnd(100) < 7 ? '~' : rnd(100) < 7 ? 'w' : '.'))
  const free = () => { for (;;) { const x = 1 + rnd(14), y = 1 + rnd(9); if ('.s'.includes(g[y][x])) return [x, y] } }
  const put = (ch) => { const [x, y] = free(); g[y][x] = ch }
  put('R'); put('D')
  if (!rnd(4)) g[rnd(2) * 10][1 + rnd(14)] = 'D'
  if (rnd(3)) put('c')
  if (rnd(4)) put('L')
  if (rnd(3)) { put('/'); for (let i = rnd(4); i >= 0; i--) put('+') }
  const patrols = Array.from({ length: 1 + rnd(2) }, () => {
    const [x, y] = free(), w = rnd(4), h = rnd(4), look = rnd(4)
    if (look === 0) return { route: [[x, y]], turns: Array.from({ length: 2 + rnd(3) }, () => DIR[rnd(4)]), hold: 1 + rnd(3) }
    if (look === 1) return { route: [[x, y]], facing: DIR[rnd(4)] }
    return { route: w && h ? [[x, y], [x + w, y], [x + w, y + h], [x, y + h]] : w ? [[x, y], [x + w, y]] : [[x, y], [x, y + h + 1]] }
  })
  return { name: 'random', rows: g.map((r) => r.join('')), patrols, carrots: rnd(3), par: 1, bats: rnd(5) ? [free()] : [] }
}

// One line a position: its state and what each of the ten actions makes of it. The clock is set, it is not part of a position.
const every = (room) => {
  const start = R.startWorld(room), known = new Set([R.worldKey(start)]), queue = [start]
  let lines = []
  for (const world of queue) {
    const w = { ...world, beats: 100 }, after = []
    for (let a = 0; a < 10; a++) {
      const r = R.beat(room, w, action(a)), key = R.worldKey(r.world)
      after.push([OUT.indexOf(r.outcome), state(room, r.world)])
      if (r.outcome === 'ok' && !known.has(key)) { known.add(key); queue.push(r.world) }
    }
    if (lines.push(JSON.stringify([state(room, w), after])) > 500) { fs.writeSync(1, lines.join('\n') + '\n'); lines = [] }
  }
  fs.writeSync(1, lines.join('\n') + '\n')
}

const out = []
if (kind === 'every') {
  every(R.parseRoom(R.ROOM_SOURCES[first - 1]))
  process.exit(0)
}
if (kind === 'room') {
  const source = R.ROOM_SOURCES[first - 1], room = R.parseRoom(source), winning = R.solve(room)
  if (!winning) throw new Error(`${source.name}: no solution`)
  const games = Array.from({ length: 400 }, (_, g) => {
    const follow = g % 2 ? rnd(winning.length) : 0, then = player(room)
    return play(room, 80, (i, last, w) => i < follow ? number(winning[i]) : then(i, last, w))
  })
  games.push(play(room, 999, (i) => winning[i] && number(winning[i])))
  out.push({ games, best: source.par })
} else while (out.length < +many) {
  const source = randomRoom()
  let room
  try { room = R.parseRoom(source) } catch { continue }     // a route through a wall, for example
  out.push({ source, games: Array.from({ length: 14 }, () => play(room, 70, player(room))) })
}
fs.writeFileSync(target, JSON.stringify(out))
console.log(JSON.stringify({ rooms: out.length, games: out.reduce((n, r) => n + r.games.length, 0), events: seen }))
