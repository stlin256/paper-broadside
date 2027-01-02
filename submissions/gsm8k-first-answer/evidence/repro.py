import re
ANS_RE=re.compile(r"#### (\-?[0-9\.\,]+)")
def extract(s):
 m=ANS_RE.search(s)
 return m.group(1).replace(",","") if m else "[invalid]"
cases=[("normal","work\n#### 72","72"),("corrected","#### 999\nwait, correction\n#### 72","72"),("decimal","#### 72.0","72"),("comma","#### 1,000","1000")]
for n,s,g in cases: print(n,extract(s),extract(s)==g)
