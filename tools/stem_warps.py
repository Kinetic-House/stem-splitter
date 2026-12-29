"""Stems whose warp isn't their full song's (Dec 29 2026: Speed of Life, Pet Sounds). The full song's warp drives every
stem; app_steps.warp_stems used to skip stems whose song had been filed into a new folder, taking their .asd for hand-saved.

  python tools/stem_warps.py count OUT.json [REL ...]          reads only: every scanned song with a saved warp
  python tools/stem_warps.py fix OUT.json [--set] [--write] [REL ...]   dry unless --write
  python tools/stem_warps.py undo FOLDER [--write]             each .asd back, unless it changed since

fix gives each stem in the list its full song's warp, through the app's own step. Only stems whose .asd the app wrote; one
saved in Live is left alone and listed. Songs Andy has set, checked or edited need --set (his yes). The notebook, the audio
and the full song's warp are never touched. FOLDER = STATE/undo/stem-warps-<stamp>.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "app"), str(HERE)) if p not in sys.path]
OFF = 0.005  # seconds: closer than this is the same warp


def apart(full, stem) -> float:
    """The most (s) a stem's warp puts a beat away from where the full song's does."""
    import numpy as np
    from warpmap import WarpMap
    a, b = WarpMap(full), WarpMap(stem)
    at = np.unique(np.concatenate([a.b, b.b]))
    at = at[(at >= a.b[0]) & (at <= a.b[-1])]
    return round(float(np.abs(a.time(at) - b.time(at)).max()), 4)


def stems_of(E, song: Path) -> dict:
    return {t: f for t in ("drm", "ton", "vox") if (f := E.stem_path(song, t)) and "Silent stems" not in str(f.parent)}


def asd(f: Path) -> Path:
    return f.with_name(f.name + ".asd")


def look(E, rel: str) -> dict | None:
    """One song's stems against its full song; None without a saved warp."""
    aps, song = E._aps(), E.rel_to_path(rel)
    full = (E.read_asd(song) or {}).get("markers") or []
    if len(full) < 2:
        return None
    out = {"rel": rel, "markers": len(full), "stems": {}}
    for t, f in stems_of(E, song).items():
        if not asd(f).exists():
            out["stems"][t] = {"what": "no warp"}
            continue
        g = E.read_asd(f) or {}
        mk = g.get("markers") or []
        if len(mk) < 2:
            out["stems"][t] = {"what": "no warp" if not g.get("error") else "unreadable"}
            continue
        off = apart(full, mk)
        what = "same" if off <= OFF else "app" if not g.get("saved") or aps.app_wrote(aps._sha(asd(f))) else "live"
        out["stems"][t] = {"what": what, "off": off, "markers": len(mk), "saved": time.strftime("%Y-%m-%d", time.localtime(asd(f).stat().st_mtime))}
    return out


def whose(E, rels) -> dict:
    """rel -> set / his / scan (his: checked, edited or a teaching song)."""
    import train
    ans, ck, tr, tray = E.answer_key(), E._checked(), set(train._read().get("songs") or {}), E.tray_map()
    out = {}
    for r in rels:
        m = E.mark_of(E.rel_to_path(r))
        out[r] = "set" if m.get("locked") else "his" if r in tr or E.keeps(r, m, tray.get(r), ans, ck) else "scan"
    return out


def count(E, rels) -> list:
    rows = [x for r in rels if E.rel_to_path(r).is_file() and (x := look(E, r))]
    w = whose(E, [x["rel"] for x in rows])
    return [{**x, "whose": w[x["rel"]]} for x in rows]


def tell(rows) -> dict:
    """Songs per kind, split by whose they are. A song counts once under each kind its stems have."""
    out = {"songs with a saved warp": len(rows)}
    for k, name in (("app", "stems behind, the app's own"), ("live", "stems saved in Live"), ("no warp", "a stem without a warp"), ("unreadable", "a stem that can't be read")):
        hit = [x for x in rows if any(s["what"] == k for s in x["stems"].values())]
        out[name] = {"all": len(hit), **{y: sum(x["whose"] == y for x in hit) for y in ("set", "his", "scan")}}
    return out


