import csv,io,json,subprocess,sys,threading,uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated,Literal
from fastapi import FastAPI,Depends,HTTPException,Query,BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select,func,text
from sqlalchemy.orm import Session as DbSession
from .bootstrap import bootstrap
from .config import ROOT,settings
from .library import router as library_router
from .chat import router as chat_router
from .database import get_db,Session
from .models import Observation,DatasetSnapshot,PipelineRun,QualityIssue,now
from .publication import dashboard_view, seed_local_dashboard
from .publication_history import router as publication_router
from .uploads import interrupt_jobs, router as uploads_router

@asynccontextmanager
async def lifespan(app):
    bootstrap()
    interrupt_jobs()
    if settings.uses_sqlite:
        seed_local_dashboard()
    # A killed process must not remain falsely marked as running after restart.
    with Session.begin() as db:
        for job in db.scalars(select(PipelineRun).where(PipelineRun.status.in_(['running','queued']))):
            job.status='interrupted';job.finished_at=now();job.current_stage='服务重启，运行已中断'
    yield

app=FastAPI(title='城乡之间研究数据 API',version='2.0.0',lifespan=lifespan)
app.include_router(uploads_router)
app.include_router(chat_router)
app.include_router(library_router)
app.include_router(publication_router)
app.add_middleware(CORSMiddleware,allow_origins=['http://127.0.0.1:5173','http://localhost:5173'],allow_methods=['GET','POST'],allow_headers=['Content-Type'])
Db=Annotated[DbSession,Depends(get_db)]
lock=threading.Lock()

def snapshot(db):
    row=db.get(DatasetSnapshot,'research')
    if not row:raise HTTPException(503,'尚无已发布研究数据，请先运行 Spark 清洗')
    return row

@app.get('/api/health')
def health(db:Db):
    db.execute(text('SELECT 1'))
    row=db.get(DatasetSnapshot,'research')
    return {'status':'ok','database':'SQLite' if settings.uses_sqlite else 'MySQL','datasetVersion':row.version if row else None,'facts':db.scalar(select(func.count()).select_from(Observation))}

@app.get('/api/research/scopes')
def research_scopes(db:Db):
    from .s1_metadata import metadata
    result=metadata()
    row=snapshot(db);payload=row.payload;quality=payload.get('quality',{})
    # Static S1/S2 reports remain audit history.  This block reports what the
    # currently published snapshot and fact table actually contain.
    result['livePublication']={
        'status':'current','source':'dataset_snapshot:research',
        'result':{
            'version':row.version,'updatedAt':row.updated_at.isoformat(),
            'researchWindow':payload.get('meta',{}).get('researchWindow'),
            'facts':db.scalar(select(func.count()).select_from(Observation)),
            'coreFactRows':quality.get('coreFactRows'),'cleanedRows':quality.get('cleanedRows'),
            'targetRows':quality.get('targetRows'),'targetReached':quality.get('targetReached'),
            'minimumCompleteness':result.get('minimumCompleteness'),
            'coreCoverage':quality.get('coreCoverage'),
            'consumptionStructureCoverage':quality.get('consumptionStructureCoverage'),
            'countDefinition':quality.get('countDefinition'),'warnings':quality.get('warnings',[]),
        },
    }
    return result

@app.get('/api/dashboard')
def dashboard(db:Db):return dashboard_view(snapshot(db).payload)

@app.get('/api/quality')
def quality(db:Db):return snapshot(db).payload['quality']

@app.get('/api/analysis/clusters')
def clusters(db:Db):return snapshot(db).payload['clustering']

@app.get('/api/sources')
def sources(db:Db):return snapshot(db).payload['sources']

def query_facts(city=None,start=2013,end=2025,population=None,indicator=None,scope=None,region=None,frequency=None):
    if start>end:raise HTTPException(422,'起始年份不能大于结束年份')
    q=select(Observation).where(Observation.year.between(start,end))
    if city:q=q.where(Observation.city==city)
    if region:q=q.where(Observation.region==region)
    if population:q=q.where(Observation.population==population)
    if indicator:q=q.where(Observation.indicator.contains(indicator,autoescape=True))
    if scope:q=q.where(Observation.scope==scope)
    if frequency:q=q.where(Observation.frequency==frequency)
    return q.order_by(Observation.city,Observation.year,Observation.population,Observation.indicator,Observation.region,Observation.key)

