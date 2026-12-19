"""Run the real local Spark pipeline. Never manufacture rows to hit a count."""
import argparse,csv,hashlib,json,os,sys,time,traceback,uuid,shutil,math
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlparse
from sqlalchemy import delete
from pyspark.sql import SparkSession,functions as F,types as T,Window
from backend.config import ROOT,settings
from backend.publication import build_panel,build_snapshot
from backend.database import Session
from backend.bootstrap import bootstrap
from backend.models import Observation,DatasetSnapshot,PipelineRun,SourceVersion,QualityIssue,now
from backend.publication_history import archive_path, preserve_current_release, register_release
from pipeline.prepare import prepare
from pipeline.analysis import clustering
from pipeline.spark_io import configure_local_spark, read_json_frame

FIELDS=['city','region','year','period','frequency','population','indicator','value','unit','statistic','scope','source_url','source_file','source_locator','source_sha256','verification','priority','publication_year']
from pipeline.cleaning import normalize_and_validate,KEY_FIELDS

def json_safe(value):
    if isinstance(value,float) and not math.isfinite(value):return str(value)
    if isinstance(value,dict):return {k:json_safe(v) for k,v in value.items()}
    if isinstance(value,list):return [json_safe(v) for v in value]
    return value

def evidence_ok(r):
    try:
        host=urlparse(r['source_url']).hostname or ''
        path=(ROOT/r['source_file']).resolve()
        if not path.is_relative_to(ROOT/'data'):return False
        return (host.endswith('.gov.cn') or host.endswith('.stats.gov.cn')) and hashlib.sha256(path.read_bytes()).hexdigest()==r['source_sha256']
    except (OSError,KeyError,TypeError):return False

def update_run(run_id,**values):
    with Session.begin() as db:
        run=db.get(PipelineRun,run_id)
        for k,v in values.items():setattr(run,k,v)

def export_parquet(clean, rows, destination):
    if os.name != 'nt':
        clean.drop('_source_ok','priority','publication_year').write.mode('overwrite').parquet(destination.as_uri())
        return
    # Spark still computes and verifies every row. Use a local writer on Windows
    # so Hadoop's native winutils binaries are not a publishing dependency.
    import pyarrow as pa
    import pyarrow.parquet as pq

    columns = [name for name in clean.columns if name not in {'_source_ok', 'priority', 'publication_year'}]
    table = pa.Table.from_pylist([{name: row[name] for name in columns} for row in rows])
    destination.mkdir(exist_ok=True)
    pq.write_table(table, destination / 'part-00000.parquet')


