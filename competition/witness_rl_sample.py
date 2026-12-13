import argparse, hashlib, json, os, shutil, stat, subprocess, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

MODEL='mistralai/Ministral-3-8B-Instruct-2512-BF16'
REV='fb3313d27dd71163eb24636a1845883489b542f2'
LORA='witness-pilot-v3'

NODE_SHA256='4196a947bcc883f2003ab101762d729f3e99b5e86b75bd09151563403e2eceb8'
NODE_FILE='nodejs_wheel_binaries-24.19.0-py2.py3-none-manylinux_2_28_x86_64.whl'

def ensure_node(root):
    if shutil.which('node'): return
    root=Path(root); root.mkdir(parents=True,exist_ok=True); node=root/'nodejs_wheel/bin/node'
    if not node.exists():
        with urllib.request.urlopen('https://pypi.org/pypi/nodejs_wheel_binaries/24.19.0/json',timeout=60) as r: meta=json.load(r)
        rows=[x for x in meta['urls'] if x.get('filename')==NODE_FILE]
        if len(rows)!=1 or rows[0]['digests']['sha256']!=NODE_SHA256: raise RuntimeError('pinned node wheel not found')
        archive=root/NODE_FILE
        with urllib.request.urlopen(rows[0]['url'],timeout=300) as r: blob=r.read()
        if hashlib.sha256(blob).hexdigest()!=NODE_SHA256: raise RuntimeError('node wheel sha256 mismatch')
        archive.write_bytes(blob)
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                if info.filename.startswith('/') or '\\' in info.filename or '..' in PurePosixPath(info.filename).parts: raise RuntimeError('unsafe node wheel member')
                z.extract(info,root)
        for rel in ('nodejs_wheel/bin/node','nodejs_wheel/bin/npm','nodejs_wheel/bin/npx'):
            p=root/rel
            if p.exists(): p.chmod(p.stat().st_mode|stat.S_IXUSR|stat.S_IXGRP|stat.S_IXOTH)
    os.environ['PATH']=str(node.parent)+os.pathsep+os.environ.get('PATH','')

def post(row,model):
    schema={'type':'object','required':[row['field']],'additionalProperties':False,'properties':{row['field']:{'type':'string','minLength':1,'maxLength':120}}}
    body={'model':model,'temperature':1.0,'top_p':1.0,'seed':42,'max_tokens':150,'n':16,'messages':[{'role':'user','content':row['prompt']}],'response_format':{'type':'json_schema','json_schema':{'name':'witness','strict':True,'schema':schema}}}
    req=urllib.request.Request('http://127.0.0.1:19833/v1/chat/completions',data=json.dumps(body).encode(),headers={'content-type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as r: data=json.load(r)
    return {**row,'raw_completions':[c.get('message',{}).get('content') for c in data['choices']],'response_model':data.get('model')}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('cases'); ap.add_argument('adapter'); ap.add_argument('out'); a=ap.parse_args()
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True); started=time.monotonic(); ensure_node(out/'node-runtime')
    cases=[json.loads(x) for x in Path(a.cases).read_text().splitlines() if x.strip()]
    p=subprocess.run(['node',str(Path(__file__).with_name('witness_rl_prompts.cjs')),a.cases],text=True,capture_output=True,check=True)
    prompts={json.loads(x)['id']:json.loads(x)['prompt'] for x in p.stdout.splitlines()}
    rows=[{**c,'prompt':prompts[c['id']]} for c in cases]
    (out/'prompts.jsonl').write_text(''.join(json.dumps({'id':r['id'],'prompt':r['prompt']})+'\n' for r in rows))
    server=subprocess.Popen(['vllm','serve',MODEL,'--revision',REV,'--dtype','bfloat16','--enable-lora','--max-lora-rank','16','--lora-modules',f'{LORA}={a.adapter}','--host','127.0.0.1','--port','19833','--max-model-len','4096'],stdout=open(out/'vllm_server.log','w'),stderr=subprocess.STDOUT)
    try:
      for _ in range(180):
        try:
          names={x['id'] for x in json.load(urllib.request.urlopen('http://127.0.0.1:19833/v1/models',timeout=2))['data']}
          if LORA in names: break
        except Exception: pass
        time.sleep(2)
      else: raise RuntimeError('vLLM not ready')
      ready=time.monotonic()
      with ThreadPoolExecutor(8) as ex: results=list(ex.map(lambda r:post(r,LORA),rows))
      with open(out/'samples.jsonl','w') as f:
        for r in results: f.write(json.dumps(r)+'\n')
      print(json.dumps({'cases':len(rows),'completions':sum(len(r['raw_completions']) for r in results),'ready_seconds':round(ready-started,1),'sample_seconds':round(time.monotonic()-ready,1),'total_seconds':round(time.monotonic()-started,1)}))
    finally: server.terminate()
if __name__=='__main__': main()
