"""The Lane for the drum and vocal stems (Andy 21:04-21:20 UTC Dec 16): one block per song part.

Drums: a rhythm name (grooves.py) plus a letter, so the same beat coming back shows the same letter
("Rock A", "Rock B"); Scan ranks every name for each block (closest first, for the right-click menu). Vocals: Male / Female / Group. A part where the stem is silent gets no block. Both are
guesses (shown faint) until Andy fixes them: drums by picking a name, vocals by right-click cycling. His picks are
kept in the song's marks ("drum_fix", "vocal_fix", by the part's beat) and win from then on.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

import engine as E
import grooves as G
import starts

GROOVES = G.NAMES  # the rhythm names (grooves.py, Andy 20:04-20:11 UTC Dec 17)
# Andy's grill Q11 (23:39 UTC Dec 23): the lead's kind (Male / Female / Stacked: one singer stacked, or a choir) plus a
# BGV tag where backing vocals (oohs, ahhs, answers) sing with it. "Group" was the old name for Stacked.
VOICES = ["Male", "Female", "Stacked"]
VOCALS = VOICES + [f"{v} + BGV" for v in VOICES]


def voice_name(n: str) -> str:
    return re.sub(r"^Group\b", "Stacked", str(n or ""))
VERSION = 5  # 5: drum blocks keep their seconds (the drum model); 4: lead kind + BGV tag from the lead/backing split (Andy's grill Q11); 2: vocal blocks keep their pitch + poly (for Learn); 3: drum blocks rank the Dec 17 rhythm names, keep hits
_CACHE: dict = {}
FIX_KEY = {"ton": "chord_fix", "drm": "drum_fix", "vox": "vocal_fix"}


# ---------- his fixes, drafts and finished sections (Andy 21:35-21:59 UTC Dec 16) ----------
# In Learn a fix is a DRAFT (marks "lane_draft"[stem]["fix"]) until he saves the whole step; outside Learn it saves
# at once. A section he finishes with Enter goes in "lane_draft"[stem]["ok"] in Learn, "lane_ok"[stem] once saved:
# the blocks in it he didn't touch count as right. Only saved fixes and sections are scored or learned from.
def _k(b) -> str:
    return f"{float(b):g}"


class Answers:
    """One stem's answers in one song, draft or set, in one place (Dec 17 architecture review idea 5).
    Three kinds: "fix" (his picks by block start; "" = back to Scan's guess), "ok" (sections he finished) and "cuts"
    (his whole list of starts; None = back to Scan's blocks). Set answers live in marks drum_fix/vocal_fix/chord_fix,
    lane_ok[stem] and lane_cuts[stem]; drafts in lane_draft[stem][kind] until the step is saved.
    Pure: put()/commit() return the marks to save, so it is tested on plain dicts."""
    KINDS = ("fix", "ok", "cuts")

    def __init__(self, m: dict, stem: str):
        if stem not in FIX_KEY:
            raise ValueError(f"no bar for {stem}")
        self.m, self.stem = m, stem

    def _draft(self) -> dict:
        return ((self.m.get("lane_draft") or {}).get(self.stem) or {})

    def get(self, kind: str, drafts: bool = True):
        d = self._draft() if drafts else {}
        if kind == "fix":
            f = dict(self.m.get(FIX_KEY[self.stem]) or {})
            for k, v in (d.get("fix") or {}).items():
                if v in (None, ""):
                    f.pop(k, None)
                else:
                    f[k] = v
            return f
        if kind == "ok":
            return set((self.m.get("lane_ok") or {}).get(self.stem) or []) | set(d.get("ok") or [])
        if kind == "cuts":
            return d["cuts"] if "cuts" in d else (self.m.get("lane_cuts") or {}).get(self.stem)
        raise KeyError(kind)

    def _set(self, kind: str, value) -> dict:
        """Marks to save to put value straight into the set answers."""
        if kind == "fix":
            cur = dict(self.m.get(FIX_KEY[self.stem]) or {})
            for k, v in value.items():
                if v in (None, ""):
                    cur.pop(k, None)
                else:
                    cur[k] = v
            return {FIX_KEY[self.stem]: cur or None}
        if kind == "ok":
            ok = dict(self.m.get("lane_ok") or {})
            ok[self.stem] = sorted(set(ok.get(self.stem) or []) | set(value), key=float)
            return {"lane_ok": ok or None}
        lc = dict(self.m.get("lane_cuts") or {})
        if value is None:
            lc.pop(self.stem, None)
        else:
            lc[self.stem] = value
        return {"lane_cuts": lc or None}

    def put(self, kind: str, value, draft: bool) -> dict:
        """Marks to save. fix: {block start: name or None}; ok: section starts finished; cuts: the whole list or None."""
        if kind not in self.KINDS:
            raise KeyError(kind)
        if not draft:
            return self._set(kind, value)
        d = dict(self.m.get("lane_draft") or {})
        x = dict(d.get(self.stem) or {})
        if kind == "fix":
            x["fix"] = {**(x.get("fix") or {}), **{k: (v if v not in (None, "") else "") for k, v in value.items()}}
        elif kind == "ok":
            x["ok"] = sorted(set(x.get("ok") or []) | set(value), key=float)
        else:
            x["cuts"] = value
        d[self.stem] = x
        return {"lane_draft": d}

    def commit(self) -> dict:
        """He saved the step: every draft becomes his answer, and the stem's drafts go."""
        upd = {}
        x = self._draft()
        for kind in self.KINDS:
            if kind in x and (kind != "ok" or x["ok"]):
                upd.update(self._set(kind, x[kind]))
        upd.setdefault(FIX_KEY[self.stem], dict(self.m.get(FIX_KEY[self.stem]) or {}) or None)
        upd.setdefault("lane_ok", dict(self.m.get("lane_ok") or {}) or None)
        d = dict(self.m.get("lane_draft") or {})
        d.pop(self.stem, None)
        upd["lane_draft"] = d or None
        return upd


def _save(rel: str, stem: str, kind: str, value, draft: bool):
    s = E.rel_to_path(rel)
    E.save_mark(s, **Answers(E.mark_of(s), stem).put(kind, value, draft))


def fixes(m: dict, stem: str, drafts: bool = True) -> dict:
    """His picks for a stem's Lane by block start (draft picks on top). A draft "" = back to the app's guess."""
    f = Answers(m, stem).get("fix", drafts)
    if stem == "drm":  # old groove names read as the new ones (rhythm names, PR 221)
        f = {k: G.new_name(v) for k, v in f.items()}
    if stem == "vox":
        f = {k: voice_name(v) for k, v in f.items()}
    return f


def ok_sections(m: dict, stem: str, drafts: bool = True) -> set:
    return Answers(m, stem).get("ok", drafts)


def _put(rel: str, stem: str, updates: dict, draft: bool):
    """updates: {block start key: value or None}."""
    _save(rel, stem, "fix", updates, draft)


def section_done(rel: str, stem: str, b0: float, draft: bool = True) -> dict:
    """Enter on a section (Andy 21:35): it is finished; its untouched blocks count as right."""
    _save(rel, stem, "ok", [_k(b0)], draft)
    return lane(rel, stem)


def commit(rel: str, stem: str) -> dict:
    """He saved the step: the drafts become his answers."""
    s = E.rel_to_path(rel)
    E.save_mark(s, **Answers(E.mark_of(s), stem).commit())
    return lane(rel, stem)


# ---------- his own starts per stem (Andy 07:19-07:23 UTC Dec 17) ----------
# Each stem's bar works like Full's parts bar: he drags, adds, removes and renames its blocks anywhere. Once he has
# changed a stem's starts, the whole list is kept in marks "lane_cuts"[stem] (in Check: "lane_draft"[stem]["cuts"]
# until the step is saved): [{"b": start beat, "n": name ("" = nothing there), "l": drum letter, "by": "andy"|"app"}].
# A block runs to the next start; the last entry is a blank that marks where the last block ends. Moving a song
# part never moves these (Andy 07:21). With no list, the stem shows Scan's blocks plus his renames as before.
def cuts_of(m: dict, stem: str, drafts: bool = True):
    c = Answers(m, stem).get("cuts", drafts)
    if stem == "drm" and c:  # old groove names read as the new ones (rhythm names, PR 221)
        c = [{**x, "n": G.new_name(x.get("n"))} for x in c]
    return c


def _clean_cuts(stem: str, cuts) -> list | None:
    if cuts is None:
        return None
    out = []
    for c in sorted(cuts, key=lambda c: float(c["b"])):
        b = round(float(c["b"]), 4)
        n = str(c.get("n") or "").strip()
        if stem == "drm":
            n = G.new_name(n)
        if stem == "vox":
            n = voice_name(n)
        if stem == "drm" and n and n not in GROOVES:
            raise ValueError(f"unknown groove: {n}")
        if stem == "vox" and n and n not in VOCALS:
            raise ValueError(f"not a voice: {n}")
        if stem == "ton" and n:
            import chords as CH
            if not CH.parse(n):
                raise ValueError(f"not a chord: {n}")
            n = CH.pretty(n)
        y = {"b": b, "n": n, "by": "andy" if c.get("by") == "andy" else "app"}
        if stem == "drm" and n:
            y["l"] = str(c.get("l") or "A")[:1].upper()
        out.append(y)
    return starts.tidy(out, "n")  # one per beat, named wins, two blanks at the end -> the first is the end


def check_cuts(by_stem: dict) -> None:
    """Raises on any stem or name a save can't take, so a Set writes all of it or none of it."""
    for stem, cuts in (by_stem or {}).items():
        if stem not in FIX_KEY:
            raise ValueError(f"no bar for {stem}")
        _clean_cuts(stem, cuts)


def set_cuts(rel: str, stem: str, cuts, draft: bool = False) -> dict:
    """His whole list of starts for a stem (None = back to Scan's blocks)."""
    if stem not in FIX_KEY:
        raise ValueError(f"no bar for {stem}")
    _save(rel, stem, "cuts", _clean_cuts(stem, cuts), draft)
    return lane(rel, stem)


def andy_chords(m: dict, drafts: bool = False) -> list:
    """His own chords on the Tonal bar as [(b0, b1, chord)]: chord fixing is the Tonal bar's type box, like every
    other bar (Andy 23:25 UTC Dec 17). His starts list wins; without one, his single-block picks (Learn's chord_fix).
    Song parts read these for their chords, numbers and Live tags (engine.song_chords)."""
    cuts = cuts_of(m, "ton", drafts)
    if cuts:
        return [(b0, b1, c["n"]) for c, b0, b1 in starts.spans(cuts, 0, "n", 4) if c.get("by") == "andy"]
    out = []
    for k, v in fixes(m, "ton", drafts).items():
        c, b1 = (v.get("c"), float(v.get("b1", float(k) + 1))) if isinstance(v, dict) else (v, float(k) + 1)
        if c and b1 > float(k):
            out.append((float(k), b1, c))
    return sorted(out)


def _apply_cuts(stem: str, app_blocks: list, cuts: list) -> list:
    """His starts as blocks, each knowing what Scan said where it starts (for the score)."""
    def under(b):
        return next((x for x in app_blocks if x["b0"] - 1e-6 <= b < x["b1"] - 1e-6), None)
    end = max([x["b1"] for x in app_blocks] or [0])
    out = []
    for c, b0, b1 in starts.spans(cuts, end, "n", 4):
        u = under(b0) or {}
        y = {"b0": b0, "b1": b1, "by": c.get("by") or "andy"}
        if stem == "drm":
            y.update(name=c["n"], letter=c.get("l") or "A", label=f"{c['n']} {c.get('l') or 'A'}",
                     app=u.get("app") or (f"{u['name']} {u['letter']}" if u.get("name") else ""), app_name=u.get("app_name") or u.get("name"))
        elif stem == "vox":
            y.update(label=c["n"], app=u.get("app") or u.get("label") or "")
        else:
            g = list(u.get("guesses") or [])
            if c["n"] not in g:
                g.insert(0, c["n"])
            y.update(chord=c["n"], app=u.get("app") or u.get("chord") or "", guesses=g[:7])
        out.append(y)
    return out


def lane(rel: str, stem: str) -> dict:
    m = E.mark_of(E.rel_to_path(rel))
    cuts = cuts_of(m, stem)
    try:
        out = chord_lane(rel) if stem == "ton" else drum_lane(rel) if stem == "drm" else vocal_lane(rel)
    except Exception as e:  # noqa: BLE001  can't hear the stem: his own blocks still show
        if cuts is None:
            raise
        E._log(f"lane {stem}: {rel}: Scan's blocks not read ({type(e).__name__}: {e})")
        out = {"blocks": [], "names": GROOVES if stem == "drm" else VOCALS if stem == "vox" else []}
    out["scan"] = out.get("blocks") or []  # Scan's own blocks, for "Back to Scan's blocks" before Set
    if cuts is not None:
        out["blocks"] = _apply_cuts(stem, out.get("blocks") or [], cuts)
        out["cuts"] = cuts
    out["ok"] = sorted(ok_sections(m, stem), key=float)
    out["sections"] = [{"b0": b0, "b1": b1, "name": nm} for b0, b1, _, _, nm in _parts(rel)]
    out["draft"] = bool(((m.get("lane_draft") or {}).get(stem) or {}))
    return out


def learned() -> dict:
    """What the Lane Learn buttons kept (only when it scored better on his checked sections)."""
    return dict((E.settings().get("lane_learned") or {}))


# ---------- parts in seconds ----------
def _parts(rel: str):
    """[(b0, b1, s0, s1, name)] for the song's parts (his, else the app's), or []."""
    s = E.rel_to_path(rel)
    ps = (E.song_parts(rel) or {}).get("parts") or []
    bm = E._beat_map(s)
    if not ps or not bm:
        return []
    _, to_s = bm
    try:
        import soundfile as sf
        end_s = sf.info(str(s)).duration
    except Exception:  # noqa: BLE001
        end_s = float(to_s(ps[-1]["b"] + 64))
    out = []
    for i, p in enumerate(ps):
        b0 = float(p["b"])
        s0 = float(to_s(b0))
        if i + 1 < len(ps):
            b1 = float(ps[i + 1]["b"])
            s1 = float(to_s(b1))
        else:
            s1 = end_s
            b1 = float(E._beat_map(s)[0](s1))
        if s1 - s0 > 0.5:
            out.append((b0, b1, s0, s1, p.get("name")))
    return out


def _cached(rel: str, kind: str, fn):
    s = E.rel_to_path(rel)
    st = E.stem_path(s, "drm" if kind == "drums" else "vox")
    if not st:
        return []
    parts = _parts(rel)
    key = (kind, str(st), st.stat().st_mtime, tuple((round(a, 2), round(b, 2)) for a, b, *_ in parts), VERSION)
    if _CACHE.get(kind + rel, {}).get("k") == key:
        return _CACHE[kind + rel]["v"]
    import apart  # what the listening libraries keep goes back to the Mac with the helper process
    v = apart.call(f"lanes.{fn.__name__}", s, st, parts)
    _CACHE[kind + rel] = {"k": key, "v": v}
    return v


# ---------- drums ----------
def _grid16(hits, s0, s1, bar_s, start):
    """Share of bars with a hit on each 16th step (16 steps), counted from `start` on bars of bar_s seconds."""
    nb = max(1, int(round((s1 - s0) / bar_s)))
    grid = np.zeros(16)
    for t in hits:
        if s0 - 0.03 <= t < s1:
            ph = ((t - start) / bar_s) % 1.0
            grid[int(round(ph * 16)) % 16] += 1
    return np.clip(grid / nb, 0, 1)


def groove_rank(K, S, H, bpm: float, swung: bool, mine: list | None = None) -> list:
    """Every rhythm name for one part's 16-step kick / snare / hat pattern, closest first (grooves.rank)."""
    return [n for n, _ in G.rank(np.r_[K, S, H], bpm, swung, mine)]


def groove_name(K, S, H, bpm: float, swung: bool) -> str:
    return groove_rank(K, S, H, bpm, swung)[0]


def _drums(s: Path, drm: Path, parts):
    import drums as DR
    m = E.mark_of(s)
    try:
        b = np.asarray(E.beats_for(s)[0], float)
        bar_s = 4 * float(np.median(np.diff(b)))
    except Exception:  # noqa: BLE001
        return []
    start = float(m.get("drop") or b[0])
    bpm = 60.0 / (bar_s / 4)
    swung = (m.get("feel") in ("swung", "shuffle", "slow128"))
    out = []
    for b0, b1, s0, s1, name in parts:
        try:
            h = DR._sorter(s, drm, s0, s1)
        except Exception:  # noqa: BLE001
            h = None
        bars = max(1.0, (s1 - s0) / bar_s)
        if not h or (len(h["kick"]) + len(h["snare"])) / bars < 1.5:
            continue  # no drums here: no block
        K, S_, H = (_grid16(h[k], s0, s1, bar_s, start) for k in ("kick", "snare", "hat"))
        out.append({"b0": b0, "b1": b1, "s0": float(s0), "s1": float(s1), "vec": np.r_[K, S_, H], "bpm": bpm, "swung": swung,
                    "hits": {k: [round(float(t), 4) for t in h[k] if s0 - 0.03 <= t < s1] for k in ("kick", "snare", "hat")}})
    return out


def _same_pattern(u, v) -> bool:
    return u is not None and v is not None and float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9)) >= 0.85


