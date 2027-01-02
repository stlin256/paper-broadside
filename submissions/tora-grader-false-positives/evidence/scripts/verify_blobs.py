"""Verify downloaded files against git blob SHA-1s from a GitHub tree JSON, and fetch any missing
ones through the GitHub Git Data API (base64 blob) when raw.githubusercontent.com resets.

Usage: python -I verify_blobs.py <tree.json> <tree_root_prefix> <local_dir> <mapping.json> [out_dir]
mapping.json: { "tree/path": "local__file__name" }
"""
import base64
import hashlib
import json
import os
import sys
import time
import urllib.request

tree_json, prefix, local_dir, mapping_path = sys.argv[1:5]
out_dir = sys.argv[5] if len(sys.argv) > 5 else None
tree = {e["path"]: e for e in json.load(open(tree_json, encoding="utf-8"))["tree"] if e["type"] == "blob"}
mapping = json.load(open(mapping_path, encoding="utf-8"))


def git_blob_sha(data):
    h = hashlib.sha1()
    h.update(b"blob " + str(len(data)).encode() + b"\0")
    h.update(data)
    return h.hexdigest()


for path, local in mapping.items():
    full = prefix + path
    entry = tree.get(full)
    if entry is None:
        print(f"MISSING-IN-TREE {full}")
        continue
    local_path = os.path.join(local_dir, local)
    if os.path.exists(local_path) and os.path.getsize(local_path) == entry["size"]:
        data = open(local_path, "rb").read()
        ok = git_blob_sha(data) == entry["sha"]
        print(f"{'OK  ' if ok else 'BAD '} {entry['sha'][:10]} {entry['size']:>9} {path} sha256={hashlib.sha256(data).hexdigest()}")
        if ok:
            continue
    if out_dir is None:
        print(f"NEED {path}")
        continue
    url = f"https://api.github.com/repos/microsoft/ToRa/git/blobs/{entry['sha']}"
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                blob = json.loads(r.read().decode("utf-8"))
            data = base64.b64decode(blob["content"])
            assert git_blob_sha(data) == entry["sha"] and len(data) == entry["size"]
            os.makedirs(out_dir, exist_ok=True)
            with open(os.path.join(out_dir, local), "wb") as f:
                f.write(data)
            print(f"FETCHED {entry['sha'][:10]} {entry['size']:>9} {path} sha256={hashlib.sha256(data).hexdigest()}")
            break
        except Exception as e:
            print(f"  attempt {attempt + 1} failed: {e}")
            time.sleep(5)
