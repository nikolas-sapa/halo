import argparse, base64, hashlib, io, json, tarfile, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from halo.environments.sandbox.factory import build_sandbox

BATCH_PROGRAM = r'''
import base64, io, json, os, subprocess, sys, tarfile

payload = json.loads(sys.stdin.read())
root_name = 'pkg-' + payload['archive_id'][:16]
os.makedirs(root_name, exist_ok=True)
blob = base64.b64decode(open('pkg.tar.gz.b64').read())
marker = os.path.join(root_name, '.witness-extracted')
if not os.path.exists(marker):
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r:gz') as archive:
        archive.extractall(root_name)
    open(marker, 'w').close()
root = os.path.abspath(root_name)
lines = [
    'import importlib.metadata, json, sys',
    'from pathlib import Path',
    'wheel, package, version = sys.argv[1:]',
    'if not Path(wheel).is_dir(): raise FileNotFoundError(wheel)',
    'sys.path.insert(0, wheel)',
    'assert importlib.metadata.version(package) == version',
    'arg = json.loads(sys.stdin.read())',
    'try:',
    *[f'    {line}' for line in payload['code']],
    "    result = {'value': out}",
    'except Exception as error:',
    "    result = {'error': type(error).__name__}",
    'print(json.dumps(result, sort_keys=True))',
]
with open('harness.py', 'w') as handle:
    handle.write('\n'.join(lines))
results = []
for value in payload['inputs']:
    try:
        run = subprocess.run(
            [sys.executable, '-ISB', 'harness.py', root, payload['package'], payload['version']],
            input=json.dumps(value), text=True, capture_output=True, timeout=5,
        )
        if run.returncode != 0:
            results.append({'error': 'HarnessExit' + str(run.returncode), 'stderr': run.stderr[-300:]})
        else:
            try:
                results.append(json.loads(run.stdout))
            except Exception:
                results.append({'error': 'BadHarnessOutput'})
    except subprocess.TimeoutExpired:
        results.append({'error': 'TimeoutExpired'})
print(json.dumps({'results': results}, separators=(',', ':')))
'''

def extract(raw,field):
    try: return json.loads(raw).get(field)
    except Exception: return None

def valid(case,value):
    if case['field']=='text': return isinstance(value,str) and 0<len(value)<=120
    return isinstance(value,list) and 0<len(value)<=8 and all(isinstance(x,int) and abs(x)<=100 for x in value)

def load_lock(path):
    out={}
    for line in Path(path).read_text().splitlines():
        if line.strip() and not line.startswith('#'):
            row=json.loads(line); out[(row['pkg'],row['version'])]=row
    return out

def cache_dir(root,row):
    base=row['filename'][:-4]
    prefixes=[row['pkg'].replace('-','_')+'-',row['pkg'].replace('-','_').lower()+'-',row['pkg']+'-']
    for prefix in prefixes:
        if base.startswith(prefix): return Path(root)/row['pkg']/base[len(prefix):]
        if base.lower().startswith(prefix.lower()): return Path(root)/row['pkg']/base[len(prefix):]
    raise KeyError(f"cannot map {row['filename']} to extracted cache")

def tar_b64(path):
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w:gz') as archive:
        archive.add(path,arcname='.')
    return base64.b64encode(buffer.getvalue()).decode()

