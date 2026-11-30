import csv,json
from collections import Counter
from pathlib import Path
from backend.config import ROOT
from pipeline import acquisition
from pipeline.review_s2 import key,readrows
O=ROOT/'data/processed/v3/s2'
def csvrows(name):
    with (O/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def test_successful_source_reuses_cache_without_network_or_ledger_mutation(monkeypatch):
    state=acquisition.load();r=next(r for r in state.values() if r['status'] in ['downloaded','reused'] and r['file'].endswith('.jpg'))
    before=acquisition.STATE.read_bytes()
    def forbidden(*a,**k):raise AssertionError('Cached source attempted network access')
    monkeypatch.setattr(acquisition.requests,'get',forbidden)
    assert acquisition.fetch(r['url'])==ROOT/r['file']
    assert acquisition.STATE.read_bytes()==before

def test_restricted_sources_are_not_blindly_retried(monkeypatch):
    state=acquisition.load();r=next(r for r in state.values() if r['status']=='restricted')
    monkeypatch.setattr(acquisition.requests,'get',lambda *a,**k:(_ for _ in ()).throw(AssertionError('restricted retry')))
    assert acquisition.fetch(r['url']) is None

def test_panel_preserves_52_city_years_and_original_208_amounts():
    rows=csvrows('municipal_panel_2013_2025.csv');original=json.loads((ROOT/'public/data/dashboard.json').read_text());known={(r['city'],int(r['year'])):r for r in rows}
    assert len(rows)==len(known)==52
    for r in original['records']:
        current=known[(r['city'],r['year'])]
        for new,old in [('urban_income','urbanIncome'),('rural_income','ruralIncome'),('urban_consumption','urbanConsumption'),('rural_consumption','ruralConsumption')]:assert float(current[new])==r[old]

def test_collection_completeness_is_not_final_acceptance():
    matrix=csvrows('municipal_availability.csv');q=json.loads((O/'quality.json').read_text())
    assert len(matrix)==1456 and sum(r['formal_scope']=='True' for r in matrix)==672
    assert q['scopes']['extended']['totalsAvailable']==208 and q['scopes']['formal']['totalsAvailable']==96
    assert not q['publishedToDatabase']
    for scope in q['scopes'].values():
        assert scope['availableCells']==scope['evidenceReviewedCells']+scope['pendingCells']
        assert scope['expectedCells']==scope['availableCells']+scope['missingCells']
        assert scope['evidenceReviewedCells']<scope['availableCells']<scope['expectedCells']
        assert not scope['targetReached']
    assert all(r['value']=='' for r in matrix if r['status']=='missing')

def test_source_disagreements_are_not_averaged_or_hidden():
    rows=csvrows('source_difference_review.csv')
    assert len(rows)==155
    assert sum(r['review_status']=='compatible_with_lower_printed_precision' for r in rows)==145
    unresolved=[r for r in rows if r['review_status']=='source_amount_difference_unresolved_revision_basis'];assert len(unresolved)==10
    assert all('never_average' in r['decision'] for r in rows)
    # Explicit printed disagreement exceeds rounding; its alternative is preserved.
    assert any(r['selectedValue']=='1595.0' and r['trialValue']=='1596.1' for r in unresolved)

def test_native_2025_income_columns_are_amounts_not_growth_rates():
    rows=readrows(O/'release_2025_candidates.jsonl');cq=[r for r in rows if r['city']=='重庆' and r['population'] in ['城镇','农村']]
    assert len(cq)==10
    urban={r['indicator']:float(r['value']) for r in cq if r['population']=='城镇'}
    assert urban['收入来源/工资性收入']==30383 and urban['可支配收入']==51854
    assert abs(sum(v for k,v in urban.items() if k!='可支配收入')-urban['可支配收入'])<=2
    assert not any(r['population'] in ['城镇','农村'] and r['city']=='北京' for r in rows)

def test_manual_ocr_exception_is_source_anchored_and_never_sum_inferred():
    rows=[r for r in readrows(O/'manual_verified_candidates.jsonl') if r['city']=='天津'];assert len(rows)==9
    assert next(r for r in rows if r['indicator']=='消费构成/居住')['value']=='8411'
    d=json.loads((ROOT/'data/raw_v3/s2/manual_review_decisions.json').read_text())['decisions'][0]
    assert acquisition.sha(ROOT/d['source_file'])==d['source_sha256']

def test_district_blanks_old_pure_income_and_all_residents_are_separate():
    rows=readrows(O/'district_native_candidates.jsonl')
    assert rows and min(int(r['year']) for r in rows)>=2015
    assert all('纯收入' not in r['indicator'] for r in rows)
    assert not any(r['region']=='门头沟区' and r['population']=='农村' and 2018<=int(r['year'])<=2022 for r in rows)
    assert any(r['population']=='全体' for r in rows) and any(r['population']=='城镇' for r in rows)
    assert len({key(r) for r in rows})<len(rows) # multi-edition overlap is real, never counted twice

def test_cq_native_cash_and_percent_sections_are_excluded():
    rows=readrows(O/'chongqing_native_candidates.jsonl')
    assert rows and {r['year'] for r in rows}<={'2022','2023','2024'}
    rural={r['indicator']:float(r['value']) for r in rows if r['year']=='2024' and r['region']=='重庆' and r['population']=='农村'}
    assert rural['可支配收入']==22221 and rural['收入来源/工资性收入']==7990
    assert rural['收入来源/工资性收入']!=7917 # printed cash-wage line is a different statistic
    urban={r['indicator']:float(r['value']) for r in rows if r['year']=='2024' and r['region']=='重庆' and r['population']=='城镇'}
    assert urban['消费支出']==32360 and urban['消费构成/食品烟酒']==9965
    assert all('现金' not in r['indicator'] and r['unit']=='元/人' for r in rows)

def test_cq_withheld_rural_cells_and_aliases_are_explicit():
    rows=readrows(O/'chongqing_native_candidates.jsonl');d=json.loads((O/'chongqing_native_anomalies.json').read_text())
    assert any(r['region']=='忠县' for r in rows)
    assert any(r['region']=='石柱土家族自治县' for r in rows)
    assert not any(r['region']=='石柱县' for r in rows)
    withheld={'渝中区','大渡口区','江北区','沙坪坝区','南岸区'}
    assert not any(r['region'] in withheld and r['population']=='农村' for r in rows)
    assert {r['region'] for r in d['notes']}==withheld
    assert all('fewer than50' in r['reason'] for r in d['notes'])

def test_all_resident_release_does_not_fabricate_beijing_urban_rural_structure():
    from pipeline.collect_beijing_2025 import extract_groups
    text='2025年，全市居民人均食品烟酒支出10247元；人均衣着支出2144元。城镇居民人均消费支出54122元，农村居民人均消费支出28081元。'
    groups,issues=extract_groups(text)
    assert groups=={} and {r['population'] for r in issues}=={'城镇','农村'}

def test_beijing2025_actual_snapshots_keep_income_and_consumption_separate():
    rows=readrows(O/'beijing_2025_candidates.jsonl');assert len(rows)==24
    urban={r['indicator']:float(r['value']) for r in rows if r['population']=='城镇'}
    rural={r['indicator']:float(r['value']) for r in rows if r['population']=='农村'}
    assert urban['消费构成/居住']==21027 and rural['消费构成/居住']==9017
    assert urban['收入来源/工资性收入']==61533 and rural['收入来源/工资性收入']==30207
    info=json.loads((O/'beijing_2025_availability.json').read_text());assert not info['issues']
    assert all(s['captureKind']=='browser_snapshot' for s in info['sources'])

def test_shanghai_dom_amounts_are_not_the_published_percentages():
    rows=readrows(O/'shanghai_native_candidates.jsonl');assert len(rows)==9
    assert {r['year'] for r in rows}=={'2021'}
    values={r['indicator']:float(r['value']) for r in rows}
    assert values['消费构成/食品烟酒']==12878 and values['消费构成/食品烟酒']!=25.1
    assert sum(v for k,v in values.items() if k!='消费支出')==values['消费支出']==51295

def test_shanghai_rural_2022_manual_cells_match_archived_official_row():
    rows=[r for r in readrows(O/'manual_verified_candidates.jsonl') if r['city']=='上海']
    assert len(rows)==9 and all(r['year']=='2022' and r['population']=='农村' for r in rows)
    v={r['indicator']:float(r['value']) for r in rows}
    assert v['消费支出']==27430.3 and v['消费构成/食品烟酒']==10604
    assert abs(sum(n for k,n in v.items() if k!='消费支出')-v['消费支出'])<=.5

def test_2014_2024_collected_matrix_complete_without_imputing_end_year_gaps():
    rows=csvrows('municipal_availability.csv')
    for year in range(2014,2025):
        part=[r for r in rows if int(r['year'])==year]
        assert len(part)==112 and all(r['value']!='' for r in part)
    assert any(r['status']=='missing' and r['value']=='' for r in rows if r['year'] in ['2013','2025'])
