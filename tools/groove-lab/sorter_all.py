"""Groove rule lab: quick drum-hit sorter v2 (lab commit 92f68d5) over each WHOLE drum stem in <lab>/songs.json.
Writes <lab>/hits/sorter/<sha1 of the stem path>.json: {snare: [per-beat snare strength 0..1.5], sep, sec}."""
import hashlib, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hits14v2 as H2
LAB = sys.argv[1]; OUT = os.path.join(LAB, "hits", "sorter"); os.makedirs(OUT, exist_ok=True)
for r in json.load(open(os.path.join(LAB, "songs.json"))):
    dst = os.path.join(OUT, hashlib.sha1(r["drm"].encode()).hexdigest()[:16] + ".json")
    if os.path.exists(dst): continue
    t0 = time.time()
    t, V, E = H2.hit_shapes(r["drm"])
    t = t - r["off"]  # onto the answer's timeline
    sc, sep = H2.per_beat(t, V, E, r["beats"], 4, r["downs"][0]) if len(t) else (None, 0.0)
    out = {"snare": None if sc is None else [round(float(x), 3) for x in sc], "sep": round(sep, 2), "sec": round(time.time() - t0, 2)}
    json.dump(out, open(dst, "w")); print(f"{out['sec']:5.1f}s sep {out['sep']:5.2f} {os.path.basename(r['drm'])}", flush=True)
