"""Replay LIBERO demonstration chunks through openpi's unmodified FASTTokenizer.

The "model output" is the training label itself, so every difference comes from decoding.
usage: PYTHONPATH=<openpi>/src:<openpi>/packages/openpi-client/src \
       python measure.py libero.npz norm_stats.json outdir [episodes] [workers]
"""
import collections, contextlib, csv, io, json, multiprocessing as mp, sys
import numpy as np

H, D = 10, 7                                  # pi0_fast_libero: action_horizon, action_dim
LOST = set(range(1025, 1055)) | {1205}        # FAST ids whose text is only tabs or U+001C


def init():
    global tok, HEAD, TAIL
    import logging
    logging.disable(logging.CRITICAL)
    import openpi.models.tokenizer as T
    tok = T.FASTTokenizer(max_len=256)
    HEAD = tok._paligemma_tokenizer.encode("Action: ")
    TAIL = tok._paligemma_tokenizer.encode("|", add_eos=True)


def work(job):
    out, pg, fast = [], tok._paligemma_tokenizer, tok._fast_tokenizer
    for e, s, a, st in job:
        t, m, ar, _ = tok.tokenize("pick up the cup", st, a)
        assert not m.all(), "truncated"
        gen = t[(ar == 1) & m]                # exactly what an error-free policy would emit
        assert gen[:len(HEAD)].tolist() == HEAD and gen[-len(TAIL):].tolist() == TAIL
        ids = tok._act_tokens_to_paligemma_tokens(gen[len(HEAD):-len(TAIL)]).tolist()
        direct = fast.decode([ids], time_horizon=H, action_dim=D)[0]
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            official = tok.extract_actions(gen, H, D)
        text = pg.decode(gen.tolist()).split("Action: ")[1].split("|")[0]
        nostrip = tok._act_tokens_to_paligemma_tokens(np.array(pg.encode(text), dtype=int)).tolist()
        kept = tok._act_tokens_to_paligemma_tokens(np.array(pg.encode(text.strip()), dtype=int)).tolist()
        n = lambda x: len(fast.bpe_tokenizer.decode(x))
        out.append((e, s, ids, kept, nostrip, bool(np.allclose(official, direct, atol=1e-6)),
                    bool((official == 0).all()), bool((direct == 0).all()), "Error decoding" in log.getvalue(),
                    float(np.abs(direct - a).max()), n(ids), None if kept == ids else n([k for k in kept if 0 <= k < 2048])))
    return out


def main():
    z, outdir = np.load(sys.argv[1]), sys.argv[3]
    keep = int(sys.argv[4]) if len(sys.argv) > 4 else 10**9
    import openpi.transforms as tr
    from openpi.shared.normalize import NormStats
    ns = json.load(open(sys.argv[2]))["norm_stats"]
    ns = {k: NormStats(**{a: np.asarray(b) for a, b in v.items()}) for k, v in ns.items()}
    mask = tr.make_bool_mask(6, -1)
    norm, delta = tr.Normalize(ns, use_quantiles=True), tr.DeltaActions(mask)
    un, ab = tr.Unnormalize({"actions": ns["actions"]}, use_quantiles=True), tr.AbsoluteActions(mask)
    chunks, state0 = [], {}
    for e in np.unique(z["ep"])[:keep]:
        S, A = z["state"][z["ep"] == e], z["actions"][z["ep"] == e]
        for s in range(len(S)):
            idx = np.minimum(np.arange(s, s + H), len(S) - 1)      # LeRobot repeats the last frame
            d = norm(delta({"state": S[s].copy(), "actions": A[idx].copy()}))
            chunks.append((int(e), s, d["actions"].astype(np.float32), d["state"]))
            state0[int(e), s] = S[s]
    jobs = [chunks[i:i + 500] for i in range(0, len(chunks), 500)]
    with mp.get_context("spawn").Pool(int(sys.argv[5]) if len(sys.argv) > 5 else 8, init) as p:
        R = [r for part in p.imap(work, jobs) for r in part]
    bad = [r for r in R if not r[5]]
    where = lambda i: "first" if i[0] in LOST else "last" if i[-1] in LOST else "interior"
    zero = un({"actions": np.zeros((H, D))})["actions"]
    arm = [np.abs(ab({"state": state0[r[0], r[1]].copy(), "actions": zero.copy()})["actions"][0, :6]).max() for r in bad]
    res = dict(episodes=len({r[0] for r in R}), chunks=len(R), affected=len(bad),
               affected_all_replaced_by_zeros=sum(r[6] and not r[7] for r in bad),
               error_line_printed=sum(r[8] for r in R), affected_episodes=len({r[0] for r in bad}),
               position=dict(collections.Counter(where(r[2]) for r in bad)),
               direct_decode_all_zero=sum(r[7] for r in R), direct_max_error_normalized=round(max(r[9] for r in R), 4),
               ids_changed_even_without_strip=sum(r[4] != r[2] for r in R),
               contains_whitespace_token=sum(any(t in LOST for t in r[2]) for r in R),
               chunks_starting_every_5_steps=sum(r[1] % 5 == 0 for r in R),
               affected_starting_every_5_steps=sum(r[1] % 5 == 0 for r in bad),
               fallback_largest_arm_command_first_step=dict(median=round(float(np.median(arm)), 3), min=round(float(min(arm)), 3), max=round(float(max(arm)), 3)))
    with open(outdir + "/affected.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("episode,start,position,numbers_before,numbers_after,tokens_before,tokens_after".split(","))
        for r in bad:
            w.writerow([r[0], r[1], where(r[2]), r[10], r[11], " ".join(map(str, r[2])), " ".join(map(str, r[3]))])
    json.dump(res, open(outdir + "/results.json", "w"), indent=2)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
