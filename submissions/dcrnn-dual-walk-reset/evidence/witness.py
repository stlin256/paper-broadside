#!/usr/bin/env python3
import argparse, ast, hashlib, json, math, pathlib
EXPECTED = 'c5a8118b8469b7aafb82a169c4310d8c4d04b042539238d1566ff09224a8071e'

class Dim:
    def __init__(self, value): self.value = value
class Tensor:
    def __init__(self, data, shape=None):
        self.data = data
        self.shape = tuple(shape if shape is not None else infer_shape(data))
        self.dtype = 'float32'
    def get_shape(self): return [Dim(x) for x in self.shape]
    def __mul__(self, other): return elementwise(self, other, lambda a,b:a*b)
    __rmul__ = __mul__
    def __sub__(self, other): return elementwise(self, other, lambda a,b:a-b)
    def __rsub__(self, other): return elementwise(other, self, lambda a,b:a-b)
    def __repr__(self): return 'Tensor(%r, %r)'%(self.data,self.shape)

def infer_shape(x):
    if isinstance(x, Tensor): return x.shape
    if isinstance(x, list): return (len(x),)+infer_shape(x[0]) if x else (0,)
    return ()
def flatten(x):
    if isinstance(x, Tensor): x=x.data
    if isinstance(x,list):
        out=[]
        for y in x: out.extend(flatten(y))
        return out
    return [x]
def build_shape(vals, shape):
    it=iter(vals)
    def rec(sh):
        if not sh: return next(it)
        return [rec(sh[1:]) for _ in range(sh[0])]
    return rec(tuple(shape))
def normalize_shape(shape, size):
    shape=list(shape); neg=[i for i,x in enumerate(shape) if x==-1]
    if len(neg)>1: raise ValueError('multiple -1')
    if neg:
        known=1
        for x in shape:
            if x!=-1: known*=x
        if size%known: raise ValueError('bad reshape')
        shape[neg[0]]=size//known
    if math.prod(shape)!=size: raise ValueError('bad reshape size')
    return tuple(shape)
def reshape(x, shape):
    vals=flatten(x); shp=normalize_shape(shape,len(vals)); return Tensor(build_shape(vals,shp),shp)
def get_at(data, idx):
    for i in idx: data=data[i]
    return data
def transpose(x, perm):
    old=x.shape; new=tuple(old[i] for i in perm)
    out=[]
    for idx in iter_indices(new):
        oldidx=[0]*len(old)
        for j,p in enumerate(perm): oldidx[p]=idx[j]
        out.append(get_at(x.data,oldidx))
    return Tensor(build_shape(out,new),new)
def iter_indices(shape):
    if not shape: yield (); return
    def rec(prefix,k):
        if k==len(shape): yield tuple(prefix); return
        for i in range(shape[k]): yield from rec(prefix+[i],k+1)
    yield from rec([],0)
def concat(xs, axis):
    xs=[as_tensor(x) for x in xs]
    if axis<0: axis+=len(xs[0].shape)
    if any(len(x.shape)!=len(xs[0].shape) for x in xs): raise ValueError('rank')
    shape=list(xs[0].shape); shape[axis]=sum(x.shape[axis] for x in xs)
    out=[]
    for idx in iter_indices(tuple(shape)):
        pos=idx[axis]; chosen=None; offset=0
        for x in xs:
            if pos < offset+x.shape[axis]:
                local=list(idx); local[axis]=pos-offset; chosen=get_at(x.data,local); break
            offset+=x.shape[axis]
        out.append(chosen)
    return Tensor(build_shape(out,tuple(shape)),tuple(shape))
def as_tensor(x): return x if isinstance(x,Tensor) else Tensor(x)
def elementwise(a,b,fn):
    aa=as_tensor(a); bb=as_tensor(b)
    if bb.shape==():
        vals=[fn(v,bb.data) for v in flatten(aa)]; return Tensor(build_shape(vals,aa.shape),aa.shape)
    if aa.shape==():
        vals=[fn(aa.data,v) for v in flatten(bb)]; return Tensor(build_shape(vals,bb.shape),bb.shape)
    if aa.shape!=bb.shape: raise ValueError(('shape',aa.shape,bb.shape))
    vals=[fn(x,y) for x,y in zip(flatten(aa),flatten(bb))]; return Tensor(build_shape(vals,aa.shape),aa.shape)
def matmul(a,b):
    a=as_tensor(a); b=as_tensor(b)
    if len(a.shape)!=2 or len(b.shape)!=2 or a.shape[1]!=b.shape[0]: raise ValueError(('matmul',a.shape,b.shape))
    out=[]
    for i in range(a.shape[0]):
        row=[]
        for j in range(b.shape[1]): row.append(sum(a.data[i][k]*b.data[k][j] for k in range(a.shape[1])))
        out.append(row)
    return Tensor(out,(a.shape[0],b.shape[1]))
def sparse_mm(s,x): return matmul(s,x)
def identity(n): return [[1.0 if i==j else 0.0 for j in range(n)] for i in range(n)]
class Scope:
    def __enter__(self): return self
    def __exit__(self,*args): return False
class NN:
    @staticmethod
    def bias_add(x,b):
        x=as_tensor(x); b=as_tensor(b)
        if len(x.shape)!=2 or b.shape!=(x.shape[1],): raise ValueError(('bias',x.shape,b.shape))
        return Tensor([[v+b.data[j] for j,v in enumerate(row)] for row in x.data],x.shape)
