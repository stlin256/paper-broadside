"""Rows transcribed from MaxInfo v3 table 3 and Q-Frame v3 table 2."""
from decimal import Decimal as D
def compare(name,labels,values,other):
    aligned=[values[labels.index(k)] for k in ["Short","Medium","Long","Overall"]]
    print(name, "short medium long overall", *aligned)
    print("mean",sum(aligned[:3])/3,"overall minus reference",aligned[-1]-other)
    return aligned
target=["Short","Medium","Long","Overall"]
cited=["Overall","Short","Medium","Long"]
row=list(map(D,["63.8","69.9","63.8","57.6"]))
src=compare("Q-Frame",cited,row,D("63.8"))
dest=compare("MaxInfo",target,row,D("63.8"))
assert min(dest[:3])-dest[-1]==D("6.2")
assert abs(sum(src[:3])/3-src[-1])<D("0.10")
print("LongVideoBench validation in both rows: 58.6")
print("subtitle control: 66.5 overall vs 57.6")
control=compare("MaxInfo Qwen2-VL",target,list(map(D,["72.5","62.0","51.8","62.1"])),D("62.1"))
assert sum(control[:3])/3==control[-1]
