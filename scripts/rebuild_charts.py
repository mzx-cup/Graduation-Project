# -*- coding: utf-8 -*-
"""把旧版独有内容补进新数据包，并重画图表到 2025 年"""
import csv
import os

D = r"D:\VScode\毕设\data"
OUT = os.path.join(D, "csv")
CHARTS = os.path.join(D, "charts")
os.makedirs(CHARTS, exist_ok=True)

# ============================================================
# 19_结构_城乡分项倍数_2024.csv
# 旧包里的 结构_2024城乡差距倍数.csv 是新包里没有的独有内容
# 重新计算：从 11 / 12 两张结构表直接派生，保证与主表自洽
# ============================================================
INC_ITEMS = ["工资性收入", "经营净收入", "财产净收入", "转移净收入"]
CON_ITEMS = ["食品烟酒", "衣着", "居住", "生活用品及服务",
             "交通通信", "教育文化娱乐", "医疗保健", "其他用品及服务"]

inc = {}
with open(os.path.join(OUT, "12_结构_收入来源.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        inc[(r["城市"], r["城乡"])] = r
con = {}
with open(os.path.join(OUT, "11_结构_消费支出构成.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        con[(r["城市"], r["城乡"])] = r

cities = ["北京", "天津", "上海", "重庆"]
rows = []
for c in cities:
    u, r_ = inc[(c, "城镇")], inc[(c, "农村")]
    for it in INC_ITEMS:
        uv = float(u[it + "_元"])
        rv = float(r_[it + "_元"])
        rows.append([c, 2024, "收入来源", it, uv, rv,
                     round(uv / rv, 3) if rv else "", round(uv - rv, 1),
                     "农村高于城镇" if uv < rv else "城镇高于农村"])
    u, r_ = con[(c, "城镇")], con[(c, "农村")]
    for it in CON_ITEMS:
        uv = float(u[it + "_元"])
        rv = float(r_[it + "_元"])
        rows.append([c, 2024, "消费支出", it, uv, rv,
                     round(uv / rv, 3) if rv else "", round(uv - rv, 1),
                     "农村高于城镇" if uv < rv else "城镇高于农村"])

with open(os.path.join(OUT, "19_结构_城乡分项倍数_2024.csv"), "w",
          newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["城市", "年份", "类别", "分项", "城镇值_元", "农村值_元",
                "城乡倍数", "绝对差_元", "方向"])
    w.writerows(rows)
print("[OK] 19_结构_城乡分项倍数_2024.csv  %d 行" % len(rows))

# ============================================================
# 重画图表（数据到 2025）
# ============================================================
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

raw = {}
with open(os.path.join(OUT, "01_原始_四市城乡收支_2013-2025.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        raw[(r["城市"], int(r["年份"]))] = r
der = {}
with open(os.path.join(OUT, "02_派生_差距指标_2013-2025.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        der[(r["城市"], int(r["年份"]))] = r
conv = {}
with open(os.path.join(OUT, "03_派生_收敛性检验_2013-2025.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        conv[int(r["年份"])] = r
twin = {}
with open(os.path.join(OUT, "06_孪生_全体居民口径交叉验证_2018-2025.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        twin[(r["城市"], int(r["年份"]))] = r

YEARS = list(range(2013, 2026))
COL = {"北京": "#c0392b", "天津": "#2980b9", "上海": "#27ae60", "重庆": "#e67e22"}
MK = {"北京": "o", "天津": "s", "上海": "^", "重庆": "D"}


def trend(d, title, fname):
    fig, ax = plt.subplots(2, 2, figsize=(14, 9))
    spec = [
        (ax[0][0], "城乡收入比", "城乡收入比", "{:.2f}"),
        (ax[0][1], "城乡消费比", "城乡消费比", "{:.2f}"),
        (ax[1][0], "收入绝对差_元", "城乡收入绝对差（元）", "{:,.0f}"),
        (ax[1][1], "消费绝对差_元", "城乡消费绝对差（元）", "{:,.0f}"),
    ]
    for a_, key, ttl, fmt in spec:
        ends = []
        for c in cities:
            ys = [float(d[(c, y)][key]) for y in YEARS]
            a_.plot(YEARS, ys, marker=MK[c], color=COL[c], lw=2, ms=4, label=c)
            ends.append((ys[-1], c))
        # 末端标签防重叠：按 y 排序后依次错开
        ends.sort()
        span = max(e[0] for e in ends) - min(e[0] for e in ends) or 1
        gap = span * (0.16 if "比" in key else 0.075)
        last = None
        for yv, c in ends:
            yy = yv if last is None else max(yv, last + gap)
            last = yy
            a_.annotate(fmt.format(yv), (YEARS[-1], yy),
                        textcoords="offset points", xytext=(8, -3),
                        fontsize=8, color=COL[c], va="center")
        a_.set_title(ttl, fontsize=12, fontweight="bold")
        a_.grid(alpha=.3, ls="--")
        a_.set_xticks(YEARS[::2])
        a_.tick_params(labelsize=8)
        # 图例位置：避开数据与末端标签
        if "绝对差" in key:
            a_.legend(fontsize=8, ncol=2, loc="upper left")
        else:
            a_.legend(fontsize=8, ncol=2, loc="upper right")
        # 上下留白 + 右侧留白，避免标签被裁
        y0, y1 = a_.get_ylim()
        a_.set_ylim(y0 - (y1 - y0) * 0.08, y1 + (y1 - y0) * 0.14)
        x0, x1 = a_.get_xlim()
        a_.set_xlim(x0, x1 + (x1 - x0) * 0.10)
    fig.suptitle(title, fontsize=15, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS, fname), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("[OK] charts/" + fname)


trend(der, "四大直辖市城乡收入与消费差距走势（2013–2025）", "图1_城乡差距四联图.png")

# 图2：收敛性
fig, ax = plt.subplots(1, 3, figsize=(17, 5.2))
ks = [("收入比_四市均值", "城乡收入比 四市均值"),
      ("消费比_四市均值", "城乡消费比 四市均值"),
      ("泰尔指数_均值", "泰尔指数 四市均值")]
for a_, (k, ttl) in zip(ax, ks):
    ys = [float(conv[y][k]) for y in YEARS]
    a_.plot(YEARS, ys, marker="o", color="#2c3e50", lw=2.5, ms=5)
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) * 0.45
    a_.fill_between(YEARS, [lo - pad] * len(ys), ys, alpha=.12, color="#2c3e50")
    a_.set_ylim(lo - pad, hi + pad * 0.6)
    a_.annotate("{:.2f}".format(ys[0]), (YEARS[0], ys[0]),
                textcoords="offset points", xytext=(4, 9), fontsize=10,
                fontweight="bold")
    a_.annotate("{:.2f}".format(ys[-1]), (YEARS[-1], ys[-1]),
                textcoords="offset points", xytext=(-14, 9), fontsize=10,
                fontweight="bold")
    drop = (ys[-1] / ys[0] - 1) * 100
    a_.text(.03, .06, "累计降幅 {:.1f}%".format(-drop), transform=a_.transAxes,
            fontsize=10, color="#c0392b", fontweight="bold")
    a_.set_title(ttl, fontsize=12, fontweight="bold", pad=10)
    a_.grid(alpha=.3, ls="--")
    a_.set_xticks(YEARS[::3])
    a_.tick_params(labelsize=8)
fig.suptitle("四市差距的横截面收敛：均值持续下滑（2013–2025）",
             fontsize=15, fontweight="bold", y=1.02)
fig.tight_layout()
fig.savefig(os.path.join(CHARTS, "图2_收敛性三联图.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print("[OK] charts/图2_收敛性三联图.png")

# 图3：σ 收敛（σ 与极差走势几乎同形，双轴多余，改为单轴双指标）
fig, ax = plt.subplots(1, 2, figsize=(14, 5.2))
for a_, (base, ttl) in zip(ax, [("收入比", "城乡收入比 四市离散度"),
                                ("消费比", "城乡消费比 四市离散度")]):
    sig = [float(conv[y][base + "_标准差σ"]) for y in YEARS]
    rng = [float(conv[y][base + "_极差"]) for y in YEARS]
    a_.plot(YEARS, sig, marker="o", color="#8e44ad", lw=2.5, ms=5,
            label="标准差 σ（左轴）")
    a_.set_ylabel("标准差 σ", color="#8e44ad")
    a_.tick_params(axis="y", labelcolor="#8e44ad")
    a2 = a_.twinx()
    a2.plot(YEARS, rng, marker="s", color="#d35400", lw=2, ls="--", ms=4,
            label="极差（右轴）")
    a2.set_ylabel("极差", color="#d35400")
    a2.tick_params(axis="y", labelcolor="#d35400")
    # 标注极值点
    i_min = sig.index(min(sig))
    a_.annotate("σ 最低 {:.3f}\n{} 年".format(sig[i_min], YEARS[i_min]),
                (YEARS[i_min], sig[i_min]), textcoords="offset points",
                xytext=(12, 22), fontsize=9, color="#8e44ad", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="#8e44ad", lw=1))
    if i_min < len(YEARS) - 1 and sig[-1] > sig[i_min] * 1.3:
        a_.annotate("2023 起反弹\n2025 回升至 {:.3f}".format(sig[-1]),
                    (YEARS[-1], sig[-1]), textcoords="offset points",
                    xytext=(-96, 6), fontsize=9, color="#c0392b",
                    fontweight="bold")
    a_.set_title(ttl, fontsize=12, fontweight="bold", pad=10)
    a_.grid(alpha=.3, ls="--")
    a_.set_xticks(YEARS[::3])
    a_.tick_params(labelsize=8)
    h1, l1 = a_.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    a_.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper right")
fig.suptitle("σ-收敛检验：四市之间的离散度总体收窄，但消费差距 2023 年后出现反弹",
             fontsize=14, fontweight="bold", y=1.02)
fig.tight_layout()
fig.savefig(os.path.join(CHARTS, "图3_σ收敛双联图.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print("[OK] charts/图3_σ收敛双联图.png")

# 图4：孪生交叉验证
fig, ax = plt.subplots(1, 2, figsize=(14, 5))
TYS = list(range(2018, 2026))
for a_, (k, ttl) in zip(ax, [("收入口径偏差_%", "收入口径偏差（%）"),
                             ("消费口径偏差_%", "消费口径偏差（%）")]):
    for c in cities:
        ys = [float(twin[(c, y)][k]) for y in TYS]
        a_.plot(TYS, ys, marker=MK[c], color=COL[c], lw=2, ms=5, label=c)
    a_.axhline(0, color="gray", lw=1, ls=":")
    a_.set_title(ttl, fontsize=12, fontweight="bold")
    a_.grid(alpha=.3, ls="--")
    a_.tick_params(labelsize=8)
    a_.legend(fontsize=8, ncol=2)
fig.suptitle("孪生验证：城镇化率加权推算 vs 公报全体值（2018–2025）",
             fontsize=15, fontweight="bold")
fig.tight_layout()
fig.savefig(os.path.join(CHARTS, "图4_孪生口径偏差.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print("[OK] charts/图4_孪生口径偏差.png")

# 图5：2025 年四市对比柱状
fig, ax = plt.subplots(1, 3, figsize=(17, 5.4))
x = range(len(cities))
w = 0.36
vals1 = [float(der[(c, 2025)]["城乡收入比"]) for c in cities]
vals2 = [float(der[(c, 2025)]["城乡消费比"]) for c in cities]
b1 = ax[0].bar([i - w / 2 for i in x], vals1, w, label="收入比", color="#34495e")
b2 = ax[0].bar([i + w / 2 for i in x], vals2, w, label="消费比", color="#95a5a6")
ax[0].bar_label(b1, fmt="%.2f", fontsize=8, padding=2)
ax[0].bar_label(b2, fmt="%.2f", fontsize=8, padding=2)
ax[0].set_xticks(list(x))
ax[0].set_xticklabels(cities)
ax[0].axhline(1, color="red", ls="--", lw=1)
ax[0].set_ylim(0, max(vals1) * 1.18)
ax[0].set_title("2025 年城乡比值（越接近 1 越均衡）", fontsize=12,
                fontweight="bold", pad=10)
ax[0].legend(fontsize=9, loc="upper right")
ax[0].grid(axis="y", alpha=.3, ls="--")

g13 = [float(der[(c, 2013)]["城乡收入比"]) for c in cities]
g25 = [float(der[(c, 2025)]["城乡收入比"]) for c in cities]
rate = [(g25[i] / g13[i] - 1) * 100 for i in range(4)]
bars = ax[1].bar(cities, rate, color=["#c0392b", "#2980b9", "#27ae60", "#e67e22"])
ax[1].bar_label(bars, fmt="%.1f%%", fontsize=10, padding=3)
ax[1].axhline(0, color="black", lw=1)
ax[1].set_ylim(min(rate) * 1.18, 0.6)
ax[1].set_title("城乡收入比 2013→2025 降幅", fontsize=12,
                fontweight="bold", pad=10)
ax[1].grid(axis="y", alpha=.3, ls="--")

s1 = [float(der[(c, 2025)]["农村消费率_%"]) for c in cities]
s2 = [float(der[(c, 2025)]["城镇消费率_%"]) for c in cities]
b3 = ax[2].bar([i - w / 2 for i in x], s1, w, label="农村", color="#e67e22")
b4 = ax[2].bar([i + w / 2 for i in x], s2, w, label="城镇", color="#2c3e50")
ax[2].bar_label(b3, fmt="%.1f", fontsize=8, padding=2)
ax[2].bar_label(b4, fmt="%.1f", fontsize=8, padding=2)
ax[2].set_xticks(list(x))
ax[2].set_xticklabels(cities)
ax[2].set_ylim(0, max(s1) * 1.16)
ax[2].set_title("2025 年消费率（消费÷收入，%）", fontsize=12,
                fontweight="bold", pad=10)
ax[2].legend(fontsize=9, loc="upper left")
ax[2].grid(axis="y", alpha=0.3, ls="--")
fig.suptitle("2025 年四市横向对比", fontsize=15, fontweight="bold", y=1.03)
fig.tight_layout()
fig.savefig(os.path.join(CHARTS, "图5_2025年四市对比.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print("[OK] charts/图5_2025年四市对比.png")

