import argparse, io, json, stat, sys, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

from witness_rl_reward import Rewarder, cache_dir, classify, load_lock, valid

def extracted_name(row):
    base=row['filename'][:-4]
    prefix=row['pkg'].replace('-','_')+'-'
    if base.lower().startswith(prefix.lower()): return base[len(prefix):]
    raise KeyError(f"cannot map {row['filename']}")

def extract_wheel(blob,dest):
    with zipfile.ZipFile(io.BytesIO(blob)) as package:
        for info in package.infolist():
            name=info.filename
            if name.startswith('/') or '\\' in name or '..' in PurePosixPath(name).parts: raise ValueError(f'unsafe wheel member {name!r}')
            mode=info.external_attr>>16
            if stat.S_ISLNK(mode): raise ValueError(f'refusing symlink wheel member {name!r}')
            if info.is_dir(): continue
            target=dest/name; target.parent.mkdir(parents=True,exist_ok=True)
            with package.open(info) as src, open(target,'wb') as dst: dst.write(src.read())

def prepare_cache(cases,lock_path,root):
    lock=load_lock(lock_path); root=Path(root); needed=sorted({(c['pkg'],v) for c in cases for v in c['versions']})
    for key in needed:
        row=lock[key]; dest=root/row['pkg']/extracted_name(row)
        if dest.is_dir() and any(dest.glob('*.dist-info')): continue
        with urllib.request.urlopen(row['url'],timeout=120) as response: blob=response.read()
        import hashlib
        if hashlib.sha256(blob).hexdigest()!=row['sha256']: raise ValueError(f"sha256 mismatch for {row['filename']}")
        dest.mkdir(parents=True,exist_ok=True); extract_wheel(blob,dest)
    return root

def evaluate_groups(cases,values_by_id,wheels,lock):
    rw=Rewarder(wheels,lock)
    try:
        jobs=[]
        for case in cases:
            for position,version in enumerate(case['versions']): jobs.append((case,version,values_by_id[case['id']],position))
        def run(job):
            case,version,values,position=job
            return case['id'],position,rw.eval_batch(case,version,values)
        with ThreadPoolExecutor(8) as pool: results=list(pool.map(run,jobs))
    finally: rw.close()
    grouped={}
    for cid,position,rows in results: grouped.setdefault(cid,[None,None])[position]=rows
    return grouped

def controls(cases,values_by_id,wheels,lock,out):
    grouped=evaluate_groups(cases,values_by_id,wheels,lock)
    rows=[]; passed=0
    for case in cases:
        oldrows,fixedrows=grouped[case['id']]
        positive=classify(case,oldrows[0],fixedrows[0])==1.0
        neutral=classify(case,oldrows[1],fixedrows[1])==0.1
        passed+=positive and neutral
        rows.append({'id':case['id'],'package':case['pkg'],'positive':{'pass':positive,'old':oldrows[0],'fixed':fixedrows[0]},'neutral':{'pass':neutral,'old':oldrows[1],'fixed':fixedrows[1]}})
    out.mkdir(parents=True,exist_ok=True)
    (out/'mholdout_controls.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows))
    summary={'cases':len(cases),'controls_passed':passed,'all_controls_passed':passed==len(cases)}
    (out/'mholdout_controls_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary))

def score(cases,values_by_id,proposals,wheels,lock,out):
    grouped=evaluate_groups(cases,values_by_id,wheels,lock)
    excluded=[c['id'] for c in cases if not (classify(c,grouped[c['id']][0][0],grouped[c['id']][1][0])==1.0 and classify(c,grouped[c['id']][0][1],grouped[c['id']][1][1])==0.1)]
    cases=[c for c in cases if c['id'] not in excluded]
    arms=list(proposals)
    summaries={'excluded_failed_controls':excluded}
    out.mkdir(parents=True,exist_ok=True)
    for arm_index,arm in enumerate(arms):
        rows=[]
        for case in cases:
            oldrows,fixedrows=grouped[case['id']]
            # values are positive, neutral, then one input per arm.
            index=2+arm_index
            value=proposals[arm].get(case['id'])
            old,fixed=oldrows[index],fixedrows[index]
            detects=valid(case,value) and old==case['old'] and fixed==case['fixed']
            rows.append({'id':case['id'],'package':case['pkg'],'input':value,'valid':valid(case,value),'detects':detects,'old':old,'fixed':fixed})
        (out/f'mholdout_{arm}.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows))
        summaries[arm]={'cases':len(rows),'passed':sum(x['detects'] for x in rows)}
    (out/'mholdout_summary.json').write_text(json.dumps(summaries,indent=2)+'\n')
    print(json.dumps(summaries))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('mode',choices=['controls','score']); ap.add_argument('cases'); ap.add_argument('lock'); ap.add_argument('cache'); ap.add_argument('out'); ap.add_argument('--proposals')
    a=ap.parse_args()
    cases=[json.loads(x) for x in Path(a.cases).read_text().splitlines() if x.strip()]
    prepare_cache(cases,a.lock,a.cache)
    if a.mode=='controls':
        values={c['id']:[c['positive'],c['neutral']] for c in cases}
        controls(cases,values,a.cache,a.lock,out=Path(a.out))
        return
    proposals=json.loads(Path(a.proposals).read_text())
    arms=list(proposals)
    values={c['id']:[c['positive'],c['neutral'],*[proposals[arm].get(c['id']) for arm in arms]] for c in cases}
    score(cases,values,proposals,a.cache,a.lock,out=Path(a.out))
if __name__=='__main__': main()
