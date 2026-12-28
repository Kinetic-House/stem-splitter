import os

os.environ.setdefault("STEMAPP_CUTS", "offline")  # no Deezer lookups from tests (app/cuts.py)
os.environ.setdefault("STEMAPP_SINGERS", "off")  # no MusicBrainz lookups from tests (app/singers.py)
