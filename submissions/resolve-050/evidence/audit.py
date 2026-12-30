#!/usr/bin/env python3
"""PIR-2026-000050: pinned public archive sensitivity audit; stdlib only.
Original code: MITNC-1.0; generated statistics: CC BY 4.0.
No archive responses or upstream source are redistributed.
"""
import argparse, ast, hashlib, json, pathlib, urllib.request
GOOGLE_REV = "b7f222394aeb06af2f8f8511b910bf8a413f9339"
SMCS_REV = "7183ed825b7b5d8307eefa39c3613ecf7b155c0f"
MANIFEST = {'cache_8k/IFEval/result/single_agent_8k/EXAONE-Deep-32B/eval_results_strict.jsonl': '91986b5d710290cc7180ddddf9356093e350364a8c9621e28dbb3c1c95172178', 'cache_8k/IFEval/result/single_agent_8k/GLM-Z1-32B-0414/eval_results_strict.jsonl': '4dde6b6a3881681780f62a26c5f3e7541c42b9dba8c0f16b200dbda41f880117', 'cache_8k/IFEval/result/single_agent_8k/HuatuoGPT-o1-72B/eval_results_strict.jsonl': '2a633f8536abfaf2367782d4d0e0ed1531f5f14a68df1ef83d7325f1c70f3ff5', 'cache_8k/IFEval/result/single_agent_8k/Llama-3_3-Nemotron-Super-49B-v1/eval_results_strict.jsonl': 'ae57280cba96ebdc087195215f46c3c5db742bb9d2ac08d82cbe865b2c22561b', 'cache_8k/IFEval/result/single_agent_8k/Meta-Llama-3.3-70B-Instruct/eval_results_strict.jsonl': 'e0422f1255c6fa320089bdca955fa5715245d9cf08d89cde41801aff6f36e97f', 'cache_8k/IFEval/result/single_agent_8k/QwQ-32B/eval_results_strict.jsonl': 'dde5378a3cdf4a3ede248dd774575ae3286846075f3b6ac567a797d41821c600', 'cache_8k/IFEval/result/single_agent_8k/Qwen2.5-32b-Instruct/eval_results_strict.jsonl': 'e884579aa82c73622cf7c4b53e5f0c64ee6747b3d4491a9429217b12d59b5e51', 'cache_8k/IFEval/result/single_agent_8k/Qwen2.5-72b-Instruct/eval_results_strict.jsonl': '6187e90b1f23c7f66e36f906dc50371e9cb9220f3ceeb4020a6861cefcec8411', 'cache_8k/IFEval/result/single_agent_8k/Qwen2.5-Coder-32b-Instruct/eval_results_strict.jsonl': 'f7ca01e086682268be4d41711863faccf5db83e4c769b10d466f94b7d3ee5bb3', 'cache_8k/IFEval/result/single_agent_8k/Qwen3-32B/eval_results_strict.jsonl': 'c5f71070e5ffca9e64b43fc30d8afa19f7efad00ad74de31f4dccaf23c9fd0c5', 'cache_8k/IFEval/result/single_agent_8k/R1-distill-llama32b/eval_results_strict.jsonl': '6efd37f61838a748b4b14e828980f91f88865342cafc6c56a26eae7e7ddba657', 'cache_8k/IFEval/result/single_agent_8k/R1-distill-llama70b/eval_results_strict.jsonl': 'b9466f3901b04337a13ece549a06e45d7a4115f5a6efa9f7fbfaeb0b673d71e3', 'cache_8k/IFEval/result/single_agent_8k/TeleChat2-35B-32K/eval_results_strict.jsonl': '93b5bef053633b803a26505bc6da5347b653604e6e5ef86298c1e33946a24007', 'cache_8k/IFEval/result/single_agent_8k/claude-3.5/eval_results_strict.jsonl': 'd1196adcf5a89f40c8620e03469e22c49d2292d58f22f7be4a6bafc2d0ded4eb', 'cache_8k/IFEval/result/single_agent_8k/claude-3.7/eval_results_strict.jsonl': '7cea9d9a834ddb6f6827119ced9bb7ad0bb0abed8367de864ce6053eb10f33f5', 'cache_8k/IFEval/result/single_agent_8k/gemma_3_27b_it/eval_results_strict.jsonl': 'dd5080b997638d8f05d2ccf486006ce493512e3332de6df0c3cbcbf45b4a5fd5', 'cache_8k/IFEval/result/single_agent_8k/gpt-4.1/eval_results_strict.jsonl': 'a648ca9353f9728b7f70be226ad5935bccfc1a502676761f313fa506ecdec228', 'cache_8k/IFEval/result/single_agent_8k/gpt-4o/eval_results_strict.jsonl': '4630a4e64900130165fded6f6f451dda57e4cc836f004c5d8bd6042f8199a14d', 'cache_8k/IFEval/result/single_agent_8k/internlm2_5-20b-chat/eval_results_strict.jsonl': '74f0ee8b49475bb76f89d62084cc04aab3116b6e015411e7b757ae169917e5b3', 'cache_8k/IFEval/result/single_agent_8k/o3-mini/eval_results_strict.jsonl': 'd5f06ed4c5f7d8dcfb150177319eebfd84aaa3bed723d4ae195d8f1103d551c6'}
EEE_REV = 'd3b4e059df49c0e567c97ae649ae8e92c0624db2'
EEE_MANIFEST = {'data/IFEval/anthropic/claude-3-7-sonnet-20250219/09fe9a42-57b8-4973-bdf2-42e6a853e121_samples.jsonl': '12d551a9751cd80c806b897bc4fb48e25923753d69bea604429d8ebb4e3322b4', 'data/IFEval/deepseek/deepseek-chat/609d1bfb-3dbc-45d0-b6d7-6dbca12e6a6f_samples.jsonl': 'ff17d16ca1b041b4781d6b3797bed31e6bebcd0bc0e2d6fde72a9d8ecd090f1f', 'data/IFEval/deepseek/deepseek-r1/accab478-8b04-41b4-93b2-97754f886706_samples.jsonl': 'f8c40a4c11ce9f716c5467dbe54d9a664090f37d8c5af355a2698ab7096f7e7f', 'data/IFEval/google/gemini-2.0-flash-001/20ca58b2-e4b2-41fa-8f43-a1c0ae6841df_samples.jsonl': 'daedd62f8407c24de3f89c353cd3de1acb82bf384a0f1d05884d789c6b531d4c', 'data/IFEval/google/gemini-2.0-flash-thinking-exp-01-21/a417a373-b13f-41aa-87f6-4f461060e362_samples.jsonl': '1005cc5f9104cbd4835a52f2c35136505511c1fada8174604b11c08550edd91c', 'data/IFEval/grok/grok-2-1212/c6bde483-a30f-40e0-97ad-b84c0620446c_samples.jsonl': '92147160c5f40d6d1b86019cc796bf9ec00386496b13dcae0f61457b98fe773f', 'data/IFEval/meta-llama/llama-3.2-90b-vision-instruct/7e282acf-f12d-4494-8504-d7aaaff7117f_samples.jsonl': 'fad5939eb4a2e760b8169826fa49caa706de43c22587f931ec9afa1e5b3770cd', 'data/IFEval/meta-llama/llama-3.3-70b-instruct/2c5d130f-b976-452c-9ce3-4f8bfbd97e25_samples.jsonl': 'e02a3e73895c1a818ccaf73483cb2ab39f14d8fd008cc772dbf68b0f2ba646c7', 'data/IFEval/mistral/mistral-large-latest/7eb586a3-aaca-426b-92ad-1d3daccfe69f_samples.jsonl': 'c624d8dbd48df6301e2d7b84aa7474d8b5b098005c97ff60e0a6ff00bcb020e4', 'data/IFEval/mistral/mistral-small-latest/8bd7a264-63db-4970-90c0-e14c82c43215_samples.jsonl': '3fac36430de47c340717a8cc2fc511218aea384ae73e231a9027476866a1da14', 'data/IFEval/openai/gpt-4o-2024-08-06/5d6432a5-059b-4df3-a02b-ae597fc4e121_samples.jsonl': '2a40d6af846641811e99906e8821c30500c3abf9bdbdfacf9df01182983a2563', 'data/IFEval/openai/gpt-4o-mini-2024-07-18/859cce34-a12d-4f23-b367-be960723273f_samples.jsonl': 'b2b5cecfe0e4c8b9d9cf2a48a5c526f5ddbf70b40315e18f59ff691d978d6dca', 'data/IFEval/openai/o1-mini-2024-09-12/ec412e16-efc7-41f7-ac60-5fc126358469_samples.jsonl': 'c3fb9c31e0f730cf49901a2e5a52dbe8f7ac51fb3c4ab6109a9a7f10183472ca', 'data/IFEval/openai/o3-mini-2025-01-31/3ee3b95f-6ae9-4d80-b5b2-86deced42afa_samples.jsonl': '0dcb7a73a9d9aaea2e065306caae1624a7a71aa83fc8ee469f40033795280352', 'data/IFEval/openai/o4-mini-2025-04-16/bb7932c4-98e5-4a9e-9be0-64ed55da44dc_samples.jsonl': '88ce5c6d51677245d732e102926377ba97d56882f797b4ffa7f6e86850383663'}
INPUT_HASH = '86ea91641ee9e6b891330f3f019e82c481abddbdea5945106df1dfe59757fbc2'
CODE_HASH = '81a1896440b672465bb9c912ea8acdad8390d3b488e48de4e4fa38a1ee43177c'

