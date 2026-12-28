"""Put a corrected warp on a song Andy said yes to (Andy Dec 28: Landslide lost count). Takes the "fix" from warp_slips.py
--fix --out. His Bar 1, tempo, parts and Check state stay; the warp markers are replaced and none of the new ones counts as his.
Saved through the running app as a draft (never Set).

  python tools/put_warp.py FIXES.json [--write] [--url http://localhost:8770] REL ...
  python tools/put_warp.py FIXES.json --straight OUT.json REL ...   (read-only: one steady tempo from his Bar 1, no markers;
                                                                     prints how well the hits sit on it)
  python tools/put_warp.py --undo BACKUP_FOLDER [--write]     (refuses if the song's warp changed since)

Dry unless --write. Refuses a song whose warp isn't the one the fix was made for (he may have worked on it since). Backs up
each song's .asd files and notes, reads the song back, and puts it back as it was if anything else changed.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "app"), str(Path(__file__).resolve().parent)]
from double_time import asds, put_asds  # noqa: E402

KEEP = ("drop", "locked", "confirmed", "train")


def same(a, b, tol=2e-3) -> bool:
    """The same warp (the hidden markers on the first and last sample may be rewritten by the app)."""
    a, b = sorted(map(tuple, a)), sorted(map(tuple, b))
    return len(a) == len(b) and all(abs(x[0] - y[0]) <= tol and abs(x[1] - y[1]) <= tol for x, y in zip(a, b))


def edit_for(fix: list, bpm: float | None = None) -> dict:
    """bpm: a new tempo note, only when the fix changes the tempo."""
    return {"markers": fix, "auto_mk": [t for _, t in fix], "draft": True, "grid_only": True, **({"hand_bpm": bpm} if bpm else {})}


def on_grid(notes, one: float, bpm: float, parts: int, near: float = 0.025) -> tuple:
    """(share of notes within `near` s of the beat split in `parts`, the share chance would give, median ms late per 32 beats)."""
    import numpy as np
    h, s = np.asarray(notes, float) - one, 60 / bpm / parts
    h = h[h > -0.05]
    e = (h / s - np.round(h / s)) * s
    k = (h * bpm / 60 // 32).astype(int)
    ok = np.abs(e) <= near
    return round(float(ok.mean()), 2), round(2 * near / s, 2), [round(1000 * float(np.median(e[ok & (k == i)]))) for i in np.unique(k) if (ok & (k == i)).any()]


def straight(row: dict, notes, dur: float, bpm: float, exact: bool = False):
    """(the fit, the song's row with a warp of one steady tempo from his Bar 1). The tempo note gets 2 decimals, the warp all."""
    import steady
    f = {"bpm": bpm} if exact else steady.fit(notes, row["bar1"], bpm)
    if not f:
        return None, None
    b, one = f["bpm"], row["bar1"]
    fix = [[round((dur - one) * b / 60, 4), round(dur, 4)], [0.0, one]] + ([[round(-one * b / 60, 4), 0.0]] if one > 0.01 else [])
    return f, {**row, "fix": sorted(fix), "bpm_to": round(b, 2)}


def problems(fix, now, m0, m1, bpm0, bpm1) -> list:
    out = [] if same(fix, now) else [f"the warp isn't the corrected one ({len(fix)} markers wanted, {len(now)} there)"]
    out += [f"{k} changed: {m0.get(k)} -> {m1.get(k)}" for k in KEEP if m0.get(k) != m1.get(k)]
    if [p.get("name") for p in m0.get("parts") or []] != [p.get("name") for p in m1.get("parts") or []]:
        out.append("parts changed")
    if bpm0 is not None and (bpm1 is None or abs(bpm0 - bpm1) > 0.006):
        out.append(f"tempo changed: {bpm0} -> {bpm1}")
    return out


def post(url: str, rel: str, edit: dict):
    import urllib.request
    q = urllib.request.Request(url + "/api/song/save", json.dumps({"rel": rel, "edit": edit}).encode(),
                               {"Content-Type": "application/json", "X-Stem-App": "1"})
    urllib.request.urlopen(q, timeout=120).read()


def put(E, row: dict, save, back: Path | None) -> list:
    """Back up, save, read back; on any problem the song goes back as it was. Returns the problems."""
    song = E.rel_to_path(row["rel"])
    warp = lambda: (E.read_asd(song) or {}).get("markers") or []
    m0, bpm0 = E.mark_of(song) or {}, E.andy_tempo(E.beats_for(song)[2])
    if not same(warp(), row["was"]):
        return ["his warp changed since the fix was made; nothing done"]
    if not any(b == 0 and abs(t - float(m0["drop"])) < 2e-3 for b, t in row["fix"]):
        return ["the fix isn't on his Bar 1; nothing done"]
    print(f"{song.name}: {len(row['was'])} markers -> {len(row['fix'])}, Bar 1 {m0['drop']}, tempo {bpm0}{" -> " + str(row["bpm_to"]) if row.get("bpm_to") else ""}, set {bool(m0.get('locked'))}")
    if back is None:
        return []
    back.mkdir(parents=True)
    for f in asds(song):
        shutil.copy2(f, back / f.name)
    at = E._nb().position(song)
    (back / "before.json").write_text(json.dumps({"rel": row["rel"], "at": at, "mark": m0, "was": row["was"], "fix": row["fix"]}, default=str))
    try:
        to = row.get("bpm_to")
        save(row["rel"], edit_for(row["fix"], to))
        bad = problems(row["fix"], warp(), m0, E.mark_of(song) or {}, to or bpm0, E.andy_tempo(E.beats_for(song)[2]))
    except Exception as e:  # noqa: BLE001
        bad = [f"the save failed ({e})"]
    if bad:
        undo(E, back)
    return bad


def undo(E, back: Path):
    b = json.loads((back / "before.json").read_text())
    song = E.rel_to_path(b["rel"])
    if E._nb().position(song) > b["at"]:
        E._nb().undo(song, to=b["at"], by="app")
    return put_asds(song, back)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--url", default="http://localhost:8770")
    ap.add_argument("--undo", type=Path)
    ap.add_argument("--straight", type=Path)
    ap.add_argument("--bpm", type=float, help="with --straight: the tempo to look around")
    ap.add_argument("--exact", action="store_true", help="with --bpm: take that tempo as it is")
    ap.add_argument("args", nargs="*", help="FIXES.json REL ...")
    a = ap.parse_intermixed_args()
    import engine as E
    if a.undo:
        b = json.loads((a.undo / "before.json").read_text())
        if not same((E.read_asd(E.rel_to_path(b["rel"])) or {}).get("markers") or [], b["fix"]):
            raise SystemExit(f"{b['rel']}: its warp changed after the fix; not undone")
        print(f"{b['rel']}: back to {len(b['was'])} markers")
        if a.write:
            print("not in the backup, left:", undo(E, a.undo))
        return
    rows = {r["rel"]: r for r in json.loads(Path(a.args[0]).read_text())}
    if a.straight:
        import soundfile as sf
        out = []
        for rel in a.args[1:]:
            song = E.rel_to_path(rel)
            g, dur = E.beats_for(song), sf.info(str(song)).duration
            for typ in ("drm", "ton"):
                notes = E.stem_hits(song, typ) or []
                d = sorted(b - a_ for a_, b in zip(g[0], g[0][1:]))
                f, row = straight(rows[rel], notes, dur, a.bpm or 60 / d[len(d) // 2], a.exact)
                print(song.name, typ, len(notes), "hits:", f)
                if f and len(notes) > 20:
                    print("   on the 8ths", on_grid(notes, rows[rel]["bar1"], f["bpm"], 2), "\n   on the triplets", on_grid(notes, rows[rel]["bar1"], f["bpm"], 3))
                if f and typ == "drm" or f and not any(r["rel"] == rel for r in out):
                    out.append(row)
        a.straight.write_text(json.dumps(out, indent=1))
        return
    root = E.STATE / "undo" / f"put-warp-{time.strftime('%Y%m%d-%H%M%S')}"
    for i, rel in enumerate(a.args[1:]):
        d = root / str(i + 1) if a.write else None
        bad = put(E, rows[rel], lambda r, e: post(a.url, r, e), d)
        if bad:
            raise SystemExit(f"STOPPED at {rel}: {'; '.join(bad)}")
        print(f"  saved and checked. Backup: {d}" if d else "  dry run, nothing saved")


if __name__ == "__main__":
    main()
