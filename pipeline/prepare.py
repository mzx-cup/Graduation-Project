"""Convert source records into a typed staging interface without inventing values."""
import csv,hashlib,json,re
from pathlib import Path
from backend.config import ROOT

def prepare(output_path=None, reviewed_csv=None):
    payload=json.loads((ROOT/'public/data/dashboard.json').read_text(encoding='utf-8'))
    sources={s['id']:s for s in payload['sources']}
    records=[]
    source_groups=[(range(2013,2018),[1,4,7,10]),(range(2018,2025),[3,6,9,12])]
    metrics=['urbanIncome','ruralIncome','urbanConsumption','ruralConsumption']
    if reviewed_csv is not None:
        with reviewed_csv.open(encoding='utf-8-sig', newline='') as source:
            records = list(csv.DictReader(source))
        out = Path(output_path) if output_path else ROOT/'data/warehouse/staging.jsonl'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in records),encoding='utf-8')
        return out,payload,len(records)
    for r in payload['records']:
        for i,m in enumerate(metrics):
            sid=next((ids[i] for years,ids in source_groups if r['year'] in years),r['sourceIds'][0])
            records.append(make(r['city'],r['year'],'城镇' if m.startswith('urban') else '农村','可支配收入' if 'Income' in m else '消费支出',r[m],sources[sid],f'{r["city"]}行/{r["year"]}年列','core'))
    for r in payload['structure']:
        records.append(make(r['city'],r['year'],r['group'],('收入来源/' if r['kind']=='income' else '消费构成/')+r['category'],r['value'],sources[r['sourceId']],f'{r["city"]}行/{r["category"]}列','core'))
    # New collectors write this same schema. Published values only; no generated
    # growth rates, interpolation, duplicated vintage counts or synthetic samples.
    for file in sorted((ROOT/'data/staging').glob('*.jsonl')):
        for line in file.read_text(encoding='utf-8').splitlines():
            if line.strip():records.append(json.loads(line))
    out=Path(output_path) if output_path else ROOT/'data/warehouse/staging.jsonl';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    return out,payload,len(records)

def make(city,year,population,indicator,value,source,locator,scope,unit='元/人',statistic='level'):
    edition=re.search(r'^(20\d{2})_',Path(source['localFile']).name) or re.search(r'/(20\d{2})(?:\d{2})?/',source['url'])
    publication_year=int(edition.group(1)) if edition else 0
    return {'city':city,'region':city,'year':str(year),'period':str(year),'frequency':'annual','population':population,'indicator':indicator,'value':str(value),'unit':unit,'statistic':statistic,'scope':scope,'source_url':source['url'],'source_file':source['localFile'],'source_locator':locator,'source_sha256':source['sha256'],'verification':'原件人工与独立OCR复核' if 'stats.gov.cn/sj/ndsj' in source['url'] else '官方正文核验','priority':10,'publication_year':publication_year}
