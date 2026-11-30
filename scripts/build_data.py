#!/usr/bin/env python3
"""Rebuild audited CSVs and the static dashboard payload. Python 3.10+, stdlib only."""
from pathlib import Path
import csv
import hashlib
import json
import math
import statistics

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "processed"
PUBLIC = ROOT / "public" / "data"
CITIES = ["重庆", "北京", "上海", "天津"]
METRICS = ["urbanIncome", "ruralIncome", "urbanConsumption", "ruralConsumption"]
LABELS = ["城镇居民人均可支配收入_元", "农村居民人均可支配收入_元", "城镇居民人均消费支出_元", "农村居民人均消费支出_元"]
INCOME = ["工资性收入", "经营净收入", "财产净收入", "转移净收入"]
CONSUMPTION = ["食品烟酒", "衣着", "居住", "生活用品及服务", "交通通信", "教育文化娱乐", "医疗保健", "其他用品及服务"]


def read_csv(path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gb18030")
    return list(csv.DictReader(text.splitlines()))


def write_csv(name, rows):
    assert rows, name
    for folder in (OUT, PUBLIC):
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / name).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def corr(xs, ys):
    if len(xs) < 3 or statistics.pstdev(xs) == 0 or statistics.pstdev(ys) == 0:
        return None
    return statistics.correlation(xs, ys)