def _letters(blocks, key="name"):
    """Same groove name + a similar pattern = same letter (A, B, ...), in order of first use."""
    seen: dict = {}
    for x in blocks:
        grp = seen.setdefault(x[key], [])
        v = x.get("vec")
        hit = next((j for j, u in enumerate(grp) if v is None or u is None or _same_pattern(u, v)), None)
        if hit is None:
            grp.append(v)
            hit = len(grp) - 1
        x["letter"] = "ABCDEFGH"[min(hit, 7)]


def _twins(blocks):
    """Blocks whose drums play the same pattern share a "twin" number, whatever they're named: setting one rhythm
    fills it in wherever else that beat plays in the song (Andy 19:56 UTC Dec 17)."""
    seen: list = []
    for x in blocks:
        v = x.get("vec")
        j = next((i for i, u in enumerate(seen) if _same_pattern(u, v)), None)
        if j is None:
            seen.append(v)
            j = len(seen) - 1
        x["twin"] = j


def _app_drums(rel: str) -> list:
    """Scan's drum blocks, each with its rhythm names closest first ("guesses"), its top name and a letter.
    Ranked here (not cached) so the parts Andy has set on learned songs count at once."""
    mine = drum_examples()
    out = []
    import drum_model as DM
    s, drm = E.rel_to_path(rel), None
    try:
        drm = E.stem_path(s, "drm") if DM.on() else None
    except Exception:  # noqa: BLE001
        pass
    for x in _cached(rel, "drums", _drums):
        y = dict(x)
        y["guesses"] = [n for n, _ in G.rank(x["vec"], x.get("bpm"), x.get("swung"), mine)]
        if drm is not None:  # the drum listening model, once switched on (scored at ~50 of his named songs)
            try:
                g = DM.block_guesses(drm, x["s0"], x["s1"]) if "s0" in x else None
                if g:
                    y["guesses"] = g + [n for n in y["guesses"] if n not in g]
                    y["src"] = "drum model"
            except Exception as e:  # noqa: BLE001
                E._log(f"drum model: {s.name}: {e}")
        y["name"] = y["guesses"][0]
        out.append(y)
    _letters(out)
    _twins(out)
    return out


