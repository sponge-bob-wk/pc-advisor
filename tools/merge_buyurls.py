# -*- coding: utf-8 -*-
"""把 bak11 里的 buyUrl 合并回当前数据（按名称+价格匹配）。"""
import io
import json

P = r"E:\电脑涨价分析\data\parts.json"
BAK = r"E:\电脑涨价分析\data\parts.json.bak11"

d = json.load(io.open(P, encoding="utf-8"))
b = json.load(io.open(BAK, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

merged = 0
for k in KINDS:
    old = {(x.get("name"), x.get("price")): x
           for x in ((b.get(k) or {}).get("items") or [])}
    for x in (d.get(k) or {}).get("items") or []:
        if x.get("buyUrl"):
            continue
        o = old.get((x.get("name"), x.get("price")))
        if not o or not o.get("buyUrl"):
            continue
        x["buyUrl"] = o["buyUrl"]
        x["buyUrlKind"] = o.get("buyUrlKind") or "zol"
        if o.get("jdStatus"):
            x["jdStatus"] = o["jdStatus"]
        if o.get("jdTitle"):
            x["jdTitle"] = o["jdTitle"]
        merged += 1

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print("合并回 buyUrl %d 条" % merged)
from collections import Counter
c = Counter()
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        c[x.get("buyUrlKind") or "无"] += 1
print("分布:", dict(c))
