import argparse, json, os, subprocess, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from witness_rl_sample import ensure_node

MODEL='mistralai/Ministral-3-8B-Instruct-2512-BF16'
REV='fb3313d27dd71163eb24636a1845883489b542f2'
LORA='witness-pilot-v3'
PORT=19833
URL=f'http://127.0.0.1:{PORT}'

def wait_models(names,timeout=600):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:
            got={x['id'] for x in json.load(urllib.request.urlopen(URL+'/v1/models',timeout=2))['data']}
            if all(x in got for x in names): return
        except Exception: pass
        time.sleep(2)
    raise RuntimeError('vLLM not ready for '+','.join(names))

def start_server(args,log):
    handle=open(log,'w')
    proc=subprocess.Popen(['vllm','serve',*args,'--host','127.0.0.1','--port',str(PORT),'--max-model-len','4096','--dtype','bfloat16'],stdout=handle,stderr=subprocess.STDOUT)
    return proc,handle

def stop_server(proc,handle):
    proc.terminate()
    try: proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill(); proc.wait(timeout=10)
    handle.close()

def score_v9(cache,model,out,arm):
    env=os.environ.copy(); env.update({'MINISTRAL_LOOPBACK_URL':URL,'WITNESS_MODEL':model,'WITNESS_SEED':'42'})
    stdout=open(out/f'v9_seed42_{arm}.jsonl','w'); stderr=open(out/f'v9_seed42_{arm}.stderr.log','w')
    proc=subprocess.run(['node','/workspace/competition/package_witness.cjs','python3.12',cache,'--score-v9','--vllm','--check-trigger'],cwd='/workspace',env=env,text=True,stdout=stdout,stderr=stderr,timeout=900)
    stdout.close(); stderr.close()
    if proc.returncode!=0: raise RuntimeError(f'v9 scoring failed for {arm}')

