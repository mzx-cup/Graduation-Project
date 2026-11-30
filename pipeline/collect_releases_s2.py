"""Structured official 2025 release extraction, retaining population granularity."""
import json,re
from pathlib import Path
from backend.config import ROOT
from pipeline.acquisition import fetch,soup,sha
from pipeline.prepare import make
from pipeline.collect_nbs_structure import INCOME,CONSUMPTION
OUT=ROOT/'data/processed/v3/s2'
def collect():
    base=json.loads((ROOT/'public/data/dashboard.json').read_text());srcs={s['id']:s for s in base['sources']};rows=[];checks=[]
    # The full official CQ bulletin is already archived. Do not download it again.
    src=srcs[33];p=ROOT/src['localFile'];assert sha(p)==src['sha256'];s=soup(p)
    tables=[t for t in s.select('table') if all(x in t.get_text() for x in INCOME)]
    assert len(tables)==1
    table=tables[0];text=re.sub(r'\s','',table.get_text());assert all(x in text for x in ['全市居民','城镇居民','农村居民','绝对量（元）'])
    values={}
    for tr in table.select('tr'):
        cells=[re.sub(r'\s','',c.get_text()) for c in tr.find_all(['td','th'],recursive=False)]
        if cells and cells[0] in ['人均可支配收入']+INCOME:
            assert len(cells)==7,cells
            values[cells[0]]=[float(cells[i]) for i in [1,3,5]]
    assert len(values)==5
    for i,pop in enumerate(['全体','城镇','农村']):
        assert abs(sum(values[k][i] for k in INCOME)-values['人均可支配收入'][i])<=2
        for label in ['人均可支配收入']+INCOME:
            r=make('重庆',2025,pop,'可支配收入' if label=='人均可支配收入' else '收入来源/'+label,values[label][i],src,f'表8 2025年；{label}行；{pop}绝对量元列（增长率排除）','core');r.update(priority=10,publication_year=2026,verification='S2官方HTML单元格/表8年单位城乡列/四分项和/总量交叉核验');rows.append(r)
    # Tianjin native release has all-resident amounts only for detailed categories.
    src=srcs[31];p=ROOT/src['localFile'];assert sha(p)==src['sha256'];text=re.sub(r'\s','',soup(p).get_text())
    for label in INCOME+CONSUMPTION:
        prefix='收入来源/' if label in INCOME else '消费构成/'
        matches=re.findall(r'人均'+re.escape(label)+(r'(?:消费)?支出' if label in CONSUMPTION else '')+r'(\d+)元',text)
        if len(matches)==1:
            r=make('天津',2025,'全体',prefix+label,float(matches[0]),src,f'2025年居民收入和消费支出；全体居民{label}金额正文（非城乡分类）','core');r.update(publication_year=2026,verification='S2官方正文唯一金额抽取；全体居民单列，待准入确认');rows.append(r)
    for srcid in [29]:
        src=srcs[srcid];p=ROOT/src['localFile'];assert sha(p)==src['sha256'];text=re.sub(r'\s','',soup(p).get_text())
        for label in INCOME:
            matches=re.findall(r'人均'+label+r'(\d+)元',text)
            if len(matches)==1:
                r=make('北京',2025,'全体','收入来源/'+label,float(matches[0]),src,f'2025年统计公报人民生活段；全体居民{label}金额','core');r.update(publication_year=2026,verification='S2官方正文唯一金额抽取；全体居民单列，待准入确认');rows.append(r)
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'release_2025_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    print('release rows',len(rows),'municipal urban/rural',sum(r['population']!='全体' for r in rows))
if __name__=='__main__':collect()
