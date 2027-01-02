#!/usr/bin/env python3
import json,re
from pathlib import Path

readme=Path(__file__).parents[1]/'README.md'
text=readme.read_text(encoding='utf-8')
heads=['一句话标题','一分钟读懂','原说法','动手核对','核对结果','证据边界','来源定位','调查记录']
sections={}
for i,h in enumerate(heads):
    m=re.search(r'^## '+re.escape(h)+r'\s*$',text,re.M)
    if not m: raise SystemExit(f'missing {h}')
    end=re.search(r'^## ',text[m.end():],re.M)
    body=text[m.end():m.end()+end.start() if end else len(text)]
    sections[h]=body.strip()
limits={'一句话标题':50,'一分钟读懂':240,'原说法':180,'动手核对':200,'核对结果':180,'证据边界':180,'来源定位':400,'调查记录':0}
out={'method':'Python len(body) after stripping each section body','headings':heads,'sections':{},'all_limits_passed':True}
for h in heads:
    n=len(sections[h])
    lim=limits[h]
    ok=(lim==0 or n<=lim)
    out['sections'][h]={'characters':n,'limit':lim,'pass':ok}
    out['all_limits_passed'] &= ok
Path(__file__).with_name('word-counts.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
if not out['all_limits_passed']: raise SystemExit(1)
