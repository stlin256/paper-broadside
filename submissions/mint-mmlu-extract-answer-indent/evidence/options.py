"""Optional standard-library audit of archived *successful* final messages.

Compare unique, complete option strings directly to the prompt. Does not import
or run the upstream scorer. Recreate numeric flags without printing any text.
"""

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUFFIX = "/reasoning/mmlu/results.jsonl"
MANIFESTS = (
    "9c424cef04b40ed6daf38c3f663abfe947b9bc7f4304f566ac213b150ff741c0",
    "effeea4fb227beb85ece7680e71cce1487b98e7e62345a8f90612ccf07ad311c",
)
ZIP = "38b1e76e430a0c93a93bb0a0cec5786858e260853f055d1563401f335bc63896"


def classify(task, state):
    msg = state["history"][-1]
    assert msg["role"] == "assistant"
    s = msg["content"]
    if s.count("<solution>") != 1 or s.count("</solution>") != 1:
        return
    raw = re.search(r"<solution>(.+?)</solution>", s, re.DOTALL)
    if not raw:
        return
    proposal = raw[1].strip().lower()
    options = {}
    for text in task["prompt"].rsplit("Options: ", 1)[1].split(" , "):
        label, value = text.split(")", 1)
        options[label.strip().lower()] = value.strip().lower()
    assert set(options) == set("abcd")
    truth = task["reference"]
    # Either bare option text, or a single leading A), A ), (A), A., A: or A：.
    # The full rest of the answer has to match exactly one option.
    m = re.fullmatch(r"(?:\(([a-d])\)|([a-d])\s*[).:：])\s*(.*)", proposal, re.DOTALL)
    matches = [k for k, text in options.items() if proposal == text]
    if len(matches) == 1:
        label = matches[0]
        form = 1
    elif m:
        label = m[1] or m[2]
        if not m[3] or options[label] != m[3] or list(options.values()).count(m[3]) != 1:
            return
        form = 2
    else:
        return
    simple = int(
        form == 2
        and re.match("^[a-d] ?[)]", proposal) is not None
        and len(re.findall("[a-z] ?[)]", proposal)) == 1
    )
    return form, int(label == truth), simple


def audit(source, manifest, read):
    raw = (HERE / manifest).read_bytes()
    if sha256(raw).hexdigest() != MANIFESTS[source - 1]:
        raise ValueError("Unexpected manifest.")
    files = {
        p: h for h, p in (r.split("  ", 1) for r in raw.decode().splitlines()) if p.endswith(SUFFIX)
    }
    for i, name in enumerate(sorted(files, key=lambda p: p[: -len(SUFFIX)]), 1):
        data = read(name)
        assert sha256(data).hexdigest() == files[name]
        byid = {}
        for line in data.splitlines():
            obj = json.loads(line)
            t, s = obj["task"], obj["state"]
            item = t["task_id"]
            assert item not in byid
            byid[item] = classify(t, s) if s["success"] else None
        assert sorted(byid) == list(range(76))
        for q, row in sorted(byid.items()):
            if row:
                yield [source, i, q, *row]


def main():
    if not __debug__:
        sys.exit("Assertions are required.")
    ap = argparse.ArgumentParser()
    ap.add_argument("checkout", type=Path)
    ap.add_argument("supplement", type=Path)
    ap.add_argument("--write", type=Path, help="output a NEW file instead of comparing")
    args = ap.parse_args()
    if sha256(args.supplement.read_bytes()).hexdigest() != ZIP:
        raise ValueError("Unexpected supplement.")
    rows = list(audit(1, "inputs.sha256", lambda p: (args.checkout / p).read_bytes()))
    with zipfile.ZipFile(args.supplement) as z:
        rows.extend(audit(2, "iclr.sha256", z.read))
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow("source,run,item,form,correct,simple".split(","))
    w.writerows(rows)
    result = stream.getvalue().encode()
    if args.write:
        with args.write.open("xb") as f:
            f.write(result)
    else:
        assert (HERE / "options.csv").read_bytes() == result
    print("source/form/correct counts", sorted(Counter((r[0], r[3], r[4]) for r in rows).items()))
    print(len(rows), "rows, SHA256", sha256(result).hexdigest())


if __name__ == "__main__":
    main()
