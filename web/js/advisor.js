// What needs the player's attention. One list feeds the advisor, the marks on the map and the planet panel,
// so they can never disagree. It reads only the player's own view, so it knows nothing the player may not.
const SPACE = 999, NONE = 99, BASE_WORTH = 26;
const speed = warp => .6 + warp * .75, far = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const turns = n => `${n} turn${n === 1 ? '' : 's'}`, count = f => f.ships.reduce((a, n) => a + n, 0);

/**
 * Every open matter, most urgent first. `level` is 3 danger, 2 problem, 1 suggestion.
 * `mark` is the short word shown on the map; `act` is a one-click remedy: a label plus an order or a screen.
 */
export function matters(v, R) {
  const out = [], me = v.me, foe = o => o !== me && v.empires[o].treaty === 'War', mine = v.stars.map((s, i) => [s, i]).filter(([s]) => s.mine), own = v.fleets.filter(f => f.owner === me);
  const has = (f, k) => f.ships.some((n, i) => n && v.designs[i].special === k), idle = f => f.at !== SPACE && f.dest === SPACE;
  for (const [s, i] of mine) {
    const m = s.mine, near = v.fleets.filter(f => foe(f.owner) && f.armed && (f.dest === i || (f.dest === SPACE && f.at === i)));
    if (near.length) {
      const here = near.some(f => f.at === i && f.dest === SPACE), eta = Math.min(...near.map(f => f.eta)), power = near.reduce((a, f) => a + f.power, 0), guard = own.filter(f => f.at === i && f.dest === SPACE || f.dest === i && f.eta <= Math.max(eta, 1)).reduce((a, f) => a + f.power, 0) + Math.floor(s.bases) * BASE_WORTH, n = near.reduce((a, f) => a + count(f), 0), weak = power > guard;
      const help = weak && !here && own.filter(f => f.armed && idle(f) && f.at !== i && s.reach <= v.fuel && Math.ceil(far(f, s) / speed(f.warp)) <= eta).sort((a, b) => b.power - a.power)[0];
      out.push({ id: `attack${i}`, star: i, level: 3, order: eta, mark: here ? 'Under attack' : 'Enemy near', title: here ? `${s.name} is under attack` : `An enemy fleet is heading for ${s.name}`,
        text: `${n} ship${n === 1 ? '' : 's'} of ${v.empires[near[0].owner].name}${here ? '' : `, ${turns(eta)} away`}. ${weak ? 'Our defences there are weaker.' : 'Our defences there should hold.'}`,
        act: help ? { label: `Send the fleet from ${v.stars[help.at].name}`, order: { Move: { fleet: help.id, ships: help.ships, dest: i } }, done: `The fleet is on its way to ${s.name}.` } : weak && m.focus !== 5 ? { label: 'Build defences', order: { Focus: { star: i, focus: 5 } }, done: `${s.name} is building missile bases.` } : null });
    }
    const land = v.convoys.filter(c => c.dest === i && foe(c.owner)), men = Math.round(land.reduce((a, c) => a + c.troops, 0));
    if (land.length) out.push({ id: `troops${i}`, star: i, level: 3, order: land[0].eta, mark: 'Invasion', title: `Enemy troops will land on ${s.name}`, text: `${men} million soldiers, ${turns(Math.min(...land.map(c => c.eta)))} away, against our ${Math.round(s.pop)} million people. Warships and bases shoot landers down.`, act: m.focus !== 5 ? { label: 'Build defences', order: { Focus: { star: i, focus: 5 } }, done: `${s.name} is building missile bases.` } : null });
    const need = m.net > 0 ? Math.ceil(m.clean / m.net * 100) : 100;
    if (m.net * m.alloc[3] / 100 + .3 < m.clean) out.push({ id: `waste${i}`, star: i, level: 2, order: 5, mark: 'Polluted', title: `${s.name} is choking on its own waste`, text: need <= 100 ? `Ecology gets ${m.alloc[3]}% and needs ${need}%. Until then fewer people can live there.` : 'Even all of its output cannot clean this up. Better ecology technology will help.', act: need <= 100 ? { label: `Raise ecology to ${need}%`, clean: i, need, done: `${s.name} will be clean again.` } : null });
    if (m.plague) out.push({ id: `plague${i}`, star: i, level: 2, order: 6, mark: 'Plague', title: `Plague on ${s.name}`, text: `Millions are dying. It should burn out in ${turns(m.plague)}. Send colonists afterwards to rebuild.` });
    if (m.max_fac - s.fac < .5 && m.alloc[2] >= 30) out.push({ id: `idle${i}`, star: i, level: 1, order: 30, title: `${s.name} has all the factories it can run`, text: `${m.alloc[2]}% of its output still goes to industry and becomes credits. Research or ships would use it better.`, act: m.focus === 0 ? { label: 'Switch to research', order: { Focus: { star: i, focus: 3 } }, done: `${s.name} now favours research.` } : null });
  }
  if (v.proposals.length) { const p = v.proposals[0]; out.push({ id: `offer${p.id}`, level: 2, order: 1, title: `${v.empires[p.from].name} is waiting for our answer`, text: p.text, act: { label: 'Answer', open: { screen: 'diplomacy', arg: p.from } } }); }
  if (v.council) out.push({ id: `council${v.turn}`, level: 2, order: 0, title: 'The Council is choosing an Emperor', text: `We hold ${v.council.weight[me]} votes. They are counted when the turn ends.`, act: { label: 'Vote', council: 1 } });
  else if (v.next_council > v.turn && v.next_council - v.turn <= 5) out.push({ id: `soon${v.next_council}`, level: 1, order: 25, title: `The Council meets in ${turns(v.next_council - v.turn)}`, text: `${v.majority}% of the votes wins the throne. Friends vote for us, so this is the time for treaties and gifts.`, act: { label: 'Diplomacy', open: { screen: 'diplomacy' } } });

  const spots = v.stars.map((s, i) => [s, i]).filter(([s]) => s.can_settle && s.owner === NONE && s.reach <= v.fuel), aimed = new Set(own.filter(f => has(f, 'Colony') && f.dest !== SPACE).map(f => f.dest)), open = spots.filter(([, i]) => !aimed.has(i)), worth = ([s], from) => s.size * s.rich * s.relic / (3 + far(s, from));
  const arks = own.filter(f => has(f, 'Colony') && idle(f)), ready = arks.find(f => v.stars[f.at].can_settle), k = v.designs.findIndex(d => d.active && d.special === 'Colony');
  if (ready) out.push({ id: `settle${ready.at}`, star: ready.at, level: 2, order: 2, title: `Our colony ship is in orbit at ${v.stars[ready.at].name}`, text: 'The landers are ready to go down.', act: { label: 'Found a colony', settle: ready.at } });
  else if (arks.length && open.length) { const f = arks[0], best = open.slice().sort((a, b) => worth(b, f) - worth(a, f))[0]; out.push({ id: `ark${f.id}`, star: best[1], level: 2, order: 3, title: 'A colony ship is waiting for orders', text: `${best[0].name} has room for ${Math.round(best[0].size)} million, and we can live there.`, act: { label: `Send it to ${best[0].name}`, order: { Move: { fleet: f.id, ships: f.ships.map((n, j) => n && v.designs[j].special === 'Colony' ? 1 : 0), dest: best[1] } }, done: `The colony ship is bound for ${best[0].name}.` } }); }
  else if (open.length && !arks.length && k >= 0 && !mine.some(([s]) => s.mine.build === k && s.mine.alloc[0])) { const best = open.slice().sort((a, b) => worth(b, b[0]) - worth(a, a[0]))[0], yard = mine.slice().sort((a, b) => b[0].mine.net * b[0].rich - a[0].mine.net * a[0].rich)[0]; if (yard) out.push({ id: `more${best[1]}`, star: best[1], level: 1, order: 10, title: `${best[0].name} is free to settle`, text: `No colony ship is being built. ${yard[0].name} is our best yard.`, act: { label: `Build one at ${yard[0].name}`, yard: yard[1], build: k, done: `${yard[0].name} is building a colony ship.` } }); }

  const blind = v.fields.findIndex(f => f.aim === SPACE && f.options.length > 1); if (blind >= 0) out.push({ id: `aim${blind}`, level: 1, order: 8, title: 'A research team has no project', text: 'Choose one, or they will pick for themselves when the turn ends.', act: { label: 'Choose', open: { screen: 'research' } } });
  const scout = own.find(f => has(f, 'Tanks') && idle(f) && !f.armed), dark = scout && v.stars.map((s, i) => [s, i]).filter(([s]) => !s.known && s.reach <= v.fuel + 3 && !own.some(f => f.dest !== SPACE && v.stars[f.dest] === s)).sort((a, b) => far(a[0], scout) - far(b[0], scout))[0];
  if (dark) out.push({ id: `scout${scout.id}-${scout.at}`, star: dark[1], level: 1, order: 9, title: 'A scout is waiting for orders', text: 'There is an uncharted star within its range.', act: { label: 'Explore it', order: { Move: { fleet: scout.id, ships: scout.ships.map((n, j) => v.designs[j].special === 'Tanks' ? n : 0), dest: dark[1] } }, done: 'The scout is on its way.' } });
  const guns = v.designs.filter(d => d.active && d.power > 0 && !d.prize), lag = d => (v.lv[5] - d.armor) * 1.5 + (v.lv[8] - d.shield) + (v.lv[0] - d.comp) * .7;
  if (guns.length && Math.min(...guns.map(lag)) >= 2.5) out.push({ id: `old${v.lv[5]}${v.lv[8]}${v.lv[0]}`, level: 1, order: 20, title: 'Our warships are out of date', text: 'We know better armour, shields or targeting than any of our designs carry.', act: { label: 'Design a new one', open: { screen: 'yard' } } });
  if (R && v.bank >= 150 && v.bank > v.output * .8) { const y = mine.filter(([s]) => s.mine.alloc[0] >= 20).sort((a, b) => b[0].mine.net - a[0].mine.net)[0]; if (y) out.push({ id: 'bank', star: y[1], level: 1, order: 22, title: `${Math.floor(v.bank)} credits are lying idle`, text: `They could rush ${v.designs[y[0].mine.build].name} at ${y[0].name}, or buy goodwill.` }); }
  return out.sort((a, b) => b.level - a.level || a.order - b.order);
}

