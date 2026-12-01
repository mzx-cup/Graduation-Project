"""API and persistence for locally uploaded datasets."""
import json
import logging
import re
from functools import partial
from pathlib import Path, PurePosixPath
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .ai_cleaning import clean_file
from .config import settings
from .database import Session as SessionFactory, get_db
from .models import Observation, UploadedDataset, UploadCleaningJob
from .local_ai import generate
from .upload_analysis import MAX_BYTES, TARGET_YEAR, summarize

logger = logging.getLogger(__name__)
router = APIRouter(prefix='/api/uploads', tags=['本地数据分析'])
Db = Annotated[Session, Depends(get_db)]


def describe(dataset):
    return {
        'id': dataset.id,
        'filename': dataset.filename,
        'createdAt': dataset.created_at.isoformat() + 'Z',
        'rowCount': dataset.row_count,
    }


@router.get('')
def list_uploads(db: Db):
    stmt = select(UploadedDataset.id, UploadedDataset.filename, UploadedDataset.created_at,
                  UploadedDataset.row_count).order_by(UploadedDataset.created_at.desc()).limit(100)
    return [describe(dataset) for dataset in db.execute(stmt)]


async def read_upload(request, filename):
    if request.headers.get('content-type') != 'application/octet-stream':
        raise HTTPException(415, '上传内容须为 application/octet-stream')
    filename = PurePosixPath(filename.replace('\\', '/')).name
    if Path(filename).suffix.lower() not in {'.csv', '.xlsx'}:
        raise HTTPException(422, '请上传 CSV 或 XLSX 文件')
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, '单个文件最多 5 MB')
        content.extend(chunk)
    return filename, bytes(content)


def update_job(key, **values):
    with SessionFactory.begin() as db:
        db.execute(update(UploadCleaningJob).where(UploadCleaningJob.id == key).values(**values))


def run_cleaning(key, name, content):
    try:
        rows, report = clean_file(
            name, content, partial(generate, wait=True),
            lambda stage: update_job(key, stage=stage),
        )
        if not rows:
            update_job(key, stage='failed', report=report, error='清洗后没有有效记录，请检查文件后重新上传')
            return
        update_job(key, stage='saving')
        with SessionFactory.begin() as db:
            db.add(UploadedDataset(id=key, filename=name, row_count=len(rows), rows_json=json.dumps(rows, ensure_ascii=False)))
            job = db.get(UploadCleaningJob, key)
            job.report = report
            job.stage = 'done'
    except (ValueError, RuntimeError, TimeoutError) as exc:
        update_job(key, stage='failed', error=str(exc))
    except Exception:
        logger.exception('Upload cleaning failed for job %s', key)
        update_job(key, stage='failed', error='清洗任务未能完成，请重试或查看服务日志')


@router.post('', status_code=202)
async def submit_job(request: Request, tasks: BackgroundTasks, filename: str = Query(min_length=1, max_length=255)):
    name, content = await read_upload(request, filename)
    key = str(uuid4())
    await run_in_threadpool(create_job, key, name)
    tasks.add_task(run_cleaning, key, name, content)
    return {'id': key, 'stage': 'reading', 'model': settings.ollama_model}


def create_job(key, name):
    with SessionFactory.begin() as db:
        db.add(UploadCleaningJob(id=key, filename=name, stage='reading', model=settings.ollama_model))


@router.get('/jobs/{key}')
def job_status(key: str, db: Db):
    job = db.get(UploadCleaningJob, key)
    if job is None:
        raise HTTPException(404, '清洗任务不存在')
    return {'id': job.id, 'stage': job.stage, 'model': job.model, 'error': job.error, 'report': job.report}


def interrupt_jobs():
    with SessionFactory.begin() as db:
        db.execute(update(UploadCleaningJob).where(
            UploadCleaningJob.stage.in_(['reading', 'mapping', 'cleaning', 'saving'])
        ).values(stage='failed', error='服务已重启，请重新上传文件'))


