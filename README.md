# Masters of the Rift

A turn-based space strategy game for the browser, inspired by *Master of Orion*. The rules, AI and battles are written in Blood and compiled to WebAssembly; the front end is plain JavaScript and WebGL2 with no libraries.

![A Vrakh fleet opens fire](release/screenshots/battle.jpg)

| | |
|---|---|
| ![The galaxy map](release/screenshots/map.jpg) | ![Choosing a race](release/screenshots/races.jpg) |
| ![Diplomacy](release/screenshots/diplomacy.jpg) | ![The title screen](release/screenshots/title.jpg) |

## Play

    python3 -m http.server 8321 --directory web

Then open http://localhost:8321. The game saves itself in the browser after every order. Help also has Save to a file and Load from a file.

## Build and check

| Command | What it does |
|---|---|
| `./build.sh` | Core to `web/rift.wasm` (needs Blood 0.0.28 and LLVM's `wasm-ld`, `brew install lld@21`) |
| `./build.sh all` | Also the native simulator |
| `blood check && blood test --release` | Type check and core tests |
| `python3 tools/balance.py 600 300 2` | AI-only balance games: count, turns, level |
| `node tools/playtest.mjs 24 2 1` | Scripted human player: games, level, first seed |
| `tools/package.sh` | Zip for itch.io, checked against its limits |
| `node tools/saves.mjs` | Save files: exact restore, damaged ones refused |
| `node tools/twoseat.mjs` | Two human seats and replay check |

## Regenerate assets

    cd tools/bake && blood run --release bake.main -- all "$(cd ../../web/assets && pwd)"     # textures, sound
    blender -b -P tools/blender/ships.py --                                                  # 26 models
    blender -b -P tools/blender/art.py --                                                    # portraits, event art

More: [design](docs/DESIGN.md), [multiplayer plan](docs/MULTIPLAYER.md), [asset contract](docs/ASSETS.md).

## Copyright

Copyright © 2026 Alex Uspenskiy, [alexander.uspensky@gmail.com](mailto:alexander.uspensky@gmail.com). All rights reserved. See [LICENSE](LICENSE).
