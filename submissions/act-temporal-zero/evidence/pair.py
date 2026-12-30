"""Two steps, two predictions, one changed coordinate. No model or simulator."""

from hashlib import sha256
from math import exp
from pathlib import Path
from sys import argv
from textwrap import dedent
from unittest.mock import patch

import numpy as np
import torch

raw = Path(argv[1]).read_bytes()  # Original imitate_episodes.py, 742c753
if sha256(raw).hexdigest() != "f2b057cd497f3fef20bdc4197879d1c02e1c751f83154cce0183fcc10f7e2540":
    raise ValueError("Use the pinned original file")
block = dedent("\n".join(raw.decode().splitlines()[250:259]))
w = exp(-0.01)
expected = (1 + 3 * w) / (1 + w)
print("x paper_2 kept_query_ids raw_2")
with patch.object(torch.Tensor, "cuda", lambda self: self):
    for x in [1, 0, 1e-6, -1e-6]:
        buf = torch.zeros((2, 4, 14), dtype=torch.float32)
        for t in (0, 1):
            chunk = torch.ones((1, 2, 14), dtype=torch.float32)
            if t == 1:
                chunk[0, 0, :2] = torch.tensor([x, 3])
            env = dict(
                np=np, torch=torch, t=t, num_queries=2, all_actions=chunk, all_time_actions=buf
            )
            exec(block, env)  # lines 251–259, .cuda() is a no-op on this CPU
        kept = torch.where(env["actions_populated"])[0].tolist()
        actual = env["raw_action"][0, 1].item()
        print(x, f"{expected:.12f}", kept, f"{actual:.12f}")
        if (
            kept != ([0] if x == 0 else [0, 1])
            or abs(actual - (1 if x == 0 else expected)) > 1e-10
        ):
            raise AssertionError("Observed behavior differs from the recorded result")
