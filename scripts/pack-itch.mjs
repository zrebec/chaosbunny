#!/usr/bin/env node
/**
 * Packs a release for itch.io — `npm run pack:itch`.
 *
 * Two zips into `release/`, both from one `vite build`:
 *
 *   chaosbunny-<version>-web.zip      `dist/` as it is: `index.html` at the root and
 *                                     `assets/` beside it. The upload itch.io plays in
 *                                     the browser ("This file will be played in the
 *                                     browser"). The build's paths are relative
 *                                     (`base: './'`), so it runs from whatever folder
 *                                     itch.io serves it out of, untouched.
 *
 *   chaosbunny-<version>-offline.zip  one file, `chaosBunny.html`, with the whole game
 *                                     inlined into it, and a `README.txt`. The
 *                                     download: double-click and play, no internet,
 *                                     no server. A page opened from disk may not load
 *                                     a module from a second file (`file://` has no
 *                                     origin, so the browser refuses it as
 *                                     cross-origin) — but a script written into the
 *                                     page is not loaded from anywhere. That is the
 *                                     whole trick, and why the game has to fit in
 *                                     one file to do it: it does, because every
 *                                     picture and sound is code (`.scr` bytes in a
 *                                     module, beeper and AY made at run time).
 *
 * The inlining refuses, rather than guesses, if the built page ever stops being
 * "one module script and nothing else" — a second script, a stylesheet, a picture
 * file would each need a decision, not a silent copy.
 */
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'

const root = resolve(import.meta.dirname, '..')
const dist = join(root, 'dist')
const out = join(root, 'release')
const { version } = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'))
const stem = `chaosbunny-${version}`

execFileSync('npm', ['run', 'build'], { cwd: root, stdio: 'inherit' })

// --- the one file -----------------------------------------------------------------
const html = readFileSync(join(dist, 'index.html'), 'utf8')
const scripts = [...html.matchAll(/<script\b[^>]*\bsrc="\.\/(assets\/[^"]+\.js)"[^>]*><\/script>/g)]
const assets = readdirSync(join(dist, 'assets'))
if (scripts.length !== 1) throw new Error(`pack-itch: expected one module script in dist/index.html, found ${scripts.length}`)
if (assets.length !== 1) throw new Error(`pack-itch: expected dist/assets to hold only the script, found ${assets.join(', ')}`)
if (/<link\b/i.test(html)) throw new Error('pack-itch: dist/index.html links a file; inline it by hand or teach this script')

const [tag, src] = scripts[0]
// `</script` inside the code would end the element early; `<\/script` is the same string to JS.
const code = readFileSync(join(dist, src), 'utf8').replaceAll('</script', '<\\/script')
const single = html.replace(tag, () => `<script type="module">\n${code}\n</script>`)

// --- the zips ---------------------------------------------------------------------
mkdirSync(out, { recursive: true })
const offlineDir = join(out, `${stem}-offline`)
rmSync(offlineDir, { recursive: true, force: true })
mkdirSync(offlineDir)
writeFileSync(join(offlineDir, 'chaosBunny.html'), single)
writeFileSync(join(offlineDir, 'README.txt'), readme(version))

const web = join(out, `${stem}-web.zip`)
const offline = join(out, `${stem}-offline.zip`)
for (const zip of [web, offline]) if (existsSync(zip)) rmSync(zip)
// -X: no macOS extra attributes; -r from inside the folder, so index.html sits at the root;
// -x: Finder's .DS_Store, which turns up in dist/ the moment anyone opens it.
execFileSync('zip', ['-q', '-X', '-r', web, '.', '-x', '*.DS_Store'], { cwd: dist })
execFileSync('zip', ['-q', '-X', '-j', offline, join(offlineDir, 'chaosBunny.html'), join(offlineDir, 'README.txt')])

console.log(`\n  ${web}\n  ${offline}\n`)

function readme(v) {
  return `chaosBunny ${v} - offline copy
==============================

Double-click chaosBunny.html. It opens in your web browser and plays without
an internet connection. Nothing to install.

Keyboard or gamepad. The tape loads as long as a real one did - any key skips it.
On the loaded picture, a key shows every key the game has.

  Arrows      step (and everyone else moves too)
  Z           ears up / down
  X, arrow    throw a carrot
  Space       wait a beat
  U           one beat back
  R           start the room again
  C           the cellar map
  H           the rules
  M           music on / off

The game speaks English, or Slovak when your browser prefers Slovak or Czech.

Your records are kept by the browser you play in. They are separate from the
records of the online version.

Play online: https://zrebec.github.io/chaosbunny/
`
}
