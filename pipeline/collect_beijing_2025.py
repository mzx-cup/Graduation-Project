"""Beijing 2025 explicit population categories; cached browser capture fallback is labelled."""
import json,re
from bs4 import BeautifulSoup
from backend.config import ROOT
from pipeline.prepare import make
from pipeline.collect_nbs_structure import CONSUMPTION,INCOME
URL='https://tjj.beijing.gov.cn/tjsj_31433/sjjd_31444/202601/t20260121_4451977.html'
INCOME_URL='https://tjj.beijing.gov.cn/tjsj_31433/sjjd_31444/202601/t20260121_4451962.html'
def extract_groups(text,kind='consumption'):
    text=re.sub(r'\s','',text);groups={};issues=[];labels=CONSUMPTION if kind=='consumption' else INCOME;suffix='支出' if kind=='consumption' else ''
    for pop in ['城镇','农村']:
        marker=pop+'居民人均'+labels[0]+suffix
        if marker not in text:issues.append({'population':pop,'reason':'explicit_population_category_paragraph_not_present'});continue
        paragraph=text[text.index(marker):].split('。',1)[0];values={}
        for label in labels:
            found=re.findall(r'人均'+re.escape(label)+suffix+r'(\d+)元',paragraph)
            if len(found)!=1:issues.append({'population':pop,'indicator':label,'reason':'unique_amount_not_found'});continue
            values[label]=float(found[0])
        if len(values)==len(labels):groups[pop]=values
    return groups,issues

def collect(download=False):
    from pipeline.acquisition import fetch,sha,load
    out=ROOT/'data/processed/v3/s2';out.mkdir(parents=True,exist_ok=True);rows=[];issues=[];captures=[]
    base=json.loads((ROOT/'public/data/dashboard.json').read_text());core=next(r for r in base['records'] if r['city']=='北京' and r['year']==2025)
    for url,kind in [(URL,'consumption'),(INCOME_URL,'income')]:
        prior=load().get(url,{});file=ROOT/'data/raw_v2/beijing_consumption_2025.html' if kind=='consumption' else None
        if prior.get('status') in ['downloaded','reused','browser_snapshot']:file=ROOT/prior['file']
        if download:
            result=fetch(url,city='北京',years=2025,indicators='城乡收支分类；不以全体替代')
            if result:file=result
        if file is None or not file.exists():issues.append({'kind':kind,'reason':'official_source_not_obtained; see acquisition log'});continue
        if prior.get('sha256'):assert sha(file)==prior['sha256']
        text=BeautifulSoup(file.read_bytes(),'html.parser').get_text('',strip=True);assert '2025年' in re.sub(r'\s','',text)
        groups,errors=extract_groups(text,kind);issues.extend({'kind':kind,**e} for e in errors)
        source={'url':url,'localFile':str(file.relative_to(ROOT)),'sha256':sha(file)};captures.append({'url':url,'file':source['localFile'],'sha256':source['sha256'],'captureKind':prior.get('status','legacy_html')})
        for pop,values in groups.items():
            expected=core[('urban' if pop=='城镇' else 'rural')+kind.title()]
            if abs(sum(values.values())-expected)>(4 if kind=='consumption' else 2):issues.append({'kind':kind,'population':pop,'reason':'published_total_mismatch'});continue
            for label,value in values.items():
                row=make('北京',2025,pop,('消费构成/' if kind=='consumption' else '收入来源/')+label,value,source,f'2025年{pop}明确分类段落；{label}金额','core');row.update(publication_year=2026,verification='S2官方正常浏览器可见正文快照/明确城乡分类段落/单位年列/总额核对' if prior.get('status')=='browser_snapshot' else 'S2官方明确城乡分类正文抽取/总额核对');rows.append(row)
    (out/'beijing_2025_availability.json').write_text(json.dumps({'candidateRows':len(rows),'issues':issues,'sources':captures,'allResidentDoesNotSubstitute':True},ensure_ascii=False,indent=2))
    (out/'beijing_2025_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows));print('Beijing2025 explicit urban/rural categories:',len(rows))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--download',action='store_true');a=p.parse_args();collect(a.download)