def check_bytes(raw, expected):
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected:
        raise ValueError(f"SHA256 mismatch: {actual} != {expected}")
    return raw.decode("utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", type=pathlib.Path, help="directory holding upstream.json and smcs.json research bundles")
    args = ap.parse_args()
    if args.local:
        upstream = json.loads((args.local / "upstream.json").read_text())
        bundle = json.loads((args.local / "smcs.json").read_text())
        eee_bundle = json.loads((args.local / "eee.json").read_text())
        assert eee_bundle["revision"] == EEE_REV
        assert bundle["revision"] == SMCS_REV
        read_google = lambda name, h: check_bytes(upstream[name].encode(), h)
        read_smcs = lambda name, h: check_bytes(bundle["files"][name].encode(), h)
        read_eee = lambda name, h: check_bytes(eee_bundle["files"][name].encode(), h)
    else:
        def fetch(url, h):
            return check_bytes(urllib.request.urlopen(url, timeout=90).read(), h)
        read_google = lambda name, h: fetch(f"https://raw.githubusercontent.com/google-research/google-research/{GOOGLE_REV}/instruction_following_eval/{name}", h)
        read_smcs = lambda name, h: fetch(f"https://huggingface.co/datasets/aisfuture/smcs_data/resolve/{SMCS_REV}/{name}", h)
        read_eee = lambda name, h: fetch(f"https://huggingface.co/datasets/evaleval/EEE_datastore/resolve/{EEE_REV}/{name}", h)
    qs = [json.loads(s) for s in read_google("data/input_data.jsonl", INPUT_HASH).splitlines()]
    assert len(qs) == 541 and len({q["prompt"] for q in qs}) == 541
    by_prompt = {q["prompt"]: q for q in qs}
    tree = ast.parse(read_google("instructions.py", CODE_HASH))
    options = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "_CONSTRAINED_RESPONSE_OPTIONS" for t in n.targets))
    targets = {q["key"]:q for q in qs if "detectable_format:constrained_response" in q["instruction_id_list"] and "exactly one" in q["prompt"].lower()}
    assert set(targets) == {3749,3754}
    assert all(q["instruction_id_list"] == ["detectable_format:constrained_response"] for q in targets.values())
    results = []
    baseline_keys = None
    for path, digest in MANIFEST.items():
        rows = [json.loads(s) for s in read_smcs(path, digest).splitlines()]
        assert len(rows) == 300 and len({r["prompt"] for r in rows}) == 300
        assert all(r["prompt"] in by_prompt for r in rows)
        keys = {by_prompt[r["prompt"]]["key"] for r in rows}
        if baseline_keys is None:
            baseline_keys = keys
        assert keys == baseline_keys
        item = {"model_archive_label": path.split("/")[-2], "rows":len(rows), "archive_strict_pass":sum(r["follow_all_instructions"] for r in rows), "covered":[], "missing":sorted(set(targets)-keys), "changed":[]}
        for r in rows:
            q = by_prompt[r["prompt"]]
            if q["key"] not in targets:
                continue
            assert r["instruction_id_list"] == q["instruction_id_list"]
            hit_count = sum(option in r["response"].strip() for option in options)
            old = bool(r["response"].strip()) and hit_count > 0
            new = old and hit_count == 1
            assert r["follow_all_instructions"] == old
            assert r["follow_instruction_list"] == [old]
            item["covered"].append({"key":q["key"], "matched_distinct_options":hit_count,"old":old,"new":new,"response_sha256":hashlib.sha256(r["response"].encode()).hexdigest()})
            if old != new:
                item["changed"].append(q["key"])
        item["revised_strict_pass"] = item["archive_strict_pass"]-len(item["changed"])
        results.append(item)
    assert len(results) == 20
    eee_results = []
    for path, digest in EEE_MANIFEST.items():
        rows = [json.loads(s) for s in read_eee(path, digest).splitlines()]
        assert len(rows) in (540,541)
        assert len({r["input"]["raw"] for r in rows}) == len(rows)
        assert all(r["input"]["raw"] in by_prompt for r in rows)
        item = {"model_archive_label":path.split("/")[-2], "rows":len(rows), "covered":[],"changed":[]}
        for r in rows:
            q = by_prompt[r["input"]["raw"]]
            if q["key"] not in targets:
                continue
            assert str(q["key"]) == r["sample_id"]
            raw = r["output"]["raw"]
            assert isinstance(raw,list) and len(raw) == 1 and isinstance(raw[0],str)
            response = raw[0]
            hits = sum(option in response.strip() for option in options)
            old = bool(response.strip()) and hits > 0
            new = old and hits == 1
            item["covered"].append({"key":q["key"], "matched_distinct_options":hits,"original_rule":old,"exclusive_rule":new,"response_sha256":hashlib.sha256(response.encode()).hexdigest(),"archive_is_correct":r["evaluation"]["is_correct"]})
            if old != new:
                item["changed"].append(q["key"])
        assert {r["key"] for r in item["covered"]} == set(targets)
        eee_results.append(item)
    assert len(eee_results) == 15
    print(json.dumps({"google_revision":GOOGLE_REV,"smcs_revision":SMCS_REV,"eee_revision":EEE_REV,"exact_one_question_keys":sorted(targets),"smcs_archive_models":len(results),"smcs_covered_pairs":sum(len(x["covered"]) for x in results),"smcs_changed_pairs":sum(len(x["changed"]) for x in results),"eee_archive_models":len(eee_results),"eee_covered_pairs":sum(len(x["covered"]) for x in eee_results),"eee_changed_pairs":sum(len(x["changed"]) for x in eee_results),"smcs_results":results,"eee_results":eee_results},ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()
