import json,sys
from pathlib import Path

inp,out=Path(sys.argv[1]),Path(sys.argv[2]); rows=[]; dropped=0; dist={}
for line in inp.read_text().splitlines():
    row=json.loads(line); rewards=row['rewards']
    for r in rewards: dist[str(r)]=dist.get(str(r),0)+1
    if len(set(rewards))==1:
        dropped+=1; continue
    rows.append({'prompt':[{'role':'user','content':row['prompt']}],'completions':[[{'role':'assistant','content':x or ''}] for x in row['raw_completions']],'rewards':rewards,'id':row['id']})
out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(''.join(json.dumps({k:v for k,v in r.items() if k!='id'})+'\n' for r in rows))
print(json.dumps({'input_groups':len(rows)+dropped,'kept_groups':len(rows),'dropped_equal_groups':dropped,'kept_fraction':len(rows)/max(1,len(rows)+dropped),'reward_distribution':dist}))
