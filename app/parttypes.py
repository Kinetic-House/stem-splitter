"""The part types, in one table (Dec 17 architecture review idea 2). Python and the page both read it: the server puts
it in the page as PART_TYPES, so names, number keys, labels and the first/last rules can't drift apart.

A new part type is one row here (plus its colour token --part-<name> in app/ui/app.css, DESIGN.md §1).

Order matters: it is the order of every part menu, and the number keys follow it (` for the first, then 2, 3 ...;
1 is Bar 1).
"""
from __future__ import annotations

# name, short (chips), numbered (Verse 1, Verse 2 ...), place ("first"/"last": where it must sit in the song)
TYPES = (
    {"name": "Intro", "short": "Intro", "numbered": False, "place": "first"},   # Andy 2026-12-14
    {"name": "Verse", "short": "Verse", "numbered": True, "place": None},
    {"name": "Pre", "short": "Pre", "numbered": True, "place": None},
    {"name": "Chorus", "short": "Chorus", "numbered": True, "place": None},
    {"name": "Post", "short": "Post", "numbered": True, "place": None},
    {"name": "Bridge", "short": "Bridge", "numbered": True, "place": None},
    {"name": "Instrumental", "short": "Instr", "numbered": True, "place": None},
    {"name": "Break", "short": "Break", "numbered": True, "place": None},
    {"name": "Outro", "short": "Outro", "numbered": False, "place": "last"},    # Andy 2026-12-17: back, only a new ending part
)
for i, t in enumerate(TYPES):
    t["key"] = "`" if i == 0 else str(i + 1)  # ` Intro, 2 Verse ... 9 Outro (1 is Bar 1)

NAMES = tuple(t["name"] for t in TYPES)
BY_NAME = {t["name"]: t for t in TYPES}

# Old names in saved answers -> today's types (Andy 2026-12-14 00:19 local: Pre-chorus = Pre, Build-up = Pre, ...).
OLD_NAMES = (("Pre-chorus", "Pre"), ("Post-chorus", "Post"), ("Build-up", "Pre"), ("Breakdown", "Break"), ("Groove A", "Instrumental"),
             ("Groove B", "Instrumental"), ("Groove C", "Instrumental"))


def labels(names) -> list:
    """Song-order names -> labels: numbered types count up (Verse 1, Verse 2), Intro and Outro stay bare; blank -> ""."""
    n, out = {}, []
    for nm in names:
        if not nm:
            out.append("")
            continue
        n[nm] = n.get(nm, 0) + 1
        out.append(f"{nm} {n[nm]}" if BY_NAME.get(nm, {"numbered": True})["numbered"] else nm)
    return out


def misplaced(names) -> str | None:
    """The first part (song order, blanks included) that sits where its type can't: a "first" type anywhere but first,
    a "last" type with a named part after it. None when all are in place. The page's setParts refuses the same."""
    for i, nm in enumerate(names):
        place = BY_NAME.get(nm, {}).get("place") if nm else None
        if (place == "first" and i > 0) or (place == "last" and any(names[i + 1:])):
            return nm
    return None


def for_page() -> list:
    return [dict(t) for t in TYPES]
