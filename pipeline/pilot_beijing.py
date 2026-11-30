"""Extract the 2015–2024 official urban/rural tables; growth column excluded."""
import hashlib,json,re
from pathlib import Path
from backend.config import ROOT
from pipeline.prepare import make
from pipeline.collect_nbs_structure import INCOME,CONSUMPTION
FOLDER=ROOT/'data/raw_v3/s1'
# Only cells visibly checked against the official images are overridden.
# Missing OCR cells are not inferred from totals or neighboring years.
MANUAL={'beijing2025_C0507.jpg':{(2015,3):8492,(2019,6):8951,(2018,8):15391,(2018,9):2496,(2018,10):5033},'beijing2025_C0510.jpg':{(2023,8):8411}}
INDICATORS=['可支配收入']+['收入来源/'+x for x in INCOME]+['消费支出']+['消费构成/'+x for x in CONSUMPTION]
def groups(doc):
    blocks=sorted([b for b in doc['blocks'] if .12<b['x']<.93],key=lambda b:-b['y']);result=[]
    for b in blocks:
        if not result or abs(result[-1][0]['y']-b['y'])>.012:result.append([b])
        else:result[-1].append(b)
    return [sorted(g,key=lambda b:b['x']) for g in result if len(g)>5]

def collect():
    passes=[]
    for filename in ['beijing_tables_ocr.jsonl','beijing_tables_ocr_en.jsonl']:
        passes.append({Path(d['file']).name:d for d in (json.loads(l) for l in (FOLDER/filename).read_text().splitlines())})
    output=[];review=[];decisions=[]
    for file,pop,table in [('beijing2025_C0507.jpg','城镇','5-7'),('beijing2025_C0510.jpg','农村','5-10')]:
        docs=[p[file] for p in passes];gs=[groups(d) for d in docs]
        assert all(len(g)==15 for g in gs)
        assert all([b['text'] for b in g[0]]==[str(y) for y in range(2015,2025)] for g in gs)
        assert '元' in ''.join(b['text'] for b in docs[0]['blocks'])
        source={'url':f'https://nj.tjj.beijing.gov.cn/nj/main/2025-tjnj/zk/e/html/C05{"07" if pop=="城镇" else "10"}.jpg','localFile':str((FOLDER/file).relative_to(ROOT)),'sha256':hashlib.sha256((FOLDER/file).read_bytes()).hexdigest()}
        anchors=[b['x'] for b in gs[0][0]]
        for yi,year in enumerate(range(2015,2025)):
            values=[]
            for ri,indicator in enumerate(INDICATORS):
                raw=[]
                for g in gs:
                    cells=[b for b in g[ri+1] if abs(b['x']-anchors[yi])<.035]
                    raw.append(cells[0] if len(cells)==1 else None)
                manual=MANUAL[file].get((year,ri));value=None
                if manual is not None:
                    value=manual;decisions.append({'file':file,'sha256':source['sha256'],'year':year,'indicator':indicator,'value':value,'ocr':[r['text'] if r else None for r in raw],'method':'visible source image cell review'})
                elif all(r is not None and re.fullmatch(r'\d+',r['text']) for r in raw) and max(r['confidence'] for r in raw)>=.8 and raw[0]['text']==raw[1]['text']:value=int(raw[0]['text'])
                if value is None:review.append({'file':file,'year':year,'indicator':indicator,'reason':'OCR_disagreement_or_missing','cells':raw})
                values.append(value)
            if any(v is None for v in values):continue
            assert abs(sum(values[1:5])-values[0])<=3,(file,year,'income_sum')
            assert abs(sum(values[6:])-values[5])<=4,(file,year,'consumption_sum')
            for indicator,value in zip(INDICATORS,values):
                row=make('北京',year,pop,indicator,value,source,f'表{table}；{indicator}行；{year}列；单位元；末列同比不抽取','core')
                row.update(priority=30,publication_year=2025,verification='S1官方图表双语OCR一致或记录的视觉复核；年度分项求和；待逐格人工审定')
                output.append(row)
    folder=ROOT/'data/trials/s1';folder.mkdir(parents=True,exist_ok=True)
    (folder/'beijing.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in output))
    (FOLDER/'beijing_manual_cells.json').write_text(json.dumps(decisions,ensure_ascii=False,indent=2))
    (FOLDER/'beijing_review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2))
    print(json.dumps({'candidateRows':len(output),'manualCells':len(decisions),'unresolvedCells':len(review),'publishedAdded':0},ensure_ascii=False))
if __name__=='__main__':collect()