def drum_lane(rel: str) -> dict:
    s = E.rel_to_path(rel)
    app = _app_drums(rel)
    fix = fixes(E.mark_of(s), "drm")
    out = []
    for x in app:
        y = dict(x)
        y["app"] = f"{x['name']} {x['letter']}"
        y["app_name"] = x["name"]
        mine = fix.get(_k(x["b0"]))
        y["by"] = "andy" if mine else "app"
        y["src"] = x.get("src", "drums")  # what found it, for the hover (sources.py)
        if mine:
            y["name"] = mine
        out.append(y)
    _letters(out)
    import stepset
    named = stepset.on("grooveOn")  # Settings › Drum groove names Off: Scan's blocks stay unnamed, his names stay
    for y in out:
        if not named and y.get("by") != "andy":
            y["name"] = "Drums"
        y["label"] = f"{y['name']} {y['letter']}"
        for k in ("vec", "hits", "bpm", "swung", "s0", "s1"):
            y.pop(k, None)
    return {"blocks": out, "names": GROOVES}


def set_drum(rel: str, b0: float, name: str | None, draft: bool = False) -> dict:
    """He names a part's groove. Every part playing the same pattern that he hasn't named himself takes it too
    (Andy 21:39 Dec 16, 19:56 Dec 17)."""
    name = G.new_name(name)
    if name and name not in GROOVES:
        raise ValueError(f"unknown groove: {name}")
    app = _app_drums(rel)
    mine = fixes(E.mark_of(E.rel_to_path(rel)), "drm")
    me = next((x for x in app if abs(x["b0"] - float(b0)) < 1e-6), None)
    grp = [x for x in app if me and x["twin"] == me["twin"] and (x is me or _k(x["b0"]) not in mine)] or ([me] if me else [])
    keys = [_k(x["b0"]) for x in grp] or [_k(b0)]
    _put(rel, "drm", {k: name for k in keys}, draft)
    return lane(rel, "drm")


