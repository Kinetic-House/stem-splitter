"""Groove rule lab, report: per variant right / within a bar, fixes and breaks vs today, paths, time per song; the
winner's disagreement list -> <out>/groove-rule-disagree.json and .md. Usage: report.py <lab> <out dir>"""
import json
import sys
from pathlib import Path

import numpy as np

LAB, OUT = Path(sys.argv[1]), Path(sys.argv[2])
R = json.loads((LAB / "results.json").read_text())
names = list(R[0]["g"])
summ = {}
for k in names:
    g = [x["g"][k] for x in R]
    summ[k] = {"right": sum(y["right"] for y in g), "near": sum(y["near"] for y in g), "of": len(R)}
    if k != "today":
        summ[k]["fixes"] = sum(1 for x in R if x["g"][k]["right"] and not x["g"]["today"]["right"])
        summ[k]["breaks"] = sum(1 for x in R if x["g"]["today"]["right"] and not x["g"][k]["right"])
        summ[k]["paths"] = {p: sum(1 for y in g if y.get("path") == p) for p in ("backbeat", "singer", "none")}
        summ[k]["errors"] = sum(1 for y in g if y.get("err"))
        summ[k]["sec_per_song"] = round(float(np.mean([y["sec"] for y in g])), 2)
summ["today"]["sec_per_song"] = round(float(np.mean([x["today_sec"] for x in R])), 2)
win = max((k for k in names if k != "today"), key=lambda k: (summ[k]["right"], summ[k]["near"]))
dis = []
for x in R:
    g = x["g"][win]
    if g["right"]:
        continue
    dis.append({"rel": x["rel"], "andy": round(x["andy"], 2), "rule": None if g["t"] is None else round(g["t"], 2),
                "bars_apart": g["bars"], "reason": g.get("path", "none"), "today_right": bool(x["g"]["today"]["right"]),
                "backbeat_bars": g.get("backbeat_bars"), "gone": x["gone"]})
dis.sort(key=lambda d: (d["reason"], abs(d["bars_apart"] or 999)))
(OUT / "groove-rule-disagree.json").write_text(json.dumps({"winner": win, "summary": summ, "songs": dis}, indent=1))


def mmss(t):
    return "none" if t is None else f"{int(t // 60)}:{t % 60:05.2f}"


md = [f"# Groove rule: where the winner ({win}) disagrees with Andy's set Groove", "",
      "| variant | right | within a bar | of | fixes vs today | breaks vs today | backbeat / singer / none | s per song |",
      "|---|---|---|---|---|---|---|---|"]
for k, s in summ.items():
    p = s.get("paths", {})
    md.append(f"| {k} | {s['right']} | {s['near']} | {s['of']} | {s.get('fixes', '')} | {s.get('breaks', '')} | "
              + (f"{p.get('backbeat')} / {p.get('singer')} / {p.get('none')}" if p else "") + f" | {s['sec_per_song']} |")
md += ["", f"{len(dis)} songs where {win} lands somewhere else than Andy's Groove (bars apart: + is later).", "",
       "| song | Andy | rule | bars apart | path | today right |", "|---|---|---|---|---|---|"]
for d in dis:
    md.append(f"| {Path(d['rel']).stem} | {mmss(d['andy'])} | {mmss(d['rule'])} | {d['bars_apart']} | {d['reason']} | {'yes' if d['today_right'] else ''} |")
(OUT / "groove-rule-disagree.md").write_text("\n".join(md) + "\n")
print(json.dumps(summ, indent=1)); print("winner", win, len(dis), "disagree")
