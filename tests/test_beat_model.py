"""Andy 23:41 Dec 20: the app tracks beats with md_beat_this, falling back to the old Beat This if it isn't there."""
import sys, types, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import format_proof as fp


def _fake(monkeypatch, name, calls):
    class F2B:
        def __init__(self, **kw):
            calls.append((name, kw))
    mod = types.ModuleType(f"{name}.inference")
    mod.File2Beats = F2B
    monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, f"{name}.inference", mod)


def test_uses_md_beat_this(monkeypatch):
    calls = []
    _fake(monkeypatch, "md_beat_this", calls)
    _fake(monkeypatch, "beat_this", calls)
    monkeypatch.setattr(fp, "_BT", None)
    monkeypatch.delenv("STEMAPP_BEATS", raising=False)
    monkeypatch.delenv("STEMAPP_MD_MODELS", raising=False)
    fp._beat_this()
    assert calls[0][0] == "md_beat_this" and calls[0][1]["checkpoint_path"] == "run1" and calls[0][1]["num_models"] == 1
    assert fp.BEAT_MODEL == "md_beat_this run1"


def test_falls_back_to_beat_this(monkeypatch):
    calls = []
    _fake(monkeypatch, "beat_this", calls)
    monkeypatch.setitem(sys.modules, "md_beat_this", None)  # not installed -> ImportError
    monkeypatch.setitem(sys.modules, "md_beat_this.inference", None)
    monkeypatch.setattr(fp, "_BT", None)
    monkeypatch.delenv("STEMAPP_BEATS", raising=False)
    fp._beat_this()
    assert calls == [("beat_this", {"checkpoint_path": "final0", "device": calls[0][1]["device"], "dbn": False})]
    assert fp.BEAT_MODEL == "beat_this final0"
