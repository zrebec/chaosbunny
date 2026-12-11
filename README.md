# chaosBunny 🐰

A cute-rabbit **vertical cave climber** for the browser, built on
[zx-kit](https://www.npmjs.com/package/zx-kit) `^0.32.0` — a modern canvas game
with an authentic ZX Spectrum feel: 256×192, hard pixels, 15-colour palette,
8×8 dither, four switchable playfield looks (bricks / black / mono / authentic
colour-clash), AY music and beeper SFX.

A small rabbit is trapped deep underground. Climb the cave, **collect every
carrot** to open the moon-lit exit, and escape to the surface — past spiders,
outline-wing bats, crumbling ledges and a ladder or two. Dark, atmospheric,
*never cruel*: creatures retreat and curl, they are never killed.

## Two games, one repo — read this first

`index.html` loads **`src/stealth/main.ts`**: chaosBunny is a **beat-based tile stealth
game** (owner's call, 2026-09-11; on `master` since 2026-09-13). One screen is one room,
16×11 tiles, and every action you take moves the whole world one beat. The verb is
**slip past**: eighteen rooms, each proved solvable by a solver in its own test.

**Why it changed.** The cave climber was never short of craft — pixel-perfect masks,
four playfield looks, pulsing torchlight, AY music. It was short of a **verb**. Climbing
is not interesting, and two attempts to fix that with more craft (the charge-jump, then
the fall) failed for the same reason both times: they polished a verb that was not worth
having. The owner's verdict on the replacement, the day it landed:

> *chaosBunny got a verb, and it turned into a game I want to play. The earlier attempts
> already had lovely, fussed-over graphics and still were not a game I wanted to play.
> This one is — even though its graphics are terrible so far.*

That is the shape of the whole project and it is written up in
[`docs/retrospective-2026-09-13.md`](docs/retrospective-2026-09-13.md). **Polish cannot
rescue a missing verb; a verb does not need polish to be felt.**

The **cave climber** described further down was not deleted — `src/main.ts` still
builds, and every level, enemy and lighting mode is still there. See `docs/ROADMAP.md`
and `docs/stealth-design.md`.

### The stealth game's keys

| Key | Action |
|---|---|
| `←` `↑` `→` `↓` / d-pad | Step one cell — and one beat for everyone else |
| `Z` / `P` / gamepad Start | Ears up / down. Up: you see every cone. Down: the dark hides you, for two steps |
| `X` / `F` / gamepad A, then an arrow | Throw the carrot that way (`X` again cancels) |
| `Space` / gamepad Y | Wait a beat |
| `U` | Take the last beat back — including the one a fox caught you on |
| `C` | The cellar map: arrows pick a room, `Enter` goes in, `Esc` back to where you were |
| `M` | The cellar hum on / off |
| `L` | How the cellar is lit: BRIGHT lamplight (a lamp's reach drawn with the Spectrum's BRIGHT bit) → as it was → the cellar → the deep cellar. Picture only — no rule, no par, changes |
| `R` | Start the room again |
| `T` (on the map) | The same cellar mirrored — its own records, medals and locks |
| `Esc` (in a room) | The cellar map; `Esc` there comes back to the beat you left |
| `1`…`9`, `0`, `[`, `]` | Jump to a room (`0` is the tenth) — **only with `?dev` in the address**, on the dev server as well (every room open, `DEV` in the map's corner). Otherwise a room opens once the one before it is escaped |
| `?lang=en` / `?lang=sk` in the address | Speak that tongue whatever the browser says. Without it the browser's own list decides, in the player's order: Slovak and Czech get Slovak, everyone else English (`pickLanguage` in `src/config.ts`) |
| `S` (on the loaded picture) | The sound bench: thirteen sounds on thirteen keys, `M` adds the hum, `F` `G` mute the hum's two voices one at a time and `J` brings them both back |
| `H` | What the cellar knows: the rules the rooms are built on — from the picture or mid-room |
| `P` / `B` (after a win) | Watch this run back, or the one that holds the record |

On a gamepad: the d-pad walks, **A** aims the carrot (then a direction throws it),
**Start** works the ears and **Y** waits a beat. The kit's pad has one action button and
the throw has it, so the other two verbs borrow buttons the kit spends elsewhere — pause,
which a beat-based game has no use for, and the debug toggle, which this game has no
overlay for (`docs/zx-kit-findings.md`).

**Score and medals.** A room escaped on par is worth 1000 points, and every beat over
par costs a share of that — `1000 × par / beats`, so a finished room never scores zero.
Each room also earns a medal: `*` on par, `+` within a quarter of par. The cellar map
shows both, the whole cellar's points sit in its title line, and a room stays shut
until the one before it has been escaped. Nothing new is saved for any of it — it is
all read off the records (`src/stealth/score.ts`).

**The cellar mirrored.** `T` on the map turns every room left to right (`src/stealth/mirror.ts`).
The rules do not know left from right, but a fox choosing between two equally short ways
to a noise does, so all but three of them keep their par — every mirrored par is
measured by the solver and pinned by a test, exactly like the real ones. The fairness
number and the verbs each room wants come out identical, so the nudge stays true. Its
records, medals and locks are its own: it is a second climb, not a repaint.

**The way in.** `LOAD ""` loads the picture as long as a real tape would (any key skips
it), a key shows every key on one screen — the sound bench and the rules are found
there — and the next key opens the cellar map, which is where a room is chosen and
where the marked room's par, best, points, attempts and catches are shown. The story is
told once, the first time room 1 is entered.

**Every catch says why.** Under CAUGHT! is one line on what went wrong — ears down out
in the open, ears up in a shadow or over a crate, a lamp on the shadow, seen again right
after the `?`, right in front of a fox, a fox or a bat met on one cell. Each reason is
checked against the sight rules with the ears the other way (`src/stealth/caught.ts`),
and never says what to do next.

Caught three times in the same room, the cellar names the verb that room cannot be
left without — *the ears down*, *a carrot thrown*, *the lamp out*, *the lever*, *wet
feet*, or *only timing* for a room that needs no tool at all. It is read off the solver
(take a verb away, see whether the room still opens) and checked by a test, so it can
name the tool without ever naming a step. Being caught again names the next one.

Nine rules the rooms rely on are said once in-game the first time each bites: **a `?` is a
warning, not a capture** (the second sighting in a row is what ends the room), the dark
hides only lowered ears, a crate hides lowered ears only, a thrown carrot is heard five
cells away, a bat hears the ones that are up, wading costs two beats a step, a board
creaks either way, the handle is heard too, and a lit shadow hides nobody. They are said on the beat that
catches you as well as on a clean one — a capture is usually how the last three are met.

## Play

```bash
npm install
npm run dev      # http://localhost:5173
```

Build for production: `npm run build` (output in `dist/`). Pushing to `master`
deploys to GitHub Pages via `.github/workflows/ci-deploy.yml`.

**Releases are automatic** (semantic-release, same setup as zx-kit): a `feat:`
push releases a minor (0.4.0), `fix:`/`perf:` a patch (0.3.1); `chore`,
`refactor`, `docs`, `style`, `test`, `ci` release nothing and don't deploy. CI
bumps `package.json`, prepends `CHANGELOG.md`, tags `vX.Y.Z` and pushes a
`chore(release)` commit — so **always `git pull` after a releasable push**
before committing more. The deploy builds the post-release tip, so the in-game
version readout matches the new release immediately.

## The cave climber's controls (`master`)

| Key | Action |
|-----|--------|
| `←` `→` | Move |
| `Space` / `W` | Jump (variable height — hold for higher) |
| `↑` / `↓` | Climb a ladder (and descend) |
| `↓` / `S` | Crouch (on ground) |
| `Z` / `Ctrl` | Throw a carrot |
| `L` | **Toggle cave darkness on/off** |
| `M` | Mute / unmute the background music |
| `N` | Skip to the next AY loop (tracks also auto-shuffle while playing) |
| `C` | **Cycle playfield look:** bricks → black background → monochrome → authentic ZX colour clash |
| `B` / `P` / gamepad Start | **Pause** — freezes everything (music, enemies, flames) and shows this key help in-game |
| `Ctrl+Shift+B` | Debug overlay (note: Firefox steals this shortcut) |

The HUD lives in a **framed sidebar on the left** (the classic ZX status-panel
layout): lives, carrots collected, floor reached, versions and FPS — all outside
the 176×192 playfield, nothing overlaps the game. Watch out for **mice**: stomp
one from above (it bolts off-screen — nothing in this game dies) for a little
bounce; touch it from the side and it hurts.

## Lighting

Darkness is **on by default**. A reusable offscreen canvas draws a dim ambient
overlay, then soft radial cut-outs reveal the cave around wall torches. Each
torch light **pulses like a living flame** — radius and intensity breathe
together on two incommensurate sine waves (never exactly repeating, yet fully
deterministic and tested). The **moon glows too**: dim while carrots remain, full
once the exit opens — a readable goal signal in the dark. The rabbit and carrot
shots emit no light, so torch placement controls what the player can read (a
planned *lantern tool* will give the rabbit its own pulsing light, traded against
shooting). Press **`L`** to compare the dark and fully lit views.

The main tuning constants live in `src/config.ts`: `CAVE_AMBIENT_DARKNESS`,
`TORCH_LIGHT_RADIUS`, `TORCH_LIGHT_INTENSITY` and the `TORCH_PULSE_*` pair. The
removed ZX-dither mode (zx-kit `lighting` + depth gradient) lives in git history
on `master`; `docs/lighting-archive.md` keeps an older 2026-05-31 snapshot of the
pre-zx-kit dither plus the design notes.

## How it's built

- **Hand-authored, fixed levels** (`src/world/level.ts`) — learnable and
  speedrun-able like Manic Miner / Jump King, not procedural. `buildRoomFromLevel`
  turns the tile data into the room.
- **Reachability is tested**: `tests/level.tests.ts` proves every platform is
  climbable by a jump (with head clearance) or a ladder — so tuning the level
  can't silently make it impossible.
- **Everything derives from the rabbit's collision box** (`src/rabbit.ts`):
  platform spacing, widths, spawn — so the sprite can be resized without
  re-tuning by hand.
- **Pixel-perfect** pickups/hits via zx-kit mask overlap (never bounding boxes).
- **AY background loops** — the original Scarborough-inspired cave loop is kept,
  with additional darker cave loops (`Crystal Drip`, `Deep Burrow`). While playing,
  the game auto-shuffles between them every couple of loops
  (`MUSIC_LOOPS_PER_TRACK`); `N` skips manually. Beeper SFX stay separate.
- **ZX-authentic sprite direction** — text-art source rows compile into byte-aligned
  bitmaps and pixel masks. The rabbit is now a compact 24×24 mono-first sprite
  with folded ears, magenta ear/nose accents and cyan shade; the bat uses a
  transparent-outline 24×16 wing-flap cycle whose current frame also drives the
  collision mask.
- **Concept references** live in `docs/concepts/`: `chaosbunny-rabbit-zx-concept.png`
  and `chaosbunny-enemies-zx-concept.png`.
- Crumbling platforms, ladders, a collect-to-open moon, and a Manic-Miner-style
  "gather then escape" loop.
- **Cached rendering** — the parallax dungeon backdrop, the whole tile layer, and
  the static CRT scanline overlay are each rendered once to an offscreen canvas and
  blitted per frame (via zx-kit's `createLayerCache`); the tile cache is invalidated
  only when a platform crumbles or the level resets. A few `drawImage`s instead of
  thousands of per-pixel `fillRect`s a frame — the change that fixed the frame rate.

## Develop

```bash
npm test          # vitest (Node 22+)
npm run build     # tsc + vite build
```

> Built on Node 22+. After bumping the `zx-kit` dependency, run
> `npm run dev -- --force` (or clear `node_modules/.vite`) so Vite re-bundles it.
