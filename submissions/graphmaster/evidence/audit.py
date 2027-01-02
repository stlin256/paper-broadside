"""Python 3.11+ stdlib. Pass the unzipped GraphMaster-dc27... directory.
Runs only hash-checked, reviewed function slices in memory. No model or network.
"""
import collections, hashlib, json, logging, math, pathlib, random, sys, tempfile, typing
from types import SimpleNamespace as NS

root = pathlib.Path(sys.argv[1])
def source(name, digest):
    raw = (root/'src'/(name+'_agent.py')).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Expected unmodified archive, including CRLF: '+name)
    return raw.decode().splitlines(True)

m = source('manager','aa2b761df2577431bf3663b4024bb3857be2f13689d8794818b3380ae109e961')
p = source('perception','5eb06033490bcde246664449c7ca74e9a4526a244a7849ace0ed964b6c9a6b3f')
e = source('enhancement','9ecd7caffdf820ee1a2725f13c1bbebfe6a415943dd25cafc7dd10d55ab78131')
# Stop at the model boundary. Omit model setup, graph summary and all output writes.
methods = m[148:245]+m[293:329]+p[204:213]+e[24:45]+['            pass\n','        finally: pass\n']+e[94:169]
ns = dict(Tuple=typing.Tuple, json=json, logging=logging)
exec('class Probe:\n'+''.join(methods),ns)
class Stop(Exception): pass

def probe(path, rows):
    obj = ns['Probe']()
    obj.data_file = path
    obj.G = NS(nodes={r['node_id']:r for r in rows})
    freq = obj._compute_label_distribution()
    assert freq == collections.Counter(str(r['label']) for r in rows)
    obj.perception_agent = obj.enhancement_agent = obj
    obj.enhancement_mode = obj.initial_environment_report = obj.target_label = None
    obj.max_new_tokens = 1
    # Only label counts are used in the default mode decision.
    obj.generate_environment_report = lambda **kw: json.dumps({'LabelDistribution':freq})
    def capture(prompt, tokens):
        obj.prompt = prompt
        raise Stop()
    obj._call_generation = capture
    random.seed(0)
    try: obj.run_manager_pipeline()
    except Stop: pass
    assert obj.enhancement_mode == 'topological'
    records = json.loads(obj.prompt.split('## Input Graph Data')[-1].split('\n',1)[1].rsplit('Here are the generated datasets:',1)[0])
    return obj.target_label,records,obj.prompt

def counts(rows):
    return [sum(x['mask']==k for x in rows) for k in ('Train','Validation','Test')]

for path in sorted((root/'data').glob('Sub*.json')):
    rows = json.loads(path.read_bytes())
    if path.stem=='SubCora':
        assert hashlib.sha256(path.read_bytes()).hexdigest()=='408966fb95aa092e23967c853abef67ad56aecd236cda3e66c6d1441f8142367'
        for splits in (['Train'],['Train','Validation'],['Train','Validation','Test']):
            sel = [r for r in rows if r['mask'] in splits]
            hist = [sum(x['label']==i for x in sel) for i in range(7)]
            ids = {x['node_id'] for x in sel if x['label']==2}
            edges = {tuple(sorted((x['node_id'],v))) for x in sel if x['node_id'] in ids for v in x['neighbors'] if v in ids}
            print(splits,hist,len(edges),2*len(edges)/len(ids))
            if len(splits)==3: assert hist==[147,208,410,214,110,90,175] and len(edges)==518
    freq = collections.Counter(x["label"] for x in rows)
    if max(freq.values()) <= 3*min(freq.values()):
        print(path.stem,"semantic branch, missing sample_high_ppr_nodes, skipped")
        continue
    target,records,prompt = probe(path,rows)
    pool = [x for x in rows if x['label']==target]
    n = min(30,len(pool))
    prob = 1-math.comb(len(pool)-counts(pool)[2],n)/math.comb(len(pool),n)
    print(path.stem,'target',target,'pool',counts(pool),'prompt',counts(records),'P(any test)=%.9f'%prob)
    if path.stem=='SubChildren':
        a = next(x for x in records if x['mask']=='Test')
        b = next(x for x in rows if x['mask']=='Test' and x['label']!=target)
        left,right = a['node_id'], b['node_id']
        b_label = b['label']
        other = [dict(x,label=b_label if x['node_id']==left else target if x['node_id']==right else x['label']) for x in rows]
        assert collections.Counter(x['label'] for x in rows)==collections.Counter(x['label'] for x in other)
        with tempfile.TemporaryDirectory() as tmp:
            f=pathlib.Path(tmp)/'swap.json'
            f.write_text(json.dumps(other))
            t,new,q=probe(f,other)
        assert t==target and q!=prompt
        assert {x['node_id'] for x in records}^{x['node_id'] for x in new}=={left,right}
        print('Test swap only:',left,right,'histogram fixed, prompt changed')
