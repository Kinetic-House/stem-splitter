"""Score Scan's tempo and Bar 1 guesses on every song Andy checked or set (thread "Improve Scan's tempo and Bar 1
guesses", Dec 26). Read-only: reads the notebooks, tray, Check records and warp files; nothing is saved, no beat
tracker runs. Writes one JSON row per song with what Scan heard (its first md_beat_this grid, not a grid re-made at
his tempo), his answers and the facts a better rule could lean on, so rules can be tried off the Mac.

  python tools/scan_score.py [--out DIR] [--limit N]
  -> DIR/scan-score.json (default ~/Documents/Stem Extractor/scan-improve)
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))


def scan_grid(nb, song):
    """Scan's own md_beat_this grid: the oldest md grid in the history (or today's) not re-made at Andy's tempo."""
    sid = nb.id_of(song)
    if not sid:
        return None
    with nb._LOCK:
        d = nb._load(sid)
    cands = [e["grid_was"] for e in d.get("history") or [] if e.get("grid_was")] + ([d["grid"]] if d.get("grid") else [])
    for g in cands:
        if str(g.get("model") or "").startswith("md") and "by Andy" not in (g.get("note") or ""):
            return np.asarray(g["beats"], float), np.asarray(g["downs"], float), g.get("note", ""), g.get("model")
    return None


def firsts_of(E, song):
    """Each stem's first sound: what Scan kept, else heard now (nothing saved). Songs scanned before Dec 21 kept none,
    and without it the scoreboard took every one of them for a song with no drums (Mac run, Dec 27)."""
    log = {e["stem"]: e for e in E._read(E._aps().undo_dir(song.parent) / "warp-stems.json", [])}
    out, sdb = {}, None
    for typ in ("drm", "ton", "vox"):
        f = E.stem_path(song, typ)
        if not f or "Silent stems" in str(f.parent):
            continue
        e = log.get(f.name, {})
        if e.get("first_sound") is not None:
            out[typ] = float(e["first_sound"])
        elif not e.get("silent"):
            try:
                if sdb is None:
                    import tuning
                    sdb = dict(E._aps().START_DB)
                    sdb.update({k: float(tuning.current(song)["start"][k]) for k in ("drm", "ton", "vox")})
                t0 = E._aps().stem_first_sound(f, song, float(sdb[typ]))
                if t0 is not None:
                    out[typ] = float(t0)
            except Exception:  # noqa: BLE001
                pass
    return out


def heard(E, song, rel: str, side: Path, kept: dict):
    """The listener's beats for a checked song Scan kept none of (Andy 10:16 UTC Dec 28: "Do it all"): heard once, as the
    listener gives them, and kept in the side file only. The song's notebook is never written."""
    if rel not in kept:
        b, d, note, model = E.track_beats(song)
        kept[rel] = {"beats": [float(x) for x in b], "downs": [float(x) for x in d], "note": note, "model": model}
        tmp = side.with_suffix(".tmp")
        tmp.write_text(json.dumps(kept))
        tmp.replace(side)
        torch = sys.modules.get("torch")
        if torch is not None and torch.backends.mps.is_available():
            torch.mps.empty_cache()
    k = kept[rel]
    return np.asarray(k["beats"], float), np.asarray(k["downs"], float), k["note"], k["model"]


