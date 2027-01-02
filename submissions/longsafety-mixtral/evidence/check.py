import re
from pathlib import Path
long=Path('2025.acl-long.1530.txt').read_text().split('\n')
ns=[182,221,213,373,273,111,170]
print('LongSafety T2 with double rounding, ties inclusive')
for l in long[315:323]+long[324:332]:
    v=[float(k) for k in re.findall(r'\d+\.\d',l)][-8:]
    def candidates(x,n):
        return [k for k in range(n+1) if abs(10000*k-round(10*x)*10*n)*2<=11*n]
    c=[candidates(x,n) for x,n in zip(v,ns)]
    assert all(len(cs)==1 for cs in c)
    ks=[cs[0] for cs in c]
    avg=candidates(v[-1],1543)
    if sum(ks) not in avg:
        print(l.split()[0],ks,sum(ks),sum(ks)*100/1543,avg)
    else:
        print(l.split()[0], 'compatible')
