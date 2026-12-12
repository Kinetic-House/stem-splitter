"""The app asks Andy questions per song type (ADR 0074, Andy 2026-12-12 19:08-19:20).

After a batch, every unsure (Check / Hard) song gets a type: how it opens (cold start, pickup start, drum intro,
grooving intro, quiet intro, no drums) and the first thing it's unsure about, in this order: Drop, Section, tempo
feel, key. For each type the app picks 5 songs and asks one question per song: hear 4 bars from A and from B, tap
A, B or Neither (Neither plays C; if C is wrong too, Andy drags the marker). After the 5th answer of a type the app
shows what it learned (your 5 right now -> with the new numbers, how many songs would move, which got worse) and
Andy taps Use it or Keep old. Use it re-places markers only on that type's unconfirmed songs (old warps kept in
asd-history). What a type learned is kept in the folder's preset, so a new folder only asks the types it hasn't
learned. Answering never confirms a song.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np

import engine as E

QFILE = E.STATE / "questions.json"
TOPICS = ("meter", "tempo", "drop", "section", "key")  # ADR 0075: "in 4 or slow 12/8?" before anything else  # Andy 19:3x (speed review): "70 or 140?" before the Drop question
TOPIC_NAME = {"meter": "In 4 or 12/8", "drop": "Drop", "section": "Section", "tempo": "Tempo feel", "key": "Key"}
LEARN_KEY = {"meter": "meter", "drop": "drop", "section": "section", "tempo": "feel", "key": "key"}
PER_ROUND = 5
AGREE_STOP = 3  # Andy 19:3x: a type stops once 3 answers in a row agree
MORE_AT = 10  # after Use it, one more round of 5 when 10+ songs of the type are still unsure
BUSY = {"running": False, "step": "", "done": 0, "total": 0, "error": None}
QLOCK = threading.RLock()


# ---------- what a song is unsure about ----------
def topics_of(x: dict) -> list:
    """The song's unsure topics, in asking order (from its pile reasons and flags)."""
    got = set()
    for w in (x.get("pile_why") or []) + (x.get("flags") or []):
        w = w.lower()
        if "12/8" in w or "in 4 or in 3" in w:
            got.add("meter")
        elif w.startswith("key"):
            got.add("key")
        elif "tempo" in w or "70 or 140" in w or "half" in w and "double" in w:
            got.add("tempo")
        elif w.startswith("section"):
            got.add("section")
        elif "drop" in w or w.startswith("count"):
            got.add("drop")  # a shaky count is checked through its Drop (ADR 0075)
    return [t for t in TOPICS if t in got]


def _unsure(x: dict, prefix: str) -> bool:
    return (x.get("st") == "done" and not x.get("reviewed") and x.get("pile") in ("hard", "check")
            and (not prefix or x["rel"].startswith(prefix)))


def _beats(song: Path):
    c = E._cached_beats(song)
    if c is None:
        b, d, _ = E.beats_for(song)
    else:
        b, d = np.asarray(c[0], float), np.asarray(c[1], float)
    return b, d


def _mark(song: Path) -> dict:
    return E.load_marks(song.parent).get(song.stem, {})


def opening_of(x: dict) -> str | None:
    """The song's opening type (kept on the tray row once worked out)."""
    if x.get("opening"):
        return x["opening"]
    s = E.rel_to_path(x["rel"])
    m = _mark(s)
    if m.get("drop") is None or not s.is_file():
        return None
    b, _ = _beats(s)
    op = E.song_opening(s, b, float(m["drop"]))
    E.tray_update(x["rel"], opening=op)
    return op


def type_key(op: str, topic: str) -> str:
    return f"{op}:{topic}"


def type_label(tk: str) -> str:
    op, topic = tk.split(":")
    return f"{E.OPENINGS.get(op, op)} songs · {TOPIC_NAME[topic]}"


# ---------- the plan: which songs get asked ----------
def _load() -> dict:
    return E._read(QFILE, {})


def _save(q: dict):
    E._write(QFILE, q)


def _folder_rel(prefix: str) -> str:
    return prefix.rstrip("/")


def learned(prefix: str) -> dict:
    """{opening: {drop, section, feel, key}} for the folder (its preset), else app-wide."""
    try:
        return E.settings(E.rel_to_path(_folder_rel(prefix))).get("typeLearned") or {} if prefix else \
            E.settings().get("typeLearned") or {}
    except Exception:  # noqa: BLE001
        return E.settings().get("typeLearned") or {}


