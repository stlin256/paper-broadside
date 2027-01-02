#!/usr/bin/env python3
"""Stdlib-only witness for the SparseGPT mask threshold.

The script never embeds upstream source. It hashes the caller-provided fixed
commit file, extracts SparseGPT with AST, and executes fasterprune with a tiny
stdlib tensor shim sufficient for deterministic toy inputs.
"""
from __future__ import annotations
import argparse, ast, copy, hashlib, io, json, math, time
from contextlib import redirect_stdout

EXPECTED_SHA256 = "cca2ec0a006f963bc7750ebec8e2320aa2728fb242924cc3f2d5d23fb98530a7"


def _prod(shape):
    out = 1
    for n in shape:
        out *= n
    return out


def _flat(x):
    if isinstance(x, list):
        out = []
        for y in x:
            out.extend(_flat(y))
        return out
    return [x]


def _reshape(flat, shape):
    it = iter(flat)
    def rec(d):
        if d == len(shape):
            return next(it)
        return [rec(d + 1) for _ in range(shape[d])]
    return rec(0)


class T:
    """Small nested-list tensor with only operations used by the loaded method."""
    def __init__(self, data, shape=None, dtype="float"):
        if isinstance(data, T):
            self._data = copy.deepcopy(data._data)
            self.shape = data.shape
            self.dtype = data.dtype
            return
        if shape is not None:
            vals = list(data)
            self._data = _reshape(vals, tuple(shape))
            self.shape = tuple(shape)
        else:
            if isinstance(data, list):
                self._data = copy.deepcopy(data)
                def shp(v):
                    return () if not isinstance(v, list) else (len(v),) + (shp(v[0]) if v else ())
                self.shape = shp(self._data)
            else:
                self._data = data
                self.shape = ()
        self.dtype = dtype

    @property
    def data(self):
        return self
    @data.setter
    def data(self, value):
        if isinstance(value, T):
            self._data = copy.deepcopy(value._data)
            self.shape = value.shape
            self.dtype = value.dtype
        else:
            self._data = copy.deepcopy(value)

    @property
    def device(self):
        return "cpu"
    def numel(self):
        return _prod(self.shape) if self.shape else 1
    def __len__(self):
        return self.shape[0]
    def clone(self): return T(self)
    def float(self): return self
    def to(self, *args, **kwargs): return self
    def item(self):
        v = self._data
        while isinstance(v, list): v = v[0]
        return v
    def flatten(self): return T(_flat(self._data))
    def reshape(self, shape):
        shape = tuple(shape) if isinstance(shape, (tuple, list)) else (shape,)
        known = 1
        neg = None
        for i, n in enumerate(shape):
            if n == -1: neg = i
            else: known *= n
        if neg is not None:
            shape = list(shape); shape[neg] = self.numel() // known; shape = tuple(shape)
        return T(_flat(self._data), shape, self.dtype)
    def unsqueeze(self, dim):
        if dim < 0: dim += len(self.shape) + 1
        if dim == 0: return T([copy.deepcopy(self._data)])
        if dim == len(self.shape):
            return T([[x] for x in self._data])
        raise NotImplementedError(("unsqueeze", self.shape, dim))
    def t(self):
        if self.shape != (self.shape[0], self.shape[1]): raise NotImplementedError
        return T([[self._data[j][i] for j in range(self.shape[0])] for i in range(self.shape[1])], dtype=self.dtype)
    def matmul(self, other):
        a, b = self, other
        if len(a.shape) == 2 and len(b.shape) == 2:
            m, k = a.shape; kb, n = b.shape
            if k != kb: raise ValueError((a.shape, b.shape))
            return T([[sum(a._data[i][p] * b._data[p][j] for p in range(k)) for j in range(n)] for i in range(m)])
        raise NotImplementedError(("matmul", a.shape, b.shape))
    def sum(self, dim=None):
        if dim is None: return T(sum(_flat(self._data)))
        if len(self.shape) == 2 and dim == 1: return T([sum(row) for row in self._data])
        if len(self.shape) == 2 and dim == 0: return T([sum(self._data[i][j] for i in range(self.shape[0])) for j in range(self.shape[1])])
        raise NotImplementedError(("sum", self.shape, dim))
    def _broadcast(self, other):
        if isinstance(other, T): return other
        return T(other)
    def _bin(self, other, op):
        b = self._broadcast(other)
        if self.shape == () and b.shape == (): return T(op(self.item(), b.item()))
        if b.shape == ():
            return T(_map(self._data, lambda x: op(x, b.item())))
        if self.shape == b.shape:
            return T(_map2(self._data, b._data, op))
        if len(self.shape) == 2 and b.shape == (self.shape[1],):
            return T([[op(self._data[i][j], b._data[j]) for j in range(self.shape[1])] for i in range(self.shape[0])])
        if len(self.shape) == 2 and b.shape == (1, self.shape[1]):
            return T([[op(self._data[i][j], b._data[0][j]) for j in range(self.shape[1])] for i in range(self.shape[0])])
        if len(self.shape) == 2 and b.shape == (self.shape[0], 1):
            return T([[op(self._data[i][j], b._data[i][0]) for j in range(self.shape[1])] for i in range(self.shape[0])])
        if len(self.shape) == 1 and b.shape == (1,): return T([op(x,b._data[0]) for x in self._data])
        raise NotImplementedError(("broadcast", self.shape, b.shape))
    def _compare(self, other, op):
        out = self._bin(other, op)
        out.dtype = "bool"
        return out
    def __add__(self, o): return self._bin(o, lambda a,b:a+b)
    def __radd__(self, o): return self.__add__(o)
    def __sub__(self, o): return self._bin(o, lambda a,b:a-b)
    def __rsub__(self, o): return self._broadcast(o)._bin(self, lambda a,b:a-b)
    def __mul__(self, o): return self._bin(o, lambda a,b:a*b)
    def __rmul__(self, o): return self.__mul__(o)
    def __truediv__(self, o): return self._bin(o, lambda a,b:a/b)
    def __rtruediv__(self, o): return self._broadcast(o)._bin(self, lambda a,b:a/b)
    def __pow__(self, o): return self._bin(o, lambda a,b:a**b)
    def __neg__(self): return self * -1
    def __iadd__(self, o): self._data = (self + o)._data; return self
    def __isub__(self, o): self._data = (self - o)._data; return self
    def __imul__(self, o): self._data = (self * o)._data; return self
    def __eq__(self, o): return self._compare(o, lambda a,b:a==b)
    def __le__(self, o): return self._compare(o, lambda a,b:a<=b)
    def __gt__(self, o): return self._compare(o, lambda a,b:a>b)
    def __getitem__(self, key):
        if not isinstance(key, tuple):
            if isinstance(key, T):
                vals = key._indices()
                if key.dtype == "bool": return T([self._data[i] for i,v in enumerate(vals) if v], dtype=self.dtype)
                return T([self._data[i] for i in vals], dtype=self.dtype)
            if isinstance(key, slice): return T(self._data[key], dtype=self.dtype)
            return T(self._data[key])
        if len(key) != 2: raise NotImplementedError(key)
        r, c = key
        rows = self._selector(r, self.shape[0])
        cols = self._selector(c, self.shape[1])
        vals = [[self._data[i][j] for j in cols] for i in rows]
        if isinstance(r, int) and isinstance(c, int): return T(vals[0][0], dtype=self.dtype)
        if isinstance(r, int): return T(vals[0], dtype=self.dtype)
        if isinstance(c, int): return T([row[0] for row in vals], dtype=self.dtype)
        if isinstance(r, T) and isinstance(c, T) and r.dtype != "bool" and c.dtype != "bool": return T([self._data[i][j] for i,j in zip(rows, cols)], dtype=self.dtype)
        return T(vals, dtype=self.dtype)
    def _indices(self): return [bool(x) for x in self._data] if self.dtype == "bool" else [int(x) for x in self._data]
    def _selector(self, s, n):
        if isinstance(s, int): return [s]
        if isinstance(s, slice): return list(range(n))[s]
        if isinstance(s, T):
            ix = s._indices()
            return [i for i,v in enumerate(ix) if v] if s.dtype == "bool" else ix
        raise NotImplementedError((s,n))
    def __setitem__(self, key, value):
        val = value.item() if isinstance(value, T) and value.shape == () else value
        if not isinstance(key, tuple):
            if isinstance(key, T):
                for i,v in enumerate(key._indices()):
                    if v: self._data[i] = val
                return
            if isinstance(key, int): self._data[key] = val; return
            raise NotImplementedError(key)
        r,c = key
        rows = self._selector(r,self.shape[0]); cols = self._selector(c,self.shape[1])
        if isinstance(r,T) and isinstance(c,T) and r.dtype != "bool" and c.dtype != "bool":
            for k,(i,j) in enumerate(zip(rows,cols)):
                self._data[i][j] = val._data[k] if isinstance(val,T) and len(val.shape)==1 else val
            return
        src = val._data if isinstance(val,T) else val
        if isinstance(src,list):
            for ii,i in enumerate(rows):
                for jj,j in enumerate(cols): self._data[i][j] = src[ii][jj] if isinstance(src[ii],list) else src[jj]
        else:
            for i in rows:
                for j in cols: self._data[i][j] = src
    def scatter_(self, dim, index, value):
        if dim != 1: raise NotImplementedError
        for i,row in enumerate(index._data):
            for j in row: self._data[i][int(j)] = value
        return self
    def __repr__(self): return f"T(shape={self.shape}, data={self._data!r})"


