# -*- coding: utf-8 -*-
"""撤销错误的跨容量价格修正，并修正判据。

## 我犯的错

用「型号指纹」判断是不是同一产品，但：
    佰维NV7200（4TB）   ¥1559   ← 合理
    佰维NV7200（500GB） ¥299    ← 也合理
两者型号相同、容量不同，价格差 5 倍是**正常的**（8 倍容量）。

我把 500GB 的 ¥299「纠正」成 ¥1559，这是错的。

## 正确判据

判断价格异常必须**同容量**比较：
  · 固态：capGB 相同才算同类
  · 内存：capGB 相同
  · 显卡：vramGB + 型号都相同
  · CPU：型号完全相同（含后缀）

## 处理

① 撤销 priceSuspect 标记的条目（恢复到 priceSuspect 的原值）
② 重新按「同型号 + 同容量」比对
"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

d = json.load(io.open(P, encoding="utf-8"))

# ① 撤销错误修正
reverted = 0
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        if x.get("priceSuspect") is not None:
            orig = x["priceSuspect"]
            print("  撤销：%-36s ¥%s → ¥%s"
                  % ((x.get("name") or "")[:34], x.get("price"), orig))
            x["price"] = orig
            x.pop("priceSuspect", None)
            x.pop("priceFixedTo", None)
            reverted += 1
print("撤销 %d 条" % reverted)

# ② 按「同型号 + 同容量」重新检查
print()
print("=" * 72)
print("按「同型号 + 同容量」重新检查价格异常")
print("=" * 72)
CAP_FIELD = {"ssd": "capGB", "ram": "capGB", "gpu": "vramGB"}
suspicious = []

for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    cf = CAP_FIELD.get(k)
    groups = {}
    for x in items:
        s = re.sub(r"[（(][^）)]*[）)]", " ", str(x.get("name") or ""))
        ms = re.findall(r"[A-Za-z]{1,6}[\s\-]?\d{3,5}[A-Za-z]{0,4}", s)
        fp = " ".join(m.upper().replace(" ", "") for m in ms)
        if not fp:
            continue
        cap = x.get(cf) if cf else None
        groups.setdefault((fp, cap), []).append(x)

    for (fp, cap), xs in groups.items():
        if len(xs) < 2:
            continue
        ps = sorted(y.get("price") or 0 for y in xs)
        if ps[0] <= 0 or ps[-1] / max(ps[0], 1) < 5:
            continue
        # 同型号同容量还差 5 倍 → 真的可疑，但只标记不改
        for y in xs:
            suspicious.append((k, y.get("name"), y.get("price"), cap,
                               ps[0], ps[-1]))
            y["priceWarn"] = "同型号同容量价差 %.0f 倍" % (ps[-1] / max(ps[0], 1))

if suspicious:
    for k, nm, p, cap, lo, hi in suspicious[:10]:
        print("  ⚠️ [%s] %-32s ¥%s (同类 ¥%.0f~¥%.0f, 容量=%s)"
              % (k, (nm or "")[:30], p, lo, hi, cap))
    print("  → 只标记 priceWarn，不擅自改价")
else:
    print("  ✓ 无可疑价格")

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))
print()
print("已写回")
