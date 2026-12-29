"""Switch finished songs to double time (Andy 04:12 UTC Dec 28: Mistake 40 -> 80, I Lost Everything 51.5 -> 103, Greatest X
57 -> 114). Every warp marker keeps its place in the audio and its beat number doubles, so nothing is regridded: this is the
same save Check makes when he keeps a tempo by hand (hand_bpm + markers), as a draft, so a checked song stays checked.

    double_time.py [--half] [--write] [--url http://localhost:8770] BPM REL [BPM REL ...]     (BPM = the new tempo)

--half goes the other way (Andy 23:12 UTC Dec 29: Brain Damage and Drift "halftime but the speed stay the same"): the beat
numbers halve, the markers keep their place in the audio, so it plays at the same speed on half as many bars.

    double_time.py --restore COPY --since "2026-12-27 22:13" [--until "2026-12-27 22:16"] [--train OLD_TRAIN.json] [--write] REL ...

--restore puts songs back as they were before a wrong save: marks, beats and answer from the notebook's own history (every
change from --since on is undone; the undo is itself kept there), each .asd from the folder COPY (matched by name), and the
song's Check record from an older train.json. It refuses a song changed after --until (that may be Andy's own work).

Dry unless --write. With --write it backs up each song's .asd and notes, saves through the running app, reads the song back
and stops at the first one that isn't exactly the old warp with doubled beats.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))


def edit_for(markers: list, bpm: float, dur: float, x: float = 2) -> dict:
    """The save that doubles (x 2) or halves (x 0.5) the beats. The hidden markers on the first and last sample are the app's, never his."""
    mk = [[x * float(b), float(t)] for b, t in markers]
    ends = [t for b, t in mk if b and (abs(t) < 1e-3 or abs(t - dur) < 2e-3)]
    return {"markers": mk, "hand_bpm": bpm, "auto_mk": ends, "draft": True, "grid_only": True}


def problems(old: list, new: list, m0: dict, m1: dict, bpm: float, note_bpm, x: float = 2) -> list:
    """What isn't as it should be after the save (empty = right)."""
    out = []
    if len(old) != len(new) or any(abs(x * a[0] - b[0]) > 2e-3 or abs(a[1] - b[1]) > 2e-3 for a, b in zip(sorted(old), sorted(new))):
        out.append(f"warp markers differ ({len(old)} before, {len(new)} after)")
    for k in ("drop", "my_markers", "locked", "confirmed"):
        if m0.get(k) != m1.get(k) and not (k == "my_markers" and not m0.get(k) and not m1.get(k)):  # no list = an empty list
            out.append(f"{k} changed: {m0.get(k)} -> {m1.get(k)}")
    p0, p1 = m0.get("parts") or [], m1.get("parts") or []
    if [(p.get("name"), p.get("by")) for p in p0] != [(p.get("name"), p.get("by")) for p in p1]:
        out.append("parts changed")
    elif any(abs(x * float(a["b"]) - float(b["b"])) > 0.51 for a, b in zip(p0, p1)):  # each start lands on the nearest beat
        out.append("a part moved off its music")
    if note_bpm is None or abs(note_bpm - bpm) > 0.01:
        out.append(f"beat grid tempo is {note_bpm}, not {bpm}")
    return out


def asds(song: Path) -> list:
    return sorted(song.parent.rglob("*.asd"))


def put_asds(song: Path, copy: Path) -> list:
    """Each .asd of the song's folder back from the copy; returns the names the copy doesn't have."""
    by, miss = {}, []
    for f in copy.rglob("*.asd"):
        by.setdefault(f.name, []).append(f)
    for f in asds(song):
        c = by.get(f.name) or []
        if len(c) == 1:
            shutil.copy2(c[0], f)
        else:
            miss.append(f"{f.name} ({len(c)} copies)")
    return miss