def _map(x, f):
    return [ _map(y,f) if isinstance(y,list) else f(y) for y in x ] if isinstance(x,list) else f(x)
def _map2(a,b,f):
    return [ _map2(x,y,f) for x,y in zip(a,b) ] if isinstance(a,list) else f(a,b)


def zeros(shape, device=None):
    shape = (shape,) if isinstance(shape,int) else tuple(shape)
    return T([0.0] * _prod(shape), shape)
def zeros_like(x): return zeros(x.shape)
def diag(x):
    if len(x.shape) == 1:
        out = [[0.0 for _ in x._data] for _ in x._data]
        for i,v in enumerate(x._data): out[i][i] = v
        return T(out)
    return T([x._data[i][i] for i in range(min(x.shape))])
def mean(x): return T(sum(_flat(x._data)) / x.numel())
def arange(n, device=None): return T(list(range(n)), dtype="int")
def sort(x): return T(sorted(_flat(x._data))), None
def sum_(x, dim=None): return x.sum(dim)
def topk(x, k, dim=1, largest=False):
    if dim != 1 or len(x.shape) != 2: raise NotImplementedError
    out=[]; idx=[]
    for row in x._data:
        pairs=sorted(enumerate(row), key=lambda z:z[1], reverse=largest)[:k]
        idx.append([j for j,v in pairs]); out.append([v for j,v in pairs])
    return T(out), T(idx, dtype="int")
