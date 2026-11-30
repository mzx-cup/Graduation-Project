"""Batch NBS historical structures with cached full/cropped OCR evidence.

Does not infer missing amounts or promote automated OCR checks to manual review.
"""
import argparse,hashlib,json,re,subprocess
from collections import Counter
from pathlib import Path
from PIL import Image
from backend.config import ROOT
from pipeline.acquisition import M,sha
from pipeline.ocr_cache import index_existing
from pipeline.prepare import make
from pipeline.collect_nbs_structure import INCOME,CONSUMPTION
F=ROOT/'data/raw_v3/s2';OUT=ROOT/'data/processed/v3/s2'
def num(b):
    text=b['text'].replace(',','').replace(' ','')
    return float(text) if re.fullmatch(r'-?\d+(?:\.\d+)?',text) else None

def extract(crop=False):
    tasks=json.loads((M/'nbs_s2_tables.json').read_text());idx=index_existing();base=json.loads((ROOT/'public/data/dashboard.json').read_text());known={(r['city'],r['year']):r for r in base['records']};rows=[];reviews=[];groups=[];todo=[]
    # Every cached crop is tied to its original source image and city.
    crop_docs={'zh':{},'en':{}}
    for lang,name in [('zh','ocr_crops_chinese.jsonl'),('en','ocr_crops_english.jsonl')]:
        p=ROOT/'data/raw_v2/nbs'/name
        if p.exists():crop_docs[lang].update({Path(d['file']).name:d for d in map(json.loads,p.read_text().splitlines())})
    manifest=json.loads((ROOT/'data/raw_v2/nbs/crop_manifest.json').read_text());crops={}
    for r in manifest:
        p=ROOT/r['source_file']
        if p.exists():crops[(sha(p),r['city'])]=Path(r['file']).name
    for lang in ['zh','en']:
        p=F/f'crop_ocr_{lang}.jsonl'
        if p.exists():crop_docs[lang].update({Path(d['file']).name:d for d in map(json.loads,p.read_text().splitlines())})
    for t in tasks:
        h=t.get('sha256');year=t['year'];labels=INCOME if t['kind']=='income' else CONSUMPTION
        if not h:continue
        if t['edition']==2014:
            reviews.extend({'table':t['title'],'file':t['file'],'year':2013,'city':city,'reason':'pre_unified_regional_structure_comparability_unconfirmed; old net/cash survey chapter not reused'} for city in ['北京','天津','上海','重庆'])
            continue
        full=[idx[lang].get(h) for lang in ['zh','en']]
        if not all(full):reviews.append({'table':t,'reason':'OCR_missing'});continue
        header=''.join(b['text'] for b in full[0]['blocks'] if b['y']>.93)
        if str(year) not in header or '元' not in ''.join(b['text'] for b in full[0]['blocks']):reviews.append({'table':t,'reason':'year_or_unit_unconfirmed','header':header});continue
        for city in ['北京','天津','上海','重庆']:
            key=(city,year);metric=('rural' if t['population']=='农村' else 'urban')+t['kind'].title();expected=known[key][metric]
            anchors=[b for b in full[0]['blocks'] if .1<b['x']<.4 and num(b) is not None and abs(num(b)-expected)<.51]
            if len(anchors)!=1:
                anchors=[b for b in full[1]['blocks'] if .1<b['x']<.4 and num(b) is not None and abs(num(b)-expected)<.51]
            if len(anchors)!=1:
                # A city label can locate an OCR problem, but never authorizes a
                # different amount: the cropped total must still match below.
                anchors=[b for b in full[0]['blocks'] if b['x']<.1 and re.sub(r'\s','',b['text'])==city]
            if len(anchors)!=1:reviews.append({'table':t['title'],'file':t['file'],'city':city,'year':year,'reason':'known_total_not_unique','expected':expected});continue
            y=anchors[0]['y'];passes=[]
            for lang,doc in zip(['zh','en'],full):
                cells=sorted([b for b in doc['blocks'] if b['x']>.1 and abs(b['y']-y)<.007],key=lambda b:b['x'])
                if len(cells)==len(labels)+1:passes.append((lang+'_full',cells))
            cname=crops.get((h,city),f'{h[:20]}_{city}.png')
            for lang in ['zh','en']:
                for variant in [cname,Path(cname).stem+'_v2.png']:
                    if variant in crop_docs[lang]:
                        cells=sorted([b for b in crop_docs[lang][variant]['blocks'] if b['x']>.1],key=lambda b:b['x'])
                        if len(cells)==len(labels)+1:passes.append((lang+'_crop_'+variant,cells))
            values=[]
            for i in range(len(labels)+1):
                counts=Counter(num(c[i]) for _,c in passes if num(c[i]) is not None and c[i]['confidence']>=.8)
                agreed=[v for v,n in counts.items() if n>=2]
                if len(agreed)!=1:break
                values.append(agreed[0])
            reason=None
            if len(values)!=len(labels)+1:reason='OCR_consensus_missing'
            elif abs(values[0]-expected)>.51:reason='known_total_mismatch'
            elif abs(sum(values[1:])-values[0])>(4 if year>=2023 else .5):reason='component_sum_mismatch'
            if reason:
                reviews.append({'table':t['title'],'file':t['file'],'city':city,'year':year,'population':t['population'],'kind':t['kind'],'reason':reason,'passes':[[num(b) for b in c] for _,c in passes]})
                if reason=='OCR_consensus_missing' and crop:
                    p=F/'crops'/(Path(cname).stem+'_v2.png');p.parent.mkdir(exist_ok=True)
                    if not p.exists():
                        im=Image.open(ROOT/t['file']);w,ht=im.size;part=im.crop((0,max(0,round((1-y-.0075)*ht)),w,min(ht,round((1-y+.0075)*ht))));part.resize((w*3,part.height*3)).save(p)
                    todo.append(str(p.relative_to(ROOT)))
                continue
            source={'url':t.get('image_url',t['url']),'localFile':t['file'],'sha256':h}
            group={'city':city,'year':year,'population':t['population'],'kind':t['kind'],'source_sha256':h,'source_file':t['file'],'source_url':source['url'],'table_title':t['title'],'header':header,'row_y':y,'published_total':values[0],'values':values[1:],'passes':[name for name,_ in passes],'check':'multi_OCR_consensus+independent_known_total+component_sum; not_manual_cell_review'};groups.append(group)
            for label,value in zip(labels,values[1:]):
                r=make(city,year,t['population'],('收入来源/' if t['kind']=='income' else '消费构成/')+label,value,source,f'{t["title"]}；{city}行y={y:.6f}；{label}列','core');r.update(publication_year=t['edition'],priority=30,verification='S2官方原件/表头/单位/已核验总额/多次OCR/分项和自动复核；待人工逐格审定');rows.append(r)
    if crop and todo:
        for lang,script in [('zh','scripts/ocr_source.swift'),('en','pipeline/ocr_tables.swift')]:
            cached={d['file'] for d in crop_docs[lang].values()};missing=sorted(set(todo)-cached)
            # basename match also handles historical absolute-path OCR records.
            missing=[p for p in missing if Path(p).name not in crop_docs[lang]]
            if missing:
                r=subprocess.run(['swift',script,*missing],cwd=ROOT,capture_output=True,text=True,check=True)
                with (F/f'crop_ocr_{lang}.jsonl').open('a') as f:f.write(r.stdout)
            print(lang,'new crop OCR',len(missing))
        return extract(False)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'nbs_structure_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    (OUT/'nbs_review_groups.json').write_text(json.dumps(groups,ensure_ascii=False,indent=2));(OUT/'nbs_anomalies.json').write_text(json.dumps(reviews,ensure_ascii=False,indent=2))
    print(json.dumps({'candidateFacts':len(rows),'groups':len(groups),'unresolvedGroups':len(reviews)},ensure_ascii=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--crops',action='store_true');args=p.parse_args();extract(args.crops)
