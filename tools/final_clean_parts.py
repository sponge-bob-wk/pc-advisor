# -*- coding: utf-8 -*-
"""最后清理：服务器卡 + 异常低价。

## 问题 1：服务器卡又被抓回来

增量刷新把 NVIDIA RTX PRO 6000 Blackwell（¥88299）、
Tesla A100 80G（¥86999）重新抓进来了 —— 因为它们在 ZOL 页面上
确实有京东链接（虽然是第三方店铺）。

之前删过一次，但刷新会补回来。所以判据必须写进**刷新管线**，
不能只在数据侧清理。

## 问题 2：电源 ¥8

「航嘉WD650Evo炫金战神金牌」标价 ¥8 —— 明显抓错了
（可能是定金/配件价，不是整机价）。

## 处理

① 数据侧：剔除服务器卡 + 剔除异常低价
② 刷新管线：把这两条判据加进 refresh_parts_incremental.py，
   以后刷新时自动过滤
"""
import io
import json
import re

P = r"E:\电脑涨价分析\data\parts.json"

SERVER_GPU = ("tesla", "pro 6000", "rtx 6000", "rtx a6000", "rtx a5000",
              "rtx a4000", "quadro", "服务器", "数据中心", "h100", "a100",
              "l40", "v100", "epyc", "xeon", "至强")

d = json.load(io.open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

drop_gpu = []
drop_price = []

for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    keep = []
    for x in items:
        nm = str(x.get("name") or "")
        low = nm.lower()
        price = x.get("price") or 0

        # 服务器级硬件
        if any(s in low for s in SERVER_GPU):
            drop_gpu.append((k, nm, price))
            continue

        # 异常低价：整机配件不可能 < 20 元（除了单个风扇）
        floor = 40 if k == "cooler" else 30
        if 0 < price < floor:
            drop_price.append((k, nm, price))
            continue

        keep.append(x)
    d[k]["items"] = keep

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print("=== 剔除服务器级 %d 条 ===" % len(drop_gpu))
for k, nm, p in drop_gpu:
    print("  [%s] ¥%-9s %s" % (k, p, nm[:46]))

print()
print("=== 剔除异常低价 %d 条 ===" % len(drop_price))
for k, nm, p in drop_price:
    print("  [%s] ¥%-8s %s" % (k, p, nm[:46]))

print()
tot = sum(len((d.get(k) or {}).get("items") or []) for k in KINDS)
print("剩余 %d 条" % tot)
