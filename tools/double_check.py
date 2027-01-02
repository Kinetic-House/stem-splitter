"""The double check: songs Scan heard only once get the second listen, and a Bar 1 that sits on no counted beat is moved.

Andy Jan 2 2027: "i want to have all my song in my library as close as possible ready to go", tempo, Bar 1 and warp first, and
"so we dont over scan something that was already good". So everything that looks ready is locked, and a song changes only
where it has a clear fault and the new version sits better on its own hits.

  python tools/double_check.py plan [--hold PLAN.json ...] [--skip NAMES.txt]                    which songs, and why the others are locked (reads only)
  python tools/double_check.py run [--hold ...] [--skip ...] [--minutes M] [--songs N] [--only MODE ...] [--write]   dry unless --write
  python tools/library_run.py undo RUN_FOLDER [--rel REL] [--write]
  touch RUN_FOLDER/STOP

Locked, never written: songs Andy set, checked, edited or saved a warp on; every song that has had its second listen,
unless its Bar 1 is adrift(); songs in 3, without a beat, or heard by the old listener; the names in --skip.
--also SONGS.txt opens songs that count as his only because of an old undo (Hands.only_undone).
The rest, by mode():
  move    Bar 1 is adrift: it goes to the first bar line Scan counted, when a hit sounds there, with the warp made again from
          there. It keeps a "?". A song that has markers keeps everything when the new ones are no good.
          NOT FOR WRITING YET (practice run, Jan 2): on 34 of 50 songs Bar 1 sat whole bars before the first bar
          Scan counted (scan_bar1 counts back on purpose): a move would cut the opening off. Run with --only full number.
  full    never heard twice, not warped: the "?" or the percent, Bar 1 by Scan's own snare and first-hit rules, and markers
          only when drift_run.relock() says they beat the straight grid.
  number  warped already, held back before (--hold), or no drums to judge by: only the percent and the "?".
Notebook only, like a library run: no .asd, no audio, never Set, and the same undo.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "app"), str(HERE)) if p not in sys.path]
import engine as E  # noqa: E402
import library_run as LR  # noqa: E402

AWAY = 0.12     # s: Bar 1 this far from every counted beat is on none (Scan puts it on a hit up to 0.07 s from its beat)
UNDER = 0.07    # s: a hit this close to the new Bar 1 sounds there, and Bar 1 goes onto it
OPEN = {None, "done by a run", "hard: tempo jump or odd tempo", "hard: tempo moves"}  # kinds whose Bar 1 or warp may change
COUNT_ONLY = {"hard: no drums", "no Tonal stem"}
MOVED = "Bar 1 was on no beat and moved to the first bar Scan counted"
HELD = "the warp is in doubt"
UNDONE = "undo to before change"  # Andy's undo of December: takes a change back, and is no work of his by itself
ORDER = ("move", "full", "number")


def adrift(beats, bar1) -> bool:
    b = np.asarray(beats, float)
    return bar1 is not None and len(b) > 8 and float(np.min(np.abs(b - float(bar1)))) > AWAY


def first_bar(downs, hits) -> float | None:
    """The first bar line Scan counted, on the hit that sounds there; None when nothing does."""
    d, h = np.asarray(downs, float), np.asarray(hits or [], float)
    if not len(d) or not len(h):
        return None
    t = float(h[np.argmin(np.abs(h - d[0]))])
    return t if abs(t - d[0]) <= UNDER else None


class Hands(LR.Hands):
    """LR.Hands says which songs are Andy's; here a song in an old Check round he never worked on may be heard too."""

    def __init__(self, hold=(), skip=(), also=()):
        super().__init__()
        self.rounds, self.hold, self.skip, self.also = set(), set(hold), set(skip), set(also)

    def only_undone(self, rel: str) -> bool:
        """A song named in --also that counts as Andy's for nothing but an old undo in its history. Anything he does on it
        after the list was made is a new entry, and the song is his again."""
        song = E.rel_to_path(rel)
        if rel not in self.also or rel in self.train or E.keeps(rel, E.mark_of(song), self.tray.get(rel), self.ans, self.checked):
            return False
        mine = [(str(e.get("why") or ""), str(e.get("at") or "9")) for e in E._nb().history(song) if e.get("by") == "andy"]
        return all(w.startswith(LR.LISTENS) or w.startswith(UNDONE) and at < "2027" for w, at in mine)

    def sort(self, rel: str) -> tuple:
        """(mode, None) for a song to take, (None, why it is locked) for the others."""
        w = super().why_not(rel)
        if w == "Andy's" and self.only_undone(rel):
            s = E.rel_to_path(rel)
            w = "has a saved warp" if E.has_warp(s) else LR.hard(s, E.mark_of(s))
        if w not in OPEN | COUNT_ONLY:
            return None, w
        song = E.rel_to_path(rel)
        if rel in self.skip or song.stem in self.skip:
            return None, "left out by name"
        if "error" in (E.read_asd(song) or {}):  # also when asdtool is missing: has_warp() then says no warp
            return None, "its warp file can't be read"
        m, g = E.mark_of(song), E._nb().grid(song)
        if w == "done by a run":  # hear the kind of song behind it
            w = LR.hard(song, m)
            if w not in OPEN | COUNT_ONLY:
                return None, w
        heard = isinstance((m.get("scan_sure") or {}).get("agree"), (int, float))
        if w in OPEN and rel not in self.hold and adrift(g[0], m.get("drop")):
            return "move", None
        if heard:
            return None, "had its second listen"
        if w in COUNT_ONLY or rel in self.hold or (m.get("scan_warp") or {}).get("markers"):
            return "number", None
        return "full", None

    def why_not(self, rel: str) -> str | None:
        return self.sort(rel)[1]


