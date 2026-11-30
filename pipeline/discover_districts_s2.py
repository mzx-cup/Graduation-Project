"""Follow official catalogue links and attachments; no inferred table URLs."""
import json,re
from urllib.parse import urljoin,urlparse
from pipeline.acquisition import fetch,soup,M
SEEDS=[('重庆','武隆区','https://cqwl.gov.cn/bmjz_sites/bm/tjj/zwgk_98942/fdzdgknr_98944/tjxxtj/sjfb/tjnj/'),('北京','门头沟区','https://www.bjmtg.gov.cn/mtg11J032/ndsj53/mtgqbm_yjlist.shtml'),('重庆','重庆','https://tjj.cq.gov.cn/zwgk_233/tjnj/wap.html')]
def run():
 out=[]
 for city,region,url in SEEDS:
  p=fetch(url,city=city,region=region,indicators='官方年鉴目录')
  if not p:continue
  candidates=[]
  for a in soup(p).select('a[href]'):
   title=a.get_text('',strip=True)
   if any(str(y) in title for y in [2023,2024,2025]) and any(k in title for k in ['年鉴','统计资料汇编']):candidates.append((title,urljoin(url,a['href'])))
  for title,u in dict(candidates).items():
   page=fetch(u,city=city,region=region,years=title,indicators='年鉴详情')
   files=[]
   if page and page.suffix.lower()=='.pdf':
    files.append({'url':u,'file':str(page),'title':title})
   elif page:
    links=[urljoin(u,a['href']) for a in soup(page).select('a[href]')]
    # Public attachment links rendered by a standard downloadFj button, not href.
    for a in soup(page).select('[onclick]'):
     match=re.fullmatch(r"downloadFj\('[^']*','([^']+)'\)",a['onclick'].strip().rstrip(';'))
     if match:links.append(urljoin(u,match[1]))
    for link in sorted(set(links)):
     suffix=urlparse(link).path.lower()
     if suffix.endswith(('.pdf','.xls','.xlsx')):
      file=fetch(link,city=city,region=region,years=title,indicators='年鉴官方附件')
      files.append({'url':link,'file':str(file) if file else None,'title':title})
   out.append({'city':city,'region':region,'title':title,'url':u,'attachments':files})
 (M/'district_discovery_s2.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':run()
