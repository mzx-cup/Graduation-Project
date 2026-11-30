"""Native PDF district collection; old net-income and blank columns never shifted."""
import json,re
from pathlib import Path
import pdfplumber
from backend.config import ROOT
from pipeline.acquisition import load,sha
from pipeline.pdf_text_cache import extract
from pipeline.prepare import make
from pipeline.collect_nbs_structure import INCOME,CONSUMPTION
O=ROOT/'data/processed/v3/s2'
ALIAS={'人均可支配收入':'可支配收入','人均消费支出':'消费支出','交通和通信':'消费构成/交通通信','教育、文化和娱乐':'消费构成/教育文化娱乐'}
for name in INCOME:ALIAS[name]='收入来源/'+name
for name in CONSUMPTION:ALIAS[name]='消费构成/'+name
REGIONS=['门头沟区','房山区','通州区','顺义区','大兴区','昌平区','怀柔区','平谷区','密云区','延庆区']
def collect():
 rows=[];exceptions=[];notes=[]
 for u,r in load().items():
  if r['city']!='北京' or not r['file'].endswith('.pdf') or r['status'] not in ['downloaded','reused']:continue
  edition=re.search(r'(20\d\d)年',r['years'])
  if not edition:continue
  edition=int(edition[1]);path=ROOT/r['file'];h=sha(path);source={'url':u,'localFile':r['file'],'sha256':h};folder=extract(path)
  with pdfplumber.open(path) as pdf:
   for file in sorted(folder.glob('[0-9]*.json')):
    d=json.loads(file.read_text());text=d['text'];page=d['page'];full='全体居民收支情况' in text;urban='城镇居民收支情况' in text
    def add(year,pop,indicator,value,locator):
     row=make('北京',year,pop,indicator,value,source,locator,'core');row.update(region='门头沟区',publication_year=edition,priority=20,verification='S2官方PDF原生文本/表头单位年列/分项和及跨表核对；区县边界与准入待确认');rows.append(row)
    if (full or urban) and '人均可支配收入' in text and '单位：元' in text:
     years=re.findall(r'项\s*目\s+(20\d\d)\s+(20\d\d)',text)
     if len(years)!=1:exceptions.append({'source':r['file'],'page':page,'reason':'year_header_missing'});continue
     years=[int(x) for x in years[0]];pop='全体' if full else '城镇';amounts={}
     for line in text.splitlines():
      parts=line.split()
      if parts and parts[0] in ALIAS:
       if len(parts)<3 or not all(re.fullmatch(r'\d+(?:\.\d+)?',v) for v in parts[1:3]):raise ValueError(('native table numeric cells',line))
       amounts[ALIAS[parts[0]]]=[float(v) for v in parts[1:3]]
     if len(amounts)!=14:exceptions.append({'source':r['file'],'page':page,'reason':'14_indicator_rows_not_found','found':list(amounts)});continue
     for yi,year in enumerate(years):
      assert year==edition-1-yi
      assert abs(sum(amounts['收入来源/'+k][yi] for k in INCOME)-amounts['可支配收入'][yi])<=2
      assert abs(sum(amounts['消费构成/'+k][yi] for k in CONSUMPTION)-amounts['消费支出'][yi])<=4
      for indicator,values in amounts.items():add(year,pop,indicator,values[yi],f'PDF物理第{page}页；城乡收支分类表；{indicator}行；{year}金额列（增长率及养老金子项排除）')
    if '3-1 续表' in text and '人均纯收入' in text and '人均可支配收入' in text:
     # Native text positions are essential: the rural-income column is blank
     # in several years; splitting each row would shift a pure-income value.
     words=pdf.pages[page-1].extract_words();heads=sorted([w for w in words if w['text'] in ['人均可支配收入','人均消费支出','人均纯收入']],key=lambda w:w['x0'])
     if len(heads)!=7:exceptions.append({'source':r['file'],'page':page,'reason':'seven_column_header_unconfirmed'});continue
     centers=[(w['x0']+w['x1'])/2 for w in heads];definitions=[('全体','可支配收入'),('全体','消费支出'),('城镇','可支配收入'),('城镇','消费支出'),('农村','可支配收入'),('农村','纯收入_旧口径不纳入'),('农村','消费支出')]
     for yword in words:
      if not re.fullmatch(r'20\d{2}',yword['text']) or yword['x0']>=heads[0]['x0'] or yword['top']<=heads[0]['top']:continue
      year=int(yword['text'])
      if not 2013<=year<=2025:continue
      native=[w for w in words if abs(w['top']-yword['top'])<2 and w['x0']>yword['x1'] and re.fullmatch(r'\d+(?:\.\d+)?',w['text'])]
      for w in native:
       center=(w['x0']+w['x1'])/2;ci=min(range(7),key=lambda i:abs(centers[i]-center))
       if abs(centers[ci]-center)>28:raise ValueError(('ambiguous PDF column',w))
       pop,indicator=definitions[ci]
       if year<2015 or indicator.startswith('纯收入'):
        exceptions.append({'source':r['file'],'page':page,'year':year,'population':pop,'value':w['text'],'reason':'pre2015_local_old_definition_excluded'});continue
       add(year,pop,indicator,float(w['text']),f'PDF物理第{page}页；表3-1续表；{year}行；{pop}{indicator}列x={center:.2f}；空白原样保留')
     notes.append({'file':r['file'],'page':page,'notes':'local comparable series starts2015; printed footnote says rural publication stopped2018 but table contains2023/24 rural cells; do not infer structural N/A or fill2018-22 blanks; district eligibility pending'})
    if ('1-12' in text or '1-11' in text) and '公共财政预算收入' in text and '城镇居民人均' in text and '区 县' in text:
     for line in text.splitlines():
      compact=re.sub(r'\s','',line);region=next((n for n in REGIONS if compact.startswith(n)),None)
      if not region:continue
      cells=re.findall(r'\d+|(?<!\d)-(?!\d)',line[len(line.split()[0]):])
      # Names can contain spaces. Numeric tokens still end with exactly two
      # amount/rank pairs; fiscal/tax columns at the front are never collected.
      tokens=re.findall(r'\d+|(?<!\d)-(?!\d)',line)
      if len(tokens)<6:exceptions.append({'source':r['file'],'page':page,'line':line,'reason':'district_comparison_column_count'});continue
      for offset,pop in [(-4,'全体'),(-2,'城镇')]:
       value=float(tokens[offset]);rank=int(tokens[offset+1]);assert 1<=rank<=10 and value>10000
       row=make('北京',edition-1,pop,'可支配收入',value,source,f'PDF物理第{page}页；表1-11/12续表；{region}行；{pop}可支配收入元列（财政额与名次不采集）','core');row.update(region=region,publication_year=edition,priority=30,verification='S2官方PDF原生地区行/表头元单位/年鉴统计年核对；区县字典与准入待确认');rows.append(row)
 O.mkdir(parents=True,exist_ok=True);(O/'district_native_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows));(O/'district_native_anomalies.json').write_text(json.dumps({'anomalies':exceptions,'comparabilityNotes':notes},ensure_ascii=False,indent=2));print('native district candidates',len(rows),'notes/exclusions',len(exceptions))
if __name__=='__main__':collect()
