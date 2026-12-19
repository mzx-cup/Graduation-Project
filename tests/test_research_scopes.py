import csv,json
from pathlib import Path
import pytest
from backend.config import ROOT
from backend.research import load_research,research_scope
from backend.s1_metadata import metadata

def test_formal_and_extended_share_the_approved_2013_2025_task_book_window():
    spec=load_research()
    assert spec['defaultScope']=='formal'
    assert (research_scope()['startYear'],research_scope()['endYear'])==(2013,2025)
    assert (research_scope('extended')['startYear'],research_scope('extended')['endYear'])==(2013,2025)
    assert research_scope()['approved'] and research_scope()['isAcceptanceScope']
    assert research_scope('extended')['approvedForFormalAcceptance']
    assert len(spec['coreIndicators'])==14 and spec['targetRows']==8000 and spec['minimumCompleteness']==.95
    assert not spec['eligibility']['pendingReviewCountsTowardTarget']

def test_unknown_scope_and_unapproved_formal_change_rejected(tmp_path):
    with pytest.raises(ValueError):research_scope('everything')
    spec=load_research();spec['researchScopes']['formal']['startYear']=2020
    file=tmp_path/'bad.json';file.write_text(json.dumps(spec))
    with pytest.raises(ValueError):load_research(file)

def test_historical_review_has_112_unique_raw_cells_with_sources():
    with (ROOT/'data/manifests/historical_review_112.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    assert len(rows)==112
    assert len({(r['city'],r['year'],r['population'],r['indicator']) for r in rows})==112
    assert {int(r['year']) for r in rows}==set(range(2013,2020))
    assert all(r['formal_eligible']=='False' and r['source_sha256'] and r['column']==r['year'] and r['unit']=='元/人' for r in rows)
    assert metadata()['historyReview']['ledgerIntegrity']

def test_scope_report_does_not_publish_or_add_history_to_formal():
    m=metadata()
    # S1/S2 JSON files are immutable snapshots of the earlier 2020–2025 configuration;
    # changing the approved window reports them as stale instead of silently rewriting evidence.
    assert m['audit']['status']=='stale_configuration'
    result=m['audit']['result']
    assert (result['scopes']['formal']['startYear'],result['scopes']['formal']['endYear'])==(2020,2025)
    assert (result['scopes']['extended']['startYear'],result['scopes']['extended']['endYear'])==(2013,2025)
    assert not any(s['targetReached'] for s in result['scopes'].values())
    assert m['historyReview']['ledgerIntegrity']

def test_collection_matrix_preserves_denominators_and_missing_cells():
    with (ROOT/'data/manifests/availability.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    assert len(rows)==1456
    assert sum(r['formalScope']=='True' for r in rows)==672
    assert any(r['status']=='not_yet_obtained' and r['value']=='' for r in rows)
    assert all(r['value']!='0' for r in rows if r['status']=='not_yet_obtained')

def test_beijing_pilot_is_raw_and_does_not_include_growth_column():
    file=ROOT/'data/trials/s1/beijing.jsonl';rows=[json.loads(l) for l in file.read_text(encoding='utf-8').splitlines()]
    assert len(rows)==280 and len({(r['year'],r['population'],r['indicator']) for r in rows})==280
    assert all(2015<=int(r['year'])<=2024 and r['statistic']=='level' and r['unit']=='元/人' and '待' in r['verification'] for r in rows)
    assert not (ROOT/'data/staging/beijing.jsonl').exists()

def test_trial_versions_do_not_become_new_facts_or_final_acceptance():
    s=json.loads((ROOT/'data/manifests/pilot_summary.json').read_text(encoding='utf-8'))
    assert s['pilotRows']>=s['pilotUniqueFacts']>s['potentiallyNewKeysVsArchiveAndV2']>0
    assert s['publishedAdded']==0 and s['allPilotValuesPendingReview']
    assert s['unresolvedTrialDifferences']>0
    assert s['pilotByPopulation']['全体']==28

def test_edition_year_is_not_the_observation_year():
    from pipeline.prepare import make
    row=make('北京',2013,'城镇','可支配收入',1,{'url':'https://www.stats.gov.cn/sj/ndsj/2018/html/CH0623.jpg','localFile':'data/sources/2018_CH0623.jpg','sha256':'fixture'},'fixture','core')
    assert row['publication_year']==2018 and row['year']=='2013'
    row=make('北京',2025,'城镇','可支配收入',1,{'url':'https://example.gov.cn/unknown','localFile':'data/unknown.html','sha256':'fixture'},'fixture','core')
    assert row['publication_year']==0