def main():
    ref = json.loads((DATA / "sources/reference_values.json").read_text())
    source_rows = read_csv(DATA / "16_数据来源对照表.csv")
    sources = {int(s["序号"]): s for s in source_rows}
    mapping = {"2013-2017": [1, 4, 7, 10], "2018-2024": [3, 6, 9, 12]}
    original = {(r["城市"], int(r["年份"])): r for r in read_csv(DATA / "01_原始_四市城乡收支_2013-2025.csv")}
    assert len(original) == 52, "Unexpected input keys"
    core, national, audit, structures = [], [], [], []
    for period, start in [("2013-2017", 2013), ("2018-2024", 2018)]:
        for city, columns in ref[period].items():
            for i in range(len(columns[0])):
                row = {"city": city, "year": start + i}
                for j, metric in enumerate(METRICS):
                    row[metric] = columns[j][i]
                    if city != "全国":
                        before = float(original[(city, start+i)][LABELS[j]])
                        audit.append({"城市": city, "年份": start+i, "指标": LABELS[j], "原文件值": before, "核验值": row[metric], "结果": "一致" if before == row[metric] else "已修正", "来源编号": mapping[period][j], "来源链接": sources[mapping[period][j]]["网址"]})
                row["sourceIds"] = mapping[period]
                (national if city == "全国" else core).append(row)
    for city, values in ref["2025"].items():
        sid = {"北京": 29, "天津": 31, "上海": 32, "重庆": 33}[city]
        path = DATA / "sources" / ("bulletin_31_http.html" if sid == 31 else f"bulletin_{sid}.html")
        raw = path.read_bytes()
        for value in values:
            assert str(value).encode() in raw, f"Official bulletin evidence missing: {city} {value}"
        row = {"city": city, "year": 2025, **dict(zip(METRICS, values)), "sourceIds": [sid]}
        core.append(row)
        for metric, label, value in zip(METRICS, LABELS, values):
            before = float(original[(city, 2025)][label])
            audit.append({"城市": city, "年份": 2025, "指标": label, "原文件值": before, "核验值": value, "结果": "一致" if before == value else "已修正", "来源编号": sid, "来源链接": sources[sid]["网址"]})
    # Retain only the same 2024 urban/rural population definition for structure comparisons.
    old_inc = {(r["城市"], r["城乡"]): r for r in read_csv(DATA / "12_结构_收入来源.csv") if r["年份"] == "2024"}
    old_con = {(r["城市"], r["城乡"]): r for r in read_csv(DATA / "11_结构_消费支出构成.csv") if r["年份"] == "2024"}
    for city, groups in ref["structure2024"].items():
        for group, categories in groups.items():
            for kind, values in categories.items():
                sid = (19 if group == "城镇" else 20) if kind == "income" else (17 if group == "城镇" else 18)
                old = (old_inc if kind == "income" else old_con)[(city, group)]
                for label, value in zip(INCOME if kind == "income" else CONSUMPTION, values):
                    structures.append({"city": city, "year": 2024, "group": group, "kind": kind, "category": label, "value": value, "sourceId": sid})
                    before = float(old[label + "_元"])
                    audit.append({"城市": city, "年份": 2024, "指标": f"{group}{label}", "原文件值": before, "核验值": value, "结果": "一致" if before == value else "已修正", "来源编号": sid, "来源链接": sources[sid]["网址"]})
    core.sort(key=lambda r: (CITIES.index(r["city"]), r["year"]))
    for row in core + national:
        row.update(incomeRatio=row["urbanIncome"]/row["ruralIncome"], consumptionRatio=row["urbanConsumption"]/row["ruralConsumption"], incomeGap=row["urbanIncome"]-row["ruralIncome"], consumptionGap=row["urbanConsumption"]-row["ruralConsumption"], urbanRate=row["urbanConsumption"]/row["urbanIncome"]*100, ruralRate=row["ruralConsumption"]/row["ruralIncome"]*100)
    # Fixed calibration across all 52 city-year observations; filtering never changes weights.
    score_keys = METRICS + ["incomeRatio", "consumptionRatio"]
    norm, diversity = {}, {}
    for key in score_keys:
        lo, hi = min(r[key] for r in core), max(r[key] for r in core)
        zs = [(r[key]-lo)/(hi-lo) for r in core]
        if key.endswith("Ratio"):
            zs = [1-z for z in zs]
        norm[key] = zs
        ps = [z/sum(zs) for z in zs]
        diversity[key] = 1 + sum(p*math.log(p) for p in ps if p > 0)/math.log(len(core))
    weights = {k: v/sum(diversity.values()) for k, v in diversity.items()}
    for i, row in enumerate(core):
        row["score"] = sum(norm[k][i]*weights[k] for k in score_keys)*100
        row["normalized"] = {k: norm[k][i]*100 for k in score_keys}
    derived = [{"城市": r["city"], "年份": r["year"], "城乡收入比": round(r["incomeRatio"],6), "城乡消费比": round(r["consumptionRatio"],6), "收入绝对差_元": round(r["incomeGap"],2), "消费绝对差_元": round(r["consumptionGap"],2), "城镇消费率_%": round(r["urbanRate"],4), "农村消费率_%": round(r["ruralRate"],4), "熵权综合得分": round(r["score"],6)} for r in core]
    def raw_rows(rows):
        return [{"城市":r["city"],"年份":r["year"],**{label:r[key] for label,key in zip(LABELS,METRICS)}} for r in rows]
    write_csv("verified_core.csv", raw_rows(core))
    write_csv("national_benchmark.csv", raw_rows(national))
    write_csv("derived_indicators.csv", derived)
    write_csv("verified_structure_2024.csv", [{"城市": r["city"], "年份":r["year"], "城乡":r["group"], "类型": "收入来源" if r["kind"]=="income" else "消费构成", "分项":r["category"], "金额_元":r["value"], "来源编号":r["sourceId"]} for r in structures])
    # Independent recheck: Shanghai 2021 is 27205 in BOTH the image and local release.
    # A previous manual transcription of this image as 27025 was our error, not a source revision.
    secondary_specs = [
        {"id":101,"city":"天津","year":2023,"metric":"urbanIncome","label":"城镇居民人均可支配收入_元","value":55355,"primaryId":3,"title":"2023年我市经济运行整体向好（天津政务网转载天津日报）","url":"https://www.tj.gov.cn/sy/tjxw/202401/t20240120_6515166.html","file":"crosscheck_tianjin_2023.html","published":"2024-01-20"},
        {"id":102,"city":"上海","year":2021,"metric":"ruralConsumption","label":"农村居民人均消费支出_元","value":27205,"primaryId":12,"title":"2021年本市居民收入和消费支出情况（上海市统计局）","url":"https://tjj.sh.gov.cn/tjfx/20220117/84dffd93cbe3486d8dda224d824828f5.html","file":"crosscheck_shanghai_2021.html","published":"2022-01-24"},
    ]
    secondary_checks=[]
    for s in secondary_specs:
        raw=(DATA / "sources" / s["file"]).read_bytes()
        assert str(s["value"]).encode() in raw
        value=next(r[s["metric"]] for r in core if r["city"]==s["city"] and r["year"]==s["year"])
        secondary_checks.append({"城市":s["city"],"年份":s["year"],"指标":s["label"],"主选年鉴值":value,"独立发布值":s["value"],"状态":"一致" if value==s["value"] else "官方发布存在差异，原因待复核","主选来源":sources[s["primaryId"]]["网址"],"独立发布来源":s["url"],"独立发布日期":s["published"],"取值策略":"沿用主选中国统计年鉴2025，并保留差异，不宣称原值错误" if value!=s["value"] else "两份官方材料一致"})
    conflicts=[s for s in secondary_checks if s["主选年鉴值"]!=s["独立发布值"]]
    conflict_keys={(s["城市"],s["年份"],s["指标"]) for s in conflicts}
    for a in audit:
        delta = abs(a["原文件值"] - a["核验值"])
        a["差异类别"] = "一致" if delta == 0 else ("年鉴保留精度统一" if 2018 <= a["年份"] <= 2021 and delta <= .51 else ("官方来源存在差异" if (a["城市"],a["年份"],a["指标"]) in conflict_keys else "非精度差异，原因待复核"))
    corrections = [a for a in audit if a["结果"] == "已修正"]
    substantive = [a for a in corrections if a["差异类别"] not in ["一致","年鉴保留精度统一"]]
    precision = [a for a in corrections if a["差异类别"] == "年鉴保留精度统一"]
    write_csv("verification_log.csv", audit)
    write_csv("secondary_source_checks.csv",secondary_checks)
    write_csv("transcription_review.csv",[
        {"城市":"上海","年份":2021,"指标":"农村居民人均消费支出_元","上一轮助手导出值":27025,"本轮恢复值":27205,"说明":"助手读图错误；用户原表该值正确","官方原图":"https://www.stats.gov.cn/sj/ndsj/2025/html/C06-32.jpg"},
        {"城市":"天津","年份":2023,"指标":"城镇居民人均可支配收入_元","上一轮助手导出值":55335,"本轮恢复值":55355,"说明":"助手读图错误；用户原表该值正确","官方原图":"https://www.stats.gov.cn/sj/ndsj/2025/html/C06-24.jpg"},
        {"城市":"重庆","年份":2014,"指标":"农村居民人均消费支出_元","上一轮助手导出值":7982.8,"本轮恢复值":7982.6,"说明":"助手读图错误；用户原表该值正确","官方原图":"https://www.stats.gov.cn/sj/ndsj/2018/html/CH0631.jpg"}
    ])
    write_csv("entropy_weights.csv", [{"指标":k,"权重":v,"方向":"逆向" if k.endswith("Ratio") else "正向","定标样本":"四市2013—2025年，52条"} for k,v in weights.items()])
    correlation_rows = []
    for city in CITIES:
        rs = [r for r in core if r["city"] == city]
        for group, ik, ck in [("城镇","urbanIncome","urbanConsumption"),("农村","ruralIncome","ruralConsumption")]:
            xs,ys = [r[ik] for r in rs],[r[ck] for r in rs]
            correlation_rows.append({"城市":city,"城乡":group,"起始年份":2013,"结束年份":2025,"观测数":len(rs),"Pearson_r":corr(xs,ys),"一阶差分_r":corr([b-a for a,b in zip(xs,xs[1:])],[b-a for a,b in zip(ys,ys[1:])])})
    write_csv("correlation.csv", correlation_rows)
    used = sorted({int(a["来源编号"]) for a in audit})
    manifest = []
    for sid in used:
        src = sources[sid]
        if sid <= 12 or sid in [17,18,19,20]:
            local = src["网址"].split("/ndsj/")[1].replace("/html/","_")
        else:
            local = "bulletin_31_http.html" if sid==31 else f"bulletin_{sid}.html"
        path = DATA / "sources" / local
        manifest.append({"id":sid,"title":src["原始出版物"],"table":src["版本/表号"],"coverage":src["覆盖年份"],"indicator":src["数据项"],"url":src["网址"],"localFile":f"data/sources/{local}","sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"checked":"2026-11-25"})
    for s in secondary_specs:
        path=DATA / "sources" / s["file"]
        manifest.append({"id":s["id"],"title":s["title"],"table":"独立发布正文复核","coverage":str(s["year"]),"indicator":s["label"],"url":s["url"],"localFile":f"data/sources/{s['file']}","sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"checked":"2026-11-25"})
    write_csv("sources.csv", [{"编号":s["id"],"出版物":s["title"],"表号":s["table"],"指标":s["indicator"],"覆盖年份":s["coverage"],"链接":s["url"],"本地原件":s["localFile"],"SHA256":s["sha256"],"核验日期":s["checked"]} for s in manifest])
    payload = {"meta":{"updated":"2026-11-25","cities":CITIES,"startYear":2013,"endYear":2025,"defaultStart":2015,"defaultEnd":2024,"verifiedCells":len(audit),"correctedCells":len(corrections),"precisionCells":len(precision),"substantiveCells":len(substantive),"coreCells":208,"nationalCells":48,"weights":weights,"calibration":"2013—2025 年四市全部 52 条观测固定定标"},"records":core,"national":national,"structure":structures,"sources":manifest,"audit":audit,"corrections":corrections}
    payload["secondaryChecks"]=secondary_checks
    payload["sourceConflicts"]=conflicts
    payload["meta"]["sourceConflictCells"]=len(conflicts)
    (PUBLIC / "dashboard.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n")
    report = f"""# 数据核验与使用说明

核验日期：2026-11-25。原始 19 个 CSV 保留；网站仅使用 `data/processed` 的核验输出与 `public/data/dashboard.json`。

## 覆盖与结论

- 四市 2013—2025 年：52 条城市—年度记录、208 个核心收支数值。原始主表没有重复键或空值。
- 逐格对照中国统计年鉴 2018、2025 官方图片，以及四市 2025 年官方公告正文。
- 2024 年四市城乡收入来源、消费构成：96 个分项数值逐格核对。
- 合计对照 {len(audit)} 个数值，现有 {len(substantive)} 处与主选年鉴不一致的非精度差异；独立来源复核暂未发现官方冲突，不能据此保证所有单元均已完成多源核验。另有 {len(precision)} 处年鉴保留精度统一。数值与主选表不同不能直接证明原始录入错误。
- 本轮二次复核纠正了上一轮助手自身的转录错误：上海 2021 年农村消费支出在已下载年鉴图片与上海市统计局正文中均为 27205 元。之前将图片误读为 27025 元，现已恢复 27205 元并重新计算所有派生值、相关系数、标准化、权重与得分。原始用户主表该值无误。
- 天津 2023 年城镇收入的年鉴原图同样为 55355 元，与天津政务网发布一致；上一轮助手误读为 55335 元。重庆 2014 年农村消费支出原图为 7982.6 元，上一轮助手误读为 7982.8 元。三处助手错误均已恢复原始用户主表中的正确值，不再称为官方来源差异。
- 十二张官方表图片共 336 个目标数值（包含全国参照），本轮采用独立 OCR 再对照；低置信识别项另行放大核看。详见 scripts/check_source_ocr.py 与 data/sources/ocr_review.json。另有四市2025年16个核心数值对照已存官方HTML。
- 新补全国 2013—2024 年 48 个收支数值作参照，不参与四市加权、排名或样本量计算。全国 2025 未补，前端按实际覆盖显示。
- 2015—2024 年 40 条观测足以支持描述性比较；单城 10 年样本不宜支撑复杂因果研究。默认仍使用选题图的十年窗口，提供扩展年份。

## 来源与复现

`sources.csv` 记录精确来源、原件位置及 SHA256。官方图片由 curl 下载，并人工读取四市及全国行写入 reference_values.json；这一步仍可能存在人工录入误差，不宣称“100%真实”。2025 年正文数值同时由构建脚本检查存在于已保存 HTML。天津调查总队原链接仅 HTTP 可获取，原件保存在 bulletin_31_http.html。

运行 `python3 scripts/build_data.py` 可完全离线重建核验日志、清洗 CSV、派生指标、权重、相关系数和网站 JSON。脚本不需要第三方 Python 包。运行 `python3 scripts/check_data.py` 检查面板完整性、来源文件哈希、结构分项与总额、派生指标及熵权边界。

## 方法与边界

- 金额为各年名义人均值，单位元。未做城市间生活成本调整，也不将全国 CPI 冒充各市城乡 CPI。
- 城乡比=城镇/农村；绝对差=城镇−农村；消费率=消费/收入。消费率的补数不能直接当作居民储蓄率。
- 全国基准仅是对照，不是“四市平均”。概览指标卡显示所选城市的简单均值，并明确标注；不等同于人口加权合计。
- Pearson r 只描述相关；界面同时提供一阶差分相关以辅助检查共同趋势。小样本和疫情冲击会影响结果，不推断因果关系。
- 熵权评分使用城镇收入、农村收入、城镇消费、农村消费（正向）及城乡收入比、城乡消费比（逆向），在四市 2013—2025 年 52 条观测上进行 min-max 标准化与熵权计算。0 ln 0 视为 0。固定权重不随页面筛选变化。该评分是本项目探索性模型，不是官方排名，且水平指标与比值有关联，不能将熵权视作消除重复信息的保证。
- 原始熵权表与本项目指标体系不同，不沿用原始得分；本项目提供新公式与权重，保证可复现。
- 原有 CPI、人口、教育、医疗、耐用品、耦合协调度、两部门基尼及其他未逐格核验的文件暂不进入网站分析。城乡组均值不能恢复组内不平等，不能把两部门指标当作全体居民基尼系数。
- 结构分析固定 2024 年，仅使用城乡口径；原表夹带的 2025 年“全体居民”记录保留在原始文件，不混入可比面板。分项与总额因官方四舍五入允许几元差异，原值保持不调平。

## 按主选源取值的差异记录

"""
    for a in corrections:
        report += f"- {a['城市']} {a['年份']} {a['指标']}：{a['原文件值']} → {a['核验值']}（{a['差异类别']}；来源 {a['来源编号']}）。\n"
    (OUT / "DATA_REPORT.md").write_text(report)
    print(json.dumps({"records":len(core),"verified_cells":len(audit),"substantive_corrections":substantive,"precision_changes":len(precision),"national_values_added":48},ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
