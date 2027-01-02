"""Figures 2/3 audit for Xu et al., TACL 2016, Q16-1029.
Run python3 -I -B audit.py Q16-1029.pdf first.zip SARI.java [--csv]
CPython 3.11+, JDK 17+ on PATH. Read the two pinned upstream sources first.
No downloads, training, or untrusted PDF execution. Fixed object numbers and
geometry are valid for this exact PDF only. No raw ratings exported.
"""
from collections import Counter, defaultdict
from itertools import combinations
import re
import statistics
import zlib
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import csv
import json
import math
import subprocess
import sys

FIRST = "195697a34b0d284862371d48b44608e8e8ca8c8d"
PDF = "593459547e8175c068dd5e76eb0b23440fa279b7f6d49a214337b3c9b7419c6d"
JAVA = "7e2aeb0d0d78a26e53c7f3d3f84bd2200b996626"
JHASH = "0f7e9fb12f70efaefe648addb0d3ad7efd330f8ce8ee32000fa66f9acdea2a0e"
T = "turkcorpus/test.8turkers.tok."
S = "systemoutputs/"
CAND = {"norm": T+"norm", "simp": T+"simp",
        "moses": S+"moses.test.output.1rerank", "glbleu": S+"glbleu30it.test.output.1best",
        "sari": S+"sari30it.test.output.1best", "bleu": S+"bleu30it.test.output.1best",
        **{f"r{i}": T+f"turk.{i}" for i in range(8)}}
HASHES = {
    "systemoutputs/bleu30it.test.output.1best": "e70b8b27b91a4b7e984d3d1df8e9f759524d2b13769e9762830aa09c5d622b28",
    "systemoutputs/glbleu30it.test.output.1best": "fc13be48c5a3a530b1f01ddd8d1521d276d903cfcca2c2467d8e260c635668ab",
    "systemoutputs/moses.test.output.1rerank": "08fa8d4097368018734e575a00ee62579fd4072196f0cae1d06466409a2bb17d",
    "systemoutputs/sari30it.test.output.1best": "57a71aeb66d861bebf370c10f31671f4dc62bc229da9bd9336b9963a4b9c00e8",
    "turkcorpus/test.8turkers.tok.norm": "5a45e4deb23524dbd06fae0bbaf4a547df8c5d982bf4c9867c0f1462ed99ac46",
    "turkcorpus/test.8turkers.tok.simp": "b99c0e5f9a00d5c7b28ca0eb91f362ce7be9de9b020f53b350321da4c3466f0a",
    "turkcorpus/test.8turkers.tok.turk.0": "33399612ddb7ec4f0cd798508ea2928a3ab9b2ec3a9e524a4d5a0da44bf1425a",
    "turkcorpus/test.8turkers.tok.turk.1": "6ea0d23083ce25c7cceb19f4e454ddde7d8b4010243d7af2ab0a96884587e79b",
    "turkcorpus/test.8turkers.tok.turk.2": "abe871f586783f6e2273557fbc1ed203b06e5a5c2a52da260113c939ce1e79e3",
    "turkcorpus/test.8turkers.tok.turk.3": "b4387233b14c123c7cef8d15c2ee7c68244fedb10e6e37008c0eed782b98897e",
    "turkcorpus/test.8turkers.tok.turk.4": "1abf53f4dc075660322be772b40cdd26545902d5a7fa8746a460ea55301dd847",
    "turkcorpus/test.8turkers.tok.turk.5": "3bbb08c71bbf692a2b7f2b6421a833397f96574fb9d7ff1dfd2c0f52ea0c52d6",
    "turkcorpus/test.8turkers.tok.turk.6": "d100c0a63c9a01cde27694f18275e760d3f77bcd8b46ab9f6f832e8bc37c4857",
    "turkcorpus/test.8turkers.tok.turk.7": "e1956804ef69855a83a6c214acd07373533dad31615de0254ec60e3d0dbbedac",
}


def checked(raw, digest):
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Input does not match its pinned SHA-256")
    return raw


def archive(path, revision):
    with ZipFile(path) as z:
        assert z.comment == revision.encode()
        folder = z.namelist()[0]
        assert folder.endswith("/")
        data = {k: checked(z.read(folder+"data/"+k), h) for k, h in HASHES.items()}
        return data


