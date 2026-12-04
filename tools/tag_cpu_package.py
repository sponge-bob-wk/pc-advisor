# -*- coding: utf-8 -*-
"""给 CPU 补「散片 / 盒装」标记。

## 用户要求

「（散片、盒装）这个补一下」

## 区别

    散片 = 只有芯片本体，无包装盒、无原装散热器
           通常无官方质保（卖家店保 1 年）
           比盒装便宜 10-20%

    盒装 = 完整零售包装 + 原装散热器 + 官方三年质保

## 数据来源

标题里明确写了就采信（「散片」「盒装」「拆机」「正式版」）。
没写的标 unknown —— 不猜。

## 补充判据

京东标题里经常出现：
    散片 / 散装 / Tray / OEM / 拆机 / 店保
    盒装 / 盒包 / Box / 原盒 / 三年质保
"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"

SCATTER = ("散片", "散装", "拆机", "店保", "tray", "oem")
BOXED = ("盒装", "盒包", "原盒", "中文原盒", "三年质保", "三年保", "box")

d = json.load(io.open(P, encoding="utf-8"))
cpu = (d.get("cpu") or {}).get("items") or []

stat = {"散片": 0, "盒装": 0, "未知": 0}
for x in cpu:
    # 先看商品名
    nm = str(x.get("name") or "")
    low = nm.lower()
    kind = None
    for w in SCATTER:
        if w in low:
            kind = "散片"
            break
    if not kind:
        for w in BOXED:
            if w in low:
                kind = "盒装"
                break

    # 名字没写就看京东标题（之前抓过的 jdTitle）
    if not kind:
        t = str(x.get("jdTitle") or "").lower()
        if t:
            for w in SCATTER:
                if w in t:
                    kind = "散片"
                    break
            if not kind:
                for w in BOXED:
                    if w in t:
                        kind = "盒装"
                        break

    if kind:
        x["cpuPackage"] = kind
        stat[kind] += 1
    else:
        x["cpuPackage"] = "未标注"
        stat["未知"] += 1

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print("CPU 包装类型统计：")
print("  散片   %d 条" % stat["散片"])
print("  盒装   %d 条" % stat["盒装"])
print("  未标注 %d 条" % stat["未知"])
print()
print("=" * 70)
print("明细")
print("=" * 70)
for x in cpu:
    print("  %-6s %-34s ¥%s"
          % (x.get("cpuPackage"), (x.get("name") or "")[:32],
             x.get("price")))
