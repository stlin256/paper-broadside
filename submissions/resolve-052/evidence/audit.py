#!/usr/bin/env python3
"""PIR-2026-000052: minimum nonempty-body sensitivity; stdlib only.
Original code/documentation MITNC-1.0; output statistics CC BY 4.0.
"""
import argparse,hashlib,json,pathlib,urllib.request
GOOGLE_REV="b7f222394aeb06af2f8f8511b910bf8a413f9339"
SMCS_REV="7183ed825b7b5d8307eefa39c3613ecf7b155c0f"
INPUTS = {'data/input_data.jsonl': '86ea91641ee9e6b891330f3f019e82c481abddbdea5945106df1dfe59757fbc2', 'data/input_response_data_gpt4_20231107_145030.jsonl': '0cff1d1469b774e80296bee20ca696894df35f3c6d6539f2c886d67c07599dcb'}
MANIFEST = {'cache_8k/IFEval/result/single_agent_8k/EXAONE-Deep-32B/eval_results_strict.jsonl': '91986b5d710290cc7180ddddf9356093e350364a8c9621e28dbb3c1c95172178', 'cache_8k/IFEval/result/single_agent_8k/GLM-Z1-32B-0414/eval_results_strict.jsonl': '4dde6b6a3881681780f62a26c5f3e7541c42b9dba8c0f16b200dbda41f880117', 'cache_8k/IFEval/result/single_agent_8k/HuatuoGPT-o1-72B/eval_results_strict.jsonl': '2a633f8536abfaf2367782d4d0e0ed1531f5f14a68df1ef83d7325f1c70f3ff5', 'cache_8k/IFEval/result/single_agent_8k/Llama-3_3-Nemotron-Super-49B-v1/eval_results_strict.jsonl': 'ae57280cba96ebdc087195215f46c3c5db742bb9d2ac08d82cbe865b2c22561b', 'cache_8k/IFEval/result/single_agent_8k/Meta-Llama-3.3-70B-Instruct/eval_results_strict.jsonl': 'e0422f1255c6fa320089bdca955fa5715245d9cf08d89cde41801aff6f36e97f', 'cache_8k/IFEval/result/single_agent_8k/QwQ-32B/eval_results_strict.jsonl': 'dde5378a3cdf4a3ede248dd774575ae3286846075f3b6ac567a797d41821c600', 'cache_8k/IFEval/result/single_agent_8k/Qwen2.5-32b-Instruct/eval_results_strict.jsonl': 'e884579aa82c73622cf7c4b53e5f0c64ee6747b3d4491a9429217b12d59b5e51', 'cache_8k/IFEval/result/single_agent_8k/Qwen2.5-72b-Instruct/eval_results_strict.jsonl': '6187e90b1f23c7f66e36f906dc50371e9cb9220f3ceeb4020a6861cefcec8411', 'cache_8k/IFEval/result/single_agent_8k/Qwen2.5-Coder-32b-Instruct/eval_results_strict.jsonl': 'f7ca01e086682268be4d41711863faccf5db83e4c769b10d466f94b7d3ee5bb3', 'cache_8k/IFEval/result/single_agent_8k/Qwen3-32B/eval_results_strict.jsonl': 'c5f71070e5ffca9e64b43fc30d8afa19f7efad00ad74de31f4dccaf23c9fd0c5', 'cache_8k/IFEval/result/single_agent_8k/R1-distill-llama32b/eval_results_strict.jsonl': '6efd37f61838a748b4b14e828980f91f88865342cafc6c56a26eae7e7ddba657', 'cache_8k/IFEval/result/single_agent_8k/R1-distill-llama70b/eval_results_strict.jsonl': 'b9466f3901b04337a13ece549a06e45d7a4115f5a6efa9f7fbfaeb0b673d71e3', 'cache_8k/IFEval/result/single_agent_8k/TeleChat2-35B-32K/eval_results_strict.jsonl': '93b5bef053633b803a26505bc6da5347b653604e6e5ef86298c1e33946a24007', 'cache_8k/IFEval/result/single_agent_8k/claude-3.5/eval_results_strict.jsonl': 'd1196adcf5a89f40c8620e03469e22c49d2292d58f22f7be4a6bafc2d0ded4eb', 'cache_8k/IFEval/result/single_agent_8k/claude-3.7/eval_results_strict.jsonl': '7cea9d9a834ddb6f6827119ced9bb7ad0bb0abed8367de864ce6053eb10f33f5', 'cache_8k/IFEval/result/single_agent_8k/gemma_3_27b_it/eval_results_strict.jsonl': 'dd5080b997638d8f05d2ccf486006ce493512e3332de6df0c3cbcbf45b4a5fd5', 'cache_8k/IFEval/result/single_agent_8k/gpt-4.1/eval_results_strict.jsonl': 'a648ca9353f9728b7f70be226ad5935bccfc1a502676761f313fa506ecdec228', 'cache_8k/IFEval/result/single_agent_8k/gpt-4o/eval_results_strict.jsonl': '4630a4e64900130165fded6f6f451dda57e4cc836f004c5d8bd6042f8199a14d', 'cache_8k/IFEval/result/single_agent_8k/internlm2_5-20b-chat/eval_results_strict.jsonl': '74f0ee8b49475bb76f89d62084cc04aab3116b6e015411e7b757ae169917e5b3', 'cache_8k/IFEval/result/single_agent_8k/o3-mini/eval_results_strict.jsonl': 'd5f06ed4c5f7d8dcfb150177319eebfd84aaa3bed723d4ae195d8f1103d551c6'}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--local",type=pathlib.Path)
    args=ap.parse_args()
    if args.local:
        upstream=json.loads((args.local/"upstream.json").read_text())
        smcs=json.loads((args.local/"smcs.json").read_text())
        assert smcs["revision"]==SMCS_REV
    def read(kind,name,digest):
        if args.local:
            raw=(upstream[name] if kind=="google" else smcs["files"][name]).encode()
        else:
            base=f"https://raw.githubusercontent.com/google-research/google-research/{GOOGLE_REV}/instruction_following_eval/" if kind=="google" else f"https://huggingface.co/datasets/aisfuture/smcs_data/resolve/{SMCS_REV}/"
            raw=urllib.request.urlopen(base+name,timeout=90).read()
        assert hashlib.sha256(raw).hexdigest()==digest, name
        return [json.loads(s) for s in raw.decode().splitlines()]
    qs=read("google","data/input_data.jsonl",INPUTS["data/input_data.jsonl"])
    assert len(qs)==541 and len({q["prompt"] for q in qs})==541
    qm={q["prompt"]:q for q in qs}
    repeat_qs={q["key"]:q for q in qs if "combination:repeat_prompt" in q["instruction_id_list"]}
    assert len(repeat_qs)==41
    def details(q,response):
        j=q["instruction_id_list"].index("combination:repeat_prompt")
        p=q["kwargs"][j]["prompt_to_repeat"].strip().lower()
        v=response.strip().lower()
        old=bool(v) and v.startswith(p)
        new=old and bool(v[len(p):].strip())
        return j,old,new
    gpt4=read("google","data/input_response_data_gpt4_20231107_145030.jsonl",INPUTS["data/input_response_data_gpt4_20231107_145030.jsonl"])
    assert len(gpt4)==len({r["prompt"] for r in gpt4})==541
    missing_body=[]
    for r in gpt4:
        q=qm[r["prompt"]]
        if q["key"] not in repeat_qs: continue
        j,old,new=details(q,r["response"])
        if old and not new:
            assert len(q["instruction_id_list"])==1
            missing_body.append({"key":q["key"],"old_strict_prompt":True,"new_strict_prompt":False,"response_sha256":hashlib.sha256(r["response"].encode()).hexdigest()})
    models=[]
    for path,digest in MANIFEST.items():
        rows=read("smcs",path,digest)
        assert len(rows)==len({r["prompt"] for r in rows})==300
        item={"model_archive_label":path.split("/")[-2],"archive_rows":len(rows),"repeat_rows":0,"old_repeat_prompt_pass":0,"old_all300_pass":sum(r["follow_all_instructions"] for r in rows),"changed":[],"repeat_instruction_changes":[]}
        for r in rows:
            q=qm[r["prompt"]]
            if q["key"] not in repeat_qs:continue
            item["repeat_rows"]+=1
            assert r["instruction_id_list"]==q["instruction_id_list"]
            j,old,new=details(q,r["response"])
            assert r["follow_instruction_list"][j]==old
            assert r["follow_all_instructions"]==all(r["follow_instruction_list"])
            item["old_repeat_prompt_pass"]+=r["follow_all_instructions"]
            if old and not new:
                entry={"key":q["key"],"response_sha256":hashlib.sha256(r["response"].encode()).hexdigest(),"old_prompt_pass":r["follow_all_instructions"]}
                item["repeat_instruction_changes"].append(entry)
                if r["follow_all_instructions"]:item["changed"].append(entry)
        assert item["repeat_rows"]==24
        item["new_repeat_prompt_pass"]=item["old_repeat_prompt_pass"]-len(item["changed"])
        item["new_all300_pass"]=item["old_all300_pass"]-len(item["changed"])
        models.append(item)
    print(json.dumps({"google_revision":GOOGLE_REV,"smcs_revision":SMCS_REV,"gpt4_repeat_questions":len(repeat_qs),"gpt4_changed_prompts":missing_body,"smcs_models":len(models),"smcs_repeat_pairs":sum(x["repeat_rows"] for x in models),"smcs_changed_pairs":sum(len(x["changed"]) for x in models),"models":models},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