class FakeTF:
    nn=NN()
    def reshape(self,x,shape): return reshape(x,shape)
    def transpose(self,x,perm): return transpose(as_tensor(x),perm)
    def concat(self,xs,axis): return concat(xs,axis)
    def expand_dims(self,x,axis):
        x=as_tensor(x); axis=axis if axis>=0 else axis+len(x.shape)+1
        return reshape(x,(1,)+x.shape) if axis==0 else raise_bad()
    def get_variable_scope(self): return Scope()
    def variable_scope(self,*args,**kwargs): return Scope()
    def sparse_tensor_dense_matmul(self,s,x): return sparse_mm(as_tensor(s),as_tensor(x))
    def matmul(self,a,b): return matmul(a,b)
    def get_variable(self,name,shape,**kwargs):
        if name=='weights':
            return Tensor(identity(shape[0]) if shape[0]==shape[1] else [[0.0]*shape[1] for _ in range(shape[0])],tuple(shape))
        return Tensor([0.0]*shape[0],tuple(shape))
    def constant_initializer(self,*args,**kwargs): return None
    class contrib:
        class layers:
            @staticmethod
            def xavier_initializer(): return None

def raise_bad(): raise ValueError('only axis 0 in witness')

def load_fn(path):
    raw=path.read_bytes(); digest=hashlib.sha256(raw).hexdigest(); src=raw.decode('utf-8')
    if digest!=EXPECTED: raise SystemExit(f'SHA256_MISMATCH {digest}')
    tree=ast.parse(src,filename=str(path))
    node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='DCGRUCell')
    method=next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name=='_gconv')
    mod=ast.Module(body=[method],type_ignores=[]); ast.fix_missing_locations(mod)
    ns={'tf':FakeTF()}; exec(compile(mod,str(path),'exec'),ns)
    return ns['_gconv'], digest
class Cell:
    _concat=staticmethod(lambda x,x_: FakeTF().concat([x,FakeTF().expand_dims(x_,0)],axis=0))
    def __init__(self,supports,k): self._supports=[Tensor(s,(2,2)) for s in supports]; self._max_diffusion_step=k; self._num_nodes=2

def run(fn,supports,k):
    cell=Cell(supports,k)
    inputs=Tensor([[[1.0],[2.0]]],(1,2,1)); state=Tensor([[[10.0],[20.0]]],(1,2,1))
    output_size = 2 * (len(supports) * k + 1)
    out=fn(cell,inputs,state,output_size)
    return out.data

def expected(supports,k):
    # x0 is [node, (input,state)]
    x0=[[1.0,10.0],[2.0,20.0]]
    rows=[x0]
    if k >= 1:
        for s in supports:
            x1=matmul(Tensor(s,(2,2)),Tensor(x0,(2,2))).data; rows.append(x1)
            prev=x0
            for _ in range(2,k+1):
                x2=elementwise(2*matmul(Tensor(s,(2,2)),Tensor(x1,(2,2))),Tensor(prev,(2,2)),lambda a,b:a-b).data
                rows.append(x2); prev,x1=x1,x2
    # tf output ordering after reshape/transpose is row-major by node then channel then order
    out=[]
    for n in range(2):
        for ch in range(2):
            for r in rows: out.append(r[n][ch])
    return [out]

def matvec(matrix, vector):
    return [sum(matrix[i][j] * vector[j] for j in range(len(vector))) for i in range(len(matrix))]

def two_step_recurrence(support, initial):
    x1 = matvec(support, initial)
    x2 = [2 * value - base for value, base in zip(matvec(support, x1), initial)]
    return x1, x2

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--upstream',required=True); ap.add_argument('--output',type=pathlib.Path,default=pathlib.Path(__file__).with_name('witness-output.json')); args=ap.parse_args()
    fn,d=load_fn(pathlib.Path(args.upstream))
    # A is a legal graph. Row normalization leaves it unchanged, and its
    # transpose is the same matrix, so both directional supports are A.
    graph=[[0.,1.],[1.,0.]]
    supports=[graph, graph]
    cases=[]
    for name,case_supports,k in [('zero_step',supports,0),('one_support_two_step',[graph],2),('two_support_one_step',supports,1),('two_support_two_step_legal_graph',supports,2),('two_support_three_step_legal_graph',supports,3)]:
        actual=run(fn,case_supports,k); exp=expected(case_supports,k); cases.append({'name':name,'k':k,'supports':len(case_supports),'actual':actual,'expected':exp,'match':actual==exp})

    initial=[1.,2.]
    first_x1, first_x2 = two_step_recurrence(graph, initial)
    carry_x0 = first_x1
    _, carry_second_x2 = two_step_recurrence(graph, carry_x0)
    _, reset_second_x2 = two_step_recurrence(graph, initial)
    legal_graph_reset_contrast = {
        'adjacency': graph,
        'row_normalized_support': graph,
        'transposed_support': graph,
        'initial_x0': initial,
        'first_direction_x1': first_x1,
        'first_direction_x2': first_x2,
        'second_direction_second_step_with_carry': carry_second_x2,
        'second_direction_second_step_with_reset': reset_second_x2,
        'recurrence': 'x1=Sx0; x2=2Sx1-x0',
        'only_difference': 'whether x0 is reset before the second direction',
        'match': carry_second_x2 == [2.,1.] and reset_second_x2 == [1.,2.] and carry_second_x2 != reset_second_x2,
    }
    result={'sha256':d,'function':'DCGRUCell._gconv','cases':cases,'legal_graph_reset_contrast':legal_graph_reset_contrast}
    if not (cases[0]['match'] and cases[1]['match'] and cases[2]['match'] and not cases[3]['match'] and cases[4]['match'] and legal_graph_reset_contrast['match']):
        raise SystemExit('witness assertions failed')
    payload=json.dumps(result,indent=2,sort_keys=True)+"\n"
    args.output.write_text(payload,encoding='utf-8')
    print(payload,end='')
if __name__=='__main__':main()
