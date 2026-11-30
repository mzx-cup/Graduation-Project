"""Resume offline S2 processing. Skip completed phases when inputs/code/outputs match."""
import argparse,hashlib,json,subprocess,sys,time
from pathlib import Path
from backend.config import ROOT
from pipeline.acquisition import sha,now,known_sources,load
O=ROOT/'data/processed/v3/s2';STATE=ROOT/'data/manifests/s2_processing_progress.json'
def signature(paths):
    files=sorted({p for x in paths for p in ([x] if x.is_file() else x.rglob('*') if x.is_dir() else []) if p.is_file() and '__pycache__' not in str(p)})
    return hashlib.sha256(json.dumps([(str(p.relative_to(ROOT)),sha(p)) for p in files]).encode()).hexdigest()
def relevant_sources(name):
    records=load().values()
    if name=='district-native':selected=[r for r in records if r['city']=='北京' and r['file'].endswith('.pdf')]
    elif name=='cq-native':selected=[r for r in records if r['region']=='重庆' and r['file'].endswith('.pdf')]
    elif name=='beijing2025':selected=[r for r in records if r['url'].endswith(('t20260121_4451977.html','t20260121_4451962.html'))]
    elif name=='sh-native':selected=[r for r in records if r['url'].endswith('/2025tjnj/C0914.htm')]
    else:selected=[]
    fields=['url','city','region','years','status','file','sha256']
    return [{k:r.get(k) for k in fields} for r in sorted(selected,key=lambda r:r['url'])]
def execute(name,module,inputs,outputs,args=()):
    state=json.loads(STATE.read_text()) if STATE.exists() else {};fingerprint=hashlib.sha256((signature([ROOT/x for x in inputs]+[ROOT/'pipeline'/f'{module}.py'])+json.dumps(relevant_sources(name),ensure_ascii=False,sort_keys=True)).encode()).hexdigest();prior=state.get(name,{})
    if prior.get('inputHash')==fingerprint and all((O/p).exists() for p in outputs) and prior.get('outputHash')==signature([O/p for p in outputs]):
        print(name,'cached; no re-analysis',flush=True);return
    start=time.monotonic();entry={'status':'running','startedAt':now(),'inputHash':fingerprint};state[name]=entry;STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2))
    log=ROOT/'outputs/v3/s2'/f'resume-{name}.log';log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('w') as f:r=subprocess.run([sys.executable,'-m','pipeline.'+module,*args],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    entry.update(status='succeeded' if r.returncode==0 else 'failed',exitCode=r.returncode,elapsedSeconds=time.monotonic()-start,log=str(log.relative_to(ROOT)),completedAt=now())
    if r.returncode==0:entry['outputHash']=signature([O/p for p in outputs])
    state[name]=entry;STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2));print(name,entry['status'],flush=True)
    if r.returncode:raise SystemExit(r.returncode)
def run():
    # A matching cached report cannot hide a changed original source file.
    evidence=list(known_sources().values())+[r for r in load().values() if r['status'] in ['downloaded','reused','browser_snapshot']]
    seen={}
    for r in evidence:
        path=ROOT/r['file']
        if r['file'] not in seen:seen[r['file']]=sha(path)
        if seen[r['file']]!=r['sha256']:raise RuntimeError('Source hash changed: '+r['file'])
    execute('nbs','extract_nbs_s2',['data/manifests/nbs_s2_tables.json','data/raw_v3/s2/ocr_zh.jsonl','data/raw_v3/s2/ocr_en.jsonl','data/raw_v3/s2/crop_ocr_zh.jsonl','data/raw_v3/s2/crop_ocr_en.jsonl','public/data/dashboard.json','pipeline/collect_nbs_structure.py'],['nbs_structure_candidates.jsonl','nbs_review_groups.json','nbs_anomalies.json'])
    execute('releases','collect_releases_s2',['public/data/dashboard.json','data/sources','pipeline/prepare.py'],['release_2025_candidates.jsonl'])
    execute('district-native','collect_mengtougou_s2',['pipeline/pdf_text_cache.py'],['district_native_candidates.jsonl','district_native_anomalies.json'])
    execute('cq-native','collect_chongqing_native_s2',['pipeline/pdf_text_cache.py'],['chongqing_native_candidates.jsonl','chongqing_native_anomalies.json'])
    execute('beijing2025','collect_beijing_2025',['data/raw_v2/beijing_consumption_2025.html','data/raw_v3/s2/beijing_2025_browser_article_excerpt.txt','data/raw_v3/s2/beijing_2025_browser_capture.json','data/raw_v3/s2/beijing_2025_income_browser_article_excerpt.txt','data/raw_v3/s2/beijing_2025_income_browser_capture.json'],['beijing_2025_candidates.jsonl','beijing_2025_availability.json'])
    execute('sh-native','collect_shanghai_native_s2',['data/raw_v3/s2/shanghai_C0914_browser_dom_cells.json'],['shanghai_native_candidates.jsonl'])
    execute('review','review_s2',['data/trials/s1','data/raw_v3/s2/manual_review_decisions.json','data/manifests/trial_source_differences.csv','public/data/dashboard.json','data/processed/v3/s2/nbs_structure_candidates.jsonl'],['s1_candidate_review.csv','source_difference_review.csv','manual_verified_candidates.jsonl','review_summary.json'])
    execute('spark-panel','build_panel_s2',['data/staging','public/data/dashboard.json','data/trials/s1','data/processed/v3/s2/nbs_structure_candidates.jsonl','data/processed/v3/s2/release_2025_candidates.jsonl','data/processed/v3/s2/district_native_candidates.jsonl','data/processed/v3/s2/chongqing_native_candidates.jsonl','data/processed/v3/s2/beijing_2025_candidates.jsonl','data/processed/v3/s2/shanghai_native_candidates.jsonl','data/processed/v3/s2/manual_verified_candidates.jsonl','config/research.json','pipeline/cleaning.py','pipeline/prepare.py'],['quality.json','municipal_panel_2013_2025.csv','municipal_availability.csv','facts_draft.csv','facts_draft.parquet','all_source_versions.jsonl','rejected.json','all_source_conflicts.csv'])
if __name__=='__main__':
    import fcntl
    lock=ROOT/'.runtime/s2-processing.lock';lock.parent.mkdir(exist_ok=True)
    with lock.open('w') as handle:
        try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('S2 processor already running; do not start duplicate work')
        run()
