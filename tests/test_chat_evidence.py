from backend.chat_evidence import evidence, evidence_tables


def observation(city, year, value, population='农村', indicator='可支配收入'):
    return {'city': city, 'region': city, 'year': year, 'population': population,
            'indicator': indicator, 'unit': '元/人', 'value': value}


def test_same_scope_ranking_and_missing_year():
    rows = [observation('上海', 2020, 100), observation('上海', 2022, 125),
            observation('北京', 2022, 90), observation('北京', 2022, 500, '城镇')]
    result = evidence(rows, 2020, 2022, '分析累计变化、同比、排名和缺测')
    shanghai = next(item for item in result['趋势']['序列'] if item[0] == '上海')
    assert shanghai[8:12] == [25, 25.0, [], [2021]]
    ranks = result['同口径横向比较']['分组']
    assert len(ranks) == 1
    assert ranks[0][8] == [('上海', 125), ('北京', 90)]
    assert result['有值记录按年'] == {2020: 1, 2021: 0, 2022: 3}
    assert evidence_tables(result)[1]['rows'] == [['上海', 125, '元/人'], ['北京', 90, '元/人']]


def test_urban_rural_and_income_spending_require_matched_observations():
    rows = [observation('上海', year, 100 + index * 10)
            for index, year in enumerate(range(2020, 2023))]
    rows.extend(observation('上海', year, 60 + index * 6, indicator='消费支出')
                for index, year in enumerate(range(2020, 2023)))
    rows.append(observation('上海', 2022, 200, '城镇'))
    rows.append(observation('北京', 2022, 40, indicator='消费支出'))
    result = evidence(rows, 2020, 2022, '分析城乡差距和收支相关性')
    assert result['城乡差距']['同年同地配对'][0][4:7] == [200, 120, 80]
    assert result['皮尔逊相关']['同地区同城乡同年份同单位配对数'] == 3
    assert result['皮尔逊相关']['r'] == 1.0

