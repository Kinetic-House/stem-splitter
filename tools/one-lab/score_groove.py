# Lab: score each starting guess against Andy's finished 2-bar grooves in drum-groove-answers.json (% of steps right per row; accent counts as a hit)
import json, sys
ans = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "drum-groove-answers.json"))["songs"]
done = [s for s in ans if s["done"]]
def same(a, b): a, b = "".join(a), "".join(b); return sum((x != "0") == (y != "0") for x, y in zip(a, b)), len(a)
print(f"{len(done)} finished songs")
for m in ("sorter", "adtof", "lars"):
    row = {}
    for r in ("kick", "snare", "hat"):
        ok = n = 0
        for s in done: o, k = same(s["groove"][r]["bars"], s["groove"][r]["guess"][m]); ok += o; n += k
        row[r] = 100 * ok / max(n, 1)
    print(f"{m:7s} kick {row['kick']:5.1f}%  snare {row['snare']:5.1f}%  hat {row['hat']:5.1f}%")
