// The third emulator, the one inside build/chaosbunny48.html: the whole game must look the same there as well.
//   node test_page.mjs <game-sk.json from test_game.py>
// And its sound chip must be told the same music as build/title.json from test_music.py says.
import { createHash } from 'node:crypto'
import fs from 'node:fs'
import vm from 'node:vm'
const html = fs.readFileSync(new URL('../build/chaosbunny48.html', import.meta.url), 'utf8')
const [z80, spectrum, page] = [...html.matchAll(/<script>([^]*?)<\/script>/g)].map((m) => m[1])
const data = page.match(/const DATA = (.*)/)[1]
const machine = (chip) => vm.runInNewContext(`${z80}\n${spectrum}\nconst DATA = ${data}\nnew Spectrum(bytes(DATA.game), bytes(DATA.screen), ${chip})`, { atob, Uint8Array })
const zx = machine(false)
const frames = (n) => { while (n--) zx.frame() }
const keys = JSON.parse(fs.readFileSync(process.argv[2]))
frames(30)
// The ROM has written its message over one row of the title; here nothing was loaded, so the title itself may differ.
let same = 0, title = 0
keys.forEach(([key, down, up, wanted], i) => {
  zx.down(key); frames(down); zx.up(key); frames(up)
  if (createHash('md5').update(zx.mem.subarray(0x4000, 0x5b00)).digest('hex') === wanted) same++
  else if (i === keys.length - 3) title++
  else { console.error(`key ${i} of ${keys.length}: another screen`); process.exit(1) }
})
const music = JSON.parse(fs.readFileSync(new URL('../build/title.json', import.meta.url))), other = machine(true)
let late = 0, heard
do { other.frame(); heard = [...other.ay.subarray(0, 11)].join() } while (heard !== music[0].join() && ++late < 100)
music.forEach((wanted, i) => {
  if (i) { other.frame(); heard = [...other.ay.subarray(0, 11)].join() }
  if (heard !== wanted.join()) { console.error(`frame ${i} of the music: ${heard} instead of ${wanted}`); process.exit(1) }
})
console.log(JSON.stringify({ emulator: 'page', music_frames: music.length, keys: keys.length, identical_screens: same, title }))
