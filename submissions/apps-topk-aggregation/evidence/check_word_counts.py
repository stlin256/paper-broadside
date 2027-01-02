#!/usr/bin/env python3
"""Validate the eight submission sections with the repository's code-point rule."""
from __future__ import annotations
import argparse, json, pathlib, re
LIMITS={"一句话标题":50,"一分钟读懂":240,"原说法":180,"动手核对":200,"核对结果":180,"证据边界":180,"来源定位":400,"调查记录":0}
def main():
 p=argparse.ArgumentParser(); p.add_argument('--readme',required=True); p.add_argument('--output',required=True); a=p.parse_args()
 t=pathlib.Path(a.readme).read_text(encoding='utf-8').replace('\r',''); ss=list(re.finditer(r'^## +(.+?) *$',t,re.M)); names=[m.group(1) for m in ss]
 if names!=list(LIMITS)+["证据摘抄"]: raise SystemExit(f'H2 mismatch: {names!r}')
 rec={}
 for i,m in enumerate(ss[:-1]):
  v=t[m.end():(ss[i+1].start() if i+1<len(ss) else len(t))].strip(); n=len(v); lim=LIMITS[m.group(1)]; rec[m.group(1)]={'code_points':n,'limit':lim,'pass':(not lim or n<=lim)}
 out={'rule':'Python len(list(value)) after trim, matching submission.mjs','sections':rec,'all_pass':all(x['pass'] for x in rec.values())}; enc=json.dumps(out,ensure_ascii=False,indent=2)+'\n'; pathlib.Path(a.output).write_text(enc,encoding='utf-8'); print(enc,end=''); raise SystemExit(0 if out['all_pass'] else 1)
if __name__=='__main__': main()
