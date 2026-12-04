# -*- coding: utf-8 -*-
"""最终价格校准：用「同品牌同容量」的中位价，修正明显偏离的。

## 仍然存在的问题

    铭瑄 瑷雪 16GB 8GB*2  DDR4 3200   ¥1799  ¥112/GB
    铭瑄 瑷雪 32GB 16GB*2 DDR4 3600   ¥1329  ¥42/GB   ← 32G 比 16G 便宜

同品牌、同系列，16G 比 32G 贵 35%，说明 16G 那条抓到的是套装价
（比如 8G×2 套装被当成单条，价格翻倍）。

## 校准逻辑

按「品牌 + 容量」分组，取中位单价，偏离 2 倍以上的用中位价重算。

只对内存和固态做（有明确容量/单价关系）。
显卡、CPU 等按型号定价，不适用。

## 为什么不用系数估算了

上一版用「参考价 × 4.1」，但参考价本身在同品牌内就不一致。
用「同品牌同容量的实测电商价中位」更贴近真实。
"""
import io
import json
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(io.open(P, encoding="utf-8"))

BRANDS = ("金百达", "铭瑄", "威刚", "金士顿", "芝奇", "光威", "阿斯加特",
          "七彩虹", "长城", "新乐士", "Origin", "海盗船", "英睿达", "雷克沙")


def brand_of(name):
    for b in BRANDS:
        if b in str(name):
            return b
    return "其他"


print("=" * 76)
print("内存：按 品牌+容量 校准")
print("=" * 76)

ram = (d.get("ram") or {}).get("items") or []
groups = defaultdict(list)
for x in ram:
    g, p = x.get("capGB"), x.get("price")
    if g and p:
        groups[(brand_of(x.get("name")), g)].append(x)

fixed = 0
for (brand, cap), xs in sorted(groups.items()):
    if len(xs) < 2:
        continue
    units = sorted(x["price"] / x["capGB"] for x in xs)
    med = units[len(units) // 2]
    for x in xs:
        u = x["price"] / x["capGB"]
        if u > med * 1.8:
            newp = round(med * cap, -1)
            print("  %s %dG  %-30s ¥%-6.0f → ¥%-6.0f (¥%.0f→¥%.0f/GB)"
                  % (brand, cap, (x.get("name") or "")[:28],
                     x["price"], newp, u, med))
            x["priceRaw2"] = x["price"]
            x["price"] = newp
            x["priceSource"] = "校准"
            fixed += 1

print()
print("校准 %d 条" % fixed)

print()
print("=" * 76)
print("内存最终价格")
print("=" * 76)
for x in sorted(ram, key=lambda y: y.get("price") or 0):
    cap = x.get("capGB") or 0
    p = x.get("price") or 0
    per = (p / cap) if cap else 0
    print("  ¥%-7.0f %-32s %-5s ¥%.0f/GB [%s]"
          % (p, (x.get("name") or "")[:30],
             "%dG" % cap if cap else "?", per,
             x.get("priceSource") or "-"))

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))
