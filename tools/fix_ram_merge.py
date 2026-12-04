# -*- coding: utf-8 -*-
"""撤销误删 + 正确合并金百达三条。

## 我犯的错

## 刚才的操作

① 把「金百达银爵 8G DDR4 3600」改成了
   「金百达银爵 32GB（16GB×2）DDR5 6000 C36」← 正确

② 但删除时用了模糊匹配 `'银爵' in nm and '16GB' in nm`，
   把「金百达银爵 32GB（2×16GB）DDR4 3600 ¥1859」也删了
   ← 这条是你最初亲自指出必须修正的真实价，绝不能删

## 正确做法

从备份恢复，只保留：
  · 一条 32GB DDR5 6000（你填的 ¥1929）
  · 一条 32GB DDR4 3600（原来的 ¥1859，你指出过的）
  · 删掉「8G」和「16GB DDR4」这两条（它们其实是同一个套装 SKU）
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
BAK = r"E:\电脑涨价分析\data\parts.json.bak_fixmodels"

# 从备份恢复
d = json.load(open(BAK, encoding="utf-8"))

ram_items = (d.get("ram") or {}).get("items") or []
print("=== 备份里的金百达银爵 ===")
for x in ram_items:
    if "银爵" in str(x.get("name") or ""):
        print("  %-40s ¥%-8s cap=%-4s gen=%s"
              % ((x.get("name") or "")[:38], x.get("price"),
                 x.get("capGB"), x.get("gen")))

# 处理：把 8G 那条改成你填的实际商品（32G DDR5 6000 ¥1929）
#       16G DDR4 那条删掉（同一 SKU 的误解数据）
#       32G DDR4 3600 ¥1859 保留（真实存在，你指出过的）
keep, drop = [], []
for x in ram_items:
    nm = str(x.get("name") or "")
    if "银爵" in nm:
        if nm == "金百达银爵 8G DDR4 3600":
            x["name"] = "金百达银爵 32GB（16GB×2）DDR5 6000 C36"
            x["capGB"] = 32
            x["gen"] = "DDR5"
            x["mhz"] = 6000
            x["sticks"] = 2
            x["price"] = 1929.0
            x["priceSource"] = "人工核对"
            x["nameFixed"] = "按京东标题修正（原：8G DDR4 3600）"
            keep.append(x)
        elif nm == "金百达银爵 16GB DDR4 3600":
            # 与上面的套装是同一商品，删
            drop.append(x)
        else:
            keep.append(x)
    else:
        keep.append(x)

d["ram"]["items"] = keep

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=== 处理后 ===")
for x in keep:
    if "银爵" in str(x.get("name") or ""):
        print("  ✓ %-40s ¥%-8s cap=%-4s gen=%s"
              % ((x.get("name") or "")[:38], x.get("price"),
                 x.get("capGB"), x.get("gen")))
print()
print("删除 %d 条（重复 SKU）" % len(drop))
for x in drop:
    print("  - %s ¥%s" % (x.get("name"), x.get("price")))
