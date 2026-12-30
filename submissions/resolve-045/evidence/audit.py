#!/usr/bin/env python3
"""PIR-2026-000045: same four summary scores, different item decisions.
Original code MITNC-1.0; output statistics CC BY 4.0.
Third-party sources are read at a fixed revision, not redistributed.
"""
import argparse,ast,dataclasses,hashlib,json,pathlib,random,sys,types,urllib.request
from typing import Dict,Optional,Sequence,Union
from langdetect import DetectorFactory
REV="b7f222394aeb06af2f8f8511b910bf8a413f9339"
HASHES={'data/input_data.jsonl': '86ea91641ee9e6b891330f3f019e82c481abddbdea5945106df1dfe59757fbc2', 'data/input_response_data_gpt4_20231107_145030.jsonl': '0cff1d1469b774e80296bee20ca696894df35f3c6d6539f2c886d67c07599dcb', 'instructions.py': '81a1896440b672465bb9c912ea8acdad8390d3b488e48de4e4fa38a1ee43177c', 'instructions_registry.py': '5e09fc0fd1b030fdbf5b91c1c4550b56515d8b106f1b9058ccc8bf9acb648715', 'instructions_util.py': '82bb3339329bd4c5e9f173ceb3889619129c9f7e8ec7261d97c8bbf90b2f31c4', 'evaluation_main.py': 'c4dcf96b3bf88035966866b90e3d54ce25c547b074c6c5df54dc5991a850145b'}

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
    base = registry["keywords:letter_frequency"]
    class Literal(base):
        def build_description(self, **kw):
            desc = super().build_description(**kw)
            if kw.get("letter") in ("#", "!"):
                # Keep the historical random draw, but count the supplied symbol.
                self._letter = kw["letter"]
            return desc

    targets = {1122, 1129}
    assert sum(len(q["instruction_id_list"]) for q in qs) == 834
    print_counts = [76.89, 83.57, 79.30, 85.37]
    records, all_flags = [], []
    for seed, literal in [(51,False), (97,False), (51,True), (97,True)]:
        registry["keywords:letter_frequency"] = Literal if literal else base
        random.seed(seed)
        counts, decisions, flags = [], {}, {}
        for mode in ("strict","loose"):
            # Preserve the CLI evaluation order, with no reseed in between.
            scored = {q["key"]:ns["test_instruction_following_"+mode](
                      ns["InputExample"](**q),answers) for q in qs}
            counts.extend([sum(x.follow_all_instructions for x in scored.values()),
                           sum(sum(x.follow_instruction_list) for x in scored.values())])
            flags[mode] = {i:r.follow_instruction_list for i,r in scored.items()}
            decisions[mode] = {i:flags[mode][i] for i in sorted(targets)}
        percentages = [round(100*n/total,2) for n,total in zip(counts,(541,834,541,834))]
        if not literal and percentages != print_counts:
            raise ValueError("Did not reproduce the four rounded scores")
        for i in scored.keys() - targets:
            if all_flags:
                assert all(flags[m][i]==all_flags[0][m][i] for m in ("strict","loose"))
        all_flags.append(flags)
        records.append({"seed":seed,"literal":literal,"counts":counts,
                        "percentages":percentages,"two_rows":decisions,
                        "strict_pass_loose_fail":[i for i in scored if all(flags["strict"][i])
                                                  and not all(flags["loose"][i])]})
    assert all_flags[2] == all_flags[3]
    assert [i for i in all_flags[0]["strict"] if all_flags[0]["strict"][i] !=
            all_flags[1]["strict"][i]] == [1122,1129]
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