def cholesky(x, upper=False):
    # Inputs used here are diagonal positive matrices. Their Cholesky is diagonal.
    out = zeros(x.shape)
    for i in range(x.shape[0]): out._data[i][i] = math.sqrt(x._data[i][i])
    return out

def cholesky_inverse(x):
    out = zeros(x.shape)
    for i in range(x.shape[0]): out._data[i][i] = 1.0 / (x._data[i][i] ** 2)
    return out


class _Torch:
    zeros=staticmethod(zeros); zeros_like=staticmethod(zeros_like); diag=staticmethod(diag)
    mean=staticmethod(mean); arange=staticmethod(arange); sort=staticmethod(sort)
    sum=staticmethod(sum_); topk=staticmethod(topk); cholesky_inverse=staticmethod(cholesky_inverse)
    class linalg:
        cholesky=staticmethod(cholesky)
    class cuda:
        @staticmethod
        def synchronize(): pass
    class _B: pass
    backends = _B()

class _NN:
    class Conv2d: pass
    class Linear: pass
class _Transformers:
    class Conv1D: pass


def load_upstream(path):
    raw = open(path, "rb").read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"SHA256 mismatch: {digest}")
    tree = ast.parse(raw.decode("utf-8"), filename=path)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SparseGPT")
    mod = ast.Module(body=[cls], type_ignores=[])
    ns = {"torch": _Torch, "nn": _NN, "transformers": _Transformers,
          "quantize": lambda x, scale, zero, maxq: x, "time": time, "DEBUG": False}
    exec(compile(mod, path, "exec"), ns)
    return ns["SparseGPT"], digest


class Layer:
    def __init__(self, vals):
        self.weight = T([vals])