# ---------- vocals ----------
HZ, POLY = 255.0, 0.45  # Female from this median pitch up; Stacked from this share of 2+ notes at once
BGV_SHARE = 0.25         # a part has BGV when the backing voices sing in a quarter of its sung frames
SEX_FAR = {"male": 330.0, "female": 175.0}  # a lead this far off the artist's sex is someone else (a feature)


def voice_kind(f0, poly: float, hz: float | None = None, poly_at: float | None = None, sex: str | None = None) -> str:
    """Male / Female / Stacked from a part's sung pitches (Hz, voiced frames, or their median) and how often 2+ notes
    sound at once. sex = the main artist's on MusicBrainz (singers.py): Andy's "strong opinion" (grill Q11), so it
    decides unless the pitch is far off it (a male artist's song with a lead at 330 Hz+ is a featured woman)."""
    L = learned().get("vocals") or {}
    hz = float(hz if hz is not None else L.get("hz", HZ))
    poly_at = float(poly_at if poly_at is not None else L.get("poly", POLY))
    if poly >= poly_at:
        return "Stacked"
    f = float(np.median(f0))
    if sex == "male" and f < SEX_FAR["male"]:
        return "Male"
    if sex == "female" and f > SEX_FAR["female"]:
        return "Female"
    return "Female" if f >= hz else "Male"


def _vocals_split(s: Path, vox: Path, parts, v: dict):
    """_vocals from the lead/backing split heard on Modal (cloud "voices"): per frame the lead's and the backing's
    level, the lead's pitch and how many notes it holds at once. The lead alone decides the kind, so backing
    voices no longer pull it toward Stacked; BGV = the backing sings in BGV_SHARE of the part's sung frames."""
    hop = float(v["hop"])
    ld, bd = np.asarray(v["lead_db"], float), np.asarray(v["back_db"], float)
    F, P = np.asarray(v["f0"], float), np.asarray(v["poly"], float)
    T = np.arange(len(ld)) * hop
    ref = np.percentile(np.r_[ld, bd], 95)
    out = []
    for b0, b1, s0, s1, name in parts:
        sel = (T >= s0) & (T < s1)
        on = sel & (np.maximum(ld, bd) >= ref - 25)
        if on.sum() < 0.15 * max(1, sel.sum()) or on.sum() < 6:
            continue
        lead = on & (ld >= ref - 25)
        vo = lead & (F > 70)
        back = on & (bd >= ref - 25) & (bd > ld - 12)
        if vo.sum() < 4:
            continue  # backing voices alone, no lead: no block
        out.append({"b0": b0, "b1": b1, "f0": float(np.median(F[vo])), "poly": float(np.mean(P[lead] >= 2)),
                    "bgv": bool(back.sum() >= BGV_SHARE * on.sum())})
    return out