def r4(xs):
    return None if xs is None else [round(float(x), 4) for x in xs]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path.home() / "Documents/Stem Extractor/scan-improve"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--listen", type=Path, help="score only the checked songs with no listener's beats: hear them now, beats kept in this file")
    a = ap.parse_args()
    import engine as E
    import earn
    import hits as H
    import hiswork
    import notebook as nb
    import train
    import warpmap
    recs = train._read().get("songs") or {}
    kept = json.loads(a.listen.read_text()) if a.listen and a.listen.exists() else {}
    rows, seen, skipped = [], set(), {"no md grid": 0, "not checked": 0, "error": 0}
    t_all = time.time()
    for x in E.tray():
        r = x.get("rel") or ""
        if r in seen or "/Stems/" in r or r.startswith("@"):
            continue
        seen.add(r)
        song = E.rel_to_path(r)
        if not song.exists():
            continue
        m = E.mark_of(song) or {}
        w = hiswork.Work(m, recs.get(r), x)
        bar1_his = w.done("bar1") and m.get("drop") is not None
        cur = nb.grid(song)
        his_note_tempo = E.andy_tempo(cur[2]) if cur is not None else None
        asd = None
        try:
            asd = E.read_asd(song)
        except Exception:  # noqa: BLE001
            pass
        mk = (asd or {}).get("markers") or []
        tempo_his = w.set or w.walked("beats") or his_note_tempo is not None
        if not bar1_his and not tempo_his:
            skipped["not checked"] += 1
            continue
        sg = scan_grid(nb, song)
        if a.listen:
            if sg is not None:
                skipped["has beats"] = skipped.get("has beats", 0) + 1
                continue
            try:
                sg = heard(E, song, r, a.listen, kept)
            except Exception as e:  # noqa: BLE001
                skipped["error"] += 1
                print("not heard", r, e, flush=True)
                continue
        if sg is None:
            skipped["no md grid"] += 1
            continue
        t0 = time.time()
        try:
            b, d, note, model = sg
            g = m.get("app_guess") or {}
            row = {"rel": r, "folder": r.split("/")[0] if "/" in r else "", "model": model, "scan_note": note,
                   "cur_note": cur[2] if cur is not None else None, "set": w.set,
                   "walked": [s for s in ("beats", "bar1", "parts") if w.walked(s)],
                   "his_drop": m.get("drop") if bar1_his else None, "drop_how": m.get("drop_how"),
                   "his_tempo_note": his_note_tempo,
                   "his_tempo_asd": warpmap.song_tempo(mk) if len(mk) >= 2 else None,
                   "asd_markers": [[round(float(bb), 3), round(float(tt), 4)] for bb, tt in mk][:400],
                   "guess_tempo": g.get("tempo"), "guess_drop": g.get("drop"), "guess_feel": g.get("feel"),
                   "feel": m.get("feel"),
                   "scan_tempo_raw": round(60.0 / float(np.median(np.diff(b))), 2) if len(b) > 4 else None,
                   "beats": r4(b), "downs": r4(d), "firsts": firsts_of(E, song),
                   "parts": [{"name": p.get("name"), "t": p.get("t"), "by": p.get("by")} for p in m.get("parts") or []]}
            try:
                band = H.band_hits(song, b, d)
                row["band_hits"] = r4(band)
            except Exception as e:  # noqa: BLE001
                band, row["band_hits_error"] = [], str(e)
            try:
                sh = H.song_hits(song, b, d)
                row["hits"] = {k: r4(sh.get(k)) for k in ("drm", "ton", "vox")}
            except Exception as e:  # noqa: BLE001
                row["hits_error"] = str(e)
            try:
                ra = E.stem_hits(song, "drm")
                row["drm_all"] = r4(ra)
            except Exception as e:  # noqa: BLE001
                row["drm_all_error"] = str(e)
            try:
                dk = H.drum_kinds(song)
                row["kinds"] = {k: r4(v) for k, v in (dk or {}).items() if isinstance(v, (list, tuple, np.ndarray))}
            except Exception as e:  # noqa: BLE001
                row["kinds_error"] = str(e)
            try:
                row["scan_bar1_now"] = E.scan_bar1(song, b, d, hits=band)
            except Exception as e:  # noqa: BLE001
                row["scan_bar1_error"] = str(e)
            try:
                import soundfile as sf
                row["dur"] = round(sf.info(str(song)).duration, 2)
            except Exception:  # noqa: BLE001
                pass
            row["secs"] = round(time.time() - t0, 2)
        except Exception as e:  # noqa: BLE001
            skipped["error"] += 1
            print("error", r, e, flush=True)
            continue
        rows.append(row)
        print(f"{len(rows):4d} {row['secs']:5.1f}s {Path(r).name}", flush=True)
        if a.limit and len(rows) >= a.limit:
            break
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "scan-score.json").write_text(json.dumps({"made": time.strftime("%Y-%m-%d %H:%M"), "skipped": skipped,
                                                     "rows": rows}))
    print(f"done: {len(rows)} songs in {time.time() - t_all:.0f}s; skipped {skipped}; -> {out / 'scan-score.json'}")


if __name__ == "__main__":
    main()
