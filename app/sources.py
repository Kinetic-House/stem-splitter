"""What found each of Scan's guesses (Andy 05:24 UTC Dec 18, thread "Show what found each guess on hover").

Every guess Scan makes carries a "src" key from WORDS (parts, fills, drum / chord / vocal blocks). The page shows the
words when he hovers a guess block. Older saves have no "src": the page falls back to the kind's default (DEFAULT).
A new tool (SongFormer for parts, a listening model for drums or chords) adds its own key here and saves it on the
guesses it makes, so the hover stays right for old and new songs alike.
"""

WORDS = {
    "parts": "Found by Scan's own rules: where the drums, chords and singing change, counted on Beat This's bars. "
             "Names from Scan's rules too (singing, loudness, which parts sound alike).",
    "bar1": "Bar 1 found by Scan's own rules: three finders (groove, band coming in, singer) vote on Beat This's bars. "
            "Name from Scan's rules.",
    "intro": "Found by Scan's own rule: everything before Bar 1 is the Intro.",
    "songformer": "Found by SongFormer (an AI trained on songs with their parts written down).",
    "partsai": "Found by SongFormer (an AI trained on songs with their parts written down), taught the sections you set.",
    "energy": "Found by Scan's rules for songs with no singing: a part starts where the energy changes, or where the chords "
              "change in a song that stays equally loud.",
    "fills": "Found by Scan's own fill finder: where the drum stem breaks from its groove just before a 1.",
    "drums": "Hits picked out by Scan's own hit sorter, then named by matching the Groove MIDI library "
             "(pro drummers' beats) and your set songs.",
    "chords": "Found by Scan's chord reader on the tonal stem (Chordino's method, built on Essentia).",
    "drum model": "Named by the drum listening model: a music AI (MERT) hears the Drums stem, and a small learner "
                  "trained on Google's Groove drum recordings and your named songs picks the groove.",
    "vocals": "The lead singer (split from the backing voices on Modal) heard for pitch: Male, Female or Stacked, from "
              "the main artist's sex on MusicBrainz and the pitch; + BGV where backing voices sing with it.",
}

# the default key for each kind of guess, for saves made before guesses carried "src"
DEFAULT = {"parts": "parts", "bar1": "bar1", "intro": "intro", "fills": "fills", "drm": "drums", "ton": "chords", "vox": "vocals"}


def part_src(b: float) -> str:
    """A guessed part's source by where it starts: before Bar 1 = Intro, on Bar 1 = the Bar 1 vote, else the part finder."""
    return "intro" if b < -0.01 else "bar1" if abs(b) <= 0.01 else "parts"