def restore(E, rel: str, copy: Path, since: str, until: str | None, train: Path | None, write: bool, back: Path):
    song = E.rel_to_path(rel)
    nb = E._nb()
    h = nb.history(song)
    at = next((i for i, e in enumerate(h) if e["at"] >= since), None)
    if at is None:
        raise SystemExit(f"{rel}: nothing changed since {since}")
    if until and any(e["at"] > until for e in h[at:]):
        raise SystemExit(f"{rel}: changed again after {until}: {[(e['at'], e['by'], e['why']) for e in h[at:]]}")
    names = {f.name for f in copy.rglob("*.asd")}
    if song.name + ".asd" not in names:
        raise SystemExit(f"{rel}: no copy of its .asd in {copy}")
    import train as TR
    old_tr = (json.loads(train.read_text()).get("songs") or {}).get(rel) if train else None
    print(f"{song.name}: undo {len(h) - at} of {len(h)} changes ({h[at]['at']} to {h[-1]['at']})")
    for e in h[at:]:
        print("   ", e["at"], e["by"], e["why"], sorted({*e.get("was", {}), *e.get("new_keys", [])}), "+grid" if "grid_was" in e else "", "+answer" if "answer_was" in e else "")
    print("    Check record now:", (TR._read()["songs"]).get(rel), "\n    Check record back to:", old_tr or "(left as it is)")
    if not write:
        return
    back.mkdir(parents=True)
    for f in asds(song):
        shutil.copy2(f, back / f.name)
    (back / "before.json").write_text(json.dumps({"rel": rel, "doc": nb.doc(song), "train": TR._read()["songs"].get(rel)}, default=str))
    nb.undo(song, to=at, by="app")
    miss = put_asds(song, copy)
    if miss:
        print("    not in the copy, left as they are:", miss)
    if old_tr:
        with TR._LOCK:
            d = TR._read()
            d["songs"][rel] = old_tr
            TR._write(d)
    m = E.mark_of(song) or {}
    E.tray_update(rel, reviewed=bool(m.get("confirmed")), **({} if m.get("confirmed") else {"reviewed_at": None}))
    mk = (E.read_asd(song) or {}).get("markers") or []
    his = m.get("my_markers") or []
    on = sum(any(abs(float(t) - float(x[1])) < 2e-3 for x in mk) for t in his)
    print(f"    restored: {len(mk)} warp markers, {on} of his {len(his)} on the warp, tempo {E.andy_tempo(E.beats_for(song)[2])}, Bar 1 {m.get('drop')}, set {bool(m.get('locked'))}. Backup: {back}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--half", action="store_true", help="halve the beats instead of doubling them")
    ap.add_argument("--url", default="http://localhost:8770")
    ap.add_argument("--restore", type=Path)
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--train", type=Path)
    ap.add_argument("pairs", nargs="+", help="BPM REL ... (or REL ... with --restore)")
    a = ap.parse_args(argv)
    import urllib.request
    import engine as E
    import soundfile as sf
    if a.restore:
        if not a.since:
            raise SystemExit("--restore needs --since")
        for i, rel in enumerate(a.pairs):
            restore(E, rel, a.restore, a.since, a.until, a.train, a.write, E.STATE / "undo" / f"restore-{time.strftime('%Y%m%d-%H%M%S')}" / str(i + 1))
        return
    x = 0.5 if a.half else 2
    jobs = [(float(b), r) for b, r in zip(a.pairs[::2], a.pairs[1::2])]
    back = E.STATE / "undo" / f"{'half' if a.half else 'double'}-time-{time.strftime('%Y%m%d-%H%M%S')}"
    for i, (bpm, rel) in enumerate(jobs):
        song = E.rel_to_path(rel)
        old, m0 = (E.read_asd(song) or {}).get("markers") or [], E.mark_of(song) or {}
        if len(old) < 2:
            raise SystemExit(f"{rel}: no saved warp")
        z, s = sorted(old)[-1], sorted(old)[0]
        now = 60 * (z[0] - s[0]) / (z[1] - s[1])
        if abs(x * now / bpm - 1) > 0.1:
            raise SystemExit(f"{rel}: its warp plays at {now:.2f}, so {bpm} isn't {'half' if a.half else 'double'}")
        print(f"{song.name}: {len(old)} markers, warp {now:.2f} -> {bpm}, Bar 1 {m0.get('drop')}, set {bool(m0.get('locked'))}")
        if not a.write:
            continue
        d = back / str(i + 1)
        d.mkdir(parents=True)
        for f in asds(song):
            shutil.copy2(f, d / f.name)
        at = E._nb().position(song)
        g = E.beats_for(song)
        (d / "before.json").write_text(json.dumps({"rel": rel, "mark": m0, "markers": old, "beats": [float(x) for x in g[0]], "downs": [float(x) for x in g[1]], "note": g[2]}, default=str))
        body = json.dumps({"rel": rel, "edit": edit_for(old, bpm, sf.info(str(song)).duration, x)}).encode()
        q = urllib.request.Request(a.url + "/api/song/save", body, {"Content-Type": "application/json", "X-Stem-App": "1"})
        urllib.request.urlopen(q, timeout=120).read()
        bad = problems(old, (E.read_asd(song) or {}).get("markers") or [], m0, E.mark_of(song) or {}, bpm, E.andy_tempo(E.beats_for(song)[2]), x)
        if bad:
            if E._nb().position(song) > at:
                E._nb().undo(song, to=at, by="app")
            put_asds(song, d)
            raise SystemExit(f"STOPPED at {rel}, put back as it was: {'; '.join(bad)}. Backup: {d}")
        print(f"  saved and checked. Backup: {d}")


if __name__ == "__main__":
    main()
