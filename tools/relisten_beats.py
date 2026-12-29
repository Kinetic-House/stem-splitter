"""Scan listens again to songs whose beat list is from the old listener (no grid.model), so Q lines them up with the drums.

Andy 19:12 UTC Dec 29 2026, "fix the beats": Q follows the notebook's beat list; Sunshine of Your Love's had an extra beat in
the opening and half-beat slips, so Q landed a beat off. Only the beat list changes: his warp, parts and Set marks stay.

  python tools/relisten_beats.py hear OUT --round 26 [--first WORD] [--songs N]   writes OUT/<n>.json, no notebook
  python tools/relisten_beats.py swap OUT --rels FILE [--write]                   FILE: a JSON list of the songs to change
  python tools/relisten_beats.py undo OUT [--rel REL] [--write]

swap keeps every notebook as it was in OUT/before/, leaves out a song whose beats, marks or warp changed since it was heard, and marks
the old lists in the notebook's history so a later regrid starts from the new one (notebook.first_grid takes the oldest).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "app"), str(HERE)) if p not in sys.path]
import engine as E  # noqa: E402

LEAST = 30  # percent of memory that must be free before each song
KEPT = "grid_before_relisten"


def round_rels(n: int) -> list:
    import testruns
    return next(r["rels"] for r in testruns._read()["runs"] if r["id"] == n)


def his_tempo(song: Path, old_note: str, b, d, note: str, b1):
    """The new beats at the tempo he set before (tapped or picked), the way engine.his_tempo_grid makes them."""
    import numpy as np
    bpm = E.andy_tempo(old_note)
    if not bpm:
        return b, d, note
    b = np.asarray(b, float)
    q = E.faster_ratio(b, bpm, b1)
    fb = np.asarray(E.ratio_beats(b, q, b1) if q else E.tempo_beats(b, bpm, b1), float)
    k = int(np.argmin(abs(fb - float(b1)))) if b1 is not None else 0
    r = float(np.median(np.diff(b))) / (60 / bpm)
    return fb, fb[k % 4::4], f"tempo x{r:.3g} by Andy ({bpm:.2f}; was {note})"


def facts(rel: str, grid) -> dict:
    """What the page would get from /api/song/heard with this beat list; nothing is saved."""
    was = E.beats_for
    E.beats_for = lambda s: grid
    try:
        h = E.heard(rel)
    finally:
        E.beats_for = was
    return {k: h.get(k) for k in ("beats", "downs", "tempo_note", "hits", "drum_hits", "drm_all", "fills_all", "suggested", "beats_error", "drum_hits_error")}


def state_of(song: Path) -> str:
    """The song's beats, marks and warp as a fingerprint."""
    g, m = E._nb().grid(song), {k: v for k, v in E.mark_of(song).items() if k != "chord_sum"}
    parts = [list(map(float, g[0])), g[2]] if g else None
    return hashlib.sha1(json.dumps([parts, m, (E.read_asd(song) or {}).get("markers")], sort_keys=True, default=str).encode()).hexdigest()


def hear(rel: str) -> dict:
    import soundfile as sf
    song, nb = E.rel_to_path(rel), E._nb()
    old, m = nb.grid(song), E.mark_of(song)
    out = {"rel": rel, "model": nb.grid_model(song), "mark": m, "warp": (E.read_asd(song) or {}).get("markers"), "dur": sf.info(str(song)).duration}
    if old is None or out["model"]:
        return {**out, "skip": "no beats yet" if old is None else "already the newer listener"}
    out["state"] = state_of(song)
    b, d, note, model = E.track_beats(song)
    b, d, note = E.fill_half(song, b, d, note)
    b1 = m.get("drop")
    b, d, note = his_tempo(song, old[2], b, d, note, b1)
    out["new"] = {"beats": [float(x) for x in b], "downs": [float(x) for x in d], "note": note, "model": model}
    out["info_old"], out["info_new"] = facts(rel, old), facts(rel, (b, d, note))
    return out


