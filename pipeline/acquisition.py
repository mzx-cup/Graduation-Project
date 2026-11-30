"""Resumable official-source acquisition, sharing immutable evidence across stages."""
import argparse,csv,hashlib,json,time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse,urljoin
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
from backend.config import ROOT
F=ROOT/'data/raw_v3/s2';M=ROOT/'data/manifests';STATE=M/'acquisition_progress.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()
def load():return json.loads(STATE.read_text()) if STATE.exists() else {}
def save(state):
    M.mkdir(exist_ok=True);tmp=STATE.with_suffix('.tmp');tmp.write_text(json.dumps(state,ensure_ascii=False,indent=2));tmp.replace(STATE)
    fields=['url','city','region','years','indicators','status','file','sha256','http_status','checked_at','reason']
    with STATE.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(state.values())
def known_sources():
    known={}
    base=ROOT/'public/data/dashboard.json'
    for r in json.loads(base.read_text())['sources']:known[r['url']]={'file':r['localFile'],'sha256':r['sha256']}
    for file in [M/'fetch_attempts.jsonl',ROOT/'data/raw_v2/nbs/manifest.json']:
        if not file.exists():continue
        rows=[json.loads(l) for l in file.read_text().splitlines()] if file.suffix=='.jsonl' else json.loads(file.read_text())
        for r in rows:
            if r.get('status')=='downloaded' or r.get('ok'):
                p=ROOT/r['file']
                if p.exists():known[r['url']]={'file':r['file'],'sha256':r.get('sha256') or sha(p)}
    for folder in [ROOT/'data/staging',ROOT/'data/trials/s1']:
        for file in folder.glob('*.jsonl'):
            for line in file.read_text().splitlines():
                if not line.strip():continue
                r=json.loads(line);p=ROOT/r['source_file']
                if p.exists():known[r['source_url']]={'file':r['source_file'],'sha256':r['source_sha256']}
    return known

def fetch(url,*,city='',region='',years='',indicators='',retry=False):
    if urlparse(url).scheme!='https' or not (urlparse(url).hostname or '').endswith('.gov.cn'):raise ValueError('Only HTTPS official gov.cn sources')
    F.mkdir(parents=True,exist_ok=True);state=load();prior=state.get(url)
    if prior:
        if prior['status'] in ['downloaded','reused','browser_snapshot'] and (ROOT/prior['file']).exists() and sha(ROOT/prior['file'])==prior['sha256']:return ROOT/prior['file']
        if not retry and prior['status'] not in ['downloaded','reused','pending']:return None
    r={'url':url,'city':city,'region':region,'years':str(years),'indicators':indicators,'status':'pending','file':'','sha256':'','http_status':None,'checked_at':now(),'reason':''}
    existing=known_sources().get(url)
    if existing and (ROOT/existing['file']).exists() and sha(ROOT/existing['file'])==existing['sha256']:
        r.update(existing,status='reused');state[url]=r;save(state);return ROOT/r['file']
    suffix=Path(urlparse(url).path).suffix.lower();suffix=suffix if suffix in ['.jpg','.png','.pdf','.xls','.xlsx','.html','.htm'] else '.html'
    path=F/(hashlib.sha256(url.encode()).hexdigest()[:20]+suffix)
    state[url]=r;save(state)
    for attempt in range(2):
        try:
            started=time.monotonic();response=requests.get(url,timeout=(8,10),stream=True);r['http_status']=response.status_code
            if response.status_code in [401,403,429]:r.update(status='restricted',reason=f'HTTP {response.status_code}; no bypass attempted');response.close();break
            if response.status_code>=500 and attempt==0:response.close();time.sleep(1);continue
            response.raise_for_status();body=bytearray()
            try:
                for chunk in response.iter_content(chunk_size=65536):
                    if time.monotonic()-started>90:raise requests.Timeout('Whole-transfer 90s budget exceeded; retry explicitly')
                    body.extend(chunk)
                    if len(body)>150*1024*1024:raise ValueError('150MB source limit exceeded; inspect before retry')
            finally:response.close()
            body=bytes(body)
            if not body:raise ValueError('Empty response')
            if suffix=='.jpg' and not body.startswith(b'\xff\xd8'):raise ValueError('Not JPEG')
            if suffix=='.pdf' and not body.startswith(b'%PDF'):raise ValueError('Not PDF')
            path.write_bytes(body);r.update(status='downloaded',file=str(path.relative_to(ROOT)),sha256=sha(path),bytes=len(body));break
        except requests.HTTPError as e:r.update(status='failed',reason=f'HTTP {e.response.status_code}');break
        except (requests.RequestException,ValueError) as e:
            r.update(status='failed',reason=f'{type(e).__name__}: {str(e)[:180]}')
            if attempt==0:time.sleep(1)
    state[url]=r;save(state);time.sleep(.3)
    return ROOT/r['file'] if r['status']=='downloaded' else None

def soup(path):
    raw=path.read_bytes();encoding=requests.utils.get_encoding_from_headers({'content-type':'text/html; charset=utf-8'})
    # Older official catalogues use GB2312; modern ones have explicit UTF-8.
    text=raw.decode('utf-8',errors='replace')
    if '\ufffd' in text:text=raw.decode('gb18030',errors='replace')
    return BeautifulSoup(text,'html.parser')

def discover_nbs():
    tasks=[]
    for edition in range(2014,2026):
        url=f'https://www.stats.gov.cn/sj/ndsj/{edition}/left.htm';path=fetch(url,city='四市',years=edition-1,indicators='年鉴目录')
        if not path:continue
        for a in soup(path).select('a[href]'):
            title=a.get_text('',strip=True);year=edition-1
            if not ('城镇居民' in title or '农村居民' in title) or '分地区' not in title:continue
            if not ('可支配收入来源' in title or ('消费支出' in title and str(year) in title)):continue
            if '现金' in title:continue
            u=urljoin(url,a['href']);kind='income' if '收入' in title else 'consumption';pop='城镇' if '城镇' in title else '农村'
            p=fetch(u,city='四市',years=year,indicators=title)
            tasks.append({'url':u,'title':title,'edition':edition,'year':year,'population':pop,'kind':kind,'file':str(p.relative_to(ROOT)) if p else '', 'status':'ready' if p else 'unavailable'})
    (M/'nbs_s2_tables.json').write_text(json.dumps(tasks,ensure_ascii=False,indent=2));print('NBS discovered',len(tasks),'ready',sum(t['status']=='ready' for t in tasks))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['nbs','retry']);p.add_argument('--url');a=p.parse_args()
    if a.command=='nbs':discover_nbs()
    else:
        r=load().get(a.url)
        if not r:p.error('--url must be an existing progress-ledger URL')
        print(fetch(a.url,city=r['city'],region=r['region'],years=r['years'],indicators=r['indicators'],retry=True))