def hear(rel: str, mode: str) -> dict:
    """The listening and the answer for one song, in a helper process. Saves nothing on the song."""
    import drift_run as DR
    import hits as H
    import sure as SU
    from scan_score import firsts_of
    song, t0 = E.rel_to_path(rel), time.time()
    m, (b, d, note) = E.mark_of(song), E._nb().grid(song)
    b, d, fenced = np.asarray(b, float), np.asarray(d, float), ""
    had = (m.get("scan_warp") or {}).get("markers") or []
    if mode == "full":
        b, d, fenced = SU.fence_grid(b, d)
    firsts = {k: {"t": v} for k, v in firsts_of(E, song).items()}
    heard = E.sure_listen(song, b, firsts)
    if heard.get("second_error"):  # not an answer about the song: leave it for the next run
        raise RuntimeError(heard["second_error"])
    sec = heard.get("second") or {}
    out = {"errors": [heard["drums_error"]] if heard.get("drums_error") else [], "did": mode,
           "second": {"cut": sec.get("cut"), **{k: [round(float(x), 3) for x in sec.get(k) or []] for k in ("beats", "downs")}}}
    old = m.get("drop")
    if mode == "number":
        sv = SU.sure(b, old, [x for x in sec.get("beats") or [] if x >= (sec.get("cut") or 0)], sec.get("downs") or [])
        sv = {**sv, "agree": round(float(sv["agree"]), 2), "moved": 0}
        if sv["sure"]:  # the count holds, but nothing here says the warp does
            sv.update(sure=False, why=(m.get("scan_sure") or {}).get("why") or (DR.MOVES if had else HELD))
        return done(out, sv, old, {}, t0)
    sh = H.song_hits(song, b, d)
    one = first_bar(d, sh["ful"]) if mode == "move" else old if old is not None else E.scan_bar1(song, b, d, hits=sh.get("clear", sh["ful"]))
    if one is None:
        if mode == "move":
            return leave(out, "no hit at the first bar line", t0)
        return done(out, {"sure": False, "agree": 0.0, "why": "no Bar 1 found", "moved": 0}, None, {}, t0)
    one, sv = E.sure_of(b, one, heard, d)
    one, fields = round(float(one), 4), {}
    two = sv["why"].startswith(("two listens heard two tempos", "the second listen found no beat", "no second listen", "no beat"))
    if two and mode == "move":
        return leave(out, sv["why"], t0)
    if two or (fenced and not sv["sure"]):  # the tempo itself is in doubt: nothing but the "?"
        return done(out, sv, old, {}, t0)
    got = DR.hear(rel, one, (b, d))
    look = DR.look(got)
    j = DR.relock(DR.straight(b, one), {**got, "beat_drums": DR.kicks_and_snares(song)}) if look["what"] == "warp" else look
    if j["what"] in ("warp", "on the grid", "shift"):
        fields["scan_warp"] = {k: j[k] for k in ("bar1", "bpm", "trust", "markers", "beats")}
    elif had:
        return leave(out, f"no good markers from the new Bar 1: {j.get('why') or j['what']}", t0)
    else:
        sv = {**sv, "sure": False, "why": sv["why"] or HELD}
    if mode == "move":
        sv = {**sv, "sure": False, "why": MOVED}
    if old is None or abs(float(old) - one) > 0.005:
        fields.update(drop=one, drop_how=E.BAR1_GUESS_HOW, confirmed=False)
    if fenced:
        out["grid"] = {"b": b.tolist(), "d": d.tolist(), "note": f"{note}; {fenced}"}
    return done({**out, "judged": j["what"] + (f": {j['why']}" if j.get("why") else "")}, sv, one, fields, t0)


