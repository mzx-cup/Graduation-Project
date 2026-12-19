"""Reproducible candidate review and explicit source-discrepancy decisions."""
import csv,json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from backend.config import ROOT
from pipeline.acquisition import sha
from pipeline.prepare import make
from backend.research import load_research
O=ROOT/'data/processed/v3/s2';M=ROOT/'data/manifests'
def csvout(name,rows):
    p=O/name
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def key(r):return tuple(str(r[k]) for k in ['city','region','year','frequency','population','indicator','unit','statistic'])
def readrows(p):return [json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]
def run():
    O.mkdir(parents=True,exist_ok=True);spec=load_research();trials=[r for f in sorted((ROOT/'data/trials/s1').glob('*.jsonl')) for r in readrows(f)]
    corroboration=defaultdict(list)
    for r in readrows(O/'nbs_structure_candidates.jsonl'):corroboration[key(r)].append(r)
    old=json.loads((ROOT/'public/data/dashboard.json').read_text(encoding='utf-8'));source={s['id']:s for s in old['sources']}
    for r in old['records']:
        for metric,pop,ind in [('urbanIncome','城镇','可支配收入'),('ruralIncome','农村','可支配收入'),('urbanConsumption','城镇','消费支出'),('ruralConsumption','农村','消费支出')]:
            k=(r['city'],r['city'],str(r['year']),'annual',pop,ind,'元/人','level');corroboration[k].append({'value':r[metric],'source_sha256':'archived_official_total'})
    decisions=json.loads((ROOT/'data/raw_v3/s2/manual_review_decisions.json').read_text(encoding='utf-8'));manual=[]
    for d in decisions['decisions']:
        p=ROOT/d['source_file'];assert sha(p)==d['source_sha256']
        if d.get('emit',True):
            src={'url':d['source_url'],'localFile':d['source_file'],'sha256':d['source_sha256']}
            assert abs(sum(d['values'][1:])-d['values'][0])<=4
            for indicator,value in zip(d['indicators'],d['values']):
                r=make(d['city'],d['year'],d['population'],indicator,value,src,f'表{d["table"]}；{d["year"]}年金额；{d["population"]}；{indicator}；S2原图目读','core');r.update(publication_year=2025,priority=20,verification='S2原图逐格目读确认9格；单位年列/分项和核对');manual.append(r)
    (O/'manual_verified_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in manual),encoding='utf-8')
    review=[]
    for r in trials:
        valid=sha(ROOT/r['source_file'])==r['source_sha256'] and r['indicator'] in spec['coreIndicators'] and r['unit']=='元/人' and r['statistic']=='level' and r['frequency']=='annual' and r['period']==r['year']
        assert valid,(r,'source/schema invalid')
        same=[v for v in corroboration[key(r)] if v['source_sha256']!=r['source_sha256']]
        agree=[v for v in same if abs(float(v['value'])-float(r['value']))<=.5000001]
        status='cross_source_amount_checked_pending_final' if agree else 'source_schema_checked_pending_final'
        if same and not agree:status='source_difference_pending'
        if r['population']=='全体':status='all_resident_separate_pending_matrix'
        review.append({'city':r['city'],'region':r['region'],'year':r['year'],'population':r['population'],'indicator':r['indicator'],'value':r['value'],'unit':r['unit'],'source_url':r['source_url'],'source_file':r['source_file'],'source_sha256':r['source_sha256'],'source_locator':r['source_locator'],'review_status':status,'independent_matching_sources':len(agree),'formal_final_acceptance':False})
    csvout('s1_candidate_review.csv',review)
    with (M/'trial_source_differences.csv').open(encoding='utf-8-sig') as f:diffs=list(csv.DictReader(f))
    for r in diffs:
        compatible=abs(Decimal(r['selectedValue'])-Decimal(r['trialValue']))<=Decimal('.5')
        r.update(review_status='compatible_with_lower_printed_precision' if compatible else 'source_amount_difference_unresolved_revision_basis',decision='retain_original_primary; keep_alternative_source; never_average',reason='within half a yuan; not evidence of an error or a revision' if compatible else 'exceeds half-unit rounding; no official revision basis obtained; exclude conflicting alternative from final acceptance')
    csvout('source_difference_review.csv',diffs)
    summary={'s1RowsReviewed':len(review),'sourceAndSchemaChecksPassed':len(review),'crossSourceChecked':sum(r['review_status']=='cross_source_amount_checked_pending_final' for r in review),'manualNewCells':len(manual),'precisionCompatibleDifferences':sum(r['review_status']=='compatible_with_lower_printed_precision' for r in diffs),'unresolvedSourceDifferences':sum(r['review_status']!='compatible_with_lower_printed_precision' for r in diffs),'noBlanketManualApproval':True}
    (O/'review_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':run()
