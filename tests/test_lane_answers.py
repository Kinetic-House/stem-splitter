"""One store for a stem's draft and set answers (lanes.Answers, Dec 17 architecture review idea 5). No audio."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import lanes  # noqa: E402


def apply(m, upd):
    m = dict(m)
    for k, v in upd.items():
        if v is None:
            m.pop(k, None)
        else:
            m[k] = v
    return m


def test_draft_fix_then_set():
    m = {"drum_fix": {"0": "Funk"}}
    a = lanes.Answers(m, "drm")
    m = apply(m, a.put("fix", {"16": "Disco", "0": None}, draft=True))
    a = lanes.Answers(m, "drm")
    assert a.get("fix") == {"16": "Disco"}                # the draft "" sends bar 1 back to Scan's guess
    assert a.get("fix", drafts=False) == {"0": "Funk"}    # only set answers are scored
    m = apply(m, a.commit())
    assert m["drum_fix"] == {"16": "Disco"} and "lane_draft" not in m


def test_ok_sections_and_cuts_round_trip():
    m = {}
    for kind, val in (("ok", ["0"]), ("ok", ["32"]), ("cuts", [{"b": 0.0, "n": "Male", "by": "andy"}])):
        m = apply(m, lanes.Answers(m, "vox").put(kind, val, draft=True))
    a = lanes.Answers(m, "vox")
    assert a.get("ok") == {"0", "32"} and a.get("ok", drafts=False) == set()
    m = apply(m, a.commit())
    assert m["lane_ok"] == {"vox": ["0", "32"]} and m["lane_cuts"]["vox"][0]["n"] == "Male"
    m = apply(m, lanes.Answers(m, "vox").put("cuts", None, draft=False))  # back to Scan's blocks
    assert "lane_cuts" not in m


def test_other_stems_drafts_are_kept():
    m = {"lane_draft": {"ton": {"fix": {"0": "Am"}}, "drm": {"fix": {"0": "Funk"}}}}
    m = apply(m, lanes.Answers(m, "drm").commit())
    assert m["lane_draft"] == {"ton": {"fix": {"0": "Am"}}} and m["drum_fix"] == {"0": "Funk"}
