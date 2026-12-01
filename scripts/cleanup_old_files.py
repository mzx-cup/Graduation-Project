# -*- coding: utf-8 -*-
"""甄别并清理 data 根目录下 2013-2024 旧文件

三类处理：
  A 完全被新数据包覆盖 -> 移到 _archive_旧版2013-2024/
  B 有独有内容 -> 先迁移到 csv/ 再归档
  C 原始年鉴图片/HTML -> 保留（不可再生，是数据溯源凭证）
"""
import hashlib
import os
import shutil

D = r"D:\VScode\毕设\data"
ARC = os.path.join(D, "_archive_旧版2013-2024")
os.makedirs(ARC, exist_ok=True)

# A 类：已被新数据包完全覆盖的派生表
A = [
    "派生指标_2013-2024.csv",
    "派生_基尼系数与收敛_2013-2024.csv",
    "派生_收敛性检验_2013-2024.csv",
    "派生_效率指标_2013-2024.csv",
    "孪生_实际价口径_2013-2024.csv",
    "熵权法_城乡融合得分_2013-2024.csv",
    "耦合协调度_2013-2024.csv",
    "四大直辖市城乡收入消费_2013-2024.csv",
    "结构_2024消费支出构成.csv",
    "结构_2024收入来源.csv",
    "结构_2024耐用消费品.csv",
    "结构_2024城乡差距倍数.csv",          # 已重算进 19_结构_城乡分项倍数_2024.csv
    "结构_2024教育与医疗.csv",            # 已拆进 13_ 与 14_（农村床位占比缺失已在说明中记录）
]

# B 类：旧的四联图 PNG（已被 charts/ 下新版覆盖，且旧版只到 2024）
B = [
    "城乡收入消费比趋势.png",
    "派生指标全景_四联图.png",
    "收敛性与结构_四联图.png",
    "孪生与复合指标_四联图.png",
    "公共服务_教育医疗_四联图.png",
    "四大直辖市城乡收入消费_数据总表.xlsx",   # 旧 16 表版，新版为 20 表
]

# C 类：保留
C_KEEP = [
    "left2024.txt",      # 2024 年鉴目录页源码，溯源用
    "C06-18.jpg", "C06-20.jpg", "C06-24.jpg",
    "C06-26.jpg", "C06-30.jpg", "C06-32.jpg",
    "yb2018_city_consume.jpg", "yb2018_city_income.jpg",
    "yb2018_rural_consume.jpg", "yb2018_rural_income.jpg",
    "yb2022_city_consume.jpg", "yb2022_city_income.jpg",
    "yb2022_rural_consume.jpg", "yb2022_rural_income.jpg",
]

moved, kept, missing = [], [], []
for name in A + B:
    src = os.path.join(D, name)
    if not os.path.exists(src):
        missing.append(name)
        continue
    dst = os.path.join(ARC, name)
    shutil.move(src, dst)
    moved.append((name, os.path.getsize(dst)))

print("=" * 66)
print("已归档 %d 个旧文件 -> _archive_旧版2013-2024/" % len(moved))
print("=" * 66)
for n, sz in moved:
    print("  %-42s %8.1f KB" % (n, sz / 1024))

if missing:
    print("\n[跳过] 不存在：")
    for n in missing:
        print("  ", n)

print("\n保留的原始溯源文件：")
for n in C_KEEP:
    p = os.path.join(D, n)
    if os.path.exists(p):
        print("  %-42s %8.1f KB" % (n, os.path.getsize(p) / 1024))

print("\n当前 data 根目录剩余：")
for n in sorted(os.listdir(D)):
    p = os.path.join(D, n)
    if os.path.isfile(p):
        print("  [file] %-40s %8.1f KB" % (n, os.path.getsize(p) / 1024))
    else:
        cnt = len([x for x in os.listdir(p) if os.path.isfile(os.path.join(p, x))])
        print("  [dir ] %-40s %8d files" % (n + "/", cnt))
