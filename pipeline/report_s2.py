"""Persist collection progress, gaps and next actions from actual S2 outputs."""
import csv,json
from collections import Counter,defaultdict
from pathlib import Path
from backend.config import ROOT
from pipeline.acquisition import load,now
from pipeline.review_s2 import csvout
O=ROOT/'data/processed/v3/s2';M=ROOT/'data/manifests'
def csvread(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def run():
 q=json.loads((O/'quality.json').read_text());matrix=csvread(O/'municipal_availability.csv');facts=csvread(O/'facts_draft.csv');states={(r['city'],r['year'],r['population'],r['indicator']):r['status'] for r in matrix}
 progress=[]
 for r in facts:
  municipal=r['city']==r['region'] and r['population'] in ['城镇','农村'];status=states[(r['city'],r['year'],r['population'],r['indicator'])] if municipal else 'all_resident_pending_matrix' if r['population']=='全体' else 'district_pending_boundary_matrix'
  progress.append({k:r[k] for k in ['city','region','year','period','frequency','population','indicator','value','unit','statistic','source_url','source_file','source_sha256','source_locator']}|{'review_status':status,'formal_time_window':2020<=int(r['year'])<=2025,'counts_as_final_acceptance':False,'publication':'S2_offline_draft'})
 write(M/'collection_progress_s2.csv',progress)
 gaps=[]
 for r in matrix:
  if r['status']!='missing':continue
  r=dict(r);year=int(r['year']);r['next_action']='Locate explicit2025 urban/rural category tables; all-resident release is insufficient' if year==2025 else 'Find unified-definition2013 categories in official city survey/yearbook; older net/cash survey not interchangeable' if year==2013 else 'Review saved official table extraction anomalies / seek native official alternative';gaps.append(r)
 write(O/'municipal_missing_cells.csv',gaps)
 districts=[r for r in facts if r['region']!=r['city']];summary={'generatedAt':now(),'scope':'S2 draft and evidence, not live MySQL publication','rawDownloadStates':dict(Counter(r['status'] for r in load().values())),'municipal':q['scopes'],'draftUniqueFacts':len(facts),'municipalAvailableFacts':sum(r['city']==r['region'] and r['population'] in ['城镇','农村'] for r in facts),'districtDraftUniqueFacts':len(districts),'districtByCity':dict(Counter(r['city'] for r in districts)),'allResidentDraftFacts':sum(r['population']=='全体' for r in facts),'missing2025Structure':sum(int(r['year'])==2025 for r in gaps),'missing2013Structure':sum(int(r['year'])==2013 for r in gaps),'newFinalDatabasePublished':0,'nextActions':[{'priority':'P0','task':'Review remaining OCR cells and all source conflicts; native amounts and manual exceptions are separate from automated evidence'},{'priority':'P0','task':'Obtain missing2025 urban/rural structure and unified2013 structure; do not infer from all residents or net/cash income'},{'priority':'P0','task':'2023 CQ yearbook native TOC unavailable; Wulong2025/2023 images acquired, use targeted OCR with cache'},{'priority':'P0','task':'Mentougou2023 PDF transfer failed; retry explicitly with bounded transfer or use other official archive; existing2024/2025 retained'},{'priority':'P0','task':'Confirm district/whole-resident acceptance matrix and region aliases before final counting; official withheld rural cells retained as evidence'},{'priority':'P1','task':'S4 transaction-safe database publication and S6 frontend historical scope integration; current V2 snapshot preserved'}]}
 (M/'s2_collection_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2));print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':run()
