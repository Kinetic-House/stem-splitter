"""Andy 02:09 + 02:32 Dec 27 ("find the lags in setting a song"; picked all 4 fixes): the waveform summaries are made
in slices (same numbers), the next song is got ready only while nothing plays, clicking a song moves only the
highlight at once, and the server remembers each file's onsets and each stem's envelope."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

UI = Path(__file__).resolve().parents[1] / "app" / "ui"
sys.path.insert(0, str(UI.parents[1] / "tools"))
node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@node
def test_waveform_summaries_in_slices_match_the_old_ones():
    src = (UI / "song.js").read_text()
    fn = src[src.index("let wavSumsQ"):src.index("// Andy 00:33 Dec 15 (card)")]
    js = fn + """
const old = (data, n) => { const B = 256, F = 32, sumOf = (chs) => { const nf = Math.ceil(n / F), fmn = new Float32Array(nf), fmx = new Float32Array(nf);
    for (let i = 0; i < nf; i++) { let lo = 1, hi = -1; const a = i * F, z = Math.min(n, a + F); for (const d of chs) for (let j = a; j < z; j++) { const v = d[j]; if (v < lo) lo = v; if (v > hi) hi = v; } fmn[i] = lo; fmx[i] = hi; }
    const k = B / F, nb = Math.ceil(n / B), mn = new Float32Array(nb), mx = new Float32Array(nb);
    for (let i = 0; i < nb; i++) { let lo = 1, hi = -1; for (let j = i * k, z = Math.min(nf, j + k); j < z; j++) { if (fmn[j] < lo) lo = fmn[j]; if (fmx[j] > hi) hi = fmx[j]; } mn[i] = lo; mx[i] = hi; }
    return { mn, mx, fmn, fmx }; };
  return { all: sumOf(data), per: data.length > 1 ? [sumOf([data[0]]), sumOf([data[1]])] : null }; };
(async () => { const res = [];
  for (const ch of [1, 2, 3]) { const n = 44100 * 30 + 77, data = []; let s = 7;
    for (let c = 0; c < ch; c++) { const d = new Float32Array(n); for (let i = 0; i < n; i++) { s = (s * 1103515245 + 12345) % 2147483648; d[i] = s / 1073741824 - 1; } data.push(d); }
    const o = old(data, n), w = await wavSums(data, n, 32, 256), eq = (x, y) => x.length === y.length && x.every((v, i) => v === y[i]);
    const keys = ['mn', 'mx', 'fmn', 'fmx'];
    res.push(keys.every((k) => eq(o.all[k], w.all[k])) && (ch === 1 ? w.per === null : [0, 1].every((c) => keys.every((k) => eq(o.per[c][k], w.per[c][k]))))); }
  console.log(JSON.stringify(res)); })();"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [True, True, True]


@node
def test_next_song_waits_while_a_song_plays():
    src = (UI / "song.js").read_text()
    fn = src[src.index("async function aheadQuiet"):src.index("const audioKeep = new Set();")]
    js = fn + """
const S = { playing: true, song: 'a' }, t0 = Date.now(), log = [];
aheadQuiet(() => S.song === 'a').then((ok) => log.push(['stopped', ok, Date.now() - t0 >= 700]));
setTimeout(() => { S.playing = false; }, 700);
setTimeout(() => { S.playing = true; aheadQuiet(() => S.song === 'a').then((ok) => { log.push(['song changed', ok]); console.log(JSON.stringify(log)); }); setTimeout(() => { S.song = 'b'; }, 500); }, 1600);"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True, timeout=20).stdout
    assert json.loads(out) == [["stopped", True, True], ["song changed", False]]


def test_opening_a_song_moves_the_highlight_and_redraws_the_list_later():
    song, tray = (UI / "song.js").read_text(), (UI / "tray.js").read_text()
    assert "renderFiles(); trayAfterOpen();" in song and "renderFiles(); renderTray();" not in song
    fn = tray[tray.index("function trayAfterOpen"):tray.index("function markCurRow")]
    assert "markCurRow();" in fn and "S.trayLater = true" in fn and "renderTray()" in fn
    assert "libItem(r)" in (UI / "tests.js").read_text()  # one lookup per song, not a search of the whole list


def test_onsets_and_stem_envelope_are_remembered(tmp_path, monkeypatch):
    import app_steps
    import format_proof as fp
    sr, y = 22050, np.zeros(22050 * 4, np.float32)
    y[:: sr // 2] = 1.0
    p = tmp_path / "a.wav"
    sf.write(p, y, sr)
    first = fp.transients(str(p))
    calls = []
    monkeypatch.setattr(fp, "_transients", lambda *a: calls.append(a) or [])
    assert fp.transients(str(p)) == first and not calls  # same file: remembered
    first[0][1] = -5  # a caller changing its copy changes nothing kept
    assert fp.transients(str(p))[0][1] != -5
    sf.write(p, y * 0.5, sr)  # the file changed: found again
    import os
    os.utime(p, ns=(1, 1))
    fp.transients(str(p))
    assert len(calls) == 1
    e1, e2 = app_steps._stem_envelope(str(p), None), app_steps._stem_envelope(str(p), None)
    assert e1[0] is e2[0] and not e1[0].flags.writeable


# ---- round 2 (Andy 16:32 + 16:54 Dec 27, "build 1-4") ----

def test_draft_saves_make_the_stems_live_files_after_answering():
    sys.path.insert(0, str(UI.parents[1] / "app"))
    import engine as E
    assert E._stems_later({"stems_later": True, "draft": True})
    assert E._stems_later({"stems_later": True, "grid_only": True})
    assert not E._stems_later({"draft": True}) and not E._stems_later({"stems_later": True})  # Set itself still waits
    assert "edit.draft = true; edit.stems_later = true;" in (UI / "edit.js").read_text()


@node
def test_enter_opens_the_next_check_song_before_the_save_is_back():
    src = (UI / "train.js").read_text()
    fn = src[src.index("async function trainWarpDone("):src.index("// Andy 2026-12-22: a Parts test's last Enter")]
    js = fn + """
