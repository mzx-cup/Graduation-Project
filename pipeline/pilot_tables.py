"""S1 conservative raw-amount pilots. Percent/composition rows are excluded."""
import hashlib,json,re
from collections import Counter
from pathlib import Path
from backend.config import ROOT
from pipeline.prepare import make
from pipeline.collect_nbs_structure import INCOME,CONSUMPTION
F=ROOT/'data/raw_v3/s1';OUT=ROOT/'data/trials/s1'
def docs(name):return {Path(d['file']).name:d for d in (json.loads(l) for l in (F/name).read_text().splitlines())}
def number(b):
    t=b['text'].replace(',','').replace(' ','')
    return float(t) if re.fullmatch(r'\d+(?:\.\d+)?',t) else None

def rowgroups(blocks,tol=.008):
    groups=[]
    for b in sorted(blocks,key=lambda b:-b['y']):
        if not groups or abs(groups[-1][0]['y']-b['y'])>tol:groups.append([b])
        else:groups[-1].append(b)
    return [sorted(g,key=lambda b:b['x']) for g in groups]

def output(name,rows,review):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/(name+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    (F/(name+'_review.json')).write_text(json.dumps(review,ensure_ascii=False,indent=2));print(name,len(rows),'candidates;',len(review),'groups/cells unresolved')

def tianjin():
    zh,en=docs('new_tables_ocr.jsonl'),docs('new_tables_ocr_en.jsonl');rows=[];review=[]
    for file in ['tianjin2025_income_urban.jpg','tianjin2025_income_rural.jpg','tianjin2025_consumption_urban.jpg','tianjin2025_consumption_rural.jpg']:
        income='income' in file;population='农村' if 'rural' in file else '城镇'
        indicators=['可支配收入']+['收入来源/'+x for x in INCOME] if income else ['消费支出']+['消费构成/'+x for x in CONSUMPTION]
        low,high=(.45,.73) if income else (.46,.81)
        gs=[rowgroups([b for b in doc[file]['blocks'] if b['x']>.48 and low<b['y']<high]) for doc in [zh,en]]
        if not all(len(g)==len(indicators) and all(len(r)==5 for r in g) for g in gs):review.append({'file':file,'reason':'row_or_column_count','shapes':[[len(r) for r in g] for g in gs]});continue
        code={'income_urban':'06-08','consumption_urban':'06-09','income_rural':'06-13','consumption_rural':'06-14'}[file.removeprefix('tianjin2025_').removesuffix('.jpg')]
        source={'url':f'https://stats.tj.gov.cn/nianjian/2025nj/zk/html/{code}.jpg','localFile':str((F/file).relative_to(ROOT)),'sha256':hashlib.sha256((F/file).read_bytes()).hexdigest()}
        for ci,year in enumerate(range(2020,2025)):
            values=[]
            for ri in range(len(indicators)):
                a,b=gs[0][ri][ci],gs[1][ri][ci];v1,v2=number(a),number(b)
                if v1 is None or v1!=v2 or max(a['confidence'],b['confidence'])<.8:values.append(None)
                else:values.append(v1)
            if any(v is None for v in values):review.append({'file':file,'year':year,'reason':'numeric_pass_disagreement','values':values});continue
            if abs(sum(values[1:])-values[0])>4:review.append({'file':file,'year':year,'reason':'component_sum','values':values});continue
            for indicator,value in zip(indicators,values):
                r=make('天津',year,population,indicator,value,source,f'表{code}；{indicator}行；{year}列；上半区金额元（百分比区排除）','core');r.update(priority=30,publication_year=2025,verification='S1官方表OCR双次一致/金额区定位/求和校验；待逐格人工审定');rows.append(r)
    output('tianjin',rows,review)

def nbs2017():
    zh,en=docs('new_tables_ocr.jsonl'),docs('new_tables_ocr_en.jsonl');base=json.loads((ROOT/'public/data/dashboard.json').read_text());known={r['city']:r for r in base['records'] if r['year']==2017};rows=[];review=[]
    for file in [x for x in zh if x.startswith('nbs2018')]:
        code=Path(file).stem.split('_')[1];income=code in ['CH0624','CH0630'];population='农村' if code in ['CH0630','CH0632'] else '城镇';labels=INCOME if income else CONSUMPTION
        source={'url':f'https://www.stats.gov.cn/sj/ndsj/2018/html/{code}.jpg','localFile':str((F/file).relative_to(ROOT)),'sha256':hashlib.sha256((F/file).read_bytes()).hexdigest()}
        metric=('rural' if population=='农村' else 'urban')+('Income' if income else 'Consumption')
        for city in known:
            expected=known[city][metric];anchors=[b for b in zh[file]['blocks'] if .1<b['x']<.4 and number(b) is not None and abs(number(b)-expected)<.051]
            if len(anchors)!=1:review.append({'file':file,'city':city,'reason':'total_anchor_missing'});continue
            y=anchors[0]['y'];passes=[]
            for doc in [zh,en]:
                cells=sorted([b for b in doc[file]['blocks'] if b['x']>.12 and abs(b['y']-y)<.007],key=lambda b:b['x'])
                if len(cells)==len(labels)+1:passes.append(cells)
            crop_name=f'{Path(file).stem}_{city}.png'
            for crop_file in ['nbs2017_crop_ocr.jsonl','nbs2017_crop_ocr_en.jsonl']:
                if (F/crop_file).exists():
                    crop=docs(crop_file).get(crop_name)
                    if crop:
                        cells=sorted([b for b in crop['blocks'] if b['x']>.12],key=lambda b:b['x'])
                        if len(cells)==len(labels)+1:passes.append(cells)
            if len(passes)<2:review.append({'file':file,'city':city,'reason':'column_count'});continue
            values=[]
            for cells in zip(*passes):
                votes=Counter(number(c) for c in cells if number(c) is not None)
                agreed=[v for v,n in votes.items() if n>=2 and any(number(c)==v and c['confidence']>=.8 for c in cells)]
                values.append(agreed[0] if len(agreed)==1 else None)
            if any(v is None for v in values) or abs(sum(values[1:])-values[0])>.5:review.append({'file':file,'city':city,'reason':'numeric_or_sum','values':values});continue
            for label,value in zip(labels,values[1:]):
                r=make(city,2017,population,('收入来源/' if income else '消费构成/')+label,value,source,f'表{code}（2017年）；{city}行；{label}列','core');r.update(priority=30,publication_year=2018,verification='S1官方表总额定位/双次OCR一致/求和校验；待逐格人工审定');rows.append(r)
    output('nbs2017',rows,review)
if __name__=='__main__':tianjin();nbs2017()
