// The page scales itself up on big windows (app/ui/zoom.js) and reports zoomed pixels, but Playwright's mouse takes real screen pixels.
// zoomMouse(page) makes page.mouse take the page's own pixels, so the tests read the same numbers they click on at every window size.
// Playwright's click and dblclick call move inside, so a flag makes sure a position is scaled only once.
module.exports = function zoomMouse(p) {
  const z = () => p.evaluate(() => (typeof UIZ !== 'undefined' ? UIZ.z : 1)); let inner = false;
  for (const k of ['move', 'click', 'dblclick']) { const f = p.mouse[k].bind(p.mouse);
    p.mouse[k] = async (x, y, o) => { if (inner) return f(x, y, o); const s = await z(); inner = true; try { return await f(x * s, y * s, o); } finally { inner = false; } }; }
};