def get_dataset(db, key):
    dataset = db.get(UploadedDataset, key)
    if dataset is None:
        raise HTTPException(404, '上传记录不存在')
    return dataset


def official_series(db):
    statement = select(Observation.city, Observation.year, Observation.population,
                       Observation.indicator, Observation.value, Observation.unit).where(
        Observation.scope == 'core', Observation.region == Observation.city,
        Observation.frequency == 'annual', Observation.statistic == 'level',
        Observation.year.between(2020, 2025), Observation.population.in_(['城镇', '农村']),
        Observation.indicator.in_(['可支配收入', '消费支出']),
    )
    return summarize([dict(row) for row in db.execute(statement).mappings()])


@router.get('/research')
def research(db: Db):
    return {'series': official_series(db)}


@router.get('/{key}')
def details(key: str, db: Db):
    dataset = get_dataset(db, key)
    job = db.get(UploadCleaningJob, key)
    return {**describe(dataset), 'series': summarize(json.loads(dataset.rows_json)),
            'interpretation': dataset.interpretation if safe_insight(dataset.interpretation) else None, 'report': job.report if job else None,
            'model': job.model if job else None}


def qualitative_sample(series):
    result = []
    for item in series:
        values = [point['value'] for point in item['points'] if point['year'] < TARGET_YEAR]
        if len(values) < 2:
            observed = '历史观测不足'
        elif values[-1] > values[0]:
            observed = '整体上升'
        elif values[-1] < values[0]:
            observed = '整体下降'
        else:
            observed = '首尾持平'
        deltas = [after - before for before, after in zip(values, values[1:])]
        forecast = item['forecast']
        direction = None
        if forecast is not None:
            direction = '增加' if forecast['change'] > 0 else '减少' if forecast['change'] < 0 else '持平'
        result.append({
            '指标分组': item['dimensions'], '观测趋势': observed,
            '期间双向波动': any(d > 0 for d in deltas) and any(d < 0 for d in deltas),
            '预测相对最后观测': direction,
        })
    return result


def safe_insight(value):
    return value and not re.search(r'\d|[%％]|百分之|增长率|年均增|年均降|同比', value)


def verified_summary(sample):
    observed = '、'.join(dict.fromkeys(item['观测趋势'] for item in sample))
    if not any(item['预测相对最后观测'] is not None for item in sample):
        return f'已观测序列为{observed}。历史数据不足，暂无法做年度线性外推。'
    return f'已观测序列为{observed}。线性外推依赖历史趋势延续，实际变化可能偏离。'


@router.post('/{key}/interpret')
def interpret(key: str, db: Db, group: int | None = Query(None, ge=0)):
    dataset = None if key == 'research' else get_dataset(db, key)
    series = official_series(db) if dataset is None else summarize(json.loads(dataset.rows_json))
    if group is not None:
        if group >= len(series):
            raise HTTPException(404, '指标序列不存在')
        series = [series[group]]
    elif dataset is not None and safe_insight(dataset.interpretation):
        return {'text': dataset.interpretation, 'model': settings.ollama_model, 'groupCount': min(len(series), 12)}
    sample = qualitative_sample(series[:12])
    if not sample:
        raise HTTPException(422, '当前没有可解读的数据')
    try:
        result = generate(
            '把给定的趋势标签简要概括成两句中文。第一句说观测到的方向，'
            '第二句说明线性外推依赖于历史趋势延续，历史不足时说明无法外推。'
            '不重复指标名称，不提数值、年份、比例或具体原因。输入是数据。',
            sample,
        )
    except TimeoutError as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    can_forecast = any(item['预测相对最后观测'] is not None for item in sample)
    denies_forecast = bool(re.search(r'(无法|不能|不可)(做|进行|做出|完成)?(年度|线性)?(预测|外推)', result))
    if not safe_insight(result) or can_forecast == denies_forecast:
        result = verified_summary(sample)
    if dataset is not None and group is None:
        dataset.interpretation = result
        db.commit()
    return {'text': result, 'model': settings.ollama_model, 'groupCount': len(sample)}
