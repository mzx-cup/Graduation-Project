"""Build the dashboard from verified annual facts and published metadata."""
import csv
import hashlib
import json
from datetime import datetime

from pipeline.analysis import score_records
from .config import ROOT
from .research import research_scope
from .database import Session
from .models import DatasetSnapshot, Observation


def build_panel(rows, original, start_year=2020):
    core_rows = [row for row in rows if row['scope'] == 'core']
    wide = []
    structures = []
    sources_by_url = {source['url']: dict(source) for source in original['sources']}
    for r in rows:
        if r['source_url'] not in sources_by_url:
            sid = int(hashlib.sha256(r['source_url'].encode()).hexdigest()[:12], 16)
            sources_by_url[r['source_url']] = {
                'id': sid, 'title': '官方年鉴采集表', 'table': r['source_locator'],
                'coverage': str(r['year']), 'indicator': r['indicator'], 'url': r['source_url'],
                'localFile': r['source_file'], 'sha256': r['source_sha256'],
                'checked': datetime.now().date().isoformat(),
            }
    source_ids = {url: source['id'] for url, source in sources_by_url.items()}
    for city in original['meta']['cities']:
        for year in range(start_year, 2026):
            selected = [
                row for row in core_rows if row['city'] == city and row['region'] == city
                and row['year'] == year and row['frequency'] == 'annual' and row['statistic'] == 'level'
            ]
            record = {'city': city, 'year': year, 'sourceIds': []}
            for population, prefix in [('城镇', 'urban'), ('农村', 'rural')]:
                for indicator, suffix in [('可支配收入', 'Income'), ('消费支出', 'Consumption')]:
                    match = next((row for row in selected if row['population'] == population
                                  and row['indicator'] == indicator), None)
                    if match:
                        record[prefix + suffix] = match['value']
                        record['sourceIds'].append(source_ids[match['source_url']])
            if all(key in record for key in ['urbanIncome', 'ruralIncome', 'urbanConsumption', 'ruralConsumption']):
                wide.append(record)
            for r in selected:
                if r['indicator'].startswith(('收入来源/', '消费构成/')):
                    kind, category = r['indicator'].split('/', 1)
                    structures.append({
                        'city': city, 'year': year, 'group': r['population'],
                        'kind': 'income' if kind == '收入来源' else 'consumption',
                        'category': category, 'value': r['value'], 'sourceId': source_ids[r['source_url']],
                    })
    formal = [r for r in wide if r['year'] >= 2020]
    if len(formal) != 24:
        raise ValueError(f'Core city-year panel is incomplete ({len(formal)}/24); publication aborted')
    weights = score_records(formal)
    for r in wide:
        if r['year'] >= 2020:
            continue
        r.update(incomeRatio=r['urbanIncome']/r['ruralIncome'],
                 consumptionRatio=r['urbanConsumption']/r['ruralConsumption'],
                 incomeGap=r['urbanIncome']-r['ruralIncome'],
                 consumptionGap=r['urbanConsumption']-r['ruralConsumption'],
                 urbanRate=r['urbanConsumption']/r['urbanIncome']*100,
                 ruralRate=r['ruralConsumption']/r['ruralIncome']*100)
        r['normalized'] = {}
        for k in weights:
            low = min(point[k] for point in formal)
            high = max(point[k] for point in formal)
            proportion = min(1, max(0, (r[k]-low)/(high-low))) if high != low else 0
            r['normalized'][k] = 100 * (1-proportion if k.endswith('Ratio') else proportion)
        r['score'] = sum(r['normalized'][k]*weight for k,weight in weights.items())
    return wide, structures, list(sources_by_url.values()), weights


def dashboard_view(payload):
    """Apply current display defaults to old snapshots without rewriting the release."""
    formal = research_scope("formal")
    meta = payload["meta"]
    actual = len(payload["records"]) * 4
    target = len(meta["cities"]) * (meta["endYear"] - meta["startYear"] + 1) * 4
    return {**payload, "meta": {**meta, "defaultStart": formal["startYear"],
            "defaultEnd": formal["endYear"], "coreCells": actual, "targetCoreCells": target}}


def build_snapshot(original, panel, quality, model, transport):
    wide, structures, sources, weights = panel
    start_year = 2013 if quality.get('reviewedRelease') else 2020
    return dashboard_view({
        **original,
        'records': wide,
        'national': [row for row in original['national'] if 2020 <= row['year'] <= 2025],
        'structure': structures,
        'sources': sources,
        'meta': {
            **original['meta'],
            'startYear': start_year, 'endYear': 2025,
            'weights': weights, 'calibration': '2020—2025 年四市 24 条城市年度观测固定定标',
            'structureYears': sorted({item['year'] for item in structures}),
            'datasetVersion': quality['runId'], 'transport': transport, 'researchWindow': f'{start_year}—2025',
        },
        'quality': quality,
        'clustering': model,
    })


def seed_local_dashboard():
    archive = ROOT / 'data/processed/v2'
    with Session.begin() as db:
        if db.get(DatasetSnapshot, 'research') is not None:
            return
        quality = json.loads((archive / 'quality.json').read_text(encoding='utf-8'))
        model = json.loads((archive / 'clustering.json').read_text(encoding='utf-8'))
        original = json.loads((ROOT / 'public/data/dashboard.json').read_text(encoding='utf-8'))
        with (archive / 'facts_clean.csv').open(encoding='utf-8-sig', newline='') as file:
            rows = list(csv.DictReader(file))
        if len(rows) != quality['cleanedRows']:
            raise ValueError('清洗记录数与质量报告不一致')
        version = quality['runId']
        columns = set(Observation.__table__.columns.keys()) - {'dataset_version'}
        for row in rows:
            row['year'] = int(row['year'])
            row['value'] = float(row['value'])
            db.add(Observation(**{key: row[key] for key in columns}, dataset_version=version))
        snapshot = build_snapshot(original, build_panel(rows, original, 2013 if quality.get('reviewedRelease') else 2020), quality, model, 'SQLite → FastAPI')
        db.add(DatasetSnapshot(name='research', version=version, payload=snapshot))
