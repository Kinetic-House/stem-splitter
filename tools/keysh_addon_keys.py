"""Re-read keys with the Keysh add-on (Andy 2026-12-26, "add-on + top 2") on songs Scan already read.

Scan uses the add-on on every song it reads from now on (keys.analyze + keys.decide): it fixes major vs minor
(relative / parallel) and takes a song off the ⚑ Unsure list when it is 90%+ sure of the key in use. Songs read
before keep their key until this runs. For each song whose Keysh confidence is under 0.6 (above that the add-on
almost never differs), Keysh runs again (~0.3 s a song plus reading the file), the key is decided the new way and,
where the key or the Unsure mark changes, the song's mark, its tray flag and its [Key BPM] name follow.

    python tools/keysh_addon_keys.py              # dry run: counts + Stem App/Logs/keysh-addon/plan-<time>.csv
    python tools/keysh_addon_keys.py --write      # write it (undo file in STATE/undo/keysh-addon/)
    python tools/keysh_addon_keys.py undo <file>  # take one run back out (keys, flags and names)

Left alone: songs whose key Andy picked, set songs, songs with no key check yet, files that aren't there.
Run it with the app's Python from the repo root, with nothing else moving files in Music Stems.
"""
import csv
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402
import keys  # noqa: E402

WHY = "keysh add-on"
CONF_BELOW = 0.6


def undo_dir() -> Path:
    return E.STATE / "undo" / "keysh-addon"


def candidates():
    for x in E.tray():
        try:
            s = E.rel_to_path(x["rel"])
        except (OSError, ValueError):
            continue
        if not s.is_file():
            continue
        m = E.mark_of(s)
        kc = m.get("key_check") or {}
        if m.get("key_by_andy") or m.get("locked") or m.get("confirmed") or not kc.get("key"):
            continue
        if float(kc.get("conf", 1.0) if kc.get("conf") is not None else 1.0) >= CONF_BELOW:
            continue
        yield x["rel"], s, m


def decide_again(s: Path, m: dict) -> tuple[dict, dict]:
    """(Keysh's fresh answer, the new decide() answer) for one song, the way keys.check works it out."""
    ks = keys.analyze(s)
    mik = (m.get("key_check") or {}).get("mik") or E.song_key(s)
    d = keys.decide(mik, ks)
    try:
        d = keys.with_chords(d, (m.get("key_check") or {}).get("chords"))
    except Exception:  # noqa: BLE001
        pass
    try:
        import stepset
        if stepset.on("keyChordFit"):
            d = keys.chord_fit(d, keys.bar_chords(s))
    except Exception:  # noqa: BLE001
        pass
    return ks, d


def plan(log=print) -> dict:
    out = {"write": [], "seen": 0, "why": Counter()}
    for rel, s, m in candidates():
        out["seen"] += 1
        try:
            ks, d = decide_again(s, m)
        except Exception as e:  # noqa: BLE001
            log(f"  {rel}: Keysh didn't read it ({e})")
            out["why"]["not read"] += 1
            continue
        was_unsure = bool((m.get("key_check") or {}).get("unsure"))
        moved = keys.parse(d["key"]) != keys.parse(m.get("key") or "")
        if moved or was_unsure != d["unsure"]:
            out["write"].append((rel, s, m, ks, d))
            out["why"]["key changes" if moved else "unsure mark changes"] += 1
            if was_unsure and not d["unsure"]:
                out["why"]["off the Unsure list"] += 1
        if out["seen"] % 100 == 0:
            log(f"  {out['seen']} read, {len(out['write'])} change")
    log(f"{out['seen']} songs read; {len(out['write'])} change: {dict(out['why'])}")
    return out


def write(p: dict) -> Path:
    import keyname
    undo_dir().mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    names = E.app_home() / "Logs" / "keysh-addon" / f"names-undo-{stamp}.json"
    names.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for rel, s, m, ks, d in p["write"]:
        row = E.tray_row(rel) or {}
        rows.append({"rel": rel, "key": m.get("key"), "key_check": m.get("key_check"), "flags": row.get("flags")})
        kc = {**ks, "mik": (m.get("key_check") or {}).get("mik"), **{k: d[k] for k in ("why", "relation", "options", "unsure")},
              "chords": d.get("chords"), **({"fit": d["fit"], "keysh_key": d["keysh_key"]} if d.get("fit") else {})}
        E.save_mark(s, key=d["key"], key_check=kc)
        E.tray_update(rel, flags=[f for f in row.get("flags") or [] if not f.startswith("key:")] + keys.flag(d))
        new = keyname.rename(s, names)
        if new is not None:
            rows[-1]["renamed"] = E.path_to_rel(new)
    f = undo_dir() / f"{stamp}.json"
    E._write(f, {"why": WHY, "names_undo": str(names), "songs": rows})
    return f


def undo(file) -> int:
    import chord_fit_keys  # same undo file shape: names back first, then keys and flags
    return chord_fit_keys.undo(file)


def main(argv):
    if argv[:1] == ["undo"]:
        print("put back", undo(argv[1]))
        return
    p = plan()
    out = E.app_home() / "Logs" / "keysh-addon"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / time.strftime("plan-%Y%m%d-%H%M%S.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["song", "old key", "new key", "was unsure", "unsure now", "why"])
        for rel, _, m, _, d in p["write"]:
            w.writerow([rel, m.get("key"), d["key"], bool((m.get("key_check") or {}).get("unsure")), d["unsure"], d["why"]])
    if "--write" in argv:
        print("written; undo:", write(p))
    else:
        print("dry run: nothing changed (add --write)")


if __name__ == "__main__":
    main(sys.argv[1:])
