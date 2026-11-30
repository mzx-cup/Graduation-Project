"""Re-run the unchanged V2 pipeline only in the S0 restored DB/workspace copy."""
import argparse,hashlib,json,math,os,subprocess,sys,tarfile,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from s0_baseline import ROOT,settings,engine,write,canonical,database_state,digest
from sqlalchemy import create_engine

def rehearse(backup):
    backup=backup.resolve();metadata=json.loads((backup/'backup.json').read_text())
    assert digest(backup/'workspace.tar.gz')==metadata['artifacts']['workspace.tar.gz']
    restored=json.loads((backup/'restore_verification.json').read_text())
    name=restored['database'];assert name.startswith('v3_s0_restore_') and name!=settings.mysql_database
    copy=backup/('rehearsal-'+uuid.uuid4().hex[:8]);copy.mkdir(exist_ok=False)
    with tarfile.open(backup/'workspace.tar.gz') as archive:
        for member in archive.getmembers():
            target=(copy/member.name).resolve()
            if not target.is_relative_to(copy.resolve()) or not member.isfile():raise ValueError('Unexpected archive member')
        archive.extractall(copy,filter='data')
    before,rows=database_state(engine)
    env={**os.environ,'MYSQL_HOST':settings.mysql_host,'MYSQL_PORT':str(settings.mysql_port),'MYSQL_USER':settings.mysql_user,'MYSQL_PASSWORD':settings.mysql_password.get_secret_value(),'MYSQL_DATABASE':name,'SPARK_LOCAL_IP':'127.0.0.1'}
    if Path('/usr/libexec/java_home').exists():
        java=subprocess.run(['/usr/libexec/java_home','-v','17'],capture_output=True,text=True,check=True);env['JAVA_HOME']=java.stdout.strip()
    run_id=str(uuid.uuid4())
    with (backup/'rehearsal-pipeline.log').open('w') as log:
        result=subprocess.run([sys.executable,'-m','pipeline.run','--run-id',run_id],cwd=copy,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=300)
    assert result.returncode==0,'Isolated V2 pipeline failed; inspect rehearsal-pipeline.log'
    test_engine=create_engine(settings.database_url().set(database=name))
    try:state,actual=database_state(test_engine)
    finally:test_engine.dispose()
    def facts_digest(rs):return hashlib.sha256(canonical(sorted([{k:v for k,v in r.items() if k!='dataset_version'} for r in rs],key=lambda r:r['key'])).encode()).hexdigest()
    assert facts_digest(rows['fact_observation'])==facts_digest(actual['fact_observation']), 'Reproduced facts differ'
    model=actual['dataset_snapshot'][0]['payload']['clustering'];old_model=rows['dataset_snapshot'][0]['payload']['clustering']
    assert model['sampleCount']==old_model['sampleCount'] and model['selectedK']==old_model['selectedK']
    assert math.isclose(model['silhouette'],old_model['silhouette'],abs_tol=1e-9)
    def point_key(p):return (p['city'],p['year'],p['population'])
    old_points=sorted(old_model['points'],key=point_key);new_points=sorted(model['points'],key=point_key)
    # Compare partitions independent of arbitrary cluster ID renumbering.
    assert all((a['cluster']==b['cluster'])==(new_points[i]['cluster']==new_points[j]['cluster']) for i,a in enumerate(old_points) for j,b in enumerate(old_points))
    for command,label in [([sys.executable,'scripts/build_data.py'],'legacy-rebuild'),([sys.executable,'scripts/check_data.py'],'legacy-data'),([sys.executable,'scripts/check_source_ocr.py'],'legacy-ocr')]:
        with (backup/f'{label}.log').open('w') as log:
            r=subprocess.run(command,cwd=copy,stdout=log,stderr=subprocess.STDOUT,timeout=60)
        assert r.returncode==0,label
    rebuilt=json.loads((copy/'public/data/dashboard.json').read_text());original=json.loads((ROOT/'public/data/dashboard.json').read_text())
    differences=[]
    def compare(a,b,path=''):
        if isinstance(a,dict) and isinstance(b,dict):
            assert a.keys()==b.keys(),path
            for key in a:compare(a[key],b[key],path+'/'+key)
        elif isinstance(a,list) and isinstance(b,list):
            assert len(a)==len(b),path
            for i,(x,y) in enumerate(zip(a,b)):compare(x,y,path+'/'+str(i))
        elif a!=b:
            # Raw amounts/source identities remain exact. Only derived legacy
            # weights/scores may differ at floating-point summation precision.
            derived=(path.startswith('/meta/weights/') or (path.startswith('/records/') and path.endswith('/score')))
            assert derived and isinstance(a,(int,float)) and isinstance(b,(int,float)) and math.isclose(a,b,rel_tol=0,abs_tol=1e-10),(path,a,b)
            differences.append({'path':path,'before':a,'rebuilt':b,'absoluteDifference':abs(a-b)})
    compare(original,rebuilt)
    write(backup/'legacy_float_differences.json',differences)
    after,_=database_state(engine);assert before['tableHashes']==after['tableHashes'],'Live DB changed'
    original_files=json.loads((backup/'files.json').read_text());data_files=[r for r in original_files if r['path'].startswith(('data/','public/'))]
    assert all(digest(ROOT/r['path'])==r['sha256'] for r in data_files),'Active data files changed'
    report={'status':'passed','restoreDatabase':name,'rehearsalWorkspace':str(copy.relative_to(ROOT)),'runId':run_id,'publishedFacts':state['counts']['fact_observation'],'factContentHash':facts_digest(actual['fact_observation']),'modelSamples':model['sampleCount'],'selectedK':model['selectedK'],'silhouette':model['silhouette'],'sameClusterPartition':True,'legacyRawAmountsAndSourcesExactlyEqual':True,'legacyDerivedComparisonTolerance':1e-10,'legacyDerivedFloatDifferences':len(differences),'legacyMaximumFloatDifference':max((r['absoluteDifference'] for r in differences),default=0),'activeDatabaseUnchanged':True,'activeDataFilesUnchanged':len(data_files),'commandsCompleted':['pipeline.run','scripts/build_data.py','scripts/check_data.py','scripts/check_source_ocr.py']}
    write(backup/'rehearsal_verification.json',report);print(canonical(report))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--backup',type=Path,required=True);args=parser.parse_args();rehearse(args.backup)
