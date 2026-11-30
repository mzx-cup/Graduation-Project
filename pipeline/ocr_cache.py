"""OCR only new image hashes; reuse archived Vision evidence across stages."""
import hashlib,json,subprocess
from pathlib import Path
from urllib.parse import urljoin
from backend.config import ROOT
from pipeline.acquisition import fetch,soup,M,sha
F=ROOT/'data/raw_v3/s2'
def index_existing():
    out={'zh':{},'en':{}}
    specs=[('data/sources/table_ocr.jsonl','zh'),('data/raw_v3/s1/beijing_tables_ocr.jsonl','zh'),('data/raw_v3/s1/beijing_tables_ocr_en.jsonl','en'),('data/raw_v3/s1/new_tables_ocr.jsonl','zh'),('data/raw_v3/s1/new_tables_ocr_en.jsonl','en'),('data/raw_v2/nbs/ocr_chinese.jsonl','zh'),('data/raw_v2/nbs/ocr.jsonl','en'),('data/raw_v3/s2/ocr_zh.jsonl','zh'),('data/raw_v3/s2/ocr_en.jsonl','en')]
    for name,lang in specs:
        p=ROOT/name
        if not p.exists():continue
        for line in p.read_text().splitlines():
            doc=json.loads(line);file=Path(doc['file']);file=file if file.is_absolute() else ROOT/file
            if file.exists():out[lang][sha(file)]=doc
    return out

def run():
    tasks=json.loads((M/'nbs_s2_tables.json').read_text());existing=index_existing()
    for t in tasks:
        if not t['file']:continue
        p=ROOT/t['file']
        if p.suffix.lower() not in ['.jpg','.png']:
            imgs=soup(p).select('img[src]');images=[urljoin(t['url'],i['src'].replace('\\','/')) for i in imgs if 'button' not in i['src']]
            if len(images)!=1:t['status']='wrapper_image_unresolved';continue
            p=fetch(images[0],city='四市',years=t['year'],indicators=t['title']);t['image_url']=images[0]
            if not p:t['status']='unavailable';continue
            t['file']=str(p.relative_to(ROOT))
        t['sha256']=sha(p)
    (M/'nbs_s2_tables.json').write_text(json.dumps(tasks,ensure_ascii=False,indent=2))
    for lang,script in [('zh','scripts/ocr_source.swift'),('en','pipeline/ocr_tables.swift')]:
        todo={t['sha256']:t['file'] for t in tasks if t.get('sha256') and t['sha256'] not in existing[lang]}
        result=F/f'ocr_{lang}.jsonl'
        if todo:
            process=subprocess.run(['swift',script,*todo.values()],cwd=ROOT,capture_output=True,text=True,check=True)
            docs=[json.loads(l) for l in process.stdout.splitlines() if l.strip()]
            assert len(docs)==len(todo)
            with result.open('a') as f:
                for d in docs:f.write(json.dumps(d,ensure_ascii=False)+'\n')
        print(lang,'new OCR',len(todo),'cached',sum(bool(t.get('sha256')) and t['sha256'] in existing[lang] for t in tasks))
if __name__=='__main__':run()
