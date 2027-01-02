"""After a normal run, keep the same model and repeat both evaluations twice."""
from hashlib import sha256
from pathlib import Path
import csv
import math
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_wanda
from wanda_source import check


def parameter_digest(model):
    import torch
    h = sha256()
    for name, parameter in model.named_parameters():
        h.update((name + "\x00").encode("utf-8"))
        data = parameter.detach().contiguous().view(torch.uint8).cpu().numpy()
        h.update(memoryview(data))
    return h.hexdigest()


def repeat(args, model, tokenizer, device, original_ce):
    import torch
    import lib.data as data
    import lib.eval as ev
    check(not model.training and model.seqlen == 2048, "evaluation mode")
    out = args.out
    with (out / "streams.sha256").open() as src:
        expected = {tag: digest for digest, tag in (line.split() for line in src)}
    sequences = []
    for label in ("test", "validation"):
        corpus = data.load_dataset("wikitext", "wikitext-2-raw-v1", split=label)
        val = tokenizer("\n\n".join(corpus["text"]), return_tensors="pt")
        if args.pilot:
            val.input_ids = val.input_ids[:, :3*2048]
        sequences.append(val)
    weights = parameter_digest(model)
    records = [["read", "split", "block", "targets", "ce", "ce32"]]
    scores = [["read", "split", "blocks", "ppl", "bad", "bad32"]]
    hashes = []
    for turn in (1, 2):
        for split, seq in enumerate(sequences):
            name = ("test", "validation")[split]
            digest = sha256(seq.input_ids.contiguous().numpy().tobytes()).hexdigest()
            check(digest == expected[name], "repeat token stream")
            hashes.append(f"{digest}  {turn}/{name}")
            values = []

            def measured(obj, x, target):
                loss = original_ce(obj, x, target)
                idx = len(values)
                truth = seq.input_ids[0, idx*2048+1:(idx+1)*2048]
                check(target.numel() == 2047 and torch.equal(target.cpu(), truth), "labels")
                a = loss.item()
                b = torch.nn.functional.cross_entropy(x.float(), target).item()
                pair = [q if math.isfinite(q) else -1 for q in (a, b)]
                values.append(pair)
                records.append([turn, split, idx, 2047, *pair])
                return loss

            torch.nn.CrossEntropyLoss.forward = measured
            try:
                with torch.no_grad():
                    result = ev.eval_ppl_wikitext(model, seq, 1, device)
            finally:
                torch.nn.CrossEntropyLoss.forward = original_ce
            n = len(values)
            check(n == seq.input_ids.numel() // 2048, "complete split")
            bad, bad32 = (sum(pair[j] < 0 for pair in values) for j in (0, 1))
            if bad:
                check(not math.isfinite(result), "nonfinite public score")
            else:
                want = math.exp(math.fsum(pair[0] for pair in values) / n)
                check(math.isclose(result, want, rel_tol=3e-6), "score from blocks")
            scores.append([turn, split, n, -1 if bad else result, bad, bad32])
            print("additional evaluation", *scores[-1], flush=True)
        after = parameter_digest(model)
        check(after == weights, "parameters changed across reads")
        hashes.append(f"{after}  {turn}/model")
    for name, rows in (("again_blocks", records), ("again_scores", scores)):
        with (out / (name + ".csv")).open("x", newline="", encoding="ascii") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)
    (out / "again.sha256").write_text(f"{weights}  0/model\n" + "\n".join(hashes) + "\n",
                                      encoding="ascii")


def main():
    original = run_wanda.observe
    state = []

    def observe(args, code):
        import torch
        old_ce = torch.nn.CrossEntropyLoss.forward
        check(args.validation, "request both evaluation sets")
        original(args, code)
        import lib.eval as ev
        evaluate_both = ev.eval_ppl

        def remember(arg, model, tokenizer, device):
            answer = evaluate_both(arg, model, tokenizer, device)
            state.append((args, model, tokenizer, device, old_ce))
            return answer

        ev.eval_ppl = remember

    run_wanda.observe = observe
    run_wanda.main()
    check(len(state) == 1, "original evaluation completed")
    repeat(*state[0])


if __name__ == "__main__":
    main()
