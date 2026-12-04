# -*- coding: utf-8 -*-
"""按用户核对改 M01 雷神猎刃S 和 M02 华为MateBook Fold，删除 M03/M04。

## 用户确认

「点开选的就是这个型号这个配置这个价格」

所以库里雷神猎刃S 的配置和价格都是错的，按用户看到的覆盖：
  R7-7745HX/32G/RTX5070/¥12599
  → i9HX(24核)/16G/RTX5060/240Hz蜂鸟屏/¥18199

## M02 华为 MateBook Fold

用户填：麒麟X90 Plus / 24GB+1TB / 18寸双层OLED / 1.16kg / HarmonyOS
       ¥23999
       链接 https://item.jd.com/100299330857.html

库里有两台：
  zol-2128381  32G+1T  ¥23999  chip 为空
  zol-2173892  KirinX90Plus/24G/18.0"  ¥24999

用户填的价格 ¥23999 + 24GB 配置 → 对应的是 2173892 那台的配置，
但价格是 23999。所以：
  · zol-2128381（32G）价格对但配置错
  · zol-2173892（24G）配置对但价格错

合并成一条最准确。

## M03 荣耀笔记本 / M04 联想小新

用户说「没具体型号无法补充」→ 删除这两条
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

POOL = r"E:\电脑涨价分析\data\machine_pool.json"

d = json.load(open(POOL, encoding="utf-8"))
machines = d.get("machines") or []
print("机型池共 %d 台" % len(machines))

changed = 0
removed = []

for m in machines:
    nm = str(m.get("name") or "")
    mid = str(m.get("id") or "")

    # ── M01 雷神猎刃S ──
    if mid == "add-thunde-renjian-s" or nm == "雷神 猎刃S":
        print("\n═══ M01 雷神猎刃S ═══")
        print("  改前: %s" % nm)
        print("        %s" % m.get("spec"))
        print("        ¥%s  chip=%s" % (m.get("price"), m.get("chip")))

        m["name"] = "雷神 猎刃S 2026"
        m["spec"] = ("i9HX（24核） · 16G + 1T · RTX 5060 "
                     "16 寸 2560×1600 240Hz 蜂鸟屏")
        m["chip"] = "i9HX"
        m["price"] = 18199
        m["gpu"] = "RTX 5060"
        m["memGB"] = 16
        m["ssdGB"] = 1024
        m["screen"] = "16 寸 2560×1600 240Hz"
        m["verified"] = "用户核对（原记 R7-7745HX/32G/RTX5070/¥12599）"
        print("  改后: %s" % m["name"])
        print("        %s" % m["spec"])
        print("        ¥18199  chip=i9HX")
        changed += 1
        continue

    # ── M02 华为 MateBook Fold ──
    if "MateBook Fold" in nm:
        print("\n═══ M02 华为MateBook Fold ═══")
        print("  id=%s" % mid)
        print("  改前: %s" % nm)
        print("        %s" % str(m.get("spec"))[:70])
        print("        ¥%s  chip=%s" % (m.get("price"), m.get("chip")))
        continue

    # ── M03/M04 无型号删除 ──
    if nm in ("荣耀笔记本", "联想小新"):
        removed.append((mid, nm, m.get("price")))
        print("\n═══ 删除 %s（¥%s）═══" % (nm, m.get("price")))
        continue

# 删除无型号的
machines = [m for m in machines
            if str(m.get("name") or "") not in ("荣耀笔记本", "联想小新")]

# ── 处理华为折叠屏两条 ──
fold = [m for m in machines if "MateBook Fold" in str(m.get("name") or "")]
print("\n" + "=" * 70)
print("华为 MateBook Fold 共 %d 条" % len(fold))
print("=" * 70)

# 统一成一条：麒麟X90 Plus / 24GB+1TB / 18寸 / ¥23999
kept = None
for m in fold:
    print("  id=%s" % m.get("id"))
    print("     %s" % m.get("name"))
    print("     ¥%s  spec=%s" % (m.get("price"), str(m.get("spec"))[:56]))
    if "KirinX90Plus" in str(m.get("name") or "") or \
       "KirinX90Plus" in str(m.get("id") or ""):
        kept = m

if fold:
    if kept is None:
        kept = fold[0]
    kept["name"] = "华为 MateBook Fold 非凡大师（麒麟X90 Plus/24G/1TB）"
    kept["spec"] = ("麒麟X90 Plus · 24G + 1T · 18 寸 3296×2472 双层 OLED 90Hz "
                    "100% DCI-P3 · 1.16kg · HarmonyOS · 集成显卡")
    kept["chip"] = "麒麟X90 Plus"
    kept["price"] = 23999
    kept["gpu"] = "集成显卡"
    kept["memGB"] = 24
    kept["ssdGB"] = 1024
    kept["weight"] = 1.16
    kept["os"] = "HarmonyOS"
    kept["url"] = "https://item.jd.com/100299330857.html"
    kept["verified"] = "用户核对（规格来自京东商品页详情）"
    changed += 1
    print("\n  → 保留并修正: %s" % kept["id"])
    print("     %s" % kept["name"])
    print("     ¥23999")
    # 其余折叠屏删掉
    other_ids = {m.get("id") for m in fold if m.get("id") != kept.get("id")}
    machines = [m for m in machines if m.get("id") not in other_ids]
    if other_ids:
        print("     删除重复: %s" % other_ids)

d["machines"] = machines
d["meta"]["stats"] = d["meta"].get("stats") or {}
d["meta"]["stats"]["total"] = len(machines)

json.dump(d, open(POOL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=" * 70)
print("完成：修改 %d 台，删除 %d 台，机型池现 %d 台"
      % (changed, len(removed), len(machines)))
print("=" * 70)
for mid, nm, p in removed:
    print("  已删除: %s（¥%s）" % (nm, p))
