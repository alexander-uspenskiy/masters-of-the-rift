# Multiplayer

Two to four seats share one galaxy. Each seat is a person or a bot. Everybody plans at the same time, and the turn resolves when the last person ends it.

## Try it on your own network

```
node server/local.mjs 8790
```

Open `http://localhost:8790` and choose **Play with friends**. Others on the same network use this computer's address instead of `localhost`. One person makes a room and passes on its six-letter code. The host can put bots in open seats, and set the difficulty, the size of the galaxy and the turn clock.

The button appears only on pages served by a room server. The page on itch.io is unchanged.

## How it works

| Part | File | What it does |
| --- | --- | --- |
| Rules | `core/`, built to `web/rift.wasm` | The same core as the single-player game, running on the server |
| Room | `server/room.js` | Seats, bots, the clock, absent players. Knows nothing about sockets or disks |
| Host | `server/local.mjs` | Serves the page and the `/table` WebSocket, and saves rooms to disk |
| Client | `web/js/rooms.js` | The lobby and the line to the server |

- **Nobody can peek.** The server sends each player only their own view, with fog of war already applied. Never send a full save to a client: it holds every empire's secrets.
- **Battles.** When two people meet in battle, each round waits for both. The clock gives a battle step at most 90 seconds, then the computer finishes that battle for whoever has not answered.
- **The clock.** 2, 5 or 15 minutes, a day, or none. When it runs out, the turn ends with the orders already given.
- **Leaving.** A dropped line reconnects by itself. After 60 seconds away the computer plays that seat until the player returns. With day-long turns, nobody is expected to stay connected.
- **Joining.** Only before the game starts. A player's own browser holds the token that gives their seat back.

## Checks

- `node tools/twoseat.mjs`: private views, waiting for both seats, and an identical replay.
- `node tools/rooms.mjs`: two people in one battle, the clock, an absent player and their return.

## Putting it on the internet

Not done yet. The plan is Cloudflare Workers with one Durable Object per room, because a room is one small program that must stay in one place and sleep when nobody plays.

1. Write `server/worker.js`: `/table` finds the Durable Object for the room code, which holds a `Room`, keeps its text in the object's storage and uses an alarm for `tick`.
2. Limit how many rooms one address can make, and delete rooms nobody has touched for a month.
3. Set the rooms address in `web/index.html`, so the itch.io page shows **Play with friends**.
4. Play a full match between two networks before announcing it.

Step 1 needs a Cloudflare account, which only the owner can open.
