"""Exercise version comparison without modifying the running research database."""

from datetime import datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend import publication_history as history
from backend.database import Base
from backend.models import DatasetSnapshot, Observation, PipelineRun


def test_published_versions_keep_evidence_and_compare_distinct_kinds(tmp_path, monkeypatch):
    monkeypatch.setattr(history, 'ROOT', tmp_path)
    engine = create_engine('sqlite://', poolclass=StaticPool, connect_args={'check_same_thread': False})
    Base.metadata.create_all(engine)

    def fact(key, version, value, region='万州区', locator='旧公报第 2 表'):
        return Observation(key=key, dataset_version=version, value=value, city='重庆', region=region,
                           year=2024, period='2024', frequency='annual', population='农村',
                           indicator='可支配收入', unit='元/人', statistic='level', scope='core',
                           source_url='https://example.org/statistics', source_file='source.pdf',
                           source_locator=locator, source_sha256='abc', verification='已核对')

    with Session(engine) as db, db.begin():
        db.add(DatasetSnapshot(name='research', version='release-1', payload={'quality': {'cleanedRows': 3}},
                               updated_at=datetime(2025, 12, 1)))
        db.add_all([fact('value', 'release-1', 100), fact('removed', 'release-1', 20, '云阳县'),
                    fact('source', 'release-1', 30, '开州区')])
    with Session(engine) as db, db.begin():
        snapshot = db.get(DatasetSnapshot, 'research')
        history.preserve_current_release(db, snapshot)
        db.execute(delete(Observation))
        db.add_all([fact('value', 'release-2', 105), fact('added', 'release-2', 40, '丰都县'),
                    fact('source', 'release-2', 30, '开州区', '新公报第 3 表')])
        snapshot.version = 'release-2'
        db.add(PipelineRun(id='failed-release', status='failed'))

    def test_db():
        with Session(engine) as db:
            yield db

    app = FastAPI()
    app.include_router(history.router)
    app.dependency_overrides[history.get_db] = test_db
    with TestClient(app) as client:
        assert [v['id'] for v in client.get('/api/publications').json()] == ['release-2', 'release-1']
        params = {'before': 'release-1', 'after': 'release-2'}
        response = client.get('/api/publications/compare', params=params).raise_for_status().json()
        assert response['summary'] == {'added': 1, 'removed': 1, 'revised': 2}
        assert response['beforeFacts'] == response['afterFacts'] == 3
        evidence = {entry['key']: entry for entry in response['items']}
        assert evidence['value']['changed'] == ['value']
        assert evidence['value']['before']['value'] == 100 and evidence['value']['after']['value'] == 105
        assert evidence['source']['changed'] == ['source_locator']
        assert evidence['source']['after']['source_locator'] == '新公报第 3 表'
        filtered = client.get('/api/publications/compare',
                              params={**params, 'kind': 'removed', 'search': '云阳'}).raise_for_status().json()
        assert filtered['total'] == 1 and filtered['items'][0]['after'] is None
        assert client.get('/api/publications/compare', params={**params, 'before': 'failed-release'}).status_code == 404
        assert client.get('/api/publications/compare', params={**params, 'before': 'release-2'}).status_code == 422
        history.archive_path('release-1').write_text('key,value\nmissing-fields,1\n', encoding='utf-8')
        assert client.get('/api/publications/compare', params=params).status_code == 409