def _vocals(s: Path, vox: Path, parts):
    try:
        import cloud
        v = cloud.get(vox, "voices")
    except Exception:  # noqa: BLE001
        v = None
    if v:
        return _vocals_split(s, vox, parts, v)
    import essentia.standard as es
    sr = 22050
    y = es.MonoLoader(filename=str(vox), sampleRate=sr)()
    fr, hop = 2048, 512
    w, sp = es.Windowing(type="hann"), es.Spectrum()
    yin = es.PitchYinFFT(frameSize=fr, sampleRate=sr, minFrequency=70, maxFrequency=1100)
    pk = es.SpectralPeaks(minFrequency=80, maxFrequency=2000, maxPeaks=30, orderBy="magnitude", sampleRate=sr)
    hp = es.HPCP(size=12, sampleRate=sr, minFrequency=80, maxFrequency=2000)
    rms = es.RMS()
    T, F, C, P, L = [], [], [], [], []
    for i, f in enumerate(es.FrameGenerator(y, frameSize=fr, hopSize=hop, startFromZero=True)):
        spec = sp(w(f))
        p, c = yin(spec)
        fq, mg = pk(spec)
        h = hp(fq, mg) if len(fq) else np.zeros(12)
        T.append(i * hop / sr)
        F.append(p)
        C.append(c)
        P.append(int(np.sum(h >= 0.6 * (h.max() + 1e-9))) if h.max() > 0 else 0)
        L.append(rms(f))
    T, F, C, P, L = map(np.asarray, (T, F, C, P, L))
    db = 20 * np.log10(L + 1e-9)
    ref = np.percentile(db, 95)
    out = []
    for b0, b1, s0, s1, name in parts:
        sel = (T >= s0) & (T < s1)
        on = sel & (db >= ref - 25)
        if on.sum() < 0.15 * max(1, sel.sum()) or on.sum() < 20:
            continue  # nobody sings here: no block
        vo = on & (C >= 0.8) & (F > 70)
        if vo.sum() < 10:
            continue
        poly = float(np.mean(P[on] >= 2))
        out.append({"b0": b0, "b1": b1, "f0": float(np.median(F[vo])), "poly": poly})
    return out


def vocal_lane(rel: str) -> dict:
    s = E.rel_to_path(rel)
    try:
        raw = _cached(rel, "vocals", _vocals)
    except Exception as e:  # noqa: BLE001
        E._log(f"vocal lane: {s.name}: {type(e).__name__}: {e}")
        raw = []
    fix = fixes(E.mark_of(s), "vox")
    try:
        import singers
        import stepset
        sex = singers.sex_of(singers.song_artist(s), ask=False) if stepset.on("vocalSex") else None  # looked up in Scan, never on open
    except Exception:  # noqa: BLE001
        sex = None
    import stepset
    kind_on = stepset.on("vocalKindOn")  # Settings › Vocal kind Off: blocks stay, Scan names no kind
    out = []
    for x in raw:
        y = {k: v for k, v in x.items() if k not in ("f0", "poly", "bgv")}
        kind = voice_kind([x["f0"]], x["poly"], sex=sex) if "f0" in x else voice_name(x.get("label", "Male"))
        y["app"] = (kind + (" + BGV" if x.get("bgv") else "")) if kind_on else "Vocals"
        y["label"] = y["app"]
        mine = fix.get(_k(x["b0"]))
        y["by"] = "andy" if mine else "app"
        y["src"] = "vocals"
        if mine:
            y["label"] = mine
        out.append(y)
    return {"blocks": out, "names": VOCALS}


def summary(rel: str) -> dict:
    """The song's main drums / vocals (the label covering most beats), for the library list."""
    def main(blocks, key):
        w: dict = {}
        for x in blocks:
            w[x[key]] = w.get(x[key], 0) + (x["b1"] - x["b0"])
        return max(w, key=w.get) if w else None
    s = E.rel_to_path(rel)
    d = main(drum_lane(rel)["blocks"], "name") if E.stem_path(s, "drm") else None
    v = main(vocal_lane(rel)["blocks"], "label") if E.stem_path(s, "vox") else None
    return {"drums": d or "No drums", "vocals": v or "None"}


# ---------- chords (the Tonal Lane) ----------
_CH_CACHE: dict = {}


def _chroma(ton: Path):
    """Bass + treble chroma and frame times of a tonal stem, saved beside the other listening results."""
    import chords as CH
    seen = E._saved(ton, f"chroma{CH.VERSION}")
    if seen is not None and "tr" in seen:
        return np.asarray(seen["b"], float), np.asarray(seen["tr"], float), np.asarray(seen["t"], float)
    b, tr, t = CH.chroma(ton)
    E._save_heard(ton, f"chroma{CH.VERSION}", {"b": b, "tr": tr, "t": t})
    return b, tr, t


def _chord_params() -> dict:
    import chords as CH
    p = learned().get("chords") or {}
    return {"k": float(p.get("k", CH.K)), "stay": float(p.get("stay", CH.STAY)), "bass_w": float(p.get("bass_w", CH.BASS_W))}


