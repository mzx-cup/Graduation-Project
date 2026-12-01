"""Validate annual tables and calculate reproducible forecasts."""
import csv
import io
import statistics
import zipfile
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from xml.etree.ElementTree import ParseError

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20_000
TARGET_YEAR = 2026
ALIASES = {
    'year': ('year', '年份', '年度'),
    'value': ('value', '数值', '值'),
    'city': ('city', '城市'),
    'region': ('region', '地区', '区县'),
    'population': ('population', '人群', '城乡'),
    'indicator': ('indicator', '指标'),
    'unit': ('unit', '单位'),
}
DIMENSIONS = ('city', 'region', 'population', 'indicator', 'unit')


@contextmanager
def open_annual_table(name, content):
    extension = Path(name).suffix.lower()
    if extension == '.csv':
        for encoding in ('utf-8-sig', 'gb18030'):
            try:
                decoded = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError('请将 CSV 保存为 UTF-8 或 GB18030')
        try:
            yield csv.reader(io.StringIO(decoded), strict=True)
            return
        except csv.Error as exc:
            raise ValueError('CSV 格式无效') from exc
    if extension != '.xlsx':
        raise ValueError('请上传 CSV 或 XLSX 文件')
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zipped:
            if sum(item.file_size for item in zipped.infolist()) > 30 * MAX_BYTES:
                raise ValueError('XLSX 解压后的内容过大')
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True, keep_links=False)
        try:
            sheet = workbook.worksheets[0]
            if sheet.max_column and sheet.max_column > 128:
                raise ValueError('XLSX 首张工作表最多支持 128 列')
            yield sheet.iter_rows(max_col=128, values_only=True)
        finally:
            workbook.close()
    except (zipfile.BadZipFile, InvalidFileException, KeyError, IndexError, ParseError, OSError) as exc:
        raise ValueError('XLSX 文件无法读取') from exc


def forecast(history):
    training = [point for point in history if point['year'] < TARGET_YEAR]
    if len(training) < 3:
        return None
    years = [point['year'] for point in training]
    values = [point['value'] for point in training]
    slope, intercept = statistics.linear_regression(years, values)
    predicted = slope * TARGET_YEAR + intercept
    previous = training[-1]
    return {
        'year': TARGET_YEAR,
        'value': round(predicted, 4),
        'lastYear': previous['year'],
        'change': round(predicted - previous['value'], 4),
        'trainingCount': len(training),
    }


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row.get(dimension, '') for dimension in DIMENSIONS)].append(
            {'year': row['year'], 'value': row['value']}
        )
    result = []
    for dimensions, points in sorted(groups.items()):
        points.sort(key=lambda point: point['year'])
        result.append({
            'dimensions': dict(zip(DIMENSIONS, dimensions)),
            'points': points,
            'forecast': forecast(points),
        })
    return result
