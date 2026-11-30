#!/usr/bin/env python3
"""Cross-file and domain checks for the thesis dataset; no external packages."""
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = json.loads((ROOT / "public/data/dashboard.json").read_text())
rows = p["records"]
assert len(rows) == 52
expected = {(c, y) for c in ["重庆", "北京", "上海", "天津"] for y in range(2013, 2026)}
assert {(r["city"], r["year"]) for r in rows} == expected
assert len(p["national"]) == 12
assert len(p["structure"]) == 96
assert len(p["audit"]) == 304
assert p["meta"]["precisionCells"] == 48
assert p["meta"]["substantiveCells"] == 2
assert p["meta"]["sourceConflictCells"] == 0
# Saved official originals must not drift from the published source manifest.
for s in p["sources"]:
    content = (ROOT / s["localFile"]).read_bytes()
    assert hashlib.sha256(content).hexdigest() == s["sha256"]
    assert len(content) > 5000
    assert s["url"].startswith(("https://", "http://"))
    assert "stats.gov.cn" in s["url"] or any(domain in s["url"] for domain in ["beijing.gov.cn", "tjj.sh.gov.cn", "tjj.cq.gov.cn", "www.tj.gov.cn"])
    if s["localFile"].endswith(".jpg"):
        assert content[:2] == b"\xff\xd8", s["localFile"]
source_ids = {s["id"] for s in p["sources"]}
for row in rows:
    assert all(v > 0 for k,v in row.items() if k in ["urbanIncome","ruralIncome","urbanConsumption","ruralConsumption"])
    assert row["urbanIncome"] > row["ruralIncome"]
    assert row["urbanConsumption"] > row["ruralConsumption"]
    assert set(row["sourceIds"]).issubset(source_ids)
    assert 0 <= row["score"] <= 100
    assert all(0 <= n <= 100 for n in row["normalized"].values())
    assert math.isclose(row["incomeGap"] + row["ruralIncome"], row["urbanIncome"],abs_tol=1e-7)
    assert math.isclose(row["consumptionGap"] + row["ruralConsumption"], row["urbanConsumption"],abs_tol=1e-7)
    if row["year"] == 2024:
        for group in ["城镇","农村"]:
            for kind in ["income","consumption"]:
                ss=[s for s in p["structure"] if s["city"]==row["city"] and s["group"]==group and s["kind"]==kind]
                assert len(ss) == (4 if kind=="income" else 8)
                k=("urban" if group=="城镇" else "rural")+("Income" if kind=="income" else "Consumption")
                assert abs(sum(s["value"] for s in ss) - row[k]) <= 2, (row["city"],group,kind)
weights=p["meta"]["weights"]
assert len(weights)==6 and math.isclose(sum(weights.values()),1,abs_tol=1e-10)
assert all(0 < w < 1 for w in weights.values())
# Regression anchors include the corrected assistant misreadings and independent-source checks.
def lookup(city,year):
    return next(r for r in rows if r["city"]==city and r["year"]==year)
assert lookup("上海",2021)["ruralConsumption"] == 27205
assert lookup("天津",2023)["urbanIncome"] == 55355
assert lookup("重庆",2014)["ruralIncome"] == 9489.8
assert lookup("重庆",2014)["ruralConsumption"] == 7982.6
assert next(s["value"] for s in p["structure"] if s["city"]=="天津" and s["group"]=="农村" and s["category"]=="教育文化娱乐") == 1781
assert not p["sourceConflicts"]
assert all(s["状态"] == "一致" for s in p["secondaryChecks"])
assert next(s for s in p["secondaryChecks"] if s["城市"]=="上海")["状态"] == "一致"
# Every exported CSV in the public site must equal its local authoritative output.
for file in (ROOT / "data/processed").glob("*.csv"):
    assert file.read_bytes() == (ROOT / "public/data" / file.name).read_bytes()
    assert file.read_bytes().startswith(b"\xef\xbb\xbf")
with (ROOT / "data/processed/verified_core.csv").open(encoding="utf-8-sig") as f:
    exported=list(csv.DictReader(f))
assert len(exported)==52
for csv_row in exported:
    r=lookup(csv_row["城市"],int(csv_row["年份"]))
    for c,k in [("城镇居民人均可支配收入_元","urbanIncome"),("农村居民人均可支配收入_元","ruralIncome"),("城镇居民人均消费支出_元","urbanConsumption"),("农村居民人均消费支出_元","ruralConsumption")]:
        assert float(csv_row[c]) == r[k]
print("PASS: panel coverage, official evidence hashes, 2024 component totals, correction anchors, score bounds and CSV/JSON agreement.")
