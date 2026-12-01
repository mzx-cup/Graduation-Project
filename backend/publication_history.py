"""Compare committed publication facts using their stable observation keys."""

import csv
import math
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import ROOT
from .database import get_db
from .models import DatasetSnapshot, Observation, PipelineRun, now

router = APIRouter(prefix='/api/publications')
Db = Annotated[Session, Depends(get_db)]
DIMENSIONS = ('city', 'region', 'period', 'frequency', 'population', 'indicator', 'unit', 'statistic')
SOURCE = ('source_url', 'source_locator', 'source_sha256', 'verification')
FIELDS = ('key', *DIMENSIONS, 'scope', 'value', *SOURCE)
Change = Literal['added', 'removed', 'revised']
RELEASE_PREFIX = 'release:'


def archive_target(version: str) -> Path | None:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,59}', version):
        return None
    return ROOT / 'data' / 'warehouse' / version / 'facts_clean.csv'


def archive_path(version: str) -> Path | None:
    path = archive_target(version)
    return path if path and path.is_file() else None


def fact_rows(db: Session, version: str):
    query = select(*(getattr(Observation, field) for field in FIELDS)).where(
        Observation.dataset_version == version)
    return db.execute(query).mappings()


def register_release(db: Session, version: str, count: int | None, published_at=None):
    name = RELEASE_PREFIX + version
    if db.get(DatasetSnapshot, name) is None:
        db.add(DatasetSnapshot(name=name, version=version, payload={'facts': count},
                               updated_at=published_at or now()))


def preserve_current_release(db: Session, current: DatasetSnapshot):
    """Archive earlier installs whose live snapshot has never had its own CSV."""
    count = current.payload.get('quality', {}).get('cleanedRows')
    if not archive_path(current.version):
        path = archive_target(current.version)
        if not path:
            raise ValueError('当前发布版本无法建立有效存档')
        rows = [dict(row) for row in fact_rows(db, current.version)]
        if not rows or (count is not None and len(rows) != count):
            raise ValueError('当前发布记录不完整，无法保留历史版本')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode='w', encoding='utf-8-sig', newline='', dir=path.parent,
                                    suffix='.tmp', delete=False) as file:
                temporary = Path(file.name)
                writer = csv.DictWriter(file, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            temporary.replace(path)
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)
    register_release(db, current.version, count, current.updated_at)


def published(db: Session):
    current = db.get(DatasetSnapshot, 'research')
    runs = db.scalars(select(PipelineRun).where(PipelineRun.status == 'succeeded')
                      .order_by(PipelineRun.finished_at.desc()))
    entries = {}
    if current:
        entries[current.version] = {'id': current.version, 'current': True,
                                   'publishedAt': current.updated_at.isoformat() + 'Z',
                                   'facts': current.payload.get('quality', {}).get('cleanedRows')}
    releases = db.scalars(select(DatasetSnapshot).where(DatasetSnapshot.name.startswith(RELEASE_PREFIX)))
    for release in releases:
        if release.version not in entries and archive_path(release.version):
            entries[release.version] = {'id': release.version, 'current': False,
                                        'publishedAt': release.updated_at.isoformat() + 'Z',
                                        'facts': release.payload.get('facts')}
    for run in runs:
        if run.id not in entries and archive_path(run.id):
            entries[run.id] = {'id': run.id, 'current': False,
                               'publishedAt': (run.finished_at or run.started_at).isoformat() + 'Z',
                               'facts': (run.summary or {}).get('cleanedRows')}
    return dict(sorted(entries.items(), key=lambda item: (item[1]['current'], item[1]['publishedAt']), reverse=True))


def load_facts(db: Session, publication: dict):
    version = publication['id']
    try:
        if publication['current']:
            records = [dict(row) for row in fact_rows(db, version)]
        else:
            records = []
        if not records:
            path = archive_path(version)
            if not path:
                raise ValueError('snapshot unavailable')
            with path.open(encoding='utf-8-sig', newline='') as file:
                reader = csv.DictReader(file)
                records = [{field: row[field] for field in FIELDS} for row in reader]
        expected = publication['facts']
        if not records or (expected is not None and len(records) != expected):
            raise ValueError('invalid snapshot row count')
        indexed = {}
        for row in records:
            row['value'] = float(row['value'])
            if not math.isfinite(row['value']) or not row['key'] or row['key'] in indexed:
                raise ValueError('invalid or duplicate fact')
            indexed[row['key']] = row
        return indexed
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as error:
        raise HTTPException(409, '该版本的事实存档缺失或不完整，无法进行可靠比较') from error


@router.get('')
def versions(db: Db):
    return list(published(db).values())


@router.get('/compare')
def compare(db: Db, before: str = Query(max_length=60), after: str = Query(max_length=60),
            kind: Change | None = None, search: str = Query('', max_length=100),
            page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    if before == after:
        raise HTTPException(422, '请选择两个不同的发布版本')
    catalog = published(db)
    if before not in catalog or after not in catalog:
        raise HTTPException(404, '该发布版本不可用')
    older, newer = load_facts(db, catalog[before]), load_facts(db, catalog[after])
    totals = {'added': 0, 'removed': 0, 'revised': 0}
    items = []
    needle = search.strip().casefold()
    for key in older.keys() | newer.keys():
        old, new = older.get(key), newer.get(key)
        record = new or old
        if needle and needle not in ' '.join(str(record[field]) for field in DIMENSIONS).casefold():
            continue
        changed = [field for field in ('value', 'scope', *SOURCE) if old and new and old[field] != new[field]]
        if old and new and not changed:
            continue
        change = 'added' if old is None else 'removed' if new is None else 'revised'
        totals[change] += 1
        if kind is None or kind == change:
            items.append({'key': key, 'kind': change, 'changed': changed, 'before': old, 'after': new})
    items.sort(key=lambda item: tuple((item['after'] or item['before'])[field] for field in DIMENSIONS) + (item['key'],))
    offset = (page - 1) * page_size
    return {'summary': totals, 'total': len(items), 'items': items[offset:offset + page_size],
            'beforeFacts': len(older), 'afterFacts': len(newer)}
