"""Build source/availability ledgers from saved evidence, never from theoretical counts."""
import csv,hashlib,json
from collections import Counter
from pathlib import Path
from backend.config import ROOT
from backend.research import load_research
from backend.database import Session
from backend.models import Observation
from sqlalchemy import select
M=ROOT/'data/manifests'
OUT_CSV=M/'pilot_candidates.csv'
def write_csv(path,rows,fields=None):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)

def build():
    spec=load_research();base=json.loads((ROOT/'public/data/dashboard.json').read_text());sources={s['id']:s for s in base['sources']};by_url={}
    def key(r):return (r['city'],int(r['year']),r['population'],r['indicator'])
    existing={}
    for r in base['records']:
        for metric,pop,indicator in [('urbanIncome','城镇','可支配收入'),('ruralIncome','农村','可支配收入'),('urbanConsumption','城镇','消费支出'),('ruralConsumption','农村','消费支出')]:
            sid=next(x for x in r['sourceIds'] if x in sources) # Exact per-indicator sources are in the historical review ledger / DB.
            existing[(r['city'],r['year'],pop,indicator)]={'value':r[metric],'status':'existing_evidence_verified','source':sources[sid]['url']}
    for r in base['structure']:
        indicator=('收入来源/' if r['kind']=='income' else '消费构成/')+r['category']
        existing[(r['city'],r['year'],r['group'],indicator)]={'value':r['value'],'status':'existing_evidence_verified','source':sources[r['sourceId']]['url']}
    # Correct legacy per-cell source identities from the S1 history ledger.
    with (M/'historical_review_112.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):existing[key(r)]={'value':float(r['value']),'status':'historical_evidence_reviewed','source':r['source_url']}
    with Session() as db:
        facts=[{c.name:getattr(r,c.name) for c in Observation.__table__.columns} for r in db.scalars(select(Observation))]
    for r in facts:
        if r['city']!=r['region'] or r['population'] not in ['城镇','农村']:continue
        existing[key(r)]={'value':r['value'],'status':'pending_cell_review' if '待' in r['verification'] else 'existing_evidence_verified','source':r['source_url']}
    conflicts=[];trial=[]
    for file in sorted((ROOT/'data/trials/s1').glob('*.jsonl')):
        for line in file.read_text().splitlines():
            if line.strip():trial.append(json.loads(line))
    write_csv(OUT_CSV,trial,fields=sorted({k for r in trial for k in r}))
    for r in trial:
        if r['city']!=r['region'] or r['population'] not in ['城镇','农村']:continue
        k=key(r);previous=existing.get(k)
        if previous and float(previous['value'])!=float(r['value']):
            conflicts.append({'city':r['city'],'year':r['year'],'population':r['population'],'indicator':r['indicator'],'selectedValue':previous['value'],'trialValue':r['value'],'difference':float(r['value'])-float(previous['value']),'selectedSource':previous['source'],'trialSource':r['source_url'],'status':'unresolved_precision_or_revision; original_selection_preserved'})
        if not previous:existing[k]={'value':float(r['value']),'status':'pilot_pending_review','source':r['source_url']}
    matrix=[]
    for city in base['meta']['cities']:
        for year in range(2013,2026):
            for pop in ['城镇','农村']:
                for indicator in spec['coreIndicators']:
                    cell=existing.get((city,year,pop,indicator))
                    matrix.append({'city':city,'region':city,'year':year,'frequency':'annual','population':pop,'indicator':indicator,'unit':'元/人','statistic':'level','formalScope':year>=2020,'extendedScope':True,'applicability':'expected_applicable_municipal_cell','status':cell['status'] if cell else 'not_yet_obtained','value':cell['value'] if cell else '', 'source_url':cell['source'] if cell else '', 'failure_reason':'' if cell else 'No matching raw table/value obtained and parsed; not a claim of official nonpublication','matrix_version':spec['configVersion'],'acceptance_denominator':'municipal collection matrix only; district matrix not yet frozen'})
    assert len(matrix)==1456
    write_csv(M/'availability.csv',matrix)
    write_csv(M/'trial_source_differences.csv',conflicts,fields=['city','year','population','indicator','selectedValue','trialValue','difference','selectedSource','trialSource','status'])
    for s in sources.values():
        by_url[s['url']]={'url':s['url'],'title':s['title'],'file':s['localFile'],'sha256':s['sha256'],'acquisition_status':'preexisting_local_evidence','checked_at':s['checked'],'http_status':'not_retried_in_S1','failure_reason':''}
    for line in (M/'fetch_attempts.jsonl').read_text().splitlines():
        r=json.loads(line);by_url[r['url']]={'url':r['url'],'title':Path(r['file']).name,'file':r['file'] if r['status']=='downloaded' else '', 'sha256':r.get('sha256',''),'acquisition_status':r['status'],'checked_at':r['checkedAt'],'http_status':r['httpStatus'],'failure_reason':r.get('reason','')}
    for item in by_url.values():
        name=Path(item['file']).name
        item['content_role']=('catalogue_or_access_page_not_fact_data' if any(x in name for x in ['_index','_left','_landing','_access']) else 'statistical_definition' if any(x in name for x in ['notes','definition']) else 'cash_only_incompatible_reference' if 'cash' in name else 'official_evidence_or_data')
        item['extract_validation']='see trial/review ledgers; acquisition alone is not fact verification'
    write_csv(M/'source_catalog.csv',list(by_url.values()))
    uniq=lambda r:tuple(str(r[k]) for k in ['city','region','year','frequency','population','indicator','unit','statistic'])
    old_keys={tuple(str(r[k]) for k in ['city','region','year','frequency','population','indicator','unit','statistic']) for r in facts}
    # Historical existing facts are not new acquisitions either.
    for city,year,pop,indicator in existing:
        if year<2020 and indicator in ['可支配收入','消费支出']:old_keys.add((city,city,str(year),'annual',pop,indicator,'元/人','level'))
    summary={'configHash':spec['configHash'],'pilotRows':len(trial),'pilotUniqueFacts':len({uniq(r) for r in trial}),'potentiallyNewKeysVsArchiveAndV2':len({uniq(r) for r in trial}-old_keys),'unresolvedTrialDifferences':len(conflicts),'matrixCells':len(matrix),'matrixStates':dict(Counter(r['status'] for r in matrix)),'sources':dict(Counter(r['acquisition_status'] for r in by_url.values())),'publishedAdded':0,'allPilotValuesPendingReview':True,'pilotByCity':dict(Counter(r['city'] for r in trial)),'pilotByPopulation':dict(Counter(r['population'] for r in trial))}
    (M/'pilot_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':build()
