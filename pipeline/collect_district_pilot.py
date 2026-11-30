"""Small district feasibility pilot. Published income levels only, no ranks/yoy inflation."""
import hashlib,json,re
from pathlib import Path
from backend.config import ROOT
from pipeline.prepare import make
URL='https://cqwl.gov.cn/bmjz_sites/bm/tjj/zwgk_98942/fdzdgknr_98944/tjxxtj/sjfb/tjnj/202501/W020250113400073922843.pdf'
REGIONS='万州区 黔江区 涪陵区 渝中区 大渡口区 江北区 沙坪坝区 九龙坡区 南岸区 北碚区 渝北区 巴南区 长寿区 江津区 合川区 永川区 南川区 綦江区（不含万盛） 大足区 璧山区 铜梁区 潼南区 荣昌区 开州区 梁平区 武隆区 城口县 丰都县 垫江县 忠县 云阳县 奉节县 巫山县 巫溪县 石柱土家族自治县 秀山土家族苗族自治县 酉阳土家族苗族自治县 彭水苗族土家族自治县'.split()
def normalized(text):return re.sub(r'\s','',text).replace('(','（').replace(')','）')
def collect():
    file=ROOT/'data/raw_v2/wulong_2024.pdf';source={'url':URL,'localFile':str(file.relative_to(ROOT)),'sha256':hashlib.sha256(file.read_bytes()).hexdigest()}
    rows=[];review=[]
    for line in (ROOT/'data/raw_v2/wulong_pages/ocr.jsonl').read_text().splitlines():
        doc=json.loads(line);page=int(Path(doc['file']).stem.split('-')[-1]);pop={259:'全体',260:'城镇',261:'农村'}[page]
        assert any('2023' in b['text'] and '人均可支配收入' in b['text'] for b in doc['blocks']), 'Year/table header mismatch'
        for region in REGIONS:
            labels=[b for b in doc['blocks'] if b['x']<.3 and normalized(b['text'])==region]
            if len(labels)!=1:review.append({'region':region,'page':page,'reason':'region_label_missing'});continue
            label=labels[0];cells=[b for b in doc['blocks'] if .31<b['x']<.43 and abs(b['y']-label['y'])<.007]
            if len(cells)!=1 or label['confidence']<.8 or cells[0]['confidence']<.8 or not re.fullmatch(r'\d{4,6}',cells[0]['text']):
                review.append({'region':region,'page':page,'reason':'missing_or_ambiguous_amount','cells':cells});continue
            value=float(cells[0]['text']);row=make('重庆',2023,pop,'可支配收入',value,source,f'PDF第{page}页；表16-{page-238}；{region}行；绝对额（元）列','core')
            row.update(region=region,priority=40,publication_year=2024,verification='官方PDF渲染＋OCR行列定位；表头及部分数值人工核查，待逐格复核')
            rows.append(row)
    out=ROOT/'data/staging/district_pilot.jsonl';out.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    (ROOT/'data/raw_v2/wulong_pages/review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2))
    print(json.dumps({'districtFacts':len(rows),'reviewItems':len(review),'year':2023,'cities':['重庆'],'coverage':'试采，不代表其他城市或年份已覆盖'},ensure_ascii=False))
if __name__=='__main__':collect()
