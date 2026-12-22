// The one bar editor (app/ui/bars.js): Full's parts and the Drums bar edited the same way, one ⌘Z, saved on Set.
// Usage: node tools/ui_smoke/bars.test.js http://localhost:8771/  (run.sh runs it on the pretend library)
const { chromium } = require('playwright');
const zoomMouse = require('./zoommouse');
const URL = process.argv[2] || 'http://localhost:8771/';
async function open() { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: +(process.env.VW || 1440), height: +(process.env.VH || 780) } })).newPage(); zoomMouse(p);
  const errs = []; p.on('pageerror', (e) => errs.push(e.message)); p.errs = errs;
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  const rel = await p.evaluate(() => (S.lib || [])[0].rel); await p.evaluate((r) => openSong(r), rel); await p.waitForTimeout(2500); return { b, p, rel }; }
let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
(async () => { const { b, p, rel } = await open(); const ev = (f, a) => p.evaluate(f, a); const key = async (k) => { await p.keyboard.press(k); await p.waitForTimeout(200); };
  // ---- Full
  await ev(() => { S.sel = 'part'; S.selPart = partsNow().findIndex((q) => q.b === 16); });
  await key('ArrowRight');
  ok('F1 → moves a part a bar', (await ev(() => partsNow().map((q) => q.b))).includes(20));
  await key('Meta+z'); ok('F2 ⌘Z puts it back', (await ev(() => partsNow().map((q) => q.b))).includes(16));
  await ev(() => { S.sel = 'part'; S.selPart = partsNow().findIndex((q) => q.b === 16); }); await key('Delete');
  ok('F3 Delete leaves a blank', await ev(() => partsNow().find((q) => q.b === 16).name === ''));
  await key('Delete'); ok('F4 Delete again joins it', await ev(() => !partsNow().some((q) => q.b === 16)));
  await key('Meta+z'); await key('Meta+z'); ok('F5 two ⌘Z bring the Chorus back', await ev(() => (partsNow().find((q) => q.b === 16) || {}).name === 'Chorus'));
  await ev(() => { S.cursor = 32; S.sel = 'cursor'; }); await key('5'); ok('F6 a number on Full sets a part at the play line', await ev(() => (partsNow().find((q) => q.b === 32) || {}).name === 'Bridge'), await ev(() => partsNow()));
  { await ev(() => { S.p0 = -4; S.span = 30; draw(); }); await p.waitForTimeout(300);
    const pb = async (b) => ev((b) => { const i = partsNow().findIndex((q) => Math.abs(q.b - b) < 0.01), el = document.querySelector(`#partsband .pt[data-pi="${i}"]>b`), r = el.getBoundingClientRect(); return { x: r.left, y: r.top + r.height / 2, w: r.width }; }, b);
    const bx = (b) => ev((b) => { const h = $('#partsband'), r = h.getBoundingClientRect(); return r.left + beatToX(b, r.width); }, b);
    let r = await pb(16); const pe = await ev(() => { const e = [...document.querySelectorAll('#partsband .pedge')].find((x) => partsNow()[+x.dataset.pi].b === 16).getBoundingClientRect(); return { x: e.left + e.width / 2, y: e.top + e.height / 2 }; });
    await p.mouse.move(pe.x, pe.y); await p.mouse.down(); await p.mouse.move(await bx(20), pe.y, { steps: 6 }); await p.mouse.up(); await p.waitForTimeout(300);
    ok('F7 dragging a part\'s edge moves its start', await ev(() => (partsNow().find((q) => Math.abs(q.b - 20) < 0.01) || {}).name === 'Chorus'), await ev(() => partsNow()));
    await ev(() => barSwap(BAR_FUL, 20, 0, false));
    ok('F8 dragging a part onto another swaps them', await ev(() => partsNow().find((q) => q.b === 0).name === 'Chorus' && partsNow().find((q) => Math.abs(q.b - 20) < 0.01).name === 'Pre'), await ev(() => partsNow()));
    await key('Meta+z'); await key('Meta+z'); }
  { const txt = await ev(() => barMenuItems(BAR_FUL, 20).filter(Boolean).map((x) => x[0].replace(/<[^>]+>/g, '')).join('|'));
    ok('U1 Full\'s right-click menu: names with keys, new / move / remove', /^Chorus 1\|/.test(txt) && /Rename…⌘R/.test(txt) && /Chorus4/.test(txt) && /Start a new part here/.test(txt) && /Move the start here/.test(txt) && /Remove Chorus 1/.test(txt), txt); }
  { await ev(() => { const h = $('#partsband'), r = h.getBoundingClientRect(); h.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: (r.left + beatToX(21, r.width)) * UIZ.z, clientY: (r.top + 10) * UIZ.z })); });
    const t = await ev(() => ({ open: $('#renbox').style.display === 'block', focus: document.activeElement === $('#renbox input'), rows: [...document.querySelectorAll('#renbox .rl button')].length, extra: document.querySelectorAll('#renbox .ac, #ctx button').length && $('#ctx').style.display === 'block', parts: partsNow().map((q) => [q.b, q.name]) }));
    ok('U3 right-click opens the same type box as ⌘R, only the types', t.open && t.focus && t.rows >= 7 && !t.extra, t);
    await p.keyboard.type('bri'); await key('Enter');
    const pb = t.parts.filter((q) => q[0] <= 21).pop()[0];
    ok('U4 typing "bri" + Enter makes that part a Bridge', await ev((pb) => (partsNow().find((q) => Math.abs(q.b - pb) < 0.01) || {}).name === 'Bridge', pb), await ev(() => partsNow()));
    await key('Meta+z'); }
  // ---- Drums bar
  await ev(() => pickClip('drm')); await p.waitForTimeout(2500);
  const NAMES = ['Rock', 'Motown', 'Funk', 'Four on the floor', 'Hip-hop', 'Half-time', 'Shuffle', 'Two-step', 'Reggae', 'Reggaeton', 'Breakbeat', 'Half-time shuffle', 'Swing', 'Train beat', 'Second line', 'Bossa nova', 'Samba', 'Cuban', 'Afrobeat'];
  await ev(([rel, NAMES]) => { const bl = [{ b0: 0, b1: 16, name: 'Rock', letter: 'A', label: 'Rock A', by: 'app', twin: 0, guesses: ['Rock', 'Motown', 'Funk'] }, { b0: 16, b1: 40, name: 'Funk', letter: 'A', label: 'Funk A', by: 'app', twin: 1, guesses: ['Funk', 'Breakbeat', 'Rock'] }];
    sbPut('drm', rel, { blocks: bl, scan: bl, names: NAMES, cuts: null }); }, [rel, NAMES]);
  ok('D0 right-click lists every rhythm: Scan\'s closest, then the sampling essentials, then the rest', await ev((NAMES) => { const r = sbRanked('drm', 20); return r.length === 19 && r.slice(0, 12).join() === 'Funk,Breakbeat,Rock,Shuffle,Swing,Half-time,Half-time shuffle,Four on the floor,Two-step,Hip-hop,Motown,Reggae' && NAMES.every((n) => r.includes(n)); }, NAMES));
  const u0 = await ev(() => S.undo.length);
  await ev(() => sbPick('drm', 16)); await key('ArrowRight');
  let st = await ev(() => ({ cuts: (S.edit.lane_cuts || {}).drm, blocks: stemBarData('drm').map((x) => [x.b0, x.b1, x.label]), dirty: S.dirty, ch: changeList() }));
  ok('D1 → moves the drum start, unsaved', st.cuts && st.cuts.some((c) => c.b === 20 && c.n === 'Funk') && st.dirty, st);
  ok('D2 the bar draws it', JSON.stringify(st.blocks) === JSON.stringify([[0, 20, 'Rock A'], [20, 40, 'Funk A']]), st.blocks);
  ok('D3 the save icon lists it', st.ch.includes('Drums bar changed'), st.ch);
  await key('Meta+z'); st = await ev(() => ({ ec: sbEditCuts('drm'), blocks: stemBarData('drm').map((x) => [x.b0, x.label]) }));
  ok('D4 ⌘Z on the Drums bar uses the same history', st.ec === undefined && st.blocks[1][0] === 16, st);
  await key('Meta+Shift+z'); ok('D5 ⇧⌘Z redoes it', await ev(() => stemBarData('drm')[1].b0 === 20));
  await ev(() => sbPick('drm', 20)); await key('Delete'); ok('D6 Delete leaves a blank', await ev(() => stemBarData('drm').length === 1 && sbCuts('drm').some((c) => c.b === 20 && !c.n)), await ev(() => sbCuts('drm')));
  await key('Delete'); ok('D7 Delete again joins it', await ev(() => !sbCuts('drm').some((c) => c.b === 20)), await ev(() => sbCuts('drm')));
  await ev(() => { S.cursor = 0; S.sel = 'cursor'; }); await key('3'); ok('D8 3 names the block at the play line Funk', await ev(() => stemBarData('drm')[0].name === 'Funk'), await ev(() => stemBarData('drm')));
  ok('D9 …and every same groove changes too / parts untouched', await ev(() => !partsNow().some((q) => q.b === 0 && q.name === 'Breakbeat')));
  await ev(() => { S.cursor = 8; S.sel = 'cursor'; }); await key('2'); ok('D10 2 starts a Motown block at the play line', await ev(() => stemBarData('drm').some((x) => x.b0 === 8 && x.name === 'Motown')), await ev(() => stemBarData('drm')));
  await ev(() => { const r = $('#partsband').getBoundingClientRect(); barNameRow(barStem('drm'), 8, r.left + 300, r.bottom); });
  ok('D11 the name row shows 1-9', await ev(() => [...document.querySelectorAll('#namerow .nk')].map((x) => x.textContent).join('') === '123456789'));
  await key('4'); ok('D12 a number in the open name row picks it', await ev(() => stemBarData('drm').some((x) => x.b0 === 8 && x.name === 'Four on the floor')));
  // ---- Set saves the stem starts
  const before = await ev(() => JSON.stringify(sbCuts('drm')));
  await ev(() => setSong()); await p.waitForTimeout(2500);
  const r = await ev((rel) => api('/api/song/lane', { rel, stem: 'drm' }), rel);
  ok('S1 Set writes the drum starts', JSON.stringify((r.cuts || []).map((c) => [c.b, c.n])) === JSON.stringify(JSON.parse(before).map((c) => [c.b, c.n])), { r: r.cuts, before });
  ok('S2 after Set nothing is unsaved', await ev(() => !S.dirty && sbEditCuts('drm') === undefined));
  ok('S3 the bar shows the saved starts', await ev(() => stemBarData('drm').some((x) => x.b0 === 8 && x.name === 'Four on the floor')));
  // ---- Back to Scan's + Revert
  await ev(() => { barUndoMark(); sbEdit('drm', null); }); ok('R1 back to Scan\'s shows Scan\'s blocks before Set', await ev(() => sbEditCuts('drm') === null));
  { const txt = await ev(() => barMenuItems(barStem('drm'), 9).filter(Boolean).map((x) => x[0].replace(/<[^>]+>/g, '')).join('|'));
    ok('U2 the Drums bar gets the same menu, its own names and letter', /Scan/.test(txt) && /Shuffle/.test(txt) && /More…/.test(txt) && /Different beat/.test(txt) && /Start a new groove here/.test(txt) && /Remove /.test(txt), txt); }
  { await ev(() => pickClip('drm')); await p.waitForTimeout(300); const kb = await ev(() => stemBarData('drm')[1].b0); await ev((kb) => sbPick('drm', kb), kb); await key('Meta+r');
    ok('K1 ⌘R on a picked block opens the rename box (and the page stays)', await ev(() => $('#renbox').style.display === 'block' && document.activeElement === $('#renbox input')));
    ok('K3 the rename box sits on screen, under the bar\'s labels', await ev(() => { const r = $('#renbox').getBoundingClientRect(), h = $('#partsband').getBoundingClientRect(); return r.bottom <= innerHeight && r.top >= h.top && r.top < h.top + 80; }), await ev(() => [$('#renbox').getBoundingClientRect().top, innerHeight]));
    await p.keyboard.type('half'); await key('Enter');
    ok('K2 typing filters, Enter renames', await ev((kb) => stemBarData('drm').some((x) => x.b0 === kb && x.name === 'Half-time'), kb), await ev(() => stemBarData('drm')));
    await ev((kb) => sbPick('drm', kb), kb); await key('Meta+r'); await p.keyboard.type('funk b');
    const lit = await ev(() => ($('#renbox .rl button.hi') || {}).textContent || ''); await key('Enter');
    ok('K7 typing "Funk B" shows and sets the groove with its letter', /^Funk B/.test(lit) && await ev((kb) => stemBarData('drm').some((x) => x.b0 === kb && x.name === 'Funk' && x.letter === 'B'), kb), [lit, await ev(() => stemBarData('drm').map((x) => [x.b0, x.label]))]);
    await key('Meta+z');
    await ev(() => { S.sel = 'cursor'; S.sbPick = null; S.selRange = [24, 32]; draw(); }); await key('Meta+r'); await p.keyboard.type('shu'); await key('Enter');
    ok('K6 on Drums too: a selection + ⌘R makes that stretch the groove typed', await ev(() => { const d = stemBarData('drm'); return d.some((x) => x.b0 === 24 && x.b1 === 32 && x.name === 'Shuffle') && d.some((x) => x.b0 === 32); }), await ev(() => stemBarData('drm').map((x) => [x.b0, x.b1, x.name])));
    await key('Meta+z'); await ev(() => { S.sel = 'cursor'; S.sbPick = null; S.selRange = null; }); }
  { await ev(() => { pickClip('ful'); const ps = partsNow(); S.edit.parts = ps.map((q, i) => (i === 2 ? { ...q, name: 'Bridge', by: 'app' } : q)); S.sel = 'part'; S.selPart = 2; draw(); }); await key('Meta+r');
    const lst = await ev(() => [...document.querySelectorAll('#renbox .rl button')].map((x) => x.textContent));
    ok('K4 Full ⌘R lists Scan\'s guess first, then what usually comes next', /^Bridge\s*Scan/.test(lst[0] || '') && lst.length >= 7, lst);
    await key('Escape'); await ev(() => { S.sel = 'cursor'; S.selPart = null; }); }
  { const ends = await ev(() => { const ps = partsNow(), last = ps[ps.length - 1].b; S.sel = 'cursor'; S.selPart = null; S.selRange = [last - 8, last - 4]; draw(); return [last - 8, last - 4]; });
    await key('Meta+r'); const open = await ev(() => $('#renbox').style.display === 'block'); await p.keyboard.type('bri'); await key('Enter');
    ok('K5 a waveform selection + ⌘R: what you type becomes that stretch', open && await ev((e) => { const ps = partsNow(); return (ps.find((q) => Math.abs(q.b - e[0]) < 0.01) || {}).name === 'Bridge' && ps.some((q) => Math.abs(q.b - e[1]) < 0.01); }, ends), await ev(() => partsNow()));
    await key('Meta+z'); }
  // ---- mouse on the Drums bar: drag an edge, double-click
  await ev(() => { pickClip('drm'); S.edit = {}; S.dirty = false; S.p0 = -4; S.span = 30; draw(); }); await p.waitForTimeout(300);
  const box = async (b0) => ev((b0) => { const i = stemBarData('drm').findIndex((x) => Math.abs(x.b0 - b0) < 1e-3), el = document.querySelector(`#partsband .sb[data-i="${i}"]`); const r = el.getBoundingClientRect(); return { x: r.left, y: r.top + r.height / 2, w: r.width }; }, b0);
  const bx = (b) => ev((b) => { const h = $('#partsband'), r = h.getBoundingClientRect(); return r.left + beatToX(b, r.width); }, b);
  let r0 = await box(8); await p.mouse.move(r0.x + 2, r0.y); await p.mouse.down(); await p.mouse.move(await bx(12), r0.y, { steps: 6 }); await p.mouse.up(); await p.waitForTimeout(300);
  ok('M1 dragging a drum block\'s edge moves its start', await ev(() => stemBarData('drm').some((x) => Math.abs(x.b0 - 12) < 0.01)), await ev(() => stemBarData('drm').map((x) => x.b0)));
  const xd = await bx(24.2); await p.mouse.click(xd, r0.y); await p.waitForTimeout(80); await p.mouse.click(xd, r0.y); await p.waitForTimeout(400);
  ok('M2 double-click starts a new drum block and opens the name row', await ev(() => stemBarData('drm').some((x) => Math.abs(x.b0 - 24) < 0.01) && $('#namerow').style.display === 'flex'), await ev(() => stemBarData('drm').map((x) => x.b0)));
  await key('Escape');
  // ---- in Check, a step's save keeps them as a draft
  await ev(() => sbPick('drm', 24)); await key('ArrowRight');
  await ev(() => saveSong(true, false, false, true)); await p.waitForTimeout(1500);
  const rd = await ev((rel) => api('/api/song/lane', { rel, stem: 'drm' }), rel);
  ok('C1 a draft save keeps the drum starts as a draft', rd.draft && (rd.cuts || []).some((c) => c.b === 28), rd);
  // ---- naming one block fills every block Scan heard playing the same beat, never one he named (Andy 19:56 Dec 17)
  await ev(([rel, NAMES]) => { S.edit = {}; S.dirty = false; const bl = [0, 8, 16, 24].map((b0, i) => ({ b0, b1: b0 + 8, name: i === 1 ? 'Funk' : 'Rock', letter: 'A', label: (i === 1 ? 'Funk' : 'Rock') + ' A', by: i === 3 ? 'andy' : 'app', twin: i === 1 ? 1 : 0 }));
    bl[2].name = 'Shuffle'; bl[2].label = 'Shuffle A'; sbPut('drm', rel, { blocks: bl, scan: bl, names: NAMES, cuts: null }); draw(); }, [rel, NAMES]);
  await ev(() => sbRename('drm', 0, 'Motown'));
  const tw = await ev(() => stemBarData('drm').map((x) => x.name));
  ok('T1 one rhythm set fills the same beat elsewhere (not his own, not a different beat)', JSON.stringify(tw) === JSON.stringify(['Motown', 'Funk', 'Motown', 'Rock']), tw);
  // ---- Tonal bar: chord fixing is the same type box (Andy 23:25 UTC Dec 17) and his chords become the parts' chords
  await ev((rel) => { S.edit = {}; S.dirty = false; pickClip('ton'); S.info.key = 'C'; S.chords = null;
    const bl = [{ b0: 0, b1: 8, chord: 'Am7', guesses: ['Am7', 'C', 'Am'], by: 'app', app: 'Am7' }, { b0: 8, b1: 16, chord: 'F', guesses: ['F', 'Dm'], by: 'app', app: 'F' }];
    sbPut('ton', rel, { blocks: bl, scan: bl, cuts: null }); S.p0 = -4; S.span = 30; draw(); }, rel); await p.waitForTimeout(300);
  { const at = await ev(() => { const i = stemBarData('ton').findIndex((x) => x.b0 === 0), r = document.querySelector(`#partsband .sb[data-i="${i}"]`).getBoundingClientRect(); return { x: r.left + 10, y: r.top + r.height / 2 }; });
    await p.mouse.click(at.x, at.y, { button: 'right' }); await p.waitForTimeout(250);
    const lst = await ev(() => [...document.querySelectorAll('#renbox .rl button')].map((x) => x.textContent));
    ok('C1 right-click a chord: the type box, Scan\'s chord first, then the song key\'s chords', /^Am7\s*Scan/.test(lst[0] || '') && lst.includes('G') && lst.includes('Em'), lst);
    await p.keyboard.type('a'); const lit = await ev(() => ($('#renbox .rl button.hi') || {}).textContent || ''); await key('Enter');
    ok('C2 typing "a" offers plain A first, Enter sets it', /^A$/.test(lit.trim()) && await ev(() => stemBarData('ton')[0].chord === 'A'), [lit, await ev(() => stemBarData('ton').map((x) => [x.b0, x.chord]))]);
    await ev(() => sbPick('ton', 8)); await key('Meta+r'); await p.keyboard.type('bbm7'); await key('Enter');
    ok('C3 ⌘R + any chord typed (spelled with sharps like the app)', await ev(() => stemBarData('ton').some((x) => x.b0 === 8 && x.chord === 'A#m7')), await ev(() => stemBarData('ton').map((x) => [x.b0, x.chord])));
    await ev(() => sbPick('ton', 8)); await key('Meta+r'); await p.keyboard.type('xyz');
    ok('C4 junk is not a chord', await ev(() => /Not a chord/.test($('#renbox .rl').textContent)));
    await key('Escape');
    await ev(() => setSong()); await p.waitForTimeout(2500);
    const sc = await ev((rel) => api('/api/song/chords', { rel }), rel);
    const p0 = (sc.parts || []).filter((q) => q.b <= 0.01).pop() || {};
    ok('C5 after Set the parts read his Tonal chords (tags too)', p0.by === 'andy' && (p0.heard || []).join(' ').startsWith('A A#m7'), sc.parts);
    ok('C6 the page reloads the parts\' chords', await ev(() => !!(S.chords && S.chords.parts && S.chords.parts.some((q) => q.by === 'andy'))));
  }
  { await ev(() => { S.p0 = -4; S.span = 40; setRulerTime(true); }); await p.waitForTimeout(300);  // Andy 13:10 Dec 19: the ruler in minutes and seconds
    const r = await ev(() => ({ txt: [...document.querySelectorAll('#ruler > span:not(.bar1)')].map((e) => e.textContent), b1: !!document.querySelector('#ruler [data-b1]'), corner: document.querySelector('#stemhd [data-b="ruler"]').textContent, keep: localStorage.getItem('rulerTime') }));
    ok('R1 the ruler shows m:ss, keeps Bar 1\'s box, corner says Time, remembered', r.txt.length > 1 && r.txt.every((t) => /^\d+:\d\d(\.\d+)?$/.test(t)) && r.b1 && r.corner === 'Time' && r.keep === '1', r);
    await ev(() => document.querySelector('#stemhd [data-b="ruler"]').click()); await p.waitForTimeout(200);
    ok('R2 clicking the corner goes back to bars', await ev(() => !rulerTime() && [...document.querySelectorAll('#ruler > span:not(.bar1)')].every((e) => !/:/.test(e.textContent)) && document.querySelector('#stemhd [data-b="ruler"]').textContent === 'Bars')); }
  ok('G1 no page errors', !p.errs.length, p.errs);
  console.log(`${pass}/${pass + fail} bar editor checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
