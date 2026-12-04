# -*- coding: utf-8 -*-
"""按用户核对改 M01/M02，保留 price 的 dict 结构。

## 关键：price 是 dict，不是数字

    {
      "list": 12599,        # 标价
      "discounts": [],      # 优惠
      "net": 12599,         # 净价
      "subsidy": 0,         # 补贴
      "final": 12599,       # 到手价
      "basisNote": "2026-11-11 京东页面价"
    }

改价格时必须同时更新 list/net/final，否则 core 取值会错。
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

POOL = r"E:\电脑涨价分析\data\machine_pool.json"
d = json.load(open(POOL, encoding="utf-8"))
machines = d.get("machines") or []


def set_price(m, value, basis):
    """安全设置价格：保留 dict 结构。"""
    old = m.get("price")
    if isinstance(old, dict):
        old["list"] = value
        old["net"] = value
        old["final"] = value
        old["subsidy"] = 0
        old["discounts"] = []
        old["basisNote"] = basis
    else:
        m["price"] = {
            "list": value, "discounts": [], "net": value,
            "subsidy": 0, "final": value, "basisNote": basis,
        }


def get_price(m):
    p = m.get("price")
    if isinstance(p, dict):
        return p.get("final") or p.get("net") or p.get("list") or 0
    return p or 0


print("=" * 74)
print("机型池 %d 台，开始修改" % len(machines))
print("=" * 74)

changed = 0
removed = []

for m in machines:
    nm = str(m.get("name") or "")
    mid = str(m.get("id") or "")

    # ══ M01 雷神猎刃S ══
    if mid == "add-thunde-renjian-s":
        print("\n═══ M01 雷神猎刃S ═══")
        print("  改前: %s ¥%s" % (nm, get_price(m)))
        print("        spec=%s  chip=%s" % (m.get("spec"), m.get("chip")))

        m["name"] = "雷神 猎刃S 2026（i9HX/16G/1T/RTX5060）"
        m["spec"] = ("i9HX（24核） · 16G + 1T · RTX 5060 "
                     "16 寸 2560×1600 240Hz 蜂鸟屏")
        m["chip"] = "i9HX"
        set_price(m, 18199, "2026-12-04 用户核对京东页面价")
        m["gpu"] = "RTX 5060"
        m["memGB"] = 16
        m["ssdGB"] = 1024
        m["screenSize"] = 16
        m["refreshHz"] = 240
        m["verified"] = "用户核对（原记 R7-7745HX/32G/RTX5070/¥12599，实际不符）"
        print("  改后: %s ¥18199" % m["name"])
        changed += 1

    # ══ M03/M04 删除 ══
    elif nm in ("荣耀笔记本", "联想小新"):
        removed.append((mid, nm, get_price(m)))
        print("\n═══ 删除 %s（¥%s，无具体型号）═══" % (nm, get_price(m)))

# 执行删除
machines = [m for m in machines
            if str(m.get("name") or "") not in ("荣耀笔记本", "联想小新")]

# ══ M02 华为 MateBook Fold 合并成一条 ══
fold = [m for m in machines if "MateBook Fold" in str(m.get("name") or "")]
print("\n" + "=" * 74)
print("M02 华为 MateBook Fold：%d 条 → 合并成 1 条" % len(fold))
print("=" * 74)

if fold:
    # 优先保留 KirinX90Plus 那条（配置和用户填的一致）
    kept = next((m for m in fold
                 if "KirinX90Plus" in str(m.get("name") or "")), fold[0])
    print("  保留: %s" % kept.get("id"))

    kept["name"] = "华为 MateBook Fold 非凡大师（麒麟X90 Plus/24G/1TB）"
    kept["spec"] = ("麒麟X90 Plus · 24G + 1T · 18 寸 3296×2472 双层 OLED "
                    "90Hz 100% DCI-P3 · 1.16kg · HarmonyOS · 集成显卡")
    kept["chip"] = "麒麟X90 Plus"
    set_price(kept, 23999, "2026-12-04 用户核对京东页面价")
    kept["gpu"] = "集成显卡"
    kept["memGB"] = 24
    kept["ssdGB"] = 1024
    kept["weight"] = 1.16
    kept["os"] = "HarmonyOS"
    kept["screenSize"] = 18
    kept["refreshHz"] = 90
    kept["url"] = "https://item.jd.com/100299330857.html"
    kept["verified"] = "用户核对（规格来自京东商品页详情）"

    drop_ids = {m.get("id") for m in fold if m.get("id") != kept.get("id")}
    machines = [mm for mm in machines if mm.get("id") not in drop_ids]
    print("  删除重复: %s" % drop_ids)
    print("  改后: %s" % kept["name"])
    print("        ¥23999  麒麟X90 Plus / 24G+1T / 18寸")
    changed += 1

d["machines"] = machines
d["meta"]["stats"] = d["meta"].get("stats") or {}
d["meta"]["stats"]["total"] = len(machines)

json.dump(d, open(POOL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=" * 74)
print("完成：修改 %d 台，删除 %d 台，现 %d 台"
      % (changed, len(removed), len(machines)))
print("=" * 74)
