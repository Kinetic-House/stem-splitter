"""Andy 04:34 UTC Dec 24: Settings > General "Cloud GPU" reach every modal run the app starts."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_delete_song import _world  # noqa: E402


def test_cloud_settings_become_modal_env(tmp_path, monkeypatch):
    _, E, *_ = _world(tmp_path, monkeypatch)
    monkeypatch.setattr(E, "settings", lambda: {})
    assert E.cloud_env() == {}
    monkeypatch.setattr(E, "settings", lambda: {"cloudGpu": "A10G", "cloudMaxGpus": 10, "cloudKeepWarmS": "0", "cloudTimeoutMin": 30})
    assert E.cloud_env() == {"STEMAPP_CLOUD_GPU": "A10G", "STEMAPP_CLOUD_MAX_GPUS": "10", "STEMAPP_CLOUD_KEEP_WARM_S": "0",
                             "STEMAPP_CLOUD_TIMEOUT_MIN": "30"}
    monkeypatch.setattr(E, "settings", lambda: {"cloudGpu": "B200", "cloudMaxGpus": 99, "cloudKeepWarmS": "x", "cloudTimeoutMin": 2})
    assert E.cloud_env() == {}  # out of range: the defaults hold


def test_split_settings_become_modal_env(tmp_path, monkeypatch):
    _, E, *_ = _world(tmp_path, monkeypatch)
    monkeypatch.setattr(E, "settings", lambda: {"splitOverlap": 4, "splitTonal": ["bass", "piano", "vocals", "bass"]})
    assert E.cloud_env() == {"STEMAPP_SPLIT_OVERLAP": "4", "STEMAPP_SPLIT_TONAL": "bass,piano"}
    monkeypatch.setattr(E, "settings", lambda: {"splitOverlap": 0, "splitTonal": []})
    assert E.cloud_env() == {}
