"""Original MVBench random-baseline audit; Python standard library only.
Read fixed public JSON/notebook snapshots without executing external code.
"""
import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from hashlib import sha256
import json
import re
from urllib.request import urlopen

REVISIONS = ('8356c6a78f22ee0ecb5b00e1109e23610f6ec975', '230a2d4fac8900333c61754641c7a13e069ac9c6')
NOTEBOOK_REVISIONS = ('eb6a79a080abbaa4e1c75cf5da135067a9da4c00','a8c77b9adf1fcb35bdb0e38b9dd96f769db043cb','c25708d8f82bc3744f5ef941943a754b3a9355ef','71ac7a28183a3d9610ad149f19ee2195cc31c65e')
TASKS = ('action_sequence','action_prediction','action_antonym','fine_grained_action','unexpected_action','object_existence','object_interaction','object_shuffle','moving_direction','action_localization','scene_transition','action_count','moving_count','moving_attribute','state_change','fine_grained_pose','character_order','egocentric_navigation','episodic_reasoning','counterfactual_inference')

def fetch(url):
    with urlopen(url,timeout=60) as response:
        return response.read()

def percentage(value):
    return {'exact':str(value*100),'percent':float(value*100)}

def dataset(rev):
    def task(name):
        url=f'https://huggingface.co/datasets/OpenGVLab/MVBench/resolve/{rev}/json/{name}.json'
        raw=fetch(url)
        rows=json.loads(raw)
        n=len(rows)
        counts=Counter()
        for r in rows:
            choices=r['candidates']
            if len(choices)!=len(set(choices)) or choices.count(r['answer'])!=1:
                raise ValueError('Non-unique candidates or answer: '+name)
            counts[len(choices)]+=1
        total_options=sum(k*v for k,v in counts.items())
        question= sum((Fraction(v,k) for k,v in counts.items()),Fraction())/n
        return name, {'n':n,'options':total_options,'histogram':dict(sorted(counts.items())),
            'sha256':sha256(raw).hexdigest(),'question_uniform':percentage(question),
            'option_uniform':percentage(Fraction(n,total_options))}
    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks=dict(pool.map(task,TASKS))
    n=sum(v['n'] for v in tasks.values())
    options=sum(v['options'] for v in tasks.values())
    hist=Counter()
    for t in tasks.values():hist.update({int(k):v for k,v in t['histogram'].items()})
    question=sum((Fraction(v,k) for k,v in hist.items()),Fraction())/n
    pooled=Fraction(n,options)
    macro=sum((Fraction(t['n'],t['options']) for t in tasks.values()),Fraction())/len(tasks)
    extra=sum((Fraction(1,t['options']) for t in tasks.values()),Fraction())
    return {'revision':rev,'tasks':tasks,'n':n,'options':options,'histogram':dict(sorted(hist.items())),
            'question_uniform':percentage(question),'pooled_option_uniform':percentage(pooled),
            'task_macro_option_uniform':percentage(macro),
            'public_str_formula_including_extra_term':percentage((n+extra)/options)}

def notebook(rev):
    raw=fetch(f'https://raw.githubusercontent.com/OpenGVLab/Ask-Anything/{rev}/video_chat2/mvbench.ipynb')
    nb=json.loads(raw)
    str_hash=None
    for cell in nb['cells']:
        source=''.join(cell.get('source',[]))
        if 'def __str__' in source:
            tree=ast.parse(source)
            fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__str__')
            str_hash=sha256(ast.dump(fn,include_attributes=False).encode()).hexdigest()
    outputs=[]
    for cell in nb['cells']:
        for out in cell.get('outputs',[]):
            text=''.join(out.get('text',[]))
            if 'Total random accuracy:' in text:
                lines=re.findall(r'(\d+) for (.+?) \((\d+) options => ([\d.]+)%\)',text)
                counts=[(int(n),name,int(k),float(p)) for n,name,k,p in lines]
                n=sum(t[0] for t in counts)
                k=sum(t[2] for t in counts)
                formula=(n+sum(Fraction(1,t[2]) for t in counts))/k
                outputs.append({'printed_total':re.search(r'Total random accuracy: ([\d.]+)%',text).group(1),
                    'n':n,'options':k,'moving_count_options':[t[2] for t in counts if t[1]=='Moving Count'],
                    'recomputed_public_str_formula':percentage(formula)})
    return {'revision':rev,'sha256':sha256(raw).hexdigest(),'str_function_ast_sha256':str_hash,'saved_aggregate_outputs':outputs}

# Table 2, Random: Avg, then the twenty tasks in TASKS order, tenths of a percent.
PRINTED = [273,250,250,333,250,250,333,250,333,250,250,250,333,250,333,333,250,333,250,200,309]

def check_row(record):
    if len(PRINTED) != len(TASKS) + 1:
        raise ValueError("Column count")
    # Closed endpoints conservatively allow either convention at a rounding tie.
    def possible(p, displayed):
        return abs(1000 * p - displayed) <= Fraction(1, 2)
    failures = {"single_run": [], "question_expectation": [], "option_ratio": []}
    for name, displayed in zip(TASKS, PRINTED[1:]):
        item = record["tasks"][name]
        n = item["n"]
        if not any(possible(Fraction(k, n), displayed) for k in range(n + 1)):
            failures["single_run"].append(name)
        for label, field in [("question_expectation", "question_uniform"),
                             ("option_ratio", "option_uniform")]:
            if not possible(Fraction(item[field]["exact"]) / 100, displayed):
                failures[label].append(name)
    printed_mean = Fraction(sum(PRINTED[1:]), 10 * len(TASKS))
    failures["mean_possible_interval_percent"] = [
        str(printed_mean - Fraction(1, 20)), str(printed_mean + Fraction(1, 20))]
    failures["avg_compatible"] = {
        field: possible(Fraction(record[field]["exact"]) / 100, PRINTED[0])
        for field in ["question_uniform", "pooled_option_uniform", "task_macro_option_uniform",
                      "public_str_formula_including_extra_term"]
    }
    return failures


def main():
    # Only original calculation is run. The notebook is parsed as data/AST.
    data=[dataset(r) for r in REVISIONS]
    books=[notebook(r) for r in NOTEBOOK_REVISIONS]
    if len(set(b['str_function_ast_sha256'] for b in books))!=1:
        raise AssertionError('Historical __str__ implementations differ')
    if data[0]['histogram']!=data[1]['histogram']:
        raise AssertionError('Dataset option histograms changed')
    for record in data:
        record["table2_check"] = check_row(record)
    print(json.dumps({'datasets':data,'notebooks':books},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
