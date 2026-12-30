// Browser storage that never throws. Embedded pages may have it blocked or full; then values last until the page closes.
const kept = new Map();
export const store = {
  get(key) { if (kept.has(key)) return kept.get(key); try { return localStorage.getItem(key); } catch { return null; } },
  /** True when the value will survive closing the page. */
  set(key, value) { try { localStorage.setItem(key, value); kept.delete(key); return true; } catch { kept.set(key, value); return false; } },
};
