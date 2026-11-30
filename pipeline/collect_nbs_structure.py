"""Conservative extraction from official NBS images with auditable OCR passes.

A whole row is accepted only when every numeric cell has agreement from at
least two whole-table / cropped-row OCR passes, the verified total identifies
that row, and the sum is consistent with the published rounding precision.
This is automatic validation, not a claim of independent manual verification.
"""
import json,hashlib,re
from collections import Counter
from pathlib import Path
from backend.config import ROOT
from pipeline.prepare import make

INCOME=['工资性收入','经营净收入','财产净收入','转移净收入']
CONSUMPTION=['食品烟酒','衣着','居住','生活用品及服务','交通通信','教育文化娱乐','医疗保健','其他用品及服务']
def read_docs(path):
    return {Path(d['file']).name:d for d in (json.loads(l) for l in path.read_text().splitlines())}
def number(b):
    text=b['text'].replace(',','').replace(' ','')
    return float(text) if re.fullmatch(r'-?\d+(?:\.\d+)?',text) and b['confidence']>=.8 else None

def collect():
    folder=ROOT/'data/raw_v2/nbs';manifest=json.loads((folder/'manifest.json').read_text())
    by_file={Path(s['file']).name:s for s in manifest if s['ok']}
    crop_specs=json.loads((folder/'crop_manifest.json').read_text())
    full=[read_docs(folder/f) for f in ['ocr.jsonl','ocr_chinese.jsonl']]
    crops=[read_docs(folder/f) for f in ['ocr_crops_english.jsonl','ocr_crops_chinese.jsonl']]
    output=[];review=[];accepted=[]
    for row in crop_specs:
        spec=by_file[Path(row['source_file']).name];labels=INCOME if row['kind']=='income' else CONSUMPTION;count=len(labels)+1
        passes=[]
        for docs in full:
            blocks=docs[Path(row['source_file']).name]['blocks']
            groups=sorted([b for b in blocks if b['x']>.1 and abs(b['y']-row['y'])<.007],key=lambda b:b['x'])
            if len(groups)==count:passes.append([number(b) for b in groups])
        for docs in crops:
            groups=sorted([b for b in docs[Path(row['file']).name]['blocks'] if b['x']>.1],key=lambda b:b['x'])
            if len(groups)==count:passes.append([number(b) for b in groups])
        values=[]
        for i in range(count):
            votes=Counter(p[i] for p in passes if p[i] is not None)
            agreed=[v for v,n in votes.items() if n>=2]
            if len(agreed)!=1:break
            values.append(agreed[0])
        reason=None
        if len(values)!=count:reason='OCR_cell_agreement_missing'
        elif abs(values[0]-row['expected_total'])>.51:reason='verified_total_mismatch'
        elif abs(sum(values[1:])-values[0])> (4 if row['year']>=2023 else .5):reason='component_sum_mismatch'
        if reason:
            review.append({**row,'reason':reason,'passes':passes});continue
        source={'url':spec['url'],'localFile':spec['file'],'sha256':hashlib.sha256((ROOT/spec['file']).read_bytes()).hexdigest()}
        accepted.append({**row,'values':values,'passes':len(passes)})
        for label,value in zip(labels,values[1:]):
            r=make(row['city'],row['year'],row['population'],('收入来源/' if row['kind']=='income' else '消费构成/')+label,value,source,f'表{spec["table"]}；{row["city"]}行；{label}列；原图y={row["y"]:.6f}','core')
            r.update(priority=30,publication_year=spec['yearbook'],verification='官方原图整表/裁行OCR多次一致＋已核验总额定位＋分项求和；待逐格人工复核')
            output.append(r)
    # Every omitted row remains explicitly missing instead of moving another
    # province's values into a city's position when OCR loses a line.
    for spec in by_file.values():
        for city in ['北京','天津','上海','重庆']:
            if not any(Path(r['source_file']).name==Path(spec['file']).name and r['city']==city for r in crop_specs):
                review.append({'file':spec['file'],'city':city,'year':spec['yearbook']-1,'reason':'verified_total_not_uniquely_located'})
    staging=ROOT/'data/staging';staging.mkdir(parents=True,exist_ok=True)
    (staging/'nbs_structure.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in output))
    (folder/'manual_review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2))
    (folder/'accepted_rows.json').write_text(json.dumps(accepted,ensure_ascii=False,indent=2))
    print(json.dumps({'facts':len(output),'acceptedGroups':len(accepted),'reviewItems':len(review),'failedSources':sum(not s['ok'] for s in manifest)},ensure_ascii=False))
if __name__=='__main__':collect()
