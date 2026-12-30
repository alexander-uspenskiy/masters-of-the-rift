# Multiplayer: the next stage

## Already in the core

- **Seats.** `Setup.humans` lists extra race numbers played by people. Every command names its seat.
- **Simultaneous turns.** `EndTurn` marks a seat as done; the turn resolves when every living human has sent it.
- **Private views.** `rift_view(game, seat)` applies fog of war inside the core, so a client never receives what its player cannot see.
- **Determinism.** The same setup and the same orders give the same state, so a match is a short order log.

`node tools/twoseat.mjs` checks all four, including a replay on a second core that must end byte-identical.

## Plan

1. **Server.** A Blood program links the same core natively and holds one game per room. Clients send commands over a WebSocket; the server applies them and pushes each seat its own view. Blood's `http` package covers HTTP and WebSockets.
2. **Client.** `web/js/core.js` is the only file that talks to the core. Add a second version with the same `send`, `view` and `draft`, made asynchronous, and let the menu choose.
3. **Turns.** Add a turn timer and "waiting for..." state. A seat that drops is played by the AI until it returns.
4. **Battles.** Two humans in one battle each submit orders per round. The round currently resolves on the first `Round` command, so it needs the same wait-for-both step as `EndTurn`. Battles that do not involve a player should resolve without stopping them.
5. **Rooms.** Invite codes, saved matches, reconnect by replaying the latest view.

Never send the full save to a client: it holds every empire's secrets.
