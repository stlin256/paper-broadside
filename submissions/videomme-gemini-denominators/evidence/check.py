"""Offline arithmetic. Optionally pass the pinned scorer path to replay synthetic rows."""
from hashlib import sha256
import re
import subprocess
import sys
import tempfile
import json
from pathlib import Path

def fits(k, n, tenth):
    # Allow both ties. Rates use tenths of one percent.
    return abs(2000*k-2*n*tenth) <= n

def possible(n, goal):
    near = n*goal//1000
    return [k for k in (near, near+1) if fits(k,n,goal)]

goals = (817,743,674)
print("equal weight:", sum(goals)/30, "overall: 75.0")
assert sum(goals)+1.5 < 3*(750-0.5)
print("900 each:", [possible(900,g) for g in goals])
print("GPT-4o control:", (80.0+70.3+65.3)/3)
# Minimize discarded responses under a single round with at most 900 per group.
def witness():
    opts = []
    for g in goals:
        opts.append([(k,n) for n in range(900,0,-1) for k in possible(n,g)])
    best = 0
    answer = None
    for a in opts[0]:
        if a[1]+1800 <= best: break
        for b in opts[1]:
            if a[1]+b[1]+900 <= best: break
            for c in opts[2]:
                n = a[1]+b[1]+c[1]
                if n <= best: break
                if fits(a[0]+b[0]+c[0],n,750):
                    best,answer = n,(a,b,c)
                    break
    return answer

pairs=witness()
print("synthetic (right, answered):", pairs)
print("minimum omitted, inclusive ties:", 2700-sum(n for k,n in pairs))
print("unrounded:",[100*k/n for k,n in pairs],100*sum(k for k,n in pairs)/sum(n for k,n in pairs))
if len(sys.argv)==1: sys.exit()
script=Path(sys.argv[1]).resolve()
assert sha256(script.read_bytes()).hexdigest()=="5ab5d0304b61f6285d75553cdb46377f2f29cba84963bd7879cc2efa435d46c3"

def run(groups):
    rows=[]
    for dur,(right,valid) in zip(("short","medium","long"),groups):
        answers=["A"]*right+["B"]*(valid-right)+[""]*(900-valid)
        for i in range(0,900,3):
            rows.append(dict(duration=dur,domain="Knowledge",sub_category="Humanity & History",
                    questions=[dict(task_type="Counting Problem",answer="A",response=s)
                               for s in answers[i:i+3]]))
    with tempfile.TemporaryDirectory() as folder:
        f=Path(folder)/"test.json"
        f.write_text(json.dumps(rows),encoding="utf8")
        out=subprocess.check_output([sys.executable,str(script),"--results_file",str(f),
             "--video_duration_type","short,medium,long","--return_categories_accuracy",
             "--return_sub_categories_accuracy","--return_task_types_accuracy"],text=True)
    values=re.findall(r"Overall:\s+([\d.]+)%",out)
    print("CLI:",values)
    return values

assert run([(1,1),(0,1),(0,1)])[-1]=="33.3"
assert run([(2,2),(0,1),(0,1)])[-1]=="50.0"
assert run([(720,900),(633,900),(588,900)])==["80.0","70.3","65.3","71.9"]
assert run(pairs)==["81.7","74.3","67.4","75.0"]