def run_java(tmp, java, raw):
    for name, data in raw.items():
        path = tmp/name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    (tmp/"SARI.java").write_bytes(checked(java.read_bytes(), JHASH))
    probe = Path(__file__).resolve().with_name("Measure.java")
    subprocess.run(["javac", "-proc:none", "-encoding", "UTF-8", "-d", ".", "SARI.java",
                    str(probe)], cwd=tmp, check=True)
    lines = subprocess.check_output(["java","-cp",".","org.apache.joshua.metrics.Measure",
                                     ".", *CAND.values()], cwd=tmp, text=True)
    results = {}
    for line in lines.splitlines():
        name,index,value = line.split()
        seq = results.setdefault(name,[])
        assert len(seq)+1 == int(index)
        seq.append(float(value))
    return results


def grams(s,n):
    w = s.lower().split(" ")
    return Counter(tuple(w[i:i+n]) for i in range(len(w)-n+1))


def bleu(y,refs):
    """A specified sentence BLEU control, not a recovered historical command."""
    c = len(y.split())
    assert c >= 4
    length = min((len(z.split()) for z in refs),key=lambda v:(abs(c-v),v))
    product = smooth = 1.
    hits = []
    for n in range(1,5):
        maximum = Counter()
        for z in refs:
            maximum |= grams(z,n)
        h = sum((grams(y,n) & maximum).values())
        hits.append(h)
        if not h:
            smooth /= 2
        product *= (h or smooth)/(c+1-n)
    return math.exp(min(0,1-length/c))*product**.25,hits


MODELS = ("bleu","glbleu","moses","sari")
TESTS = ("norm","simp",*MODELS)
avg = statistics.fmean


def figures(pdf):
    """Read visible marker coordinates, not images, metadata or PDF text."""
    raw = checked(pdf.read_bytes(),PDF)
    def stream(number):
        # Read this revision's small, Flate-compressed form objects.
        a = re.search(rb"(?m)^"+str(number).encode()+rb" 0 obj\b",raw).end()
        start = re.search(rb"\bstream\r?\n",raw[a:]).end()+a
        return zlib.decompress(raw[start:raw.index(b'endstream',start)]).decode("ascii")
    panels = re.split(r'Q Q q ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re W n /A3 gs',
                      stream(196))[1:]
    assert len(panels)==30
    xs,ys = [],[]
    for col in range(6):
        a = 5*col
        left,bottom,width,height = map(float,panels[a:a+4])
        # Visible ticks: x = 0.1..0.7 (upper), 0..1.2 (lower).
        # y = 0..4 with a half-unit margin on each end.
        u = v = 0.
        xx,yy = [],[]
        for dx,dy in re.findall(r'1 0 0 1 ([-.\d]+) ([-.\d]+) cm /P'+str(col)+' Do',
                                panels[a+4]):
            u += float(dx)
            v += float(dy)
            h = (u-left)/width
            x = .1+.6*h if col<3 else 1.2*h
            y = 5*(v-bottom)/height-.5
            digits = 5 if col<3 else 4
            assert abs(x-round(x,digits))<1e-8 and abs(y-round(y,3))<1e-8
            xx.append(round(x,digits))
            yy.append(round(y,3))
        assert len(xx)==362
        xs.append(xx)
        ys.append(yy)
    assert xs[0]==xs[1]==xs[2] and xs[3]==xs[4]==xs[5] and ys[:3]==ys[3:]
    # Figure 2 separately draws a circle starting at its bottom. Half-height
    # 2.236068 and axes were read from the paths in object 180.
    xy = [(.1+.5*(float(x)-84.87977)/516.0857, 1.2*(float(y)+2.236068-66.9102)/466.5959)
          for x,y in re.findall(r'/Gs1 gs\s+([-\d.]+)\s+([-\d.]+)\s+m',stream(180))]
    assert len(xy)==362
    err = [max(abs(pair[k]-coord) for pair,coord in zip(xy,xs[3*k])) for k in [0,1]]
    assert max(err)<3e-7
    return list(zip(xs[0],xs[3],*ys[:3],strict=True)),err


def tok(t):
    # mteval-13a punctuation rules for these already lowercased input files.
    assert not any(e in t for e in ["<skipped>","&gt;","&lt;","&amp;","&quot;"])
    t = " "+t+" "
    t = re.sub(r'([\x7b-\x7e\x5b-\x60\x20-\x26\x28-\x2b\x3a-\x40/])',r' \1 ',t)
    t = re.sub(r'([^0-9])([.,])',r'\1 \2 ',t)
    t = re.sub(r'([.,])([^0-9])',r' \1 \2',t)
    return " ".join(re.sub(r'([0-9])(-)',r'\1 \2 ',t).split())


