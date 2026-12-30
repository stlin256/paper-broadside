"""Optional. Python 3 and Pillow. Pass July 13 archive, then current archive."""
from PIL import Image
import hashlib, json, sys, zipfile
from pathlib import Path
a,b=map(Path,sys.argv[1:])
for f,h in [(a,"7dfbce553ae0048d72259aedb1501389ef9ad0f5cd10c3d089691bb5b1446a5f"),
            (b,"8b09f47d108ce260920dc564169c5ddf6d024dd4efd77c7938fdd548ed384b47")]:
    assert hashlib.sha256(f.read_bytes()).hexdigest()==h
with zipfile.ZipFile(a) as old,zipfile.ZipFile(b) as new:
    name="CHAOS-Bench.jsonl"
    x=list(map(json.loads,old.open(name)))
    y=list(map(json.loads,new.open("CHAOS-Bench/"+name)))
    assert x==y and len(x)==500
    equal=0
    for row in x:
        with Image.open(old.open(row['image'])) as i, Image.open(new.open("CHAOS-Bench/"+row['image'])) as j:
            equal+=i.size==j.size and i.convert('RGB').tobytes()==j.convert('RGB').tobytes()
    print("equal annotation rows",len(x),"equal RGB pages",equal)