def save_learned(prefix: str, op: str, topic: str, val):
    """Keep what a type learned in the folder's preset (ADR 0074 point 9), or app-wide when it has none."""
    raw = E._read(E.STATE / "settings.json", {})
    name = (raw.get("folder_tuning") or {}).get(_folder_rel(prefix))
    if name and name in (raw.get("tunings") or {}):
        tl = raw["tunings"][name].setdefault("settings", {}).setdefault("typeLearned", {})
    else:
        tl = raw.setdefault("typeLearned", {})
    tl.setdefault(op, {})[LEARN_KEY[topic]] = val
    E._write(E.STATE / "settings.json", raw)


def build(prefix: str) -> dict:
    """Group the folder's unsure songs into types and pick 5 per type (background: works out openings)."""
    if BUSY["running"]:
        return {"error": "busy"}
    pool = [x for x in E.tray() if _unsure(x, prefix)]
    BUSY.update(running=True, step="Sorting unsure songs into types", done=0, total=len(pool), error=None)

    def go():
        try:
            for x in pool:
                try:
                    opening_of(x)
                except Exception as e:  # noqa: BLE001
                    E._log(f"{Path(x['rel']).name}: type not found ({e})")
                BUSY["done"] += 1
            _plan(prefix)
        except Exception as e:  # noqa: BLE001
            BUSY["error"] = str(e)
        finally:
            BUSY.update(running=False, step="")
    threading.Thread(target=go, daemon=True).start()
    return {"n": len(pool)}


def _members(prefix: str, tk: str, asked: set) -> list:
    """Unsure songs of this type (not yet asked)."""
    op, topic = tk.split(":")
    out = []
    for x in E.tray():
        if not _unsure(x, prefix) or x["rel"] in asked or x.get("opening") != op:
            continue
        t = [t for t in topics_of(x) if t not in (x.get("asked") or [])]
        if t and t[0] == topic:
            out.append(x)
    return out


