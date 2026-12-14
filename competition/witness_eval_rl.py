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

def score_split(split,cache,model,out,arm,seed):
    env=os.environ.copy(); env.update({'MINISTRAL_LOOPBACK_URL':URL,'WITNESS_MODEL':model,'WITNESS_SEED':str(seed)})
    stdout=open(out/f'{split}_seed{seed}_{arm}.jsonl','w'); stderr=open(out/f'{split}_seed{seed}_{arm}.stderr.log','w')
    proc=subprocess.run(['node','/workspace/competition/package_witness.cjs','python3.12',cache,f'--score-{split}','--vllm','--check-trigger'],cwd='/workspace',env=env,text=True,stdout=stdout,stderr=stderr,timeout=900)
    stdout.close(); stderr.close()
    if proc.returncode!=0: raise RuntimeError(f'{split} scoring failed for {arm}')

def completion(prompt,field,model,seed):
    schema={'type':'object','required':[field],'additionalProperties':False,'properties':{field:{'type':'string','minLength':1,'maxLength':120}}}
    body={'model':model,'temperature':0,'seed':seed,'max_tokens':150,'messages':[{'role':'user','content':prompt}],'response_format':{'type':'json_schema','json_schema':{'name':'witness','strict':True,'schema':schema}}}
    req=urllib.request.Request(URL+'/v1/chat/completions',data=json.dumps(body).encode(),headers={'content-type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as response: data=json.load(response)
    raw=data['choices'][0].get('message',{}).get('content')
    try: return json.loads(raw).get(field)
    except Exception: return None

def propose_mined(cases,prompts,model,seed):
    def one(case): return case['id'],completion(prompts[case['id']],case['field'],model,seed)
    with ThreadPoolExecutor(8) as pool: return dict(pool.map(one,cases))

def read_jsonl(path):
    return [json.loads(x) for x in Path(path).read_text().split('\n') if x.strip()]

def split_summary(split,arms,out,seed):
    solved={arm:{x['id']:bool(x.get('model',{}).get('detects')) for x in read_jsonl(out/f'{split}_seed{seed}_{arm}.jsonl')} for arm in arms}
    summary={arm:{'passed':sum(v.values()),'by_id':v} for arm,v in solved.items()}
    for arm in arms:
        for ref in ('stock','pilot'):
            if arm!=ref:
                summary[f'{arm}_gains_vs_{ref}']=[i for i,v in solved[arm].items() if v and not solved[ref][i]]
                summary[f'{arm}_losses_vs_{ref}']=[i for i,v in solved[arm].items() if not v and solved[ref][i]]
    return summary

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('adapter'); ap.add_argument('mined_cases'); ap.add_argument('out')
    ap.add_argument('--split',default='v9'); ap.add_argument('--seed',type=int,action='append'); ap.add_argument('--arm',action='append',default=[],help='name=merged model path')
    a=ap.parse_args(); out=Path(a.out); out.mkdir(parents=True,exist_ok=True); started=time.monotonic(); timings={}
    extra=dict(x.split('=',1) for x in a.arm)
    ensure_node(out/'node-runtime')
    stage=time.monotonic()
    fetched=subprocess.run(['python3.12',f'/workspace/competition/witness_{a.split}_wheels.py','/tmp'],text=True,capture_output=True,timeout=600)
    if fetched.returncode!=0: raise RuntimeError(f'{a.split} wheel fetch failed: '+fetched.stderr[-1000:])
    cache=fetched.stdout.strip().splitlines()[-1]
    controls=subprocess.run(['node','/workspace/competition/package_witness.cjs','python3.12',cache,f'--{a.split}-controls'],cwd='/workspace',text=True,capture_output=True,timeout=600)
    (out/f'{a.split}_controls.jsonl').write_text(controls.stdout); (out/f'{a.split}_controls.stderr.log').write_text(controls.stderr)
    if controls.returncode!=0 or len([x for x in controls.stdout.splitlines() if x.strip()])!=20: raise RuntimeError(f'{a.split} controls failed')
    timings['controls_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
    cases=[json.loads(x) for x in Path(a.mined_cases).read_text().splitlines() if x.strip()]
    prompts_raw=subprocess.run(['node','/workspace/competition/witness_rl_prompts.cjs',a.mined_cases],text=True,capture_output=True,timeout=120)
    if prompts_raw.returncode!=0: raise RuntimeError('mined prompt construction failed')
    prompts={json.loads(x)['id']:json.loads(x)['prompt'] for x in prompts_raw.stdout.splitlines() if x.strip()}
    seeds=a.seed or [42]
    proposals={seed:{} for seed in seeds}
    server,log=start_server([MODEL,'--revision',REV,'--enable-lora','--max-lora-rank','16','--lora-modules',f'{LORA}={a.adapter}'],out/'vllm_base_pilot.log')
    try:
        wait_models([MODEL,LORA])
        for seed in seeds:
            for arm,model in (('stock',MODEL),('pilot',LORA)):
                score_split(a.split,cache,model,out,arm,seed)
                proposals[seed][arm]=propose_mined(cases,prompts,model,seed)
        timings['stock_pilot_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
    finally: stop_server(server,log)
    for arm,path in extra.items():
        server,log=start_server([path,'--served-model-name',arm],out/f'vllm_{arm}.log')
        try:
            wait_models([arm])
            for seed in seeds:
                score_split(a.split,cache,arm,out,arm,seed)
                proposals[seed][arm]=propose_mined(cases,prompts,arm,seed)
            timings[f'{arm}_seconds']=round(time.monotonic()-stage,1); stage=time.monotonic()
        finally: stop_server(server,log)
    for seed in seeds:
        (out/f'mined_proposals_seed{seed}.json').write_text(json.dumps(proposals[seed],sort_keys=True))
    receipt={f'{a.split}_seed{seed}':split_summary(a.split,['stock','pilot',*extra],out,seed) for seed in seeds}
    receipt.update({'timings':timings,'elapsed_seconds':round(time.monotonic()-started,1)})
    (out/'evaluation_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
if __name__=='__main__': main()
