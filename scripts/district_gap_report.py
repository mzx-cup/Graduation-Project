"""Export the auditable gap list for district-level annual income/consumption.

Reads the production SQLite database in read-only mode. The expected universe is
the official district boundaries shipped with the front-end (public/geo), not
the set of names that happen to exist in the database. This avoids hiding gaps
behind missing rows or historical aliases.

Usage (from the repository root):
    .venv/Scripts/python.exe scripts/district_gap_report.py
    .venv/Scripts/python.exe scripts/district_gap_report.py --outdir docs
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / ".runtime" / "research.sqlite3"
GEO_DIR = ROOT / "public" / "geo"
CITIES = [("北京", "110000"), ("天津", "120000"), ("上海", "310000"), ("重庆", "500000")]
YEARS = list(range(2013, 2026))
INDICATORS = ["可支配收入", "消费支出"]
POPULATIONS = ["全体", "城镇", "农村"]
CORE_POPULATIONS = {"城镇", "农村"}

# Keep in sync with REGION_ALIASES in src/domain/districtMap.ts.
REGION_ALIASES = {
    "重庆": {
        "彭水县": "彭水苗族土家族自治县",
        "酉阳县": "酉阳土家族苗族自治县",
        "石柱县": "石柱土家族自治县",
        "秀山县": "秀山土家族苗族自治县",
        "梁平县": "梁平区",
    }
}


def coverage(filled: int, expected: int) -> str:
    return f"{filled / expected * 100:.2f}%" if expected else "—"


def load_boundaries() -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for city, code in CITIES:
        geo = json.loads((GEO_DIR / f"{code}.json").read_text(encoding="utf-8"))
        names = [str(feature["properties"]["name"]).strip() for feature in geo["features"]]
        if len(names) != len(set(names)):
            raise SystemExit(f"duplicate district names in {code}.json")
        result[city] = names
    return result


def load_rows(db: Path) -> tuple[list[sqlite3.Row], str, str]:
    if not db.is_file():
        raise SystemExit(f"production database not found: {db}")
    uri = "file:" + quote(db.as_posix()) + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    snap = con.execute(
        "select version, updated_at from dataset_snapshot where name='research'"
    ).fetchone()
    if snap is None:
        raise SystemExit("published research snapshot is missing")
    rows = con.execute(
        """select city, region, year, indicator, population, unit, statistic, value,
                  source_url, verification
           from fact_observation
           where scope='core' and frequency='annual' and statistic='level'"""
    ).fetchall()
    con.close()
    return rows, str(snap["version"]), str(snap["updated_at"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB, help="SQLite database (opened read-only)")
    parser.add_argument("--outdir", type=Path, default=ROOT / "docs")
    parser.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    args = parser.parse_args()

    boundaries = load_boundaries()
    rows, version, snap_updated = load_rows(args.db.resolve())
    official = {(city, name) for city, names in boundaries.items() for name in names}

    actual: dict[tuple[str, str, int, str, str], list[sqlite3.Row]] = defaultdict(list)
    aliases_used: Counter[tuple[str, str, str]] = Counter()
    excluded: Counter[tuple[str, str]] = Counter()
    non_level_other: Counter[str] = Counter()
    for row in rows:
        city = row["city"]
        if city not in boundaries:
            non_level_other[f"{city}/{row['region']}"] += 1
            continue
        raw = str(row["region"]).strip()
        year = int(row["year"])
        if raw == city:
            continue
        if (city, raw) in official:
            normalized = raw
        else:
            normalized = REGION_ALIASES.get(city, {}).get(raw)
            if normalized is None or (city, normalized) not in official:
                excluded[(city, raw)] += 1
                continue
            aliases_used[(city, raw, normalized)] += 1
        population = str(row["population"])
        indicator = str(row["indicator"])
        if year not in YEARS or population not in POPULATIONS or indicator not in INDICATORS:
            continue
        value = row["value"]
        if value is None or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            continue
        actual[(city, normalized, year, indicator, population)].append(row)

    filled_by_city: Counter[str] = Counter()
    expected_by_city: Counter[str] = Counter()
    filled_by_priority: Counter[str] = Counter()
    expected_by_priority: Counter[str] = Counter()
    filled_by_year: defaultdict[int, Counter[str]] = defaultdict(Counter)
    missing_rows: list[dict[str, object]] = []
    direct_alias_overlap = 0
    alias_conflicts: list[str] = []

    for city, names in boundaries.items():
        alias_reverse = {full: short for short, full in REGION_ALIASES.get(city, {}).items()}
        for district in names:
            for year in YEARS:
                for indicator in INDICATORS:
                    for population in POPULATIONS:
                        key = (city, district, year, indicator, population)
                        priority = "核心四项" if population in CORE_POPULATIONS else "全体居民（地图默认展示）"
                        expected_by_city[city] += 1
                        expected_by_priority[priority] += 1
                        records = actual.get(key, [])
                        if records:
                            filled_by_city[city] += 1
                            filled_by_priority[priority] += 1
                            filled_by_year[year][priority] += 1
                            raw_names = {str(r["region"]).strip() for r in records}
                            if district in raw_names and alias_reverse.get(district) in raw_names:
                                direct_alias_overlap += 1
                                values = sorted({float(r["value"]) for r in records})
                                if len(values) > 1:
                                    alias_conflicts.append(
                                        f"{city}/{district}/{year}/{indicator}/{population}: {values}"
                                    )
                            continue
                        missing_rows.append(
                            {
                                "日期": args.date,
                                "数据版本": version,
                                "优先级": priority,
                                "城市": city,
                                "区县": district,
                                "年份": year,
                                "指标": indicator,
                                "城乡口径": population,
                                "期望单位": "元/人",
                                "状态": "缺测",
                                "数据库原始名称": alias_reverse.get(district, district),
                            }
                        )

    outdir = args.outdir.resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    gap_csv = outdir / f"district_annual_gaps_{args.date}.csv"
    with gap_csv.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(missing_rows[0].keys()) if missing_rows else ["日期"])
        writer.writeheader()
        writer.writerows(missing_rows)

    total_expected = sum(expected_by_city.values())
    total_filled = sum(filled_by_city.values())
    total_missing = total_expected - total_filled
    core_expected = expected_by_priority["核心四项"]
    core_filled = filled_by_priority["核心四项"]
    all_expected = expected_by_priority["全体居民（地图默认展示）"]
    all_filled = filled_by_priority["全体居民（地图默认展示）"]

    lines: list[str] = []
    lines.append("# 区县年度收支缺口报告")
    lines.append("")
    lines.append(f"- 生成日期：{args.date}")
    lines.append(f"- 数据版本：`{version}`（快照更新于 `{snap_updated}`）")
    lines.append("- 数据来源：`fact_observation` 中 `scope=core`、`frequency=annual`、`statistic=level`、指标为可支配收入或消费支出、城乡口径为全体/城镇/农村的记录")
    lines.append("- 期望范围：`public/geo` 中四市官方边界共 86 个区县 × 2013—2025 年 × 2 项指标 × 3 个城乡口径 = 6,708 格")
    lines.append(f"- 已覆盖：**{total_filled:,} / {total_expected:,} 格（{coverage(total_filled, total_expected)}）**；缺测 **{total_missing:,} 格**")
    lines.append("- 区县旧称按前端同一规则归并（重庆 5 个旧称）；口径不同的非标准单元保留在事实库中但不计入地图覆盖")
    lines.append("")
    lines.append("## 一、按口径汇总")
    lines.append("")
    lines.append("| 口径 | 期望格数 | 已覆盖 | 缺测 | 覆盖率 |")
    lines.append("|---|---:|---:|---:|---:|")
    lines.append(f"| 核心四项（城镇/农村收入、消费） | {core_expected:,} | {core_filled:,} | {core_expected-core_filled:,} | {coverage(core_filled, core_expected)} |")
    lines.append(f"| 全体居民（地图默认层） | {all_expected:,} | {all_filled:,} | {all_expected-all_filled:,} | {coverage(all_filled, all_expected)} |")
    lines.append(f"| 合计 | {total_expected:,} | {total_filled:,} | {total_missing:,} | {coverage(total_filled, total_expected)} |")
    lines.append("")
    lines.append("## 二、按城市汇总")
    lines.append("")
    lines.append("| 城市 | 官方区县数 | 期望格数 | 已覆盖 | 缺测 | 覆盖率 |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for city, _ in CITIES:
        exp = expected_by_city[city]
        got = filled_by_city[city]
        lines.append(f"| {city} | {len(boundaries[city])} | {exp:,} | {got:,} | {exp-got:,} | {coverage(got, exp)} |")
    lines.append("")
    lines.append("## 三、按年份汇总（全体/城镇/农村合并）")
    lines.append("")
    lines.append("| 年份 | 期望格数 | 已覆盖 | 缺测 | 覆盖率 | 其中核心四项缺测 |")
    lines.append("|---:|---:|---:|---:|---:|---:|")
    for year in YEARS:
        year_expected = 86 * 6
        year_filled = sum(filled_by_year[year].values())
        core_year_filled = filled_by_year[year]["核心四项"]
        lines.append(
            f"| {year} | {year_expected} | {year_filled} | {year_expected-year_filled} | "
            f"{coverage(year_filled, year_expected)} | {86*4-core_year_filled} |"
        )
    lines.append("")
    lines.append("## 四、别名归并与口径排除")
    lines.append("")
    lines.append("已按前端规则归并的原始记录：")
    lines.append("")
    if aliases_used:
        lines.append("| 城市 | 数据库旧称 | 归并到官方区县名 | 记录数 |")
        lines.append("|---|---|---|---:|")
        for (city, short, full), count in sorted(aliases_used.items()):
            lines.append(f"| {city} | {short} | {full} | {count} |")
    else:
        lines.append("（无）")
    lines.append("")
    lines.append("未计入地图覆盖的非标准行政单元/口径记录：")
    lines.append("")
    if excluded:
        lines.append("| 城市 | 原始名称 | 年度水平记录数 |")
        lines.append("|---|---|---:|")
        for (city, raw), count in sorted(excluded.items()):
            lines.append(f"| {city} | {raw} | {count} |")
    else:
        lines.append("（无）")
    lines.append("")
    lines.append(f"- 同一格同时出现官方名和旧称的格数：{direct_alias_overlap}")
    lines.append(f"- 这些重叠格中金额不一致的格数：{len(alias_conflicts)}")
    for conflict in alias_conflicts[:20]:
        lines.append(f"  - {conflict}")
    lines.append("")
    lines.append("## 五、使用说明")
    lines.append("")
    lines.append(f"- 逐格缺口清单：`{gap_csv.name}`（UTF-8 BOM，可直接用 Excel 打开并按优先级/城市/年份筛选）")
    lines.append("- 缺测不等于数值为 0，也不自动用插值、均值或相邻年份补齐")
    lines.append("- 补数顺序建议：先核心四项的 2025、2013 和已复核待发布的记录，再补全体居民默认图层")
    lines.append("- 每条新记录仍需先在测试站核验真实性、来源与去重，再迁移正式站并更新快照")
    lines.append("")

    report = outdir / f"V3_S2_DISTRICT_GAPS_{args.date}.md"
    report.write_text("\n".join(lines), encoding="utf-8")

    print(f"snapshot={version} facts={len(rows)}")
    print(f"expected={total_expected} filled={total_filled} missing={total_missing}")
    print(f"core: {core_filled}/{core_expected}; all-resident: {all_filled}/{all_expected}")
    for city, _ in CITIES:
        print(f"  {city}: {filled_by_city[city]}/{expected_by_city[city]}")
    print(f"wrote {gap_csv} rows={len(missing_rows)}")
    print(f"wrote {report}")
    if alias_conflicts:
        print(f"WARNING alias conflicts={len(alias_conflicts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
