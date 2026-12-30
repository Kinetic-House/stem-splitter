"""The part types, in one table (Dec 17 architecture review idea 2). Python and the page both read it: the server puts
it in the page as PART_TYPES, so names, number keys, labels and the first/last rules can't drift apart.

A new part type is one row here (plus its colour token --part-<name> in app/ui/app.css, DESIGN.md §1).

Order matters: it is the order of every part menu, and the number keys follow it (1 for the first, then 2, 3 ...).
"""
from __future__ import annotations

# Andy 2026-12-22 (parts grill): SongFormer's 7 names. Post became Chorus and Break became Instrumental, on every song
# (names only, never timing), so Scan's parts and his use the same words.
# name, short (chips), numbered (Verse 1, Verse 2 ...), place ("first"/"last": where it must sit in the song)
TYPES = (
    {"name": "Intro", "short": "Intro", "numbered": False, "place": "first"},   # Andy 2026-12-14
    {"name": "Verse", "short": "Verse", "numbered": True, "place": None},
    {"name": "Pre", "short": "Pre", "numbered": True, "place": None},
    {"name": "Chorus", "short": "Chorus", "numbered": True, "place": None},
    {"name": "Post", "short": "Post", "numbered": True, "place": None},  # Andy's card 2026-12-22: back, so his post-choruses teach a later add-on (SongFormer has none)
    {"name": "Bridge", "short": "Bridge", "numbered": True, "place": None},
    {"name": "Instrumental", "short": "Instr", "numbered": True, "place": None},
    {"name": "Outro", "short": "Outro", "numbered": False, "place": "last"},    # Andy 2026-12-17: back, only a new ending part
)
# Andy's rule for each part, one short line, shown under Check's Parts question (07:25 UTC Dec 29: "remind me what the rules
# are for each section"). From his cards Dec 17-28, his words on drops (07:28) and the grill "lets solidify this" (07:33-08:18
# Dec 29). Pre, Post, Instrumental, Outro: his nine answers and song fixes 23:26-00:04 UTC Dec 29-30. Solos = Instrumental comes from his own marks (Sunshine of Your Love).
RULES = {
    "Intro": "An opening that starts smaller than the full band. It ends when the band comes in or real singing starts; talk and ad-libs are fine.",
    "Verse": "Starts at the first sung words, however quiet. Verses that touch are one, unless the band comes in or drops out.",
    "Pre": "Leads into the Chorus, any length, from where the singing changes. The same music is a Pre each time. A sung hook before a drop too.",
    "Chorus": "The main hook, sung, or the drop. Two in a row are one, unless the band comes in or drops out.",
    "Post": "New singing after the main hook, 4 bars or more. Only the band there = Instrumental, unless nobody sings in the song.",
    "Bridge": "New music, heard only once. If it comes back it's a Verse, or a Pre when it leads into a Chorus.",
    "Instrumental": "No lead singing: the band alone, even on the hook, or a solo, 2 bars or more. Talk, oohs and ad-libs are fine.",
    "Outro": "A new ending, or the band dropping away as the song winds down, even with singing. A Chorus repeating to the fade stays Chorus.",
}
for i, t in enumerate(TYPES):
    t["rule"] = RULES[t["name"]]
    t["key"] = str(i + 1)  # Andy 2026-12-22: 1 Intro, 2 Verse, 3 Pre, 4 Chorus, 5 Post, 6 Bridge, 7 Instrumental, 8 Outro (1 no longer sets Bar 1)

NAMES = tuple(t["name"] for t in TYPES)
BY_NAME = {t["name"]: t for t in TYPES}

# Old names in saved answers -> today's types (Andy 2026-12-14 00:19 local: Pre-chorus = Pre, Build-up = Pre, ...).
# Andy 2026-12-22: Break reads as Instrumental (SongFormer's names); Post stays Post (his card, same night).
OLD_NAMES = (("Pre-chorus", "Pre"), ("Post-chorus", "Post"), ("Build-up", "Pre"), ("Breakdown", "Instrumental"), ("Groove A", "Instrumental"),
             ("Groove B", "Instrumental"), ("Groove C", "Instrumental"), ("Break", "Instrumental"))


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


def why_misplaced(names) -> str | None:
    """The words the page shows when it refuses a part order (setParts), or None when every part is in place."""
    nm = misplaced(names)
    if nm is None:
        return None
    return f"{nm} is always the last part" if BY_NAME[nm]["place"] == "last" else f"The {nm} is always the first part"


def put_in_place(names) -> list:
    """Scan's parts: a part whose type can't sit where it is becomes Instrumental (an Intro after the first part, an
    Outro with a different named part after it), so Scan never saves an order the page would refuse. Repeated
    Outros at the end are left for the caller to fold into one."""
    out = list(names)
    for i, nm in enumerate(out):
        place = BY_NAME.get(nm, {}).get("place") if nm else None
        if (place == "first" and i > 0) or (place == "last" and any(q and q != nm for q in out[i + 1:])):
            out[i] = "Instrumental"
    return out


def join_verses(parts) -> list:
    """Verses that touch are one long Verse (Andy's card 05:57 UTC Dec 28 2026): a Verse right after a Verse is dropped,
    so the first one runs on. For Scan's guesses and for scoring them; the parts he set himself are never changed. A
    Verse of his after one that isn't stays, or his mark would be lost."""
    out = []
    for p in parts:
        last = out[-1] if out else None
        if last and p.get("name") == last.get("name") == "Verse" and (last.get("by") == "andy" or p.get("by") != "andy"):
            continue
        out.append(p)
    return out


def for_page() -> list:
    return [dict(t) for t in TYPES]
