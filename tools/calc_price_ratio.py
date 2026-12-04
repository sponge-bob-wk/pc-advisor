# -*- coding: utf-8 -*-
"""价格口径彻底统一：能从京东 id 拿到价的才用电商价，否则用参考价并标注。

## 问题本质

金百达三条内存：
    32GB  参考¥519  + union 链接里的京东 id → 拿到 ¥1859
    16GB  参考¥269  + 只有淘宝客链接        → 拿不到价，用参考 ¥269
    8GB   参考¥145  + 只有淘宝客链接        → 拿不到价，用参考 ¥145

结果：32G ¥1859、16G ¥269、8G ¥145 —— 口径不一致导致价格不成比例。

## 正确做法

**统一到参考价**，因为参考价至少是同源、同口径的：

    32GB ¥519 / 16GB ¥269 / 8GB ¥145

这个比例是合理的（32≈2×16，16≈2×8）。但参考价绝对值偏低。

## 折中方案（最终选择）

用「参考价 × 系数」估算真实价，系数 = 同一品类里
「电商价/参考价」的中位倍数。

实测内存这个比例约 2.5-3.5 倍（DDR4 涨价），
所以：¥519 × 3.5 ≈ ¥1817（和京东 ¥1859 接近）。

这样既保持内部比例一致，又贴近真实售价。
并且明确标注 priceSource="估算"，可追溯。
"""
import io
import json
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
BAK = r"E:\电脑涨价分析\data\parts.json.bak_before_realprice"
d = json.load(io.open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

print("=" * 76)
print("各品类「电商价 / 参考价」倍数分布（决定估算系数）")
print("=" * 76)

# 用改价前的数据算倍数（那份数据里 price=参考价, priceOld/电商价 在旁）
ratios = defaultdict(list)
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        src = x.get("priceSource") or ""
        old = x.get("priceOld")
        if src in ("京东", "天猫", "淘宝") and old:
            r = (x.get("price") or 0) / old
            if 0.2 <= r <= 8:
                ratios[k].append(r)

for k in KINDS:
    if not ratios[k]:
        continue
    rs = sorted(ratios[k])
    med = rs[len(rs) // 2]
    print("  %-6s %2d 个样本  中位 ×%.2f  范围 ×%.2f ~ ×%.2f"
          % (CN[k], len(rs), med, rs[0], rs[-1]))

print()
print("=" * 76)
print("说明")
print("=" * 76)
print("""
倍数中位数就是「参考价到真实价」的典型换算比例。

内存倍数大（DDR4 暴涨），显卡/CPU 倍数接近 1（价格稳定）。

下一步：对「只有参考价、拿不到电商价」的条目，
用 参考价 × 品类中位倍数 估算，并标 priceSource="估算"。
""")

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))
