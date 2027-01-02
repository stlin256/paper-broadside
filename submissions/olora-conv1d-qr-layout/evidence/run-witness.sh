#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")"/.. && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL -o "$tmp/layer_bad.py" \
  https://raw.githubusercontent.com/huggingface/peft/a055c371cb7d233dcff5cef0041c70e48abd156e/src/peft/tuners/lora/layer.py
curl -fsSL -o "$tmp/layer_fixed.py" \
  https://raw.githubusercontent.com/huggingface/peft/99dfc7021c8c743780502713621d7666c4009a63/src/peft/tuners/lora/layer.py
PYTHONDONTWRITEBYTECODE=1 python3 "$root/evidence/witness.py" \
  --upstream "$tmp/layer_bad.py" --fixed "$tmp/layer_fixed.py"
