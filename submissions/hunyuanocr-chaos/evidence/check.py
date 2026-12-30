"""CHAOS-Bench audit. Python 3.10+, Tesseract CLI with eng.traineddata.
Run: python3 check.py CHAOS-Bench.zip [--jobs 4]
Optional --cached DIR reads local 0.txt ... 499.txt from a prior run.
No annotations, boxes, prompts or original names are sent to Tesseract.
"""
import argparse, collections, concurrent.futures, hashlib, json, os, re
import statistics, subprocess, zipfile
from pathlib import Path
from fractions import Fraction

SHA = "8b09f47d108ce260920dc564169c5ddf6d024dd4efd77c7938fdd548ed384b47"
p = argparse.ArgumentParser()
p.add_argument("archive", type=Path)
p.add_argument("--cached", type=Path)
p.add_argument("--jobs", type=int, default=4)
args = p.parse_args()
sha = lambda b: hashlib.sha256(b).hexdigest()
if sha(args.archive.read_bytes()) != SHA:
    raise ValueError("Use the pinned release")
print("archive sha256", SHA)
N = 500
z = zipfile.ZipFile(args.archive)
images = [z.read(f"CHAOS-Bench/images/{i:03d}.png") for i in range(1,N+1)]
digests = [sha(b) for b in images]
counts = collections.Counter(digests)
print("pages, unique PNGs", N, len(counts))
def recognize(i):
    if args.cached:
        return (args.cached / f"{i}.txt").read_bytes()
    return subprocess.run(["tesseract","stdin","stdout","-l","eng"],
               env=dict(os.environ,OMP_THREAD_LIMIT="1"), input=images[i],
               capture_output=True, check=True).stdout
with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
    outputs = list(pool.map(recognize,range(N)))
print("ordered OCR digest",sha(b"".join(hashlib.sha256(b).digest() for b in outputs)))
texts = [b.decode("utf-8") for b in outputs]
print("empty OCR pages",sum(not t.strip() for t in texts))
# Only now open annotations. Keep punctuation as released.
rows = list(map(json.loads,z.open("CHAOS-Bench/CHAOS-Bench.jsonl")))
assert len(rows)==N and all(r["image"]==f"images/{i:03d}.png" for i,r in enumerate(rows,1))
changes = [r["change"] for r in rows]
spans = [[c["ocr_ans"].lower() for c in group] for group in changes]
words = [sorted(set(g)) for g in spans]
print("span counts per page",sorted(collections.Counter(map(len,spans)).items()))
print("spans, within-page unique targets",sum(map(len,spans)),sum(map(len,words)))
print("case-insensitive unchanged spans",sum(c["ocr_ans"].lower()==c["origin_ans"].lower() for g in changes for c in g))

def report(name,scores):
    print(name, len(scores), str(sum(scores)), f"{float(statistics.mean(scores))*100:.6f}%")

def run(left,right,label):
    patterns={w:re.compile(left+re.escape(w)+right,re.I) for g in words for w in g}
    def hits(g,j):
        return sum(bool(patterns[w].search(texts[j])) for w in g)
    scores=[Fraction(hits(g,i),len(g)) for i,g in enumerate(words)]
    report(label,scores)
    if label=="boundary":
        print("pages with hits, perfect pages",sum(s>0 for s in scores),sum(s==1 for s in scores))
        print("page score histogram",sorted(collections.Counter(map(str,scores)).items()))
        n=sum(hits(g,i) for i,g in enumerate(spans))
        print("micro hits / spans",n,sum(map(len,spans)))
        report("page mean retaining repeated annotations",
               [Fraction(hits(g,i),len(g)) for i,g in enumerate(spans)])
        report("exclude all duplicated PNGs",[s for i,s in enumerate(scores) if counts[digests[i]]==1])
        report("2-3 annotations, all distinct, alphabetic and changed, PNG unique",
               [s for i,s in enumerate(scores) if counts[digests[i]]==1
                and 2<=len(words[i])<=3 and len(words[i])==len(spans[i])
                and all(w.isascii() and w.isalpha() for w in words[i])
                and all(c["ocr_ans"].lower()!=c["origin_ans"].lower() for c in changes[i])])
        # Conservative lower bound with denominator fixed at all 500 pages.
        strict=[]
        for i,g in enumerate(changes):
            k=sum(c["ocr_ans"].isascii() and c["ocr_ans"].isalpha()
                  and c["ocr_ans"].lower()!=c["origin_ans"].lower()
                  and c["ocr_ans"].lower() in texts[i].lower().split() for c in g)
            strict.append(Fraction(k,len(g)) if counts[digests[i]]==1 and
                          len(g)==len(words[i]) and len(g) in (2,3) else Fraction(0))
        report("strict: whitespace tokens, nonqualifying set to zero",strict)
        # A second page-level control with a tokenizer, no regex boundary matching.
        tokenized=[set(re.findall(r"\w+",t.lower())) for t in texts]
        onlyalpha=[Fraction(len(set(g)&tokenized[i]),len(g)) for i,g in enumerate(words)]
        report("word-token set lookup",onlyalpha)
        # Wrong-page control: every ordered pair of different PNGs.
        total=Fraction(0)
        pairs=0
        for i,g in enumerate(words):
            for j in range(N):
                if digests[i]==digests[j]: continue
                pairs+=1
                total+=Fraction(hits(g,j),len(g))
        print("wrong image pairs",pairs,f"{100*float(total/pairs):.6f}%")
run(r"\b",r"\b","boundary")
run(r"(?<!\w)",r"(?!\w)","no adjacent word character")
