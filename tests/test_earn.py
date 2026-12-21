"""The app's own guesses are kept at scan, also on songs with a fill (fills are saved as "t": [start, end])."""
import importlib
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_guess_kept_on_a_song_with_a_fill(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    import earn
    importlib.reload(earn)
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    E.save_mark(s, drop=9.6, section=[32.0, 28.8], pickup_time=None,
                fills=[{"t": [46.95, 48.0], "by": "app"}, {"t": [10.0, 11.0], "by": "andy"}, {"t": 20.5, "by": "app"}])
    earn.keep_guess(s)
    g = E.mark_of(s)["app_guess"]
    assert g["drop"] == 9.6 and g["section"] == 28.8
    assert g["fills"] == [46.95, 20.5]  # his own fill is not the app's guess; an old single-time fill still reads


def test_fill_score_reads_start_end_fills(tmp_path, monkeypatch):
    """Fills to check scoring threw "float() argument must be ... not 'list'" on every [start, end] fill (audit Dec 15)."""
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    import earn
    importlib.reload(earn)
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    E.save_mark(s, fills=[{"t": [46.95, 48.0], "by": "app"}, {"t": [20.0, 21.0], "by": "andy"}])
    assert earn.score_fills({"rel": "Motown/Am - 100 - Artist - Song.flac"}, s, 0.6) is False  # he added one
    assert "fills" in E.mark_of(s)["earn_scored"]


def test_backfill_writes_only_untouched_unconfirmed_songs(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    import earn
    importlib.reload(earn)
    sys.path.insert(0, str(APP.parent / "tools"))
    import guess_backfill as GB
    importlib.reload(GB)
    fills = [{"t": [46.95, 48.0], "by": "app"}]
    names = ["Plain", "Confirmed", "Moved", "Has Guess", "Parts Only", "Old Answer", "His Fill"]
    songs = {}
    for i, n in enumerate(names):
        s = root / "Motown" / f"Am - 100 - Artist - {n}.flac"
        write(s, song_audio(i + 1))
        E.save_mark(s, drop=9.6, section=[32.0, 28.8], fills=fills)
        songs[n] = s
    E.save_mark(songs["Confirmed"], confirmed=True)
    notebook.update(songs["Moved"], by="andy", why="drop", drop=19.2)
    E.save_mark(songs["Has Guess"], app_guess={"drop": 1.0})
    notebook.update(songs["Parts Only"], by="andy", why="parts,app_guess", app_guess={"parts": [{"b": 0.0, "name": "Verse"}]})
    notebook.set_answer(songs["Old Answer"], {"drop": 9.6}, by="app")  # a hand save from before the move-over
    notebook.update(songs["His Fill"], by="app", why="moved over", fills=fills + [{"t": [10.0, 11.0], "by": "andy"}])
    rows = [{"rel": E.path_to_rel(s), "st": "done", "reviewed": n == "Confirmed"} for n, s in songs.items()]
    monkeypatch.setattr(E, "tray", lambda: rows)

    dry = GB.run()
    assert dry["would_write"] == 2 and "app_guess" not in E.mark_of(songs["Plain"])  # a dry run writes nothing
    res = GB.run(write=True)
    assert res["written"] == 2
    assert res["skipped"] == {"confirmed": 1, "Andy moved a marker": 3, "already has a guess": 1}
    g = E.mark_of(songs["Plain"])["app_guess"]
    assert g["drop"] == 9.6 and g["section"] == 28.8 and g["fills"] == [46.95]
    assert E.mark_of(songs["Parts Only"])["app_guess"]["parts"] == [{"b": 0.0, "name": "Verse"}]  # opening a song kept its parts
    assert E.mark_of(songs["Parts Only"])["app_guess"]["drop"] == 9.6
    assert "app_guess" not in E.mark_of(songs["Confirmed"]) and "app_guess" not in E.mark_of(songs["Moved"])
    assert E.mark_of(songs["Has Guess"])["app_guess"] == {"drop": 1.0}
    assert GB.run(write=True)["written"] == 0  # a second run finds nothing left

    assert GB.undo(res["undo"]) == 2
    assert "app_guess" not in E.mark_of(songs["Plain"])
    assert E.mark_of(songs["Parts Only"])["app_guess"] == {"parts": [{"b": 0.0, "name": "Verse"}]}


def test_learn_draft_save_does_not_send_the_song_to_export(tmp_path, monkeypatch):
    """A Learn draft (Enter on a step, Esc, Skip, Leave open) marked the tray row reviewed, so the half-learned song left
    Learn for Export (audit Dec 15). A Confirm still does."""
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    rel = "Motown/Am - 100 - Artist - Song.flac"
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": ["The One unsure"], "steps": {}}])
    E.store_beats(s, [0.6 * i for i in range(40)], [2.4 * i for i in range(10)], "test")
    E.save_song(rel, {"parts": [{"b": 8, "name": "Verse", "by": "andy"}], "draft": True})
    x = next(y for y in E.tray() if y["rel"] == rel)
    assert not x.get("reviewed") and x["flags"] == ["The One unsure"]
    assert not E.mark_of(s).get("confirmed")
    E.save_song(rel, {"parts": [{"b": 8, "name": "Verse", "by": "andy"}]})
    assert next(y for y in E.tray() if y["rel"] == rel).get("reviewed") and E.mark_of(s).get("confirmed")


def test_flag_answers_are_kept_with_the_song(tmp_path, monkeypatch):
    """Andy's card 18:12 Dec 21: his answers on Check's orange flags (Enter = his count, 1 = Scan's) are kept with the
    song for retraining; a later save adds to them, and a new answer on the same flag replaces the old one."""
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    s = root / "Motown" / "Am - 100 - Artist - Song.flac"
    write(s, song_audio(1))
    rel = "Motown/Am - 100 - Artist - Song.flac"
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": [], "steps": {}}])
    E.store_beats(s, [0.6 * i for i in range(40)], [2.4 * i for i in range(10)], "test")
    E.save_song(rel, {"flag_answers": [{"t": 9.6, "why": "Scan hears a 1 here", "pick": "mine"}, {"t": 2.4, "why": "Drums come in", "pick": "bad"}], "draft": True})
    assert E.mark_of(s)["flag_answers"] == [{"t": 9.6, "why": "Scan hears a 1 here", "pick": "mine"}]
    E.save_song(rel, {"flag_answers": [{"t": 9.6, "why": "Scan hears a 1 here", "pick": "scan"}, {"t": 4.8, "why": "Tempo moves", "pick": "mine"}], "draft": True})
    assert [(a["t"], a["pick"]) for a in E.mark_of(s)["flag_answers"]] == [(4.8, "mine"), (9.6, "scan")]
