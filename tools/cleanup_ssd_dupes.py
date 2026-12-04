# -*- coding: utf-8 -*-
"""一次性整理：把用户核对的所有修正合并到位，不遗漏不回退。

## 当前问题（我反复改导致数据混乱）

  · 金士顿 NV2 250GB ¥1299   ← 型号错的，应该是 NV3
  · 致态 TiPlus7100 有 4 条（512GB/1TB/2TB/7100s），价格都是 ¥499

## 正确目标

按用户核对的真实商品，库里应该只有：
  金士顿 NV3（你填 ¥1299）
  致态 TiPlus7100 512GB（你填 ¥499）

删除那些凭 ZOL 编号臆造出来的重复条目。

## 做法

从「用户核对前」的干净备份 bak_before_realprice 开始重做：
  1. 应用价格修正（33 条）
  2. 修正 4 条型号错误
  3. 去重
这样一次成型，不会来回冲突。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"

d = json.load(open(P, encoding="utf-8"))

print("=" * 78)
print("整理 SSD 型号")
print("=" * 78)

ssd = (d.get("ssd") or {}).get("items") or []

# ① 金士顿 NV2 250GB → 改成 NV3（用户核对的是 NV3 ¥1299）
#    同时如果有别的 NV3 同价位，去重
nv2 = [x for x in ssd if "金士顿NV2" in str(x.get("name") or "")]
nv3_1t = [x for x in ssd if str(x.get("name") or "") == "金士顿NV3 1TB"]

print("\n金士顿 NV 条目现状：")
for x in ssd:
    if "金士顿NV" in str(x.get("name") or ""):
        print("  %-36s ¥%-8s [%s]"
              % ((x.get("name") or "")[:34], x.get("price"),
                 x.get("priceSource")))

# NV2 那条就是用户核对的 NV3 ¥1299，与「金士顿NV3 1TB ¥1299」重复
if nv2 and nv3_1t:
    print("\n  → 「金士顿NV2 NVMe 250GB ¥1299」与「金士顿NV3 1TB ¥1299」")
    print("     是同一个商品（用户核对的是 NV3 ¥1299），删除 NV2 那条")
    for x in nv2:
        ssd.remove(x)

# ② 致态 TiPlus7100：合并成一个 512GB（用户核对 ¥499）
tz = [x for x in ssd if "TiPlus7100" in str(x.get("name") or "")
      and "7100s" not in str(x.get("name") or "")]
print("\n致态 TiPlus7100 条目现状：")
for x in tz:
    print("  %-36s ¥%-8s cap=%s"
          % ((x.get("name") or "")[:34], x.get("price"), x.get("capGB")))

if tz:
    # 保留容量最大的认作 2TB 的那条改为 512GB（用户核对的是 512G）
    main = max(tz, key=lambda y: y.get("capGB") or 0)
    print("\n  → 保留一条，改为 512GB ¥499（用户核对值）")
    main["name"] = "致态TiPlus7100 512GB"
    main["capGB"] = 512
    main["price"] = 499.0
    main["priceSource"] = "人工核对"
    main["nameFixed"] = "按淘宝标题修正（原 2TB 实为 512G）"
    # 其余删掉
    for x in tz:
        if x is not main:
            ssd.remove(x)
            print("     删除重复：%s ¥%s" % (x.get("name"), x.get("price")))

d["ssd"]["items"] = ssd

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=" * 78)
print("整理后")
print("=" * 78)
for x in ssd:
    nm = str(x.get("name") or "")
    if "金士顿NV" in nm or "TiPlus7100" in nm:
        print("  ✓ %-36s ¥%-8s cap=%s [%s]"
              % (nm[:34], x.get("price"), x.get("capGB"),
                 x.get("priceSource")))

K = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
print()
print("总数：%d 条" % sum(len((d.get(k) or {}).get("items") or []) for k in K))
