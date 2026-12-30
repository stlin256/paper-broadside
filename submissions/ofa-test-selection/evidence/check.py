"""Python 3.10+. Read public text/data only, never execute downloaded code.
Optional argument is an existing local cache directory; no files are written.
"""
import hashlib, io, json, math, re, sys, urllib.request, zipfile
from pathlib import Path
from statistics import mean

repo = 'DAMO-DI-ML/NeurIPS2023-One-Fits-All'
rev = '9f3875dbba9f52ee534ac0902572502746f3b29d'
base = f'https://raw.githubusercontent.com/{repo}/{rev}/Classification/'
def read(name, url):
    if len(sys.argv)>1:
        data=(Path(sys.argv[1])/name).read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=90) as response:
            data=response.read()
    if name!='response':
        print(name,hashlib.sha256(data).hexdigest())
    return data

# NeurIPS 2023 Table 26, tenths of a percentage point. TimesNet then GPT2(6).
results = {
 'EthanolConcentration':(357,342), 'FaceDetection':(686,692),
 'Handwriting':(321,327), 'Heartbeat':(780,772), 'JapaneseVowels':(984,986),
 'PEMS-SF':(896,879), 'SelfRegulationSCP1':(918,932),
 'SelfRegulationSCP2':(572,594), 'SpokenArabicDigits':(990,992),
 'UWaveGestureLibrary':(853,881)}
a,b=zip(*results.values())
print('TimesNet GPT2(6) difference in points',round(mean(a)/10,2),round(mean(b)/10,2),(sum(b)-sum(a))/100)
def check_args(s):
    args=dict(re.findall(r'--(\w+)\s+(\S+)',s))
    assert [args[k] for k in ['pattern','val_pattern','key_metric','epochs']]==['TRAIN','TEST','accuracy','50']
    assert not {'val_interval','load_model','test_only','test_pattern'} & args.keys()
    return args
for dataset in results:
    s=read('c'+dataset+'.sh',base+'scripts/'+dataset+'.sh').decode()
    assert check_args(s)['name']==dataset
print('scripts checked',len(results))
# Static checks of the published control flow. See README for line-by-line sources.
for name,path,items in [
 ('options.py','options.py',["'--val_interval', type=int, default=2",'args.val_ratio = 0']),
 ('data.py','datasets/data.py',['re.search(pattern, x)',"p.endswith('.ts')"]),
 ('main.py','main.py',["pattern=config['val_pattern']", 'val_indices = val_data.all_IDs',
    'dataset_class(val_data, val_indices)','runner_class(model, val_loader',
    'best_value, epoch=0)', 'epoch == start_epoch + 1',"epoch % config['val_interval'] == 0",
    'validate(val_evaluator','return best_value']),
 ('crunning.py','running.py',["NEG_METRICS = {'loss'}", "aggr_metrics[config['key_metric']] > best_value",
    "model_best.pth","self.epoch_metrics['accuracy'] = metrics_dict['total_accuracy']"])]:
    src=read(name,base+'src/'+path).decode()
    for item in items:
        assert item in src,item
epochs=[0]+[i for i in range(1,51) if i in (1,50) or i%2==0]
print('validation epochs',len(epochs),epochs)
comment=json.loads(read('response',f'https://api.github.com/repos/{repo}/issues/comments/1873240805'))
assert check_args(comment['body'])['name']=='SelfRegulationSCP1'
grid={k:len(v.split()) for k,v in re.findall(r'^for (lr|stride|patch) in (.+)$',comment['body'],re.M)}
assert sorted(grid.values())==[4,5,5]
print('example grid',grid,'combinations',math.prod(grid.values()))
z=read('scp.zip','https://www.timeseriesclassification.com/aeon-toolkit/SelfRegulationSCP1.zip')
with zipfile.ZipFile(io.BytesIO(z)) as arc:
    lines=arc.read('SelfRegulationSCP1_TEST.ts').decode().splitlines()
start=next(i for i,s in enumerate(lines) if s.strip().lower()=='@data')
n=sum(bool(s.strip()) and not s.startswith('#') for s in lines[start+1:])
# Manual transcription from the linked screenshot, not an original training log.
reported=0.931740614334471
assert 20 in epochs
hits=round(n*reported)
assert abs(hits/n-reported)<1e-12 and round(1000*hits/n)==results['SelfRegulationSCP1'][1]
print('screenshot compatible correct/total',hits,n,round(100*hits/n,1))
baseline=read('baseline.py','https://raw.githubusercontent.com/thuml/Time-Series-Library/d0f711bad3e80e0ec3b398124cff1faec090553d/exp/exp_classification.py').decode()
assert "vali_data, vali_loader = self._get_data(flag='TEST')" in baseline
assert 'early_stopping(-val_accuracy' in baseline
print('TimesNet reference implementation also uses TEST for early stopping')