const S = { song: 'a', dirty: true }, log = [], rec = { a: { done: [] } };
let release; const saved = new Promise((r) => { release = r; });
const isLocked = () => false, saveSong = (...a) => { log.push('save ' + JSON.stringify(a)); return saved; };
const trec = (r) => rec[r], trecSet = () => {}, rlPos = () => ({}), localStorage = { setItem() {} }, rlNext = () => 'b';
const listChanged = () => {}, renderTray = () => {}, rlName = (r) => r, toast = (t) => log.push('toast ' + t);
const api = async (p) => { log.push('api ' + p); return {}; }, rlOpen = (r) => { log.push('open ' + r); S.song = r; };
trainWarpDone(1).then(() => { log.push('done ' + rec.a.done.join(',')); console.log(JSON.stringify(log)); });
setTimeout(() => { log.push('save back'); release(true); }, 50);"""
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out[0] == 'save [true,false,true,true]'  # a draft, no reload of whatever song is open by then
    assert out.index('open b') < out.index('save back') < out.index('api /api/train/step')
    assert out[-1] == 'done true,true'


@node
def test_a_failed_save_unticks_the_song_and_says_so():
    src = (UI / "train.js").read_text()
    fn = src[src.index("async function trainWarpDone("):src.index("// Andy 2026-12-22: a Parts test's last Enter")]
    js = fn + """
const S = { song: 'a', dirty: true }, log = [], rec = { a: { done: [] } };
const isLocked = () => false, saveSong = async () => false;
const trec = (r) => rec[r], trecSet = () => {}, rlPos = () => ({}), localStorage = { setItem() {} }, rlNext = () => 'b';
const listChanged = () => {}, renderTray = () => {}, rlName = (r) => r, toast = (t) => log.push(t);
const api = async (p) => { log.push('api ' + p); return {}; }, rlOpen = (r) => { S.song = r; };
trainWarpDone(1).then(() => console.log(JSON.stringify({ log, done: rec.a.done })));"""
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out["done"] == [False, False] and any("NOT saved" in t for t in out["log"])
    assert not any(t.startswith("api ") for t in out["log"])


def test_attacks_are_kept_on_disk(tmp_path, monkeypatch):
    import format_proof as fp
    sr, y = 22050, np.zeros(22050 * 3, np.float32)
    y[:: sr // 3] = 1.0
    p = tmp_path / "b.wav"
    sf.write(p, y, sr)
    monkeypatch.setattr(fp, "CACHE_DIR", str(tmp_path / "cache"))
    first = fp.transients(str(p))
    fp._TRANSIENTS.clear()  # as after a restart, or in the idle warm-up's other process
    monkeypatch.setattr(fp, "_transients", lambda *a: (_ for _ in ()).throw(AssertionError("found again")))
    assert fp.transients(str(p)) == first and len(list((tmp_path / "cache").glob("*.json"))) == 1


def test_check_lists_only_songs_still_on_the_drive(monkeypatch):
    sys.path.insert(0, str(UI.parents[1] / "app"))
    import testruns
    monkeypatch.setattr(testruns.E, "rel_to_path", lambda r: Path("/") if r != "gone" else Path("/no/such/file.flac"))
    runs = [{"id": 2, "rels": ["a", "gone"], "done": [], "score": {"one": [0, 0]}}, {"id": 1, "rels": ["b"], "done": [], "score": {"one": [0, 0]}}]
    assert testruns._one_test(runs)[0]["rels"] == ["a", "b"]


def test_opening_a_song_closes_the_you_moved_things_box():
    src = (UI / "song.js").read_text()
    body = src[src.index("async function openSong("):]
    assert body.index("leaveDone()") < body.index("stop();")
