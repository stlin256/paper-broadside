"""Check BizCompass Table 15 offline with Python 3 and pdftotext -layout.
Usage: python verify.py PAPER.pdf SITE.js [--csv derived.csv]
Inputs are read as data. No JavaScript is run and no online requests are made.
"""
import argparse
import base64
import json
import csv
import hashlib
import re
import subprocess
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

PDF_SHA = "db3cba8c37266beccc4d1da3071473bf3893babed55549f7b482513b1a548946"
SITE_SHA = "d056d52872dc8a5391b531fcd0d699345552df51de6d9589a50469ca193cd843"
# Figure 2, in Table 15 order. Multi-choice uses Accuracy, never F1.
COUNTS = {"fin": (324, 330), "econ": (330, 319), "om": (323, 323), "stat": (318, 324)}
GROUPS = dict(zip(COUNTS, ("finance", "economics", "operation", "statistics")))


def halfup(a, b):
    """Nearest integer, half up. All formula outputs are nonnegative."""
    return (2 * a + b) // (2 * b)


def key(m):
    m = m.replace("Qwen2.5-7Bb", "Qwen2.5-72B")
    m = m.replace("Claude-Sonnet-4", "Claude-4-Sonnet").replace("Claude-Opus-4", "Claude-4-Opus")
    return re.sub("[^a-z0-9]", "", m.lower())


