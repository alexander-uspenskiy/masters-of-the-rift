// Files are fetched once and then kept. A game can stay open for days, and the server may have dropped
// this version's files by the time a picture is first needed.
const kept = new Map(), pics = new Map(), nap = ms => new Promise(r => setTimeout(r, ms));
const EVENTS = ['council', 'contact', 'colony', 'discovery', 'invasion', 'boom', 'derelict', 'leviathan', 'pirates', 'plague', 'riftstorm', 'supernova', 'throneworld', 'victory', 'defeat'];

/** The file as a Blob. A failure is not remembered, so asking again tries again. */
export function file(url) {
  if (!kept.has(url)) { const p = fetch(url).then(r => { if (!r.ok) throw new Error(`${url}: ${r.status}`); return r.blob(); }); p.catch(() => kept.delete(url)); kept.set(url, p); }
  return kept.get(url);
}
/** Address of a picture: the kept copy when there is one. */
export const art = name => pics.get(name) || `assets/art/${name}.jpg`;
/** Fetch every picture in the background, faces first, with a few patient retries. */
export async function keepArt(faces) {
  for (const name of [...faces, ...EVENTS]) for (let k = 0; k < 4 && !pics.has(name); k++) try { pics.set(name, URL.createObjectURL(await file(`assets/art/${name}.jpg`))); } catch { await nap(2000 * (k + 1)); }
}
// A picture that still cannot be had leaves the text alone instead of a broken icon.
addEventListener('error', e => { const i = e.target; if (i?.tagName !== 'IMG') return; const card = i.closest('.card'); if (card) { card.classList.add('bare'); i.remove(); } else i.style.visibility = 'hidden'; }, true);