def _frames(ton: Path, params: dict, bonus=None, force=None):
    """Chord label per frame (and frame times): the saved reading when nothing is learned, favoured or forced."""
    import chords as CH
    if bonus is None and not force and ((params == _chord_params() and not learned().get("chords")) or by_model(ton)):
        return E._chord_frames(ton)
    b, tr, t = _chroma(ton)
    chart = E.chart_of(E._song_of_ton(ton))
    if chart:  # the Chordonomicon chart's hint stays on when Andy's own chords are favoured too (chords.chart_bonus)
        cb, _ = CH.chart_bonus(chart, E._chord_frames(ton)[0], bass_w=params["bass_w"])
        if cb is not None:
            bonus = cb if bonus is None else np.asarray(bonus, float) * cb
    return CH.decode(b, tr, k=params["k"], stay=params["stay"], bass_w=params["bass_w"], bonus=bonus, force=force), t


def by_model(ton: Path) -> bool:
    """The song's chords were read by the listening model (chords.read_lv: chords4 and newer). The reader in _frames is
    the older Essentia one (57% against 78-84% right), so what it hears must never replace a reading of the model's."""
    import chords as CH
    return CH.lv_ready() and any(E._saved(ton, f"chords{v}{c}") is not None for v in range(CH.VERSION, 3, -1) for c in ("", "c"))


def _repeats(lab: list, b_lo: int, spans: dict, ok: set, parts: list) -> list:
    """The model's reading with his corrections carried to the repeats (Andy 21:35 UTC Dec 16): in a part he finished,
    a chord he changed from X to Y is Y too where Scan read X in the other parts of that name. The rest stays as read."""
    out, swap = list(lab), {}
    for p in parts:
        if _k(p[0]) in ok and p[4]:
            for k, (c, b1) in spans.items():
                for b in range(max(int(np.floor(float(k))), int(p[0])), min(int(np.ceil(b1)), int(p[1]))):
                    if c and 0 <= b - b_lo < len(lab) and lab[b - b_lo] and lab[b - b_lo] != c:
                        swap.setdefault(p[4], {})[lab[b - b_lo]] = c
    for p in parts:
        if p[4] in swap and _k(p[0]) not in ok:
            for i in range(max(0, int(p[0]) - b_lo), min(len(lab), int(p[1]) - b_lo)):
                out[i] = swap[p[4]].get(lab[i], lab[i])
    return out


def _per_beat(ch, fb):
    """Majority chord per whole beat (None where nothing plays), a one-beat blip between the same chord folded in."""
    from collections import Counter
    if not len(fb):
        return [], 0
    b_lo, b_hi = int(np.floor(fb[0])), int(np.ceil(fb[-1]))
    idx = np.floor(fb).astype(int)
    per: dict = {}
    for c, i in zip(ch, idx):
        per.setdefault(int(i), []).append(c)
    lab = []
    for b in range(b_lo, b_hi):
        cs = [c for c in per.get(b, []) if c != "N"]
        heard = len(cs) >= 0.5 * max(1, len(per.get(b, [])))
        lab.append(Counter(cs).most_common(1)[0][0] if cs and heard else None)
    for i in range(1, len(lab) - 1):
        if lab[i - 1] is not None and lab[i - 1] == lab[i + 1] and lab[i] != lab[i - 1]:
            lab[i] = lab[i - 1]
    return lab, b_lo


def _fix_span(v, b0: float, app_blocks) -> tuple:
    """A chord fix is "Am7" (old: the app block starting there) or {"c": "Am7", "b1": 12}."""
    if isinstance(v, dict):
        return v.get("c"), float(v.get("b1", b0 + 1))
    hit = next((x for x in app_blocks if abs(x["b0"] - b0) < 1e-6), None)
    return v, float(hit["b1"]) if hit else b0 + 1


def _merge(lab, b_lo, by=None, app=None):
    out = []
    for i, c in enumerate(lab):
        if c is None:
            continue
        b = b_lo + i
        w = by[i] if by else "app"
        if out and out[-1]["chord"] == c and out[-1]["b1"] == b and out[-1]["by"] == w:
            out[-1]["b1"] = b + 1
        else:
            out.append({"b0": b, "b1": b + 1, "chord": c, "by": w, "app": app[i] if app else c})
    return out


SPAN_MAX = 60.0  # seconds of a highlighted stretch that are listened to