def parse(pdf, site):
    for file, expected in ((pdf, PDF_SHA), (site, SITE_SHA)):
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        print("SHA256", digest, "as audited" if digest == expected else "different input, verify version")
    raw = subprocess.check_output(["pdftotext", "-layout", "-f", "28", "-l", "28", "-enc",
                                   "UTF-8", str(pdf.resolve()), "-"]).decode("utf8")
    lines = [line for line in raw.splitlines() if line.count("%") == 6]
    assert len(lines) == 46, "expected both halves of Table 15"
    scores = {}
    for i, line in enumerate(lines):
        model = re.split(r"\s{2,}", line.strip())[0]
        values = [int(x.replace(".", "")) for x in re.findall(r"(\d+\.\d{2})%", line)]
        assert len(values) == 6
        for col in range(2):
            domain = list(COUNTS)[2 * (i // 23) + col]
            for kind in range(2):
                scores[key(model), domain, kind] = (model, values[3 * col + kind])
    assert len(scores) == 184
    js = site.read_text(encoding="utf-8")
    for domain, ns in COUNTS.items():
        for kind, n in zip(("single_choice", "multiple_choice"), ns):
            assert re.search(r'id:"'+kind+r'",label:"[^"]+",count:'+str(n)+
                             r',branch:"knowledge",group_id:"'+GROUPS[domain]+'"', js)
    table = js.split("table13:[", 1)[1].split("],table", 1)[0]
    cells = []
    for row in table.split('{model:"')[1:24]:
        m = row.split('"')[0]
        parts = re.findall(r'(fin|econ|om|stat):\{single_choice:[{]accuracy:([\d.]+)\},multiple_choice:[{]accuracy:([\d.]+),', row)
        assert len(parts) == 4
        for domain, sc, mc in parts:
            for kind, source in enumerate((sc, mc)):
                printed_model, p = scores.pop((key(m), domain, kind))
                n = COUNTS[domain][kind]
                w = int((D(source) * 10**7).quantize(D(1), rounding=ROUND_HALF_UP))
                assert halfup(w, 100000) == p
                # q is a trial number inferred from the printed percent, not an observed count.
                q = halfup(p * n, 10000)
                direct = {halfup(k * 10000, n) for k in range(n+1)}
                cells.append(dict(task=("SC", "MC")[kind], domain=domain, model=printed_model,
                                  site_model=m, n=n, paper100=p, web_raw=source, web1e7=w,
                                  trial_q=q, direct100=halfup(q*10000, n), possible=int(p in direct)))
    assert not scores
    return cells


def predict(c, d):
    """Return (percentage * 10**7) as an integer. First round percent to 2 decimals."""
    q, n = c["trial_q"], c["n"]
    if not 0 <= q+d <= n:
        return None
    u = halfup((q+d)*10000, n)
    return halfup((u*n - 10000*d)*100000, n)


def hits(cells, d):
    return sum(predict(c, d) == c["web1e7"] for c in cells)


def sign(z):
    return (z > 0) - (z < 0)


def two_round_example(c):
    # Counterexample only. Try two hypothetical trials of equal size with rounded scores.
    q, n = c["trial_q"], c["n"]
    for delta in range(0, min(q, n-q, 5)+1):
        a, b = q-delta, q+delta
        if halfup(halfup(a*10000, n)+halfup(b*10000, n), 2) == c["paper100"]:
            return a, b


def main():
    pars = argparse.ArgumentParser()
    pars.add_argument("pdf", type=Path, nargs="?")
    pars.add_argument("site_js", type=Path, nargs="?")
    pars.add_argument("--table",type=Path,help="Recompute using the supplied CSV only, without verifying originals")
    pars.add_argument("--csv", type=Path)
    args = pars.parse_args()
    if args.table:
        if args.pdf or args.site_js or args.csv:
            pars.error("Use --table alone")
        print("CSV replay only. Original files and archive digests are NOT verified in this mode.")
        cells = []
        with args.table.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                task, dom = row["task"], row["domain"]
                n = COUNTS[dom][("SC", "MC").index(task)]
                p = int(D(row["paper_percent"])*100)
                w = int((D(row["web_raw"])*10**7).quantize(D(1),rounding=ROUND_HALF_UP))
                q = halfup(p*n,10000)
                assert halfup(w,100000)==p
                direct = {halfup(k*10000,n) for k in range(n+1)}
                cells.append(dict(task=task,domain=dom,model=row["model"],site_model=row["site_model"],
                                  n=n,paper100=p,web_raw=row["web_raw"],web1e7=w,trial_q=q,direct100=halfup(q*10000,n),
                                  possible=int(p in direct)))
        assert len(cells)==len({(c["task"],c["domain"],c["site_model"]) for c in cells})==184
    else:
        if not args.pdf or not args.site_js:
            pars.error("Supply both originals or use --table")
        signature = base64.b32encode(hashlib.sha1(args.site_js.read_bytes()).digest()).decode("ascii")
        print("Wayback CDX digest of input", signature)
        record = Path(__file__).with_name("wayback.json")
        if record.is_file():
            rows = json.loads(record.read_text(encoding="utf-8-sig"))
            assert len(rows)==3 and rows[0][:5]==["timestamp","original","statuscode","mimetype","digest"]
            assert [r[0] for r in rows[1:]]==["20261129192701","20261202162945"]
            for stamp,url,status,mime,digest,size in rows[1:]:
                assert url=="https://bizcompass.dev.ypemc.com/assets/bizcompass-data-C7-kJlDC.js" and (status,mime)==("200","text/javascript")
                print(stamp, "digest matches" if signature==digest else "digest differs")
                if signature!=digest:
                    raise ValueError("Input does not match the archived file. Verify the version first.")
        cells = parse(args.pdf, args.site_js)
    extract = Path(__file__).with_name("scores.json")
    if extract.is_file():
        data = json.loads(extract.read_text(encoding="utf-8"))
        original = {(r["model"],d,t):r[d][k]["accuracy"] for r in data["table13"]
                    for d in COUNTS for t,k in (("SC","single_choice"),("MC","multiple_choice"))}
        assert len(original)==len(cells)==184
        for c in cells:
            assert c["web_raw"]==original.pop((c["site_model"],c["domain"],c["task"]))
        print("184/184 decimal strings match scores.json")
    scan = range(-318, 319)
    for task in ("SC", "MC"):
        group = [c for c in cells if c["task"] == task]
        print(task, "total", len(group), "direct misses", sum(1-c["possible"] for c in group))
        for dom in COUNTS:
            rows = [c for c in group if c["domain"] == dom]
            print(dom, "misses", sum(1-c["possible"] for c in rows),
                  "tails", sorted({f'{c["web1e7"] % 100000:05}' for c in rows}))
        if task == "MC":
            assert all(c["web1e7"] == c["paper100"]*100000 for c in group)
        fits = [d for d in scan if hits(group, d) == len(group)]
        print("full matches over 637 tested offsets", fits)
        if task == "SC":
            anchors = [c for c in group if c["site_model"] == "GPT-4o-2024-05-13"
                       and c["domain"] in ("fin", "econ")]
            rest = [c for c in group if c not in anchors]
            ds = [d for d in scan if hits(anchors, d) == 2]
            print("post hoc anchors", ds, "other cells", [(d, hits(rest, d)) for d in ds])
            for dom in COUNTS:
                rows = [c for c in group if c["domain"] == dom]
                shifts = {c["web1e7"]-c["paper100"]*100000 for c in rows}
                assert len(rows) == 23 and len(shifts)==1
                print(dom, "23/23 fixed gap", "%+.7f" % (shifts.pop()/1e7))
                old = sorted({c["paper100"] for c in rows})
                new = sorted({c["direct100"] for c in rows})
                assert [old.index(c["paper100"]) for c in rows] == [new.index(c["direct100"]) for c in rows]
            print("Ranking and ties unchanged in all four domains")
            print("two-round hypothetical matches", sum(two_round_example(c) is not None for c in group))
            print("max gap in percentage points", max(abs(c["paper100"]-c["direct100"]) for c in group)/100)
            for c in group:
                if not c["possible"]:
                    print(c["domain"], c["model"], f'{c["paper100"]/100:.2f}', f'{c["direct100"]/100:.2f}')
    for c in cells:
        c["web_percent"] = f'{c["web1e7"]/1e7:.7f}'
        c["paper_percent"] = f'{c["paper100"]/100:.2f}'
        c["tail5"] = c["web_percent"][-5:]
        c["gap_pp"] = f'{(c["web1e7"]-100000*c["paper100"])/1e7:.7f}'
    if args.csv:
        if args.csv.resolve() in (args.pdf.resolve(), args.site_js.resolve()):
            raise ValueError("the output path must differ from both sources")
        with args.csv.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=cells[0].keys())
            writer.writeheader()
            writer.writerows(cells)


if __name__ == "__main__":
    main()
