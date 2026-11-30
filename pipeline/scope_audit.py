"""S1 dual-scope real Spark audit, no SQL publication or model replacement."""
import argparse,hashlib,json,os,sys
from collections import Counter
from pathlib import Path
from pyspark.sql import SparkSession,functions as F,types as T,Window
from backend.config import ROOT
from backend.research import load_research,research_scope
from pipeline.run import FIELDS,evidence_ok
from pipeline.cleaning import normalize_and_validate

def audit():
    spec=load_research();original=json.loads((ROOT/'public/data/dashboard.json').read_text());sources={s['id']:s for s in original['sources']}
    # Reuse prepare in an isolated filesystem destination instead of changing
    # the active warehouse staging cache.
    from pipeline.prepare import prepare
    path,_,_=prepare(output_path=ROOT/'outputs/v3/s1/audit_staging.jsonl')
    records=[]
    for line in path.read_text().splitlines():
        row=json.loads(line);row['_source_ok']=evidence_ok(row)
        records.append({k:str(row[k]) if k!='_source_ok' and row.get(k) is not None else row.get(k) for k in FIELDS+['_source_ok']})
    schema=T.StructType([T.StructField(k,T.StringType()) for k in FIELDS]+[T.StructField('_source_ok',T.BooleanType(),False)])
    os.environ['SPARK_LOCAL_IP']='127.0.0.1';os.environ['PYSPARK_PYTHON']=sys.executable
    spark=SparkSession.builder.master('local[2]').appName('V3S1DualScopeAudit').config('spark.ui.enabled','false').config('spark.driver.bindAddress','127.0.0.1').config('spark.sql.shuffle.partitions','4').getOrCreate();spark.sparkContext.setLogLevel('ERROR')
    result={'configHash':spec['configHash'],'engine':spark.version,'publishedToDatabase':False,'scopes':{}}
    try:
        raw=spark.createDataFrame(records,schema)
        history=json.loads((ROOT/'data/manifests/historical_review_summary.json').read_text());assert history['count']==112
        for scope in ['formal','extended']:
            frame,valid=normalize_and_validate(raw,scope)
            candidate=frame.filter(valid)
            clean=candidate.withColumn('_rank',F.row_number().over(Window.partitionBy('key').orderBy('priority',F.desc('publication_year'),'source_url'))).filter('_rank=1')
            rows=[r.asDict() for r in clean.collect()]
            # Only existing evidence-reviewed municipal urban/rural annual raw
            # facts qualify in this S1 audit. Trials remain entirely separate.
            accepted=[r for r in rows if '待' not in r['verification'] and r['region']==r['city'] and r['population'] in ['城镇','农村'] and r['frequency']=='annual' and r['statistic']=='level' and r['indicator'] in spec['coreIndicators']]
            window=research_scope(scope);expected=4*(window['endYear']-window['startYear']+1)*2*14
            value={'startYear':window['startYear'],'endYear':window['endYear'],'candidateRows':candidate.count(),'uniqueCleanedRows':len(rows),'duplicateVersions':candidate.count()-len(rows),'evidenceReviewedEligibleMunicipalRows':len(accepted),'pendingOrNotInConfirmedMatrix':len(rows)-len(accepted),'municipalExpectedSlots':expected,'municipalEvidenceCoverage':len(accepted)/expected,'matrixStatus':'collection_matrix; final district acceptance denominator pending','targetReached':len(accepted)>=spec['targetRows'] and len(accepted)/expected>=spec['minimumCompleteness'],'gapTo8000':max(0,spec['targetRows']-len(accepted)),'byCity':dict(Counter(r['city'] for r in accepted))}
            if scope=='extended':value.update(approvedForFormalAcceptance=False)
            result['scopes'][scope]=value
        out=ROOT/'data/manifests/scope_audit.json';out.write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False))
    finally:spark.stop()
    return result
if __name__=='__main__':audit()
