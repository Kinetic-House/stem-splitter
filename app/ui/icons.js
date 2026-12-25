/* One icon set for the whole app, drawn in Ableton Live's style (Andy 2026-12-17, thread "Use Live's icons in the app"):
   thin 1.5 px lines, square ends and corners, mostly straight lines on a 24 px grid. Our own drawings made to sit
   beside Live 13; no Ableton artwork is copied. DESIGN.md §4. ic(name) gives the <svg>; play / stop / record are filled. */
const IC_ATTR = 'stroke="currentColor" stroke-width="1.5" stroke-linecap="square" stroke-linejoin="miter"';
const IC = {
  vol: '<path d="M3 9h4l5-4v14l-5-4H3z" /><path d="M15.5 9.5a3.5 3.5 0 0 1 0 5M18 7a7 7 0 0 1 0 10" />',
  mute: '<path d="M3 9h4l5-4v14l-5-4H3z" /><path d="m16 10 4 4M20 10l-4 4" />',
  met: '<circle cx="7" cy="12" r="3.5" fill="currentColor" /><circle cx="17" cy="12" r="3.5" />',  // two dots like Live's metronome button (Andy 2026-12-17, kept)
  play: '<path d="M6 4v16l14-8z" />',
  stop: '<path d="M5 5h14v14H5z" />',
  pause: '<path d="M6 5h4v14H6zM14 5h4v14h-4z" />',  /* a song list row's ▶ while that song plays (Andy 02:16 Dec 24) */
  bulb: '<path d="M9 16v-2.5C7.2 12.4 6 10.4 6 8.5a6 6 0 0 1 12 0c0 1.9-1.2 3.9-3 5V16z" /><path d="M9 19h6M10 22h4" />',
  fold: '<path d="M3 5h7l2 2h9v12H3z" /><path d="M3 9h18" />',  // Live's browser folder
  padsin: '<path d="M3 4h18v16H3zM9 4v16" /><path d="m16 9-3 3 3 3" />',  // fold the pads away (Andy 2026-12-21)
  padsout: '<path d="M3 4h18v16H3zM9 4v16" /><path d="m13 9 3 3-3 3" />',  // bring the pads back
  home: '<path d="M4 20V10l8-6 8 6v10z" /><path d="M10 20v-6h4v6" />',
  tests: '<path d="M9 3v6l-5 11h16l-5-11V3" /><path d="M8 3h8M6.5 15h11" />',  // squared flask (Andy: not a tick box, ticks mean Check)
  dl: '<path d="M12 3v12" /><path d="m7 10 5 5 5-5" /><path d="M4 15v5h16v-5" />',  // Downloads tab: arrow into a tray, the mirror of Exports (Andy Dec 24)
  lib: '<path d="M4 4v16M8.5 4v16M13 4v16" /><path d="m16.5 5 4 15" />',  // Library tab: records on a shelf, one leaning (Andy Dec 24)
  exp: '<path d="M12 3v12" /><path d="m7 8 5-5 5 5" /><path d="M4 15v5h16v-5" />',  // square up-arrow (Andy 05:55)
  eye: '<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12z" /><circle cx="12" cy="12" r="2.5" />',
  clock: '<circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" />',
  save: '<path d="M12 4v11" /><path d="m7 10 5 5 5-5" /><path d="M5 20h14" />',  // Set: a line icon, no box (Andy 17:36 Dec 17; was a floppy): arrow down onto a line, grey = not set, yellow = set
  alert: '<circle cx="12" cy="12" r="9" /><path d="M12 7.5v5.5M12 16v.5" />',
  ful: '<path d="M3 5h18v14H3z" /><path d="M7 10v4M9.5 8v8M12 11v2M14.5 7v10M17 10v4" />',  // audio clip
  drm: '<ellipse cx="12" cy="8" rx="8" ry="3" /><path d="M4 8v8M20 8v8" /><path d="M4 16a8 3 0 0 0 16 0" />',  // snare drum
  ton: '<path d="M3 5h18v14H3z" /><path d="M7.5 13v6M12 13v6M16.5 13v6" /><path d="M6 5h3v8H6zM10.5 5h3v8h-3zM15 5h3v8h-3z" fill="currentColor" stroke="none" />',  // piano keys (Andy 05:51)
  vox: '<rect x="9" y="3" width="6" height="11" rx="3" /><path d="M6 10v1a6 6 0 0 0 12 0v-1M12 17v4M9 21h6" />',  // mic
  brain: '<path d="M12 5v14" /><path d="M12 5a3 3 0 0 0-6 1 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 6 3M12 5a3 3 0 0 1 6 1 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-6 3" />',
  gear: '<circle cx="12" cy="12" r="3" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1" /><circle cx="12" cy="12" r="7" />',
  pencil: '<path d="M16 4 20 8 9 19H5v-4z" /><path d="m13.5 6.5 4 4" />',
  flag: '<path d="M5 21V4" /><path d="M5 4h13l-3 4.5 3 4.5H5" />',
  redo: '<path d="M20 12a8 8 0 1 1-2.3-5.7L20 8.5" /><path d="M20 3.5v5h-5" />',
  star: '<path d="m12 3 2.7 5.7 6.3.8-4.6 4.3 1.2 6.2L12 17l-5.6 3 1.2-6.2L3 9.5l6.3-.8z" />',
  history: '<path d="M4 12a8 8 0 1 0 2.3-5.7L4 8.5" /><path d="M4 3.5v5h5" /><path d="M12 8v4l3 2" />',
  warn: '<path d="M12 3 2 20h20z" /><path d="M12 9.5V14M12 17v.5" />',
  info: '<circle cx="12" cy="12" r="9" /><path d="M12 11v5.5M12 7.5V8" />',
  x: '<path d="M6 6l12 12M18 6 6 18" />',
  more: '<path d="M5 11.5h1v1H5zM11.5 11.5h1v1h-1zM18 11.5h1v1h-1z" />',
  right: '<path d="m9 6 6 6-6 6" />',
  down: '<path d="m6 9 6 6 6-6" />',
  left: '<path d="m15 6-6 6 6 6" />',
  up: '<path d="m6 15 6-6 6 6" />',
  checked: '<path d="M4 4h16v16H4z" /><path d="m8 12 3 3 5-6" />',
  box: '<path d="M4 4h16v16H4z" />',
  check: '<path d="m4.5 12.5 5 5 10-11" />',
  dot: '<circle cx="12" cy="12" r="1" /><circle cx="12" cy="12" r="9" />',
  circle: '<circle cx="12" cy="12" r="9" />',
  search: '<circle cx="10" cy="10" r="6" /><path d="M14.5 14.5 20 20" />',
  record: '<circle cx="12" cy="12" r="8" />',
  xc: '<circle cx="12" cy="12" r="9" /><path d="m9 9 6 6M15 9l-6 6" />',
  pads: '<path d="M4 4h16v16H4zM4 9.33h16M4 14.67h16M9.33 4v16M14.67 4v16" />',
  trash: '<path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7" />',
  scissors: '<circle cx="6" cy="6" r="2.5" /><circle cx="6" cy="18" r="2.5" /><path d="M8 7.5 20 18M8 16.5 20 6" />',
  undo: '<path d="M9 14 4 9l5-5" /><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11" />',
  plus: '<path d="M5 12h14M12 5v14" />',
  filter: '<path d="M3 6h18M7 12h10M10 18h4" />',  // Filters in the search box (Lucide list-filter, Andy 02:06 Dec 25)
  list: '<path d="M4 6h2M9 6h11M4 12h2M9 12h11M4 18h2M9 18h11" />',  // scan results: Live-style list rows, one per step (Andy 17:36 Dec 17)
  wave: '<path d="M3 12h1M7 9v6M10 5v14M13 8v8M16 10v4M19 7v10M21 12h0" />',  // waveform view: Live's clip waveform, open bars, no box (Andy 17:36 Dec 17)
};
IC.lock = IC.save; IC.unlock = IC.save;  // the old padlock names still work: Set is the arrow-onto-line now
const IC_FILL = new Set(['play', 'stop', 'record', 'pause']);
function ic(name, size = 14, cls = '') { const fill = IC_FILL.has(name);
  return `<svg class="ic${cls ? ' ' + cls : ''}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="${fill ? 'currentColor' : 'none'}" ${IC_ATTR} aria-hidden="true">${IC[name] || ''}</svg>`; }
