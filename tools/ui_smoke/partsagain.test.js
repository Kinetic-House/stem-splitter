// A review round that asks only parts (Andy 07:25 UTC Dec 29: check the parts he set, with the rule for each part shown).
// No change writes nothing; a change saves the parts and nothing else, a set song stays set.
// Usage: node tools/ui_smoke/partsagain.test.js http://localhost:8770/ [shots dir]   (seed_partsagain.py first)
const { chromium } = require('playwright');
const URL = process.argv[2] || 'http://localhost:8770/', SHOTS = process.argv[3] || '';
(async () => { const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1440, height: 780 }, deviceScaleFactor: SHOTS ? 2 : 1 })).newPage(); const errs = [], posts = []; p.on('pageerror', (e) => errs.push(e.message));
  p.on('request', (r) => { if (r.method() === 'POST') posts.push([r.url().replace(/^.*?\/api/, ''), r.postDataJSON()]); });
  let pass = 0, fail = 0; const ok = (n, c, x) => { if (c) pass++; else fail++; console.log((c ? 'ok   ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(x))); };
  const writes = () => posts.filter(([u]) => /song\/(save|lock|tempo|key|time|parts-save|parts-keep|lane)|train\/(step|finish|skip)/.test(u));
  const look = () => p.evaluate(() => ({ song: S.song, set: isSet(), step: S.tstep, qs: RL.qs.map((q) => q.k), hand: !!S.hand, dirty: !!S.dirty, q: ($('#rlhint .bq') || {}).innerText, rule: ($('#rlhint .brule') || {}).innerText, off: ($('#rlhint .rloff') || {}).innerText || '', btn: ($('#rlhint [data-rl=yes]') || {}).innerText, next: ($('#rlhint [data-rl=yes]') || { getBoundingClientRect: () => ({}) }).getBoundingClientRect().top, line: ($('.tline') || {}).innerText || '' }));
  const mark = (rel) => p.evaluate(async (r) => { const i = await api('/api/song?fast=1&rel=' + encodeURIComponent(r)); return { m: i.mark, w: i.warp && i.warp.markers }; }, rel);
  const enter = async (n) => { for (let i = 0; i < n; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(500); } };
  const opened = (rel) => p.waitForFunction((r) => S.song === r && RL.rel === r && rlQ() && rlQ().k === 'pline', rel, { timeout: 20000 }).catch(() => {});
  await p.goto(URL); await p.evaluate(() => localStorage.clear()); await p.reload(); await p.waitForTimeout(3500);
  await p.click('[data-rp=tests]'); await p.waitForTimeout(1500); await p.evaluate(() => hlHide(true));
  const rels = await p.evaluate(() => testsShownRun().rels), was = []; for (const r of rels) was.push(await mark(r));
  await p.click('#rpgo'); await opened(rels[0]); await p.waitForTimeout(600); const a = await look();
  ok('A1 opens on his own parts, asks nothing else, one stop per part', a.song === rels[0] && a.step === 2 && a.qs.length === 6 && a.qs.every((k) => k === 'pline') && !a.hand && !a.dirty, a);
  ok('A2 the rule for the part is under the question', /^Intro starts here\?/.test(a.q) && /band comes in or real singing starts/.test(a.rule) && !a.off, a);
  ok('A3 the round is named on top', /Your parts, with singing · 1 of 3/.test(a.line), a.line);
  await enter(2); const v = await look(); ok('A4 touching Verses are pointed out, and Next stays where it was', /^Verse 2/.test(v.q) && v.off === 'It touches the Verse before.' && /Verses that touch are one/.test(v.rule) && Math.abs(v.next - a.next) < 1, { v, a });
  if (SHOTS) await p.screenshot({ path: SHOTS + '/partsagain.png' });
  await enter(1); const pr = await look(); ok('A5 a long Pre is fine: the whole build-up', /^Pre/.test(pr.q) && !pr.off && /any length/.test(pr.rule) && Math.abs(pr.next - a.next) < 1, pr);
  await enter(1); const sh = await look(); ok('A5b a part under 4 bars says so, the short opening does not', /only 2 bars/.test(sh.off) && !a.off && Math.abs(sh.next - a.next) < 1, sh);
  const off = await p.evaluate(() => { const at = (...l) => { let b = 0; return l.map(([name, n]) => { const x = { b, name }; b += n * barLen(); return x; }); };
    const end = ['Verse', 8]; return { pre2: partRuleOff(at(['Verse', 8], ['Pre', 2], end), 1), ins2: partRuleOff(at(['Chorus', 8], ['Instrumental', 2], end), 1), pre1: partRuleOff(at(['Verse', 8], ['Pre', 1], end), 1),
      post2: partRuleOff(at(['Chorus', 8], ['Post', 2], end), 1), late: partRuleOff(at(['Chorus', 8], ['Instrumental', 8], ['Post', 4], end), 2), none: partRuleOff(at(['Verse', 8], ['Post', 4], end), 1) }; });
  ok('A5c a Pre or Instrumental may be 2 bars, a Post needs 4 and a Chorus somewhere before it', !off.pre2 && !off.ins2 && /1 bar/.test(off.pre1) && /2 bars/.test(off.post2) && !off.late && /no Chorus/.test(off.none), off);
  await enter(2); await opened(rels[1]); await p.waitForTimeout(800); const c = await look();
  ok('A6 no change: nothing written on the song, the set song comes next with the same stops', c.song === rels[1] && c.set && c.qs.length === 6 && !writes().length, { c, w: writes() });
  await enter(1); await p.keyboard.press('7'); await p.waitForTimeout(400); const r7 = await look();
  ok('A7 a number renames it and the rule follows', /^Instrumental/.test(r7.q) && /No lead singing/.test(r7.rule) && r7.dirty, r7);
  await enter(5); await opened(rels[2]); await p.waitForTimeout(800); const w = writes(), m = await mark(rels[1]);
  ok('A8 one save, of the parts only', w.length === 1 && w[0][0] === '/song/parts-save' && w[0][1].rel === rels[1], w);
  const rest = (x) => { const { parts, ...o } = x.m; return JSON.stringify([o, x.w]); };
  ok('A9 the new name is on the song; Bar 1, warp, Set and the rest are as they were', m.m.parts[1].name === 'Instrumental' && m.m.parts.length === 6 && m.m.locked && rest(m) === rest(was[1]), { now: m.m, was: was[1].m });
  // renamed and back = no change; joining touching Verses drops one stop
  await enter(1); await p.keyboard.press('7'); await p.waitForTimeout(300); await p.keyboard.press('2'); await p.waitForTimeout(300); await enter(5); await p.waitForTimeout(2500);
  const m3 = await mark(rels[2]), n = await p.evaluate(() => S.tests.runs.find((r) => /with singing/.test(r.name)).done.length);
  ok('A10 renamed and back counts as no change; the round is done', writes().length === 1 && JSON.stringify(m3) === JSON.stringify(was[2]) && n === 3, { w: writes(), n });
  ok('A11 no page errors', !errs.length, errs);
  console.log(`${pass}/${pass + fail} parts-again checks passed`); await b.close(); process.exit(fail ? 1 : 0); })();
