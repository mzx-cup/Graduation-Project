"""Real Spark draft municipal panel. No MySQL publication or imputation."""
import csv,hashlib,json,os
from collections import Counter
from pathlib import Path
os.environ.setdefault('SPARK_LOCAL_IP','127.0.0.1')
from pyspark.sql import SparkSession,functions as F,Window
from backend.config import ROOT
from backend.research import load_research
from pipeline.prepare import prepare
from pipeline.cleaning import normalize_and_validate,KEY_FIELDS
from pipeline.review_s2 import readrows,key,csvout
from pipeline.acquisition import sha
O=ROOT/'data/processed/v3/s2'
def run():
    O.mkdir(parents=True,exist_ok=True);spec=load_research();path,old,n=prepare(O/'legacy_input.jsonl');rows=readrows(path)
    for r in rows:r['_selection_rank']=0
    for f in sorted((ROOT/'data/trials/s1').glob('*.jsonl')):
        rows += [{**r,'_selection_rank':3} for r in readrows(f)]
    for name in ['nbs_structure_candidates.jsonl','manual_verified_candidates.jsonl','release_2025_candidates.jsonl','district_native_candidates.jsonl','chongqing_native_candidates.jsonl','beijing_2025_candidates.jsonl','shanghai_native_candidates.jsonl']:
        rows += [{**r,'_selection_rank':1 if name!='nbs_structure_candidates.jsonl' else 2} for r in readrows(O/name)]
    # First validate every source hash once; do not trust a caller-provided true flag.
    source_checks={r['source_file']:sha(ROOT/r['source_file']) for r in rows}
    for r in rows:r['_source_ok']=source_checks[r['source_file']]==r['source_sha256']
    inputfile=O/'all_source_versions.jsonl';inputfile.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    spark=SparkSession.builder.master('local[2]').appName('V3-S2-municipal-panel').config('spark.ui.enabled','false').config('spark.sql.shuffle.partitions','2').getOrCreate();spark.sparkContext.setLogLevel('ERROR')
    try:
        df=spark.read.json(str(inputfile));norm,valid=normalize_and_validate(df,'extended')
        dictionary=F.col('indicator').isin(spec['coreIndicators'])&(F.col('unit')=='元/人')&(F.col('statistic')=='level')&(F.col('frequency')=='annual')
        accepted=norm.filter(valid&dictionary);rejected=norm.filter(~(valid&dictionary));rejects=[r.asDict() for r in rejected.collect()]
        # Preserve the original source selection on ties; all source versions remain auditable.
        window=Window.partitionBy('key').orderBy(F.col('_selection_rank'),F.col('priority'),F.col('publication_year').desc(),F.col('source_url'),F.col('value'))
        clean=accepted.withColumn('_n',F.row_number().over(window)).filter('_n=1').drop('_n');selected=[r.asDict() for r in clean.collect()]
        clean.write.mode('overwrite').parquet(str(O/'facts_draft.parquet'))
        selected.sort(key=key);csvout('facts_draft.csv',[{k:v for k,v in r.items() if k!='_source_ok'} for r in selected])
        (O/'rejected.json').write_text(json.dumps(rejects,ensure_ascii=False,indent=2))
        municipal={key(r):r for r in selected if r['city']==r['region'] and r['population'] in ['城镇','农村']}
        # Final verification is tracked per selected value, never inferred just from multi-OCR agreement.
        reviewed={}
        for r in readrows(path):
            if '待' not in r['verification']:reviewed.setdefault(key(r),[]).append(float(r['value']))
        for name in ['manual_verified_candidates.jsonl','release_2025_candidates.jsonl','chongqing_native_candidates.jsonl','beijing_2025_candidates.jsonl','shanghai_native_candidates.jsonl']:
            for r in readrows(O/name):
                if r['population']!='全体' and r['region']==r['city'] and '待' not in r['verification']:reviewed.setdefault(key(r),[]).append(float(r['value']))
        # Keep every differing source amount visible; no average or implicit
        # replacement of a legacy primary value is used to settle a conflict.
        from collections import defaultdict
        versions=defaultdict(dict)
        for r in rows:versions[key(r)][(r['source_sha256'],str(r['value']),r['source_url'])]=r
        conflicts=[]
        for selected_row in selected:
            for other in versions[key(selected_row)].values():
                delta=float(other['value'])-float(selected_row['value'])
                if abs(delta)<1e-8:continue
                conflicts.append({'city':selected_row['city'],'region':selected_row['region'],'year':selected_row['year'],'population':selected_row['population'],'indicator':selected_row['indicator'],'selected_value':selected_row['value'],'alternative_value':other['value'],'difference':delta,'selected_source':selected_row['source_url'],'alternative_source':other['source_url'],'status':'primary_preserved_alternative_pending_adjudication; no_average'})
        if conflicts:csvout('all_source_conflicts.csv',conflicts)
        matrix=[]
        for city in old['meta']['cities']:
            for year in range(2013,2026):
                for pop in ['城镇','农村']:
                    for indicator in spec['coreIndicators']:
                        k=(city,city,str(year),'annual',pop,indicator,'元/人','level');r=municipal.get(k)
                        evidence=bool(r and any(abs(float(r['value'])-v)<1e-8 for v in reviewed.get(k,[])))
                        matrix.append({'city':city,'region':city,'year':year,'frequency':'annual','population':pop,'indicator':indicator,'unit':'元/人','statistic':'level','value':r['value'] if r else '', 'source_url':r['source_url'] if r else '', 'source_file':r['source_file'] if r else '', 'source_sha256':r['source_sha256'] if r else '', 'source_locator':r['source_locator'] if r else '', 'status':'evidence_reviewed' if evidence else 'available_pending_final_review' if r else 'missing','formal_scope':year>=2020,'failure_reason':'' if r else 'No verified extract for this expected cell; see acquisition and extraction anomalies','publication':'S2_offline_draft_not_database_snapshot'})
        csvout('municipal_availability.csv',matrix)
        panel=[]
        for city in old['meta']['cities']:
            for year in range(2013,2026):
                r={'city':city,'year':year,'formal_scope':year>=2020,'unit':'元/人','price_basis':'nominal','scope':'municipal resident household survey'}
                for name,pop,indicator in [('urban_income','城镇','可支配收入'),('rural_income','农村','可支配收入'),('urban_consumption','城镇','消费支出'),('rural_consumption','农村','消费支出')]:
                    fact=municipal.get((city,city,str(year),'annual',pop,indicator,'元/人','level'));r[name]=fact['value'] if fact else '';r[name+'_source_url']=fact['source_url'] if fact else '';r[name+'_source_sha256']=fact['source_sha256'] if fact else ''
                panel.append(r)
        csvout('municipal_panel_2013_2025.csv',panel)
        scope_stats={}
        for scope,start in [('formal',2020),('extended',2013)]:
            cells=[r for r in matrix if r['year']>=start];scope_stats[scope]={'years':[start,2025],'expectedCells':len(cells),'availableCells':sum(r['value']!='' for r in cells),'evidenceReviewedCells':sum(r['status']=='evidence_reviewed' for r in cells),'pendingCells':sum(r['status']=='available_pending_final_review' for r in cells),'missingCells':sum(r['status']=='missing' for r in cells),'totalsAvailable':sum(r['value']!='' and r['indicator'] in ['可支配收入','消费支出'] for r in cells),'targetReached':False,'gapTo8000':8000-sum(r['status']=='evidence_reviewed' for r in cells)}
        report={'configHash':spec['configHash'],'engine':spark.version,'publishedToDatabase':False,'inputSourceVersions':len(rows),'acceptedSourceVersions':accepted.count(),'rejectedVersions':len(rejects),'uniqueDraftFacts':len(selected),'duplicateVersions':accepted.count()-len(selected),'municipalPanelRows':len(panel),'sourceAmountDifferences':len(conflicts),'scopes':scope_stats,'byYear':[{'year':y,'available':sum(r['year']==y and r['value']!='' for r in matrix),'reviewed':sum(r['year']==y and r['status']=='evidence_reviewed' for r in matrix),'expected':112} for y in range(2013,2026)],'sourceHashes':source_checks,'municipalPanelSha256':sha(O/'municipal_panel_2013_2025.csv'),'availabilitySha256':sha(O/'municipal_availability.csv')}
        (O/'quality.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='sourceHashes'},ensure_ascii=False))
    finally:spark.stop()
if __name__=='__main__':run()
