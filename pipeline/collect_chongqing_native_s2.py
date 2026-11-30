"""Official CQ yearbooks: discover target pages from native TOC, never parse cash/% as levels."""
import json,re
from pathlib import Path
from collections import defaultdict
import pdfplumber
from backend.config import ROOT
from pipeline.acquisition import load,sha
from pipeline.pdf_text_cache import extract
from pipeline.prepare import make
from pipeline.collect_nbs_structure import INCOME,CONSUMPTION
from pipeline.collect_district_pilot import REGIONS
O=ROOT/'data/processed/v3/s2'
ALIASES={'石柱县':'石柱土家族自治县','秀山县':'秀山土家族苗族自治县','酉阳县':'酉阳土家族苗族自治县','彭水县':'彭水苗族土家族自治县','綦江区(不含万盛)':'綦江区（不含万盛）'}
def compact(t):return re.sub(r'\s','',t)
def run():
 rows=[];anomalies=[];notes=[]
 base=json.loads((ROOT/'public/data/dashboard.json').read_text());known={(r['city'],r['year']):r for r in base['records']}
 for url,record in load().items():
  if record['region']!='重庆' or not record['file'].endswith('.pdf') or record['status'] not in ['downloaded','reused']:continue
  path=ROOT/record['file'];edition=int(re.search('20\\d\\d',record['years'])[0]);h=sha(path);source={'url':url,'localFile':record['file'],'sha256':h}
  with pdfplumber.open(path) as pdf:
   folder=extract(path,list(range(1,min(25,len(pdf.pages))+1)));toc='\n'.join(json.loads(p.read_text())['text'] for p in sorted(folder.glob('[0-9]*.json')) if int(p.stem)<=25)
   targets={}
   for line in toc.splitlines():
    target=re.search(r'(7-\d+|20-\d+)\s+(.+?)[·.…]{2,}\s*(\d+)\s*$',line)
    if not target:continue
    table,title,page=target[1],target[2],int(target[3])
    if ('各区县居民收支情况' in title) or (table.startswith('7-') and ('人均消费支出情况' in title or '人均可支配收入与现金可支配' in title)):
     targets[table]=(title,page)
   if not targets:anomalies.append({'file':record['file'],'reason':'native_TOC_targets_not_found; OCR_required_or_different_template'});continue
   # Recover physical/printed-page offset from actual numbered data pages.
   offsets=[]
   for i in [35,40,45]:
    if i>len(pdf.pages):continue
    t=pdf.pages[i-1].extract_text() or '';last=t.splitlines()[-1:] or ['']
    if re.fullmatch(r'\d{1,3}',last[0]):offsets.append(i-int(last[0]))
   if not offsets or len(set(offsets))!=1:anomalies.append({'file':record['file'],'reason':'printed_physical_page_offset_unconfirmed','offsets':offsets});continue
   offset=offsets[0];wanted=sorted({p+offset+j for _,p in targets.values() for j in [0,1] if 1<=p+offset+j<=len(pdf.pages)});folder=extract(path,wanted)
   for physical in wanted:
    text=json.loads((folder/f'{physical:04}.json').read_text())['text'];words=pdf.pages[physical-1].extract_words()
    title=re.search(r'(20-\d+)\s+各区县居民收支情况\((20\d\d)年\)',text)
    continued=re.search(r'(20-\d+)\s+续表',text)
    if title or (continued and continued[1] in targets and '消费支出' in text):
     year=int(title[2]) if title else edition-1;indicator='可支配收入' if title else '消费支出';assert year==edition-1
     for line in text.splitlines():
      # Only exact official district labels; regional aggregates are not districts.
      chinese=re.match(r'^#?([\u4e00-\u9fff（）()\s]+?)(?=[A-Za-z])',line)
      if not chinese:continue
      label=compact(chinese[1]);region=ALIASES.get(label,label)
      if region not in REGIONS:continue
      amounts=re.findall(r'(?<![\w.])\d+(?:\.\d+)?(?![\w.])',line)
      if not amounts:continue
      if len(amounts) not in [2,3]:anomalies.append({'file':record['file'],'page':physical,'line':line,'reason':'district_amount_columns_unconfirmed'});continue
      for pop,value in zip(['全体','城镇','农村'],amounts):
       r=make('重庆',year,pop,indicator,value,source,f'PDF物理第{physical}页；表{title[1] if title else continued[1]}；{label}行；{pop}元列；别名映射显式保存','core');r.update(region=region,priority=20,publication_year=edition,verification='S2官方年鉴原生文本/地区行/城乡金额列；行政名称按当年原表，区县验收矩阵待确认');rows.append(r)
      if len(amounts)==2:notes.append({'file':record['file'],'page':physical,'region':region,'year':year,'population':'农村','status':'officially_withheld_insufficient_survey_households','reason':'source footnote: rural sampled households fewer than50; blank not zero; final denominator approval pending'})
    # Each source page can contain two amount tables plus a percent table.
    blocks=re.split(r'(?m)^\s*(?=7-\d+\s)',text)
    for block in blocks:
     heading=re.match(r'\s*(7-\d+)\s+(.+)',block)
     if not heading or heading[1] not in targets:continue
     title=targets[heading[1]][0];pop='农村' if '农村' in title else '城镇' if '城镇' in title else '全体';income='可支配收入' in title
     if not ('单位：元' in compact(block) or '单位:元' in compact(block)):continue
     # Stop income at the explicit cash subsection. Its separate net amounts
     # are never mixed into the unified disposable-income components.
     if income:block=block.split('#现金可支配收入')[0]
     years=re.search(r'指\s*标\s+Item\s+(20\d\d)\s+(20\d\d)',block)
     if not years:anomalies.append({'file':record['file'],'page':physical,'table':heading[1],'reason':'two_amount_year_headers_missing'});continue
     years=[int(years[1]),int(years[2])];labels=INCOME if income else CONSUMPTION;data={};total=None
     for line in block.splitlines():
      c=compact(line);numbers=re.findall(r'(?<![\w.])\d+(?:\.\d+)?(?![\w.])',line)
      if len(numbers)!=2:continue
      head=c.split('Income')[0].split('Food')[0]
      for label in labels:
       if c.startswith(label):data[label]=list(map(float,numbers))
      if c.startswith('可支配收入Per') or c.startswith('消费支出Per'):total=list(map(float,numbers))
     if len(data)!=len(labels) or total is None:anomalies.append({'file':record['file'],'page':physical,'table':heading[1],'reason':'component_rows_missing','labels':list(data)});continue
     for yi,year in enumerate(years):
      assert year in [edition-2,edition-1]
      if abs(sum(v[yi] for v in data.values())-total[yi])>4:raise ValueError(('component_sum',record['file'],physical,year))
      total_matches=True
      if pop in ['城镇','农村']:
       metric=('urban' if pop=='城镇' else 'rural')+('Income' if income else 'Consumption');total_matches=abs(total[yi]-known[('重庆',year)][metric])<=.51
       if not total_matches:anomalies.append({'file':record['file'],'page':physical,'year':year,'population':pop,'reason':'official_total_source_difference','value':total[yi],'selected_total':known[('重庆',year)][metric]})
      for label,v in [(('可支配收入' if income else '消费支出'),total)]+[(('收入来源/' if income else '消费构成/')+k,v) for k,v in data.items()]:
       r=make('重庆',year,pop,label,v[yi],source,f'PDF物理第{physical}页；表{heading[1]}；{label}行；{year}元金额列（现金与百分比表排除）','core');r.update(priority=20,publication_year=edition,verification='S2官方PDF原生金额/单位年列/分项和/总量交叉核对通过' if total_matches else 'S2官方PDF原生金额；总量来源差异待审');rows.append(r)
 O.mkdir(parents=True,exist_ok=True);(O/'chongqing_native_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows));(O/'chongqing_native_anomalies.json').write_text(json.dumps({'anomalies':anomalies,'notes':notes,'aliases':ALIASES},ensure_ascii=False,indent=2));print('CQ native candidates',len(rows),'anomalies',len(anomalies),'withheld cells',len(notes))
if __name__=='__main__':run()
