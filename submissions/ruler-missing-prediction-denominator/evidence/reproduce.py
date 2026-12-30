#!/usr/bin/env python3
"""RULER minimal regression; run with three pinned checkouts, no keys/model/network.
Uses original runner/evaluator files, original Gemini response conversion extracted
from its AST, and deterministic mock external services. All samples are synthetic.
Dependencies: pandas, pyyaml. Nemo JSONL IO and unused nltk/tqdm are lightweight
test adapters. No real API outcomes or original paper results are asserted.
"""
import argparse, ast, contextlib, csv, io, json, re, runpy, subprocess, sys, tempfile, traceback, types
from pathlib import Path
from types import SimpleNamespace as NS

OLD = "4f6507ee054935417007791211b1f33e2fa2ab68"
NEW = "db43f92ff634bbce1c33d1fb15858aec4bba509a"
AUG = "dbc6a83c2f60d034dfaab8e7af42dde1a5d2e3dc"
TASK = "niah_single_1"
INPUT = [{"index":0,"input":"The magic number for alpha is 1234567. What is alpha's magic number?","outputs":["1234567"],"others":{}},
         {"index":1,"input":"The magic number for beta is 7654321. What is beta's magic number?","outputs":["7654321"],"others":{}}]

def read_manifest(p):
    return [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()]

def write_manifest(p, rows):
    Path(p).write_text("".join(json.dumps(x)+"\n" for x in rows))

def adapters():
    for name in ["nemo", "nemo.collections", "nemo.collections.asr", "nemo.collections.asr.parts", "nemo.collections.asr.parts.utils",
                 "nemo.collections.asr.parts.utils.manifest_utils", "tqdm", "nltk"]:
        sys.modules[name] = types.ModuleType(name)
    mod = sys.modules["nemo.collections.asr.parts.utils.manifest_utils"]
    mod.read_manifest, mod.write_manifest = read_manifest, write_manifest
    sys.modules["tqdm"].tqdm = lambda it, **kwargs: it
    # The evaluator looks for punkt at import but does not use it for NIAH.
    sys.modules["nltk"].data = NS(find=lambda _: True)
    sys.modules["nltk"].download = lambda *a,**k: False

def original_gemini_conversion(repo):
    path = repo / "scripts/pred/client_wrappers.py"
    tree = ast.parse(path.read_text(), filename=str(path))
    cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name=="GeminiClient")
    method = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name=="__call__")
    ns = {"traceback": traceback}
    exec(compile(ast.Module(body=[method],type_ignores=[]), str(path), "exec"), ns)
    return ns["__call__"]

def fake_client(repo, mode):
    convert = original_gemini_conversion(repo)
    class FakeGemini:
        # Only initialization and actual network response are substituted.
        __call__ = convert
        def __init__(self, **kwargs):
            self.model = NS(count_tokens=lambda prompt: NS(total_tokens=10))
            self.max_input_length=1048576
            self.config=None
        def _send_request(self, request):
            if "alpha" in request["prompt"]: t="1234567"
            elif mode=="missing": return NS(candidates=[])
            elif mode=="blank": t=""
            elif mode=="correct": t="7654321"
            else: t="0000000"
            return NS(candidates=[NS(content=NS(parts=[NS(text=t)]))])
        def process_batch(self, prompts):
            # Added only in test adapter to exercise runner interface. The
            # actual Gemini client in these revisions does not define this.
            if mode=="short_batch": return [self.__call__(prompts[0])]
            return [self.__call__(prompt) for prompt in prompts]
    mod=types.ModuleType("client_wrappers"); mod.GeminiClient=FakeGemini
    sys.modules["client_wrappers"]=mod

def run_script(repo, relative, options):
    path = repo / relative
    old_argv, old_path = sys.argv[:], sys.path[:]
    sys.argv=[str(path),*options]
    sys.path.insert(0,str(path.parent))
    try:
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
            runpy.run_path(str(path),run_name="__main__")
        return o.getvalue(),e.getvalue()
    finally:
        sys.argv,sys.path=old_argv,old_path

def pred(repo, root, mode, batch=False):
    fake_client(repo,mode)
    return run_script(repo,"scripts/pred/call_api.py",["--data_dir",str(root/"data"),"--save_dir",str(root/"pred"),
            "--task",TASK,"--benchmark","synthetic","--server_type","gemini","--model_name_or_path","gemini-1.5-pro-latest",*(["--batch_size","2"] if batch else [])])