def fix(E, rows, folder: Path, his: bool, write: bool, say=print) -> list:
    import tuning
    aps, done = E._aps(), []
    for i, row in enumerate(rows):
        song, want = E.rel_to_path(row["rel"]), {t for t, s in row["stems"].items() if s["what"] == "app"}
        if not want:
            continue
        if whose(E, [row["rel"]])[row["rel"]] != "scan" and not his:
            say(f"left (his): {song.stem}")
            continue
        now = look(E, row["rel"])
        if not now or now["markers"] != row["markers"] or not want <= {t for t, s in now["stems"].items() if s["what"] == "app"}:
            say(f"left (changed since the count): {song.stem}")
            continue
        files = stems_of(E, song)
        st = tuning.current(song)["start"]  # the levels the app's own step uses (engine.clips)
        thr = {**aps.START_DB, **{t: float(st[t]) for t in ("drm", "ton", "vox")}}
        quiet = [t for t in want if aps.stem_first_sound(files[t], song, float(thr[t])) is None]
        if quiet:  # the app's step would set such a stem aside: not this tool's job
            say(f"left (no sound in {', '.join(quiet)}): {song.stem}")
            continue
        done.append(row["rel"])
        say(f"{'fixed' if write else 'would fix'} {', '.join(sorted(want))}: {song.stem}")
        if not write:
            continue
        d = folder / str(i)
        d.mkdir(parents=True)
        for t in want:
            shutil.copy2(asd(files[t]), d / f"{t}.asd")
        (d / "song.json").write_text(json.dumps({"rel": row["rel"], "stems": {t: str(files[t]) for t in want}}))
        try:
            aps.warp_stems(song.parent, files={files[t]: (song, t) for t in want}, start_db=thr,
                           clip_for=lambda typ, base: E.clip_settings(song.parent, song.stem, typ))
        except BaseException:
            undo(E, folder, True, say, only=d)
            raise
        (d / "after.json").write_text(json.dumps({t: aps._sha(asd(files[t])) for t in want}))
        bad = [t for t in want if look(E, row["rel"])["stems"][t]["what"] != "same"]
        if bad:
            undo(E, folder, True, say, only=d)
            raise SystemExit(f"STOPPED at {row['rel']}: {', '.join(bad)} still differs; that song is back as it was")
    return done


def undo(E, folder: Path, write: bool, say=print, only: Path | None = None):
    aps = E._aps()
    for f in [only / "song.json"] if only else sorted(folder.glob("*/song.json")):
        b, g = json.loads(f.read_text()), f.parent / "after.json"
        after = json.loads(g.read_text()) if g.exists() else None  # None: the write itself failed, so all of them go back
        for t, p in b["stems"].items():
            to = asd(Path(p))
            if after is not None and (not to.exists() or aps._sha(to) != after.get(t)):
                say(f"left (changed since): {Path(p).name}")
                continue
            say(f"{'put back' if write else 'would put back'}: {Path(p).name}")
            if write:
                shutil.copy2(f.parent / f"{t}.asd", to)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("count", "fix", "undo"))
    ap.add_argument("at", type=Path)
    ap.add_argument("rels", nargs="*")
    ap.add_argument("--set", action="store_true", dest="his")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_intermixed_args()
    import engine as E
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    if a.do == "undo":
        return undo(E, a.at, a.write)
    if a.do == "count":
        rows = count(E, a.rels or [r for r, x in E.tray_map().items() if x.get("st") == "done"])
        a.at.write_text(json.dumps(rows, indent=1))
        return print(json.dumps(tell(rows), indent=1))
    rows = [r for r in json.loads(a.at.read_text()) if not a.rels or r["rel"] in a.rels]
    folder = E.STATE / "undo" / f"stem-warps-{time.strftime('%Y%m%d-%H%M%S')}"
    done = fix(E, rows, folder, a.his, a.write)
    print(f"{len(done)} songs {'fixed; undo: ' + str(folder) if a.write else 'would be fixed'}")


if __name__ == "__main__":
    main()
