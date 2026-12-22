"""What Andy did to one song: Set, which Check steps, his own work. One place (Dec 22 architecture review idea 3).

Before this, engine (_his_work, keeps), testruns, train.score and lanes each had their own rule, with the Check steps
as bare numbers (0, 2, 7, 6), and one counted an old Beats tick as "Bar 1 checked".

    w = Work(m, rec, tray_row, answered)   # marks, the song's Check record (train.json), its run-list row
    w.set                  # Set: confirmed or locked in the notebook
    w.walked("bar1")       # he walked (or fixed) that step himself: it teaches Scan (train.checked_steps)
    w.done("parts")        # the step is ticked: walked, or ticked by a Set / finished Check
    w.his_work             # anything of his on the song: a redo of Scan never touches it
    w.keeps                # his work, or he checked its Beats or Bar 1

Steps by name: beats, bar1, parts, drums, chords, vocals. Pure: tested on plain dicts (tests/test_hiswork.py).
"""
from __future__ import annotations

# the step's slot in a Check record's "done" list and "checked" set (train.NSTEPS). Drums ticks two slots: 1 (tap-in)
# when walked, 6 (drum names) when done.
STEP = {"beats": 0, "drums": 1, "parts": 2, "chords": 4, "vocals": 5, "bar1": 7}
DONE_SLOT = {**STEP, "drums": 6}


class Work:
    def __init__(self, m: dict | None, rec: dict | None = None, tray: dict | None = None, answered: bool = False):
        self.m, self.rec, self.tray, self.answered = m or {}, rec or {}, tray or {}, bool(answered)

    @property
    def set(self) -> bool:
        return bool(self.m.get("confirmed") or self.m.get("locked"))

    def walked(self, step: str) -> bool:
        return STEP[step] in {int(i) for i in self.rec.get("checked") or []}

    def ticked(self, step: str) -> bool:
        d = self.rec.get("done") or []
        i = DONE_SLOT[step]
        return len(d) > i and bool(d[i])

    def done(self, step: str) -> bool:
        """Ticked in Check, walked, or the song is Set. An old Beats tick is never Bar 1 (Andy's card, Dec 22)."""
        return self.set or self.ticked(step) or self.walked(step)

    @property
    def his_work(self) -> bool:
        """Andy 2026-12-16 08:07: a redo of Scan never touches a song he set or answered."""
        m = self.m
        return bool(self.set or m.get("parts_by_andy") or m.get("sec_by_andy") or m.get("fill_checked")
                    or self.tray.get("reviewed") or self.answered)

    @property
    def keeps(self) -> bool:
        """Andy 2026-12-20: the one keep-rule for every redo of Scan."""
        return self.his_work or self.walked("beats") or self.walked("bar1")
