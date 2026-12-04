# -*- coding: utf-8 -*-
"""应用用户填的 10 条（待核对12条.html），并修正容量错误。

## 用户填的

#001 C36 DDR5 6000 超级野兽EXPO  C30   ¥4029   16GB 2条
#002 D5-D500G套装灯条               ¥4199   32GB 2条套条 6000MHz C28
#003 【C36/长鑫】6000 16G 白色        ¥2099
#004 DDR5 笔记本内存 D5 5600 经典款   ¥2579   16GB 1条
#005 32G(16Gx2) 6800频 C34/黯雾黑    ¥4708.85 32GB 2条
#006 屠龙灯条RGB【6000 C28】         ¥4139   32GB 2条套条（16G*2）
#007 DDR4瑷雪 3200MHz               ¥1799   32G（16G*2）
#008 SATA3 256G                    ¥699    256gb
#009 SATA固态 1TB                   ¥2100   1TB
#010 GR801幻世神/曲面豪华版黑+灯板     ¥2349

## 容量修正（用户观察：写「2条装」实际是 2 条 16G）

#006 库 64G(2×32G) → 32G(2×16G)
#007 库 16G(8G×2)  → 32G(16G×2)
#001 库 32G(2×16G) → 保持 32G（16G×2 总容量就是 32G）
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))

# (品类, 关键字, 新名, 新价, 新容量GB, 条数, 备注)
UPDATES = [
    ("ram", "金士顿FURY Beast 32GB",
     "金士顿FURY Beast 超级野兽 EXPO DDR5 6000 C30 16GB×2", 4029.0,
     32, 2, "海力士颗粒，C30"),
    ("ram", "威刚XPG 龙耀 D500G",
     "威刚XPG 龙耀 D500G 套装灯条 DDR5 6000 C28 32GB(16GB×2)", 4199.0,
     32, 2, ""),
    ("ram", "威刚XPG 威龙 D300",
     "威刚XPG 威龙 D300 DDR5 6000 C36 16GB 白色（长鑫颗粒）", 2099.0,
     16, 1, ""),
    ("ram", "金士顿16GB DDR5 5600",
     "金士顿 DDR5 5600 16GB 笔记本内存（SoDIMM 单条）", 2579.0,
     16, 1, "笔记本内存，非台式机"),
    ("ram", "芝奇幻锋戟 DDR5 32GB 2×16GB DDR5 6800",
     "芝奇幻锋戟 DDR5 6800 C34 32GB(16GB×2) 黯雾黑", 4708.85,
     32, 2, ""),
    ("ram", "新乐士屠龙勇士",
     "新乐士屠龙勇士 RGB DDR5 6000 C28 32GB(16GB×2)", 4139.0,
     32, 2, "原库记 64G(2×32G)，按实际改 32G"),
    ("ram", "铭瑄 瑷雪",
     "铭瑄瑷雪 DDR4 3200 32GB(16GB×2) 双平台兼容", 1799.0,
     32, 2, "原库记 16G(8G×2)，按实际改 32G"),
    ("ssd", "希捷酷鱼 SATA SSD",
     "希捷酷鱼 SATA3 SSD 256GB", 699.0, 256, None, ""),
    ("ssd", "朗科G901",
     "朗科G901 SATA 固态硬盘 1TB", 2100.0, 1024, None, ""),
    ("case", "GR801",
     "华硕ROG GR801 幻世神 曲面豪华版 黑（含灯板）", 2349.0, None, None, ""),
]

applied = []
notfound = []

for kind, kw, newname, newprice, newcap, sticks, note in UPDATES:
    found = None
    for x in (d.get(kind) or {}).get("items") or []:
        if kw.upper() in str(x.get("name") or "").upper():
            found = x
            break
    if not found:
        notfound.append((kind, kw))
        continue

    old = {
        "name": found.get("name"),
        "price": found.get("price"),
        "capGB": found.get("capGB"),
        "sticks": found.get("sticks"),
    }
    found["name"] = newname
    found["price"] = newprice
    found["priceSource"] = "人工核对"
    if newcap is not None:
        found["capGB"] = newcap
    if sticks is not None:
        found["sticks"] = sticks
    if old["price"] and abs(old["price"] - newprice) > 0.01:
        found["priceOld"] = old["price"]
    if note:
        found["priceNote"] = note
    if old["name"] != newname:
        found["nameFixed"] = "按商品页修正（原：%s）" % old["name"]
    applied.append((kind, old, newname, newprice, newcap))

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("=" * 92)
print("已更新 %d 条" % len(applied))
print("=" * 92)
for kind, old, nn, np, nc in applied:
    print("\n  [%s]" % kind)
    print("    原名: %s" % (old["name"] or "")[:56])
    print("      价: ¥%s  容量: %sG  条数: %s"
          % (old["price"], old["capGB"], old["sticks"]))
    print("    新名: %s" % nn[:56])
    print("      价: ¥%s  容量: %sG" % (np, nc if nc else "-"))
    if old["capGB"] and nc and old["capGB"] != nc:
        print("    ⚠️ 容量 %sG → %sG" % (old["capGB"], nc))

if notfound:
    print()
    print("🔴 没找到：%s" % notfound)
