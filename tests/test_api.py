"""Read-only integration checks against the running SQLite or MySQL API."""
import csv,io,json,hashlib
import httpx
from backend.config import ROOT
BASE='http://127.0.0.1:8000'
def test_published_snapshot_database_and_export_agree():
    health=httpx.get(BASE+'/api/health').raise_for_status().json()
    data=httpx.get(BASE+'/api/dashboard').raise_for_status().json()
    q=data['quality'];assert health['facts']==q['cleanedRows']
    assert health['datasetVersion']==data['meta']['datasetVersion']==q['runId']
    meta = data["meta"]
    assert (meta["defaultStart"], meta["defaultEnd"]) == (2013, 2025)
    records = [r for r in data["records"] if 2013 <= r["year"] <= 2025]
    assert len(records) == len(data["records"]) == 52
    assert {(r["city"], r["year"]) for r in records} == {
        (city, year) for city in meta["cities"] for year in range(2013, 2026)
    }
    assert meta["coreCells"] == len(data["records"]) * 4
    assert meta["targetCoreCells"] == len(meta["cities"]) * (2026 - meta["startYear"]) * 4
    exported=httpx.get(BASE+'/api/export').raise_for_status()
    rows=list(csv.DictReader(io.StringIO(exported.content.decode('utf-8-sig'))))
    assert len(rows) == int(exported.headers["x-record-count"])
    assert len(rows) == httpx.get(BASE+"/api/observations").json()["total"]
    assert all(2013 <= int(r["year"]) <= 2025 for r in rows)
    full = httpx.get(BASE+"/api/export?start=2013", timeout=30).raise_for_status()
    assert len(list(csv.DictReader(io.StringIO(full.content.decode("utf-8-sig"))))) == q["cleanedRows"] == int(full.headers["x-record-count"])
    assert sum(r['frequency']=='annual' and r['statistic']=='level' and r['region']==r['city'] and r['indicator'] in ['可支配收入','消费支出'] and r['population'] in ['城镇','农村'] for r in rows)==208
    assert not q['targetReached'] if q['coreFactRows']<8000 else q['targetReached']
    for s in data['sources']:assert hashlib.sha256((ROOT/s['localFile']).read_bytes()).hexdigest()==s['sha256']

def test_filters_pagination_and_invalid_ranges():
    result=httpx.get(BASE+'/api/observations',params={'city':'北京','start':2023,'end':2023,'population':'城镇','page_size':2}).raise_for_status().json()
    assert len(result['items'])<=2 and result['total']>=2
    assert all(r['city']=='北京' and r['year']==2023 and r['population']=='城镇' for r in result['items'])
    district=httpx.get(BASE+'/api/observations',params={'city':'重庆','region':'武隆区'}).json()
    assert district['total']>0 and all(r['region']=='武隆区' for r in district['items'])
    assert httpx.get(BASE+'/api/observations?start=2025&end=2020').status_code==422
    assert httpx.get(BASE+'/api/observations?page_size=10000').status_code==422
    assert httpx.get(BASE+'/api/pipeline/runs/missing').status_code==404
    assert httpx.get(BASE+'/api/observations',params={'indicator':"%' OR 1=1 --"}).json()['total']==0

def test_clustering_is_real_and_not_counted_as_raw_samples():
    model=httpx.get(BASE+'/api/analysis/clusters').raise_for_status().json()
    assert model['algorithm']=='PySpark MLlib KMeans'
    assert len(model['points'])==model['sampleCount']==48
    assert sum(c['count'] for c in model['clusters'])==48
    assert model['selectedK'] in [2,3,4] and -1<=model['silhouette']<=1
    eligible=[c for c in model['candidates'] if c['eligible']]
    assert model['silhouette']==max(c['silhouette'] for c in eligible)

def test_scope_metadata_exposes_audit_without_changing_published_snapshot():
    meta=httpx.get(BASE+'/api/research/scopes').raise_for_status().json()
    assert meta['defaultScope']=='formal'
    assert meta['researchScopes']['formal']['startYear']==2013
    assert meta['researchScopes']['extended']['startYear']==2013
    assert meta['researchScopes']['formal']['approved'] and meta['researchScopes']['formal']['isAcceptanceScope']
    assert meta['researchScopes']['extended']['approvedForFormalAcceptance']
    assert meta['livePublication']['status']=='current'
    live = meta['livePublication']['result']
    assert live['facts']==live['coreFactRows']>=8012
    assert meta['historyReview']['ledgerIntegrity']
    data = httpx.get(BASE+"/api/dashboard").raise_for_status().json()
    health = httpx.get(BASE+"/api/health").raise_for_status().json()
    assert health["facts"] == data["quality"]["cleanedRows"]
    assert data["meta"]["defaultStart"] == 2013
    assert data["meta"]["startYear"] == 2013
    assert data['quality']['targetReached'] and data['quality']['cleanedRows'] == data['quality']['coreFactRows']
    assert meta['livePublication']['result']['version']==data['meta']['datasetVersion']
    history = httpx.get(BASE+"/api/observations?start=2013&end=2019").raise_for_status().json()
    formal = httpx.get(BASE+"/api/observations").raise_for_status().json()
    assert formal["total"] == health["facts"]
    assert 0 < history["total"] < formal["total"]
    assert history["total"] + httpx.get(BASE+"/api/observations?start=2020&end=2025").json()["total"] == health["facts"]
    assert all(2013 <= r["year"] <= 2019 for r in history["items"])

def test_s2_metadata_explicitly_keeps_offline_draft_separate_from_database():
    import requests
    r=requests.get('http://127.0.0.1:8000/api/research/scopes',timeout=15);r.raise_for_status();m=r.json()
    assert m['defaultScope']=='formal'
    assert m['livePublication']['status']=='current'
    assert m['s2']['status']=='stale_configuration' and not m['s2']['result']['publishedToDatabase']
    assert m['s2']['municipalPanelSha256Integrity'] and m['s2']['availabilitySha256Integrity']
    assert m['s2']['result']['scopes']['extended']['totalsAvailable']==208
