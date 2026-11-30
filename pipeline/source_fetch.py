"""Auditable, cached public-source downloads. No credentials, access bypass or login emulation."""
import hashlib,json,time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
import requests
from backend.config import ROOT
FOLDER=ROOT/'data/raw_v3/s1'
LOG=ROOT/'data/manifests/fetch_attempts.jsonl'

def fetch(url,name,refresh=False):
    FOLDER.mkdir(parents=True,exist_ok=True);LOG.parent.mkdir(parents=True,exist_ok=True)
    path=FOLDER/name
    if path.parent!=FOLDER:raise ValueError('Only a single filename is allowed')
    host=urlparse(url).hostname or ''
    if not host.endswith('.gov.cn') and host not in ['nianjiandata.com','www.tjnjdata.com','data.oversea.cnki.net']:raise ValueError('Source not in reviewed source domains')
    previous=[]
    if LOG.exists():previous=[json.loads(l) for l in LOG.read_text().splitlines() if l.strip()]
    prior=next((r for r in reversed(previous) if r['url']==url and r.get('status')=='downloaded' and r.get('file')==str(path.relative_to(ROOT))),None)
    if not refresh and path.exists() and prior and hashlib.sha256(path.read_bytes()).hexdigest()==prior['sha256']:
        return {**prior,'status':'cached','cacheOf':prior['checkedAt']}
    record={'url':url,'checkedAt':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'file':str(path.relative_to(ROOT)),'status':'failed','httpStatus':None}
    for attempt in range(2):
        try:
            response=requests.get(url,timeout=(8,35));record.update(httpStatus=response.status_code,contentType=response.headers.get('Content-Type',''))
            if response.status_code in [401,403,429]:
                record.update(status='access_restricted',reason=f'HTTP {response.status_code}; no access bypass attempted');break
            if response.status_code>=500 and attempt==0:time.sleep(1);continue
            response.raise_for_status()
            content=response.content
            if name.lower().endswith('.pdf') and not content.startswith(b'%PDF'):raise ValueError('Not a PDF response')
            if name.lower().endswith('.jpg') and not content.startswith(b'\xff\xd8'):raise ValueError('Not a JPEG response')
            if not content:raise ValueError('Empty response')
            path.write_bytes(content);record.update(status='downloaded',sha256=hashlib.sha256(content).hexdigest(),bytes=len(content));break
        except requests.HTTPError as e:record.update(reason=f'HTTP {e.response.status_code}');break
        except (requests.RequestException,ValueError) as e:
            record.update(reason=f'{type(e).__name__}: {str(e)[:180]}')
            if attempt==0:time.sleep(1)
    with LOG.open('a') as log:log.write(json.dumps(record,ensure_ascii=False)+'\n')
    time.sleep(.35)
    return record
