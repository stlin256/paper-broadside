"""OpenVLA action tokenizer: minimal-sample check.

Loads the ORIGINAL prismatic/vla/action_tokenizer.py from the pinned commit and runs
its ActionTokenizer class unchanged. The file is NOT redistributed with this evidence;
download it yourself and the script verifies its digest:
https://github.com/openvla/openvla/blob/c8f03f48af692657d3060c19588038c7220e9af9/prismatic/vla/action_tokenizer.py
Usage: py -3.12 check_openvla_bins.py <path/to/action_tokenizer.py>

Only `transformers.PreTrainedTokenizerBase`
(used solely as a type annotation) and the Llama tokenizer are replaced by stubs,
because the numeric logic depends only on vocab_size / decode / vocab.
Normalization (data_utils.py, TensorFlow) is NOT executed here; it is re-derived
independently with numpy from the formula at lines 76-98 of that file.
"""
import hashlib
import importlib.util
import sys
import types

import numpy as np

SRC = sys.argv[1]  # path to the original action_tokenizer.py
EXPECTED_SHA256 = "fdc98fcbf5b0926ef2181db71946d23ffbfa052cf8443dc933d52c42a191352c"
with open(SRC, "rb") as _f:
    actual_sha256 = hashlib.sha256(_f.read()).hexdigest()
print(f"file: {SRC}")
print(f"sha256: {actual_sha256}  {'MATCH' if actual_sha256 == EXPECTED_SHA256 else 'MISMATCH vs pinned'}")

# --- stubs so the original file can be imported byte-for-byte ---
stub = types.ModuleType("transformers")
stub.PreTrainedTokenizerBase = type("PreTrainedTokenizerBase", (), {})
sys.modules["transformers"] = stub
spec = importlib.util.spec_from_file_location("action_tokenizer", SRC)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ActionTokenizer = mod.ActionTokenizer


class FakeTokenizer:
    """vocab_size of Llama 2 tokenizer; decode/vocab only used for string output."""
    vocab_size = 32000
    vocab = {str(i): i for i in range(32000)}

    def decode(self, ids):
        return " ".join(map(str, ids))


tok = ActionTokenizer(FakeTokenizer())
V = 32000
print(f"numpy {np.__version__}")
print(f"len(bins)={len(tok.bins)}  len(bin_centers)={len(tok.bin_centers)}  "
      f"action_token_begin_idx={tok.action_token_begin_idx}  vocab_size(V)={V}")
print(f"bins[0]={tok.bins[0]} bins[1]={tok.bins[1]:.6f} bins[127]={tok.bins[127]:.6f} "
      f"bins[128]={tok.bins[128]:.6f} bins[255]={tok.bins[255]}")

# --- enumerate every token id that the tokenizer can emit (digitize in [1,256]) ---
ids = np.arange(V - 256, V)  # 31744..31999
dec = tok.decode_token_ids_to_actions(ids)
print("\n[A] 256 token ids -> distinct decoded values:", len(np.unique(np.round(dec, 12))))
print("    first 4 ids:", ids[:4].tolist(), "-> decoded:", np.round(dec[:4], 6).tolist())
print("    last 2 ids :", ids[-2:].tolist(), "-> decoded:", np.round(dec[-2:], 6).tolist())
print("    decoded range: [%.6f, %.6f]  (1 - 1/255 = %.6f)" % (dec.min(), dec.max(), 1 - 1 / 255))
dup = ids[np.isclose(dec[:, None], dec[None, :], atol=1e-12).sum(1) > 1]
print("    ids sharing a decoded value with another id:", dup.tolist())

# --- [B] normal control: x = 0 and x = 0.5 ---
for x in (0.0, 0.5):
    d = np.digitize(x, tok.bins)
    out = tok.decode_token_ids_to_actions(np.array([V - d]))[0]
    print(f"\n[B] x={x:+.3f}: digitize={d} -> token id={V - d} -> decoded={out:.6f}")

# --- [C] minimal counter-example: x just below +1 vs x = +1 ---
print("\n[C] x=0.995 and x=1.0 (x>q99 is clipped to 1.0):")
for x in (0.995, 1.0, 1.7):
    d = np.digitize(np.clip(x, -1, 1), tok.bins)
    out = tok.decode_token_ids_to_actions(np.array([V - d]))[0]
    print(f"    x={x:+.3f}: token id={V - d} -> decoded={out:.6f}")

# --- [D] max quantization error on a uniform grid: 255-bin code vs a 256-bin scheme ---
xs = np.linspace(-1, 1, 200001)
code_err = np.abs(tok.decode_token_ids_to_actions(V - np.digitize(np.clip(xs, -1, 1), tok.bins)) - xs)
b256 = np.linspace(-1, 1, 257)  # 256 equal intervals
c256 = (b256[:-1] + b256[1:]) / 2
ref_err = np.abs(c256[np.clip(np.digitize(np.clip(xs, -1, 1), b256) - 1, 0, 255)] - xs)
print(f"\n[D] uniform grid [-1,1], n={len(xs)}: max|decode-x| code={code_err.max():.6f} (1/255={1/255:.6f}); "
      f"256-bin scheme={ref_err.max():.6f} (1/256={1/256:.6f})")

# --- [E] independent re-derivation of the normalization formula (data_utils.py L90, TF not run) ---
def norm(x, q01, q99):
    return float(np.clip(2 * (x - q01) / (q99 - q01 + 1e-8) - 1, -1, 1))

def roundtrip(x, q01, q99):
    n = norm(x, q01, q99)
    d = np.digitize(n, tok.bins)
    return n, V - d, float(tok.decode_token_ids_to_actions(np.array([V - d]))[0])

print("\n[E] independent re-derivation of normalize formula (q01=0, q99=1), x=q99 and beyond:")
for x in (0.5, 1.0, 1.5):
    n, tid, dec_v = roundtrip(x, 0.0, 1.0)
    print(f"    x={x:+.2f}: normalized={n:.8f} -> token id={tid} -> decoded={dec_v:.6f}")

print("\n[F] degenerate dimension q01==q99==0 with min!=max (zeros_mask not triggered):")
for x in (0.0, 0.3):
    n, tid, dec_v = roundtrip(x, 0.0, 0.0)
    print(f"    x={x:+.2f}: normalized={n:.4f} -> token id={tid} -> decoded={dec_v:.6f}")

# --- [G] hand calculation for the README ---
print("\n[G] hand calc: bin width 2/255=%.6f, half width 1/255=%.6f; last center = bins[254]/2+bins[255]/2 = %.6f"
      % (2 / 255, 1 / 255, (tok.bins[254] + tok.bins[255]) / 2))