class Rewarder:
    def __init__(self,wheels,lock):
        self.wheels=Path(wheels); self.lock=load_lock(lock); self.local=threading.local()
        self.sandbox=build_sandbox(backend='modal',cpu=8,memory_mb=32768,max_concurrency=8)
        self.archives={}
        self.archive_lock=threading.Lock()
    def session(self):
        if not hasattr(self.local,'session'):
            self.local.session=self.sandbox.open_session(); self.local.written=set()
        return self.local.session
    def close(self):
        self.sandbox.close()
    def archive(self,key):
        with self.archive_lock:
            if key not in self.archives:
                row=self.lock[key]; blob=tar_b64(cache_dir(self.wheels,row))
                self.archives[key]=(hashlib.sha256(blob.encode()).hexdigest(),blob)
            return self.archives[key]
    def eval_batch(self,case,version,values):
        key=(case['pkg'],version); digest,blob=self.archive(key)
        session=self.session(); name=f'pkg-{digest}.tar.gz.b64'
        try:
            if name not in self.local.written:
                session.write_file(name,blob); self.local.written.add(name)
        except Exception:
            self.local.written.discard(name); raise
        code=BATCH_PROGRAM.replace("open('pkg.tar.gz.b64'",f"open('{name}'")
        payload={'package':case['pkg'],'version':version,'archive_id':digest,'code':case['code'] if isinstance(case['code'],list) else [case['code']],'inputs':values}
        result=session.run(code,stdin=json.dumps(payload),timeout=max(20,len(values)*5+10),files={})
        if not result.ok: return [{'error':'SandboxError'} for _ in values]
        try:
            rows=json.loads(result.stdout.strip())['results']
            if len(rows)!=len(values): raise ValueError('result count mismatch')
            return rows
        except Exception: return [{'error':'BadRewardProgramOutput'} for _ in values]

def classify(case,old,fixed):
    if old==case['old'] and fixed==case['fixed']: return 1.0
    if 'value' in old and 'value' in fixed: return 0.1
    return 0.0

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('cases'); ap.add_argument('samples'); ap.add_argument('wheels'); ap.add_argument('lock'); ap.add_argument('out')
    a=ap.parse_args(); out=Path(a.out); out.mkdir(parents=True,exist_ok=True)
    cases=[json.loads(x) for x in Path(a.cases).read_text().splitlines() if x.strip()]
    samples=[json.loads(x) for x in Path(a.samples).read_text().splitlines() if x.strip()] if a.samples!='none' else []
    byid={x['id']:x for x in cases}; samplebyid={x['id']:x for x in samples}
    rw=Rewarder(a.wheels,a.lock)
    try:
      jobs=[]; values_by_id={}
      for case in cases:
        sample=samplebyid.get(case['id'])
        values=[case['positive'],case['neutral']]
        if sample:
            values += [extract(raw,case['field']) for raw in sample['raw_completions']]
        values_by_id[case['id']]=values
        for position,version in enumerate(case['versions']): jobs.append((case,version,values,position))
      def runjob(job):
        case,version,values,position=job
        return (case['id'],position,rw.eval_batch(case,version,values))
      with ThreadPoolExecutor(8) as ex: results=list(ex.map(runjob,jobs))
      pair_results={}
      for cid,position,rows in results: pair_results.setdefault(cid,[None,None])[position]=rows
      controls=[]; rows=[]
      positive_count=neutral_count=0
      for case in cases:
        oldrows,fixedrows=pair_results[case['id']]; values=values_by_id[case['id']]
        rewards=[]; details=[]
        for index,value in enumerate(values):
          reward=classify(case,oldrows[index],fixedrows[index]) if valid(case,value) else 0.0
          if index==0:
            controls.append({'id':case['id'],'kind':'positive','reward':reward,'detail':{'old':oldrows[index],'fixed':fixedrows[index]}}); positive_count+=reward==1.0
          elif index==1:
            controls.append({'id':case['id'],'kind':'neutral','reward':reward,'detail':{'old':oldrows[index],'fixed':fixedrows[index]}}); neutral_count+=reward==0.1
          else:
            rewards.append(reward); details.append({'old':oldrows[index],'fixed':fixedrows[index],'parse':value is not None})
        sample=samplebyid.get(case['id'])
        if sample:
          rows.append({'id':case['id'],'case':case,'prompt':sample['prompt'],'raw_completions':sample['raw_completions'],'inputs':values[2:],'rewards':rewards,'details':details})
      (out/'reward_controls.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in controls))
      with open(out/'rewards.jsonl','w') as handle:
        for row in rows: handle.write(json.dumps(row)+'\n')
      flat=[x['reward'] for x in controls]+[r for row in rows for r in row['rewards']]
      print(json.dumps({'controls_positive_pass':positive_count,'controls_positive_total':len(cases),'controls_neutral_pass':neutral_count,'controls_neutral_total':len(cases),'rewards':len(flat),'mean':sum(flat)/max(1,len(flat))}))
    finally: rw.close()
if __name__=='__main__': main()
