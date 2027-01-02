"""Stage verified Wanda files in a new scratch tree, leaving the checkout alone."""
from hashlib import sha256
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "e6e8841a0b96c11253f54c5901e84cd414afd14487c5e99794a6cbc9aa5eede5"


def check(x, note):
    if not x:
        raise ValueError(note)


def copy_code(source, target, equal):
    target.mkdir(parents=True, exist_ok=False)
    (target / "lib").mkdir()
    for line in (HERE / "wanda-source.sha256").read_text().splitlines():
        expected, rel = line.split("  ", 1)
        p = Path(rel)
        check(p.parts[0] in ("lib", "main.py") and ".." not in p.parts, "relative source")
        data = (source / p).read_bytes()
        check(sha256(data).hexdigest() == expected, rel)
        if rel == "lib/ablate.py":
            check(expected == BASE, "revision")
            if equal:
                lines = data.splitlines(keepends=True)
                # Compute just the per-channel sum before scaling the input for H.
                s = lines.pop(42)
                check(s.count(b"norm(inp,") == 1 and b"scaler_row" in s, "line 43")
                lines.insert(40, s.replace(b"norm(inp,", b"norm(inp.float(),"))
                data = b"".join(lines)
        (target / p).write_bytes(data)
    return sha256((target / "lib/ablate.py").read_bytes()).hexdigest()


def read_class(root, file, name):
    spec = importlib.util.spec_from_file_location(file, root / "lib" / (file + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name)
