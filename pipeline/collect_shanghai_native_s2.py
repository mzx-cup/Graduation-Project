"""Parse archived official DOM table cells; only process an explicitly missing year."""
import json,re
from backend.config import ROOT
from pipeline.acquisition import load,sha
from pipeline.collect_nbs_structure import CONSUMPTION
from pipeline.prepare import make
O=ROOT/'data/processed/v3/s2';URL='https://tjj.sh.gov.cn/tjnj/2025tjnj/C0914.htm'
def run():
    record=load()[URL];file=ROOT/record['file'];assert sha(file)==record['sha256'];tables=json.loads(file.read_text())['tables'];assert len(tables)==1
    table=tables[0];assert '城镇' in ''.join(table[0]) and '2021' in ''.join(table[0]);header=next(r for r in table if len(r)==5 and r[1:] == ['2021','2022','2023','2024']);data={}
    for row in table[table.index(header)+1:]:
        if not row:continue
        label=re.sub(r'\s','',row[0])
        if '%' in label or '％' in label:break # later rows are published shares, not yuan
        indicator='消费支出' if label=='消费支出（元/人）' else '消费构成/'+label if label in CONSUMPTION else None
        if indicator:
            assert len(row)==5 and indicator not in data;data[indicator]=[float(re.sub(r'\s','',v)) for v in row[1:]]
    assert len(data)==9
    source={'url':URL,'localFile':record['file'],'sha256':record['sha256']};base=json.loads((ROOT/'public/data/dashboard.json').read_text());rows=[]
    # Other years were already obtained: avoid adding redundant source versions.
    for year in [2021]:
        index=header[1:].index(str(year));expected=next(r['urbanConsumption'] for r in base['records'] if r['city']=='上海' and r['year']==year)
        assert abs(data['消费支出'][index]-expected)<=.5
        assert abs(sum(v[index] for k,v in data.items() if k!='消费支出')-data['消费支出'][index])<=4
        for indicator,values in data.items():
            r=make('上海',year,'城镇',indicator,values[index],source,f'上海2025年鉴表9.14；{indicator}行；{year}金额列；下半区百分比排除；DOM单元格快照','core');r.update(priority=20,publication_year=2025,verification='S2官方正常浏览器DOM表格金额/表头单位/年列/分项和/总量交叉核对');rows.append(r)
    (O/'shanghai_native_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows));print('SH native missing-year candidates',len(rows))
if __name__=='__main__':run()
