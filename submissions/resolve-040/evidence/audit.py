#!/usr/bin/env python3
"""PIR-2026-000040: compare loose per-instruction versus common variants.
Original code MITNC-1.0; output statistics CC BY 4.0.
Third-party sources are read at a fixed revision, not redistributed.
"""
import argparse,ast,dataclasses,hashlib,importlib.metadata,json,pathlib,random,sys,types,urllib.request
from typing import Dict,Optional,Sequence,Union
from langdetect import DetectorFactory
REV="b7f222394aeb06af2f8f8511b910bf8a413f9339"
HASHES={'data/input_data.jsonl': '86ea91641ee9e6b891330f3f019e82c481abddbdea5945106df1dfe59757fbc2', 'data/input_response_data_gpt4_20231107_145030.jsonl': '0cff1d1469b774e80296bee20ca696894df35f3c6d6539f2c886d67c07599dcb', 'instructions.py': '81a1896440b672465bb9c912ea8acdad8390d3b488e48de4e4fa38a1ee43177c', 'instructions_registry.py': '5e09fc0fd1b030fdbf5b91c1c4550b56515d8b106f1b9058ccc8bf9acb648715', 'instructions_util.py': '82bb3339329bd4c5e9f173ceb3889619129c9f7e8ec7261d97c8bbf90b2f31c4', 'evaluation_main.py': 'c4dcf96b3bf88035966866b90e3d54ce25c547b074c6c5df54dc5991a850145b'}

def variants(s):
    lines=s.split("\n")
    first="\n".join(lines[1:]).strip()
    last="\n".join(lines[:-1]).strip()
    both="\n".join(lines[1:-1]).strip()
    return [s,s.replace("*",""),first,last,both,first.replace("*",""),last.replace("*",""),both.replace("*","")]

def main():
    if not __debug__:
        raise RuntimeError("Keep Python assertions enabled to compare all 541 cases")
    ap=argparse.ArgumentParser()
    ap.add_argument("--local",type=pathlib.Path,help="research directory containing upstream.json")
    args=ap.parse_args()
    if args.local: bundle=json.loads((args.local/"upstream.json").read_text())
    source={}
    for name,digest in HASHES.items():
        raw=bundle[name].encode() if args.local else urllib.request.urlopen(f"https://raw.githubusercontent.com/google-research/google-research/{REV}/instruction_following_eval/{name}",timeout=90).read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Unexpected source digest: " + name)
        source[name]=raw.decode()
    # The pinned imports were reviewed: checkers/utilities only; no I/O calls.
    # The command-line entry, flags, readers and writers are never executed.
    pkg=types.ModuleType("instruction_following_eval");pkg.__path__=[]
    sys.modules[pkg.__name__]=pkg
    for name in ["instructions_util","instructions","instructions_registry"]:
        module=types.ModuleType("instruction_following_eval."+name)
        sys.modules[module.__name__]=module;setattr(pkg,name,module)
        exec(compile(source[name+".py"],name+".py","exec"),module.__dict__)
    registry=sys.modules["instruction_following_eval.instructions_registry"].INSTRUCTION_DICT
    tree=ast.parse(source["evaluation_main.py"])
    selected=[n for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef)) and n.name in ["InputExample","OutputExample","test_instruction_following_strict","test_instruction_following_loose"]]
    ns={"dataclasses":dataclasses,"Dict":Dict,"Optional":Optional,"Union":Union,"instructions_registry":sys.modules["instruction_following_eval.instructions_registry"],"__name__":__name__}
    exec(compile(ast.Module(body=selected,type_ignores=[]),"evaluation_main.py","exec"),ns)
    qs=[json.loads(s) for s in source["data/input_data.jsonl"].splitlines()]
    rs=[json.loads(s) for s in source["data/input_response_data_gpt4_20231107_145030.jsonl"].splitlines()]
    answers={r["prompt"]:r["response"] for r in rs}
    assert len(qs)==len(rs)==len(answers)==len({q["prompt"] for q in qs})==541
    assert set(answers)=={q["prompt"] for q in qs}
    DetectorFactory.seed=0
    originals={}
    for mode in ["strict","loose"]:
        random.seed(0)
        originals[mode]={q["key"]:ns["test_instruction_following_"+mode](ns["InputExample"](**q),answers).follow_all_instructions for q in qs}
    random.seed(0)
    rows=[]
    conflict={1627,3369,3371,3718,374}
    for q in qs:
        checks=[];vv=variants(answers[q["prompt"]])
        for kind,kwargs in zip(q["instruction_id_list"],q["kwargs"]):
            obj=registry[kind](kind);obj.build_description(**kwargs)
            params=obj.get_instruction_args()
            if params and "prompt" in params:obj.build_description(prompt=q["prompt"])
            checks.append([bool(v.strip()) and bool(obj.check_following(v)) for v in vv])
        loose=all(any(check) for check in checks)
        common=any(all(check[j] for check in checks) for j in range(8))
        assert originals["strict"][q["key"]]==all(check[0] for check in checks)
        assert originals["loose"][q["key"]]==loose
        rows.append({"key":q["key"],"repeat":"combination:repeat_prompt" in q["instruction_id_list"],"conflict":q["key"] in conflict,"strict":originals["strict"][q["key"]],"loose":loose,"common":common,"instruction_ids":q["instruction_id_list"],"variant_bits":["".join("1" if x else "0" for x in check) for check in checks]})
    summary={}
    for label,subset in [("all",rows),("conflict",[r for r in rows if r["conflict"]]),("rest",[r for r in rows if not r["conflict"]]),("repeat_nonconflict",[r for r in rows if r["repeat"] and not r["conflict"]]),("nonrepeat",[r for r in rows if not r["repeat"]]),("exclude_random_letter",[r for r in rows if r["key"] not in {1122,1129}])]:
        summary[label]={"n":len(subset),**{k:sum(r[k] for r in subset) for k in ["strict","loose","common"]},"changed_keys":[r["key"] for r in subset if r["loose"]!=r["common"]]}
    print(json.dumps({"revision":REV,"python":sys.version.split()[0],"packages":{n:importlib.metadata.version(n) for n in ["absl-py","immutabledict","nltk","langdetect"]},"random_seed":0,"language_seed":0,"summary":summary,"changed_rows":[r for r in rows if r["loose"]!=r["common"]]},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
