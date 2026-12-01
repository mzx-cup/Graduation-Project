# -*- coding: utf-8 -*-
"""补画公共服务图 + 重建 Excel 总表（含 2025）"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = r"D:\VScode\毕设\data"
OUT = os.path.join(D, "csv")
CHARTS = os.path.join(D, "charts")
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

cities = ["北京", "天津", "上海", "重庆"]
COL = {"北京": "#c0392b", "天津": "#2980b9", "上海": "#27ae60", "重庆": "#e67e22"}

edu = []
with open(os.path.join(OUT, "13_结构_教育生师比_2024.csv"), encoding="utf-8-sig") as f:
    edu = list(csv.DictReader(f))
med = {}
with open(os.path.join(OUT, "14_结构_医疗资源_2024.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        med[r["城市"]] = r
pop = {}
with open(os.path.join(OUT, "09_基础_人口与城镇化_2013-2025.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        if r["年份"] == "2024":
            pop[r["城市"]] = float(r["乡村人口占比_%"])

# ============ 图6：公共服务城乡配置 ============
fig, ax = plt.subplots(1, 3, figsize=(17, 5.4))
x = range(len(cities))
w = 0.26

# 左：小学生师比 城区/镇区/乡村
prim = {r["城市"]: r for r in edu if r["学段"] == "小学"}
for i, (k, lbl, col) in enumerate([("城区生师比", "城区", "#2c3e50"),
                                  ("镇区生师比", "镇区", "#7f8c8d"),
                                  ("乡村生师比", "乡村", "#e67e22")]):
    vals = [float(prim[c][k]) for c in cities]
    ax[0].bar([j + (i - 1) * w for j in x], vals, w, label=lbl, color=col)
ax[0].set_xticks(list(x))
ax[0].set_xticklabels(cities)
ax[0].set_ylabel("生师比（学生÷教师）")
ax[0].set_title("2024 年小学 生师比（越低越好）", fontsize=12, fontweight="bold", pad=10)
ax[0].legend(fontsize=9)
ax[0].grid(axis="y", alpha=.3, ls="--")

# 中：镇村在校生占比 vs 农村人口占比
z = [float(prim[c]["镇村在校生占比_%"]) for c in cities]
r_ = [pop[c] for c in cities]
b1 = ax[1].bar([j - w / 2 for j in x], z, w, label="镇村小学生占比", color="#8e44ad")
b2 = ax[1].bar([j + w / 2 for j in x], r_, w, label="农村人口占比", color="#95a5a6")
ax[1].set_xticks(list(x))
ax[1].set_xticklabels(cities)
ax[1].set_ylabel("%")
top = max(max(z), max(r_))
ax[1].set_ylim(0, top * 1.34)
ax[1].set_title("2024 年 农村学龄人口 vs 农村总人口", fontsize=12,
                fontweight="bold", pad=10)
ax[1].legend(fontsize=9, loc="upper left")
ax[1].grid(axis="y", alpha=.3, ls="--")
for j, c in enumerate(cities):
    d = z[j] - r_[j]
    hi = max(z[j], r_[j])
    # 柱内标数值（竖排，避开彼此）
    ax[1].text(j - w / 2, z[j] - top * 0.045, "%.1f" % z[j], ha="center",
               va="top", fontsize=7.5, color="white", rotation=90,
               fontweight="bold")
    ax[1].text(j + w / 2, r_[j] - top * 0.045, "%.1f" % r_[j], ha="center",
               va="top", fontsize=7.5, color="white", rotation=90,
               fontweight="bold")
    # 差值标签放在柱顶之上，水平居中
    ax[1].text(j, hi + top * 0.045, "%+.1fpp" % d, ha="center", va="bottom",
               fontsize=9.5,
               color="#c0392b" if d > 0 else "#7f8c8d", fontweight="bold")

# 右：每千人口医疗资源
keys = [("每千人口卫生技术人员_人", "卫技人员", "#2c3e50"),
        ("每千人口执业助理医师_人", "执业医师", "#16a085"),
        ("每千人口注册护士_人", "注册护士", "#8e44ad"),
        ("每千人口医疗卫生机构床位_张", "床位", "#e67e22")]
w2 = 0.2
for i, (k, lbl, col) in enumerate(keys):
    vals = [float(med[c][k]) for c in cities]
    ax[2].bar([j + (i - 1.5) * w2 for j in x], vals, w2, label=lbl, color=col)
ax[2].set_xticks(list(x))
ax[2].set_xticklabels(cities)
ax[2].set_ylabel("每千人口")
ax[2].set_title("2024 年 每千人口医疗资源", fontsize=12, fontweight="bold", pad=10)
ax[2].legend(fontsize=8, ncol=2)
ax[2].grid(axis="y", alpha=.3, ls="--")

fig.suptitle("公共服务城乡配置对比（2024）", fontsize=15, fontweight="bold", y=1.03)
fig.tight_layout()
fig.savefig(os.path.join(CHARTS, "图6_公共服务城乡配置.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print("[OK] charts/图6_公共服务城乡配置.png")

# ============ 重建 Excel 总表 ============
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

FILES = [
    ("01_原始数据", "01_原始_四市城乡收支_2013-2025.csv", "四市城乡收入与消费绝对值（元/人/年）"),
    ("02_派生差距指标", "02_派生_差距指标_2013-2025.csv", "收入比/消费比/绝对差/消费率/泰尔/基尼"),
    ("03_收敛性检验", "03_派生_收敛性检验_2013-2025.csv", "四市横截面 σ / 变异系数 / 极差"),
    ("04_效率与弹性", "04_派生_效率与弹性_2013-2025.csv", "CAGR / MPC / 相关系数 / 弹性"),
    ("05_实际价孪生", "05_孪生_实际价口径_2013-2025.csv", "CPI 定基 2013=100 折算的实际值"),
    ("06_口径交叉验证", "06_孪生_全体居民口径交叉验证_2018-2025.csv", "加权推算 vs 公报全体值"),
    ("07_熵权法得分", "07_派生_熵权法综合得分_2013-2025.csv", "6 指标权重与 0–100 综合分"),
    ("08_耦合协调度", "08_派生_耦合协调度_2013-2025.csv", "收入系统与消费系统协调度 D"),
    ("09_人口与城镇化", "09_基础_人口与城镇化_2013-2025.csv", "常住人口/城镇化率/城乡人口"),
    ("10_消费价格指数", "10_基础_居民消费价格指数_2013-2025.csv", "全国城/乡 CPI 定基 2013=100"),
    ("11_消费支出构成", "11_结构_消费支出构成.csv", "2024 年八大类消费"),
    ("12_收入来源", "12_结构_收入来源.csv", "2024 年四项收入来源"),
    ("13_教育生师比", "13_结构_教育生师比_2024.csv", "小学/初中分城区·镇区·乡村"),
    ("14_医疗资源", "14_结构_医疗资源_2024.csv", "每千人口卫技人员/医师/护士/床位"),
    ("15_耐用消费品", "15_结构_耐用消费品_2024.csv", "每百户拥有量"),
    ("16_数据来源", "16_数据来源对照表.csv", "每个数据项对应的出版物/表号/URL"),
    ("17_质量分级", "17_数据质量分级.csv", "A/B/C 三级定义"),
    ("18_自洽性校验", "18_数据自洽性校验.csv", "用官方公布值反查录入值"),
    ("19_分项倍数", "19_结构_城乡分项倍数_2024.csv", "收入/消费各分项的城乡倍数"),
]

wb = openpyxl.Workbook()
ws0 = wb.active
ws0.title = "00_说明"

HDR_FILL = PatternFill("solid", fgColor="2C3E50")
HDR_FONT = Font(color="FFFFFF", bold=True, size=10)


def style_header(ws):
    for c in ws[1]:
        c.fill = HDR_FILL
        c.font = HDR_FONT
        c.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"


info = [
    ["四大直辖市城乡居民收入与消费数据集", ""],
    ["", ""],
    ["时间范围", "2013–2025（13 年）"],
    ["城市范围", "北京、天津、上海、重庆"],
    ["生成日期", "2026-11-12"],
    ["", ""],
    ["数据来源", ""],
    ["2013–2024", "《中国统计年鉴》2018 / 2022 / 2025 版，表 6-24 / 6-26 / 6-30 / 6-32"],
    ["2025", "四市 2025 年国民经济和社会发展统计公报（2026 年 3 月发布）"],
    ["人口数据", "《中国统计年鉴》表 2-5 / 2-6"],
    ["价格指数", "《中国统计年鉴》表 5-1（全国城/乡 CPI）"],
    ["教育医疗", "《中国统计年鉴》表 21-18 / 21-19 / 22-03"],
    ["", ""],
    ["重要说明", ""],
    ["1", "2013 年是住户调查一体化改革起点，此前数据口径不同，不可直接比较"],
    ["2", "2025 年为初步核算数（公报），非年鉴定稿数，后续可能微调"],
    ["3", "年鉴表格以 JPG 图片发布，无文本层，全部数字为逐行人工录入"],
    ["4", "上海 2022 年消费数据异常（疫情冲击）是真实情况，非录入错误"],
    ["5", "重庆城乡两套口径存在 3.7%–6.4% 系统性偏差，源于就地城镇化"],
    ["", ""],
    ["工作表索引", ""],
]
for name, desc in [(a, b) for a, b, _ in FILES]:
    info.append([name, desc])
info.append(["", ""])
info.append(["复现脚本", r"D:\VScode\毕设\scripts\build_csv_2013_2025.py 等 4 个脚本"])

for r in info:
    ws0.append(r)
ws0["A1"].font = Font(bold=True, size=14)
ws0["A7"].font = Font(bold=True, size=11)
ws0["A14"].font = Font(bold=True, size=11)
ws0["A23"].font = Font(bold=True, size=11)
ws0.column_dimensions["A"].width = 22
ws0.column_dimensions["B"].width = 88

def read_rows(path):
    """按 utf-8-sig → gb18030 回退读取，兼容被 WPS 另存过的 CSV"""
    for enc in ("utf-8-sig", "gb18030"):
        try:
            with open(path, encoding=enc) as f:
                return list(csv.reader(f))
        except UnicodeDecodeError:
            continue
    raise RuntimeError("无法解码: " + path)


for sheet_name, fname, desc in FILES:
    ws = wb.create_sheet(sheet_name)
    rows = read_rows(os.path.join(OUT, fname))
    for r in rows:
        ws.append(r)
    style_header(ws)
    for j in range(1, len(rows[0]) + 1):
        maxlen = max((len(str(r[j - 1])) for r in rows if len(r) >= j), default=8)
        ws.column_dimensions[get_column_letter(j)].width = min(max(maxlen + 2, 9), 46)

xlsx = os.path.join(D, "四大直辖市城乡收入消费_数据总表_2013-2025.xlsx")
wb.save(xlsx)
print("[OK] %s  %d 个工作表  %.1f KB"
      % (os.path.basename(xlsx), len(wb.sheetnames),
         os.path.getsize(xlsx) / 1024))
