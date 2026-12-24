"""Song tags Andy sets by hand in the waveform header's Tags pop-up (his grill Dec 24): Instruments, Vocals and Mood.

They live in the song's marks ("instruments", "vocals", "mood"; lists of words) and go to Live as browser tags
(Instrument|Horns, Vocals|Male, Mood|Dreamy) on the full song, its stems and its rack. Each box suggests a starter list;
a word he types that isn't on it joins the list (kept in settings.json "tag_words") so spellings stay the same."""
from __future__ import annotations

import engine as E

# Andy's card 15:58 Dec 24: a starter list he can add to
STARTER = {
    "instruments": ["Bass", "Synth bass", "Piano", "Electric piano", "Organ", "Clavinet", "Electric guitar",
                    "Acoustic guitar", "Horns", "Trumpet", "Sax", "Trombone", "Flute", "Strings", "Harp", "Synth",
                    "Synth pad", "Synth lead", "Bells", "Vibraphone", "Marimba", "Congas", "Bongos", "Shaker",
                    "Tambourine", "Cowbell", "Turntable scratches", "Choir", "Talk box", "Vocal chops"],
    "vocals": ["Male", "Female", "Group", "Choir", "Rap", "Spoken", "None"],
    "mood": ["Happy", "Sad", "Dark", "Dreamy", "Uplifting", "Moody", "Chill", "Energetic", "Romantic", "Gritty"],
}
KINDS = {"instruments": "Instrument", "vocals": "Vocals", "mood": "Mood"}  # mark key -> Live tag name


def words(kind: str) -> list:
    """The suggestions for one box: the starter list, then the words he added."""
    extra = (E.settings().get("tag_words") or {}).get(kind) or []
    return STARTER[kind] + [w for w in extra if w not in STARTER[kind]]


def as_list(v) -> list:
    """A mark as a list of words. Old marks: vocals was one word, instruments [[family, exact], ..]."""
    if not v:
        return []
    if isinstance(v, str):
        return [v]
    return [x[1] if isinstance(x, (list, tuple)) and len(x) > 1 else x[0] if isinstance(x, (list, tuple)) else x
            for x in v if x]


def _clean(vals) -> list:
    out = []
    for v in vals or []:
        v = " ".join(str(v).replace("|", " ").split())[:40]
        if v and v.lower() not in (o.lower() for o in out):
            out.append(v[0].upper() + v[1:])
    return out


def save(rel: str, kind: str, vals) -> dict:
    """Set one kind's words on a song; new words join that box's list. Returns the song's marks."""
    if kind not in KINDS:
        raise ValueError(f"not a tag kind: {kind}")
    vals = _clean(vals)
    known = {w.lower(): w for w in words(kind)}
    vals = [known.get(v.lower(), v) for v in vals]  # the list's spelling wins ("horns" -> "Horns")
    new = [v for v in vals if v.lower() not in known]
    if new:
        tw = dict(E.settings().get("tag_words") or {})
        tw[kind] = list(tw.get(kind) or []) + new
        E.save_settings({"tag_words": tw})
    song = E.rel_to_path(rel)
    E.save_mark(song, **{kind: vals})
    return {"mark": E.mark_of(song), "words": {k: words(k) for k in KINDS}}


def live_tags(mk: dict) -> list:
    """Instrument|…, Vocals|…, Mood|… for a song's marks, in that order."""
    out = []
    for k, tag in KINDS.items():
        for w in as_list(mk.get(k)):
            t = f"{tag}|{w}"
            if t not in out:
                out.append(t)
    return out
