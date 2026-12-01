"""Deterministic comparisons for the local chat context."""
from collections import defaultdict
from statistics import correlation, mean, median, stdev, StatisticsError

from .upload_analysis import DIMENSIONS


def change(old, new):
    return round(new - old, 4), round((new - old) / old * 100, 2) if old > 0 else None


def evidence(rows, start, end, question):
    if not rows:
        return {}
    groups = defaultdict(dict)
    for row in rows:
        if start <= row['year'] <= end:
            key = tuple(row.get(field, '') for field in DIMENSIONS)
            groups[key][row['year']] = row['value']
    if not groups:
        return {}
    panel = defaultdict(list)
    pairs = defaultdict(dict)
    metrics = defaultdict(dict)
    series = []
    for key, values in sorted(groups.items()):
        city, region, population, indicator, unit = key
        label = region if region and region != city else city or region
        points = sorted(values.items())
        first, last = points[0], points[-1]
        delta, percent = change(first[1], last[1])
        yoy = [[year, *change(values[year - 1], value)] for year, value in points if year - 1 in values]
        years_missing = [year for year in range(start, end + 1) if year not in values]
        series.append([label, population, indicator, unit, *first, *last,
                       delta if len(points) > 1 else None, percent if len(points) > 1 else None,
                       yoy, years_missing, round(mean(values.values()), 4), min(values.values()), max(values.values())])
        for year, value in points:
            group = (year, population, indicator, unit)
            panel[group].append((label, value))
            pairs[(label, year, indicator, unit)][population] = value
            metrics[(label, population, year, unit)][indicator] = value
    result = {'有效序列数': len(groups)}
    if re_any(question, '增长', '趋势', '波动', '变化', '走势', '同比', '分析', '下降', '增幅', '平均', '均值', '缺测', '缺失'):
        result['趋势'] = {
            '列': ['地区', '人群', '指标', '单位', '起年', '起值', '末年', '末值', '增量', '累计变化%', '逐年同比[年,增量,变化%]', '区间缺年', '年度简单均值', '最低值', '最高值'],
            '总组数': len(series),
            '序列': series[:12],
        }
    if re_any(question, '排名', '哪个', '最高', '最低', '对比', '差异', '比较', '均值', '分布', '离散', '横向', '各城市', '四市', '分析'):
        ranked = []
        for (year, population, indicator, unit), values in sorted(panel.items()):
            if year != end or len(values) < 2:
                continue
            nums = [value for _, value in values]
            ranked.append([year, population, indicator, unit, len(values),
                           round(mean(nums), 4), round(median(nums), 4), round(stdev(nums), 4),
                           sorted(values, key=lambda item: (-item[1], item[0]))[:8],
                           min(values, key=lambda item: (item[1], item[0]))])
        if ranked:
            result['同口径横向比较'] = {
                '列': ['年', '人群', '指标', '单位', '有值地区数', '地区简单均值', '中位数', '样本标准差', '已观测前八[地区,值]', '已观测最低[地区,值]'],
                '分组': ranked[:8],
            }
    if start < end and re_any(question, '增长最快', '增长率', '增幅', '涨幅', '变化最大', '增长排名', '分析'):
        growth = defaultdict(list)
        for label, population, indicator, unit, first, before, last, after, delta, percent, *_ in series:
            if (first, last) == (start, end) and percent is not None:
                growth[(population, indicator, unit)].append((label, delta, percent))
        comparable = [
            [population, indicator, unit, len(values), sorted(values, key=lambda item: (-item[2], item[0]))[:8]]
            for (population, indicator, unit), values in sorted(growth.items()) if len(values) > 1
        ]
        if comparable:
            result['同口径累计增幅排名'] = {'区间': [start, end], '地区列': ['地区', '增量', '累计变化%'], '分组': comparable[:6]}
    if re_any(question, '城乡', '差距', '收入比', '消费比'):
        gaps = []
        for (label, year, indicator, unit), values in sorted(pairs.items()):
            if {'农村', '城镇'} <= values.keys():
                urban, rural = values['城镇'], values['农村']
                gaps.append([label, year, indicator, unit, urban, rural, round(urban-rural, 4),
                             round(urban/rural, 4) if rural > 0 else None])
        if gaps:
            result['城乡差距'] = {'列': ['地区', '年', '指标', '单位', '城镇', '农村', '绝对差', '城镇/农村'],
                                '同年同地配对': gaps[-20:]}
    if re_any(question, '消费率', '相关', '关系', '收支'):
        paired = [(key, values['可支配收入'], values['消费支出']) for key, values in sorted(metrics.items())
                  if {'可支配收入', '消费支出'} <= values.keys()]
        if paired:
            result['收支配对'] = {'列': ['地区', '城乡', '年', '单位', '收入', '消费', '消费率%'],
                                '数据': [[*key, income, spending, round(spending/income*100, 2) if income > 0 else None]
                                       for key, income, spending in paired[-16:]]}
        if len(paired) >= 3 and re_any(question, '相关', '关系'):
            try:
                coefficient = correlation([income for _, income, _ in paired], [spending for _, _, spending in paired])
            except StatisticsError:
                coefficient = None
            result['皮尔逊相关'] = {'同地区同城乡同年份同单位配对数': len(paired), 'r': round(coefficient, 4) if coefficient is not None else None,
                                   '口径': '混合配对的探索统计，不能推断因果'}
    if re_any(question, '缺测', '缺失', '覆盖', '完整', '可用', '哪些年'):
        result['有值记录按年'] = {year: sum(year in item for item in groups.values()) for year in range(start, end + 1)}
        result['覆盖口径'] = '仅统计所选范围内可核对的有值记录。序列缺年依照区间计算，不能据此推断所有行政区的覆盖率。'
    return result


def re_any(text, *terms):
    return any(term in text for term in terms)



def evidence_tables(analysis):
    tables = []
    trends = analysis.get('趋势', {}).get('序列', [])
    if trends:
        columns = ['地区', '人群', '指标', '单位', '起年', '起值', '末年', '末值', '增量', '累计变化%']
        tables.append({'title': '年度变化', 'columns': columns, 'rows': [row[:10] for row in trends]})
    ranks = analysis.get('同口径横向比较', {}).get('分组', [])
    for year, population, indicator, unit, _, _, _, _, entries, _ in ranks[:3]:
        tables.append({'title': f'{year} 年 {population} {indicator} · 已观测地区前八',
                       'columns': ['地区', '数值', '单位'], 'rows': [[name, value, unit] for name, value in entries]})
    growth = analysis.get('同口径累计增幅排名', {})
    if growth:
        start, end = growth['区间']
        for population, indicator, unit, _, entries in growth['分组'][:2]:
            tables.append({'title': f'{start}—{end} 年 {population} {indicator} · 增幅排名',
                           'columns': ['地区', '增量', '单位', '累计变化%'],
                           'rows': [[name, delta, unit, percent] for name, delta, percent in entries]})
    gaps = analysis.get('城乡差距', {}).get('同年同地配对', [])
    if gaps:
        tables.append({'title': '城乡差距', 'columns': analysis['城乡差距']['列'], 'rows': gaps})
    correlation_result = analysis.get('皮尔逊相关')
    if correlation_result:
        tables.append({'title': '收支相关（配对观测）', 'columns': ['配对数', '皮尔逊 r'],
                       'rows': [[correlation_result['同地区同城乡同年份同单位配对数'], correlation_result['r']]]})
    availability = analysis.get('有值记录按年')
    if availability:
        tables.append({'title': '有值记录', 'columns': ['年份', '记录数'],
                       'rows': [[year, count] for year, count in availability.items()]})
    return tables