def completion(prompt,field,model):
    schema={'type':'object','required':[field],'additionalProperties':False,'properties':{field:{'type':'string','minLength':1,'maxLength':120}}}
    body={'model':model,'temperature':0,'seed':42,'max_tokens':150,'messages':[{'role':'user','content':prompt}],'response_format':{'type':'json_schema','json_schema':{'name':'witness','strict':True,'schema':schema}}}
    req=urllib.request.Request(URL+'/v1/chat/completions',data=json.dumps(body).encode(),headers={'content-type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as response: data=json.load(response)
    raw=data['choices'][0].get('message',{}).get('content')
    try: return json.loads(raw).get(field)
    except Exception: return None

def propose_mholdout(cases,prompts,model):
    def one(case): return case['id'],completion(prompts[case['id']],case['field'],model)
    with ThreadPoolExecutor(8) as pool: return dict(pool.map(one,cases))

def read_jsonl(path):
    return [json.loads(x) for x in Path(path).read_text().split('\n') if x.strip()]

def v9_summary(out):
    arms={}
    for arm in ('stock','pilot','rl'):
        rows=read_jsonl(out/f'v9_seed42_{arm}.jsonl')
        arms[arm]={'rows':rows,'passed':sum(bool(x.get('model',{}).get('detects')) for x in rows),'by_id':{x['id']:bool(x.get('model',{}).get('detects')) for x in rows}}
    for arm in ('pilot','rl'):
        arms[arm+'_gains_vs_stock']=[x for x in arms[arm]['by_id'] if arms[arm]['by_id'][x] and not arms['stock']['by_id'][x]]
        arms[arm+'_losses_vs_stock']=[x for x in arms[arm]['by_id'] if not arms[arm]['by_id'][x] and arms['stock']['by_id'][x]]
    arms['rl_gains_vs_pilot']=[x for x in arms['rl']['by_id'] if arms['rl']['by_id'][x] and not arms['pilot']['by_id'][x]]
    arms['rl_losses_vs_pilot']=[x for x in arms['rl']['by_id'] if not arms['rl']['by_id'][x] and arms['pilot']['by_id'][x]]
    return {k:({kk:vv for kk,vv in v.items() if kk!='rows'} if isinstance(v,dict) and 'rows' in v else v) for k,v in arms.items()}

def write_modal_config():
    if 'MODAL_TOKEN_ID' not in os.environ: return
    with open('/root/.modal.toml','w') as handle:
        handle.write('[niksapa150]\n'+'token_id = "'+os.environ['MODAL_TOKEN_ID']+'"\n'+'token_secret = "'+os.environ['MODAL_TOKEN_SECRET']+'"\n'+'active = true\n')

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('adapter'); ap.add_argument('rl_model'); ap.add_argument('mholdout_cases'); ap.add_argument('mholdout_lock'); ap.add_argument('out')
    a=ap.parse_args(); out=Path(a.out); out.mkdir(parents=True,exist_ok=True); started=time.monotonic(); timings={}
    ensure_node(out/'node-runtime')
    env=os.environ.copy(); env['HF_HUB_DISABLE_IMPLICIT_TOKEN']='1'; env['PYTHONPATH']='/workspace'
    stage=time.monotonic()
    fetched=subprocess.run(['python3.12','/workspace/competition/witness_v9_wheels.py','/tmp'],text=True,capture_output=True,timeout=600)
    if fetched.returncode!=0: raise RuntimeError('v9 wheel fetch failed: '+fetched.stderr[-1000:])
    v9cache=fetched.stdout.strip().splitlines()[-1]
    controls=subprocess.run(['node','/workspace/competition/package_witness.cjs','python3.12',v9cache,'--v9-controls'],cwd='/workspace',text=True,capture_output=True,timeout=600)
    (out/'v9_controls.jsonl').write_text(controls.stdout); (out/'v9_controls.stderr.log').write_text(controls.stderr)
    if controls.returncode!=0 or len([x for x in controls.stdout.splitlines() if x.strip()])!=20: raise RuntimeError('v9 controls failed')
    timings['v9_controls_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
    write_modal_config()
    mcache='/tmp/mholdout-cache'
    archive_path=Path('/artifacts/rl-cache-mined/mholdout-cache.tar.gz')
    if archive_path.exists():
        import tarfile
        cache_parent=Path('/tmp/mholdout-cache-parent'); cache_parent.mkdir(exist_ok=True)
        with tarfile.open(archive_path,'r:gz') as archive: archive.extractall(cache_parent)
        mcache=str(cache_parent/'cache')
    mcontrols=subprocess.run(['python3.12','/workspace/competition/witness_mholdout_score.py','controls',a.mholdout_cases,a.mholdout_lock,mcache,str(out)],cwd='/workspace/competition',text=True,capture_output=True,timeout=3600)
    (out/'mholdout_controls.stdout.log').write_text(mcontrols.stdout); (out/'mholdout_controls.stderr.log').write_text(mcontrols.stderr)
    if mcontrols.returncode!=0: raise RuntimeError('m-holdout controls failed: '+mcontrols.stderr[-1000:])
    timings['mholdout_controls_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
    cases=[json.loads(x) for x in Path(a.mholdout_cases).read_text().splitlines() if x.strip()]
    prompts_raw=subprocess.run(['node','/workspace/competition/witness_rl_prompts.cjs',a.mholdout_cases],text=True,capture_output=True,timeout=120)
    if prompts_raw.returncode!=0: raise RuntimeError('m-holdout prompt construction failed')
    prompts={json.loads(x)['id']:json.loads(x)['prompt'] for x in prompts_raw.stdout.splitlines() if x.strip()}
    proposals={}
    server,log=start_server([MODEL,'--revision',REV,'--enable-lora','--max-lora-rank','16','--lora-modules',f'{LORA}={a.adapter}'],out/'vllm_base_pilot.log')
    try:
        wait_models([MODEL,LORA])
        timings['base_server_ready_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
        for arm,model in (('stock',MODEL),('pilot',LORA)):
            score_v9(v9cache,model,out,arm)
            proposals[arm]=propose_mholdout(cases,prompts,model)
        timings['base_pilot_scoring_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
    finally: stop_server(server,log)
    server,log=start_server([a.rl_model,'--served-model-name','witness-rl'],out/'vllm_rl.log')
    try:
        wait_models(['witness-rl'])
        timings['rl_server_ready_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
        score_v9(v9cache,'witness-rl',out,'rl')
        proposals['rl']=propose_mholdout(cases,prompts,'witness-rl')
        timings['rl_scoring_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
    finally: stop_server(server,log)
    (out/'mholdout_proposals.json').write_text(json.dumps(proposals,sort_keys=True))
    scored=subprocess.run(['python3.12','/workspace/competition/witness_mholdout_score.py','score',a.mholdout_cases,a.mholdout_lock,mcache,str(out),'--proposals',str(out/'mholdout_proposals.json')],cwd='/workspace/competition',text=True,capture_output=True,timeout=3600)
    (out/'mholdout_score.stdout.log').write_text(scored.stdout); (out/'mholdout_score.stderr.log').write_text(scored.stderr)
    if scored.returncode!=0: raise RuntimeError('m-holdout scoring failed: '+scored.stderr[-1000:])
    timings['mholdout_score_seconds']=round(time.monotonic()-stage,1)
    receipt={'v9':v9_summary(out),'mholdout':json.loads((out/'mholdout_summary.json').read_text()),'timings':timings,'elapsed_seconds':round(time.monotonic()-started,1)}
    (out/'evaluation_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
if __name__=='__main__': main()
