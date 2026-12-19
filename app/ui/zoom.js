// Big-screen scaling (Andy 2026-12-18, thread "Fit tests and screenshots to both screens"): the layout is drawn for a 1440x780
// window (his M1). On a bigger window the whole page is scaled up a little with CSS zoom (a third of the extra size, so 2560x1440 gets 1.25x) so it feels the same, not small and empty.
// Chromium's CSS zoom leaves innerWidth, mouse positions and getBoundingClientRect() in real screen pixels, while left/top/width
// are in zoomed pixels, so the code that places menus and reads the mouse would be off. This file makes all of those report
// zoomed pixels, as if the window were just smaller. Loaded first. Below 10% extra, nothing changes (1512x820 stays as it was).
const UIZ = { z: 1, W: 1440, H: 780, raw: { w: () => innerWidth, h: () => innerHeight } };
(function () {
  const wDesc = Object.getOwnPropertyDescriptor(window, 'innerWidth'), hDesc = Object.getOwnPropertyDescriptor(window, 'innerHeight'), dDesc = Object.getOwnPropertyDescriptor(window, 'devicePixelRatio');
  const rw = () => wDesc.get ? wDesc.get.call(window) : wDesc.value, rh = () => hDesc.get ? hDesc.get.call(window) : hDesc.value, rd = () => dDesc.get ? dDesc.get.call(window) : dDesc.value;
  UIZ.raw = { w: rw, h: rh, d: rd };
  Object.defineProperty(window, 'innerWidth', { configurable: true, get: () => rw() / UIZ.z });
  Object.defineProperty(window, 'innerHeight', { configurable: true, get: () => rh() / UIZ.z });
  Object.defineProperty(window, 'devicePixelRatio', { configurable: true, get: () => rd() * UIZ.z });  // canvases stay sharp
  const ebr = Element.prototype.getBoundingClientRect;
  Element.prototype.getBoundingClientRect = function () { const r = ebr.call(this), z = UIZ.z; return z === 1 ? r : new DOMRect(r.x / z, r.y / z, r.width / z, r.height / z); };
  for (const k of ['clientX', 'clientY', 'pageX', 'pageY', 'x', 'y']) { const d = Object.getOwnPropertyDescriptor(MouseEvent.prototype, k); if (d && d.get) Object.defineProperty(MouseEvent.prototype, k, { configurable: true, get() { return d.get.call(this) / UIZ.z; } }); }
  for (const k of ['elementFromPoint', 'elementsFromPoint']) { const f = Document.prototype[k]; Document.prototype[k] = function (x, y) { return f.call(this, x * UIZ.z, y * UIZ.z); }; }
  // only a third of the extra room becomes zoom: 2560x1440 = 1.25 (Andy 23:19 Dec 18, 1.8 was too big)
  UIZ.fit = function () { const raw = Math.min(rw() / UIZ.W, rh() / UIZ.H), z = raw < 1.1 ? 1 : Math.min(1.5, Math.round((1 + (raw - 1) * 0.32) * 20) / 20); if (z !== UIZ.z) { UIZ.z = z; document.documentElement.style.zoom = z === 1 ? '' : String(z); } return z; };
  UIZ.fit(); addEventListener('resize', UIZ.fit, true);
})();
