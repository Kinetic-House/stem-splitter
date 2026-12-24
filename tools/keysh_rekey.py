"""Move songs Scan already read onto Keysh's key (Andy 2026-12-23: "ok lets just use Keysh").

Since then Scan uses Keysh's key for every song it reads. Songs scanned before keep the key they had (Mixed In Key's
from the name or file info) until Andy says to move them. This counts them and, with --write, moves them: the
song's key becomes the Keysh key its last key check found. File names and the FLAC's file info are NOT touched.

    python tools/keysh_rekey.py                 # dry run: counts and a list, writes nothing
    python tools/keysh_rekey.py "Motown"        # dry run on one folder
    python tools/keysh_rekey.py --write         # write it
    python tools/keysh_rekey.py undo <file>     # take one run back out

Left alone: songs whose key Andy picked, the set-aside folder, songs with no key check yet (Scan reads them next time).
Old "MIK vs Keysh" ⚑ questions are dropped; a song where Keysh itself is unsure (under 0.5) asks instead.
Each run that writes keeps what it changed in STATE/undo/keysh-rekey/<time>.json.
Run it with the app's Python from the repo root.
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402
import keys  # noqa: E402

WHY = "keysh rekey"
from layout import SET_ASIDE as _SA  # noqa: E402
SET_ASIDE = _SA + "/"


def undo_dir() -> Path:
    return E.STATE / "undo" / "keysh-rekey"


def plan(prefix: str = "") -> dict:
    """{"write": [(rel, song, mark, old key, new key, decide())], "skip": {reason: [rel]}, "relation": Counter}."""
    pre = prefix.rstrip("/") + "/" if prefix else ""
    out = {"write": [], "skip": {}, "relation": Counter(), "old_flags": 0, "new_flags": 0}

    def skip(why, rel):
        out["skip"].setdefault(why, []).append(rel)

    for x in E.tray():
        rel = x["rel"]
        if not rel.startswith(pre):
            continue
        if rel.startswith(SET_ASIDE):  # the catalog's set-aside dupes: not in the Library, left alone (PR 471)
            skip("set aside", rel)
            continue
        try:
            s = E.rel_to_path(rel)
            m = E.mark_of(s) if s.is_file() else None
        except (OSError, ValueError):
            m = None
        if m is None:
            skip("file not found", rel)
            continue
        kc = m.get("key_check") or {}
        if m.get("key_by_andy"):
            skip("Andy picked the key", rel)
            continue
        if not kc.get("key"):
            skip("no key check yet", rel)
            continue
        old = E.key_used(s, m)
        d = keys.decide(kc.get("mik") or "", kc)
        old_flag = any(f.startswith("key:") for f in x.get("flags") or [])
        if keys.parse(old) == keys.parse(d["key"]) and old_flag == d["unsure"]:
            skip("already Keysh's", rel)
            continue
        out["relation"][keys.relation(old, d["key"])] += 1
        out["old_flags"] += old_flag
        out["new_flags"] += d["unsure"]
        out["write"].append((rel, s, m, old, d["key"], d))
    return out


def run(prefix: str = "", write: bool = False) -> dict:
    p = plan(prefix)
    changes = [w for w in p["write"] if keys.parse(w[3]) != keys.parse(w[4])]
    res = {"key would change" if not write else "key changed": len(changes),
           "by how far": dict(p["relation"]),
           "old MIK-vs-Keysh questions dropped": p["old_flags"], "Keysh-unsure questions": p["new_flags"],
           "left alone": {k: len(v) for k, v in p["skip"].items()}}
    if write and p["write"]:
        f = undo_dir() / (time.strftime("%Y%m%d-%H%M%S") + ".json")
        f.parent.mkdir(parents=True, exist_ok=True)
        tm = E.tray_map()
        E._write(f, {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "prefix": prefix,
                     "songs": [{"rel": rel, "key": m.get("key"), "key_check": m.get("key_check"),
                                "flags": (tm.get(rel) or {}).get("flags", [])} for rel, _, m, *_ in p["write"]]})
        for rel, s, m, _old, new, d in p["write"]:
            kc = {**m["key_check"], **{k: d[k] for k in ("why", "relation", "options", "unsure")}}
            E.save_mark(s, key=new, key_check=kc)
            fl = [g for g in (tm.get(rel) or {}).get("flags", []) if not g.startswith("key:")] + keys.flag(d)
            E.tray_update(rel, flags=fl)
        res["undo"] = str(f)
    res["songs"] = [f"{rel}: {old or '-'} -> {new}" for rel, _, _, old, new, _ in changes]
    return res


def undo(file) -> int:
    d = json.loads(Path(file).read_text())
    n = 0
    for e in d["songs"]:
        s = E.rel_to_path(e["rel"])
        m = E.mark_of(s) if s.is_file() else {}
        if m.get("key_by_andy"):  # Andy picked since: his pick stands
            continue
        E.save_mark(s, key=e["key"], key_check=e["key_check"])
        E.tray_update(e["rel"], flags=e["flags"])
        n += 1
    return n


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["undo"]:
        print(f"{undo(a[1])} songs put back")
        raise SystemExit(0)
    w = "--write" in a
    a = [v for v in a if v != "--write"]
    r = run(a[0] if a else "", write=w)
    songs = r.pop("songs")
    print(json.dumps(r, indent=1))
    if not w:
        print("\n".join(songs[:40]) + (f"\n… and {len(songs) - 40} more" if len(songs) > 40 else ""))
        print("Dry run: nothing written. Add --write to write.")
