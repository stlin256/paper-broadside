import ast
import hashlib
import json
import urllib.request
from types import SimpleNamespace

SOURCE_URLS = {
    "bad": "https://raw.githubusercontent.com/thuml/Time-Series-Library/77f11ea4bd3b32b42ff16e4f59f311fb78a08a6e/models/PatchTST.py",
    "fixed": "https://raw.githubusercontent.com/thuml/Time-Series-Library/4b919c9d0ec376d999a36a9e5c21205044cacb7c/models/PatchTST.py",
}

class Module:
    def __init__(self, *args, **kwargs):
        pass

class LayerNorm(Module):
    def __init__(self, *args, **kwargs):
        self.kind = "LayerNorm"
        self.args = args

class BatchNorm1d(Module):
    def __init__(self, *args, **kwargs):
        self.kind = "BatchNorm1d"
        self.args = args

class Sequential(Module):
    def __init__(self, *items):
        self.kind = "Sequential"
        self.items = items

class Dummy(Module):
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs

class NN:
    Module = Module
    LayerNorm = LayerNorm
    BatchNorm1d = BatchNorm1d
    Sequential = Sequential
    Flatten = Dummy
    Linear = Dummy
    Dropout = Dummy

class Torch:
    nn = NN()

torch = Torch()
nn = torch.nn

class Encoder(Module):
    def __init__(self, layers, norm_layer=None):
        self.layers = layers
        self.norm_layer = norm_layer

class EncoderLayer(Dummy):
    pass
class AttentionLayer(Dummy):
    pass
class FullAttention(Dummy):
    pass
class PatchEmbedding(Dummy):
    pass


def checked_source(url, expected):
    with urllib.request.urlopen(url, timeout=30) as response:
        raw = response.read()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("unexpected source digest")
    return raw.decode()


def check_encoder(version):
    url = SOURCE_URLS[version].replace("models/PatchTST.py", "layers/Transformer_EncDec.py")
    source = checked_source(url, "7b26f4459735c341f161011f6bc24b9deb8ecc3bcf61e4f15431998272a44fb4")
    classes = {c.name: c for c in ast.parse(source).body if isinstance(c, ast.ClassDef)}
    def calls(cls, method, names):
        fn = next(f for f in classes[cls].body if isinstance(f, ast.FunctionDef) and f.name == method)
        return sorted(n.lineno for n in ast.walk(fn)
                      if isinstance(n, ast.Call) and ast.unparse(n.func) in names)
    internal = calls("EncoderLayer", "__init__", {"nn.LayerNorm"})
    internal_uses = calls("EncoderLayer", "forward", {"self.norm1", "self.norm2"})
    final = calls("Encoder", "forward", {"self.norm"})
    assert (internal, internal_uses, final) == ([34, 35], [47, 51], [78])
    return {"EncoderLayer_LayerNorm_lines": internal, "internal_forward_lines": internal_uses,
            "Encoder_final_forward_line": final[0]}


def load_model(version):
    expected = {"bad": "23f9de05928db3fc7ab29fd4f6d600729b2e757a1e811af06d6e05e2e3fb9ae7",
                "fixed": "48c709ef1936cd4fb3d4b1634c435fcf721a2c2846cbd1f851630dd1979e1839"}
    source = checked_source(SOURCE_URLS[version], expected[version])
    tree = ast.parse(source)
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
    module = ast.Module(body=classes, type_ignores=[])
    ns = {
        "torch": torch,
        "nn": nn,
        "Encoder": Encoder,
        "EncoderLayer": EncoderLayer,
        "AttentionLayer": AttentionLayer,
        "FullAttention": FullAttention,
        "PatchEmbedding": PatchEmbedding,
    }
    exec(compile(ast.fix_missing_locations(module), "<upstream:PatchTST>", "exec"), ns)
    return ns["Model"]


def configs():
    return SimpleNamespace(
        task_name="long_term_forecast", seq_len=96, pred_len=24,
        d_model=16, factor=5, dropout=0.1, output_attention=False,
        n_heads=4, d_ff=32, activation="gelu", e_layers=1,
        enc_in=7, num_class=2,
    )


def describe(norm):
    if isinstance(norm, LayerNorm):
        return {"kind": "LayerNorm", "args": norm.args}
    return {"kind": norm.kind, "items": [getattr(x, "kind", type(x).__name__) for x in norm.items]}


def main():
    results = {}
    for version in ("bad", "fixed"):
        model = load_model(version)(configs())
        results[version] = describe(model.encoder.norm_layer)
        results[version]["static_path"] = check_encoder(version)
    print(json.dumps({"Encoder.norm_layer": results}, sort_keys=True))
    assert results["bad"]["kind"] == "LayerNorm"
    assert results["fixed"]["kind"] == "Sequential"
    assert results["fixed"]["items"] == ["Transpose", "BatchNorm1d", "Transpose"]
    print("PASS: Encoder.norm_layer changes from LayerNorm to a BatchNorm1d wrapper. EncoderLayer keeps both internal LayerNorm calls.")

if __name__ == "__main__":
    main()
