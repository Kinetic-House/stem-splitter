# Lab: score each starting guess against Andy's finished 2-bar grooves (drum-groove-answers.json).
# Per song and in total: % of steps right per row (accent counts as a hit), and whether the guess has the snare on 2 and 4 where he does.
import json, sys
ans = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "drum-groove-answers.json"))["songs"]
done = [s for s in ans if s["done"]]
M = ("adtof", "sorter", "lars")
def same(a, b):
    a, b = "".join(a), "".join(b); return sum((x != "0") == (y != "0") for x, y in zip(a, b)), len(a)
def backbeat(bars):  # hits on beats 2 and 4 of both bars (16 steps a bar, 12 with triplets)
    return [bar[len(bar) // 4 * q] != "0" for bar in bars for q in (1, 3)]
tot = {m: {r: [0, 0] for r in ("kick", "snare", "hat")} for m in M}; bbt = {m: [0, 0] for m in M}
print(f"{len(done)} finished songs\n")
for s in done:
    g = s["groove"]; his = backbeat(g["snare"]["bars"]); line = []
    for m in M:
        pc = []
        for r in ("kick", "snare", "hat"):
            o, n = same(g[r]["bars"], g[r]["guess"][m]); tot[m][r][0] += o; tot[m][r][1] += n; pc.append(f"{100 * o / max(n, 1):3.0f}")
        mine = backbeat(g["snare"]["guess"][m]); ok = sum(a == b for a, b in zip(his, mine)); bbt[m][0] += ok; bbt[m][1] += len(his)
        line.append(f"{m} {'/'.join(pc)} bb {ok}/{len(his)}")
    print(f"{s['song'][-34:]:34s} | on 2&4: {s['backbeat'] or '-':6s} | " + " | ".join(line))
print()
for m in M:
    t = tot[m]; print(f"{m:7s} kick {100 * t['kick'][0] / t['kick'][1]:5.1f}%  snare {100 * t['snare'][0] / t['snare'][1]:5.1f}%  hat {100 * t['hat'][0] / t['hat'][1]:5.1f}%  backbeat {bbt[m][0]}/{bbt[m][1]}")
