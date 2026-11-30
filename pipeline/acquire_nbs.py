"""Reproduce downloads/OCR/crops for the reviewed official URL manifest (macOS)."""
import argparse,json,re,subprocess
from pathlib import Path
import requests
from PIL import Image
from backend.config import ROOT

def run(download=False):
    folder=ROOT/'data/raw_v2/nbs';manifest=json.loads((folder/'manifest.json').read_text())
    if download:
        for spec in manifest:
            file=ROOT/spec['file']
            if file.exists() and spec['ok']:continue
            try:
                response=requests.get(spec['url'],timeout=30);response.raise_for_status()
                if not response.content.startswith(b'\xff\xd8'):raise ValueError('Not an official JPEG response')
                file.write_bytes(response.content);spec['ok']=True
            except Exception as exc:spec['ok']=False;spec['error']=type(exc).__name__
        (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    files=[s['file'] for s in manifest if s['ok']]
    for script,name in [('pipeline/ocr_tables.swift','ocr.jsonl'),('scripts/ocr_source.swift','ocr_chinese.jsonl')]:
        with (folder/name).open('w') as out:subprocess.run(['swift',script,*files],cwd=ROOT,stdout=out,check=True)
    baseline=json.loads((ROOT/'public/data/dashboard.json').read_text());known={(r['city'],r['year']):r for r in baseline['records']};items=[]
    (folder/'crops').mkdir(exist_ok=True)
    for line in (folder/'ocr_chinese.jsonl').read_text().splitlines():
        doc=json.loads(line);year=int(Path(doc['file']).name[:4])-1;table=Path(doc['file']).stem[5:];kind='income' if table in ['C06-25','C06-31'] else 'consumption';population='农村' if table in ['C06-31','C06-33'] else '城镇';image=Image.open(ROOT/doc['file'])
        for city in ['北京','天津','上海','重庆']:
            metric=('rural' if population=='农村' else 'urban')+kind.title();expected=known[(city,year)][metric];matches=[]
            for b in doc['blocks']:
                text=b['text'].replace(',','').replace(' ','')
                if re.fullmatch(r'\d+(?:\.\d+)?',text) and abs(float(text)-expected)<.51 and .1<b['x']<.37:matches.append(b)
            if len(matches)!=1:continue
            y=matches[0]['y'];w,h=image.size;crop=image.crop((0,round((1-y-.009)*h),w,round((1-y+.009)*h)));crop=crop.resize((w*3,crop.height*3));file=folder/'crops'/f'{year}_{table}_{city}.png';crop.save(file)
            items.append({'file':str(file.relative_to(ROOT)),'source_file':doc['file'],'city':city,'year':year,'population':population,'kind':kind,'expected_total':expected,'y':y})
    (folder/'crop_manifest.json').write_text(json.dumps(items,ensure_ascii=False,indent=2));paths=[r['file'] for r in items]
    for script,name in [('pipeline/ocr_tables.swift','ocr_crops_english.jsonl'),('scripts/ocr_source.swift','ocr_crops_chinese.jsonl')]:
        with (folder/name).open('w') as out:subprocess.run(['swift',script,*paths],cwd=ROOT,stdout=out,check=True)
    from pipeline.collect_nbs_structure import collect
    collect()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--download',action='store_true');args=p.parse_args();run(args.download)