def hear_all(out: Path, rels, songs=None, say=print):
    import library_run
    out.mkdir(parents=True, exist_ok=True)
    for i, rel in enumerate(rels[:songs]):
        f = out / (hashlib.sha1(rel.encode()).hexdigest()[:12] + ".json")
        if f.exists():
            continue
        if (out / "STOP").exists():
            return say("stopped by hand")
        for _ in range(40):
            free = library_run.free_memory()
            if free is None or free >= LEAST:
                break
            time.sleep(15)
        else:
            return say(f"stopped: only {free}% of the memory is free")
        t = time.time()
        try:
            r = hear(rel)
        except Exception as e:  # noqa: BLE001
            r = {"rel": rel, "error": f"{type(e).__name__}: {e}"}
        f.write_text(json.dumps(r, default=float))
        say(f"{i + 1}/{len(rels)} {time.time() - t:.0f}s free {free}% {rel.rsplit('/', 1)[-1]} {r.get('error') or r.get('skip') or 'heard'}")


def swap(out: Path, rels, write=False, say=print) -> list:
    nb, done = E._nb(), []
    keep = out / "before"
    for rel in rels:
        r = json.loads((out / (hashlib.sha1(rel.encode()).hexdigest()[:12] + ".json")).read_text())
        song = E.rel_to_path(rel)
        if "new" not in r or not song.is_file() or state_of(song) != r["state"]:
            say(f"left alone (changed since, or not heard): {rel}")
            continue
        done.append(rel)
        if not write:
            continue
        sid = nb.id_of(song)
        doc = nb._doc_file(sid)
        keep.mkdir(parents=True, exist_ok=True)
        if not (keep / doc.name).exists():
            shutil.copy2(doc, keep / doc.name)
        n, before, fields = r["new"], E.mark_of(song), {}
        E.recount_beats(fields, before, nb.grid(song)[0], n["beats"], before.get("drop"))
        nb.set_grid(song, n["beats"], n["downs"], n["note"], by="app", why="beats heard again", model=n["model"])
        with nb._LOCK:
            d = nb._open_for_write(song)
            for e in d["history"]:
                if "grid_was" in e:
                    e[KEPT] = e.pop("grid_was")
            nb._save(d)
        if fields:
            nb.update(song, by="app", why="beats heard again", **fields)
        with (out / "swapped.jsonl").open("a") as f:
            f.write(json.dumps({"rel": rel, "sid": sid, "doc": doc.name, "state": state_of(song)}) + "\n")
    say(f"{'changed' if write else 'would change'} {len(done)} of {len(rels)}")
    return done


def undo(out: Path, only=None, write=False, say=print) -> list:
    nb, back = E._nb(), []
    for r in map(json.loads, (out / "swapped.jsonl").read_text().splitlines()):
        song = E.rel_to_path(r["rel"])
        if (only and r["rel"] != only) or not song.is_file():
            continue
        if state_of(song) != r["state"]:
            say(f"changed since, stays: {r['rel']}")
            continue
        back.append(r["rel"])
        if write:
            with nb._LOCK:
                nb._save(json.loads((out / "before" / r["doc"]).read_text()))
    say(f"{'put back' if write else 'would put back'} {len(back)}")
    return back


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("hear", "swap", "undo"))
    ap.add_argument("out", type=Path)
    ap.add_argument("--round", type=int)
    ap.add_argument("--first", default="")
    ap.add_argument("--songs", type=int)
    ap.add_argument("--rels", type=Path)
    ap.add_argument("--rel")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    say = lambda s: print(s, flush=True)  # noqa: E731
    if a.do == "hear":
        rels = round_rels(a.round)
        return hear_all(a.out, sorted(rels, key=lambda r: not (a.first and a.first.lower() in r.lower())), a.songs, say)
    if a.do == "swap":
        return swap(a.out, json.loads(a.rels.read_text()), a.write, say)
    return undo(a.out, a.rel, a.write, say)


if __name__ == "__main__":
    main()
