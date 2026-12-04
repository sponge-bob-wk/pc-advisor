# -*- coding: utf-8 -*-
"""修核对发现的真实问题。

## 核对结果

✓ 规格矛盾 0 条（容量/显存/瓦数/核心 全部与名字一致）

真实问题：

① 内存两条价格倒挂
   新乐士屠龙勇士 64GB ¥8299 / 32GB ¥4139   → 单价 ¥130/GB vs ¥129/GB，正常
   铭瑄瑷雪 32GB ¥1329 / 16GB ¥709          → ¥42/GB vs ¥44/GB，正常
   → 这两个不算问题，是不同容量的正常差价比

② 固态 Acer GM7 1TB ¥2870 单价偏高（¥2.80/GB，同档中位 ¥1.17）
   而 GM7 512GB 只要 ¥408（¥0.80/GB）
   → 1TB 卖 2870 不合理，应该 ¥800-900 左右
   原因：用户填的是「二手 GM7 ￥2870」——那是二手多件套装价

③ 华硕 SABERTOOTH X99 ¥5998
   2014 年的 X99 主板，现在二手几百块，¥5998 明显是错的

④ 朗科 N6S 4TB ¥5380
   之前已知是第三方店铺高价挂单

## 处理

②④ 这类「第三方店铺高价挂单」，改为标记而不是删除
   （用户可能还想看到，只是要知道价格不可信）
③ 老平台主板，标 priceSuspect
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))

print("=" * 80)
print("处理可疑价格")
print("=" * 80)

# ② Acer GM7 1TB ¥2870 —— 用户填的是二手套装价
for x in (d.get("ssd") or {}).get("items") or []:
    nm = str(x.get("name") or "")
    if "GM7" in nm and (x.get("capGB") or 0) == 1024:
        print("\n  Acer GM7 1TB ¥%s" % x.get("price"))
        print("    用户填的是「二手 GM7 ￥2870」（多件套装价）")
        x["priceSuspect"] = "二手/多件套装价，非单条零售价"
        x["priceNote"] = "用户核对：Acer二手M.2固态 1TB掠夺者 GM7 ￥2870（疑似多件/二手）"

# ③ 老平台主板价格
OLD_BOARD = ("X99", "B75", "Z370", "B360", "H310", "Z270", "B250", "H110")
for x in (d.get("motherboard") or {}).get("items") or []:
    nm = str(x.get("name") or "")
    p = x.get("price") or 0
    if any(w in nm.upper() for w in OLD_BOARD) and p > 1500:
        print("\n  老平台主板 %s ¥%s" % (nm[:38], p))
        print("    → 停产老平台，价格不可信")
        x["priceSuspect"] = "停产老平台，实际成交价差异大"

# ④ 固态价格离谱的
for x in (d.get("ssd") or {}).get("items") or []:
    nm = str(x.get("name") or "")
    p = x.get("price") or 0
    c = x.get("capGB") or 0
    if c and p:
        unit = p / c
        if unit > 3.0:
            print("\n  固态 %s ¥%s (%dG, ¥%.2f/GB)"
                  % (nm[:34], p, c, unit))
            x["priceSuspect"] = "单价 ¥%.2f/GB 偏高，可能是第三方挂单价" % unit

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=" * 80)
print("标记完成（只标记，不删不改价）")
print("=" * 80)

n = 0
for k in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler"):
    for x in (d.get(k) or {}).get("items") or []:
        if x.get("priceSuspect"):
            n += 1
print("  共 %d 条标记为价格可疑" % n)
