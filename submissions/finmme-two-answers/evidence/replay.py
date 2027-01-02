"""Re-score the choices printed in FinMME figures 11 and 12, not new model calls.
Python 3.12.14, pandas 3.0.1, numpy 2.3.5, openpyxl 3.1.5.
Supply the original May and June eval.py files as --may and --june.
Only the named definitions from the byte-matched snapshots are executed.
"""
import argparse
import ast
import contextlib
import gc
import hashlib
import io
import itertools
import json
import os
import platform
import re
import tempfile
from fractions import Fraction as F
from pathlib import Path
from typing import Dict

import numpy as np
import openpyxl
import pandas as pd

MAY = "87835ca662ad9da1b7d7302a82352ed4bfd9294d6de0656d9cab4099ddf93cb4"
JUNE = "7e49147c85f5677358681c7b643c0f8ca0498133f393e72c164006c684b6cfce"
# Only the option identifiers published in the ACL paper. No text or images.
TRIALS = [(10481, "BC", "ABC"), (5451, "ACD", "ACD")]


def load(code, digest):
    src = code.read_bytes()
    if hashlib.sha256(src).hexdigest() != digest:
        raise ValueError("Get the pinned raw eval.py with its original line endings")
    names = {"extract_result", "normalize_response", "check_answer"}
    if digest == JUNE:
        names.update({"process_single_item", "main", "calculate_finscore"})
    defs = [d for d in ast.parse(src).body if isinstance(d, ast.FunctionDef) and d.name in names]
    assert len(defs) == len(names)
    scope = dict(pd=pd, re=re, Dict=Dict, gc=gc, os=os)
    exec(compile(ast.Module(body=defs, type_ignores=[]), "eval.py", "exec"), scope)
    return scope


def paper(key, answer, denominator=4):
    assert answer and len(set(answer)) == len(answer)
    wrong = F(len(set(answer)-set(key)), len(answer))
    right = F(len(set(key)&set(answer)), denominator)
    return max(F(0), right-wrong), wrong


def fmt(answer):
    return "Answer: " + ",".join(answer)


def score_rows(rows, norm=False):
    # One domain or two singleton domains give the same mean for two rows.
    z = [paper(k, a, len(k) if norm else 4) for _, k, a in rows]
    raw, frac_wrong = zip(*z)
    f = sum(raw) / len(rows)
    ph = sum(frac_wrong) / len(rows)
    final = f*(1-ph)
    return dict(raw=list(map(str,raw)), fractions_wrong=list(map(str,frac_wrong)),
                F=str(f), PH=str(ph), FinScore=str(final), decimal=float(final))


class Serial:
    """No multiprocessing: execute the upstream row handler in input order."""
    def __init__(self, processes):
        self.processes = processes

    def __enter__(self):
        return self

    def imap_unordered(self, fn, items):
        return map(fn,items)

    def __exit__(self, *exc):
        return False


def execute(env, rows, domains=None):
    # Minimal fixtures feed actual choices into the original scoring path.
    data=[]
    for j,(idx, key, ans) in enumerate(rows):
        row = dict(idx=idx, image=None, question_text=str(idx),
                   question_type="multiple_choice", answer=key, options="A B C D")
        if domains is not None:
            row["knowledge_domain"] = domains[j]
        data.append(row)
    answers = {str(k):fmt(a) for k,_,a in rows}
    env.update(model="test", api_key=None, base_url=None, Pool=Serial,
               OpenAI=lambda **kw:None, tqdm=lambda it, **kw:it,
               get_model_response=lambda **kw:answers[kw["question"]],
               load_dataset_streaming=lambda *args:iter(data))
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path.cwd()
        try:
            os.chdir(tmp)
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                env["main"](num_processes=1)
            x=pd.read_excel("eval_hf_test.xlsx").set_index("idx")
        finally:
            os.chdir(wd)
    log=output.getvalue()
    fin=re.search(r"FinScore: ([\d.]+)", log)
    assert fin
    ok=[bool(x.at[k,"correct_or_not"]) for k,_,_ in rows]
    assert ok==[set(g)==set(a) for _,g,a in rows]
    assert all(x.at[k,"pred_answer"]==",".join(a) for k,_,a in rows)
    return {"correct":ok,"printed":fin[1],"aggregate_lines":log.splitlines()[-5:]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--may",type=Path,required=True)
    p.add_argument("--june",type=Path,required=True)
    p.add_argument("--out",type=Path,default=Path("replay.json"))
    a=p.parse_args()
    old,new=load(a.may,MAY),load(a.june,JUNE)
    res=dict(python=platform.python_version(),pandas=pd.__version__,numpy=np.__version__,
             openpyxl=openpyxl.__version__,sha256=[MAY,JUNE],inputs=TRIALS)
    res["paper"]=score_rows(TRIALS)
    res["alternative_n_is_key_size"]=score_rows(TRIALS,True)
    assert res["paper"]["FinScore"]=="55/144"
    assert res["alternative_n_is_key_size"]["FinScore"]=="25/36"
    res["june_no_domain"]=execute(new,TRIALS)
    res["june_two_domains"]=execute(new,TRIALS,["one","two"])
    assert res["june_no_domain"]==res["june_two_domains"]
    assert res["june_no_domain"]["printed"]=="0.25"
    assert res["june_no_domain"]["correct"]==[False,True]
    # A wrong-only response and a full-key response where every option is correct.
    ctrl=[(0,"BC","AD"),(1,"ABCD","ABCD")]
    res["controls"]=dict(inputs=ctrl,paper=score_rows(ctrl),june=execute(new,ctrl))
    assert res["controls"]["paper"]["FinScore"]=="1/4"
    assert res["controls"]["june"]["printed"]=="0.25"
    # Exhaustive test for each published key. Nonempty, unique letters, no spaces.
    scans=[]
    for idx,key,actual in TRIALS:
        changed=[]
        for n in range(1,5):
            for d in itertools.combinations("ABCD",n):
                ans="".join(d)
                row=dict(question_type="multiple_choice",answer=key)
                answers=[s["check_answer"](row,t)[0] for s in [old,new]
                         for t in [fmt(ans),"Answer: "+ans]]
                assert answers==[set(key)==set(ans)]*4
                if paper(key,ans)[0] != int(answers[0]):
                    changed.append(ans)
        assert actual in changed
        scans.append(dict(id=idx,key=key,nonempty=15,disagree=changed,
                          may_june_exact_match_consistent=True))
    res["enumeration"]=scans
    # Paired omission test distinguishes 'wrong selection' from 'not exact'.
    omit=[(0,"BC","B"),(1,"ACD","ACD")]
    res["omission"]=dict(inputs=omit,paper=score_rows(omit),june=execute(new,omit))
    assert res["omission"]["paper"]["PH"]=="0"
    assert res["omission"]["june"]["printed"]=="0.25"
    a.out.write_bytes((json.dumps(res,indent=2)+"\n").encode("utf8"))
    print("Paper",res["paper"],"code",res["june_no_domain"],"enumeration",scans)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    main()

