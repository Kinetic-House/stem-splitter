"""Old vs new boards, Easy pile (held out) and clash list for Andy's 14 Dec rules. Writes only the JSON given."""
import sys, os, json
sys.path.insert(0, "app"); sys.path.insert(0, ".")
import numpy as np
import scoreboard as SB
import rules14 as R14
E = SB.E
bn = os.path.basename
old, new = (json.load(open(p)) for p in sys.argv[1:3])
out_p = sys.argv[3]
MAIN = {"one": "rule 14 Dec", "intro": "rules 14 Dec", "pickup": "rules 14 Dec", "parts": "rules 14 Dec",
        "fills": "rules 14 Dec", "loops": "rules 14 Dec", "tempo": "today", "next": None}
rep = {"markers": {}, "errors": {"old": old.get("errors"), "new": new.get("errors")},
       "skipped": {"old": old.get("skipped"), "new": new.get("skipped")}, "secs": {"old": old.get("secs"), "new": new.get("secs")}}
for mk, M in new["markers"].items():
    O = old["markers"].get(mk, {}).get("finders", {}).get("today", {})
    f = M["finders"].get(MAIN[mk]) if MAIN[mk] else None
    r = {"old": {k: O.get(k) for k in ("right", "of", "bar", "extra")},
         "new": {k: f.get(k) for k in ("right", "of", "bar", "extra")} if f else "removed",
         "all": {n: (g["right"], g["of"], g["bar"], g["extra"]) for n, g in M["finders"].items()}}
    if f:
        os_, ns = O.get("songs", {}), f["songs"]
        tr = M.get("truth", {})
        def g(x, k): return x.get(k, {})
        gained = [k for k in ns if g(ns, k).get("r", 0) > g(os_, k).get("r", 0)]
        lost = [k for k in ns if g(ns, k).get("r", 0) < g(os_, k).get("r", 0)]
        row = lambda k: {"song": bn(k), "andy": tr.get(k), "old": g(os_, k).get("g"), "new": g(ns, k).get("g"),
                         "old_right": g(os_, k).get("r"), "new_right": g(ns, k).get("r"), "of": g(ns, k).get("of")}
        r["gained"], r["lost"] = [row(k) for k in gained], [row(k) for k in lost]
    rep["markers"][mk] = r

# Easy pile: a song is Easy when, on the OTHER answered songs of its kind (start type + feel), The One and the parts
# came out right 9 in 10 (at least 10 of them); "right" = new One right and, where he set parts, 90% of them right
one = new["markers"]["one"]["finders"]["rule 14 Dec"]["songs"]
parts = new["markers"].get("parts", {}).get("finders", {}).get("rules 14 Dec", {}).get("songs", {})
ok = {}
for k, v in one.items():
    p = parts.get(k)
    ok[k] = bool(v["r"]) and (p is None or not p["of"] or p["r"] / p["of"] >= 0.9)
kind = {}
clash = []
with SB.dry():
    for k in one:
        try:
            s = E.rel_to_path(k)
            b, d, _ = E.beats_for(s)
            kind[k] = (E.song_opening(s, np.asarray(b, float)), E.mark_of(s).get("feel") or "straight")
        except Exception as e:  # noqa: BLE001
            kind[k] = ("?", str(e)[:40])
    # clash list: confirmed songs where the new One or Intro differ from what's saved
    nb = E._nb()
    for f in sorted((nb.home() / "songs").glob("*/*.json")):
        try:
            dj = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        m = dj.get("marks") or {}
        if not m.get("confirmed") or m.get("drop") is None:
            continue
        ps = [p for p in nb.paths_of(dj["id"]) if p.exists()]
        if not ps:
            continue
        s = ps[-1]
        try:
            b, d, _ = E.beats_for(s)
            b, d = np.asarray(b, float), np.asarray(d, float)
            bar = float(np.median(np.diff(b))) * E.bar_len(s)
            n1 = E.one_by_rule(s, b, d)
            o1 = float(m["drop"])
            ni = R14.intro(s, b, n1 if n1 is not None else o1)
            oi = m.get("intro_time") if m.get("intro") not in (None, "none", "pickup") else None
        except Exception as e:  # noqa: BLE001
            clash.append({"song": s.name, "error": f"{type(e).__name__}: {e}"[:100]})
            continue
        row = {"song": s.name}
        if n1 is None or abs(n1 - o1) > 0.15:
            row["one"] = {"old": round(o1, 3), "new": None if n1 is None else round(n1, 3),
                          "bars": None if n1 is None else round((n1 - o1) / bar, 1)}
        if (ni is None) != (oi is None) or (ni is not None and abs(ni - float(oi)) > 0.15):
            row["intro"] = {"old": None if oi is None else round(float(oi), 3), "new": None if ni is None else round(ni, 3),
                            "bars": None if ni is None or oi is None else round((ni - float(oi)) / bar, 1)}
        if len(row) > 1:
            clash.append(row)
        rep.setdefault("confirmed_checked", 0)
        rep["confirmed_checked"] += 1
easy = []
for k in one:
    peers = [x for x in one if x != k and kind.get(x) == kind.get(k)]
    if len(peers) >= 10 and sum(ok[x] for x in peers) / len(peers) >= 0.9:
        easy.append(k)
groups = {}
for k in one:
    g = groups.setdefault(" / ".join(map(str, kind.get(k, ("?",)))), [0, 0])
    g[0] += 1
    g[1] += ok[k]
rep["easy"] = {"count": len(easy), "right": sum(ok[k] for k in easy), "songs": [bn(k) for k in easy],
               "kinds": {g: {"songs": n, "right": r} for g, (n, r) in sorted(groups.items(), key=lambda x: -x[1][0])}}
rep["clash"] = clash
# The One and Intro without the songs Andy moved to the new rule (old answers that followed old rules, 18:20)
OVER = ("Two Weeks", "Hide")
for mk in ("one", "intro"):
    M = new["markers"][mk]
    rep["markers"][mk]["without_overridden"] = {
        n: {"right": sum(v["r"] for k, v in f["songs"].items() if not any(o in k for o in OVER)),
            "of": sum(v["of"] for k, v in f["songs"].items() if not any(o in k for o in OVER)),
            "bar": sum(v["b"] for k, v in f["songs"].items() if not any(o in k for o in OVER))}
        for n, f in M["finders"].items()}
    rep["markers"][mk]["overridden_in_answers"] = [k for k in M.get("truth", {}) if any(o in k for o in OVER)]
json.dump(rep, open(out_p, "w"), indent=1, default=str)
for mk, r in rep["markers"].items():
    print(mk, "old", r["old"], "new", r["new"], "gained", len(r.get("gained", [])), "lost", len(r.get("lost", [])))
print("easy", rep["easy"]["count"], "right", rep["easy"]["right"])
print("kinds", rep["easy"]["kinds"])
for mk in ("one", "intro"):
    print(mk, "without overridden", rep["markers"][mk]["without_overridden"], rep["markers"][mk]["overridden_in_answers"])
print("clash", len(clash), "of confirmed", rep.get("confirmed_checked"))
