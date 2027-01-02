#!/usr/bin/env python3
"""
Count how often `push_into_drawer` appears in CALVIN's official 1,000-chain
LH-MTLC evaluation benchmark (`multistep_sequences.get_sequences(1000)`).

Usage:
  python3 count_lh_mtlc_chains.py --calvin-repo /path/to/calvin
"""

from __future__ import annotations

import argparse
from collections import Counter
import contextlib
import importlib.util
import multiprocessing
import pathlib
import sys
import types
import numpy as np


def load_multistep_sequences(calvin_repo: pathlib.Path):
    ms_path = (
        calvin_repo
        / "calvin_models"
        / "calvin_agent"
        / "evaluation"
        / "multistep_sequences.py"
    )
    if not ms_path.exists():
        raise FileNotFoundError(f"Not found: {ms_path}")

    # Provide lightweight temp_seed stub so importing multistep_sequences does not require
    # installing torch/hydra/cv2/pyhash from calvin_agent.evaluation.utils.
    @contextlib.contextmanager
    def temp_seed(seed):
        state = np.random.get_state()
        np.random.seed(seed)
        try:
            yield
        finally:
            np.random.set_state(state)

    m_ca = types.ModuleType("calvin_agent")
    m_ev = types.ModuleType("calvin_agent.evaluation")
    m_ut = types.ModuleType("calvin_agent.evaluation.utils")
    m_ut.temp_seed = temp_seed
    sys.modules.setdefault("calvin_agent", m_ca)
    sys.modules.setdefault("calvin_agent.evaluation", m_ev)
    sys.modules.setdefault("calvin_agent.evaluation.utils", m_ut)

    spec = importlib.util.spec_from_file_location("calvin_agent.evaluation.multistep_sequences", ms_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["calvin_agent.evaluation.multistep_sequences"] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--calvin-repo", type=pathlib.Path, required=True, help="Path to mees/calvin checkout")
    parser.add_argument("--num-workers", type=int, default=multiprocessing.cpu_count())
    args = parser.parse_args()

    ms = load_multistep_sequences(args.calvin_repo)
    sequences = ms.get_sequences(1000, num_workers=args.num_workers)

    pos_counter = Counter()
    immediate_next = Counter()
    later_lift_drawer = 0
    has_followup = 0

    for _init_state, seq in sequences:
        if "push_into_drawer" not in seq:
            continue
        idx = seq.index("push_into_drawer")
        pos_counter[idx + 1] += 1
        if idx < len(seq) - 1:
            has_followup += 1
            immediate_next[seq[idx + 1]] += 1
            if any(t.startswith("lift_") and t.endswith("_drawer") for t in seq[idx + 1 :]):
                later_lift_drawer += 1

    print(f"numpy={np.__version__}, total_chains={len(sequences)}")
    print(f"chains_with_push_into_drawer={sum(pos_counter.values())}/{len(sequences)}")
    print(f"by_1indexed_position={sorted(pos_counter.items())}")
    print(f"chains_with_followup_subtask={has_followup}/{sum(pos_counter.values())}")
    print(f"chains_with_later_lift_from_drawer={later_lift_drawer}")
    print(f"immediate_next_top10={immediate_next.most_common(10)}")


if __name__ == "__main__":
    main()
