"""SongFormer after its first layers (listen.py does those): a small transformer and its two answers, the name and whether a
part starts. The only piece that is taught (teach.py) and the piece that answers in the cloud (guess.py)."""
from __future__ import annotations

import torch

FPS, SET = 8.333, 5  # frames a second; SongFormer's own "8 names" training set


class Net(torch.nn.Module):
    def __init__(self, w: dict | None = None, dropout=0.1):
        """w: SongFormer's own weights to start from; None = load_state_dict() follows."""
        super().__init__()
        from x_transformers import Encoder
        self.cond = torch.nn.Parameter(w["dataset_class_prefix.weight"][SET].clone() if w else torch.zeros(1024))
        self.input_proj = torch.nn.Sequential(torch.nn.Linear(1024, 512), torch.nn.LayerNorm(512), torch.nn.GELU(), torch.nn.Dropout(dropout * 0.5), torch.nn.Linear(512, 512))
        self.transformer = Encoder(dim=512, depth=4, heads=8, layer_dropout=dropout, attn_dropout=0.0, ff_dropout=dropout, attn_flash=True, rotary_pos_emb=True)
        self.name, self.edge = torch.nn.Linear(512, 128), torch.nn.Linear(512, 1)
        if w is None:
            return
        sd = {k[len("transformer."):]: v for k, v in w.items() if k.startswith("transformer.")}
        sd |= {f"{a}.{x}": w[f"{b}.net.0.{x}"] for a, b in (("name", "function_head"), ("edge", "boundary_head")) for x in ("weight", "bias")}
        miss = self.load_state_dict({**sd, "cond": self.cond.data}, strict=False)
        if miss.missing_keys or miss.unexpected_keys:
            raise RuntimeError(f"not SongFormer's own weights: {miss}")

    def forward(self, x):
        h = self.transformer(self.input_proj(x[None] + self.cond))[0]
        return self.name(h), self.edge(h)[:, 0]


def hear(net, x) -> tuple:
    """(name logits [T, 128], edge logits [T]) window by window, as SongFormer reads a long song."""
    net.eval()
    n = round(420 * FPS)
    with torch.no_grad():
        got = [net(x[i:i + n].to(net.cond.device)) for i in range(0, len(x), n)]
    return torch.cat([g[0] for g in got]).float().cpu(), torch.cat([g[1] for g in got]).float().cpu()
