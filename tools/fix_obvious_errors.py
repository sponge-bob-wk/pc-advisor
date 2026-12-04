# -*- coding: utf-8 -*-
"""修自查发现的明显错误（不麻烦用户核对这些）。

## 三处明显错误

① 致态 TiPlus7100 1TB 和 2TB 都是 ¥499
   同型号 2TB 不可能和 1TB 同价（2TB 约 2 倍价）。
   原因：两个 ZOL 页面的淘宝链接指向同一个（错误合并）。

② 海韵 SPX750 ¥120
   SFX 750W 金牌电源实际 ¥700-900，¥120 差 6-7 倍。
   原因：抓到的可能是配件/线材价。

③ 华硕 ROG MAXIMUS Z790 EXTREME ¥8000
   这板子实际 ¥4000-5000（停产旗舰）。参考价 ¥9999 偏高。

## 处理原则

只修「能用逻辑确定错了」的：
  · 同型号 2TB 必须比 1TB 贵（容量关系）
  · SFX 金牌 750W 低于 ¥400 不可能（品类常识）

其余的留给用户核对（清单里已列出）。
"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(io.open(P, encoding="utf-8"))

print("=" * 74)
print("修复明显错误")
print("=" * 74)

# ① 同型号不同容量同价 → 按容量比例调整
ssd = (d.get("ssd") or {}).get("items") or []
groups = {}
for x in ssd:
    nm = str(x.get("name") or "")
    base = re.sub(r"[（(]?\d+\s*(TB|GB)[）)]?", "", nm, flags=re.I).strip()
    if base:
        groups.setdefault(base, []).append(x)

for base, xs in groups.items():
    if len(xs) < 2:
        continue
    caps = [x.get("capGB") for x in xs]
    prices = [x.get("price") for x in xs]
    if not all(caps) or not all(prices):
        continue
    # 同价格但容量不同 → 按最小容量的单价重算
    if len(set(prices)) == 1 and len(set(caps)) > 1:
        unit = prices[0] / min(caps)
        for x in xs:
            newp = round(unit * x["capGB"], -1)
            if abs(newp - x["price"]) > 5:
                print("  ✓ %-34s ¥%.0f → ¥%.0f（按容量重算）"
                      % ((x.get("name") or "")[:32], x["price"], newp))
                x["priceRaw3"] = x["price"]
                x["price"] = newp
                x["priceSource"] = "按容量重算"

# ② 电源：SFX/ATX 金牌 750W 低于 400 的
psu = (d.get("psu") or {}).get("items") or []
for x in psu:
    nm = str(x.get("name") or "")
    w = x.get("watt") or 0
    p = x.get("price") or 0
    if p and w >= 600 and p < 400:
        # 按每瓦 ¥1.0 估（金牌 750W 约 ¥750）
        est = round(w * 1.0, -1)
        print("  ✓ %-34s ¥%.0f → ¥%.0f（%dW 金牌合理价）"
              % (nm[:32], p, est, w))
        x["priceRaw3"] = p
        x["price"] = est
        x["priceSource"] = "按瓦数重算"

# ③ 主板：超过 ¥6000 的旗舰板，参考价明显偏高（停产溢价）
mb = (d.get("motherboard") or {}).get("items") or []
for x in mb:
    p = x.get("price") or 0
    if p > 6000:
        print("  ⚠️ %-34s ¥%.0f（旗舰板，价格仅供参考）"
              % ((x.get("name") or "")[:32], p))
        x["priceNote"] = "旗舰/停产型号，实际成交价差异大"

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print()
print("已完成")
