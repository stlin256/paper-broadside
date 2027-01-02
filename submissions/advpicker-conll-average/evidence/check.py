"""German, Spanish and Dutch F1. All numbers in paper score units."""
from statistics import mean
from itertools import combinations

rows=[
    ('D19-1077 Table 4, zero-shot mBERT', [69.56,74.96,77.57],74.03),
    ('2021.acl-long.61 Table 2, Wu and Dredze', [69.56,74.96,77.57],73.57),
    ('2022.emnlp-main.345 Table 2, BS', [69.59,74.96,77.57],73.57),
    ('2021.acl-long.61 Table 2, AdvPicker', [75.01,79.00,82.90],78.97)
]
for title,values,published in rows:
    print(title,values,'sum %.2f mean %.5f published %.2f'%(sum(values),mean(values),published))
    if published==73.57:
        print('two-language means',*[round(mean(pair),4) for pair in combinations(values,2)])
        assert abs(mean(values)-published)>0.01001
    else:
        assert abs(mean(values)-published)<0.01001
print('AdvPicker minus mBERT using printed averages: %.2f'%(rows[3][2]-rows[1][2]))
print('AdvPicker minus mBERT using three-language means: %.2f'%(mean(rows[3][1])-mean(rows[1][1])))
