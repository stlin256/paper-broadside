"""Read pdftotext -layout output on ACL PDFs, preserving form feeds."""
import re,sys
from pathlib import Path
from decimal import Decimal as D
root=Path(sys.argv[1] if len(sys.argv)>1 else '.')
def rows(name):
    return ['']+(root/name).read_text().split('\n')
def nums(line):
    return [D(x) for x in re.findall(r'-?\d+\.\d+',line)]
def means(pairs):
    for k in [0,1]:
        print('all eight' if not k else 'target seven',sum(pairs[k:])/len(pairs[k:]))
g=rows('2025.acl-long.965.txt')
for table,first,n in [(4,418,320),(5,427,217)]:
    for line in g[first:first+2]:
        a=nums(line)
        assert len(a)==9
        print('Guiding',table,line.split()[0],'printed',a[-1]);means(a[:-1])

a,b=[nums(l) for l in g[418:420]]
print('Table 4 gaps: printed, eight, seven', b[-1]-a[-1],
      (sum(b[:-1])-sum(a[:-1]))/8,(sum(b[1:-1])-sum(a[1:-1]))/7)
assert sum(a[:-1])/8 == D('38.25')
