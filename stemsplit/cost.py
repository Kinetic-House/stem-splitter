"""Cost guard for Modal runs (ADR 0024).

Before a run: estimate = songs x dollars_per_song, read this month's Modal spend, and only send
as many songs as fit under the monthly cap. The rest wait for next month (or a higher cap).
"""

from __future__ import annotations

import json
import math
import subprocess
from dataclasses import dataclass

from .config import Cost


def _sum_costs(node) -> float:
    """Add up every numeric 'cost' value in Modal's JSON report, whatever its nesting."""
    total = 0.0
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, (int, float, str)) and k.lower() in ("cost", "total_cost", "amount"):
                try:
                    total += float(v)
                except ValueError:
                    pass
            else:
                total += _sum_costs(v)
    elif isinstance(node, list):
        total += sum(_sum_costs(x) for x in node)
    return total


def month_to_date() -> float | None:
    """This month's Modal spend in dollars, or None if the CLI can't tell us."""
    try:
        out = subprocess.run(["modal", "billing", "report", "--for", "this month", "--json"],
                             capture_output=True, text=True, timeout=60, check=False)
        if out.returncode != 0 or not out.stdout.strip():
            return None
        return round(_sum_costs(json.loads(out.stdout)), 2)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


@dataclass
class Budget:
    songs: int
    estimate: float
    spent: float | None
    allowed: int  # songs that fit under the cap

    def summary(self, cap: float) -> str:
        spent = "unknown" if self.spent is None else f"${self.spent:.2f}"
        msg = f"{self.songs} songs, about ${self.estimate:.2f}. Modal this month so far: {spent} of ${cap:.2f} cap."
        if self.allowed < self.songs:
            msg += f" Only {self.allowed} fit under the cap; the rest wait."
        return msg


def budget(songs: int, rules: Cost, spent: float | None) -> Budget:
    estimate = round(songs * rules.dollars_per_song, 2)
    room = rules.monthly_cap if spent is None else max(rules.monthly_cap - spent, 0.0)
    fits = math.floor(room / rules.dollars_per_song + 1e-9) if rules.dollars_per_song > 0 else songs
    allowed = min(songs, fits)
    return Budget(songs, estimate, spent, allowed)
