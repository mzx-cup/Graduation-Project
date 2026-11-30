"""S0 evidence/backup tool. Read-only against the active application database.

The restore drill creates only a new v3_s0_restore_* database. It refuses to
restore into the live database or a previously existing database. Credentials
are passed through a private temporary MySQL option file, never argv or logs.
"""
import argparse,csv,gzip,hashlib,json,os,shutil,subprocess,sys,tarfile,tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from sqlalchemy import MetaData,Table,create_engine,inspect,select,text
from backend.config import settings
from backend.database import engine

EXCLUDED={'.venv','node_modules','.runtime','.pytest_cache','__pycache__','.git','backups','outputs'}
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def stable(value):
    if isinstance(value,datetime):return value.isoformat()
    if isinstance(value,bytes):return value.hex()
    raise TypeError(type(value).__name__)
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=stable,allow_nan=False)
def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=stable)+'\n')
def files():
    for folder,dirs,names in os.walk(ROOT):
        dirs[:]=sorted(d for d in dirs if d not in EXCLUDED)
        for name in sorted(names):
            p=Path(folder)/name
            if name in {'.env','.DS_Store'} or p.is_symlink():continue
            yield p

def database_state(db_engine):
    schema={};counts={};hashes={};rows_by_table={}
    with db_engine.connect() as c:
        c.exec_driver_sql('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ');c.commit()
        with c.begin():
            for name in inspect(c).get_table_names():
                table=Table(name,MetaData(),autoload_with=c)
                query=select(table).order_by(*table.primary_key.columns)
                rows=[dict(r) for r in c.execute(query).mappings()]
                rows_by_table[name]=rows;counts[name]=len(rows)
                hashes[name]=hashlib.sha256(canonical(rows).encode()).hexdigest()
                schema[name]={'ddl':c.exec_driver_sql(f'SHOW CREATE TABLE `{name}`').first()[1],
                              'columns':[{'name':x.name,'type':str(x.type),'nullable':x.nullable,'primaryKey':x.primary_key} for x in table.columns],
                              'indexes':inspect(c).get_indexes(name)}
    return {'counts':counts,'tableHashes':hashes,'schema':schema},rows_by_table

def mysql_options():
    f=tempfile.NamedTemporaryFile(mode='w',prefix='graduation-s0-',delete=False)
    os.chmod(f.name,0o600)
    # MySQL option files require quoted values with backslash escapes.
    quote=lambda s:'"'+str(s).replace('\\','\\\\').replace('"','\\"').replace('\n','\\n').replace('\r','\\r')+'"'
    f.write('[client]\n'+''.join(f'{k}={quote(v)}\n' for k,v in {'host':settings.mysql_host,'port':settings.mysql_port,'user':settings.mysql_user,'password':settings.mysql_password.get_secret_value(),'protocol':'TCP','default-character-set':'utf8mb4'}.items()));f.close()
    return Path(f.name)

def capture():
    stamp=datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y%m%d-%H%M%S')
    out=ROOT/'backups/v3_s0'/stamp;out.mkdir(parents=True,mode=0o700);os.chmod(out,0o700)
    active=engine.connect()
    try:
        assert active.scalar(text("SELECT COUNT(*) FROM etl_run WHERE status IN ('running','queued')"))==0,'A pipeline is active; retry capture after it finishes'
    finally:active.close()
    before,rows=database_state(engine)
    manifest=[]
    with tarfile.open(out/'workspace.tar.gz','w:gz') as archive:
        for p in files():
            manifest.append({'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':digest(p)})
            archive.add(p,arcname=str(p.relative_to(ROOT)),recursive=False)
    write(out/'files.json',manifest);write(out/'database.json',before)
    with gzip.open(out/'database_rows.json.gz','wt',encoding='utf-8') as f:f.write(canonical(rows))
    option=mysql_options()
    try:
        binary=shutil.which('mysqldump') or '/usr/local/mysql/bin/mysqldump'
        with (out/'mysqldump.stderr.log').open('w') as errors:
            process=subprocess.Popen([binary,f'--defaults-extra-file={option}','--single-transaction','--no-tablespaces','--set-gtid-purged=OFF','--column-statistics=0','--routines','--triggers',settings.mysql_database],stdout=subprocess.PIPE,stderr=errors)
            with gzip.open(out/'database.sql.gz','wb') as f:shutil.copyfileobj(process.stdout,f)
            if process.wait():raise RuntimeError('mysqldump failed; inspect private backup log')
    finally:option.unlink()
    after,_=database_state(engine);assert before['tableHashes']==after['tableHashes'],'Database changed during capture'
    with tarfile.open(out/'workspace.tar.gz') as archive:
        for item in manifest:
            body=archive.extractfile(item['path']).read()
            assert hashlib.sha256(body).hexdigest()==item['sha256'],item['path']
    metadata={'createdAt':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'sourceDatabase':settings.mysql_database,'databasePort':settings.mysql_port,'tableCounts':before['counts'],'databaseUnchangedDuringCapture':True,'archivedFiles':len(manifest),'credentialsIncluded':False,'excluded':sorted(EXCLUDED|{'.env','.DS_Store'}),'artifacts':{name:digest(out/name) for name in ['workspace.tar.gz','database.sql.gz','database_rows.json.gz','files.json','database.json']}}
    write(out/'backup.json',metadata)
    print(str(out.relative_to(ROOT)));return out

