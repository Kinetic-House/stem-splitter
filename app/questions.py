"""The app asks Andy questions per song type (ADR 0074, reshaped by ADR 0077: one To answer list, every unsure song
asks its own questions, a fix box at every 5 answers of a type). Original notes (ADR 0074, Andy 19:08-19:20):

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

import json
import threading
import time
from pathlib import Path

import numpy as np

import engine as E

QFILE = E.STATE / "questions.json"
TOPICS = ("meter", "restart", "tempo", "drop", "section", "intro", "pickup", "key")  # ADR 0078: "1 moved?" after the count, before the Drop  # ADR 0075: "in 4 or slow 12/8?" before anything else  # Andy 19:3x (speed review): "70 or 140?" before the Drop question
TOPIC_NAME = {"meter": "Count (4, 12/8 or 3)", "restart": "1 moved?", "drop": "Groove", "section": "Next part", "intro": "Intro", "pickup": "Pickup", "tempo": "Tempo feel", "key": "Key"}
LEARN_KEY = {"meter": "meter", "restart": "restart", "drop": "drop", "section": "section", "intro": "intro", "pickup": "pickup", "tempo": "feel", "key": "key"}
PER_ROUND = 5
BUSY = {"running": False, "step": "", "done": 0, "total": 0, "error": None}
QLOCK = threading.RLock()


# ---------- what a song is unsure about ----------
def topics_of(x: dict) -> list:
    """The song's unsure topics, in asking order (from its pile reasons and flags)."""
    got = set()
    if x.get("pile") == "nobeat":  # set aside: nothing to ask (Andy 05:43, a 17 s interlude got 4 questions)
        return []
    for w in (x.get("pile_why") or []) + (x.get("flags") or []):
        w = w.lower()
        if "12/8" in w or "in 4 or in 3" in w:
            got.add("meter")
        elif w.startswith("1 moved"):
            got.add("restart")
        elif w.startswith("key"):
            got.add("key")
        elif "tempo" in w or "70 or 140" in w or "half" in w and "double" in w:
            got.add("tempo")
        elif w.startswith("section"):
            got.add("section")
        elif "drop" in w or "1.1.1" in w or "the one" in w or "groove" in w or w.startswith("count"):
            got.add("drop")  # a shaky count is checked through its Drop (ADR 0075)
    import earn
    # Andy 18:14-18:16 (earn it by score): a marker that has earned it for this kind of song (8 of its last 10 right)
    # stops asking, except on spot checks (about 1 in 10 songs, sure ones too), which ask about every marker
    if earn.spot(x["rel"]) and x.get("pile") == "easy":
        got |= {"drop", "section"}
    for mk in ("intro", "pickup") if E.PICKUP else ("intro",):  # no Pickup any more (Andy 2026-12-15)
        if earn.asks(x, mk) and (x.get("pile") in ("hard", "check") or earn.spot(x["rel"])):
            got.add(mk)
    for mk in ("drop", "section"):
        if mk in got and not earn.asks(x, mk):
            got.discard(mk)
    got |= {("section" if mk == "parts" else mk) for mk in earn.forced(x["rel"]) if mk in TOPICS or mk == "parts"}  # Ask 5 more (Tuning tab): asks even when quiet
    bc = x.get("bar_count") or {}  # ADR 0082 item 15: a shuffle the app can't call gets "Feel?" (the count question)
    if 0.2 <= float(bc.get("swing") or 0) < E.FEEL_NUM["swing"] and bc.get("count") == "fours":
        got.add("meter")
    return [t for t in TOPICS if t in got]


def _unsure(x: dict, prefix: str) -> bool:
    import earn
    return (x.get("st") == "done" and not x.get("reviewed")
            and (x.get("pile") in ("hard", "check") or (x.get("pile") == "easy" and earn.spot(x["rel"])) or bool(earn.forced(x["rel"])))  # spot checks (Andy 18:14), Ask 5 more
            and (not prefix or x["rel"].startswith(prefix)))


def _beats(song: Path):
    c = E._cached_beats(song)
    if c is None:
        b, d, _ = E.beats_for(song)
    else:
        b, d = np.asarray(c[0], float), np.asarray(c[1], float)
    return b, d


def _mark(song: Path) -> dict:
    return E.mark_of(song)


def opening_of(x: dict) -> str | None:
    """The song's opening type (kept on the tray row once worked out)."""
    if x.get("opening") in E.OPENINGS:  # a row typed the old (Drop-based) way gets typed again
        return x["opening"]
    s = E.rel_to_path(x["rel"])
    m = _mark(s)
    if m.get("drop") is None or not s.is_file():
        return None
    b, _ = _beats(s)
    op = E.song_opening(s, b)
    E.tray_update(x["rel"], opening=op)
    return op


def type_key(op: str, topic: str) -> str:
    return f"{op}:{topic}"


def type_label(tk: str) -> str:
    if tk == "regions:fill":
        return "Fills"
    if tk == "regions:loop":
        return "Loops"
    op, topic = tk.split(":")
    return f"{E.OPENINGS_ALL.get(op, op)} songs · {TOPIC_NAME[topic]}"


# ---------- the plan: which songs get asked ----------
def _load() -> dict:
    return E._read(QFILE, {})


def _save(q: dict):
    E._write(QFILE, q)


def _folder_rel(prefix: str) -> str:
    return prefix.rstrip("/")


def learned(prefix: str) -> dict:
    """{opening: {drop, section, feel, key}}: what the one learner keeps for the whole library (ADR 0089; the
    prefix is no longer used: every folder learns from and uses the same answers, per kind of song)."""
    import learner
    return learner.kinds()


def save_learned(prefix: str, op: str, topic: str, val):
    """Keep what a type learned in the one learner's store (ADR 0089), for every folder."""
    import learner
    learner.set_kind(op, LEARN_KEY[topic], val)


def build(prefix: str) -> dict:
    """Work out how each unsure song opens (its type), in the background."""
    if BUSY["running"]:
        return {"error": "busy"}
    pool = [x for x in E.tray() if _unsure(x, prefix) and x.get("opening") not in E.OPENINGS]
    BUSY.update(running=True, step="Sorting unsure songs into types", done=0, total=len(pool), error=None)

    def go():
        try:
            for x in pool:
                try:
                    opening_of(x)
                except Exception as e:  # noqa: BLE001
                    E._log(f"{Path(x['rel']).name}: type not found ({e})")
                BUSY["done"] += 1
        except Exception as e:  # noqa: BLE001
            BUSY["error"] = str(e)
        finally:
            BUSY.update(running=False, step="")
    threading.Thread(target=go, daemon=True).start()
    return {"n": len(pool)}


def open_topics(x: dict) -> list:
    """The song's questions still open, in asking order (ADR 0077: count, tempo, Drop, Section, key)."""
    return [t for t in topics_of(x) if t not in (x.get("asked") or [])]


