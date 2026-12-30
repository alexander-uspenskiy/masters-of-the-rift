# Asset contract — Masters of the Rift

Original IP inspired by the *genre* of Master of Orion. No names, logos or likenesses from that series.

## Art direction
| Race id | Look | Hull colours | Engine glow |
|---|---|---|---|
| `terran` – Terran Concord | modular naval-NASA: slabs, trusses, ring sections, bridges | off-white, steel blue, navy | blue-white |
| `vrakh` – Vrakh Dominion | saurian warriors: forward claws, blades, exposed ribs | bone, gunmetal, dark crimson | orange-red |
| `syllith` – Syllith Brood | insectoid hive: segmented chitin, mandibles, pods, spines | dark green-black, amber | acid green |
| `aethari` – Aethari Lumen | psionic crystal scholars: floating shards, halos, slim curves | pearl, violet, gold | violet-cyan |

## Mesh format `.mrm` (little endian)
`"MRM1"` · u32 vertexCount · u32 indexCount · u32 jsonBytes · vertices · u32 indices · UTF-8 JSON

Vertex, 32 bytes: f32×3 position · f32×3 normal · u8×4 base RGB (sRGB) + emissive strength · u8×4 metallic, roughness, baked AO, team-colour mask.

Axes: **+X forward (nose), +Y up, +Z starboard**, right handed, CCW front faces, centred on the origin.
JSON: `{"engines":[[x,y,z,radius],...],"guns":[[x,y,z],...],"radius":r}` in the same axes.

## Models (`web/assets/models/<name>.mrm`)
`<race>_small` (length 1.0, ≤4k tris) · `<race>_medium` (2.0, ≤9k) · `<race>_large` (4.0, ≤18k) · `<race>_huge` (7.0, ≤32k)
`colony` (3.0) · `transport` (2.0) · `starbase` (3.0) · `warden` (12.0, ≤45k; ancient black-gold guardian) · `pirate` (2.0) · `leviathan` (8.0, space creature) · `missile` (0.3, ≤300) · `rock1..3` (1.0, ≤1.5k)

## Images (JPEG q88)
`web/assets/art/portrait_<race>.jpg` 832×1040 leaders · `web/assets/art/<event>.jpg` 1280×720:
`title` (1920×1080) `colony` `council` `supernova` `plague` `pirates` `derelict` `riftstorm` `throneworld` `discovery` `invasion` `contact` `victory` `defeat` `leviathan` `boom`

## Baked by Blood (`tools/bake`)
`web/assets/tex/*.png` (seeded `noise` + `image`) and `web/assets/audio/*.wav` (`audio.sfx`).