def _pick(members: list, n: int) -> list:
    """The most typical songs of the type: from its commonest reasons first, taking turns between reasons."""
    groups: dict = {}
    for x in sorted(members, key=lambda x: x["rel"]):
        groups.setdefault((x.get("pile_why") or ["?"])[0].split(" (")[0], []).append(x["rel"])
    order = sorted(groups, key=lambda k: -len(groups[k]))
    out = []
    while len(out) < n and any(groups[k] for k in order):
        for k in order:
            if groups[k] and len(out) < n:
                # the middle of the list (by name) rather than the first: spreads over artists
                out.append(groups[k].pop(len(groups[k]) // 2))
    return out


def _plan(prefix: str):
    with QLOCK:
        q = _load()
        plan = q.get(prefix) or {}
        lr = learned(prefix)
        asked = {r for t in plan.values() for r in t.get("rels", [])}
        learn_later = []
        keys = set()
        for x in E.tray():
            if _unsure(x, prefix) and x.get("opening"):
                t = [t for t in topics_of(x) if t not in (x.get("asked") or [])]
                if t:
                    keys.add(type_key(x["opening"], t[0]))
        for tk in keys:
            op, topic = tk.split(":")
            if tk in plan or LEARN_KEY[topic] in (lr.get(op) or {}):
                continue  # already asked, or a type this folder's preset has learned
            mem = _members(prefix, tk, asked)
            pre = _marked(op) if topic in ("drop", "section") else 0  # songs he already marked count (Andy 19:3x)
            rels = _pick(mem, max(0, PER_ROUND - pre))
            if rels or pre >= PER_ROUND:
                plan[tk] = {"rels": rels, "answers": {}, "round": 1, "status": "asking" if rels else "learning",
                            "size": len(mem), "pre": min(pre, PER_ROUND)}
                if not rels:
                    learn_later.append(tk)
        q[prefix] = plan
        _save(q)
    for tk in learn_later:
        learn(prefix, tk)


def _marked(op: str) -> int:
    """Songs of this opening already in the answer key (he marked them himself)."""
    by = {x["rel"]: x.get("opening") for x in E.tray()}
    return sum(1 for r, a in E.answer_key().items() if a.get("drop") is not None and by.get(r) == op)


def state(prefix: str) -> dict:
    """What the library shows: each type with its 5 songs, answers, and result."""
    plan = _load().get(prefix) or {}
    types = []
    for tk, t in plan.items():
        left = [r for r in t["rels"] if r not in t["answers"]]
        still = len(_members(prefix, tk, set())) if t["status"] == "used" else 0
        types.append({"key": tk, "label": type_label(tk), "rels": t["rels"], "left": left, "answered": len(t["answers"]),
                      "size": t.get("size", len(t["rels"])), "pre": t.get("pre", 0),
                      "round": t.get("round", 1), "status": t["status"], "result": t.get("result"),
                      "more": t["status"] == "used" and t.get("round", 1) < 2 and still >= MORE_AT, "still": still})
    order = {k: i for i, k in enumerate(TOPICS)}  # biggest type first (Andy 19:3x), then tempo, Drop, Section, key
    types.sort(key=lambda y: (y["status"] not in ("asking", "result"), -y["size"], order[y["key"].split(":")[1]]))
    return {"types": types, "busy": dict(BUSY), "planned": prefix in _load(),
            "ask": [r for y in types if y["status"] == "asking" for r in y["left"]]}


def _type_of(prefix: str, rel: str, plan=None):
    """The song's type: the one still waiting for its answer (a tempo-unsure song is asked tempo, then its Drop)."""
    plan = plan if plan is not None else (_load().get(prefix) or {})
    hits = [(tk, t) for tk, t in plan.items() if rel in t["rels"]]
    hits.sort(key=lambda h: (rel in h[1]["answers"], TOPICS.index(h[0].split(":")[1])))
    return hits[0] if hits else (None, None)


def _prefix_of(rel: str, prefix: str | None = None) -> str | None:
    """The plan the song is asked in: the open folder's when given, else the most specific one holding it."""
    q = _load()
    if prefix is not None and any(rel in t["rels"] for t in (q.get(prefix) or {}).values()):
        return prefix
    hits = [p for p, plan in q.items() if any(rel in t["rels"] for t in plan.values())]
    return max(hits, key=len) if hits else None


# ---------- one question ----------
def _other(xs: list, tol: float, *cands):
    for c in cands:
        if c is not None and all(abs(float(c) - float(v)) > tol for v in xs):
            xs.append(round(float(c), 3))
    return xs


def question(rel: str, prefix: str | None = None) -> dict | None:
    prefix = _prefix_of(rel, prefix)
    if prefix is None:
        return None
    tk, t = _type_of(prefix, rel)
    op, topic = tk.split(":")
    s = E.rel_to_path(rel)
    m = _mark(s)
    x = next((y for y in E.tray() if y["rel"] == rel), {})
    b, d = _beats(s)
    beat = float(np.median(np.diff(b)))
    out = {"rel": rel, "type": tk, "label": type_label(tk), "topic": topic, "n": t["rels"].index(rel) + 1,
           "of": len(t["rels"]), "answered": t["answers"].get(rel), "drop": m.get("drop"),
           "why": "; ".join(x.get("pile_why") or [])}
    if topic == "drop":
        opts = [round(float(v), 3) for v in (x.get("choices") or [])] or [round(float(m.get("drop") or b[0]), 3)]
        if len(opts) < 3:  # the groove finder's other candidates, then a bar either side
            try:
                ks = E._groove_drop(b, d, E._beat_levels(s, b), None, every=True, n=E.bar_len(s)) or []
            except Exception:  # noqa: BLE001
                ks = []
            _other(opts, 0.5 * beat, *[b[k] for k in ks][:4])
            i0 = int(np.argmin(abs(b - opts[0])))
            _other(opts, 0.5 * beat, *(b[i] for i in (i0 + 4, i0 - 4) if 0 <= i < len(b)))
        out.update(q="Which one is the Drop?", opts=opts[:3])
    elif topic == "section":
        dr = float(m.get("drop") or 0)
        sec = m.get("section")
        opts = [round(float(v), 3) for v in (x.get("sec_choices") or [])]
        if sec is not None:
            _other(opts, 0.5 * beat, sec[1] if isinstance(sec, list) else sec)
        i0 = int(np.argmin(abs(b - dr)))
        _other(opts, 0.5 * beat, *(b[i] for i in (i0 + 32, i0 + 16, i0 + 64) if i < len(b)))
        out.update(q="Where does the Section start? (the singer comes in or the band changes)", opts=opts[:3])
    elif topic == "meter":
        bpm = 60.0 / beat
        waltz = bpm < 120  # tracked at the real beat: bars of 3, not a 12/8
        out.update(q=f"In 4, or in 3 like a waltz? (listen with the click)" if waltz else
                   f"In 4 at {bpm:.0f} BPM, or a slow 12/8 at {bpm / 3:.0f}? (listen with the click)",
                   bpm=round(bpm, 2), felt=round(bpm / 3, 2), waltz=waltz, opts=[round(float(m.get("drop") or b[0]), 3)] * 2)
    elif topic == "tempo":
        bpm = 60.0 / beat
        alt = "half" if bpm >= 100 else "double"
        out.update(q=f"Is it {bpm:.0f} or {bpm / 2 if alt == 'half' else bpm * 2:.0f} BPM? (listen with the click)",
                   bpm=round(bpm, 2), alt=alt, opts=[round(float(m.get("drop") or b[0]), 3)] * 2)
    else:
        kc = m.get("key_check") or {}
        ko = [o["key"] for o in kc.get("options") or []][:3]
        rel_ = kc.get("relation")
        out.update(q="Happy or moody?" if rel_ in ("relative", "same root") else "Which key?", keys=ko,
                   happy=rel_ in ("relative", "same root"))
    return out


def answer(rel: str, pick: str, value=None, prefix: str | None = None) -> dict:
    """Andy answered (A / B / C / drag for a marker, A / B for tempo, the key for key). The marker itself was already
    moved by the song view (same as tapping a choice); this keeps the answer and moves the questions on."""
    prefix = _prefix_of(rel, prefix)
    if prefix is None:
        return {"error": "not a question song"}
    with QLOCK:
        q = _load()
        tk, t = _type_of(prefix, rel, q[prefix])
        topic = tk.split(":")[1]
        t["answers"][rel] = {"pick": pick, "value": value, "at": time.strftime("%Y-%m-%d %H:%M")}
        x = next((y for y in E.tray() if y["rel"] == rel), {})
        E.tray_update(rel, asked=sorted(set(x.get("asked") or []) | {topic}))
        if topic in ("tempo", "meter") and "drop" in topics_of(x):  # then its Drop question, in its type's 5 (Andy 19:3x)
            dk = type_key(tk.split(":")[0], "drop")
            d = q[prefix].get(dk)
            if d is None:
                q[prefix][dk] = {"rels": [rel], "answers": {}, "round": 1, "status": "asking", "size": 1, "pre": 0}
            elif d["status"] == "asking" and rel not in d["rels"]:
                waiting = [r for r in d["rels"] if r not in d["answers"]]
                if len(d["rels"]) >= PER_ROUND - d.get("pre", 0) and waiting:
                    d["rels"].remove(waiting[-1])
                d["rels"].append(rel)
        picks = [a["pick"] for a in t["answers"].values()]
        agree = len(picks) >= AGREE_STOP and len(set(picks[-AGREE_STOP:])) == 1 and picks[-1] != "drag"
        done = len(t["answers"]) >= len(t["rels"]) or agree
        if agree and len(t["answers"]) < len(t["rels"]):
            t["rels"] = [r for r in t["rels"] if r in t["answers"]]  # the rest aren't needed
            t["stopped_early"] = True
        if done:
            t["status"] = "learning" if topic != "key" else "done"
        _save(q)
    if topic == "meter":  # kept on the song so it's never asked again; 12/8 re-grids it at the felt beat now
        if pick == "B" and _slow(rel):  # in 3: the finders count bars of 3 and look again
            E.save_mark(E.rel_to_path(rel), meter="3")
            try:
                import bakeoff as B
                B.redecide(rel)
            except Exception as e:  # noqa: BLE001
                E._log(f"{Path(rel).name}: not re-found in 3 ({e})")
        else:
            E.save_mark(E.rel_to_path(rel), meter="12/8" if pick == "B" else "4")
        if pick == "B" and not _slow(rel):
            try:
                _remeter(rel)
            except Exception as e:  # noqa: BLE001
                E._log(f"{Path(rel).name}: 12/8 grid not made ({e})")
    if topic in ("drop", "section"):
        try:
            E.record_answer(rel, source="question")
        except Exception as e:  # noqa: BLE001
            E._log(f"{Path(rel).name}: answer not kept ({e})")
    if done and topic != "key":
        learn(prefix, tk)
    nxt = state(prefix)["ask"]
    if rel in nxt:  # the same song's next question first
        nxt = [rel] + [r for r in nxt if r != rel]
    return {"ok": True, "type_done": done, "next": nxt[0] if nxt else None}


# ---------- learning from a type's answers ----------
def learn(prefix: str, tk: str):
    def go():
        BUSY.update(running=True, step=f"Learning {type_label(tk)}", done=0, total=0, error=None)
        try:
            res = {"drop": _learn_drop, "section": _learn_section, "tempo": _learn_tempo,
                   "meter": _learn_meter}[tk.split(":")[1]](prefix, tk)
        except Exception as e:  # noqa: BLE001
            BUSY["error"] = str(e)
            E._log(f"questions: learning {tk} stopped ({e})")
            res = {"error": str(e)}
        finally:
            BUSY.update(running=False, step="")
        with QLOCK:
            q = _load()
            q[prefix][tk].update(result=res, status="result")
            _save(q)
    threading.Thread(target=go, daemon=True).start()


def _type_rels(prefix: str, op: str) -> list:
    """Every unconfirmed finished song of this opening in the folder (the ones Use it may change)."""
    return [x["rel"] for x in E.tray() if x.get("st") == "done" and not x.get("reviewed")
            and x["rel"].startswith(prefix) and x.get("opening") == op]


def _all_answers(prefix: str, tk: str) -> dict:
    t = (_load().get(prefix) or {}).get(tk) or {}
    return t.get("answers") or {}


def _learn_drop(prefix: str, tk: str) -> dict:
    import bakeoff as B
    op = tk.split(":")[0]
    ans = {}
    for r, a in _all_answers(prefix, tk).items():
        m = _mark(E.rel_to_path(r))
        if m.get("drop") is not None:
            ans[r] = {"drop": float(m["drop"])}  # the Drop as it stands after his answer (or drag)
    # his other answers on songs of the same opening count too (marked test songs, songs he fixed by hand)
    for r, a in E.answer_key().items():
        x = next((y for y in E.tray() if y["rel"] == r), None)
        if r not in ans and a.get("drop") is not None and x and x.get("opening") == op:
            ans[r] = {"drop": float(a["drop"])}
    BUSY.update(step="Reading what the finders heard", total=len(ans))
    data = []
    for r in ans:
        try:
            xd = B.song_data(r)
            if xd:
                data.append(xd)
        except Exception as e:  # noqa: BLE001
            E._log(f"{Path(r).name}: skipped ({e})")
        BUSY["done"] += 1
    cur = {**E.groove_params(), **((learned(prefix).get(op) or {}).get("drop") or {})}
    BUSY.update(step="Trying tunings", done=0, total=0)
    best, _ = B._search(data, ans, cur)
    r0, _, p0 = B.score(data, ans, cur)
    r1, _, p1 = B.score(data, ans, best)
    worse = [{"rel": r, "name": Path(r).stem} for r in p0 if p0[r][1] and not p1[r][1]]
    # how many of the type's unconfirmed songs would get another Drop
    todo = _type_rels(prefix, op)
    BUSY.update(step="Checking the other songs of this type", done=0, total=len(todo))
    moved = []
    for r in todo:
        try:
            xd = B.song_data(r)
            if xd and abs(B.decide(xd, cur) - B.decide(xd, best)) > B._tol(xd["b"]):
                moved.append(r)
        except Exception:  # noqa: BLE001
            pass
        BUSY["done"] += 1
    return {"topic": "drop", "n": len(data), "now": r0, "new": r1, "worse": worse, "moved": len(moved),
            "of": len(todo), "moved_rels": moved, "tuning": {k: float(v) for k, v in best.items()}}


def _learn_section(prefix: str, tk: str) -> dict:
    op = tk.split(":")[0]
    hits = {"singer": 0, "band": 0, "chords": 0, "earliest": 0}
    n = 0
    answers = dict(_all_answers(prefix, tk))
    by = {x["rel"]: x.get("opening") for x in E.tray()}
    for r, a in E.answer_key().items():  # his own marked Sections on songs of this opening count too
        if r not in answers and a.get("section") is not None and by.get(r) == op:
            answers[r] = {"pick": "marked", "value": a["section"]}
    BUSY.update(step="Checking the Section clues", total=len(answers))
    for r in answers:
        s = E.rel_to_path(r)
        m = _mark(s)
        sec = m.get("section")
        sec = sec[1] if isinstance(sec, list) else sec
        if answers[r].get("value") not in (None, "A", "B", "C"):
            sec = float(answers[r]["value"])  # where he put it
        if m.get("drop") is None or sec is None:
            continue
        b, d = _beats(s)
        tol = min(0.15, 0.33 * float(np.median(np.diff(b))))
        cl = E.section_clues(s, b, d, float(m["drop"]))
        E.SECTION_SEEN.pop(str(s), None)
        vals = [v for v in cl.values() if v is not None]
        n += 1
        if vals and abs(min(vals) - sec) <= tol:
            hits["earliest"] += 1
        for k, v in cl.items():
            if v is not None and abs(v - sec) <= tol:
                hits[k] += 1
        BUSY["done"] += 1
    cur = (learned(prefix).get(op) or {}).get("section") or "earliest"
    best = max(("singer", "band", "chords", "earliest"), key=lambda k: (hits[k], k == cur))
    names = {"singer": "where the singer comes in", "band": "where the band changes", "chords": "where the chords change",
             "earliest": "the first change of any kind"}
    return {"topic": "section", "n": n, "now": hits[cur], "new": hits[best], "clue": best, "clue_name": names[best],
            "worse": [], "moved": None, "of": len(_type_rels(prefix, op))}


def _learn_tempo(prefix: str, tk: str) -> dict:
    answers = _all_answers(prefix, tk)
    alt = sum(1 for a in answers.values() if a["pick"] == "B")
    keep = len(answers) - alt
    feel = "alt" if alt > keep else "keep"
    return {"topic": "tempo", "n": len(answers), "now": keep, "new": max(alt, keep), "feel": feel, "worse": [],
            "moved": None, "of": len(_type_rels(prefix, tk.split(":")[0]))}


def _learn_meter(prefix: str, tk: str) -> dict:
    """Most of his answers said 12/8: the type's other threes songs get offered the same (Fix them / Keep old)."""
    res = _learn_tempo(prefix, tk)
    res["topic"] = "meter"
    return res


# ---------- Use it / Keep old / 5 more ----------
def use(prefix: str, tk: str) -> dict:
    """Andy tapped Use it: keep what the type learned in the folder preset, then re-place markers on that type's
    unconfirmed songs (old warps kept in asd-history). Confirmed songs never change."""
    import bakeoff as B
    if E.JOB["running"]:
        return {"error": "a job is running"}
    t = (_load().get(prefix) or {}).get(tk)
    if not t or not t.get("result"):
        return {"error": "nothing learned yet"}
    op, topic = tk.split(":")
    res = t["result"]
    if topic == "drop":
        save_learned(prefix, op, topic, res["tuning"])
    elif topic == "section":
        save_learned(prefix, op, topic, None if res["clue"] == "earliest" else res["clue"])
    elif topic in ("tempo", "meter"):
        save_learned(prefix, op, topic, res["feel"])
    todo = [r for r in _type_rels(prefix, op) if r not in t["answers"]]
    if topic == "drop":  # only the songs whose Drop the learned numbers move
        todo = [r for r in res.get("moved_rels") or [] if r not in t["answers"]]
    elif res.get("new", 0) <= res.get("now", 0):
        todo = []  # nothing better learned: the type is just marked as asked
    if topic in ("tempo", "meter"):  # only the songs unsure about it
        todo = [r for r in todo if topic in topics_of(next(y for y in E.tray() if y["rel"] == r))]
    E.JOB.update(running=True, kind="retune", step=f"Using what {type_label(tk)} learned", song="", done=0,
                 total=len(todo), error=None)

    def go():
        moved = 0
        try:
            for r in todo:
                E.JOB.update(song=Path(r).stem)
                try:
                    if topic == "drop":
                        moved += bool(B.redecide(r))
                    elif topic == "section":
                        moved += bool(_resection(r))
                    elif topic == "tempo" and res["feel"] == "alt":
                        moved += bool(_retempo(r))
                    elif topic == "meter" and res["feel"] == "alt":
                        moved += bool(_remeter(r))
                except Exception as e:  # noqa: BLE001
                    E._log(f"{Path(r).name}: not changed ({e})")
                E.JOB["done"] += 1
            E._log(f"{type_label(tk)}: {moved} unconfirmed song{'s' if moved != 1 else ''} changed (old warps kept)")
        finally:
            E.JOB.update(running=False, step="", song="")
        if topic != "drop" and todo:  # re-sort them into piles from the saved listening (the Drop's redecide already does)
            try:
                E.judge_piles(rels=set(todo), force=True)
            except Exception as e:  # noqa: BLE001
                E._log(f"re-sort after Use it skipped ({e})")
    with QLOCK:
        q = _load()
        q[prefix][tk]["status"] = "used"
        _save(q)
    threading.Thread(target=go, daemon=True).start()
    return {"n": len(todo)}


def _resection(rel: str) -> bool:
    s = E.rel_to_path(rel)
    m = _mark(s)
    if m.get("confirmed") or m.get("drop") is None:
        return False
    b, d = _beats(s)
    sec = E.find_section(s, b, d, float(m["drop"]))
    E.SECTION_SEEN.pop(str(s), None)
    old = m.get("section")
    old = old[1] if isinstance(old, list) else old
    if sec is None or (old is not None and abs(old - sec) < 0.1):
        return False
    E._auto_section(s, b, float(m["drop"]), sec)
    return True


def _retempo(rel: str) -> bool:
    """The type is felt at the other speed: re-grid at half (or normal) time from the same Drop, old warp kept."""
    import shutil
    s = E.rel_to_path(rel)
    m = _mark(s)
    if m.get("confirmed") or m.get("drop") is None:
        return False
    b, _ = _beats(s)
    half = 60.0 / float(np.median(np.diff(b))) >= 100
    asd = s.with_name(s.name + ".asd")
    if asd.exists():
        bk = E._aps().undo_dir(s.parent) / "asd-history"
        bk.mkdir(exist_ok=True)
        shutil.copy2(asd, bk / f"{s.name}.{int(time.time())}.asd")
    E.write_full_warp(s, float(m["drop"]), half)
    x = next((y for y in E.tray() if y["rel"] == rel), {})
    E.tray_update(rel, flags=[f for f in x.get("flags") or [] if "tempo" not in f.lower()])
    return True


def _slow(rel: str) -> bool:
    b, _ = _beats(E.rel_to_path(rel))
    return 60.0 / float(np.median(np.diff(b))) < 120


def _remeter(rel: str) -> bool:
    """A slow 12/8 (Andy's answer, or Use it on his answers): one steady grid at the felt beat, the Drop on the
    nearest felt 1, old warp kept in asd-history."""
    import shutil
    s = E.rel_to_path(rel)
    m = _mark(s)
    if m.get("confirmed") or m.get("drop") is None:
        return False
    b, d, note = E.beats_for(s)
    if 60.0 / float(np.median(np.diff(b))) < 120:
        E.save_mark(s, meter="3")  # a slower song in threes: count it in 3 (the type's answers said so)
        import bakeoff as B
        B.redecide(rel)
        return True
    fb, fd, drop = E.felt_grid(s, b, d, float(m["drop"]))
    asd = s.with_name(s.name + ".asd")
    if asd.exists():
        bk = E._aps().undo_dir(s.parent) / "asd-history"
        bk.mkdir(exist_ok=True)
        shutil.copy2(asd, bk / f"{s.name}.{int(time.time())}.asd")
    E.store_beats(s, fb, fd, f"tempo ok (slow 12/8, felt beat {60 / float(np.median(np.diff(fb))):.2f}; was {note})")
    E.save_mark(s, drop=round(drop, 3), meter="12/8")
    E.write_full_warp(s, drop, False)
    x = next((y for y in E.tray() if y["rel"] == rel), {})
    E.tray_update(rel, pile_why=[w for w in x.get("pile_why") or [] if "12/8" not in w])
    return True


def keep(prefix: str, tk: str) -> dict:
    with QLOCK:
        q = _load()
        q[prefix][tk]["status"] = "kept"
        _save(q)
    return {"ok": True}


def more(prefix: str, tk: str) -> dict:
    """One more round of 5 for a type that still has 10+ unsure songs after Use it (then it stops)."""
    with QLOCK:
        q = _load()
        t = q[prefix][tk]
        asked = {r for v in q[prefix].values() for r in v["rels"]}
        rels = _pick(_members(prefix, tk, asked), PER_ROUND)
        if not rels:
            return {"error": "no more songs of this type"}
        t.update(rels=t["rels"] + rels, round=t.get("round", 1) + 1, status="asking", result=None)
        _save(q)
    return {"n": len(rels)}


def reset(prefix: str) -> dict:
    with QLOCK:
        q = _load()
        q.pop(prefix, None)
        _save(q)
    return {"ok": True}