def run_case(SparseGPT, weights, sparsity, prunen=0, prunem=0, with_quantizer=False):
    obj = SparseGPT.__new__(SparseGPT)
    initial = [float(value) for value in weights]
    obj.layer = Layer(initial)
    obj.dev = "cpu"; obj.rows = 1; obj.columns = 4
    obj.H = T([[1.0,0.0,0.0,0.0],[0.0,1.0,0.0,0.0],[0.0,0.0,1.0,0.0],[0.0,0.0,0.0,1.0]])
    if with_quantizer:
        class Q:
            scale = zero = maxq = None
            def ready(self): return True
        obj.quantizer = Q()
    # The working tensor must be a deep copy. Mutating it must not alter the
    # source weights that are read before threshold/loss calculation.
    source_before = copy.deepcopy(obj.layer.weight._data[0])
    working_copy = obj.layer.weight.data.clone()
    working_copy[0, 0] = -999.0
    assert obj.layer.weight._data[0] == source_before, "source weight changed before scoring"
    captured = io.StringIO()
    with redirect_stdout(captured):
        obj.fasterprune(sparsity, prunen=prunen, prunem=prunem, blocksize=4, percdamp=0.0)
    output = list(obj.layer.weight._data[0])
    loss = None
    for line in captured.getvalue().splitlines():
        if line.startswith("error "):
            loss = float(line.split()[1])
    if loss is None:
        raise AssertionError("upstream loss output was not captured")
    return {
        "input": initial,
        "output": output,
        "observed_mask": [value == 0 for value in output],
        "loss": loss,
        "stdout": captured.getvalue().splitlines(),
    }


def expected_mask(weights, sparsity):
    scores = [value * value for value in weights]
    index = int(len(scores) * sparsity)
    if index >= len(scores):
        raise IndexError("expected threshold index out of range")
    threshold = sorted(scores)[index]
    return [score <= threshold for score in scores]


def checked_case(SparseGPT, weights, sparsity, **kwargs):
    result = run_case(SparseGPT, weights, sparsity, **kwargs)
    expected = expected_mask(weights, sparsity) if not kwargs.get("prunen") else None
    if expected is not None:
        assert result["observed_mask"] == expected, (result, expected)
        expected_loss = sum(value * value for value, selected in zip(weights, expected) if selected) / 2.0
        assert math.isclose(result["loss"], expected_loss, rel_tol=0.0, abs_tol=1e-12), (result, expected_loss)
        result["expected_loss"] = expected_loss
    return result


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--upstream", required=True)
    args=ap.parse_args(); SparseGPT,digest=load_upstream(args.upstream)
    print(f"upstream_sha256={digest}")
    outputs=[]
    base_weights = [1.0, 2.0, 3.0, 4.0]
    for p in (0.0, 0.5, 0.75):
        result=checked_case(SparseGPT, base_weights, p)
        outputs.append((f"unstructured_{p}", result))
        print(f"unstructured sparsity={p}: output={result['output']} mask={result['observed_mask']} zero_count={sum(result['observed_mask'])}/4 loss={result['loss']}")
    result=checked_case(SparseGPT, base_weights, 0.5, prunen=2, prunem=4)
    print(f"n:m prunen=2 prunem=4: output={result['output']} mask={result['observed_mask']} zero_count={sum(result['observed_mask'])}/4 loss={result['loss']}")
    result=checked_case(SparseGPT, base_weights, 0.5, with_quantizer=True)
    print(f"unstructured sparsity=0.5 with no-op quantizer: output={result['output']} mask={result['observed_mask']} zero_count={sum(result['observed_mask'])}/4 loss={result['loss']}")
    reordered_weights = [4.0, 1.0, 2.0, 3.0]
    reordered = checked_case(SparseGPT, reordered_weights, 0.5)
    print(f"unstructured weights={reordered_weights} sparsity=0.5: output={reordered['output']} mask={reordered['observed_mask']} zero_count={sum(reordered['observed_mask'])}/4 loss={reordered['loss']}")
    print("mask is not None branch: unreachable in fixed method (mask is assigned None and never reassigned)")
    try:
        run_case(SparseGPT, base_weights, 1.0)
    except Exception as e:
        print(f"unstructured sparsity=1.0: {type(e).__name__}: {e}")
    # Independent expected counts for distinct scores, using the paper's p% mask rule.
    print("expected_exact_zero_counts_for_distinct_scores: sparsity=0.0 -> 0/4; 0.5 -> 2/4; 0.75 -> 3/4; 1.0 -> 4/4")

if __name__ == "__main__": main()
