"""MAN-MoE, 2020.emnlp-main.179 p.2295 Table 1 and P19-1299 p.3106 Table 5.
Each triple is books, DVD, music; language groups are FR, JA, DE.
"""
from statistics import mean

common=[81.10,84.25,80.90,62.78,69.10,72.60]
de20=[78.80,77.15,79.45]
de19=[82.40,78.80,77.15]
mgl=[83.97,85.07,83.16,77.41,77.20,78.59,82.22,81.30,83.01]
reptile=[84.55,83.50,81.10,74.89,73.15,77.85,81.65,78.55,80.20]
print("MGL %.6f Reptile %.6f gap %.6f"%(mean(mgl),mean(reptile),mean(mgl)-mean(reptile)))
for label,de in [('EMNLP 2020',de20),('ACL 2019',de19)]:
    print(label,de,'sum %.2f mean %.6f (reported 79.45)'%(sum(de),mean(de)))
    print('9 scores %.6f, MGL gap %.6f'%(mean(common+de),mean(mgl)-mean(common+de)))
assert abs(mean(de19)-79.45)<0.01 and abs(mean(de20)-79.45)>0.01
assert abs(mean(mgl)-81.33)<=0.01 and abs(mean(reptile)-79.49)<=0.01
assert abs(mean(common+de19)-76.56)<0.01

# Optional control. Get this explicit revision from the link in README.md.
# Inputs are synthetic logs, not training results.
if __name__ == '__main__':
    import io, sys, runpy, hashlib, tempfile
    from contextlib import redirect_stdout
    from pathlib import Path
    if len(sys.argv)>1:
        path=Path(sys.argv[1])
        fingerprint='0a8b33cdb70673b9417abf12a8dc9e81bfbf6828d4bd142118adff5ff3af5043'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=fingerprint:
            raise ValueError("Review the file and use the exact linked revision.")
        mod=runpy.run_path(str(path))
        for label,de in [('2020',de20),('2019',de19)]:
            logs={'endeja2fr':common[:3], 'endefr2ja':common[3:], 'enfrja2de':de}
            with tempfile.TemporaryDirectory() as d, io.StringIO() as out:
                for key,values in logs.items():
                    for domain,v in zip(('books','dvd','music'),values):
                        folder=Path(d)/(domain+'_'+key+'_demo')
                        folder.mkdir()
                        (folder/'log.txt').write_text(f"Dev 0\nTest {v}\n",encoding='utf8')
                with redirect_stdout(out):
                    mod['get_overall_perf'](d,'demo',3)
                lines=out.getvalue().splitlines()
                bydomain=[float(s.split()[-1]) for s in lines if s.startswith('Avg')]
                de_read=[float(s.split()[-1]) for s in lines if s.startswith('enfrja2de')]
            print('Synthetic',label,'domain means',bydomain,'DE read back',de_read)
            assert de_read==de and len(bydomain)==3
            assert abs(mean(bydomain)-mean(common+de))<1e-8