def ed(x,y):
    x,y = x.split(),y.split()
    row = list(range(len(y)+1))
    for a in x:
        new = [row[0]+1]
        for j,b in enumerate(y):
            new.append(min(new[-1]+1,row[j+1]+1,row[j]+int(a!=b)))
        row = new
    return row[-1]


def ranks(seq):
    counts = Counter(seq)
    offset,by_value = 0,{}
    for k,n in sorted(counts.items()):
        by_value[k] = offset+(n+1)/2
        offset += n
    return [by_value[x] for x in seq]


def spearman(x,y):
    return round(statistics.correlation(ranks(x),ranks(y)),8)


def bounds(v,n=350):
    w = sorted(v)
    return [round(avg(a),8) for a in [w,w[:n],w[-n:]]]


def main(pdf,z1,java,mode=""):
    assert mode in ("","--csv")
    fig,errors = figures(pdf)
    raw = archive(z1,FIRST)
    data = {k:raw[name].decode().splitlines() for k,name in CAND.items()}
    assert all(len(v)==359 for v in data.values())
    src = data['norm']
    refs = list(zip(*(data[f"r{i}"] for i in range(8)),strict=True))
    with TemporaryDirectory() as folder:
        java_rows = run_java(Path(folder),java,raw)
    results = {"pdf":PDF,"first":FIRST,"joshua":JAVA,"plot_points":len(fig),
               "max_figure2_vs_figure3_error":errors}
    normrefs = [[tok(v) for v in rs] for rs in refs]
    scores = {}
    for k in TESTS:
        for j,(x,y,rs,ja) in enumerate(zip(src,data[k],refs,java_rows[CAND[k]],strict=True)):
            scores[k,j] = dict(java=ja,
                               bleu=bleu(tok(y),normrefs[j])[0],raw_bleu=bleu(y,rs)[0])
    letters={re.sub('[^a-z]','',x.lower()) for x in src}
    results["bleu_mean_low350_high350"]={k:bounds([100*scores[k,i]["bleu"] for i in range(359)])
                                        for k in TESTS}
    edits=[ed(x,y) for x,y in zip(src,data['bleu'],strict=True)]
    results["bleu30it"]={"unchanged":edits.count(0),"edits_mean_low350_high350":bounds(edits),
        "same_letters_as_any_source":sum(re.sub('[^a-z]','',y.lower()) in letters for y in data["bleu"])}
    RUNS = ("java",)
    # A joint match uses only scores, with no access to system labels in the PDF.
    def bins(m,ks=MODELS,b="bleu"):
        lookup = defaultdict(list)
        for pair,v in scores.items():
            if pair[0] in ks:
                lookup[round(v[m],5),round(v[b],4)].append(pair)
        return lookup
    def matches(lookup):
        return [lookup[x,y] for x,y,*_ in fig]
    links = matches(bins("java"))
    assert all(len(set(j for k,j in h))==1 for h in links)
    rows = [h[0][1] for h in links]
    bidx = [i for i,h in enumerate(links) if any(k=="bleu" for k,j in h)]
    expanded = matches(bins("java",TESTS))
    assert all(len(expanded[i])==1 for i in bidx)
    assert len(set(rows[i] for i in bidx))==len(bidx)==len(set(rows))==93
    assert len({(k,j) for h in links for k,j in h})==372
    # Directly compare multisets, retaining repeated points.
    pool = Counter((round(scores[k,j]["java"],5),round(scores[k,j]["bleu"],4))
                   for j in set(rows) for k in MODELS
                   if all(data[k][j]!=data[h][j] for h in MODELS[:MODELS.index(k)]))
    assert pool==Counter((x,y) for x,y,*_ in fig)
    assert len(links)==len(fig)
    # Placebo: shift BLEU by one, two, ... positions against the plotted SARI.
    lookup = set(bins("java"))
    placebo = [sum((x,fig[(i+shift)%len(fig)][1]) in lookup
                   for i,(x,*_) in enumerate(fig)) for shift in range(1,len(fig))]
    results["joint"] = {
        "n_matches":{m:sum(bool(h) for h in matches(bins(m))) for m in RUNS},
        "no_extra_bleu_tokenization":sum(bool(h) for h in matches(bins("java",b="raw_bleu"))),
        "multiplicity":dict(Counter(map(len,links))),
        "exact_shared_text":sum(len(h)>1 and len({data[k][j] for k,j in h})==1 for h in links),
        "ambiguous_text_markers_1based":[i+1 for i,h in enumerate(links)
                                       if len({data[k][j] for k,j in h})>1],
        "joint_pairs_distinct":len(pool),"source_rows":len(set(rows)),
        "first100_omissions":sorted(set(range(1,101))-{j+1 for j in rows}),
        "last_row":max(rows)+1,"bleu_unique_even_with_two_baselines":len(bidx),
        "placebo_min_median_max":[min(placebo),statistics.median(placebo),max(placebo)]}
    # Confirm all scoring variants are single-valued for ambiguous assignments.
    for h in links:
        for m in RUNS:
            assert len({round(scores[pair][m],5) for pair in h})==1
    def corr(idx):
        ratings = [[fig[i][j] for i in idx] for j in [2,3,4]]
        variants = {"fig_sari":[fig[i][0] for i in idx], "fig_bleu":[fig[i][1] for i in idx],
                    **{m:[round(scores[links[i][0]][m],5) for i in idx] for m in RUNS}}
        return {"n":len(idx),**{k:[spearman(val,col) for col in ratings] for k,val in variants.items()}}
    results["rho_grammar_meaning_simplicity"] = {
        "all":corr(range(len(fig))),
        "without_bleu30it":corr([i for i in range(len(fig)) if i not in bidx]),
        "bleu30it_alone":corr(bidx),
        "unique_only":corr([i for i,h in enumerate(links) if len(h)==1])}
    # Equal-size sensitivity check. Remove all matched points of a system,
    # including the points it shares with other systems. At source 19 evaluate
    # both assignments of two tied markers to two different texts.
    loo = {}
    for k in MODELS:
        keep = [i for i,h in enumerate(links) if not any(a==k for a,j in h)]
        ties = [i for i,h in enumerate(links) if len({data[a][j] for a,j in h})>1
                and any(a==k for a,j in h)]
        cases = [sorted(keep+[i]) for i in ties] if ties else [keep]
        assert all(len(idx)==269 for idx in cases)
        loo[k] = [corr(idx)["fig_sari"] for idx in cases]
    results["leave_93_out_sari_rho"] = loo
    results["bleu30it_plot_means_sari_bleu_grammar_meaning_simplicity"] = [
        avg(fig[i][j] for i in bidx) for j in range(5)]
    results["bleu30it_perfect_meaning_count"] = sum(fig[i][3]==4 for i in bidx)
    results["bleu30it_positive_simplicity_count"] = sum(fig[i][4]>0 for i in bidx)
    results["largest_bleu_for_93"] = max(fig[i][1] for i in bidx)
    # Test replacing one file by the copy baseline and re-matching from scratch.
    without = matches(bins("java",("norm","moses","sari","glbleu")))
    # Count variation under simple punctuation removal and fixed-system controls.
    assert all(len(links[i])==1 and not without[i] for i in bidx)
    results["points_match_if_replace_bleu_by_copy"] = sum(bool(h) for h in without)
    # Compare pairs of distinct plotted markers for the same source. Exclude ties.
    groups=defaultdict(list)
    for i,j in enumerate(rows):
        groups[j].append(i)
    results["within_source"]={}
    for with_bleu in (True,False):
        pairs=[(i,j) for inds in groups.values() for i,j in combinations(inds,2)
               if ((i in bidx) or (j in bidx))==with_bleu]
        out={"total":len(pairs)}
        for d,key in enumerate(["grammar","meaning","simplicity"],2):
            products=[(fig[i][0]-fig[j][0])*(fig[i][d]-fig[j][d]) for i,j in pairs]
            out[key]={"agree":sum(p>0 for p in products),"non_ties":sum(p!=0 for p in products)}
        results["within_source"]["with_bleu" if with_bleu else "others"]=out
    if mode:
        w=csv.writer(sys.stdout,lineterminator="\n")
        w.writerow(["marker_1based","source_row_1based","matches","same_candidate_text",
                    "BLEU_recomputed","Java_SARI","copy_BLEU","copy_Java_SARI"])
        for i,h in enumerate(links):
            v = scores[h[0]]
            base = scores["norm",rows[i]]
            w.writerow([i+1,rows[i]+1,"|".join(k for k,j in h),
                        int(len({data[k][j] for k,j in h})==1),
                        *[f"{val:.9f}" for val in (v["bleu"],v["java"],
                                                   base["bleu"],base["java"])]])
    else:
        print(json.dumps(results,sort_keys=True,indent=2))


if __name__=="__main__":
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit(__doc__)
    main(*map(Path,sys.argv[1:4]),*sys.argv[4:])