def _tk(x: dict, topic=None):
    ts = open_topics(x)
    topic = topic or (ts[0] if ts else None)
    op = x.get("opening")
    return type_key(op if op in E.OPENINGS else "other", topic) if topic else None


def state(prefix: str) -> dict:
    """ADR 0077: the To answer list. Every unsure song with its first open question and its type; sorted by type,
    biggest type first, then the shakiest (old Hard) first. A type whose answers taught something better waits in
    "fix" for Andy's Fix them / Keep old."""
    rows = [x for x in E.tray() if _unsure(x, prefix)]
    if any(x.get("opening") not in E.OPENINGS for x in rows) and not BUSY["running"]:
        build(prefix)  # work out the missing openings in the background; the list re-sorts when they're in
    tks = {x["rel"]: _tk(x) for x in rows}
    size: dict = {}
    for tk in tks.values():
        if tk:
            size[tk] = size.get(tk, 0) + 1
    order = {k: i for i, k in enumerate(TOPICS)}
    try:  # ADR 0082 item 13: a start type whose check song was wrong is taught first
        missed = {c["start"] for c in E.check_songs(prefix) if c["status"] == "moved"}
    except Exception:  # noqa: BLE001
        missed = set()
    import earn
    rows.sort(key=lambda x: (not earn.forced(x["rel"]), tks[x["rel"]] is None, x.get("opening") not in missed, -size.get(tks[x["rel"]], 0), tks[x["rel"]] or "",
                             x.get("pile") != "hard", x["rel"]))
    plan = _load().get(prefix) or {}
    types = {}
    for tk in (set(size) | set(plan)) - {REGION_TK, LOOP_TK}:
        t = plan.get(tk) or {}
        if _retired(tk):  # ADR 0089: an old per-folder lesson left waiting is not offered (the one learner owns it)
            t = {k: v for k, v in t.items() if k not in ("status", "result")}
        types[tk] = {"label": type_label(tk), "size": size.get(tk, 0), "answered": len(t.get("answers") or {}),
                     "next_at": t.get("next_at", PER_ROUND), "status": t.get("status", "asking"),
                     "result": t.get("result"), "note": t.get("note"), "used": t.get("used"),
                     "picks": [[r, (a or {}).get("pick")] for r, a in (t.get("answers") or {}).items()]}  # ADR 0081: "so far you picked"
    for p, v in _load().items():  # fill and loop regions are counted per folder (ADR 0076 item 19)
        for rtk in (REGION_TK, LOOP_TK):
            r = v.get(rtk)
            if r and p.startswith(prefix) and (rtk not in types or r.get("status") == "result") and not _retired(rtk):
                types[rtk] = {"label": type_label(rtk), "size": 0, "answered": r.get("regions", 0),
                              "next_at": r.get("next_at", PER_ROUND), "status": r.get("status", "asking"),
                              "result": r.get("result"), "note": r.get("note")}
    fix = next((tk for tk, y in types.items() if y["status"] == "result"), None)
    return {"order": [x["rel"] for x in rows], "tk": tks, "open": {x["rel"]: open_topics(x) for x in rows},
            "types": types, "fix": fix, "busy": dict(BUSY), "topic_order": list(order)}


def _prefix_of(rel: str, prefix: str | None = None) -> str:
    return prefix if prefix is not None else ""


# ---------- one question ----------
def _other(xs: list, tol: float, *cands):
    for c in cands:
        if c is not None and all(abs(float(c) - float(v)) > tol for v in xs):
            xs.append(round(float(c), 3))
    return xs


