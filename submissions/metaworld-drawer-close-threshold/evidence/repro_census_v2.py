"""静态普查：论文 Table 12 vs 论文时期公开代码 rlworkgroup/metaworld v2.0.0 (a98086a)。
常量解析：类内 TARGET_RADIUS / _TARGET_RADIUS，否则基类 SawyerXYZEnv.TARGET_RADIUS=0.05。
"""
import re, csv, glob, os
PAPER = {
 'faucet-open':0.07,'sweep':0.05,'pick-out-of-hole':0.07,'faucet-close':0.07,'push':0.05,
 'stick-push':0.12,'coffee-button':0.02,'handle-pull-side':0.08,'basketball':0.08,'stick-pull':0.12,
 'sweep-into':0.05,'disassemble':None,'assembly':0.02,'shelf-place':0.07,'coffee-push':0.07,
 'handle-press-side':0.02,'hammer':None,'plate-slide':0.07,'plate-slide-side':0.07,
 'button-press-wall':0.03,'handle-press':0.02,'handle-pull':0.05,'soccer':0.07,
 'plate-slide-back-side':0.07,'plate-slide-back':0.07,'drawer-close':0.055,'reach':0.05,
 'button-press-topdown-wall':0.02,'reach-wall':0.05,'peg-insert-side':0.07,'push-wall':0.07,
 'pick-place-wall':0.07,'button-press':0.02,'button-press-topdown':0.02,'pick-place':0.07,
 'push-back':0.07,'coffee-pull':0.07,'peg-unplug-side':0.07,'dial-turn':0.07,'lever-pull':None,
 'window-close':0.05,'window-open':0.05,'door-open':0.08,'door-close':0.08,'drawer-open':0.03,
 'hand-insert':0.05,'box-close':0.08,'door-lock':0.02,'door-unlock':0.02,'bin-picking':0.05,
}
BASE = 0.05
ROOT = 'mw_orig/metaworld/envs/mujoco/sawyer_xyz'
FILEMAP = {'sweep-into':'sawyer_sweep_into_goal_v2','disassemble':'sawyer_disassemble_peg_v2',
           'assembly':'sawyer_assembly_peg_v2','peg-insert-side':'sawyer_peg_insertion_side_v2',
           'peg-unplug-side':'sawyer_peg_unplug_side_v2','door-open':'sawyer_door_v2'}
rows=[]
for name, pth in PAPER.items():
    fn = FILEMAP.get(name, 'sawyer_' + name.replace('-','_') + '_v2')
    src = open(f'{ROOT}/v2/{fn}.py', encoding='utf-8').read()
    cls_plain = re.search(r'^\s{4}TARGET_RADIUS\s*=\s*([\d.]+)', src, re.M)
    cls_under = re.search(r'^\s{4}_TARGET_RADIUS\s*=\s*([\d.]+)', src, re.M)
    own = float(cls_under.group(1)) if cls_under else None
    own_is_underscore = cls_under is not None
    resolved = float(cls_plain.group(1)) if cls_plain else BASE
    exprs=[l.strip() for l in src.split('\n')
           if re.search(r"['\"]success['\"]\s*:|^\s*success\s*=", l) and 'grasp' not in l]
    expr=' ;; '.join(exprs[:2])
    thr, how = None, ''
    m = re.search(r'<=\s*self\.TARGET_RADIUS(\s*\+\s*([\d.]+))?', expr)
    if m:
        thr = resolved + (float(m.group(2)) if m.group(2) else 0.0)
        src_desc = f'类内 TARGET_RADIUS={resolved}' if cls_plain else f'基类 TARGET_RADIUS={BASE}'
        how = f'self.TARGET_RADIUS({src_desc})' + (f' + {m.group(2)}' if m.group(2) else '')
        if own is not None and own_is_underscore:
            how += f'；类内 _TARGET_RADIUS={own} 未被引用'
    else:
        m2 = re.search(r'<=\s*([\d.]+)', expr)
        if m2: thr, how = float(m2.group(1)), '字面量'
        elif re.search(r'<\s*([\d.]+)', expr):
            m3=re.search(r'<\s*([\d.]+)', expr); thr, how = float(m3.group(1)), '字面量(严格小于)'
        elif 'pi / 24' in expr: thr, how = 0.1309, 'np.pi/24'
    note=''
    if name=='door-open': note='仅比较 x 坐标'
    if name=='reach-wall': note='夹爪到物体距离'
    if name in ('stick-push','stick-pull'): note='附加条件与论文表述不同'
    if name in ('assembly','hammer','disassemble'): note='复合判据'
    if thr is None: verdict='需人工判读'
    elif pth is None: verdict='需人工判读'
    elif abs(thr-pth)<1e-9: verdict='一致'
    else: verdict='阈值不同'
    rows.append(dict(task=name, paper=pth, code_thr=thr, how=how, verdict=verdict, note=note, expr=expr[:120]))
with open('mw_work/census_v2.csv','w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('核对', len(rows), '条')
from collections import Counter
print(Counter(r['verdict'] for r in rows))
for r in rows:
    if r['verdict']!='一致' or r['note']:
        print(f"  {r['task']:16s} paper={r['paper']} code={r['code_thr']} {r['verdict']} {r['how']} | {r['note']}")