def chord_lane(rel: str) -> dict:
    """Every chord as a block where it changes (Andy 21:04-21:15 UTC Dec 16): [{b0, b1, chord, guesses, by, app}].
    A song the listening model read keeps that reading; only his corrections carry to the repeats (_repeats). On a song
    read by the older reader, once he has picked chords the rest is heard again FAVOURING them (Andy 21:35-21:38): chords he
    picked anywhere count a little likelier everywhere, and much likelier in parts of the same name as a part he
    finished. Finished parts keep what he saw when he pressed Enter."""
    from collections import Counter
    import chords as CH
    s = E.rel_to_path(rel)
    ton = E.stem_path(s, "ton")
    bm = E._beat_map(s)
    if not ton or not bm:
        return {"blocks": []}
    import stepset
    if not stepset.on("chordsOn") and not fixes(E.mark_of(s), "ton"):  # Settings › Chords Off (his chords still show)
        return {"blocks": [], "off": True}
    to_b, to_s = bm
    P = _chord_params()
    ch0, t = _frames(ton, P)
    if not len(t):
        return {"blocks": []}
    fb = to_b(t)
    lab0, b_lo = _per_beat(ch0, fb)
    pretty0 = [CH.pretty(c) if c else None for c in lab0]
    app_blocks = _merge(pretty0, b_lo)
    m = E.mark_of(s)
    fx = fixes(m, "ton")
    ok = ok_sections(m, "ton")
    parts = _parts(rel)
    spans = {k: _fix_span(v, float(k), app_blocks) for k, v in fx.items()}
    final = list(pretty0)
    if (spans or ok) and by_model(ton):
        for i, c in enumerate(_repeats(pretty0, b_lo, spans, ok, parts)):
            final[i] = c
    elif spans or ok:
        labs = CH.labels(P["bass_w"])
        ix: dict = {}
        for j, l in enumerate(labs):
            ix.setdefault(CH.pretty(l) if l != "N" else "N", []).append(j)
        n = len(labs)
        mine = {c for c, _ in spans.values() if c}
        bonus = np.ones((len(t), n))
        for c in mine:
            bonus[:, ix.get(c, [])] *= 2.0
        sec_of = lambda b: next((p for p in parts if p[0] <= b < p[1]), None)  # noqa: E731
        # chords of each finished part (after his fixes) make the same-named parts favour them
        by_name: dict = {}
        cur = list(pretty0)
        for k, (c, b1) in spans.items():
            for b in range(int(np.floor(float(k))), int(np.ceil(b1))):
                if 0 <= b - b_lo < len(cur) and c:
                    cur[b - b_lo] = c
        for p in parts:
            if _k(p[0]) in ok and p[4]:
                for b in range(int(p[0]), int(p[1])):
                    if 0 <= b - b_lo < len(cur) and cur[b - b_lo]:
                        by_name.setdefault(p[4], set()).add(cur[b - b_lo])
        fbi = np.floor(fb).astype(int)
        for i, b in enumerate(fbi):
            p = sec_of(b)
            if p and p[4] in by_name and _k(p[0]) not in ok:
                for c in by_name[p[4]]:
                    bonus[i, ix.get(c, [])] *= 2.5
        force = {}
        for k, (c, b1) in spans.items():
            js = ix.get(c) if c else None
            if js:
                for i in np.where((fb >= float(k)) & (fb < b1))[0]:
                    force[int(i)] = js[0]
        key = (str(ton), json.dumps(sorted((k, c, b1) for k, (c, b1) in spans.items())), json.dumps(sorted(ok)), json.dumps(P))
        if _CH_CACHE.get(rel, {}).get("k") == key:
            fav = _CH_CACHE[rel]["v"]
        else:
            try:
                chf, _ = _frames(ton, P, bonus=bonus, force=force)
                fav, _ = _per_beat(chf, fb)
                fav = [CH.pretty(c) if c else None for c in fav]
            except Exception as e:  # noqa: BLE001  can't hear it again (no Essentia, unreadable stem): his picks still show
                E._log(f"chord lane: {s.name}: not heard again ({type(e).__name__}: {e})")
                fav = list(pretty0)
            _CH_CACHE[rel] = {"k": key, "v": fav}
        for i in range(len(final)):
            p = sec_of(b_lo + i)
            if not (p and _k(p[0]) in ok):
                final[i] = fav[i] if i < len(fav) else final[i]
    by = ["app"] * len(final)
    for k, (c, b1) in spans.items():
        for b in range(int(np.floor(float(k))), int(np.ceil(b1))):
            i = b - b_lo
            if 0 <= i < len(final) and c:
                final[i] = c
                by[i] = "andy"
    blocks = _merge(final, b_lo, by, pretty0)
    idx = np.floor(fb).astype(int)
    for x in blocks:
        sel = [c for c, i in zip(ch0, idx) if x["b0"] <= i < x["b1"] and c != "N"]
        g = [CH.pretty(c) for c, _ in Counter(sel).most_common(4)]
        for c in list(g):  # its plain major/minor too, and the relative (same notes, other root)
            p = CH.triad(c)
            if p:
                for alt in (CH.key_name(*p), CH.key_name((p[0] + 9) % 12, "min") if p[1] == "maj" else CH.key_name((p[0] + 3) % 12, "maj")):
                    if alt not in g:
                        g.append(alt)
        g = g[:6]
        if x["app"] and x["app"] not in g:
            g.append(x["app"])  # the app's first reading stays one click away
        x["guesses"] = g
        x["src"] = "chords"
    return {"blocks": blocks}


def span_chords(rel: str, b0: float, b1: float, n: int = 4) -> list:
    """Scan's best chords for the stretch he highlighted (beats), likeliest first (Andy 04:54 UTC Dec 29: "selecting the
    audio section and choosing the app's best prediction, scan for it if it needs to"). Listens to that stretch only and
    saves nothing. Without the listening model: the chords already read there, the longest first."""
    from collections import Counter
    import apart
    import chords as CH
    s = E.rel_to_path(rel)
    ton, bm = E.stem_path(s, "ton"), E._beat_map(s)
    if not ton or not bm or b1 <= b0:
        return []
    a, b = (float(x) for x in bm[1](np.array([b0, b1], float)))
    a, b = max(0.0, a), min(b, max(0.0, a) + SPAN_MAX)
    if b <= a:
        return []
    if CH.lv_ready():
        try:
            return apart.call("chords.lv_span", ton, a, b, n)
        except Exception as e:  # noqa: BLE001  the saved reading still has something to offer
            E._log(f"chords of a stretch: {s.name}: not heard ({type(e).__name__}: {e})")
    ch, t = E._chord_frames(ton)
    t = np.asarray(t, float)
    seen = Counter(CH.pretty(c) for c, x in zip(ch, t) if a <= x < b and c != "N")
    return [c for c, _ in seen.most_common(n)]


def set_chord(rel: str, b0: float, chord: str | None, b1: float | None = None, draft: bool = False) -> dict:
    """He picks a chord block's chord (right-click, best guesses first). None/"" = back to the app's."""
    import chords as CH
    if chord:
        if not CH.parse(chord):
            raise ValueError(f"not a chord: {chord}")
        v = {"c": CH.pretty(chord), "b1": float(b1)} if b1 is not None else CH.pretty(chord)
    else:
        v = None
    _put(rel, "ton", {_k(b0): v}, draft)
    return lane(rel, "ton")


# ---------- the score: this song (top right) and every training song (Scores rows) ----------
LANE_OF = {1: "drm", 4: "ton", 5: "vox"}
WORD = {"drm": "Drums", "ton": "Chord", "vox": "Vocal"}


def _bar_word(beats: float) -> str:
    n = abs(beats) / 4
    if n < 0.2:
        return f"{abs(beats):g} beat{'s' if abs(beats) != 1 else ''} {'later' if beats > 0 else 'earlier'}"
    return f"{n:.0f} bar{'s' if round(n) != 1 else ''} {'later' if beats > 0 else 'earlier'}" if abs(n - round(n)) < 0.13 else f"{n:.1f} bars {'later' if beats > 0 else 'earlier'}"