def verify_restore(out):
    out=out.resolve();meta=json.loads((out/'backup.json').read_text())
    for name,sha in meta['artifacts'].items():assert digest(out/name)==sha,name
    name='v3_s0_restore_'+out.name.replace('-','_')
    assert name!=settings.mysql_database and name.replace('_','').isalnum()
    with engine.begin() as c:
        exists=c.scalar(text('SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name=:name'),{'name':name})
        if exists:raise RuntimeError('Restore database already exists; refusing to overwrite it')
        c.exec_driver_sql(f'CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
    options=mysql_options()
    try:
        binary=shutil.which('mysql') or '/usr/local/mysql/bin/mysql'
        with (out/'restore.stderr.log').open('w') as errors:
            process=subprocess.Popen([binary,f'--defaults-extra-file={options}',name],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=errors)
            with gzip.open(out/'database.sql.gz','rb') as f:shutil.copyfileobj(f,process.stdin)
            process.stdin.close()
            if process.wait():raise RuntimeError('Restore failed; see private log')
    finally:options.unlink()
    restored=create_engine(settings.database_url().set(database=name))
    try:actual,_=database_state(restored)
    finally:restored.dispose()
    original=json.loads((out/'database.json').read_text())
    assert actual['tableHashes']==original['tableHashes'],'Restored row contents differ'
    write(out/'restore_verification.json',{'status':'passed','database':name,'counts':actual['counts'],'tableHashes':actual['tableHashes'],'matchesAllOriginalRows':True,'activeDatabaseUntouched':database_state(engine)[0]['tableHashes']==original['tableHashes']})
    print('Restore drill passed:',name,actual['counts'])

def inventory(out):
    out.mkdir(parents=True,exist_ok=True);items=[]
    for p in files():
        rel=p.relative_to(ROOT)
        if rel.parts[0] not in ['data','public']:continue
        record={'path':str(rel),'bytes':p.stat().st_size,'sha256':digest(p)}
        try:
            if p.suffix=='.csv':
                raw=p.read_bytes()
                try:content=raw.decode('utf-8-sig');record['encoding']='utf-8-sig'
                except UnicodeDecodeError:content=raw.decode('gb18030');record['encoding']='gb18030'
                import io
                reader=csv.DictReader(io.StringIO(content));rows=list(reader)
                record.update(rows=len(rows),columns=reader.fieldnames,blankCells=sum(v is None or v=='' for r in rows for v in r.values()))
            elif p.suffix in ['.json','.jsonl']:
                obj=json.loads(p.read_text()) if p.suffix=='.json' else [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
                record.update(topLevel=type(obj).__name__,items=len(obj) if isinstance(obj,(list,dict)) else None)
            record['status']='readable'
        except Exception as e:record.update(status='parse_error',error=str(e))
        items.append(record)
    write(out/'data_inventory.json',items)
    state,rows=database_state(engine);write(out/'database_inventory.json',state)
    facts=rows['fact_observation'];pending=[r for r in facts if '待' in r['verification']]
    totals=[r for r in facts if r['city']==r['region'] and r['indicator'] in ['可支配收入','消费支出'] and r['population'] in ['城镇','农村']]
    payload=rows['dataset_snapshot'][0]['payload']
    summary={'publishedVersion':rows['dataset_snapshot'][0]['version'],'publishedFacts':len(facts),'pendingReviewFacts':len(pending),'v2LabeledReviewedFacts':len(facts)-len(pending),'newIndependentReviewPerformed':False,'municipalFacts':sum(r['city']==r['region'] for r in facts),'districtFacts':sum(r['city']!=r['region'] for r in facts),'cityYearObservations':len(payload['records']),'clusteringObservations':payload['clustering']['sampleCount'],'coreTotalSlots':len(totals),'byVerification':dict(Counter(r['verification'] for r in facts)),'rawCsvFiles':sum(Path(r['path']).parent==Path('data') and Path(r['path']).suffix=='.csv' for r in items),'parseErrors':[r for r in items if r['status']=='parse_error'],'quality':payload['quality']}
    write(out/'baseline_summary.json',summary);print(canonical(summary))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['capture','verify-restore','inventory']);parser.add_argument('--path',type=Path);args=parser.parse_args()
    if args.action=='capture':capture()
    elif args.action=='verify-restore':verify_restore(args.path)
    else:inventory(args.path or ROOT/'outputs/v3/s0')
