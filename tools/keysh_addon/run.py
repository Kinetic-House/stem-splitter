"""Keysh 1.2.0 on each sample song (whole song, tuning on), one process. Appends scores.jsonl; resumable."""
import json, sys, time
import numpy as np, keysh
S = json.load(open("sample.json")); n = int(sys.argv[1]) if len(sys.argv) > 1 else len(S)
done = set()
try: done = {json.loads(l)["id"] for l in open("scores.jsonl")}
except FileNotFoundError: pass
k = keysh.Keysh(); t0 = time.time(); c = 0
with open("scores.jsonl", "a") as out:
    for r in S[:n]:
        if r["id"] in done: continue
        try:
            x = k.analyze(r["path"], tuning=True)
            pr = lambda e: (lambda p: [float(p[q]) for q in keysh.KEYS] if isinstance(p, dict) else [float(v) for v in p])(e.probabilities) if e is not None else None
            rec = dict(id=r["id"], song=pr(x.song), open=pr(x.opening), close=pr(x.closing), notes=x.notes if isinstance(x.notes, dict) else (None if x.notes is None else [float(v) for v in np.ravel(x.notes)]),
                       cents=x.tuning_cents, conf=x.confidence, short=x.short, major_p=x.major_probability)
        except Exception as e:
            rec = dict(id=r["id"], error=str(e)[:200])
        out.write(json.dumps(rec) + "\n"); out.flush(); c += 1
print(f"{c} songs in {time.time()-t0:.0f} s")
