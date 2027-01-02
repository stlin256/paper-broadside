#!/bin/sh
set -eu

destination=${1:-upstream-pna.py}
url='https://raw.githubusercontent.com/lukecavabarrett/pna/0eb37d5802ffbc0ed933bab0b075473da5d78ecc/models/pytorch_geometric/pna.py'
expected='abe4c33cbc35c05585831a22e081569d9a53e4668e1d6adde4c1c8f50bffc26b'

mkdir -p "$(dirname "$destination")"
curl -L --fail --silent --show-error "$url" -o "$destination"
actual=$(shasum -a 256 "$destination" | awk '{print $1}')
if [ "$actual" != "$expected" ]; then
  echo "SHA256 mismatch: $actual" >&2
  exit 1
fi
printf 'verified %s %s\n' "$destination" "$actual"
