# -*- coding: utf-8 -*-
"""补齐 CPU 核心数 + 剔除服务器级 CPU。

## 缺核心数的 8 个

    i7-9700          8核8线程     （Intel 官方规格）
    i3-9100F         4核4线程
    ThreadRipper 5995WX  64核128线程  ← 服务器级，应剔除
    Athlon II X4 760K    4核4线程     ← 2013 年老平台，应剔除
    A6-3670K         4核4线程        ← 2012 年老平台，应剔除
    Ryzen 7 7700X3D  8核16线程
    Ryzen 7 5800XT   8核16线程
    Ryzen 5 5500X3D  6核12线程

## 为什么要剔服务器级和老平台

  · ThreadRipper 5995WX ¥49999：工作站 CPU，主板/散热/电源都特殊
  · Athlon II X4 760K（2013）、A6-3670K（2012）：十几年前的平台，
    装不了现代系统，跟"用户能买来用"完全不符

判据：型号含 ThreadRipper / 速龙 II / A6- / A8- / 或价格 > 20000。
"""
import io
import json
import re

P = r"E:\电脑涨价分析\data\parts.json"

# CPU 官方核心/线程（Intel ARK / AMD 官方）
CORES = {
    "i7-9700": (8, 8),
    "i3-9100F": (4, 4),
    "7700X3D": (8, 16),
    "5800XT": (8, 16),
    "5500X3D": (6, 12),
    "5995WX": (64, 128),
    "X4 760K": (4, 4),
    "A6-3670K": (4, 4),
}

# 服务器级 / 老平台：剔除
DROP_PAT = re.compile(
    r"threadripper|线程撕裂者|速龙\s*ii|athlon\s*ii|^amd\s*a[68]-|"
    r"epyc|xeon|至强",
    re.I)

d = json.load(io.open(P, encoding="utf-8"))
cpu = (d.get("cpu") or {}).get("items") or []

keep, dropped = [], []
filled = 0

for x in cpu:
    nm = str(x.get("name") or "")
    price = x.get("price") or 0

    # 服务器级/老平台 → 剔除
    if DROP_PAT.search(nm) or price > 20000:
        dropped.append((nm, price))
        continue

    # 补核心数
    if not x.get("cores"):
        for key, (c, t) in CORES.items():
            if key.lower().replace(" ", "") in nm.lower().replace(" ", ""):
                x["cores"] = c
                x["threads"] = t
                x["coreSrc"] = "vendor-spec"
                filled += 1
                break

    keep.append(x)

d["cpu"]["items"] = keep
io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print("=== 剔除服务器级/老平台 %d 条 ===" % len(dropped))
for nm, p in dropped:
    print("  ¥%-9s %s" % (p, (nm or "")[:46]))

print()
print("补核心数 %d 条" % filled)
n = sum(1 for x in keep if x.get("cores"))
print("CPU 核心覆盖: %d/%d" % (n, len(keep)))

still = [x for x in keep if not x.get("cores")]
if still:
    print()
    print("仍缺核心数的：")
    for x in still:
        print("  %-42s ¥%s" % ((x.get("name") or "")[:40], x.get("price")))
