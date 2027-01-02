#!/usr/bin/env python3
"""Stdlib-only witness for Pi3's PRoPE intrinsic width/height swap.

The probe downloads two fixed upstream snapshots, parses the real
PRopeFlashAttention.forward AST, executes the full function up to its
_prepare_apply_fns call, and captures that call with a tiny stub. No third-party package is imported.
"""
import ast
import hashlib
import json
import urllib.request

SNAPSHOTS = {
    "buggy_parent": {
        "commit": "f4e1ca6f6efe1fb1cf24e70e972cee29999e60ca",
        "url": "https://raw.githubusercontent.com/yyfz/Pi3/f4e1ca6f6efe1fb1cf24e70e972cee29999e60ca/pi3/models/layers/attention.py",
        "sha256": "79b1a2a417cbd33a87a70dc6aaadb042d8cb6d945f614c26c5d06a82a36ba28a",
    },
    "fixed": {
        "commit": "08d7288aaf4b0c08c8498bea7bafedc4672bb006",
        "url": "https://raw.githubusercontent.com/yyfz/Pi3/08d7288aaf4b0c08c8498bea7bafedc4672bb006/pi3/models/layers/attention.py",
        "sha256": "5e2229db1f6e52b8a325b0dbec56349aac450f5c12592ba8ca38cb65384773e6",
    },
}


def fetch(snapshot):
    data = urllib.request.urlopen(snapshot["url"], timeout=30).read()
    digest = hashlib.sha256(data).hexdigest()
    assert digest == snapshot["sha256"], (digest, snapshot["sha256"])
    return data.decode("utf-8")


def find_forward_call(source):
    tree = ast.parse(source)
    forward = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "forward":
            for parent in ast.walk(tree):
                if isinstance(parent, ast.ClassDef) and node in parent.body and parent.name == "PRopeFlashAttention":
                    forward = node
                    break
            if forward:
                break
    assert forward is not None
    for node in ast.walk(forward):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_prepare_apply_fns":
            return forward, node
    raise AssertionError("upstream call not found")


def execute_upstream_call(source):
    forward, call = find_forward_call(source)
    original_forward_line = forward.lineno
    # Compile the complete upstream forward function from its AST. Drop only
    # annotations, which would require torch names. The stub raises at the
    # upstream prepare call after capturing its exact keyword arguments.
    forward = ast.FunctionDef(
        name="forward", args=forward.args, body=forward.body,
        decorator_list=[], returns=None, type_comment=None,
    )
    args = forward.args
    for parameter in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
        parameter.annotation = None
    if args.vararg:
        args.vararg.annotation = None
    if args.kwarg:
        args.kwarg.annotation = None
    module = ast.Module(body=[forward], type_ignores=[])
    ast.fix_missing_locations(module)
    captured = {}
    class StopAtPrepare(Exception):
        pass
    def _prepare_apply_fns(**kwargs):
        captured.update(kwargs)
        raise StopAtPrepare
    class Fake:
        shape = (1, 1, 64)
        dtype = object()
        def __call__(self, *args, **kwargs):
            return self
        def __getitem__(self, key):
            return self
        def reshape(self, *args, **kwargs):
            return self
        def transpose(self, *args, **kwargs):
            return self
        def to(self, *args, **kwargs):
            return self
    class Self:
        head_dim = 64
        num_heads = 1
        qkv = Fake()
        q_norm = Fake()
        k_norm = Fake()
    namespace = {"_prepare_apply_fns": _prepare_apply_fns}
    exec(compile(module, "<upstream-ast-forward>", "exec"), namespace)
    try:
        namespace["forward"](
            Self(), Fake(), None, 480, 640, 3, 4, object(), None
        )
    except StopAtPrepare:
        pass
    else:
        raise AssertionError("full upstream forward did not reach prepare call")
    return captured, original_forward_line, call.lineno

def normalize(K, width, height):
    return {
        "fx": K[0][0] / width,
        "fy": K[1][1] / height,
        "cx": K[0][2] / width - 0.5,
        "cy": K[1][2] / height - 0.5,
    }


def main():
    result = {"snapshots": {}, "formula_recalculation": {}}
    calls = {}
    for name, snapshot in SNAPSHOTS.items():
        source = fetch(snapshot)
        captured, function_line, call_line = execute_upstream_call(source)
        result["snapshots"][name] = {
            "commit": snapshot["commit"],
            "sha256_verified": snapshot["sha256"],
            "bytes": len(source.encode("utf-8")),
            "forward_line": function_line,
            "prepare_call_line": call_line,
            "image_width": captured["image_width"],
            "image_height": captured["image_height"],
        }
        calls[name] = captured
    assert calls["buggy_parent"]["image_width"] == 480
    assert calls["buggy_parent"]["image_height"] == 640
    assert calls["fixed"]["image_width"] == 640
    assert calls["fixed"]["image_height"] == 480
    K = [[600, 0, 320], [0, 450, 240], [0, 0, 1]]
    probe = result["formula_recalculation"]
    probe["input"] = {"H": 480, "W": 640, "K": K}
    probe["method"] = "manual formula with captured width and height, not layer output"
    for name, call in calls.items():
        probe[name] = normalize(K, call["image_width"], call["image_height"])
    assert probe["fixed"] == dict(fx=0.9375, fy=0.9375, cx=0.0, cy=0.0)
    assert probe["buggy_parent"] == dict(fx=1.25, fy=0.703125, cx=320 / 480 - 0.5, cy=-0.125)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
