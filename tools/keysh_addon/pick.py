"""Sample: every song with an MIK key and Keysh conf<0.6, plus a spread of 0.6+ ones. Writes sample.json."""
import json, sys, random, re
from pathlib import Path
sys.path.insert(0, "/Users/andyricardo/Documents/Stem Extractor/one-app/app")
import engine as E
home = E.app_home() / "Notebooks"; root = Path("/Volumes/Andy 4TB")
out = []
for row in json.load(open("/Users/andyricardo/Documents/Stem Extractor/state/app/tray.json")):
    p = E.rel_to_path(row["rel"])
    if not p.is_file(): continue
    m = E.mark_of(p); kc = m.get("key_check") or {}
    c = kc.get("conf", kc.get("confidence"))
    if c is None or not kc.get("mik"): continue
    out.append(dict(id=row["rel"], path=str(p), artist=p.name.split(" - ")[0].strip().lower(), genre="/".join(row["rel"].split("/")[:2]),
                    mik=kc["mik"], app_key=kc.get("key"), whole=kc.get("whole"), conf=float(c), unsure=bool(kc.get("unsure")),
                    andy=m.get("key") if m.get("key_by_andy") else None))
random.seed(1)
lo = [r for r in out if r["conf"] < 0.6]; hi = [r for r in out if r["conf"] >= 0.6]
s = lo + random.sample(hi, min(len(hi), 700))
json.dump(s, open("sample.json", "w"), indent=0)
print(len(out), "with MIK and file;", len(lo), "conf<0.6 +", len(s) - len(lo), "0.6+ =", len(s))
