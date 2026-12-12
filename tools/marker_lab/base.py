import sys; sys.path.insert(0,'.')
from lab import *
import lab
def run(name):
    s = MROOT / name
    b, d, note = beats_for(s)
    t, how, _ = lab.suggest_drop(s, b, d)
    seen = dict(lab.DROP_SEEN.get(str(s), {}))
    try: seen["vocal"] = lab.vocal_drop(s, b, d)
    except Exception as e: seen["vocal"] = None; seen["verr"]=str(e)[:40]
    v = lab.vote_drop(t, seen, b)
    return s, b, d, note, t, how, seen, v
if __name__ == "__main__":
    ok = n = 0
    for name, tr in sorted(TRUTH.items()):
        if name not in BEATS: print("MISSING beats", name); continue
        try: s, b, d, note, t, how, seen, v = run(name)
        except Exception as e: print("ERR", name, repr(e)[:100]); continue
        beat = float(np.median(np.diff(b))); tol = min(0.15, 0.33*beat)
        line = f"{name[:42]:42s} bpm={60/beat:5.1f} "
        if "drop" in tr:
            n += 1; good = abs(v - tr["drop"]) <= tol; ok += good; res = 'OK ' if good else 'OFF %+.1fb' % ((v-tr['drop'])/beat)
            line += f"truth={tr['drop']:7.2f} vote={v:7.2f} {res} "
        else: line += f"truth=   -    vote={v:7.2f}     "
        line += f"g={seen.get('groove')} d={seen.get('density')} v={seen.get('vocal')} {seen.get('verr','')}"
        if "section" in tr:
            cl = lab.section_clues(s, b, d, tr.get("drop", v))
            line += f" | SEC truth={tr['section']:.2f} " + " ".join(f"{k[0]}={x if x is None else round(x,2)}" for k, x in cl.items())
        print(line, "|", note[:40])
    print(f"Drops right {ok}/{n}")
