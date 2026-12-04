# -*- coding: utf-8 -*-
"""应用用户补充的 18 台机型链接 + 价格 + 规格。

## 用户填的内容（key = nolink_laptop_v1）

K01 机械革命 无界 14X    ¥4138.65   id=10211660462191
K02 联想小新 Air15 2026  ¥5932.15   id=10227370768311
K03 戴尔灵越 15 2026     ¥6416.65   id=100326290326
    Ultra 5 225H / 16G / 1TB / 15.6" 1920×1080 120Hz 45%NTSC / 1.66kg / 41Wh
K04 华硕无畏 16SE 2026   ¥6034.15   id=100303707955
    Core5 320 / 16G / 512G / 16" 1920×1200 144Hz 100%sRGB / 1.59kg
K05 华为 MateBook D16    ¥4699      id=10237770648842
    i5-13420H / 集成显卡 / 16:9 IPS
K06 荣耀 X14 战斗版 2026  ¥4249.15   id=100358832470
    Core5 320 / 16G / 512G / 14" 1920×1200 60Hz 45%NTSC / 1.39kg / 60Wh
K07 惠普战 66 八代锐龙版   ¥4929.15   id=10233702634977
    R7-H255 / 16G / 512G / 14" 1920×1200 60Hz / 1.43kg / 68Wh
K08 联想小新 Air14 柔光版  ¥5056.65  id=10235454527767
    Ultra5-226V / 16G / 512G / 14" 2560×1600 120Hz 100%sRGB / 1.14kg
K09 联想小新 16          ¥7550      id=10235451541359
    Ultra5 135H / 16G / 512G / 16" 1920×1200 120Hz 100%sRGB / 1.81kg / 60Wh
K10 Redmi Book Pro 14    ¥6794.9    id=100253936943
    Ultra5 325 / 24G / 1TB / 14" 2880×1800 120Hz 100%sRGB / 1.48kg / 92Wh
K11 华硕天选 7           ¥10799     id=100264042589
    R7 H260 / RTX5050 / 16G / 512G / 16" 2560×1600 165Hz OLED / 2.1kg
K12 隐星 P16 Pro         ¥10399     id=10169066925651
    i7-13650HX / RTX5060 / 16G / 1TB / 16" 2560×1600 180Hz / 2.4kg
K13 暗影精灵 Pro 15      ¥13299     id=10229012471612
    Ultra7 255HX / RTX5060 / 16G / 1TB / 15.3" 2560×1600 180Hz / 2.52kg
K14 机械革命 极光 X       ¥10869     id=10228272004936
    Ultra7 251HX / RTX5060 / 16G / 1TB / 16" 2560×1600 300Hz / 2kg
K15 机械革命 耀世 18 Pro  ¥11499     id=100321888287
    Ultra7 251HX / RTX5060 / 16G / 1TB / 16" 2560×1600 300Hz / 2.4kg
K16 机械革命 苍龙 18 Pro  ¥18099     id=10212010630452
    R9 9955HX3D / RTX5070Ti / 32G / 1TB / 16" 2560×1600 300Hz / 2.75kg
K17 蛟龙16 Pro 2026 新模具 ¥10399    id=10237602939837
    R9-8945HX / RTX5060 / 16G / 1TB / 16" 2560×1600 180Hz / 2.25kg
K18 宏碁 暗影骑士·擎8 2026 ¥16599    id=10232493145200
    i7-14650HX / RTX5060 / 16G / 1TB / 16" 2560×1600 180Hz / 2.5kg
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

POOL = r"E:\电脑涨价分析\data\machine_pool.json"

# 用户填的（id 用于定位原机型，按顺序对应 K01~K18）
UPDATES = [
    # (原机型id, 新链接id, 新价, 补充字段)
    ("thin-wujie14x", "10211660462191", 4138.65,
     {"cpu": "R7 H255", "memGB": 16, "ssdGB": 512}),
    ("thin-air15", "10227370768311", 5932.15,
     {"memGB": 16}),
    ("thin-inspiron15", "100326290326", 6416.65,
     {"cpu": "Ultra 5 225H", "gpuModel": "Intel Arc", "memGB": 16,
      "ssdGB": 1024, "screenSize": 15.6, "resolution": "1920×1080",
      "refreshHz": 120, "weight": 1.66, "batteryWh": 41,
      "cpuCores": 14, "cpuBoost": "4.9GHz"}),
    ("thin-vivobook16se", "100303707955", 6034.15,
     {"cpu": "Core5 320", "memGB": 16, "ssdGB": 512,
      "screenSize": 16, "resolution": "1920×1200", "refreshHz": 144,
      "weight": 1.59, "sRGB": "100%"}),
    ("thin-matebookd16", "10237770648842", 4699.0,
     {"cpu": "i5-13420H", "gpuModel": "集成显卡",
      "screenRatio": "16:9", "screenTech": "IPS"}),
    ("thin-honorx14", "100358832470", 4249.15,
     {"cpu": "Core5 320", "memGB": 16, "ssdGB": 512,
      "screenSize": 14, "resolution": "1920×1200", "refreshHz": 60,
      "weight": 1.39, "batteryWh": 60, "ntsc": "45%"}),
    ("thin-zhan66", "10233702634977", 4929.15,
     {"cpu": "R7 H255", "memGB": 16, "ssdGB": 512,
      "screenSize": 14, "resolution": "1920×1200", "refreshHz": 60,
      "weight": 1.43, "batteryWh": 68, "cpuBoost": "5.2GHz",
      "maxMemGB": 32}),
    ("thin-air14", "10235454527767", 5056.65,
     {"cpu": "Ultra 5 226V", "memGB": 16, "ssdGB": 512,
      "screenSize": 14, "resolution": "2560×1600", "refreshHz": 120,
      "weight": 1.14, "sRGB": "100%"}),
    ("thin-xiaoxin16", "10235451541359", 7550.0,
     {"cpu": "Ultra5 135H", "memGB": 16, "ssdGB": 512,
      "screenSize": 16, "resolution": "1920×1200", "refreshHz": 120,
      "weight": 1.81, "batteryWh": 60, "sRGB": "100%", "cpuCores": 18,
      "maxMemGB": 48}),
    ("thin-redmibookpro14", "100253936943", 6794.9,
     {"cpu": "Ultra5 325", "memGB": 24, "ssdGB": 1024,
      "screenSize": 14, "resolution": "2880×1800", "refreshHz": 120,
      "weight": 1.48, "batteryWh": 92, "sRGB": "100%", "cpuW": 55}),
    ("game-tianxuan7", "100264042589", 10799.0,
     {"cpu": "R7 H260", "gpuModel": "RTX 5050", "vramGB": 8,
      "memGB": 16, "ssdGB": 512, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 165,
      "screenTech": "OLED", "brightness": "1100nits",
      "weight": 2.1, "dcip3": "100%"}),
    ("game-yinxing16pro", "10169066925651", 10399.0,
     {"cpu": "i7-13650HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 180,
      "weight": 2.4, "batteryWh": 53.35,
      "tgpMaxW": 115, "cpuW": 55, "sRGB": "100%",
      "dimensions": "361×259×25.4mm"}),
    ("game-om16pro", "10229012471612", 13299.0,
     {"cpu": "Ultra 7 255HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 15.3,
      "resolution": "2560×1600", "refreshHz": 180,
      "weight": 2.52, "batteryWh": 70,
      "tgpMaxW": 115, "cpuW": 90, "sRGB": "100%",
      "dimensions": "343×253×23.6mm", "cpuBoost": "5.1GHz"}),
    ("game-jiguangx", "10228272004936", 10869.0,
     {"cpu": "Ultra 7 251HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 300,
      "weight": 2.0, "sRGB": "100%", "cpuBoost": "5.0GHz",
      "dimensions": "357×252.5×22mm"}),
    ("game-yaoshi18pro", "100321888287", 11499.0,
     {"cpu": "Ultra 7 251HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 300,
      "weight": 2.4, "dcip3": "100%"}),
    ("game-canglong18pro", "10212010630452", 18099.0,
     {"cpu": "R9 9955HX3D", "gpuModel": "RTX 5070 Ti", "vramGB": 12,
      "memGB": 32, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 300,
      "weight": 2.75, "dcip3": "100%",
      "dimensions": "356.6×254.7×20.6mm"}),
    ("game-jiaolong16pro", "10237602939837", 10399.0,
     {"cpu": "R9-8945HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1024, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 180,
      "weight": 2.25, "batteryWh": 80, "sRGB": "100%",
      "tgpMaxW": 115,
      "dimensions": "356.68×253.8×21.5mm"}),
    ("game-acerqing8", "10232493145200", 16599.0,
     {"cpu": "i7-14650HX", "gpuModel": "RTX 5060", "vramGB": 8,
      "memGB": 16, "ssdGB": 1000, "screenSize": 16,
      "resolution": "2560×1600", "refreshHz": 180,
      "weight": 2.5, "batteryWh": 53, "sRGB": "100%",
      "dimensions": "361×259×25mm"}),
]

d = json.load(open(POOL, encoding="utf-8"))
machines = d.get("machines") or []

# 按名字关键词匹配（id 可能不完全对）
NAME_HINTS = {
    "thin-wujie14x": "无界 14X",
    "thin-air15": "小新 Air15",
    "thin-inspiron15": "灵越 15",
    "thin-vivobook16se": "无畏 16SE",
    "thin-matebookd16": "MateBook D16",
    "thin-honorx14": "X14 战斗版",
    "thin-zhan66": "战 66 八代",
    "thin-air14": "小新 Air14 柔光",
    "thin-xiaoxin16": "小新 16",
    "thin-redmibookpro14": "Redmi Book Pro 14",
    "game-tianxuan7": "天选 7",
    "game-yinxing16pro": "隐星 P16 Pro",
    "game-om16pro": "暗影精灵 Pro 15",
    "game-jiguangx": "极光 X",
    "game-yaoshi18pro": "耀世 18 Pro",
    "game-canglong18pro": "苍龙 18 Pro",
    "game-jiaolong16pro": "蛟龙16 Pro 2026 新模具",
    "game-acerqing8": "暗影骑士·擎8",
}

applied = []
notfound = []

for oid, jdid, price, extra in UPDATES:
    hint = NAME_HINTS.get(oid, "")
    found = None
    for m in machines:
        nm = str(m.get("name") or "")
        if hint and hint in nm:
            found = m
            break
    if not found:
        notfound.append((oid, hint))
        continue

    old_price = None
    p = found.get("price")
    if isinstance(p, dict):
        old_price = p.get("final") or p.get("net") or p.get("list")

    # 设链接
    found["url"] = "https://item.jd.com/%s.html" % jdid

    # 设价格（保留 dict 结构）
    if isinstance(p, dict):
        p["list"] = price
        p["net"] = price
        p["final"] = price
        p["subsidy"] = 0
        p["discounts"] = []
        p["basisNote"] = "2026-12-04 用户核对京东页面价"
    else:
        found["price"] = {"list": price, "discounts": [], "net": price,
                          "subsidy": 0, "final": price,
                          "basisNote": "2026-12-04 用户核对京东页面价"}

    # 补规格字段
    for k, v in extra.items():
        if k == "gpuModel":
            g = found.get("gpu")
            if isinstance(g, dict):
                g["model"] = v
            else:
                found["gpu"] = {"model": v, "vendor": "", "vramGB": None,
                                "type": "integrated" if "集成" in v or "Arc" in v or "核显" in v else "discrete"}
        elif k == "vramGB":
            g = found.get("gpu")
            if isinstance(g, dict):
                g["vramGB"] = v
            else:
                found["gpu"] = {"model": "", "vendor": "", "vramGB": v,
                                "type": "discrete"}
        elif k == "tgpMaxW":
            g = found.get("gpu")
            if isinstance(g, dict):
                g["tgpMaxW"] = v
        elif k == "cpu":
            c = found.get("cpu")
            if isinstance(c, dict):
                c["model"] = v
            else:
                found["cpu"] = {"model": v, "vendor": "", "maxW": None}
        elif k == "cpuW":
            c = found.get("cpu")
            if isinstance(c, dict):
                c["maxW"] = v
        else:
            found[k] = v

    found["verified"] = "用户核对（链接+价格+规格来自京东商品页）"
    applied.append((hint, old_price, price))

json.dump(d, open(POOL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("=" * 84)
print("已应用 %d 条" % len(applied))
print("=" * 84)
for hint, old, new in applied:
    print("  %-24s ¥%s → ¥%s" % (hint, old, new))

if notfound:
    print()
    print("🔴 没找到 %d 条：" % len(notfound))
    for oid, hint in notfound:
        print("  %s（关键词「%s」）" % (oid, hint))
