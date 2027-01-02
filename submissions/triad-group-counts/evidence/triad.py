"""TRIAD v1. Printed percentages in tenths of a percentage point. No human, random or open-ended scores."""
main = {'Gemini 3.1 Pro': [904, 712, 911, 725, 8, 426, 89, 37, 164, 572, 518], 'Gemini 3 Pro': [892, 689, 900, 704, 7, 401, 82, 34, 156, 547, 494], 'Gemini 3 Flash': [825, 594, 820, 581, 6, 389, 71, 29, 113, 523, 458], 'Gemini 2.5 Pro': [807, 553, 824, 580, 6, 335, 78, 31, 130, 459, 402], 'GPT-4o': [763, 498, 781, 529, 5, 289, 74, 28, 121, 418, 365], 'Gemini 2.5 Flash': [732, 456, 741, 468, 3, 303, 54, 21, 92, 405, 341], 'Qwen3.5-Omni-Plus': [780, 528, 782, 514, 4, 321, 69, 24, 118, 436, 397], 'Qwen3-Omni-30B': [725, 417, 728, 409, 4, 250, 58, 20, 103, 352, 302], 'MiniCPM-o-4.5': [662, 364, 680, 382, 3, 213, 47, 18, 81, 301, 259], 'Qwen2.5-Omni-7B': [618, 302, 639, 325, 3, 172, 39, 15, 65, 246, 208], 'OmniVinci-9B': [587, 269, 582, 254, 3, 150, 35, 13, 57, 217, 184], 'Ola-7B': [554, 238, 568, 247, 2, 132, 30, 11, 49, 189, 161], 'Qwen2.5-Omni-3B': [541, 221, 535, 206, 2, 119, 27, 10, 44, 173, 148], 'Baichuan-Omni-1.5': [529, 204, 524, 192, 2, 106, 24, 9, 40, 158, 135]}
tiers = {'Gemini 3.1 Pro': [954, 941, 878, 904], 'Gemini 3 Pro': [948, 926, 862, 892], 'Gemini 3 Flash': [879, 877, 806, 825], 'Qwen3.5-Omni-Plus': [939, 823, 744, 780], 'GPT-4o': [875, 809, 721, 763], 'Gemini 2.5 Flash': [869, 818, 686, 732], 'MiniCPM-o-4.5': [786, 714, 615, 662], 'Qwen2.5-Omni-7B': [732, 668, 573, 618], 'Baichuan-Omni-1.5': [654, 582, 487, 529]}
from collections import Counter
import json,sys
def attainable(n,x):
    return any(abs(2000*k-2*n*x)<=n for k in range(n+1))
assert len(main)==14 and len(tiers)==9
for indices in [[0],[1],[2],[3],[0,1,2,3],range(4,11),range(11)]:
    failed=[(name,j) for name,row in main.items() for j in indices if not attainable(327 if j in (0,2) else 86,row[j])]
    print(list(indices),len(failed),'incompatible out of',len(indices)*len(main))
for j in range(4):
    print(j,'compatible:',[k for k,v in main.items() if attainable(327 if j in (0,2) else 86,v[j])])
for name,values in tiers.items():
    assert main[name][0]==values[3]
    weighted=sum(v*w for v,w in zip(values,[230,59,38]))/3270
    print(name,'implied',round(weighted,4),'printed',values[3]/10,'incompatible after rounding',abs(weighted-values[3]/10)>.100001)
for j,weights,values in [(0,[46,33,168,80],[70.5,70.1,69.6,68.0]),(1,[23,11,42,10],[51.8,38.7,27.3,8.9])]:
    print('Table 1 vs Table 5',sum(row[j] for row in main.values())/140,sum(w*v for w,v in zip(weights,values))/sum(weights))
if len(sys.argv)>1:
    x=json.load(open(sys.argv[1]))
    g=Counter(i['id'].rsplit('_',1)[0] for i in x)
    print('items, groups, histogram, tiers',len(x),len(g),Counter(g.values()),Counter(i['category']['level'] for i in x))
# NeurIPS poster section 4 has the same closed scores except GPT-4o is absent and CoT q not shown.
poster={k:v for k,v in main.items() if k!='GPT-4o'}
assert len(poster)==13
for j,n in ((0,327),(1,86),(3,86)):
    print('poster column',j,'incompatible',sum(not attainable(n,v[j]) for v in poster.values()),'of 13')