def serialize(row):return {c.name:getattr(row,c.name) for c in Observation.__table__.columns}

@app.get('/api/observations')
def observations(db:Db,city:str|None=None,start:int=Query(2013,ge=2013,le=2025),end:int=Query(2025,ge=2013,le=2025),population:str|None=None,indicator:str|None=None,scope:str|None=None,region:str|None=None,frequency:Literal["annual","quarterly","monthly"]|None=None,page:int=Query(1,ge=1),page_size:int=Query(50,ge=1,le=200)):
    q=query_facts(city,start,end,population,indicator,scope,region,frequency)
    total=db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    return {'items':[serialize(r) for r in db.scalars(q.offset((page-1)*page_size).limit(page_size))],'total':total,'page':page,'pageSize':page_size,'countDefinition':'指标事实记录，不是住户样本'}

@app.get('/api/export')
def export(db:Db,city:str|None=None,start:int=Query(2013,ge=2013,le=2025),end:int=Query(2025,ge=2013,le=2025),population:str|None=None,indicator:str|None=None,scope:str|None=None,region:str|None=None,frequency:Literal["annual","quarterly","monthly"]|None=None):
    rows=[serialize(r) for r in db.scalars(query_facts(city,start,end,population,indicator,scope,region,frequency))]
    fields=['city','region','year','period','frequency','population','indicator','value','unit','statistic','scope','source_url','source_locator','verification','dataset_version']
    def stream():
        yield '\ufeff';buffer=io.StringIO();writer=csv.DictWriter(buffer,fieldnames=fields,extrasaction='ignore');writer.writeheader();yield buffer.getvalue();buffer.seek(0);buffer.truncate(0)
        for row in rows:
            writer.writerow(row);yield buffer.getvalue();buffer.seek(0);buffer.truncate(0)
    label = frequency or 'all'
    return StreamingResponse(stream(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':f'attachment; filename="research_facts_{start}_{end}_{label}.csv"','X-Record-Count':str(len(rows))})

def run_dict(row):return {'id':row.id,'status':row.status,'startedAt':row.started_at.isoformat()+'Z','finishedAt':row.finished_at.isoformat()+'Z' if row.finished_at else None,'currentStage':row.current_stage,'stages':row.stages,'summary':row.summary,'error':row.error}

@app.get('/api/pipeline/runs')
def runs(db:Db):return [run_dict(r) for r in db.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(20))]

@app.get('/api/pipeline/runs/{run_id}')
def run_status(run_id:str,db:Db):
    row=db.get(PipelineRun,run_id)
    if not row:raise HTTPException(404,'运行不存在')
    return run_dict(row)

def worker(run_id):
    try:
        log=ROOT/'.runtime'/f'pipeline-{run_id}.log';log.parent.mkdir(exist_ok=True)
        with log.open('w') as f:
            python = str((ROOT / settings.spark_python).resolve()) if settings.spark_python else sys.executable
            process=subprocess.run([python,'-X','utf8','-m','pipeline.run','--run-id',run_id],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=900)
        if process.returncode:
            with Session.begin() as db:
                row=db.get(PipelineRun,run_id)
                if row.status not in ['failed','succeeded']:row.status='failed';row.error='Spark 子进程执行失败，请检查本地运行日志';row.finished_at=now()
    except Exception:
        with Session.begin() as db:
            row=db.get(PipelineRun,run_id);row.status='failed';row.error='清洗子进程未正常完成，请检查本地运行日志';row.finished_at=now()
    finally:lock.release()

@app.post('/api/pipeline/runs',status_code=202)
def start_run(tasks:BackgroundTasks,db:Db):
    if not lock.acquire(blocking=False):raise HTTPException(409,'已有清洗任务在运行')
    try:
        run_id=str(uuid.uuid4());row=PipelineRun(id=run_id,status='queued');db.add(row);db.commit();tasks.add_task(worker,run_id);return run_dict(row)
    except Exception:lock.release();raise

@app.get('/api/quality/issues')
def issues(db:Db):
    run_id=snapshot(db).payload['quality']['runId']
    return [{'kind':i.kind,'key':i.observation_key,'details':i.details} for i in db.scalars(select(QualityIssue).where(QualityIssue.run_id==run_id).limit(100))]

if (ROOT/'dist/index.html').exists():app.mount('/',StaticFiles(directory=ROOT/'dist',html=True),name='frontend')