def run_pipeline(run_id):
    bootstrap()
    with Session.begin() as db:
        if db.get(PipelineRun,run_id) is None:db.add(PipelineRun(id=run_id,status='running',current_stage='准备数据'))
    stages=[];spark=None
    def stage(name,started,**metrics):
        stages.append({'name':name,'seconds':round(time.perf_counter()-started,3),**metrics})
        update_run(run_id,stages=list(stages),current_stage=name,status='running')
        print(json.dumps(stages[-1],ensure_ascii=False),flush=True)
    try:
        start=time.perf_counter()
        with Session() as db:
            active=db.get(DatasetSnapshot,'research')
            reviewed=bool(active and active.payload.get('quality',{}).get('reviewedRelease'))
            reviewed_archive=archive_path(active.version) if reviewed else None
            expected=active.payload['quality']['cleanedRows'] if reviewed else None
        if reviewed and reviewed_archive is None:
            raise ValueError('已核实发布版本缺少事实存档')
        path,original,input_count=prepare(reviewed_csv=reviewed_archive)
        if reviewed and input_count!=expected:
            raise ValueError('已核实发布版本事实存档条数不一致')
        stage('原始来源与模式准备',start,inputRows=input_count)
        configure_local_spark()
        spark=(SparkSession.builder.master('local[2]').appName('UrbanRuralResearchCleaning').config('spark.ui.enabled','false').config('spark.driver.bindAddress','127.0.0.1').config('spark.sql.shuffle.partitions','4').config('spark.sql.session.timeZone','UTC').getOrCreate())
        spark.sparkContext.setLogLevel('ERROR')
        schema=T.StructType([T.StructField(f,T.StringType(),True) for f in FIELDS]+[T.StructField('_source_ok',T.BooleanType(),False)])
        staging=[]
        for line in path.read_text(encoding='utf-8').splitlines():
            row=json.loads(line);row['_source_ok']=evidence_ok(row)
            staging.append({k:str(row[k]) if k!='_source_ok' and row.get(k) is not None else row.get(k) for k in FIELDS+['_source_ok']})
        out=ROOT/'data/warehouse'/run_id
        out.mkdir(parents=True,exist_ok=True)
        df=read_json_frame(spark, staging, out/'verified-staging.jsonl', schema)
        update_run(run_id,current_stage='Spark 类型、口径与来源校验')
        start=time.perf_counter()
        spec=json.loads((ROOT/'config/research.json').read_text(encoding='utf-8'))
        formal_start,formal_end=spec['startYear'],spec['endYear']
        df,valid=normalize_and_validate(df, "formal")
        # Outside the formal period is archived, never counted as a cleaning error.
        historical=0 if reviewed else df.filter(F.col('year')<formal_start).count()
        rejected=df.filter(~valid if reviewed else ((~valid)&F.coalesce(~(F.col('year')<formal_start),F.lit(True)))).collect()
        if reviewed and rejected:
            raise ValueError(f'已核实事实复验失败：{len(rejected)} 条')
        good=df.filter(valid).cache();valid_before=good.count()
        stage('Spark 类型、口径与来源校验',start,validRows=valid_before,rejectedRows=len(rejected),historicalExcluded=historical)
        start=time.perf_counter()
        conflicts=good.groupBy('key').agg(F.countDistinct('value').alias('differentValues')).filter('differentValues > 1').collect()
        window=Window.partitionBy('key').orderBy(F.col('priority').asc(),F.col('publication_year').desc(),F.col('source_url').asc())
        clean=good.withColumn('_rank',F.row_number().over(window)).filter('_rank=1').drop('_rank').cache()
        cleaned=clean.orderBy('city','year','indicator','population').collect();versions=good.collect()
        stage('Spark 唯一键去重与版本选择',start,uniqueRows=len(cleaned),duplicateVersions=valid_before-len(cleaned),conflictKeys=len(conflicts))
        rows=[r.asDict() for r in cleaned]
        start=time.perf_counter()
        if reviewed and len(rows)!=expected:
            raise ValueError('已核实事实复验后业务键数量不一致')
        core_rows=[r for r in rows if r['scope']=='core']
        panel=build_panel(rows, original, formal_start)
        wide=[r for r in panel[0] if formal_start<=r['year']<=formal_end]
        stage('研究期指标与固定熵权计算',start,cityYearObservations=len(wide),populationYearObservations=len(wide)*2)
        start=time.perf_counter();model=clustering(spark,wide,out/'model-input.jsonl')
        stage('Spark MLlib 探索性聚类与轮廓评估',start,samples=model['sampleCount'],selectedK=model['selectedK'],silhouette=round(model['silhouette'],6))
        core_level=[r for r in core_rows if r['region']==r['city'] and r['frequency']=='annual' and r['statistic']=='level']
        totals_count=sum(r['indicator'] in ['可支配收入','消费支出'] and r['population'] in ['城镇','农村'] for r in core_level)
        structure_count=sum(r['indicator'].startswith('消费构成/') and r['population'] in ['城镇','农村'] for r in core_level)
        years_count=formal_end-formal_start+1
        core_expected=4*years_count*4
        structure_expected=4*years_count*8*2
        quality={'runId':run_id,'engine':f'Apache Spark {spark.version}','executionMode':'local[2]（单机）','rawRows':input_count,'validBeforeDedup':valid_before,'cleanedRows':len(rows),'coreFactRows':len(core_rows),'auxiliaryFactRows':len(rows)-len(core_rows),'historicalExcluded':historical,'rejectedRows':len(rejected),'duplicateVersions':valid_before-len(rows),'sourceConflictKeys':len(conflicts),'targetRows':spec['targetRows'],'targetReached':len(core_rows)>=spec['targetRows'],'countDefinition':spec['countDefinition'],'teacherSampleDefinitionConfirmed':spec['sampleDefinitionConfirmed'],'coreCoverage':{'actual':totals_count,'expected':core_expected,'percent':totals_count/core_expected*100},'consumptionStructureCoverage':{'actual':structure_count,'expected':structure_expected,'percent':structure_count/structure_expected*100},'imputedRows':0,'independentCityYearCount':len(wide),'populationYearCount':len(wide)*2,'warnings':['价格等辅助数据不计入收支核心事实达标数','未对缺失值虚构填补；真实疫情异常不自动剔除']}
        if not quality['targetReached']:quality['warnings'].append(f'核心事实记录尚未达到8000条，当前{len(core_rows)}条')
        if reviewed:
            quality.update(reviewedRelease=True, auxiliaryFactRows=sum(r['scope']=='auxiliary' for r in rows),
                           countDefinition=spec['countDefinition'])
        storage='SQLite' if settings.uses_sqlite else 'MySQL'
        snapshot=build_snapshot(original,panel,quality,model,f'{storage} → FastAPI')
        start=time.perf_counter()
        update_run(run_id,current_stage='Parquet / CSV 导出与数据库事务入库')
        export_parquet(clean, rows, out/'facts.parquet')
        with (out/'facts_clean.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=[k for k in rows[0] if k not in ['_source_ok']]);w.writeheader();w.writerows({k:v for k,v in r.items() if k!='_source_ok'} for r in rows)
        (out/'quality.json').write_text(json.dumps(quality,ensure_ascii=False,indent=2),encoding='utf-8')
        (out/'clustering.json').write_text(json.dumps(model,ensure_ascii=False,indent=2),encoding='utf-8')
        (out/'rejected.json').write_text(json.dumps([json_safe(r.asDict()) for r in rejected],ensure_ascii=False,indent=2),encoding='utf-8')
        with Session.begin() as db:
            saved=db.get(DatasetSnapshot,'research',with_for_update=True)
            if saved and saved.version != run_id:
                preserve_current_release(db, saved)
            db.execute(delete(Observation))
            columns=set(Observation.__table__.columns.keys())
            for begin in range(0,len(rows),1000):db.add_all(Observation(**{k:v for k,v in {**r,'dataset_version':run_id}.items() if k in columns}) for r in rows[begin:begin+1000])
            for r in versions:db.add(SourceVersion(observation_key=r['key'],run_id=run_id,payload=r.asDict()))
            for r in rejected:db.add(QualityIssue(run_id=run_id,kind='invalid_or_out_of_scope',observation_key=r['key'],details=json_safe(r.asDict())))
            for r in conflicts:db.add(QualityIssue(run_id=run_id,kind='source_value_conflict',observation_key=r['key'],details=json_safe(r.asDict())))
            published_at = now()
            if saved:saved.payload=snapshot;saved.version=run_id;saved.updated_at=published_at
            else:db.add(DatasetSnapshot(name='research',version=run_id,payload=snapshot,updated_at=published_at))
            register_release(db, run_id, len(rows), published_at)
        published=ROOT/'data/processed/v2';published.mkdir(parents=True,exist_ok=True)
        for filename in ['facts_clean.csv','quality.json','clustering.json','rejected.json']:
            temp=published/(filename+'.tmp');shutil.copyfile(out/filename,temp);temp.replace(published/filename)
        stage('Parquet / CSV 导出与数据库事务入库',start,writtenRows=len(rows))
        update_run(run_id,status='succeeded',current_stage='完成',finished_at=now(),summary=quality,stages=list(stages))
        print(json.dumps({'status':'succeeded','cleaned':len(rows),'core':len(core_rows),'targetReached':quality['targetReached']},ensure_ascii=False),flush=True)
    except Exception as exc:
        traceback.print_exc()
        update_run(run_id,status='failed',current_stage='失败',finished_at=now(),error=f'{type(exc).__name__}：{str(exc).splitlines()[0][:160] if str(exc) else "无额外信息"}。详情见 .runtime/pipeline-{run_id}.log',stages=list(stages))
        raise
    finally:
        if spark:spark.stop()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run-id',default=str(uuid.uuid4()));args=p.parse_args();run_pipeline(args.run_id)
