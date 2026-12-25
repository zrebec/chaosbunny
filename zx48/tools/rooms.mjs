// What the Spectrum needs from the web game: node tools/rooms.mjs <rules.mjs> <rooms.json>
// The marks of the first GUIDED_ROOMS rooms are a way through, as on the web (RULES.md, R6: the one known exception).
// They go only into build/, which git ignores, and nothing prints them.
import fs from 'node:fs'
import { pathToFileURL } from 'node:url'
const R = await import(pathToFileURL(process.argv[2]))
const DIR = ['up', 'right', 'down', 'left'], WANT = ['dark', 'carrot', 'lampOut', 'lever', 'water', 'none', 'choice']
const number = (a) => a.kind === 'move' ? DIR.indexOf(a.dir) : a.kind === 'throw' ? 4 + DIR.indexOf(a.dir) : a.kind === 'ears' ? 8 : 9
const rooms = R.ROOM_SOURCES.map(({ name, rows, patrols, carrots = 0, par, bats = [], wants = [], choice = false }, i) => ({
  name, rows, patrols, carrots, par, bats,
  wants: (wants.length ? wants : [choice ? 'choice' : 'none']).map((w) => WANT.indexOf(w)),
  marks: i < R.GUIDED_ROOMS ? R.solve(R.parseRoom(R.ROOM_SOURCES[i])).map(number) : [],
}))
fs.writeFileSync(process.argv[3], JSON.stringify(rooms, null, 1) + '\n')
