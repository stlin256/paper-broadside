"""Run Wanda main.py offline on the local files described in RUN.md."""
import argparse
import csv
from hashlib import sha256
import math
import json
import os
from pathlib import Path
import runpy
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wanda_source import check, copy_code

METHODS = ("ablate_wanda_seq", "ablate_wanda_iter", "ablate_mag_seq", "ablate_mag_iter", "wanda")
FORMATS = ("unstructured", "4:8", "2:4", "70")


def filehash(p):
    h = sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(2 ** 20), b""):
            h.update(b)
    return h.hexdigest()


def verify_inputs(args):
    files = []
    for line in (HERE / "inputs.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        folder, path = name.split("/", 1)
        if folder not in ("wikitext", args.model.name):
            continue
        root = args.data if folder == "wikitext" else args.model
        check(".." not in Path(path).parts and not Path(path).is_absolute(), "relative path")
        check(filehash(root / path) == expected, name)
        if folder == args.model.name:
            files.append(path)
    check(files and {"config.json", "tokenizer_config.json"} <= set(files), "model")
    for path in args.model.iterdir():
        if path.suffix in (".bin", ".json", ".safetensors", ".model", ".py", ".txt", ".pt"):
            check(path.name in files, "unexpected model file")
    check(json.loads((args.model / "config.json").read_text())["model_type"] == "llama", "model type")


def table(folder, name, header):
    f = (folder / (name + ".csv")).open("x", newline="", buffering=1)
    wr = csv.writer(f, lineterminator="\n")
    wr.writerow(header.split())
    return wr.writerow


def observe(args, code):
    """Observers delegate arithmetic to the staged implementation."""
    import numpy as np
    import pyarrow.parquet as pq
    import torch
    import lib.ablate as a
    import lib.prune as p
    import lib.data as d
    import lib.eval as e
    check(Path(a.__file__).resolve() == code / "lib/ablate.py", "source path")
    check(torch.cuda.is_available(), "CUDA or ROCm is needed")
    out = args.out
    f = (out / "streams.sha256").open("x", buffering=1)
    matrices = table(out, "matrices", "id rows cols n zeros original_mask_count max_eq_error")
    losses = table(out, "blocks", "split block targets ce ce32")
    details = table(out, "score", "split tokens blocks ignored ppl params zeros")
    counts = {"layers": 0, "blocks": 0, "n": 0, "zeros": 0}
    loss_values = []
    split_id = 0
    test_inputs = None
    start = monotonic()
    stage = table(out, "layers", "layer call maximum nonfinite")
    hstats = table(out, "grams", "id inputs_bad entries_bad diag0")
    block_calls = {}
    from transformers.models.llama.modeling_llama import LlamaDecoderLayer

    def inspect_layer(module, inputs, value):
        if isinstance(module, LlamaDecoderLayer):
            idx = module.self_attn.layer_idx
            block_calls[idx] = block_calls.get(idx, 0) + 1
            call = block_calls[idx]
            if call <= 2 * args.n:
                # Returned activations only. Leave the incoming tensor and the graph alone.
                a = value[0].detach()
                peak = float(a.abs().amax())
                bad = 0 if math.isfinite(peak) else int((~a.isfinite()).sum().item())
                stage([idx, call, peak if not bad else "", bad])
                if bad:
                    print("nonfinite layer output", idx, call, bad, flush=True)

    listener = torch.nn.modules.module.register_module_forward_hook(inspect_layer)

    def stamp(tensor, key):
        host = tensor.detach().contiguous().cpu()
        value = host.float().numpy() if host.dtype == torch.bfloat16 else host.numpy()
        print(sha256(value.tobytes()).hexdigest(), "", key, file=f)
        return value

    def local(name, sub, split, **kw):
        check((name, sub) == ("wikitext", "wikitext-2-raw-v1"), "dataset")
        check(split in ("train", "test", "validation"), "split")
        file = args.data / sub / (split + "-00000-of-00001.parquet")
        return {"text": pq.read_table(file, columns=["text"])["text"].to_pylist()}

    def calibrate(name, **kw):
        check(name == "c4", "calibration call")
        samples, val = d.get_loaders("wikitext2", **kw)
        if args.reverse:
            samples.reverse()
        check(len(samples) == args.n, "sample count")
        for i, (x, _) in enumerate(samples):
            check(tuple(x.shape) == (1, 2048), "sequence length")
            stamp(x, "cal-" + str(i))
        return samples, val

    def test_loader(name, **kw):
        nonlocal test_inputs
        check(name == "wikitext2", "test call")
        samples, val = d.get_loaders(name, **kw)
        if args.pilot:
            val.input_ids = val.input_ids[:, :3 * 2048]
        test_inputs = val.input_ids
        stamp(test_inputs, "test")
        return samples, val

    def add(self, inp, result):
        check(inp.ndim == 3 and tuple(inp.shape[:2]) == (1, 2048), "batch dimensions")
        return accumulate(self, inp, result)

    def matrix(self, arg, sparsity, *pos, **kw):
        idx = counts["layers"]
        check(self.nsamples == args.n, "number of singleton calls")
        check(kw.get("blocksize") == 128 and kw.get("percdamp") == .01, "Hessian configuration")
        prefix = str(idx) + "-"
        gram = stamp(self.H, prefix + "H")
        missing = int((~np.isfinite(gram)).sum())
        hstats([idx, int((~self.scaler_row.isfinite()).sum().item()), missing,
                float(gram[0, 0]) if np.isfinite(gram[0, 0]) else ""])
        del gram
        stamp(self.scaler_row, prefix + "scale")
        stamp(self.layer.weight, prefix + "before")
        diag = 0.5 * self.H.diagonal()
        err = ((self.scaler_row - diag).abs() / diag.clamp_min(1e-12)).max().item()
        mask = kw.get("mask")
        selected = -1
        if mask is not None:
            selected = mask.sum().item()
            np.packbits(stamp(mask, prefix + "mask")).tofile(out / (prefix + "mask.bits"))
        answer = prune(self, arg, sparsity, *pos, **kw)
        value = stamp(self.layer.weight, prefix + "after")
        check(np.isfinite(value).all(), "non-finite weights")
        zeros = value == 0
        packed = np.packbits(zeros)
        packed.tofile(out / (prefix + "zeros.bits"))
        print(sha256(packed.tobytes()).hexdigest(), "", prefix + "zeros", file=f)
        z = int(zeros.sum())
        matrices([idx, *value.shape, self.nsamples, z, selected, err])
        counts["layers"] += 1
        counts["n"] += value.size
        counts["zeros"] += z
        if counts["layers"] % 7 == 0:
            print("layer", counts["layers"] // 7, round(monotonic() - start, 2), flush=True)
        return answer

    def read_loss(self, x, target):
        ce = cross_entropy(self, x, target)
        idx = counts["blocks"]
        check(target.numel() == 2047 and test_inputs is not None, "one full block")
        expected = test_inputs[0, idx * 2048 + 1:(idx + 1) * 2048]
        check(torch.equal(target.cpu(), expected), "shifted labels")
        value = ce.item()
        check(math.isfinite(value), "cross entropy")
        ce32 = torch.nn.functional.cross_entropy(x.float(), target).item()
        check(math.isfinite(ce32), "float32 loss")
        losses([split_id, idx, target.numel(), value, ce32])
        loss_values.append(value)
        counts["blocks"] += 1
        return ce

    def report(result, model):
        n = test_inputs.numel()
        check(n // 2048 == counts["blocks"], "test length")
        check(math.isclose(result, math.exp(math.fsum(loss_values) / len(loss_values)),
                           rel_tol=3e-6), "PPL aggregation")
        if args.method != "wanda":
            check(counts["layers"] == 7 * len(model.model.layers), "linear matrices")
        details([split_id, n, counts["blocks"], n % 2048, result, counts["n"], counts["zeros"]])
        print("evaluated", split_id, counts["blocks"], round(monotonic() - start, 2), flush=True)

    def evaluate(arg, model, tokenizer, device):
        nonlocal split_id, test_inputs
        listener.remove()
        check(model.seqlen == 2048 and not model.training, "eval mode")
        if args.method == "wanda":
            for layer in model.model.layers:
                for child in p.find_layers(layer).values():
                    value = child.weight.data
                    counts["n"] += value.numel()
                    counts["zeros"] += int((value == 0).sum())
        result = evaluate_native(arg, model, tokenizer, device)
        report(result, model)
        if args.validation:
            counts["blocks"], split_id = 0, 1
            loss_values.clear()
            corpus = local("wikitext", "wikitext-2-raw-v1", "validation")
            val = tokenizer("\n\n".join(corpus["text"]), return_tensors="pt")
            if args.pilot:
                val.input_ids = val.input_ids[:, :3 * 2048]
            test_inputs = val.input_ids
            stamp(test_inputs, "validation")
            with torch.no_grad():
                val_ppl = e.eval_ppl_wikitext(model, val, 1, device)
            report(val_ppl, model)
        return result

    d.load_dataset = local
    p.get_loaders, e.get_loaders = calibrate, test_loader
    accumulate = a.AblateGPT.add_batch
    prune = a.AblateGPT.fasterprune
    cross_entropy = torch.nn.CrossEntropyLoss.forward
    evaluate_native = e.eval_ppl
    a.AblateGPT.add_batch = add
    a.AblateGPT.fasterprune = matrix
    torch.nn.CrossEntropyLoss.forward = read_loss
    e.eval_ppl = evaluate
    if args.pilot or args.precision:
        import transformers
        factory = transformers.AutoModelForCausalLM
        original = factory.from_pretrained

        def shortened(*pos, **kw):
            if args.precision:
                check(kw["torch_dtype"] == torch.float16, "requested precision")
                kw["torch_dtype"] = getattr(torch, args.precision)
            model = original(*pos, **kw)
            if args.pilot:
                model.config.max_position_embeddings = 2048
            return model

        factory.from_pretrained = staticmethod(shortened)


def main():
    opt = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "model", "data", "out"):
        opt.add_argument(name, type=Path)
    opt.add_argument("--method", choices=METHODS, required=True)
    opt.add_argument("--format", choices=FORMATS, required=True)
    opt.add_argument("--seed", type=int, default=0)
    opt.add_argument("--n", type=int, default=128)
    opt.add_argument("--equal", action="store_true")
    opt.add_argument("--reverse", action="store_true")
    opt.add_argument("--validation", action="store_true", help="also score validation separately")
    opt.add_argument("--precision", choices=("bfloat16", "float32"), help="only for both arms of a fallback")
    opt.add_argument("--pilot", action="store_true", help="timing check only, 3 evaluation blocks")
    args = opt.parse_args()
    for name in ("source", "model", "data", "out"):
        setattr(args, name, getattr(args, name).resolve())
    os.environ.update(HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", TOKENIZERS_PARALLELISM="false")
    verify_inputs(args)
    args.out.mkdir(exist_ok=False, parents=True)
    code = args.out / "code"
    print("code", copy_code(args.source, code, args.equal))
    sys.path.insert(0, str(code))
    os.chdir(args.out)
    observe(args, code)
    path = code / "main.py"
    sys.argv = [str(path), "--model", str(args.model), "--nsamples", str(args.n),
                "--seed", str(args.seed), "--sparsity_ratio", "0.7" if args.format == "70" else "0.5",
                "--sparsity_type", "unstructured" if args.format == "70" else args.format,
                "--prune_method", args.method, "--save", "log"]
    runpy.run_path(str(path), run_name="__main__")
    (args.out / "complete").write_text("upstream main returned\n")


if __name__ == "__main__":
    main()
