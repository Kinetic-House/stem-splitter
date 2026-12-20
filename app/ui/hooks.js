// ---------- Screen hooks: how one screen adds to another's function ----------
// Andy 2026-12-15 22:43 (architecture review idea 3): screens used to change each other by wrapping globals
// (`const x = fn; fn = function () { ... x.apply(...) }`), 34 times in 4 files. The layer order came from load timing
// (Learn's rails wrapped last only because of a setTimeout), and a layer's error was swallowed in its own try/catch.
// Now each hookable function is wrapped ONCE, here, and screens register named, ordered handlers:
//
//   onBefore(fn, who, order, h)  h(...args) runs first; returning { skip: true, value } skips the function
//                                and hands back value (a guard, or a screen taking it over)
//   onFilter(fn, who, order, h)  h(result, ...args) returns the new result (a list filtered, a cell replaced)
//   onAfter(fn, who, order, h)   h(result, ...args) runs after it (for an async function, once it has resolved)
//
// Lower order runs first. The screens use: 10 train.js, 20 process.js, 30 shell.js, 40 rails.js (the old wrap order).
// A handler that throws is logged with its name and the next one still runs. hookList() shows every handler.
const HOOK = {};
function hookable(name) {
  if (HOOK[name]) return HOOK[name];
  const base = globalThis[name]; if (typeof base !== 'function') throw new Error(`hooks: no function ${name} to hook`);
  const h = HOOK[name] = { base, before: [], filter: [], after: [] };
  const err = (who, x) => console.error(`hook ${name} (${who}):`, x);
  globalThis[name] = function (...a) {
    for (const [who, , fn] of h.before) { let v; try { v = fn.apply(this, a); } catch (x) { err(who, x); continue; } if (v && v.skip) return v.value; }
    const fin = (r) => {
      for (const [who, , fn] of h.filter) { try { r = fn.call(this, r, ...a); } catch (x) { err(who, x); } }
      for (const [who, , fn] of h.after) { try { fn.call(this, r, ...a); } catch (x) { err(who, x); } }
      return r; };
    const r = h.base.apply(this, a);
    return r && typeof r.then === 'function' ? r.then(fin) : fin(r);
  };
  return h;
}
function hookAdd(kind, name, who, order, fn) { const L = hookable(name)[kind]; L.push([who, order, fn]); L.sort((p, q) => p[1] - q[1]); }
const onBefore = (name, who, order, fn) => hookAdd('before', name, who, order, fn);
const onFilter = (name, who, order, fn) => hookAdd('filter', name, who, order, fn);
const onAfter = (name, who, order, fn) => hookAdd('after', name, who, order, fn);
function hookList() { return Object.fromEntries(Object.entries(HOOK).map(([k, h]) => [k, ['before', 'filter', 'after'].flatMap((t) => h[t].map(([w, o]) => `${t} ${o} ${w}`))])); }

// ---------- A box that owns the keyboard (Dec 20, one smart Rescan) ----------
// A pop-up with [data-keys] and a ._keys(e) handler gets every key first: no app shortcut fires under it (Enter used
// to reach Check / Set on the open song). Registered here because this file loads before every screen's own keys.
addEventListener('keydown', (e) => { const box = document.querySelector('[data-keys]'); if (!box || typeof box._keys !== 'function') return;
  e.stopImmediatePropagation(); box._keys(e); }, true);
