"""Give every song in Music Stems its [Key BPM] name (Andy Dec 23 23:04): "Artist - Song [Key BPM] (stem)" when the
app has both, else unchanged. Run with the app stopped.
    python tools/key_names.py plan    -> Stem App/Logs/key-names/plan-<stamp>.csv (moves nothing)
    python tools/key_names.py apply   -> renames, undo-<stamp>.json
    python tools/key_names.py undo <undo.json>"""
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import keyname as K  # noqa: E402


def songs():
    for rel in E.songs_under(""):
        s = E.rel_to_path(rel)
        mk = E.mark_of(s) or {}
        yield s, bool(mk.get("confirmed") or mk.get("locked"))


def main(argv):
    out = E.app_home() / "Logs" / "key-names"
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if argv[:1] == ["undo"]:
        for a, b in reversed(json.loads(Path(argv[1]).read_text())):
            if Path(b).exists() and not Path(a).exists():
                if E.is_full_song(Path(b)):  # the full song moves back with its records
                    import export as X
                    X._move_song(Path(b), Path(a), out / f"redo-{stamp}.json")
                else:
                    Path(b).rename(a)
        return
    rows, n = [], 0
    undo = out / f"undo-{stamp}.json"
    for s, _set in songs():
        mv = K.plan(s)
        rows.append([E.path_to_rel(s), K.tagged_base(s) if mv else "", "set" if _set else "", len(mv)])
        if argv[:1] == ["apply"] and mv and K.rename(s, undo):
            n += 1
    with open(out / f"plan-{stamp}.csv", "w", newline="") as f:
        csv.writer(f).writerows([["song", "new name", "set", "files"]] + rows)
    print(f"{sum(1 for r in rows if r[1])} of {len(rows)} songs get a [Key BPM] name; renamed {n}; {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
