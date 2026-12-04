# -*- coding: utf-8 -*-
"""把 18 台的链接/价格/规格写入正确的位置。

## 为什么分两个文件

· machine_pool.json → 从 ZOL 抓的机型（有完整 spec）
· prices.json      → 手动录入的 34 台（无 url 字段，结构简单）

缺链接的 18 台分散在这两个文件里，必须都处理。
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

PARTS_POOL = r"E:\电脑涨价分析\data\machine_pool.json"
PRICES = r"E:\电脑涨价分析\data\prices.json"

# (名称关键词, 京东id, 价格, 补充字段)
UPDATES = [
    ("无界 14X", "10211660462191", 4138.65, {}),
    ("小新 Air15", "10227370768311", 5932.15, {}),
    ("灵越 15", "100326290326", 6416.65,
     {"cpu": "Ultra 5 225H", "memGB": 16, "ssdGB": 1024,
      "screenSize": 15.6, "resolution": "1920×1080", "refreshHz": 120,
      "weight": 1.66, "batteryWh": 41, "cpuCores": 14}),
    ("无畏 16SE", "100303707955", 6034.15,
     {"cpu": "Core5 320", "memGB": 16, "ssdGB": 512,
      "screenSize": 16, "resolution": "1920×1200", "refreshHz": 144,
      "weight": 1.59}),
    ("MateBook D16", "10237770648842", 4699.0, {"cpu": "i5-13420H"}),
    ("X14 战斗版", "100358832470", 4249.15,
     {"cpu": "Core5 320", "memGB": 16, "ssdGB": 512,
      "screenSize": 14, "resolution": "1920×1200", "refreshHz": 60,
      "weight": 1.39, "batteryWh": 60}),
    ("战 66 八代", "10233702634977", 4929.15,
     {"cpu": "R7 H255", "memGB": 16, "ssdGB": 512,
      "screenSize": 14, "resolution": "1920×1200", "refreshHz": 60,
      "weight": 1.43, "batteryWh": 68}),
    ("小新 Air14 柔光", "10235454527767", 5056.65,
     {"cpu": "Ultra 5 226V", "memGB": 16, "ssdGB": 512,
      "screenSize": 14, "resolution": "2560×1600", "refreshHz": 120,
      "weight": 1.14}),
    ("小新 16", "10235451541359", 7550.0,
     {"cpu": "Ultra5 135H", "memGB": 16, "ssdGB": 512,
      "screenSize": 16, "resolution": "1920×1200", "refreshHz": 120,
      "weight": 1.81, "batteryWh": 60, "cpuCores": 18}),
    ("Redmi Book Pro 14", "100253936943", 6794.9,
     {"cpu": "Ultra5 325", "memGB": 24, "ssdGB": 1024,
      "screenSize": 14, "resolution": "2880×1800", "refreshHz": 120,
      "weight": 1.48, "batteryWh": 92}),
    ("天选 7", "100264042589", 10799.0,
     {"cpu": "R7 H260", "gpuModel": "RTX 5050", "vramGB": 8,
      "memGB": 16, "ssdGB": 512, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 165,
      "weight": 2.1}),
    ("隐星 P16 Pro", "10169066925651", 10399.0,
     {"cpu": "i7-13650HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 180,
      "weight": 2.4, "batteryWh": 53.35}),
    ("暗影精灵 Pro 15", "10229012471612", 13299.0,
     {"cpu": "Ultra 7 255HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 15.3,
      "resolution": "2560×1600", "refreshHz": 180,
      "weight": 2.52, "batteryWh": 70}),
    ("极光 X", "10228272004936", 10869.0,
     {"cpu": "Ultra 7 251HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 300, "weight": 2.0}),
    ("耀世 18 Pro", "100321888287", 11499.0,
     {"cpu": "Ultra 7 251HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 300, "weight": 2.4}),
    ("苍龙 18 Pro", "10212010630452", 18099.0,
     {"cpu": "R9 9955HX3D", "gpuModel": "RTX 5070 Ti", "vramGB": 12,
      "memGB": 32, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 300, "weight": 2.75}),
    ("蛟龙16 Pro 2026 新模具", "10237602939837", 10399.0,
     {"cpu": "R9-8945HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 180, "weight": 2.25}),
    ("暗影骑士·擎8", "10232493145200", 16599.0,
     {"cpu": "i7-14650HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1000, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 180, "weight": 2.5}),
]

applied = []
notfound = []

# ── 处理 prices.json（手动层，结构简单） ──
d = json.load(open(PRICES, encoding="utf-8"))
offers = d.get("offers") or []

for hint, jdid, price, extra in UPDATES:
    found = None
    for o in offers:
        if hint in str(o.get("name") or ""):
            found = o
            break
    if not found:
        continue

    old = found.get("price")
    found["url"] = "https://item.jd.com/%s.html" % jdid
    found["price"] = price
    found["priceBasis"] = "2026-12-04 用户核对京东页面价"
    for k, v in extra.items():
        if k == "gpuModel":
            found["gpuModel"] = v
        elif k == "vramGB":
            found["vramGB"] = v
        else:
            found[k] = v
    found["verified"] = True
    applied.append(("prices.json", hint, old, price))

json.dump(d, open(PRICES, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ── 处理 machine_pool（结构复杂，price 是 dict） ──
d2 = json.load(open(PARTS_POOL, encoding="utf-8"))
machines = d2.get("machines") or []

for hint, jdid, price, extra in UPDATES:
    found = None
    for m in machines:
        if hint in str(m.get("name") or ""):
            found = m
            break
    if not found:
        continue
    # 跳过已经处理过的（prices.json 里的）
    if any(h == hint and src == "prices.json" for src, h, _, _ in applied):
        continue

    p = found.get("price")
    old = p.get("final") if isinstance(p, dict) else p
    found["url"] = "https://item.jd.com/%s.html" % jdid
    if isinstance(p, dict):
        p.update({"list": price, "net": price, "final": price,
                  "subsidy": 0, "discounts": [],
                  "basisNote": "2026-12-04 用户核对京东页面价"})
    else:
        found["price"] = {"list": price, "discounts": [], "net": price,
                          "subsidy": 0, "final": price,
                          "basisNote": "2026-12-04 用户核对京东页面价"}
    for k, v in extra.items():
        if k == "gpuModel":
            g = found.get("gpu")
            if isinstance(g, dict):
                g["model"] = v
                g["type"] = "integrated" if "集成" in v else "discrete"
            else:
                found["gpu"] = {"model": v, "vendor": "", "vramGB": None,
                                "type": "integrated" if "集成" in v else "discrete"}
        elif k == "vramGB":
            g = found.get("gpu")
            if isinstance(g, dict):
                g["vramGB"] = v
        elif k == "cpu":
            c = found.get("cpu")
            if isinstance(c, dict):
                c["model"] = v
        else:
            found[k] = v
    found["verified"] = "用户核对"
    applied.append(("machine_pool", hint, old, price))

json.dump(d2, open(PARTS_POOL, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

print("=" * 84)
print("已应用 %d 条" % len(applied))
print("=" * 84)
for src, hint, old, new in applied:
    print("  [%-14s] %-24s ¥%s → ¥%s" % (src, hint, old, new))

hints_done = {h for _, h, _, _ in applied}
miss = [h for h, _, _, _ in UPDATES if h not in hints_done]
if miss:
    print()
    print("🔴 仍未找到 %d 条：" % len(miss))
    for h in miss:
        print("  %s" % h)
