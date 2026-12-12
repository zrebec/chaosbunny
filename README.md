# chaosBunny 🐰

**Randy went in for one carrot and the door shut behind him.**

chaosBunny is a turn-based **stealth game** for the browser in the style of the ZX
Spectrum: 256×192, the Spectrum's fifteen colours and its ROM font, an AY hum and beeper
sound. One screen is one room of 16×11 tiles, and every step Randy takes is one beat —
on every beat the foxes and the bats move with him, and nothing happens while you think.
The verb is **slip past**: the cellar has eighteen rooms, and every one of them is
proved escapable by a solver in its own test.

Raise the ears and you see what the foxes see. Lower them and the shadows hide you, but
only for two steps. Throw a carrot and a fox goes to look; put out a lamp, pull a lever,
wade through water. Nothing in the cellar dies — being caught only sends you back to
the room's door.

**Play it:** [zrebec.github.io/chaosbunny](https://zrebec.github.io/chaosbunny/) — keyboard
or gamepad. English, or Slovak for a browser set to Slovak or Czech.

Built on [zx-kit](https://www.npmjs.com/package/zx-kit), a small engine for ZX
Spectrum–style games in the browser.

## The keys

| Key | Action |
|---|---|
| `←` `↑` `→` `↓` / d-pad | Step one cell — and one beat for everyone else |
| `Z` / `P` / gamepad Start | Ears up / down. Up: you see every cone. Down: the dark hides you, for two steps |
| `X` / gamepad A, then an arrow | Throw the carrot that way (`X` again cancels) |
| `Space` / gamepad Y | Wait a beat |
| `U` | Take the last beat back — including the one a fox caught you on |
| `C` | The cellar map: arrows pick a room, `Enter` goes in, `Esc` back to where you were |
| `M` | The cellar hum on / off |
| `L` | How the cellar is lit: BRIGHT lamplight (a lamp's reach drawn with the Spectrum's BRIGHT bit) → as it was → the cellar → the deep cellar. Picture only — no rule, no par, changes |
| `R` | Start the room again |
| `F` | Full screen: the game alone, its border round it. `F` again, or `Esc`, comes back. Works inside the itch.io frame too |
| `T` (on the map) | The same cellar mirrored — its own records, medals and locks |
| `Esc` (in a room) | The cellar map; `Esc` there comes back to the beat you left |
| `1`…`9`, `0`, `[`, `]` | Jump to a room (`0` is the tenth) — **only with `?dev` in the address**, on the dev server as well (every room open, `DEV` in the map's corner). Otherwise a room opens once the one before it is escaped |
| `?lang=en` / `?lang=sk` in the address | Speak that tongue whatever the browser says. Without it the browser's own list decides, in the player's order: Slovak and Czech get Slovak, everyone else English (`pickLanguage` in `src/config.ts`) |
| `S` (on the loaded picture) | The sound bench: thirteen sounds on thirteen keys, `M` adds the hum |
| `H` | What the cellar knows: the rules the rooms are built on — from the picture or mid-room |
| `P` / `B` (after a win) | Watch this run back, or the one that holds the record |

On a gamepad: the d-pad walks, **A** aims the carrot (then a direction throws it),
**Start** works the ears and **Y** waits a beat. The kit's pad has one action button and
the throw has it, so the other two verbs borrow buttons the kit spends elsewhere — pause,
which a beat-based game has no use for, and the debug toggle, which this game has no
overlay for (`docs/zx-kit-findings.md`).

## How the cellar works

**The way in.** `LOAD ""` loads the picture as long as a real tape would (any key skips
it), a key shows every key on one screen — the sound bench and the rules are found
there — and the next key opens the cellar map, which is where a room is chosen and
where the marked room's par, best, points, attempts and catches are shown. The story is
told once, the first time room 1 is entered.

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

**Seen as well as heard.** Every warning has a picture too: the border around the screen
flashes yellow for a `?`, red when you are caught and green on the way out, so the game
does not depend on the sound to be played.

**The rulebook is guarded.** [`RULES.md`](RULES.md) lists what must not change without
the owner's word — the constants every room's par was computed from — and
`npm test -- rulebook` checks it against the code.

## Develop

```bash
npm install
npm run dev       # http://localhost:5173
npm test          # vitest
npm run build     # tsc + vite build, output in dist/
```

Node 24 (`.nvmrc`). After bumping the `zx-kit` dependency, run `npm run dev -- --force`
(or clear `node_modules/.vite`) so Vite re-bundles it.

The build uses relative paths (`base: './'` in `vite.config.ts`), so the same `dist/`
works on GitHub Pages and on any other host that serves it from a folder of its own.

**Releases are automatic** (semantic-release, `.releaserc.json`). On every push to
`master`, CI reads the commit messages since the last tag: `fix:` / `perf:` release a
patch, `feat:` a minor, and a `BREAKING CHANGE:` line in a commit's body a major.
`chore`, `refactor`, `docs`, `style`, `test` and `ci` on their own release nothing and
do not deploy. A release bumps `package.json`, prepends `CHANGELOG.md`, tags `vX.Y.Z`
and pushes a `chore(release)` commit — so **always `git pull` after a releasable push**.

Two things the default preset does **not** read, both learned the hard way: a `!` after
the type (`feat!:` releases nothing at all), and a commit message that is not a
conventional one — which is exactly what a GitHub squash merge writes when it names the
commit after a branch (`Feat/stealth browser language (#31)` released nothing). Merge a
pull request with **Rebase and merge**, or give the squash a conventional title.

## History: the cave climber

chaosBunny began as a cute-rabbit **vertical cave climber** — collect every carrot to
open the moonlit exit and escape to the surface, past spiders, bats, crumbling ledges
and ladders. It became the stealth game on 2026-09-11 (on `master` since 2026-09-13).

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

The climber was not deleted: its code is still in `src/main.ts`, `src/world/` and
`src/entities/` and still compiles, but `index.html` loads only `src/stealth/main.ts`,
so none of it is in the build. What it was, for whoever picks it up again:

### Its controls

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

### Its lighting

Darkness is **on by default**. A reusable offscreen canvas draws a dim ambient
overlay, then soft radial cut-outs reveal the cave around wall torches. Each
torch light **pulses like a living flame** — radius and intensity breathe
together on two incommensurate sine waves (never exactly repeating, yet fully
deterministic and tested). The **moon glows too**: dim while carrots remain, full
once the exit opens — a readable goal signal in the dark. The rabbit and carrot
shots emit no light, so torch placement controls what the player can read (a
planned *lantern tool* would have given the rabbit its own pulsing light, traded against
shooting). Press **`L`** to compare the dark and fully lit views.

The main tuning constants live in `src/config.ts`: `CAVE_AMBIENT_DARKNESS`,
`TORCH_LIGHT_RADIUS`, `TORCH_LIGHT_INTENSITY` and the `TORCH_PULSE_*` pair. The
removed ZX-dither mode (zx-kit `lighting` + depth gradient) lives in git history;
`docs/lighting-archive.md` keeps an older 2026-05-31 snapshot of the pre-zx-kit
dither plus the design notes.

### How it was built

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
  bitmaps and pixel masks. The rabbit is a compact 24×24 mono-first sprite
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

## License

MIT
