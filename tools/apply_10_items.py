# -*- coding: utf-8 -*-
"""应用用户填的 10 条核对结果（可疑项核对.html）。

用户填写（localStorage key = suspect_v6）：
  #001 i3 8100【拆机散片+赠硅脂】  ¥115
  #002 i3 9100F散片               ¥99
  #003 三星 PM983a 7.68TB 企业级    ¥11799
  #004 X99-F8D PLUS 双路主板        ¥978
  #005 TUF B360M-PLUS GAMING S    ¥280.48
  #006 华硕 P8B75-V               ¥118
  #007 多代CPU兼容扩展板 华硕Z370-P  ¥224.03
  #008 华硕 X99-E WS 工作站         ¥5998
  #009 华硕 GR701 2E 创世神黑+EPC刃界1200W  ¥5011.25
  #010 龙王四代360水冷AMD联名版       ¥2694

## 用户确认

GR701 的 ¥5011.25 是「机箱+1200W电源套装价」，按这个存。
其余按用户填的名称和价格全部覆盖。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))

# 用户填的（对应旧 v6 表的序号 → 实际产品）
UPDATES = [
    # (品类, 库里现名关键词, 新名, 新价, 备注)
    ("cpu", "i3 8100", "Intel 酷睿i3 8100（拆机散片）", 115.0,
     "拆机散片+赠硅脂"),
    ("cpu", "i3 9100F", "Intel 酷睿i3 9100F（散片）", 99.0, "散片"),
    ("ssd", "PM983a", "三星PM983a 7.68TB 企业级固态（U.2 NVMe）", 11799.0,
     "企业级服务器盘，全新零通电"),
    ("motherboard", "X99-F8D", "华南金牌 X99-F8D PLUS 双路主板", 978.0, ""),
    ("motherboard", "TUF B360M", "华硕TUF B360M-PLUS GAMING S", 280.48, ""),
    ("motherboard", "P8B75-V", "华硕P8B75-V", 118.0, ""),
    ("motherboard", "Z370-P", "华硕Z370-P（多代CPU兼容扩展板）", 224.03, ""),
    ("motherboard", "SABERTOOTH X99",
     "华硕X99-E WS/USB3.1 工作站主板（支持E5 V4）", 5998.0, ""),
    ("case", "GR701", "华硕 ROG GR701 创世神 黑 + EPC刃界1200W 套装",
     5011.25, "机箱+1200W电源套装价"),
    ("cooler", "龙王4", "华硕 ROG 龙王四代 360 水冷 AMD联名版", 2694.0, ""),
]

applied = []
notfound = []

for kind, kw, newname, newprice, note in UPDATES:
    found = None
    for x in (d.get(kind) or {}).get("items") or []:
        if kw.upper() in str(x.get("name") or "").upper():
            found = x
            break
    if not found:
        notfound.append((kind, kw))
        continue

    old_name = found.get("name")
    old_price = found.get("price")
    found["name"] = newname
    found["price"] = newprice
    found["priceSource"] = "人工核对"
    if old_price and abs(old_price - newprice) > 0.01:
        found["priceOld"] = old_price
    if note:
        found["priceNote"] = note
    if old_name != newname:
        found["nameFixed"] = "按商品标题修正（原：%s）" % old_name
    applied.append((kind, old_name, old_price, newname, newprice, note))

json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("=" * 84)
print("已更新 %d 条" % len(applied))
print("=" * 84)
for kind, on, op, nn, np, note in applied:
    print("\n  [%s]" % kind)
    print("    原名: %s  ¥%s" % (on, op))
    print("    新名: %s  ¥%s" % (nn, np))
    if note:
        print("    备注: %s" % note)

if notfound:
    print()
    print("🔴 没找到的 %d 条：" % len(notfound))
    for kind, kw in notfound:
        print("  [%s] 关键词「%s」" % (kind, kw))
