# Masters of the Rift

A turn-based space strategy game for the browser, in the spirit of *Master of Orion*. Settle worlds, research technology, design warships, bargain with rival races and command your fleets in 3D battles.

The whole simulation (rules, computer players, battles) is written in **[Blood](https://github.com/anomalyco/blood)** and compiled to WebAssembly. The front end is plain JavaScript and WebGL2, with no libraries.

**[▶ Play it free in your browser](https://1antares.itch.io/masters-of-the-rift)** · **[Watch the trailer](https://youtu.be/1btha4Uw8t8)** · [Architecture](#architecture) · [How Blood is used](#how-blood-is-used)

[![Watch the trailer on YouTube](docs/images/trailer.jpg)](https://youtu.be/1btha4Uw8t8)

## The game

The Architects are gone. Their Throneworld, Aeon, waits at the heart of the Rift behind a guardian that still follows its last order. Four races want what they left.

![A Vrakh fleet opens fire](docs/images/battle.jpg)

| | |
|---|---|
| ![The galaxy map](docs/images/map.jpg) **The galaxy.** 24 to 50 stars, generated from a seed and fair to every homeworld | ![Choosing a race](docs/images/races.jpg) **Four races.** Terran diplomats, Vrakh warriors, Syllith builders, Aethari scholars |
| ![The shipyard](docs/images/yard.jpg) **The shipyard.** Four hulls and 15 weapons; you design the ships | ![Diplomacy](docs/images/diplomacy.jpg) **Diplomacy.** Treaties, trade, technology swaps, spies, and leaders with their own goals |
| ![A fleet battle](docs/images/battle2.jpg) **Battles.** Flank, evade, stand off, or board a beaten ship and keep it | ![The title screen](docs/images/title.jpg) **Five difficulty levels.** On the middle one, neither side has a hidden bonus |

- **73 technologies in six fields.** Each empire can only discover part of them, so trading and stealing matter.
- **Five spending channels per colony** (ships, defence, industry, ecology, research), not building queues, so a large empire stays quick to run.
- **Planet surfaces.** Visit any world and see its city, factories, shipyard and silos as they really stand.
- **Crews and prizes.** Crews that survive become veterans, and captured ships can teach you their technology.
- **An advisor** that points out what needs you most, with a one-click remedy where there is one.
- **A galactic council** that can elect an emperor. The loser can refuse and fight everyone.
- **Saves after every order**, in the browser, or to a file.

## Architecture

One rule shapes the project: **the core decides everything, and the browser only shows it.**

```mermaid
flowchart TB
    subgraph build["Build time"]
        bake["tools/bake<br/>Blood: textures, sound"]
        blender["tools/blender<br/>Blender Python: 26 models, art"]
    end
    subgraph browser["Browser"]
        ui["ui.js<br/>screens and orders"]
        galaxy["galaxy.js<br/>3D star map"]
        battle["battle.js<br/>3D battle scene"]
        gl["gl.js<br/>WebGL2 renderer"]
        bridge["core.js<br/>the only file that talks to the core"]
        wasm["rift.wasm<br/>Blood core: rules, AI, battles"]
    end
    sim["Native simulator<br/>the same Blood core"]
    bake --> gl
    blender --> gl
    ui -- "order (JSON)" --> bridge
    bridge <-- "bytes in, bytes out" --> wasm
    bridge -- "what this player may see (JSON)" --> ui
    bridge --> galaxy
    bridge --> battle
    galaxy --> gl
    battle --> gl
    sim -. "balance.py: hundreds of AI-only games" .-> wasm
```

### One turn

```mermaid
sequenceDiagram
    participant P as Player
    participant J as JavaScript
    participant C as Blood core
    P->>J: moves a fleet, ends the turn
    J->>C: rift_cmd(game, seat, order)
    C->>C: check the order, or refuse it with a reason
    C->>C: run AI empires, colonies, research, movement
    C-->>J: ok, or why not
    J->>C: rift_view(game, seat)
    C-->>J: only what this seat can see
    J-->>P: map, news, or a battle
```

### What this buys

| Decision | Result |
|---|---|
| **The core does no I/O.** `rift.wasm` has zero imports | It cannot reach the network, clock or page. It runs unchanged in a browser, in Node for tests, and natively |
| **Deterministic.** All randomness comes from the seed and a draw counter stored in the save | The same orders always give the same game, so replays, exact saves and bug reports work |
| **Fog of war lives in the core.** `rift_view` builds each seat's view | The screens are drawn only from that view, so they cannot show what the player should not know |
| **Rivals use the player's orders.** Difficulty changes their economy and nerve, never the rules | No special cases, and AI behaviour can be tested |
| **Battles return "beats",** a list of who fired, hit and died | The 3D scene is a performance of a result that is already decided; graphics cannot change an outcome |
| **A fault rolls back.** If the core traps, `core.js` starts a fresh instance and restores the last state | An error costs one order, not the game |

### The core, file by file

| File | Job |
|---|---|
| [`data.blood`](core/data.blood) | The rule book: races, technologies, weapons, hulls, difficulty levels |
| [`state.blood`](core/state.blood) | Everything a game is, and the random number generator |
| [`galaxy.blood`](core/galaxy.blood) | Seeded galaxy generation |
| [`economy.blood`](core/economy.blood) | Colonies, growth, pollution, research |
| [`design.blood`](core/design.blood) | Ship design rules and the automatic designer |
| [`combat.blood`](core/combat.blood) | Battles, round by round |
| [`diplomacy.blood`](core/diplomacy.blood) | Treaties, bargaining, spies, the council |
| [`ai.blood`](core/ai.blood) | Computer players |
| [`turn.blood`](core/turn.blood) | Every order a player can give, and the turn itself |
| [`view.blood`](core/view.blood) | What one player is allowed to know |
| [`api.blood`](core/api.blood) | The functions the browser calls |
| [`sim.blood`](core/sim.blood) | The native balance simulator |

The core is about 5,600 lines of Blood and compiles to a 0.9 MB WebAssembly file. The browser side is about 1,600 lines of dense JavaScript.

## How Blood is used

Blood does three jobs here: the game core in the browser, a native simulator for balancing, and the generator for textures and sound.

### 1. One core, two targets

```sh
blood build rift.rift_new --target wasm32-unknown-unknown --emit cdylib -o web/rift.wasm
blood build rift.sim.main -o build/sim
```

The browser plays the same code that the simulator uses for balance tests. Natively it runs 20 complete four-empire games, 4,100 turns, in about a quarter of a second of processor time on an M1 Max. That speed is what made it practical to tune the races over hundreds of games at a time.

### 2. A small, plain interface

`@export` turns a function into a WebAssembly export. A game lives in Blood's memory behind an opaque handle, and JavaScript only ever holds a number:

```blood
@export("rift_new") pub fn rift_new(setup: [u8]) -> u64 {
    let s: Option<Setup> = (try std.json.decode_bytes<Setup>(setup)).ok()
    let .Some(x) = s else { return 0 }
    let rules = Rules.new()
    let game = new_game(rules, x)
    std.hot.box_new(World { game: move game, rules: move rules })
}
```

There are eight such functions: `rift_rules`, `rift_new`, `rift_load`, `rift_free`, `rift_save`, `rift_view`, `rift_cmd` and `rift_draft`.

### 3. Types that are also the file format

`@derive(std.Json)` writes the encoder and decoder. The `Game` struct *is* the save file, and the `Cmd` enum *is* the list of orders the browser can send, so there is no second definition to fall out of step:

```blood
@derive(std.Json)
pub enum Cmd {
    Move { fleet: u64, ships: Vec<u64>, dest: u64 }
    Settle { star: u64 }
    Deal { who: u64, offer: Offer }
    EndTurn { turn: u64 }
    // ...
}
```

### 4. Errors and side effects in the signature

A function states how it can fail and what it needs from the outside world:

```blood
pub fn apply(mut g: Game, r: Rules, e: u64, cmd: Cmd) -> str fails { Refused }

pub fn main() -> u8 needs { std.sys.Env, std.sys.Stdio } fails { std.sys.IoError }
```

`apply` can refuse an order, and callers have to deal with that. It has no `needs`, so nothing in it can read a file or a clock. So the compiler, not a convention, helps keep the core deterministic. The `mut` in the signature also shows at a glance which functions may change the game and which only read it.

### 5. Tests that search for trouble

A Blood test can take inputs, and the test runner generates them. Most core tests take a random seed and check something that must hold in *every* galaxy:

```blood
test "the same seed gives the same history" (seed: u64) { ... }
test "a saved game continues exactly like the original" (seed: u64) { ... }
test "battles only ever remove ships" (seed: u64) { ... }
test "wild orders are refused, not fatal" (seed: u64) { ... }
```

### 6. Textures and sound, generated

[`tools/bake`](tools/bake) is a separate Blood program that makes nebulae, hull plating, smoke and sounds from mathematics, with no source images or recordings. It uses Blood's `noise`, `image` and `audio` packages, and spreads the work over all processor cores with `std.tasks`. Fixed seeds make its random noise repeatable.

### The Blood toolset in daily use

| Tool | Used for |
|---|---|
| `blood check`, `blood lint` | Type checking and style |
| `blood test --release` | Core tests, with generated inputs |
| `blood build` | WebAssembly for the browser, native for the simulator |
| `blood run` | The texture and sound generator |
| `blood pkg` | The `noise`, `image` and `audio` packages |

## Graphics

- **Renderer:** [`gl.js`](web/js/gl.js) is a small WebGL2 renderer written for this game: high dynamic range, bloom, procedural planets, particles, beams and shields.
- **Models and art:** 26 ship and object models, leader portraits and event scenes are built by Python scripts in [Blender](tools/blender), so any of them can be regenerated.

## Run it yourself

    python3 -m http.server 8321 --directory web

Then open http://localhost:8321. The compiled core is in the repository, so there is nothing to build first.

To play with friends on the same network, run `node server/local.mjs 8790` instead and choose **Play with friends**.

## Build and check

| Command | What it does |
|---|---|
| `./build.sh` | Core to `web/rift.wasm` (needs Blood 0.0.28 and LLVM's `wasm-ld`, `brew install lld@21`) |
| `./build.sh all` | Also the native simulator |
| `blood check && blood test --release` | Type check and core tests |
| `python3 tools/balance.py 600 300 2` | AI-only balance games: count, turns, level |
| `node tools/playtest.mjs 24 2 1` | Scripted human player: games, level, first seed |
| `node tools/saves.mjs` | Save files: exact restore, damaged ones refused |
| `python3 tools/duel.py` | Fleet against fleet, one difference at a time |
| `node tools/rooms.mjs` | A shared game: a battle between two people, the clock, an absent player |
| `node tools/twoseat.mjs` | Two human seats, and a replay that must end identically |

In the latest balance run of 600 computer-only games, the four races won between 20.5% and 30.5% each. The numbers and method are in the [design notes](docs/DESIGN.md).

## Regenerate assets

    cd tools/bake && blood run --release bake.main -- all "$(cd ../../web/assets && pwd)"     # textures, sound
    blender -b -P tools/blender/ships.py --                                                  # 26 models
    blender -b -P tools/blender/art.py --                                                    # portraits, event art
    # music: tools/music/compose.py (ACE-Step 1.5), then master.py, loop.py and stings.sh; weapons and explosions: tools/music/effects.py

## What comes next

Multiplayer over the internet. Rooms, bots and shared battles work on a local network; what is missing is hosting: see [multiplayer](docs/MULTIPLAYER.md).

More: [design](docs/DESIGN.md) · [multiplayer](docs/MULTIPLAYER.md) · [asset contract](docs/ASSETS.md)

## Copyright

Copyright © 2026 Alex Uspenskiy, [alexander.uspensky@gmail.com](mailto:alexander.uspensky@gmail.com). All rights reserved. See [LICENSE](LICENSE).
