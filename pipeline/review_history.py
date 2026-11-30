"""Cell-level review ledger for the 112 archived 2013–2019 raw values.

Reuses immutable official table/OCR evidence and recorded manual exceptions;
no model scores, derived ratios or repeated source versions become new facts.
"""
import csv,hashlib,json,re
from pathlib import Path
from backend.config import ROOT
from backend.research import load_research
from pipeline.prepare import make
METRICS=['urbanIncome','ruralIncome','urbanConsumption','ruralConsumption']
SOURCES={'2018_CH0623.jpg':(2013,0,1),'2018_CH0629.jpg':(2013,1,4),'2018_CH0625.jpg':(2013,2,7),'2018_CH0631.jpg':(2013,3,10),'2025_C06-24.jpg':(2018,0,3),'2025_C06-30.jpg':(2018,1,6),'2025_C06-26.jpg':(2018,2,9),'2025_C06-32.jpg':(2018,3,12)}

def review():
    data=json.loads((ROOT/'public/data/dashboard.json').read_text());source={s['id']:s for s in data['sources']}
    evidence=ROOT/'data/sources';manual=json.loads((evidence/'ocr_review.json').read_text());ocr=evidence/'table_ocr.jsonl'
    assert hashlib.sha256(ocr.read_bytes()).hexdigest()==manual['ocrSha256']
    exceptions={(r['file'],r['city'],r['column']):r['confirmed'] for r in manual['manualCells']}
    baseline={(r['city'],r['year']):r for r in data['records']}
    output=[];facts=[]
    for line in ocr.read_text().splitlines():
        doc=json.loads(line);name=Path(doc['file']).name
        if name not in SOURCES:continue
        start,index,sid=SOURCES[name];src=source[sid];path=ROOT/src['localFile']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==src['sha256']==manual['imageSha256'][name]
        # Check official title, unit and year headers in the saved evidence.
        title=''.join(b['text'] for b in doc['blocks'] if b['y']>.94)
        assert ('可支配收入' if index<2 else '消费支出') in title,(name,title)
        assert '元' in title,(name,title)
        blocks=sorted([b for b in doc['blocks'] if b['x']>.13],key=lambda b:-b['y']);groups=[]
        for b in blocks:
            if not groups or abs(groups[-1][0]['y']-b['y'])>.006:groups.append([b])
            else:groups[-1].append(b)
        groups=[sorted(g,key=lambda b:b['x']) for g in groups if len(g)>=4]
        assert len(groups)==33
        for city,row_index in [('北京',2),('天津',3),('上海',10),('重庆',23)]:
            cells=groups[row_index]
            for col,cell in enumerate(cells):
                year=start+col
                if not 2013<=year<=2019:continue
                value=baseline[(city,year)][METRICS[index]]
                exception=exceptions.get((name,city,col));text=cell['text'].replace(',','').replace(' ','')
                read=exception if exception is not None else float(text)
                assert abs(read-value)<.051,(city,year,name,read,value)
                headers=[b for b in doc['blocks'] if re.fullmatch(str(year),b['text']) and b['y']>.90]
                if not headers:raise ValueError(f'Year header not located: {name} {year}')
                population='城镇' if index in [0,2] else '农村';indicator='可支配收入' if index<2 else '消费支出'
                fact=make(city,year,population,indicator,value,src,f'{name}；{city}行；{year}年列','core');fact.update(publication_year=2018 if start==2013 else 2025,verification='S1历史复核：原件哈希/表名/单位/年列＋既有OCR数值及人工例外核对')
                facts.append(fact)
                output.append({'city':city,'region':city,'year':year,'population':population,'indicator':indicator,'value':value,'unit':'元/人','frequency':'annual','statistic':'level','source_url':src['url'],'source_file':src['localFile'],'source_sha256':src['sha256'],'source_publication_year':fact['publication_year'],'table':name,'row':city,'column':str(year),'ocr_text':cell['text'],'ocr_y':cell['y'],'year_header_y':headers[0]['y'],'check_method':'recorded_manual_exception' if exception is not None else 'numeric_OCR_match','review_status':'evidence_verified_for_historical_reuse','comparability_status':'unified_household_definition; local_revision_notes_to_be_tracked','review_scope':'archived municipal totals only; not new source download','formal_eligible':False})
    key=lambda r:tuple(r[k] for k in ['city','region','year','population','indicator','unit','statistic'])
    assert len(output)==len({key(r) for r in output})==112
    folder=ROOT/'data/manifests';folder.mkdir(parents=True,exist_ok=True)
    with (folder/'historical_review_112.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(sorted(output,key=key))
    # Kept out of data/staging: these already exist in prepare()'s baseline input.
    # Writing them there would create 112 duplicate source rows.
    report={'count':112,'unique':112,'formalAdded':0,'derivedAdded':0,'manualExceptionCells':sum(r['check_method']=='recorded_manual_exception' for r in output),'configHash':load_research()['configHash'],'sourceDownloadPerformed':False,'ledgerSha256':hashlib.sha256((folder/'historical_review_112.csv').read_bytes()).hexdigest(),'evidenceOnly':True}
    (folder/'historical_review_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':review()
