# Masters of the Rift: design

An original 4X game in the spirit of *Master of Orion* (1993). Names, races, art and text are our own.

## What we took from Master of Orion

| In Master of Orion | Why it works | Here |
|---|---|---|
| A fallen elder race (Orion and its Guardian) is the prize at the centre | Gives the map a goal and a story | The Architects' Throneworld, Aeon, held by the Warden |
| Planets run on five sliders, not building queues | Big empires stay quick to manage | Ships, Defence, Industry, Ecology, Research, plus governor policies |
| Population works factories; factories pollute | Growth has a price | Same, with technology lowering the cost |
| Each game hides part of the tech tree from each race | Forces trade, theft and war; every game differs | Six fields, 73 technologies; each empire can only find part of them |
| Player-designed ships fight in stacks | Technology turns into tactics | Four hulls, 13 weapons, six live designs, up to four weapon mounts |
| The galactic council elects a ruler | Ends games that are already decided and makes diplomacy matter | From turn 100. Two thirds of votes, falling to a bare majority after turn 150. The loser can defy it |
| Races have strong, lopsided traits | Each plays differently | Terran diplomats, Vrakh warriors, Syllith builders, Aethari scholars |
| Rival leaders have a personality and an objective | Behaviour is readable and can be exploited | Persona and goal, both shown on the diplomacy screen |

## How rivals think

Each turn an AI empire picks research by value for cost, sets colony policies by need, places colonies by worth and distance, builds the ships its goal calls for, and gathers a fleet until it judges the target beatable. It uses the same commands as the player. It weighs offers by mood, strength, shared enemies and what a technology is worth to it.

Difficulty scales rival output (Cadet 0.65, Captain 0.85, Commander 1.0, Warlord 1.25, Architect 1.6). Commander has no hidden bonus on either side.

## Measured balance

- `python3 tools/balance.py 600 300 2` plays AI-only games. Latest: Terran 30.5% of wins, Vrakh 27.8%, Aethari 21.2%, Syllith 20.5%; median game 225 turns; first war near turn 73; 578 of 600 ended by council. In 600 games each at Cadet and Architect, every race took between 18.7% and 32.3% of wins.
- `node tools/playtest.mjs 24 <level> 1` plays the human seat with a simple script. Wins out of 24: Cadet 19, Captain 9, Commander 1, Warlord 2, Architect 0. The script plays far worse than an attentive person, so read this as an ordering, not as your odds.

## Architecture

    core/*.blood  rules, AI, battles (deterministic, no I/O)
        | blood build, wasm32
    web/rift.wasm  JSON in, JSON out
        |
    web/js        core.js bridge, gl.js renderer, galaxy.js, battle.js, ui.js, main.js

The core decides everything; the browser only shows it. Battles return a list of "beats" that the 3D scene acts out. All randomness comes from the seed and a draw counter held in the save.

## Sources

- https://en.wikipedia.org/wiki/Master_of_Orion
- https://strategywiki.org/wiki/Master_of_Orion/Tips_and_Tricks
- https://www.filfre.net/2020/01/master-of-orion
- https://masteroforion.fandom.com/wiki/Galactic_council
- https://cdn.cloudflare.steamstatic.com/steam/apps/298050/manuals/Master_of_Orion_Game_Manual.pdf
- https://www.gog.com/forum/master_of_orion_series/tutorials_for_the_original_moo_here/page1
- Remnants of the Precursors design notes (AI personalities and objectives): https://docs.google.com/document/d/1vSReYtXGE5DXbJ_bUHIXVnZsQ82zBJQuoC0AhCuDsuA/export?format=pdf

Some details above come from general knowledge of the game rather than these pages.
