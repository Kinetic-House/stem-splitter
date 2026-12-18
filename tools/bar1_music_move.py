"""Move set songs' Bar 1 onto the first bar of music (Andy 06:54 + 06:57 UTC Dec 18).

Andy's rule: Bar 1 goes on the first bar line where the Drums or Tonal stem plays. Scan does this for new songs
(engine.music_bar1). He chose to move his set songs too ("Also move set songs"). Only which bar is 1 changes:
counted back from his Bar 1 in whole bars, so his old Bar 1 still lands on a 1, every warp marker stays at the same
spot in the audio (renumbered), and everything he placed in beats (parts, Section, loop 1/2, Intro, Pickup, notes on
markers) keeps its spot in the music. Each moved song is saved as Set again, but its rack is NOT sent to Live
(Andy 07:15 Dec 18: "dont do each rack goes to live again").

    python tools/bar1_music_move.py              # dry run: the list, writes nothing
    python tools/bar1_music_move.py --write      # move them (then restart the app)
    python tools/bar1_music_move.py undo <file>  # put the old Bar 1 back (marks + warp map)

Each --write keeps what it changed in STATE/undo/bar1-music/<time>.json. Run it with the app's Python from the
repo root.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

BEAT_KEYS = ("intro_beat", "pickup_beat")  # beats counted from Bar 1
PAIR_KEYS = ("secA", "secB")               # [beat, beat]


def undo_dir() -> Path:
    d = E.STATE / "undo" / "bar1-music"
    d.mkdir(parents=True, exist_ok=True)
    return d


def shift_marks(m: dict, n: float) -> dict:
    """Every beat number in a song's marks, renumbered for a Bar 1 n beats earlier (the music stays put)."""
    out = {}
    for k in BEAT_KEYS:
        if m.get(k) is not None:
            out[k] = float(m[k]) + n
    for k in PAIR_KEYS:
        v = m.get(k)
        if isinstance(v, list) and len(v) == 2 and None not in v:
            out[k] = [float(v[0]) + n, float(v[1]) + n]
    sec = m.get("section")
    if isinstance(sec, list) and len(sec) == 2 and sec[0] is not None:
        out["section"] = [float(sec[0]) + n, sec[1]]
    for k in ("parts", "loops"):
        if m.get(k):
            out[k] = [{**q, "b": float(q["b"]) + n} for q in m[k]]
    sa = m.get("sec_app")
    if isinstance(sa, dict):
        out["sec_app"] = {k: [float(v[0]) + n, float(v[1]) + n] if isinstance(v, list) and len(v) == 2 else v for k, v in sa.items()}
    nt = m.get("note_tags")
    if isinstance(nt, dict):  # "w:-4" = a note on the warp marker at beat -4
        def mv(key):
            kind, _, b = key.partition(":")
            try:
                return f"{kind}:{float(b) + n:g}" if kind == "w" else key
            except ValueError:
                return key
        out["note_tags"] = {mv(k): v for k, v in nt.items()}
    return out


def plan(song: Path, m: dict, tol: float = 0.12):
    """(bars earlier, new Bar 1 time, renumbered markers) or None when Bar 1 stays. Bars are counted on the song's
    own warp map (what Live plays), back from his Bar 1 to the first bar line at or after the first Drums/Tonal
    sound. Where the map starts after that sound, the count goes on along Beat This's beats."""
    drop = m.get("drop")
    if drop is None:
        return None
    drop = float(drop)
    t0 = E.first_instrument(song, drop)
    if t0 is None or t0 > drop - 1.0:
        return None
    mk = sorted([[float(b), float(t)] for b, t in ((E.read_asd(song) or {}).get("markers") or [])])
    if len(mk) < 2:
        return None
    mb, mt = [q[0] for q in mk], [q[1] for q in mk]
    n, t1 = 0.0, drop
    while -(n + 4) >= mb[0] - 1e-6:  # back along the map, a bar at a time
        t = float(np.interp(-(n + 4), mb, mt))
        if t < t0 - tol:
            break
        n, t1 = n + 4, t
    else:  # the map ends before the music starts: go on along Beat This's beats
        bt = np.asarray(E.beats_for(song)[0], float)
        k = int(np.argmin(abs(bt - float(np.interp(-n, mb, mt)))))
        while k - 4 >= 0 and bt[k - 4] >= t0 - tol:
            k -= 4
            n, t1 = n + 4, float(bt[k])
    if n < 4:
        return None
    if not any(abs(q[0] + n) < 1e-6 for q in mk):
        mk = sorted(mk + [[-n, round(t1, 4)]])
    return int(n // 4), t1, [[round(b + n, 4), t] for b, t in mk]


def set_songs():
    for rel in sorted(E.answer_key()):
        try:
            song = E.rel_to_path(rel)
        except Exception:  # noqa: BLE001
            continue
        if not song.exists():
            continue
        m = E.mark_of(song)
        if m.get("confirmed"):
            yield rel, song, m


def _no_send():
    """Andy 07:15 Dec 18: moving Bar 1 here sends no rack to Live (Set would)."""
    import rack
    rack.send_on_set = lambda rel: None


def run(write: bool):
    if write:
        _no_send()
    done, kept = [], []
    for rel, song, m in set_songs():
        try:
            p = plan(song, m)
        except Exception as e:  # noqa: BLE001
            print(f"skip {song.stem}: {e}")
            continue
        if not p:
            continue
        bars, t1, mk = p
        print(f"{song.stem}: Bar 1 {float(m['drop']):.2f}s -> {t1:.2f}s ({bars} bars earlier)")
        if not write:
            continue
        old = {k: m.get(k) for k in ("drop", "parts", "loops", "section", "secA", "secB", "intro_beat", "pickup_beat",
                                      "sec_app", "note_tags", "parts_by_andy")}
        old["markers"] = (E.read_asd(song) or {}).get("markers")
        kept.append({"rel": rel, "old": old})
        sh = shift_marks(m, 4.0 * bars)
        extra = {k: sh.pop(k) for k in ("sec_app", "note_tags") if k in sh}
        if extra:
            E.save_mark(song, **extra)
        edit = {"drop": round(t1, 4), "markers": mk, **sh}
        if "parts" in edit and not m.get("parts_by_andy"):
            edit["parts_follow"] = True  # Scan's parts that only moved stay Scan's
        E.save_song(rel, edit)
        done.append(rel)
    if write:  # Set sends each rack on a background thread: let it finish before the script ends
        import rack
        th = rack._SEND.get("thread")
        if th is not None:
            th.join()
    if write and kept:
        f = undo_dir() / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
        f.write_text(json.dumps(kept, indent=1))
        print(f"moved {len(done)} songs; undo file {f}")
    elif not write:
        print("dry run: nothing written (add --write)")


def undo(f: str):
    _no_send()
    for x in json.loads(Path(f).read_text()):
        song = E.rel_to_path(x["rel"])
        o = x["old"]
        extra = {k: o.get(k) for k in ("sec_app", "note_tags")}
        E.save_mark(song, **extra)
        edit = {k: o[k] for k in ("parts", "loops", "section", "secA", "secB", "intro_beat", "pickup_beat") if o.get(k) is not None}
        edit.update(drop=o["drop"], markers=o["markers"])
        E.save_song(x["rel"], edit)
        print(f"{song.stem}: Bar 1 back at {float(o['drop']):.2f}s")
    import rack
    th = rack._SEND.get("thread")
    if th is not None:
        th.join()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["undo"]:
        undo(a[1])
    else:
        run("--write" in a)