/** What stands between us and a colony on star `i`: a checklist of `{ ok, text, act }`. */
export function hurdles(v, R, i) {
  const s = v.stars[i], b = R.biomes[s.biome], list = []; if (!s.size || b.hostile > 9) return list;
  const T = R.techs.map((t, k) => [t, k]).filter(([t]) => t.eff === 'Env' && t.val >= b.hostile).sort((a, b) => a[0].val - b[0].val);
  if (b.hostile) {
    const got = v.lv[12] >= b.hostile, reach = T.filter(([, k]) => v.tree[k]), pick = reach[0] || T[0];
    if (got) list.push({ ok: true, text: `We can live on ${b.name.toLowerCase()} worlds` });
    else if (reach.length) {
      const [t, k] = pick, f = v.fields[t.field], now = f.aim === k, can = f.options.includes(k);
      list.push({ ok: false, text: `<b>${t.name}</b>, Planetology level ${t.level}. ${now ? `Being researched: ${Math.floor(Math.min(1, f.points / f.price) * 100)}%.` : can ? 'We can research it now.' : 'It opens after earlier Planetology projects.'}`, act: can && !now ? { label: 'Research it', order: { Aim: { field: t.field, tech: k } }, done: `Our planetologists are working on ${t.name}.` } : null });
    } else {
      const who = v.empires.filter((e, o) => o !== v.me && e.met && e.alive && T.some(([, k]) => e.theirs.includes(k))).map(e => e.name);
      list.push({ ok: false, text: `<b>${pick[0].name}</b>. Our race cannot discover it. ${who.length ? `${who.join(' and ')} ${who.length > 1 ? 'know' : 'knows'} it: trade for it, steal it or capture a world.` : 'Trade for it, steal it or capture it from a race that can.'}`, who: who.length ? v.empires.findIndex(e => e.name === who[0]) : null });
    }
  }
  const far_ = s.reach > v.fuel; list.push({ ok: !far_, text: far_ ? `${s.reach.toFixed(1)} parsecs away, and our range is ${v.fuel}. Research propulsion or settle closer worlds.` : `In range: ${s.reach.toFixed(1)} of ${v.fuel} parsecs` });
  if (s.guard) list.push({ ok: false, text: `${['', 'The Warden', 'The corsairs', 'The leviathan'][s.guard]} must be destroyed first` });
  const ark = v.fleets.some(f => f.owner === v.me && f.ships.some((n, k) => n && v.designs[k].special === 'Colony')); list.push({ ok: ark, text: ark ? 'We have a colony ship' : 'Build a colony ship' });
  return list;
}
