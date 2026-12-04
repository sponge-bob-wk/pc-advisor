# -*- coding: utf-8 -*-
"""按用户核对的实际商品标题，修正库里的型号和规格。

## 用户确认

「按我填的标题改（库里的型号写错了）」

## 要改的 4 条

#009 库里「金百达银爵 8G DDR4 3600」
     实际「金百达 32GB(16GX2) 套装 DDR5 6000 银爵 C36」 ¥1929
     → 容量 8G→32G，代数 DDR4→DDR5，频率 3600→6000

#010 库里「金百达银爵 16GB DDR4 3600」
     实际同上（同一个 SKU 页面），都是 32GB 套装
     → 这条与 #009 重复，应合并

#012 库里「金士顿NV2 250GB」
     实际「金士顿 NV3 M.2 NVMe PCIe4.0」 ¥1299
     → 型号 NV2→NV3

#020 库里「致态TiPlus7100 2TB」
     实际「致态TiPlus7100 512G」（价格没粘全，保留原价待确认）
     → 容量 2TB→512G
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

# 建立序号索引
items = []
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        if (x.get("priceSource") or "") == "人工核对" or \
           (x.get("priceNote") or "") != "" or True:
            pass
    for x in (d.get(k) or {}).get("items") or []:
        items.append((k, x))

# 重新按原顺序编（和用户面板一致：只看待核对过的）
items = []
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        # 已被人工核对改过的，或仍有 priceSuspect 的
        if (x.get("priceSource") or "") == "人工核对" or x.get("priceSuspect") \
           or (x.get("priceNote") or ""):
            items.append((k, x))

print("找到可对应条目 %d 条" % len(items))

# ── #009 金百达 8G → 32GB DDR5 套装 ──
n = 0
for x in (d.get("ram") or {}).get("items") or []:
    nm = str(x.get("name") or "")
    if "银爵" in nm and "8G" in nm and "DDR4" in nm:
        print("\n修正 #009：%s" % nm)
        x["name"] = "金百达银爵 32GB（16GB×2）DDR5 6000 C36"
        x["capGB"] = 32
        x["gen"] = "DDR5"
        x["mhz"] = 6000
        x["sticks"] = 2
        x["nameFixed"] = "按京东标题修正（原：8G DDR4 3600）"
        n += 1
        print("  → %s（32G DDR5 6000）" % x["name"])

# ── #010 金百达 16G 与 #009 是同一商品 → 删掉重复 ──
to_drop = []
for x in (d.get("ram") or {}).get("items") or []:
    nm = str(x.get("name") or "")
    if "银爵" in nm and "16GB" in nm and "DDR4" in nm:
        print("\n删除重复 #010：%s（与 #009 是同一商品）" % nm)
        to_drop.append(x)
        n += 1

for x in to_drop:
    d["ram"]["items"].remove(x)

# ── #012 金士顿 NV2 → NV3 ──
for x in (d.get("ssd") or {}).get("items") or []:
    nm = str(x.get("name") or "")
    if "金士顿NV2" in nm:
        print("\n修正 #012：%s" % nm)
        x["name"] = "金士顿NV3 M.2 NVMe PCIe4.0"
        x["form"] = "M.2 PCIe4.0"
        x["nameFixed"] = "按京东标题修正（原：NV2 250GB）"
        n += 1
        print("  → %s" % x["name"])

# ── #020 致态 TiPlus7100 2TB → 512G ──
for x in (d.get("ssd") or {}).get("items") or []:
    nm = str(x.get("name") or "")
    if "TiPlus7100" in nm and "2TB" in nm:
        print("\n修正 #020：%s" % nm)
        x["name"] = "致态TiPlus7100 512GB"
        x["capGB"] = 512
        x["nameFixed"] = "按淘宝标题修正（原：2TB）"
        n += 1
        print("  → %s（512G，价格 ¥%.0f 待确认）" % (x["name"], x.get("price") or 0))

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print()
print("=" * 70)
print("共修正 %d 处" % n)
