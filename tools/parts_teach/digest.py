"""One short mark a tensor of model.safetensors, to see that a copy is whole: digest.py DIR/model.safetensors [other.json]."""
import hashlib
import json
import sys

from safetensors import safe_open

with safe_open(sys.argv[1], "pt") as f:
    got = {k.replace("parametrizations.weight.original0", "weight_g").replace("parametrizations.weight.original1", "weight_v"):
           hashlib.sha256(f.get_tensor(k).contiguous().numpy().tobytes()).hexdigest()[:12] for k in f.keys()}
if len(sys.argv) > 2:
    want = json.load(open(sys.argv[2]))
    bad = [k for k in want if got.get(k) != want[k]]
    print(len(want) - len(bad), "of", len(want), "the same;", "different:", bad[:20], "extra:", [k for k in got if k not in want][:5])
else:
    print(json.dumps(got, indent=0, sort_keys=True))
