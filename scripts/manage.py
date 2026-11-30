"""Start/stop only project-owned local services; never touches system MySQL data."""
import argparse,json,os,signal,socket,subprocess,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RUNTIME=ROOT/'.runtime';RUNTIME.mkdir(exist_ok=True)
PYTHON=ROOT/'.venv/bin/python'
def occupied(port):
    with socket.socket() as s:return s.connect_ex(('127.0.0.1',port))==0

def spawn(name,args,env):
    with (RUNTIME/f'{name}.log').open('a') as log:
        process=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    (RUNTIME/f'managed-{name}.json').write_text(json.dumps({'pid':process.pid,'command':args}))
    return process

def wait_port(port):
    for _ in range(100):
        if occupied(port):return
        time.sleep(.1)
    raise RuntimeError(f'Port {port} did not become ready. See .runtime logs.')

def start():
    if not PYTHON.exists() or not (ROOT/'.env').exists():raise RuntimeError('先依照 README 创建 .venv、安装依赖和配置 .env。')
    sys.path.insert(0,str(ROOT));from backend.config import settings
    env=dict(os.environ);env['SPARK_LOCAL_IP']='127.0.0.1'
    if not env.get('JAVA_HOME') and Path('/usr/libexec/java_home').exists():
        java=subprocess.run(['/usr/libexec/java_home','-v','17'],capture_output=True,text=True)
        if java.returncode==0:env['JAVA_HOME']=java.stdout.strip()
    if not occupied(settings.mysql_port):
        data=RUNTIME/'mysql-data';mysqld=Path(os.environ.get('PROJECT_MYSQLD','/usr/local/mysql/bin/mysqld'))
        if settings.mysql_host!='127.0.0.1' or settings.mysql_port!=3307 or not (data/'mysql').is_dir():raise RuntimeError('配置的数据库未运行。仅自动启动已有的项目 MySQL 3307 实例；其他数据库请自行启动。')
        spawn('mysql',[str(mysqld),'--no-defaults',f'--basedir={mysqld.parent.parent}',f'--datadir={data}',f'--socket={RUNTIME/"mysql.sock"}',f'--pid-file={RUNTIME/"mysql.pid"}',f'--log-error={RUNTIME/"mysql.log"}','--bind-address=127.0.0.1',f'--port={settings.mysql_port}','--mysqlx=0'],env);wait_port(settings.mysql_port)
    if not occupied(settings.api_port):
        spawn('api',[str(PYTHON),'-m','uvicorn','backend.app:app','--host',settings.api_host,'--port',str(settings.api_port)],env);wait_port(settings.api_port)
    with urllib.request.urlopen(f'http://127.0.0.1:{settings.api_port}/api/health',timeout=10) as r:health=json.load(r)
    if not occupied(5173):spawn('frontend',['npm','run','dev','--','--port','5173','--strictPort'],env);wait_port(5173)
    print(f'前端 http://127.0.0.1:5173/\nAPI http://127.0.0.1:{settings.api_port}/docs\nMySQL: {health["status"]}，事实记录 {health["facts"]} 条。')
    if not health.get('datasetVersion'):print('数据库暂无研究快照：运行 .venv/bin/python -m pipeline.run，然后刷新网站。')

def stop():
    # Kill only groups created by this script with a still-matching command.
    for name in ['frontend','api','mysql']:
        path=RUNTIME/f'managed-{name}.json'
        if not path.exists():continue
        record=json.loads(path.read_text());pid=record['pid']
        actual=subprocess.run(['ps','-p',str(pid),'-o','command='],capture_output=True,text=True).stdout
        marker={'frontend':'npm run dev','api':'uvicorn backend.app:app','mysql':str(RUNTIME/'mysql-data')}[name]
        if marker in actual:
            try:os.killpg(pid,signal.SIGTERM);print(f'{name}: 已请求正常停止')
            except ProcessLookupError:pass
        path.unlink()
    print('未由此脚本启动的服务保持运行。')

def status():
    for label,port in [('MySQL',3307),('API',8000),('Vue',5173)]:print(f'{label} :{port} '+('端口监听中' if occupied(port) else '未监听'))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['start','stop','status']);args=parser.parse_args()
    try:globals()[args.action]()
    except Exception as e:print(str(e),file=sys.stderr);sys.exit(1)
