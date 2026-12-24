"""Chord-fit key switch on the songs Keysh is already unsure of (Andy 23:23 UTC Dec 23, pipeline grill Q5: "also on the
658 already-unsure songs overnight, with undo"; his own picked keys never change).

Scan now does this on every song it reads (keys.chord_fit). Songs scanned before keep their ⚑ Unsure key until this
runs: for each, the chords of every bar (Tonal stem) are read, and when they don't fit Keysh's key but clearly fit
another, the song's key becomes that one and the ⚑ Unsure mark goes. Its [Key BPM] name follows (keyname.rename).

    python tools/chord_fit_keys.py                # dry run: counts + Stem App/Logs/chord-fit/plan-<time>.csv
    python tools/chord_fit_keys.py --write        # switch them (undo file in STATE/undo/chord-fit/)
    python tools/chord_fit_keys.py undo <file>    # take one run back out (keys, flags and names)

Reading chords is ~10 s a song the first time (lv-chordia), so 658 songs is about 2 hours: run it overnight, with
nothing else moving files in Music Stems. Run it with the app's Python from the repo root.
"""
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402
import keys  # noqa: E402

WHY = "chord-fit key"


def undo_dir() -> Path:
    return E.STATE / "undo" / "chord-fit"


def unsure_songs():
    for x in E.tray():
        if not any(f.startswith("key:") for f in x.get("flags") or []):
            continue
        try:
            s = E.rel_to_path(x["rel"])
        except (OSError, ValueError):
            continue
        if s.is_file():
            yield x["rel"], s


def plan(log=print) -> list:
    """[(rel, song, mark, new decide() answer)] for the unsure songs whose chords pick another key."""
    out, seen = [], 0
    for rel, s in unsure_songs():
        seen += 1
        m = E.mark_of(s)
        kc = m.get("key_check") or {}
        if m.get("key_by_andy") or not kc.get("key"):
            continue
        d = keys.decide(kc.get("mik") or "", kc)
        try:
            d2 = keys.chord_fit(d, keys.bar_chords(s))
        except Exception as e:  # noqa: BLE001
            log(f"  {rel}: chords not read ({e})")
            continue
        if d2 is not d:
            out.append((rel, s, m, d2))
        if seen % 50 == 0:
            log(f"  {seen} read, {len(out)} switch")
    log(f"{seen} unsure songs read; {len(out)} switch to the key their chords fit")
    return out


def write(p: list) -> Path:
    import keyname
    undo_dir().mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    names = E.app_home() / "Logs" / "chord-fit" / f"names-undo-{stamp}.json"
    names.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for rel, s, m, d in p:
        rows.append({"rel": rel, "key": m.get("key"), "key_check": m.get("key_check"), "flags": (E.tray_row(rel) or {}).get("flags")})
        kc = dict(m.get("key_check") or {}, why=d["why"], unsure=False, options=d["options"], fit=d["fit"], keysh_key=d["keysh_key"])
        E.save_mark(s, key=d["key"], key_check=kc)
        E.tray_update(rel, flags=[f for f in (E.tray_row(rel) or {}).get("flags") or [] if not f.startswith("key:")])
        new = keyname.rename(s, names)
        if new is not None:
            rows[-1]["renamed"] = E.path_to_rel(new)
    f = undo_dir() / f"{stamp}.json"
    E._write(f, {"why": WHY, "names_undo": str(names), "songs": rows})
    return f


def undo(file) -> int:
    d = json.loads(Path(file).read_text())
    import export as X
    nu = Path(d.get("names_undo") or "")
    if nu.is_file():  # names back first, so each song is found at its old path
        for a, b in reversed(json.loads(nu.read_text())):
            if Path(b).exists() and not Path(a).exists():
                if E.is_full_song(Path(b)):
                    X._move_song(Path(b), Path(a), nu.with_name(nu.stem + "-redo.json"))
                else:
                    Path(b).rename(a)
    n = 0
    for e in d["songs"]:
        s = E.rel_to_path(e["rel"])
        m = E.mark_of(s) if s.is_file() else {}
        if not m or m.get("key_by_andy"):  # gone, or Andy picked since: his pick stands
            continue
        E.save_mark(s, key=e["key"], key_check=e["key_check"])
        if e.get("flags") is not None:
            E.tray_update(e["rel"], flags=e["flags"])
        n += 1
    return n


def main(argv):
    if argv[:1] == ["undo"]:
        print("put back", undo(argv[1]))
        return
    p = plan()
    out = E.app_home() / "Logs" / "chord-fit"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / time.strftime("plan-%Y%m%d-%H%M%S.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["song", "Keysh key", "chords' key", "fit Keysh", "fit chords"])
        for rel, _, _, d in p:
            w.writerow([rel, d["keysh_key"], d["key"], d["fit"]["keysh"], d["fit"]["chords"]])
    if "--write" in argv:
        print("switched; undo:", write(p))
    else:
        print("dry run: nothing changed (add --write)")


if __name__ == "__main__":
    main(sys.argv[1:])
