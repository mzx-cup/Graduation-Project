#!/usr/bin/env python3
"""Compare independent macOS Vision extraction with source transcriptions.

OCR is evidence for cross-checking, not an authority. Eight low-confidence
recognitions were enlarged and read manually; their exact cells are recorded.
The script is portable once the OCR evidence has been generated on macOS.
"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'data/sources'
ref=json.loads((folder/'reference_values.json').read_text())
review=json.loads((folder/'ocr_review.json').read_text())
assert hashlib.sha256((folder/'table_ocr.jsonl').read_bytes()).hexdigest()==review['ocrSha256']
for name,value in review['imageSha256'].items():
    assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==value
mapping={'2018_CH0623.jpg':('2013-2017',0),'2018_CH0629.jpg':('2013-2017',1),'2018_CH0625.jpg':('2013-2017',2),'2018_CH0631.jpg':('2013-2017',3),'2025_C06-24.jpg':('2018-2024',0),'2025_C06-30.jpg':('2018-2024',1),'2025_C06-26.jpg':('2018-2024',2),'2025_C06-32.jpg':('2018-2024',3)}
manual={(r['file'],r['city'],r['column']):r['confirmed'] for r in review['manualCells']}
matched=0;inspected=0
for line in (folder/'table_ocr.jsonl').read_text().splitlines():
    data=json.loads(line);name=Path(data['file']).name
    blocks=sorted([b for b in data['blocks'] if b['x']>.13],key=lambda b:-b['y'])
    groups=[]
    for b in blocks:
        if not groups or abs(groups[-1][0]['y']-b['y'])>.006:groups.append([b])
        else:groups[-1].append(b)
    groups=[sorted(g,key=lambda b:b['x']) for g in groups if len(g)>=4]
    assert len(groups)==(33 if name not in ['2025_C06-27.jpg','2025_C06-33.jpg'] else 34)
    # Official table order: national, 31 provincial-level regions. Row positions
    # include the table header(s) and have been inspected against the images.
    for city,index in [('全国',1),('北京',2),('天津',3),('上海',10),('重庆',23)]:
        if name in mapping:
            period,col=mapping[name];values=ref[period][city][col];cells=groups[index]
        else:
            if city=='全国':continue
            group='农村' if name in ['2025_C06-31.jpg','2025_C06-33.jpg'] else '城镇'
            kind='income' if name in ['2025_C06-25.jpg','2025_C06-31.jpg'] else 'consumption'
            values=ref['structure2024'][city][group][kind]
            cells=groups[index+(1 if kind=='consumption' else 0)][1:]
        assert len(cells)==len(values),(name,city)
        for col,(cell,value) in enumerate(zip(cells,values)):
            key=(name,city,col)
            if key in manual:
                assert manual[key]==value,(key,value)
                inspected+=1
            else:
                assert abs(float(cell['text'].replace(',','').replace(' ',''))-value)<.051,(name,city,col,cell,value)
                matched+=1
assert matched==328 and inspected==8
print(f'PASS: {matched} OCR values match; {inspected} low-confidence cells match enlarged manual review; all source evidence hashes match.')
