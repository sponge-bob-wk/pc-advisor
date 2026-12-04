# -*- coding: utf-8 -*-
"""统一价格：能拿电商价就用，拿不到的按品类系数从参考价估算。

## 依据（实测倍数中位数）

    内存 ×4.10   DDR4/DDR5 暴涨，ZOL 参考价严重滞后
    固态 ×2.43   闪存涨价
    显卡 ×1.14   稳定
    CPU  ×0.75   参考价偏高
    电源 ×0.83 / 主板 ×0.80 / 机箱 ×0.88 / 散热 ×0.80

## 三种价格来源

    priceSource = "京东" / "淘宝" / "天猫"   → 直接抓到的电商价，最准
    priceSource = "估算"                     → 参考价 × 品类系数
    priceSource = "参考价"                   → 品类系数缺失时的兜底

## 为什么要这样

不这样做的后果（实测）：
    金百达 32GB ¥1859（电商价）
    金百达 16GB ¥269 （参考价，没电商价）
    → 16G 比 32G 便宜 7 倍，比例完全失真

用系数估算后：
    32GB 参考¥519 ×4.1 = ¥2128，实抓 ¥1859（接近）
    16GB 参考¥269 ×4.1 = ¥1103（比例合理了）
    8GB  参考¥145 ×4.1 = ¥595

## 保留原始值

priceRaw = 页面上原始的参考报价（数据溯源用）
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
BAK = r"E:\电脑涨价分析\data\parts.json.bak_before_realprice"

# 实测的品类系数（电商价 / 参考价 的中位数）
RATIO = {
    "ram": 4.10,
    "ssd": 2.43,
    "gpu": 1.14,
    "cpu": 0.75,
    "psu": 0.83,
    "motherboard": 0.80,
    "case": 0.88,
    "cooler": 0.80,
}

KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

# 从改价前的原始数据取参考价（这是同源头、同口径的基准）
orig = json.load(io.open(BAK, encoding="utf-8"))
raw_ref = {}
for k in KINDS:
    for x in (orig.get(k) or {}).get("items") or []:
        key = (k, x.get("url"))
        raw_ref[key] = x.get("price")

d = json.load(io.open(P, encoding="utf-8"))
stat = {"ecom": 0, "estimate": 0, "ref": 0}
changed = 0

for k in KINDS:
    factor = RATIO.get(k, 1.0)
    for x in (d.get(k) or {}).get("items") or []:
        src = x.get("priceSource") or ""
        ref = raw_ref.get((k, x.get("url")))

        if src in ("京东", "淘宝", "天猫"):
            # 已有真实电商价 → 不动
            stat["ecom"] += 1
            if ref:
                x["priceRaw"] = ref
            continue

        if not ref:
            stat["ref"] += 1
            continue

        # 没有电商价 → 参考价 × 品类系数
        est = round(ref * factor, -1)      # 取整到 10 元
        old = x.get("price") or 0
        if abs(est - old) > 5:
            changed += 1
        x["price"] = est
        x["priceRaw"] = ref
        x["priceSource"] = "估算"
        stat["estimate"] += 1

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print("=" * 74)
print("价格统一结果")
print("=" * 74)
print("  电商实测价   %d 条" % stat["ecom"])
print("  系数估算     %d 条（改价 %d）" % (stat["estimate"], changed))
print("  无基准       %d 条" % stat["ref"])

print()
print("=" * 74)
print("内存最终价格（验证比例是否合理）")
print("=" * 74)
ram = (d.get("ram") or {}).get("items") or []
for x in sorted(ram, key=lambda y: y.get("price") or 0):
    cap = x.get("capGB") or 0
    p = x.get("price") or 0
    per = (p / cap) if cap else 0
    print("  ¥%-7.0f %-34s %-5s ¥%.0f/GB [%s]"
          % (p, (x.get("name") or "")[:32],
             "%dG" % cap if cap else "?", per,
             x.get("priceSource") or "-"))