def score(repo, root):
    _,err=run_script(repo,"scripts/eval/evaluate.py",["--data_dir",str(root/"pred"),"--benchmark","synthetic"])
    with (root/"pred"/f"summary-{TASK}.csv").open() as fp:
        rows=list(csv.reader(fp))
    pairs={r[0]:r[1] for r in rows if len(r)>=2}
    records=read_manifest(root/"pred"/f"{TASK}.jsonl")
    indices=[r["index"] for r in records]
    m={r["index"]:r["pred"] for r in records}
    # Independent fixed-intention metric for these single-reference examples:
    # all intended IDs, no candidate treated as zero if it is not retried.
    hits=sum(m.get(x["index"],"").lower().find(x["outputs"][0].lower())>=0 for x in INPUT)
    return {"score":float(pairs["Score"]),"nulls":pairs["Nulls"],"rows":len(records),"indices":indices,
            "preds":[m.get(i,None) for i in [0,1]],"fixed_N_score":100*hits/len(INPUT)}

def prepare(root):
    (root/"data"/TASK).mkdir(parents=True, exist_ok=True)
    (root/"pred").mkdir(parents=True, exist_ok=True)
    write_manifest(root/"data"/TASK/"validation.jsonl",INPUT)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("old_repo",type=Path);p.add_argument("new_repo",type=Path);p.add_argument("aug_repo",type=Path)
    a=p.parse_args(); old=a.old_repo.resolve(); new=a.new_repo.resolve();aug=a.aug_repo.resolve()
    for repo, expected in [(old,OLD),(new,NEW),(aug,AUG)]:
        head=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
        assert head==expected,(head,expected)
        # Source files should be unchanged against pinned Git commit.
        subprocess.run(["git","-C",str(repo),"diff","--exit-code","HEAD","--","scripts/eval","scripts/pred","scripts/synthetic.yaml"],
                       check=True,stdout=subprocess.DEVNULL)
    adapters()
    import pandas,yaml
    print(json.dumps({"python":sys.version.split()[0],"pandas":pandas.__version__,"pyyaml":yaml.__version__,"old":OLD,"new":NEW,"aug":AUG,"task":TASK, "samples":INPUT},ensure_ascii=False))
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        tests=[("correct",100,2,"0/2",100),("wrong",50,2,"0/2",50),("blank",50,2,"1/2",50),("missing",100,1,"0/1",50)]
        for mode, expected,n,nulls,fixed in tests:
            root=base/mode;prepare(root)
            _,err=pred(old,root,mode)
            r=score(old,root)
            assert (r["score"],r["rows"],r["nulls"],r["fixed_N_score"])==(expected,n,nulls,fixed),(mode,r)
            if mode=="missing": assert "IndexError" in err
            print(json.dumps({"version":"2024","case":mode,"old_gemini_response_adapter_called":True,"mock_candidate_absent":mode=="missing",**r},ensure_ascii=False))
            # Same actual saved prediction files, new evaluation only (no current inference claims).
            rnew=score(new,root)
            assert rnew==r,(mode,rnew,r)
            print(json.dumps({"version":"2026","case":"evaluate_"+mode,**rnew},ensure_ascii=False))
            if mode=="missing":
                # Existing runner resumes by index. A wrong response on retry restores denominator.
                pred(old,root,"wrong")
                rerun=score(old,root)
                assert rerun["score"]==50 and rerun["rows"]==2
                print(json.dumps({"version":"2024","case":"resume_missing_then_wrong",**rerun},ensure_ascii=False))
        # August paper-date and current code: preserve an empty text entry
        # if the backend provides one response envelope per input; truncate on
        # fewer envelopes. These are explicit stubbed runner-interface checks,
        # not actual Gemini transport tests.
        for key,repo in [("2024-Aug",aug),("2026-Nov",new)]:
            for mode,expected,n,nulls in [("correct",100,2,"0/2"),("missing",50,2,"1/2"),("short_batch",100,1,"0/1")]:
                root=base/(key+"-"+mode);prepare(root)
                _,err=pred(repo,root,mode,batch=True)
                result=score(repo,root)
                assert (result["score"],result["rows"],result["nulls"])==(expected,n,nulls), (mode,result)
                print(json.dumps({"version":key,"case":"mock_batch_"+mode,"synthetic_process_batch_adapter":True,**result},ensure_ascii=False))
    print("PASS: all expected scores, counts, null indicators and retry checks matched.")

if __name__=="__main__":
    main()
