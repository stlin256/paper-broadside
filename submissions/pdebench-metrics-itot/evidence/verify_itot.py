#!/usr/bin/env python3
"""Load the upstream metrics() function by AST and test empty and nonempty loaders.
Only Python's standard library is used. The upstream file is never copied here.
"""
from __future__ import annotations
import argparse, ast, hashlib, types, json
from pathlib import Path

EXPECTED_SHA256 = "f2ffecdc9d25cec2f2095368b7cff3c12cd665f8eba4e35721961bb5007f89dd"

class FakeTensor:
    shape = (1, 2, 2, 1)
    def to(self, _device): return self
    def reshape(self, _shape): return self
    def __getitem__(self, _key): return self
    def permute(self, *_dims): return self
    def unsqueeze(self, _dim): return self
    def __sub__(self, _other): return self
    def __pow__(self, _other): return self
    def __add__(self, _other): return self
    def __radd__(self, _other): return self
    def __truediv__(self, _other): return self
    def __mul__(self, _other): return self
    def __rmul__(self, _other): return self

class FakeScalar:
    def __init__(self, value=1.0): self.value = value
    @property
    def data(self): return self
    def cpu(self): return self
    def __add__(self, other): return FakeScalar(self.value + getattr(other, "value", other))
    def __radd__(self, other): return self.__add__(other)
    def __format__(self, spec): return format(self.value, spec)
    def __truediv__(self, other):
        if other == 0:
            raise ZeroDivisionError("upstream metrics() divides by itot=0 after one batch")
        return FakeScalar(self.value / other)

class NoGrad:
    def __enter__(self): return self
    def __exit__(self, *_): return False

class FakeTorch:
    def no_grad(self): return NoGrad()
    def cat(self, _items, _dim=None, dim=None): return FakeTensor()
    def zeros(self, _shape): return FakeTensor()
    def mean(self, _x, dim=None): return FakeTensor()
    def sqrt(self, _x): return FakeTensor()

def load_metrics(upstream):
    raw = open(upstream, "rb").read()
    got = hashlib.sha256(raw).hexdigest()
    if got != EXPECTED_SHA256:
        raise SystemExit(f"SHA256 mismatch: {got}")
    tree = ast.parse(raw.decode("utf-8"), filename=upstream)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "metrics")
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    ns = {"torch": FakeTorch(), "np": types.SimpleNamespace(array=lambda x: x),
          "logger": types.SimpleNamespace(info=lambda *_: None),
          "metric_func": lambda *args, **kwargs: (FakeScalar(),) * 6,
          "device": "cpu"}
    exec(compile(module, upstream, "exec"), ns)
    return ns["metrics"], got, node.lineno, node.end_lineno

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream", required=True)
    ap.add_argument("--results", type=Path)
    args = ap.parse_args()
    rows = []
    fn, digest, start, end = load_metrics(args.upstream)
    class Model:
        def __call__(self, *_args): return FakeTensor()
    batch = (FakeTensor(), FakeTensor(), FakeTensor())
    print(f"upstream_sha256={digest}")
    print(f"loaded_function=metrics lines={start}-{end}")
    for mode in ("FNO", "Unet"):
        for n in (0, 1, 2, 3):
            print(f"mode={mode} batches={n}")
            try:
                current_batch = batch if mode == "FNO" else batch[:2]
                out = fn([current_batch] * n, Model(), 1.0, 1.0, 1.0, False, 0, "control", 0, 1, 0, 1, 0, 1,
                         mode=mode, initial_step=1)
            except (ZeroDivisionError, UnboundLocalError) as exc:
                frame = exc.__traceback__
                while frame.tb_frame.f_code is not fn.__code__:
                    frame = frame.tb_next
                assert frame.tb_lineno == 460
                row = dict(mode=mode, batches=n, observed=type(exc).__name__, line=460)
                if n == 0:
                    assert isinstance(exc, UnboundLocalError) and "err_RMSE" in str(exc)
                    assert "err_RMSE" not in frame.tb_frame.f_locals
                    index = frame.tb_frame.f_locals.get("itot")
                    assert index == (0 if mode == "FNO" else None)
                    row.update(first_unbound="err_RMSE", itot=index, division_reached=False)
                else:
                    assert n == 1 and isinstance(exc, ZeroDivisionError)
                    assert frame.tb_frame.f_locals["itot"] == 0
                    row.update(itot=0, division_reached=True, scalar_stub=True,
                               float_tensor_inference="positive/0 -> inf, zero/0 -> nan (not run)")
                rows.append(row)
                print(json.dumps(row))
                continue
            assert n >= 2 and len(out) == 6 and all(x.value == n/(n-1) for x in out)
            rows.append(dict(mode=mode, batches=n, observed_first_metric=out[0].value,
                             equal_batch_mean=1.0, factor=n/(n-1)))
            print(json.dumps(rows[-1]))
    try:
        fn([], Model(), 1.0, 1.0, 1.0, False, 0, "control", 0, 1, 0, 1, 0, 1,
           mode="PINN", initial_step=1)
    except NotImplementedError:
        print("mode=PINN observed=NotImplementedError (intentional skip branch)")
        rows.append(dict(mode="PINN", batches=0, observed="NotImplementedError"))
    else:
        raise AssertionError("PINN should be unimplemented")
    if args.results:
        report = {"license": "CC BY 4.0", "source_sha256": digest,
                  "upstream_commit": "4ff3e3a4aa1561721b5571fa3a048a0a463e0568",
                  "controlled_metric_per_batch": 1.0, "runs": rows}
        args.results.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("result=EMPTY_UNBOUND; SINGLE_SCALAR_DIV_ZERO; MULTI_RELATIVE_TO_EQUAL_BATCH_MEAN")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
