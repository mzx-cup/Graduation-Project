"""All-resident 2023/2024 district amounts; never relabel them as urban/rural."""
import hashlib,json
from pathlib import Path
from backend.config import ROOT
from pipeline.prepare import make
from pipeline.pilot_tables import docs,rowgroups,number,output,F
from pipeline.collect_nbs_structure import INCOME,CONSUMPTION

def collect():
    zh,en=docs('songjiang_household_ocr.jsonl'),docs('songjiang_household_ocr_en.jsonl');rows=[];review=[]
    file=F/'songjiang2024.pdf'
    log=[json.loads(l) for l in (ROOT/'data/manifests/fetch_attempts.jsonl').read_text().splitlines()];url=next(r['url'] for r in log if r['file']==str(file.relative_to(ROOT)) and r['status']=='downloaded')
    source={'url':url,'localFile':str(file.relative_to(ROOT)),'sha256':hashlib.sha256(file.read_bytes()).hexdigest()}
    for page,indicators in [(262,['可支配收入']+['收入来源/'+x for x in INCOME]),(263,['消费支出']+['消费构成/'+x for x in CONSUMPTION])]:
        name=f'songjiang_household-{page}.png';assert '2024' in ''.join(b['text'] for b in zh[name]['blocks'])
        gs=[rowgroups([b for b in d[name]['blocks'] if .48<b['x']<.73 and .12<b['y']<.76]) for d in [zh,en]]
        assert all(len(g)==len(indicators) and all(len(r)==2 for r in g) for g in gs)
        for ci,year in enumerate([2024,2023]):
            values=[]
            for ri in range(len(indicators)):
                a,b=gs[0][ri][ci],gs[1][ri][ci];va,vb=number(a),number(b);values.append(va if va is not None and va==vb and max(a['confidence'],b['confidence'])>=.8 else None)
            if any(v is None for v in values) or abs(sum(values[1:])-values[0])>4:review.append({'page':page,'year':year,'reason':'OCR_or_sum','values':values});continue
            for indicator,value in zip(indicators,values):
                r=make('上海',year,'全体',indicator,value,source,f'PDF第{page}页；表12-{1 if page==262 else 2}；{indicator}行；{year}列','core');r.update(region='松江区',priority=30,publication_year=2025,verification='S1官方PDF双次OCR/表头年列/分项和核对；全体居民，待逐格审定及准入口径确认');rows.append(r)
    output('songjiang',rows,review)
if __name__=='__main__':collect()
