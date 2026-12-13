"""Offline check of the parts finder (app/parts.py) on Andy's answered songs. Read-only (only the feature cache).
Run on the Mac from one-app/ with warp/.venv python:  python tools/parts_lab.py [out.json]
Checks what his marks can check:
  1. the part after 1.1.1 vs his Section (should equal the learned Section finder)
  2. part NAMES vs the part tags he put on his loop regions (Verse, Chorus, ...): the part the loop starts in
  3. part STARTS vs his warp markers tagged "New section" (and Section/Intro marks): found on the same bar?
plus part lengths and names over all songs, and a few songs' parts printed for a listen."""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import numpy as np  # noqa: E402

import engine as E  # noqa: E402
import parts as PT  # noqa: E402
import questions as Q  # noqa: E402

TAGMAP = {"Verse": "Verse", "Pre-chorus": "Pre-chorus", "Chorus": "Chorus", "Post-chorus": "Post-chorus", "Bridge": "Bridge",
          "Instrumental": "Instrumental", "Breakdown": "Breakdown", "Groove loop": "Groove"}
rows = []
sec_hit = sec_n = 0
name_ok, name_n, conf = 0, 0, Counter()
ns_hit, ns_bar, ns_n = 0, 0, 0
nt_n = nt_start = nt_bar = nt_name = 0
nconf = Counter()
lens, names = Counter(), Counter()
for rel, a in sorted(E.answer_key().items()):
    if a.get("drop") is None:
        continue
    s = E.rel_to_path(rel)
    if not s.exists():
        continue
    try:
        m = E.load_marks(s.parent).get(s.stem, {})
        b, d = Q._beats(s)
        beat = float(np.median(np.diff(b)))
        drop = float(a["drop"])
        own = PT.find(s, b, drop)
        if not own:
            print("no parts:", rel)
            continue
        sec = a.get("section")
        if sec is not None and len(own) > 1:
            after = [p for p in own if p["rel_bar"] > 0]
            sec_n += 1
            sec_hit += bool(after and abs(after[0]["t"] - float(sec)) <= min(0.15, 0.33 * beat))
        P = PT.find(s, b, drop, section_t=float(sec) if sec is not None else None,
                    intro_t=m.get("intro_time"))  # around his own marks, as confirmed songs will get
        for p in P:
            lens[p["end"] - p["bar"]] += 1
            names[p["name"]] += 1
        i0 = int(np.argmin(abs(b - drop)))

        def t_of(bt):
            k = i0 + float(bt)
            return float(np.interp(k, np.arange(len(b)), b))

        def part_at(t):
            got = [p for p in P if p["t"] <= t + 0.5 * beat]
            return got[-1] if got else None
        tags = m.get("note_tags") or {}
        for rid in ("secA", "secB"):
            g = m.get(rid)
            tg = [TAGMAP[x] for x in (tags.get(rid) or []) if x in TAGMAP]
            if not g or not tg:
                continue
            p = part_at(t_of(g[0]))
            got = p["name"] if p else "none"
            got_c = "Groove" if got.startswith("Groove") else got
            name_n += 1
            ok = got_c in tg
            name_ok += ok
            conf[(tg[0], got_c)] += 1
        # his free-text notes on markers that name a part ("pre chorus", "verse 2", "chorus starts")
        import re as _re
        for key, txt in (m.get("notes") or {}).items():
            t_ = (txt or "").lower().replace("-", " ")
            nm = next((NM for pat, NM in ((r"pre ?chorus", "Pre-chorus"), (r"post ?chorus", "Post-chorus"), (r"chorus|hook", "Chorus"),
                                          (r"verse", "Verse"), (r"bridge", "Bridge"), (r"solo|instrumental", "Instrumental"),
                                          (r"breakdown", "Breakdown"), (r"outro", "Outro"), (r"intro", "Intro")) if _re.search(pat, t_)), None)
            if not nm:
                continue
            if key.startswith("w:"):
                t = t_of(float(key[2:]))
            elif key == "section" and sec is not None:
                t = float(sec)
            elif key == "drop":
                t = drop
            else:
                continue
            nt_n += 1
            dd = min((abs(p["t"] - t) for p in P), default=99)
            nt_start += dd <= 0.5 * beat
            nt_bar += dd <= 4.2 * beat
            p = part_at(t)
            got = p["name"] if p else "none"
            nt_name += got == nm
            nconf[(nm, got)] += 1
        for key, tg in tags.items():
            if key.startswith("w:") and "New section" in (tg or []):
                t = t_of(float(key[2:]))
                ns_n += 1
                dd = min((abs(p["t"] - t) for p in P), default=99)
                ns_hit += dd <= 0.5 * beat
                ns_bar += dd <= 4.2 * beat
        rows.append({"rel": rel, "parts": [{k: p[k] for k in ("label", "rel_bar", "end", "t")} for p in P]})
    except Exception as e:  # noqa: BLE001
        print("skip", rel, repr(e))
res = {"songs": len(rows), "section_first_part": f"{sec_hit}/{sec_n}",
       "names_vs_loop_tags": f"{name_ok}/{name_n}", "name_confusion (his, app)": {f"{k[0]} -> {k[1]}": v for k, v in conf.most_common()},
       "new_section_tags_on_a_start": f"{ns_hit}/{ns_n} (within a bar {ns_bar})",
       "named_notes": {"n": nt_n, "start_exact": nt_start, "start_within_bar": nt_bar, "name_right": nt_name,
                       "confusion (his, app)": {f"{k[0]} -> {k[1]}": v for k, v in nconf.most_common()}},
       "part_lengths": dict(sorted(lens.items())), "names": dict(names.most_common())}
print(json.dumps(res, indent=1))
for r in rows[:8]:
    print(Path(r["rel"]).stem[:60], " | ".join(f"{p['label']}@{p['rel_bar']}" for p in r["parts"]))
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(json.dumps({**res, "rows": rows}, indent=1, default=str))
