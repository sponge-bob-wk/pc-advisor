# -*- coding: utf-8 -*-
"""剔除价格严重失真的配件。

## 发现的问题

朗科 G901 / N6S 系列，ZOL 页面报价和京东价完全一致，但价格离谱：

    朗科G901 256GB   ¥1677   （正常 256G 约 ¥100-200）
    朗科G901 512GB   ¥2077
    朗科G901 1TB     ¥2100
    朗科G901 2TB     ¥5667
    朗科N6S 1TB      ¥2765
    朗科N6S 2TB      ¥3050
    朗科N6S 4TB      ¥5380

对照同容量正常价：
    256G  中位 ¥399     朗科 ¥1677（4.2 倍）
    1T    中位 ¥1169    朗科 ¥2100-2765（1.8-2.4 倍）
    2T    中位 ¥2397    朗科 ¥3050-5667（1.3-2.4 倍）

原因：这些是京东第三方店铺的高价挂单，不是主流零售价。
ZOL 抓的是「这个页面出现的价格」，不代表市场价。

## 判据

同容量档内，单价超过中位数 2.2 倍的 → 剔除。

⚠️ 反向（太便宜）不剔除 —— 可能是促销，也可能是我抓错了，
   但便宜不会误导用户"多花钱"。

## 结果

预计剔除 10-20 条高价异常品，库会更可信。
"""
import io
import json
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(io.open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

# 有容量概念、可以按单价校验的品类
CAP_KINDS = ("ram", "ssd")
MAX_RATIO = 2.2

total_dropped = 0
for k in CAP_KINDS:
    items = (d.get(k) or {}).get("items") or []
    by = defaultdict(list)
    for x in items:
        g, p = x.get("capGB"), x.get("price")
        if g and p:
            by[g].append(x)

    drop_ids = set()
    for g, xs in by.items():
        if len(xs) < 3:
            continue
        units = sorted((x["price"] / x["capGB"]) for x in xs)
        med = units[len(units) // 2]
        for x in xs:
            u = x["price"] / x["capGB"]
            if u > med * MAX_RATIO:
                drop_ids.add(id(x))

    keep, dropped = [], []
    for x in items:
        if id(x) in drop_ids:
            dropped.append(x)
        else:
            keep.append(x)

    d[k]["items"] = keep
    total_dropped += len(dropped)
    if dropped:
        print("\n--- %s 剔除 %d 条高价异常 ---" % (CN[k], len(dropped)))
        for x in sorted(dropped, key=lambda y: -(y.get("price") or 0)):
            u = x["price"] / x["capGB"]
            print("  ¥%-8.0f %-30s %.1fG  ¥%.2f/GB"
                  % (x.get("price"), (x.get("name") or "")[:28],
                     x.get("capGB") or 0, u))
    else:
        print("\n--- %s 无可疑高价 ---" % CN[k])

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print()
print("=" * 70)
tot = sum(len((d.get(k) or {}).get("items") or []) for k in KINDS)
print("剔除 %d 条，剩余 %d 条" % (total_dropped, tot))