def _lane_boxes(rel: str, stem: str, drafts: bool = False) -> list:
    """One box per block: ok = the app was right (an untouched block in a finished section), fix = he changed it,
    todo = not checked yet. Each box says what moved."""
    try:
        L = lane(rel, stem)
    except Exception:  # noqa: BLE001
        return []
    m = E.mark_of(E.rel_to_path(rel))
    ok = ok_sections(m, stem, drafts)
    secs = L.get("sections") or []
    out = []
    for x in L.get("blocks") or []:
        sec = next((p for p in secs if p["b0"] <= x["b0"] < p["b1"]), None)
        done = bool(sec and _k(sec["b0"]) in ok)
        now = x.get("chord") or x.get("label")
        was = x.get("app") or now
        bar = int(x["b0"] // 4) + 1
        where = f"{sec['name']} · bar {bar}" if sec and sec.get("name") else f"bar {bar}"
        if not done:
            out.append({"s": "todo", "tip": f"{where}: {now} (to check)"})
        elif x.get("by") == "andy" and was != now:
            out.append({"s": "fix", "tip": f"{where}: {WORD[stem]} {was} → {now}"})
        else:
            out.append({"s": "ok", "tip": f"{where}: {now} (Scan right)"})
    return out


def song_score(rel: str, parts: list | None = None) -> dict:
    """The selected song's score for the top-right panel (Andy 21:44-21:51 Dec 16): per Learn step, one box per guess:
    green = the app was right, orange = he fixed it (hover says what moved), grey = still to check.
    parts: the parts as he is editing them (unsaved), so Results and the pads follow his edits at once."""
    import train
    s = E.rel_to_path(rel)
    m = E.mark_of(s)
    import hiswork
    rec = train._read()["songs"].get(rel) or {}
    w = hiswork.Work(m, rec)  # the steps by name: done = ticked in Check, walked, or Set (hiswork.py)
    is_set = w.set
    g = m.get("app_guess") or {}
    bm = E._beat_map(s)
    steps = []
    # Beats (Andy 05:04 Dec 18: the first step, before Bar 1): Scan keeps no tempo guess to score against, so the step
    # shows done or to check; the beat test scores Beat This against his grids
    steps.append({"step": 0, "name": "Beats", "boxes": [] if w.done("beats") else [{"s": "todo", "tip": "Beats: to check"}],
                  "done": w.done("beats")})
    # Bar 1 (step 7). Andy's card Dec 22: an old Beats tick is not a Bar 1 check (some came from imports and Sets)
    b1_done = w.done("bar1")
    box = []
    if g.get("drop") is not None and m.get("drop") is not None and b1_done:
        d = float(m["drop"]) - float(g["drop"])
        if abs(d) <= 0.15:
            box.append({"s": "ok", "tip": "Bar 1: Scan right"})
        else:
            db = float(bm[0](float(m["drop"])) - bm[0](float(g["drop"]))) if bm else d * 2
            box.append({"s": "fix", "tip": f"Bar 1: moved {_bar_word(round(db * 4) / 4)}"})
    else:
        box.append({"s": "todo", "tip": "Bar 1: to check"})
    steps.append({"step": 7, "name": "Bar 1", "boxes": box, "done": b1_done})
    # Parts: each part he marked, and each part Scan guessed that he took out (partscore.py, the one rule)
    box = []
    ps = m.get("parts") or [] if parts is None else parts
    if parts is None and m.get("parts") is None:  # Scan's parts guess isn't saved until he asks (Andy 21:45 Dec 19)
        try:
            ps = E.song_parts(E.path_to_rel(s)).get("parts") or []
        except Exception:  # noqa: BLE001
            ps = []
    mine = bool(m.get("parts_by_andy")) and (w.ticked("parts") or is_set)
    if mine or (parts is not None and any(p.get("by") == "andy" for p in ps)):  # his edits show at once, before Set (Andy 17:28)
        import partscore
        r = partscore.for_song(s, ps)
        box = [{"s": b["s"], "tip": b["tip"] + (": Scan right" if b["s"] == "ok" else ""), "b": b["b"], "scan": b["scan"], "kind": b["kind"]} for b in r["boxes"]]
        if not m.get("parts_by_andy"):  # before Set: Scan's parts he hasn't touched are still to check
            his = {round(float(p["b"]), 2) for p in ps if p.get("by") == "andy"}
            box += [{"s": "todo", "tip": f"{p['name']} · bar {int(float(p['b']) // E.bar_len(s)) + 1}", "b": float(p["b"]), "scan": None, "kind": "todo"}
                    for p in partscore.dedupe_parts(ps) if p.get("name") and round(float(p["b"]), 2) not in his]
            box.sort(key=lambda b: b["b"])
    if not box:
        box.append({"s": "todo", "tip": "Parts: to check"})
    steps.append({"step": 2, "name": "Parts", "boxes": box, "done": bool(w.ticked("parts") or (is_set and m.get("parts_by_andy")))})
    for i, nm in ((1, "Drums"), (4, "Chords"), (5, "Vocals")):
        stem = LANE_OF[i]
        has = E.stem_path(s, stem) is not None
        b = _lane_boxes(rel, stem, drafts=True) if has else []
        steps.append({"step": i, "name": "Chords + key" if i == 4 else nm, "boxes": b, "done": w.ticked({1: "drums", 4: "chords", 5: "vocals"}[i]), "none": not b})
    return {"rel": rel, "steps": steps, "set": is_set, "train": is_set}


# ---------- What the old Lane Learn buttons kept (Dec 20: buttons gone; Teach Scan is the one way Scan learns) ----------


def drum_examples() -> list:
    """The drum parts Andy has set on songs Scan learns from, as [(name, 48-step pattern)] (kept by Learn)."""
    return [(x["name"], x["v"]) for x in (learned().get("drum_examples") or [])]