def question(rel: str, prefix: str | None = None) -> dict | None:
    """The song's first open question (ADR 0077: any unsure song, not only 5 picked per type)."""
    prefix = _prefix_of(rel, prefix)
    x = next((y for y in E.tray() if y["rel"] == rel), None)
    if not x or not _unsure(x, ""):
        return None
    ts = open_topics(x)
    if not ts:
        return None
    if x.get("opening") not in E.OPENINGS:
        opening_of(x)
        x = next((y for y in E.tray() if y["rel"] == rel), x)
    topic = ts[0]
    tk = _tk(x, topic)
    t = (_load().get(prefix) or {}).get(tk) or {}
    s = E.rel_to_path(rel)
    m = _mark(s)
    b, d = _beats(s)
    beat = float(np.median(np.diff(b)))
    out = {"rel": rel, "type": tk, "label": type_label(tk), "topic": topic, "left": len(ts) - 1,
           "answered_in_type": len(t.get("answers") or {}), "next_at": t.get("next_at", PER_ROUND),
           "answered": None, "drop": m.get("drop"), "pile": x.get("pile"),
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
        out.update(q="Which spot is the Groove?", opts=opts[:3])
    elif topic == "section":
        dr = float(m.get("drop") or 0)
        sec = m.get("section")
        opts = [round(float(v), 3) for v in (x.get("sec_choices") or [])]
        if sec is not None:
            _other(opts, 0.5 * beat, sec[1] if isinstance(sec, list) else sec)
        i0 = int(np.argmin(abs(b - dr)))
        _other(opts, 0.5 * beat, *(b[i] for i in (i0 + 32, i0 + 16, i0 + 64) if i < len(b)))
        out.update(q="Where does the Section start? (the singer comes in or the band changes)", opts=opts[:3])
    elif topic in ("intro", "pickup"):  # Andy 18:16: "Intro? drag if wrong" (Confirm keeps what's on the song)
        now = m.get("intro_time") if topic == "intro" and m.get("intro") not in (None, "none", "pickup") else m.get("pickup_time") if topic == "pickup" else None
        what = "Intro" if topic == "intro" else "Pickup"
        out.update(q=(f"{what} right? Drag it if it's wrong, delete it if there's none." if now is not None
                      else f"No {what} placed. Add one if the song has one (right-click a marker)."),
                   opts=[round(float(now if now is not None else (m.get("drop") or b[0])), 3)])
    elif topic == "meter":  # ADR 0078 item 2: one question, three answers, whatever the speed
        bpm = 60.0 / beat
        out.update(q=f"Straight or shuffle at {bpm:.0f} BPM, or a triplet feel (slow 12/8 or waltz) at {bpm / 3:.0f}? (listen with the click)",
                   bpm=round(bpm, 2), felt=round(bpm / 3, 2), opts=[round(float(m.get("drop") or b[0]), 3)] * 3)
    elif topic == "restart":  # ADR 0078 item 5: hear the bar before and after, Yes keeps a Restart marker there
        rt = x.get("restart")
        if rt is None:
            rt = next((float(w.split("at ")[1].split(" s")[0]) for w in x.get("pile_why") or [] if w.lower().startswith("1 moved") and "at " in w), None)
        rt = float(rt if rt is not None else b[0])
        i = int(np.argmin(abs(b - rt)))
        out.update(q=f"Does the 1 move at {rt:.1f} s? (hear the bar before and after; Yes keeps a Restart marker there)",
                   restart=round(rt, 3), opts=[round(float(b[max(0, i - 2 * E.bar_len(s))]), 3)] * 2)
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


def answer_confirmed(rel: str, prefix: str | None = None, tempo_changed: bool = False) -> dict:
    """Andy 08:25: pressing Confirm answers the song's open Drop / Section / Tempo questions with what is on the song
    (kept = A, one of the app's other guesses = B/C, anywhere else = drag), so his answers reach the lessons. Count,
    1-moved and key questions need a pick and are left open."""
    x = next((y for y in E.tray() if y["rel"] == rel), None)
    if not x:
        return {"ok": True, "answered": [], "learning": None}
    s = E.rel_to_path(rel)
    m = _mark(s)
    b, _ = _beats(s)
    tol = 0.5 * float(np.median(np.diff(b))) if len(b) > 2 else 0.25
    try:  # every Confirm scores the app's markers for this kind of song (earn it by score)
        import earn
        earn.score_confirm(x, s, float(np.median(np.diff(b))) if len(b) > 2 else 0.5, x.get("choices"), x.get("sec_choices"))
        earn.unforce(rel)  # an Ask 5 more song is answered
    except Exception as e:  # noqa: BLE001
        E._log(f"{s.name}: score not kept ({e})")
    try:  # ADR 0089: every 5 confirmed songs the one learner tries what it can learn
        import learner
        threading.Timer(2.0, learner.on_confirm).start()  # after this Confirm's answer is in the answer key
    except Exception as e:  # noqa: BLE001
        E._log(f"learner: {e}")
    g = m.get("app_guess") or {}
    done, learning = [], None
    for topic in open_topics(x):
        if topic in ("intro", "pickup"):  # kept = A (within a quarter beat of the app's guess), else drag
            now = m.get("intro_time") if topic == "intro" and m.get("intro") not in (None, "none", "pickup") else m.get("pickup_time") if topic == "pickup" else None
            was = g.get(topic)
            same = (now is None and was is None) or (now is not None and was is not None and abs(float(now) - float(was)) <= tol / 2)
            r = answer(rel, "A" if same else "drag", None if now is None else float(now), prefix, topic)
            done.append([topic, "A" if same else "drag"])
            continue
        if topic == "drop":
            v, opts = m.get("drop"), x.get("choices") or []
        elif topic == "section":
            sec = m.get("section")
            v, opts = (sec[1] if isinstance(sec, list) else sec), x.get("sec_choices") or []
        elif topic == "tempo":
            v, opts = None, []
        else:
            continue
        if topic == "tempo":
            pick = "B" if tempo_changed else "A"
        elif v is None:
            continue
        else:
            i = next((k for k, o in enumerate(opts[:3]) if abs(float(o) - float(v)) <= tol), None)
            pick = "ABC"[i] if i is not None else ("A" if not opts else "drag")
        r = answer(rel, pick, None if v is None else float(v), prefix, topic)
        done.append([topic, pick])
        learning = learning or r.get("learning")
    return {"ok": True, "answered": done, "learning": learning}


def answer(rel: str, pick: str, value=None, prefix: str | None = None, topic: str | None = None) -> dict:
    """Andy answered the song's open question (A / B / C / drag for a marker, A / B for tempo and count, the key for
    key). The marker itself was already moved by the song view; this keeps the answer, counts it for the song's type
    (ADR 0077: every answer counts), and at every 5th answer of a type works out what it learned."""
    prefix = _prefix_of(rel, prefix)
    x = next((y for y in E.tray() if y["rel"] == rel), None)
    if not x:
        return {"error": "not in the list"}
    ts = open_topics(x)
    topic = topic or (ts[0] if ts else None)
    if topic is None:
        return {"ok": True, "left": [], "learning": None}
    if x.get("opening") not in E.OPENINGS:
        opening_of(x)
        x = next((y for y in E.tray() if y["rel"] == rel), x)
    tk = _tk(x, topic)
    with QLOCK:
        q = _load()
        t = q.setdefault(prefix, {}).setdefault(tk, {"rels": [], "answers": {}, "status": "asking",
                                                     "next_at": PER_ROUND, "round": 1, "result": None})
        if "next_at" not in t:  # a type from the old Questions tab: count on from its answers so far
            t["next_at"] = (len(t["answers"]) // PER_ROUND + 1) * PER_ROUND
            t["status"] = "asking" if t.get("status") not in ("learning", "result") else t["status"]
        t["answers"][rel] = {"pick": pick, "value": value, "at": time.strftime("%Y-%m-%d %H:%M")}
        if rel not in t["rels"]:
            t["rels"].append(rel)
        E.tray_update(rel, asked=sorted(set(x.get("asked") or []) | {topic}))
        moved = sum(1 for a in t["answers"].values() if (a or {}).get("pick") not in (None, "A"))
        # ADR 0082 item 3 (default first): a lesson only runs once he has moved the answer on 2 songs of the type
        # ADR 0089: The One and the next part learn in the one learner (every 5 confirmed songs); only the
        # answer-count lessons (tempo feel, meter, 1 moved?) still run here
        due = topic not in ("key", "intro", "pickup", "drop", "section") and t.get("status", "asking") == "asking" and len(t["answers"]) >= t["next_at"] \
            and moved >= MOVED_TO_LEARN
        if due:
            t["status"] = "learning"
        _save(q)
    if topic == "meter":  # kept on the song so it's never asked again (ADR 0078: A in 4, B slow 12/8, C waltz in 3)
        how = METER_OF.get(pick, "4")
        if how == "4":
            E.save_mark(E.rel_to_path(rel), meter="4", feel="swung" if pick == "D" else "straight")
        else:
            try:
                _remeter(rel, how)
            except Exception as e:  # noqa: BLE001
                E._log(f"{Path(rel).name}: not re-counted as {how} ({e})")
    if topic == "restart":  # Yes: the count restarts on that 1 (draggable Restart marker); No: it runs straight through
        rt = value if isinstance(value, (int, float)) else x.get("restart")
        E.save_mark(E.rel_to_path(rel), restarts=[round(float(rt), 4)] if pick == "A" and rt is not None else [])
    if topic in ("drop", "section"):
        try:
            E.record_answer(rel, source="question")
        except Exception as e:  # noqa: BLE001
            E._log(f"{Path(rel).name}: answer not kept ({e})")
    if due:
        learn(prefix, tk)
    x = next((y for y in E.tray() if y["rel"] == rel), x)
    return {"ok": True, "left": open_topics(x), "learning": tk if due else None}


# ---------- learning from a type's answers ----------
def learn(prefix: str, tk: str):
    def go():
        BUSY.update(running=True, step=f"Learning {type_label(tk)}", done=0, total=0, error=None)
        try:
            res = {"drop": _learn_drop, "section": _learn_section, "tempo": _learn_tempo,
                   "meter": _learn_meter, "restart": _learn_restart}[tk.split(":")[1]](prefix, tk)
        except Exception as e:  # noqa: BLE001
            BUSY["error"] = str(e)
            E._log(f"questions: learning {tk} stopped ({e})")
            res = {"error": str(e)}
        finally:
            BUSY.update(running=False, step="")
        better = "error" not in res and (res.get("feel") == "alt" if res.get("topic") in ("tempo", "meter", "restart")
                                         else res.get("new", 0) > res.get("now", 0))
        if better:
            res["said"] = _said(tk, res)
            res["changes"] = _changes(prefix, tk, res)
        with QLOCK:
            q = _load()
            t = q[prefix][tk]
            if better:
                t.update(result=res, status="result", note=None)
            else:  # nothing better: he isn't stopped (ADR 0077 point 6); the next 5 answers try again
                t.update(result=None, status="asking", next_at=len(t["answers"]) + PER_ROUND,
                         note=f"Your {len(t['answers'])} answers kept the current settings for {type_label(tk)}.")
            _save(q)
    threading.Thread(target=go, daemon=True).start()


DROP_WORDS = {  # (when the number goes down, when it goes up), in plain words
    "kick_on": ("a softer kick on the 1 is enough", "the kick on the 1 must be louder"),
    "drums_on": ("lighter drums on the 1 are enough", "the drums on the 1 must be louder"),
    "p_kick": ("less kick per bar is enough", "every bar needs more kick"),
    "p_bass": ("less bass per bar is enough", "every bar needs more bass"),
    "p_other": ("fewer other instruments are enough", "every bar needs more of the other instruments"),
    "p_drums": ("lighter drums per bar are enough", "every bar needs more drums"),
    "bars_in": ("fewer of the next 8 bars need the full band", "more of the next 8 bars need the full band"),
    "kit_up": ("the drums may build up less after it", "the drums may still build up after it"),
    "snare_up": ("the snare may build up less after it", "the snare may still build up after it"),
    "dab": ("a bass that only dabs is enough", "the bass must really play"),
    "bass_late": ("the bass must come in sooner", "the bass may come in later"),
    "backbeat": ("a lighter backbeat is enough", "the backbeat must be stronger"),
    "fill": ("a softer hit already counts as a fill", "only a louder hit counts as a fill")}


def _said(tk: str, res: dict) -> str:
    """What the app learned, in plain words (ADR 0077 point 5)."""
    op, topic = tk.split(":")
    kind = E.OPENINGS_ALL.get(op, op).lower()
    n = res.get("n", 0)
    if topic == "drop":
        cur = {**E.groove_params(), **(res.get("was") or {})}
        new = res.get("tuning") or {}
        ch = sorted(((abs(float(new[k]) - float(cur.get(k, new[k]))) / max(abs(float(cur.get(k, 1)) or 1), 1e-6), k)
                     for k in new if k in DROP_WORDS and abs(float(new[k]) - float(cur.get(k, new[k]))) > 1e-6), reverse=True)
        bits = [DROP_WORDS[k][float(new[k]) > float(cur[k])] for _, k in ch[:2]]
        return (f"From your {n} answers, for {kind} songs: " + ", and ".join(bits) + "."
                if bits else f"From your {n} answers, the Groove finder for {kind} songs gets new settings.")
    if topic == "section":
        return (f"From your {n} Sections, the Section finder gets {res.get('new')} on the right bar instead of {res.get('now')}."
                if res.get("tuning") else f"You put the Section {res.get('clue_name')} most often, so {kind} songs now trust that.")
    if topic == "tempo":
        return f"You heard {res.get('new')} of {n} {kind} songs at the other speed, so the unsure ones get re-gridded at it."
    if topic == "restart":
        return (f"You said {'Yes' if res.get('as') == 'yes' else 'No'} on {res.get('new')} of {n} {kind} songs, so the other "
                f"ones where the app hears the 1 move get {'a Restart marker' if res.get('as') == 'yes' else 'counted straight through'}.")
    if topic == "meter":
        return (f"You heard {res.get('new')} of {n} {kind} songs {METER_WORDS.get(res.get('as'), 'in 4')}, so the other ones "
                f"the app hears in threes get the same.")
    return ""


def _changes(prefix: str, tk: str, res: dict) -> list:
    """Every song Fix them would change: {rel, old, new, bars} (times for Drop/Section, BPM for tempo and count).
    bars = how far a Drop/Section moves, in the song's own bars (+ later, - earlier), so the box can say it musically."""
    out = _changes_raw(prefix, tk, res)
    for c in out:
        if isinstance(c.get("old"), (int, float)) and isinstance(c.get("new"), (int, float)) and c.get("unit") != "BPM":
            try:
                s = E.rel_to_path(c["rel"])
                b, _ = _beats(s)
                n = 4
                c["bars"] = round((float(c["new"]) - float(c["old"])) / (float(np.median(np.diff(b))) * n), 1)
            except Exception:  # noqa: BLE001
                pass
    return out


def _changes_raw(prefix: str, tk: str, res: dict) -> list:
    op, topic = tk.split(":")
    done = set((((_load().get(prefix) or {}).get(tk) or {}).get("answers") or {}))
    out = []
    if topic == "drop":
        return [c for c in res.get("move_list") or [] if c["rel"] not in done]
    for x in E.tray():
        if not _unsure(x, prefix) or x.get("opening") != op or x["rel"] in done or topic not in open_topics(x):
            continue
        try:
            s = E.rel_to_path(x["rel"])
            b, d = _beats(s)
            bpm = 60.0 / float(np.median(np.diff(b)))
            if topic == "tempo":
                out.append({"rel": x["rel"], "old": round(bpm), "new": round(bpm / 2 if bpm >= 100 else bpm * 2), "unit": "BPM"})
            elif topic == "restart":
                out.append({"rel": x["rel"], "old": "1 moved?", "new": f"Restart at {float(x.get('restart') or 0):.1f} s" if res.get("as") == "yes" else "straight through"})
            elif topic == "meter":
                out.append({"rel": x["rel"], "old": "in 4", "new": f"Triplet at {bpm / 3:.0f}"})
            elif topic == "section":
                m = _mark(s)
                if m.get("drop") is None:
                    continue
                if res.get("tuning"):
                    import section_learn as SL
                    nw = SL.find(s, b, float(m["drop"]), res["tuning"]["w"])
                else:
                    cl = E.section_clues(s, b, d, float(m["drop"]))
                    E.SECTION_SEEN.pop(str(s), None)
                    c = [v for v in cl.values() if v is not None]
                    nw = cl.get(res.get("clue")) if res.get("clue") != "earliest" else (min(c) if c else None)
                old = m.get("section")
                old = old[1] if isinstance(old, list) else old
                if nw is not None and (old is None or abs(float(nw) - float(old)) > 0.2):
                    out.append({"rel": x["rel"], "old": None if old is None else round(float(old), 2), "new": round(float(nw), 2)})
        except Exception:  # noqa: BLE001
            continue
    return out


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
    moved, move_list = [], []
    for r in todo:
        try:
            xd = B.song_data(r)
            if xd:
                t0, t1 = B.decide(xd, cur), B.decide(xd, best)
                if abs(t0 - t1) > B._tol(xd["b"]):
                    moved.append(r)
                    move_list.append({"rel": r, "old": round(float(t0), 2), "new": round(float(t1), 2)})
        except Exception:  # noqa: BLE001
            pass
        BUSY["done"] += 1
    return {"topic": "drop", "n": len(data), "now": r0, "new": r1, "worse": worse, "moved": len(moved),
            "of": len(todo), "moved_rels": moved, "move_list": move_list, "was": {k: float(v) for k, v in cur.items()},
            "tuning": {k: float(v) for k, v in best.items()}}


def _section_items(prefix: str, tk: str) -> list:
    """(rel, features, his bar) for every Section he has placed: all his answered songs app-wide (the clues mean the
    same in every folder) plus this type's Section answers."""
    import section_learn as SL
    sec_of = {r: a["section"] for r, a in E.answer_key().items() if a.get("section") is not None and a.get("drop") is not None}
    for r, a in _all_answers(prefix, tk).items():
        if a.get("value") not in (None, "A", "B", "C"):
            sec_of[r] = a["value"]
        elif r not in sec_of:
            sec = _mark(E.rel_to_path(r)).get("section")
            if sec is not None:
                sec_of[r] = sec[1] if isinstance(sec, list) else sec
    BUSY.update(step="Reading your Sections", total=len(sec_of), done=0)
    out = []
    for r, sec in sec_of.items():
        BUSY["done"] += 1
        s = E.rel_to_path(r)
        m = _mark(s)
        if m.get("drop") is None or not s.exists():
            continue
        try:
            b, _ = _beats(s)
            tol = min(0.15, 0.33 * float(np.median(np.diff(b))))
            F = SL.features(s, b, float(m["drop"]))
            k = SL.truth_k(F, float(sec), tol) if F else None
        except Exception as e:  # noqa: BLE001
            E._log(f"{s.name}: Section not read for learning ({e})")
            continue
        if k is not None:
            out.append((r, F, k))
    return out


def _learn_section(prefix: str, tk: str) -> dict:
    """Andy 2026-12-13 12:07: the Section learns from where he puts it, like the Drop. Refits the learned finder's clue
    weights (section_learn.fit) on every Section he has placed; a result only when it gets 2+ more right than now."""
    import section_learn as SL
    op = tk.split(":")[0]
    items = _section_items(prefix, tk)
    try:
        cur = SL.current(E.rel_to_path(_folder_rel(prefix) + "/x.flac"))
    except Exception:  # noqa: BLE001
        cur = json.loads(json.dumps(SL.DEFAULT))
    now = SL.score([(F, k) for _, F, k in items], cur["w"])
    BUSY.update(step="Fitting the Section finder to your answers")
    best, new = SL.fit([(F, k) for _, F, k in items], cur)
    if new < now + 2:
        new = now
    return {"topic": "section", "n": len(items), "now": now, "new": new, "tuning": best, "worse": [], "moved": None,
            "of": len(_type_rels(prefix, op))}


def _learn_tempo(prefix: str, tk: str) -> dict:
    answers = _all_answers(prefix, tk)
    alt = sum(1 for a in answers.values() if a["pick"] == "B")
    keep = len(answers) - alt
    feel = "alt" if alt > keep else "keep"
    return {"topic": "tempo", "n": len(answers), "now": keep, "new": max(alt, keep), "feel": feel, "worse": [],
            "moved": None, "of": len(_type_rels(prefix, tk.split(":")[0]))}


def _learn_restart(prefix: str, tk: str) -> dict:
    """ADR 0078 item 5: what he said most to "1 moved?" for this song type. Fix them gives the type's other songs the
    same answer (Yes keeps the app's Restart guess, No counts straight through), so he answers a handful."""
    answers = _all_answers(prefix, tk)
    yes = sum(1 for a in answers.values() if a["pick"] == "A")
    no = len(answers) - yes
    return {"topic": "restart", "n": len(answers), "now": 0, "new": max(yes, no), "as": "yes" if yes > no else "no",
            "feel": "alt", "worse": [], "moved": None, "of": len(_type_rels(prefix, tk.split(":")[0]))}


def _rerestart(rel: str, how: str) -> bool:
    """Fix them for "1 moved?": the song gets the type's answer (unconfirmed, unlocked songs only)."""
    s = E.rel_to_path(rel)
    m = _mark(s)
    if m.get("confirmed") or m.get("locked"):
        return False
    x = next((y for y in E.tray() if y["rel"] == rel), {})
    rt = x.get("restart")
    E.save_mark(s, restarts=[round(float(rt), 4)] if how == "yes" and rt is not None else [])
    E.tray_update(rel, asked=sorted(set(x.get("asked") or []) | {"restart"}))
    return True


MOVED_TO_LEARN = 2  # ADR 0082 item 3
METER_OF = {"A": "4", "B": "12/8", "C": "12/8", "D": "4"}  # Andy 02:13 Dec 15: no In 3 any more, C (old answers) = Triplet  # D: in 4 with a shuffle (ADR 0082 item 15)
METER_WORDS = {"4": "in 4", "12/8": "as a triplet feel", "3": "as a triplet feel"}


def _learn_meter(prefix: str, tk: str) -> dict:
    """ADR 0078 item 2: the answer he gave most (in 4 / slow 12/8 / waltz in 3). When it isn't "in 4", the type's
    other threes songs get offered the same (Fix them / Keep old)."""
    answers = _all_answers(prefix, tk)
    n = {k: sum(1 for a in answers.values() if METER_OF.get(a["pick"]) == k) for k in ("4", "12/8", "3")}
    best = max(("4", "12/8", "3"), key=lambda k: (n[k], k == "4"))  # ties keep it in 4
    return {"topic": "meter", "n": len(answers), "now": n["4"], "new": n[best], "as": best,
            "feel": "keep" if best == "4" else "alt", "worse": [], "moved": None,
            "of": len(_type_rels(prefix, tk.split(":")[0]))}


# ---------- Use it / Keep old / 5 more ----------
def _retired(tk: str) -> bool:
    """ADR 0089: The One, Next part, fill and loop lessons belong to the one learner (whole library, every 5 Confirms,
    scoreboard-gated). Results these per-folder lessons saved before it are old and never offered or used."""
    return tk in (REGION_TK, LOOP_TK) or tk.split(":")[-1] in ("drop", "section")


def use(prefix: str, tk: str) -> dict:
    if _retired(tk):
        return {"error": "the one learner does this now (Tuning › Learning)"}
    """Andy tapped Use it: keep what the type learned in the folder preset, then re-place markers on that type's
    unconfirmed songs (old warps kept in asd-history). Confirmed songs never change."""
    import bakeoff as B
    if E.JOB["running"]:
        return {"error": "a job is running"}
    if tk in (REGION_TK, LOOP_TK):
        prefix = _region_owner(prefix, tk)
    t = (_load().get(prefix) or {}).get(tk)
    if not t or not t.get("result"):
        return {"error": "nothing learned yet"}
    if tk in (REGION_TK, LOOP_TK):
        out = _use_fill(prefix, t) if tk == REGION_TK else _use_loop(prefix, t)
        with QLOCK:
            q = _load()
            q[prefix][tk].update(status="asking", result=None, used=time.strftime("%Y-%m-%d %H:%M"),
                                 next_at=q[prefix][tk].get("regions", 0) + PER_ROUND)
            _save(q)
        return out
    op, topic = tk.split(":")
    res = t["result"]
    if topic == "drop":
        save_learned(prefix, op, topic, res["tuning"])
    elif topic == "section" and res.get("tuning"):
        _save_tuning_key(prefix, "section_w", res["tuning"])
    elif topic == "section":
        save_learned(prefix, op, topic, None if res["clue"] == "earliest" else res["clue"])
    elif topic == "tempo":
        save_learned(prefix, op, topic, res["feel"])
    elif topic in ("meter", "restart"):
        save_learned(prefix, op, topic, res.get("as"))
    todo = [r for r in _type_rels(prefix, op) if r not in t["answers"]]
    if topic == "drop":  # only the songs whose Drop the learned numbers move
        todo = [r for r in res.get("moved_rels") or [] if r not in t["answers"]]
    elif res.get("new", 0) <= res.get("now", 0):
        todo = []  # nothing better learned: the type is just marked as asked
    if topic in ("tempo", "meter", "restart"):  # only the songs unsure about it
        todo = [r for r in todo if topic in open_topics(next(y for y in E.tray() if y["rel"] == r))]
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
                        moved += bool(_remeter(r, res.get("as", "12/8")))
                    elif topic == "restart":
                        moved += bool(_rerestart(r, res.get("as", "no")))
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
        t = q[prefix][tk]  # ADR 0077 point 6: every 5 more answers try again (no round cap)
        t.update(status="asking", result=None, used=time.strftime("%Y-%m-%d %H:%M"),
                 next_at=len(t["answers"]) + PER_ROUND)
        _save(q)
    threading.Thread(target=go, daemon=True).start()
    return {"n": len(todo)}


def _resection(rel: str) -> bool:
    s = E.rel_to_path(rel)
    m = _mark(s)
    if m.get("confirmed") or m.get("locked") or m.get("drop") is None:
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
    if m.get("confirmed") or m.get("locked") or m.get("drop") is None:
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


def _remeter(rel: str, how: str, force: bool = False) -> bool:
    """ADR 0078 item 2. how "3": a waltz, kept at the counted beat with bars of 3, the finders look again. how "12/8":
    one steady grid at the felt beat, the Drop on the nearest felt 1. Old warp kept in asd-history either way."""
    import shutil
    s = E.rel_to_path(rel)
    m = _mark(s)
    if (m.get("confirmed") or m.get("locked")) and not force or m.get("drop") is None:
        return False
    # Andy 02:13 Dec 15: no 3/4 anywhere: a waltz is a Triplet song too (one waltz bar per felt beat, bars of 4)
    b, d, note = E.beats_for(s)
    fb, fd, drop = E.felt_grid(s, b, d, float(m["drop"]))
    asd = s.with_name(s.name + ".asd")
    if asd.exists():
        bk = E._aps().undo_dir(s.parent) / "asd-history"
        bk.mkdir(exist_ok=True)
        shutil.copy2(asd, bk / f"{s.name}.{int(time.time())}.asd")
    E.store_beats(s, fb, fd, f"tempo ok (slow 12/8, felt beat {60 / float(np.median(np.diff(fb))):.2f}; was {note})")
    E.save_mark(s, drop=round(drop, 3), meter="12/8", **({"feel": "slow128"} if m.get("feel") == "in3" else {}))
    E.write_full_warp(s, drop, False)
    x = next((y for y in E.tray() if y["rel"] == rel), {})
    E.tray_update(rel, pile_why=[w for w in x.get("pile_why") or [] if "12/8" not in w])
    return True


def _region_owner(prefix: str, tk: str = None) -> str:
    """The folder whose fill (or loop) regions have a result waiting (the list may be showing all folders)."""
    q = _load()
    return next((p for p, v in q.items() if p.startswith(prefix) and (v.get(tk or REGION_TK) or {}).get("status") == "result"), prefix)


def keep(prefix: str, tk: str) -> dict:
    if tk in (REGION_TK, LOOP_TK):
        prefix = _region_owner(prefix, tk)
    with QLOCK:
        q = _load()
        t = q[prefix][tk]
        t.update(status="asking", result=None, next_at=(t.get("regions", 0) if tk in (REGION_TK, LOOP_TK) else len(t["answers"])) + PER_ROUND)
        _save(q)
    return {"ok": True}


# ---------- Fill / tonA / tonB regions (ADR 0076 item 19) ----------
# Andy never gets asked about these. Each region he drags, marks or deletes counts; every 5 the app works out
# whether other fill-finder numbers would have found his fills, and if they would, stops him with the same
# Fix them / Keep old box. tonA/tonB edits are counted too but there is no finder number to learn yet.
REGION_TK = "regions:fill"
LOOP_TK = "regions:loop"  # Andy 2026-12-13 08:59: loop1/loop2 regions teach the loop finder (loops.py), every 5 like fills


def _region_prefix(rel: str) -> str:
    return rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""


def count_regions(rel: str, before: dict, edit: dict):
    """Called from Save/Confirm with the song's marks before the edit. Counts the regions Andy changed."""
    import fills as FL
    prefix = _region_prefix(rel)
    n = 0
    if "fills" in edit:
        old = [f for f in (before.get("fills") or []) if not f.get("removed")]
        for f in edit.get("fills") or []:
            if f.get("by") != "andy":
                continue
            same = any(abs(float(o["t"][0]) - float(f["t"][0])) <= 0.03 and abs(float(o["t"][1]) - float(f["t"][1])) <= 0.03 and o.get("by") == "andy" for o in old)
            if f.get("removed") or not same:
                n += 1
    nl = sum(1 for k in ("secA", "secB") if k in edit and edit[k] != before.get(k))
    if nl:
        _count_loops(rel, (rel.split("/", 1)[0] + "/") if "/" in rel else "", nl, before)  # loops are counted per top folder (taste, not genre)
    if not n:
        return
    with QLOCK:
        q = _load()
        t = q.setdefault(prefix, {}).setdefault(REGION_TK, {"rels": [], "answers": {}, "status": "asking",
                                                            "next_at": PER_ROUND, "result": None, "regions": 0})
        t["regions"] = t.get("regions", 0) + n
        t["answers"][rel] = {"pick": "region", "at": time.strftime("%Y-%m-%d %H:%M")}
        if rel not in t["rels"]:
            t["rels"].append(rel)
        due = False  # ADR 0089: fills learn in the one learner
        if due:
            t["status"] = "learning"
        _save(q)
    if due:
        threading.Thread(target=_learn_fill, args=(prefix,), daemon=True).start()
    del FL


def _count_loops(rel: str, prefix: str, n: int, before: dict):
    s = E.rel_to_path(rel)
    if not _mark(s).get("sec_app"):  # the app's own guess before he first moved it: what the old finder scored
        app = {k: before.get(k) for k in ("secA", "secB")} if before.get("secA") and not before.get("sec_by_andy") else None
        if app is None:
            try:
                v, _ = E.pred_for(s, before)
                app = {k: (v or {}).get(k) for k in ("secA", "secB")} if v else None
            except Exception:  # noqa: BLE001
                app = None
        if app:
            E.save_mark(s, sec_app=app)
    with QLOCK:
        q = _load()
        t = q.setdefault(prefix, {}).setdefault(LOOP_TK, {"rels": [], "answers": {}, "status": "asking",
                                                          "next_at": PER_ROUND, "result": None, "regions": 0})
        t["regions"] = t.get("regions", 0) + n
        t["answers"][rel] = {"pick": "region", "at": time.strftime("%Y-%m-%d %H:%M")}
        if rel not in t["rels"]:
            t["rels"].append(rel)
        due = False  # ADR 0089: loops learn in the one learner
        if due:
            t["status"] = "learning"
        _save(q)
    if due:
        threading.Thread(target=_learn_loop, args=(prefix,), daemon=True).start()


def _loop_truths(prefix: str) -> list:
    """Songs in the folder whose loops Andy set or kept: moved by him, or on a song he confirmed."""
    out = []
    for r in E.songs_under(prefix.rstrip("/")):
        s = E.rel_to_path(r)
        m = _mark(s)
        if m.get("secA") and (m.get("sec_by_andy") or m.get("locked") or m.get("confirmed")):
            out.append(r)
    return out


def _learn_loop(prefix: str):
    """Every 5 loop regions: would other clue weights have found his loops? (loops.fit, same bar = right)"""
    import loops as LP
    BUSY.update(running=True, step="Learning from your loop regions", done=0, total=0, error=None)
    res = {}
    try:
        rels = _loop_truths(prefix)
        items, olds, kept = [], {}, []
        BUSY["total"] = len(rels)
        for i, r in enumerate(rels):
            BUSY["done"] = i
            s = E.rel_to_path(r)
            m = _mark(s)
            bars = max(1, int(E.settings(s.parent).get("sectionBars", 8) or 8))
            try:
                F = LP.features(s, None, bars)
            except Exception:  # noqa: BLE001
                F = None
            if not F:
                continue
            good = {int(round(float(m[k][0]) / 4)) for k in ("secA", "secB") if m.get(k)}  # in no order (Andy 11:02)
            items.append((F, good))
            kept.append(r)
            olds[r] = m.get("sec_app") or {k: m.get(k) for k in ("secA", "secB")}  # never moved: he kept the app's guess
        if len(items) < 3:
            raise ValueError(f"only {len(items)} songs with loops and stems to learn from")
        cur = LP.current(E.rel_to_path(rels[0]))
        n = sum(len(g) for _, g in items)
        if cur.get("on"):
            now = LP.score(items, cur)
        else:  # the old finder's picks on these songs, when the app kept them; else count it as missing them
            now = 0
            for (F, good), r in zip(items, kept):
                p = olds.get(r) or {}
                ka, kb = (int(round(float(p[k][0]) / 4)) if p.get(k) else None for k in ("secA", "secB"))
                now += sum(LP._hits(ka, kb, good))
        best, new = LP.fit(items, cur)
        res = {"topic": "loop", "n": n, "now": now, "new": new, "tuning": best, "was": cur}
        if new > now:
            words = []
            a, b = best["a"], best["b"]
            if a["vocal"] < 0:
                words.append("loop1 leaves out the lead vocal")
            elif a["vocal"] > 0:
                words.append("loop1 keeps the vocal in")
            if b["vocal"] < 0:
                words.append("loop2 leaves out the lead vocal")
            if a["change"] + b["change"] >= 2 or a["pattern"] + b["pattern"] >= 1.5:
                words.append("loops start where a stem or the drum pattern changes")
            if a["chords"] + b["chords"] >= 1.5:
                words.append("a new chord loop starts a loop")
            if a["repeat"] >= 1:
                words.append("loop1 must repeat somewhere else")
            if a["phrase"] + b["phrase"] >= 1:
                words.append("loops start on a 4-bar phrase")
            res["said"] = f"From your {len(items)} songs with loops: " + ("; ".join(words) or "the loop finder gets new weights") + "."
            ch = []
            for x in E.tray():
                if x.get("st") != "done" or not x["rel"].startswith(prefix) or x["rel"] in rels:
                    continue
                s = E.rel_to_path(x["rel"])
                m = _mark(s)
                if m.get("confirmed") or m.get("locked") or m.get("sec_by_andy") or not m.get("secA"):
                    continue
                try:
                    bars = max(1, int(E.settings(s.parent).get("sectionBars", 8) or 8))
                    ka, kb = LP.pick(LP.features(s, None, bars), best)
                except Exception:  # noqa: BLE001
                    continue
                if ka is None:
                    continue
                oa = int(round(float(m["secA"][0]) / 4))
                ob = int(round(float(m["secB"][0]) / 4)) if m.get("secB") else None
                if (ka, kb) != (oa, ob):
                    ch.append({"rel": x["rel"], "old": f"loop1 bar {oa + 1}" + (f", loop2 bar {ob + 1}" if ob is not None else ""),
                               "new": f"loop1 bar {ka + 1}" + (f", loop2 bar {kb + 1}" if kb is not None else ""),
                               "secA": [ka * 4.0, (ka + bars) * 4.0], "secB": [kb * 4.0, (kb + bars) * 4.0] if kb is not None else None})
            res["changes"] = ch
    except Exception as e:  # noqa: BLE001
        res = {"error": str(e)}
        BUSY["error"] = str(e)
    finally:
        BUSY.update(running=False, step="")
    with QLOCK:
        q = _load()
        t = q[prefix][LOOP_TK]
        if res.get("tuning") and res.get("new", 0) > res.get("now", 0):
            t.update(result=res, status="result", note=None)
        else:
            t.update(result=None, status="asking", next_at=t.get("regions", 0) + PER_ROUND,
                     note=f"Your {t.get('regions', 0)} loop regions kept the current loop finder" + (f" ({res['error']})" if res.get("error") else "") + ".")
        _save(q)


def _save_tuning_key(prefix: str, key: str, val):
    """Learned finder weights go in the one learner's store (ADR 0089), for every folder."""
    import learner
    learner.set_extra(key, val)


def _use_loop(prefix: str, t: dict) -> dict:
    """Use it for loops: keep the weights (folder preset, else app-wide) and move the unconfirmed songs' loop guesses."""
    import learner
    res = t["result"]
    learner.set_extra("loop", res["tuning"])
    n = 0
    for c in res.get("changes") or []:
        s = E.rel_to_path(c["rel"])
        m = _mark(s)
        if m.get("confirmed") or m.get("locked") or m.get("sec_by_andy"):
            continue
        E.save_mark(s, secA=c["secA"], secB=c["secB"])
        n += 1
    return {"n": n}


def _fill_score(rels: list, prm: dict) -> int:
    """How many of Andy's own fill regions the finder gets with these numbers (same type, start within a 16th),
    minus the ones it finds that he deleted."""
    import fills as FL
    import tuning
    ok = 0
    for r in rels:
        s = E.rel_to_path(r)
        m = _mark(s)
        mine = [f for f in (m.get("fills") or []) if f.get("by") == "andy"]
        if not mine or m.get("drop") is None:
            continue
        b, d = _beats(s)
        p = tuning.current(s)
        p["fill"] = {**p["fill"], **prm}
        got = {str(f["kind"]): f for f in FL.find(s, b, d, float(m["drop"]), prm=p["fill"],
                                                    pickup_t=m.get("pickup_time") if E.PICKUP else None)}
        six = 60.0 / max(1e-6, float(np.median(np.diff(b)))) / 4
        for f in mine:
            g = got.get(str(f["kind"]))
            if f.get("removed"):
                ok += 0 if g is not None else 1
            elif g is not None and abs(float(g["t"][0]) - float(f["t"][0])) <= six:
                ok += 1
    return ok


def _learn_fill(prefix: str):
    import itertools
    import fills as FL
    import tuning
    BUSY.update(running=True, step="Learning from your fill regions", done=0, total=0, error=None)
    res = {"error": "nothing"}
    try:
        t = (_load().get(prefix) or {}).get(REGION_TK) or {}
        rels = list(t.get("rels") or [])
        cur = tuning.current(E.rel_to_path(rels[0]))["fill"] if rels else tuning.DEFAULTS["fill"]
        keys = list(tuning.RANGES["fill"])
        now = _fill_score(rels, {k: cur[k] for k in keys})
        best, best_s, best_d = None, now, 0.0
        rng = {k: (max(tuning.RANGES["fill"][k]) - min(tuning.RANGES["fill"][k])) or 1 for k in keys}
        for vals in itertools.product(*(tuning.RANGES["fill"][k] for k in keys)):
            cand = dict(zip(keys, vals))
            if cand["shortest"] > cand["longest"]:
                continue
            sc = _fill_score(rels, cand)
            dist = sum(abs(cand[k] - cur[k]) / rng[k] for k in keys)  # a tie goes to the numbers nearest today's
            if sc > best_s or (best is not None and sc == best_s and dist < best_d):
                best, best_s, best_d = cand, sc, dist
        n = sum(1 for r in rels for f in (_mark(E.rel_to_path(r)).get("fills") or []) if f.get("by") == "andy")
        res = {"topic": "fill", "n": n, "now": now, "new": best_s, "tuning": best, "was": {k: cur[k] for k in keys}}
        if best:
            words = []
            if best["ratio"] != cur["ratio"]:
                words.append("a softer roll already counts as a fill" if best["ratio"] < cur["ratio"] else "only a clearly busier bar counts as a fill")
            if best["longest"] != cur["longest"] or best["shortest"] != cur["shortest"]:
                lo_, hi_ = best["shortest"], best["longest"]
                words.append(f"fills are {lo_} beat{'s' if lo_ > 1 else ''} long" if lo_ == hi_ else f"fills are {lo_} to {hi_} beats long")
            res["said"] = f"From your {n} fill regions: " + (", and ".join(words) or "the fill finder gets new settings") + "."
            ch = []
            for x in E.tray():
                if x.get("st") != "done" or x.get("reviewed") or not x["rel"].startswith(prefix) or x["rel"] in rels:
                    continue
                s = E.rel_to_path(x["rel"])
                m = _mark(s)
                if m.get("confirmed") or m.get("locked") or m.get("drop") is None:
                    continue
                try:
                    b, d = _beats(s)
                    p = {**tuning.current(s)["fill"], **best}
                    new = FL.find(s, b, d, float(m["drop"]), prm=p)
                except Exception:  # noqa: BLE001
                    continue
                old = [f for f in (m.get("fills") or []) if f.get("by") != "andy" and not f.get("removed")]
                sig = lambda fs: sorted((str(f["kind"]), round(float(f["t"][0]), 1)) for f in fs)  # noqa: E731
                if sig(new) != sig(old):
                    o = old[0]["t"][0] if old else None
                    w = new[0]["t"][0] if new else None
                    ch.append({"rel": x["rel"], "old": o, "new": w, "fills": new})
            res["changes"] = ch
    except Exception as e:  # noqa: BLE001
        res = {"error": str(e)}
        BUSY["error"] = str(e)
    finally:
        BUSY.update(running=False, step="")
    with QLOCK:
        q = _load()
        t = q[prefix][REGION_TK]
        if res.get("tuning"):
            t.update(result=res, status="result", note=None)
        else:
            t.update(result=None, status="asking", next_at=t.get("regions", 0) + PER_ROUND,
                     note=f"Your {t.get('regions', 0)} fill and loop regions kept the current fill settings.")
        _save(q)


def _use_fill(prefix: str, t: dict) -> dict:
    """Fix them for fills: keep the numbers (folder preset, else app-wide) and put the new guesses on the songs."""
    import fills as FL
    import learner
    res = t["result"]
    learner.set_extra("fill", res["tuning"], merge=True)
    n = 0
    for c in res.get("changes") or []:
        s = E.rel_to_path(c["rel"])
        m = _mark(s)
        if m.get("confirmed") or m.get("locked"):
            continue
        mine = [f for f in (m.get("fills") or []) if f.get("by") == "andy"]
        E.save_mark(s, fills=FL.merge([dict(f, by="app") for f in c.get("fills") or []], mine) + [f for f in mine if f.get("removed")])
        n += 1
    return {"n": n}


def convert_in3() -> dict:
    """Andy 02:15 Dec 15 ("Convert all, with undo"): every song saved as In 3 (meter "3" or feel "in3"), confirmed ones
    too, moves to the 4/4 Triplet grid: one waltz bar per felt beat, The One on the same spot in the audio. Each old
    .asd is kept in asd-history (the undo) and the list of songs goes to STATE/convert-in3-<time>.json."""
    done, skipped = [], []
    for x in E.tray():
        rel = x["rel"]
        try:
            m = _mark(E.rel_to_path(rel))
        except Exception:  # noqa: BLE001
            continue
        if m.get("meter") != "3" and m.get("feel") != "in3":
            continue
        try:
            (done if _remeter(rel, "12/8", force=True) else skipped).append(rel)
        except Exception as e:  # noqa: BLE001
            skipped.append(f"{rel} ({e})")
    log = E.STATE / f"convert-in3-{time.strftime('%Y%m%d-%H%M%S')}.json"
    log.write_text(json.dumps({"converted": done, "skipped": skipped}, indent=1))
    return {"converted": len(done), "skipped": skipped, "log": str(log)}
