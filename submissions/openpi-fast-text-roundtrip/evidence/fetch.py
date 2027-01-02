"""Read only the state/actions columns of physical-intelligence/libero. usage: fetch.py cache_dir out.npz"""
import io,json,os,re,sys,time,threading,concurrent.futures as cf,numpy as np,pyarrow.parquet as pq,requests
R="a4336d589d589045d1c56423ffdf3b88a0e19b1f";B=f"https://huggingface.co/datasets/physical-intelligence/libero/resolve/{R}"
N,CH=1693,1000;cache,out=sys.argv[1:3];L=threading.local();gate=[0.0]
def req(u,h):
    if not hasattr(L,"s"): L.s=requests.Session()
    while True:
        time.sleep(max(0,gate[0]-time.time()))
        r=L.s.get(u,headers=h,timeout=60)
        if r.status_code==429:
            m=re.search(r"t=(\d+)",r.headers.get("ratelimit",""));gate[0]=time.time()+int(m.group(1) if m else 60)+2;continue
        if r.status_code in(200,206): return r
        r.raise_for_status()
class F(io.RawIOBase):  # one redirect per episode, then ranged reads straight from storage
    def __init__(s,u):
        r=req(u,{"Range":"bytes=-65536"});s.u=r.url;s.n=int(r.headers["content-range"].split("/")[1]);s.p=0;s.t=r.content
    def seekable(s):return True
    def readable(s):return True
    def tell(s):return s.p
    def seek(s,o,w=0):s.p=[0,s.p,s.n][w]+o;return s.p
    def read(s,k=-1):
        k=s.n-s.p if k<0 else min(k,s.n-s.p);a=s.p;s.p+=k;b=s.n-len(s.t)
        return s.t[a-b:a-b+k] if a>=b else req(s.u,{"Range":f"bytes={a}-{a+k-1}"}).content
def get(i):
    q=f"{cache}/{i}.npz"
    if not os.path.exists(q):
        t=pq.ParquetFile(F(f"{B}/data/chunk-{i//CH:03d}/episode_{i:06d}.parquet")).read(columns=["state","actions"])
        np.savez(q,s=np.array(t["state"].to_pylist(),np.float32),a=np.array(t["actions"].to_pylist(),np.float32))
    z=np.load(q);return z["s"],z["a"]
t0=time.time();o=[]
with cf.ThreadPoolExecutor(16) as ex:
    for n,r in enumerate(ex.map(get,range(N))):
        o.append(r)
        if n%200==0: print(n,round(time.time()-t0),flush=True)
ep=np.concatenate([np.full(len(s),i) for i,(s,_) in enumerate(o)]);assert len(ep)==273465,len(ep)
np.savez(out,ep=ep,state=np.concatenate([s for s,_ in o]),actions=np.concatenate([a for _,a in o]));print("saved",len(ep),round(time.time()-t0))