def done(out: dict, sv: dict, bar1, fields: dict, t0: float) -> dict:
    return {**out, "sure": sv, "bar1": bar1, "warp": fields.get("scan_warp"), "secs": {"all": round(time.time() - t0, 1)},
            "fields": {"scan_sure": {**sv, "run": LR.RUN_V}, **fields}}


def leave(out: dict, why: str, t0: float) -> dict:
    return {**out, "did": f"left: {why}", "sure": {"why": why}, "secs": {"all": round(time.time() - t0, 1)}, "fields": {}}


def sorted_songs(rels, hands: Hands) -> tuple[dict, Counter]:
    take, locked = {}, Counter()
    for r in rels:
        mode, why = hands.sort(r)
        if mode:
            take[r] = mode
        else:
            locked[why] += 1
    return dict(sorted(take.items(), key=lambda x: ORDER.index(x[1]))), locked


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("plan", "run"))
    ap.add_argument("--hold", type=Path, nargs="*", default=[])
    ap.add_argument("--skip", type=Path)
    ap.add_argument("--also", type=Path)
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--songs", type=int)
    ap.add_argument("--only", choices=ORDER, nargs="+", default=ORDER)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.write and "move" in a.only:
        ap.error("moving Bar 1 cuts off good openings (see move above): use --only full number")
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    hold = {r["rel"] for f in a.hold for r in json.loads(f.read_text())["rows"]}
    hands = Hands(hold, [x.strip() for x in a.skip.read_text().splitlines() if x.strip()] if a.skip else (),
                  [x.strip() for x in a.also.read_text().splitlines() if x.strip()] if a.also else ())
    take, locked = sorted_songs(E.songs_under(""), hands)
    take = {r: k for r, k in take.items() if k in a.only}
    print(json.dumps({"take": Counter(take.values()), "locked": dict(locked.most_common())}, indent=1))
    if a.do == "plan":
        return
    import apart
    apart.ON = True
    folder = E.STATE / "undo" / "library-run" / (time.strftime("%Y%m%d-%H%M%S") + "-double-check")
    rep = LR.run(list(take), hands, folder, a.minutes, a.songs, a.write, listen=lambda r: apart.call("double_check.hear", r, take[r]),
                 say=lambda *x: print(*x, flush=True))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
