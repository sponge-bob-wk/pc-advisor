# -*- coding: utf-8 -*-
"""价格合理性校验：找出明显不合理的报价。

## 现象

内存每 GB 单价差异过大：
    8G   ¥18 ~ ¥125/GB   （差 7 倍）
    16G  ¥17 ~ ¥112/GB   （差 6.5 倍）
    32G  ¥42 ~ ¥131/GB

同容量档内本不该差这么多。说明有些价格抓错了
（可能是套装价、系列价，或者 ZOL 页面数据本身有问题）。

## 判据

同容量档内，单价偏离**中位数 2.5 倍以上**的标记出来。

不自动改 —— 因为无法确定哪个是对的。
只标记 priceSuspect，让人看到。

## 特别检查：容量与价格倒挂

8G 比 32G 还贵的，肯定是错的（除非是特殊型号）。
"""
import io
import json
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(io.open(P, encoding="utf-8"))

print("=" * 76)
print("① 内存：容量与价格倒挂（小容量比大容量贵）")
print("=" * 76)
ram = (d.get("ram") or {}).get("items") or []

# 按每GB单价排序，看容量和单价是否反向
rows = []
for x in ram:
    g, p = x.get("capGB"), x.get("price")
    if g and p:
        rows.append((g, p, p / g, x.get("name"), x))

rows.sort()  # 按容量排

inverted = []
for i in range(len(rows) - 1):
    g1, p1, u1, n1, x1 = rows[i]
    g2, p2, u2, n2, x2 = rows[i + 1]
    if g1 < g2 and p1 > p2 * 1.2:
        inverted.append((g1, p1, n1, g2, p2, n2))

if inverted:
    print("  🔴 %d 组倒挂：" % len(inverted))
    for g1, p1, n1, g2, p2, n2 in inverted[:8]:
        print("     %dG ¥%-8.0f %s" % (g1, p1, (n1 or "")[:24]))
        print("     %dG ¥%-8.0f %s  ← 更大容量反而更便宜" % (g2, p2, (n2 or "")[:24]))
        print()
else:
    print("  ✓ 无倒挂")

print()
print("=" * 76)
print("② 同容量档内单价离群")
print("=" * 76)
by = defaultdict(list)
for x in ram:
    g, p = x.get("capGB"), x.get("price")
    if g and p:
        by[g].append((p / g, p, x.get("name"), x))

marked = 0
for g in sorted(by):
    rs = sorted(by[g], key=lambda y: y[0])
    if len(rs) < 3:
        continue
    unit = [r[0] for r in rs]
    med = unit[len(unit) // 2]
    print("\n  %dG（%d 条）中位 ¥%.0f/GB" % (g, len(rs), med))
    for u, p, nm, x in rs:
        ratio = u / med if med else 0
        if ratio >= 2.0 or (0 < ratio <= 0.45):
            x["priceSuspect"] = "单价¥%.0f/GB 偏离中位%.1f倍" % (u, ratio)
            marked += 1
            print("    ⚠️ ¥%-8.0f ¥%-6.0f/GB ×%.1f  %s"
                  % (p, u, ratio, (nm or "")[:30]))

print()
print("=" * 76)
print("③ 固态：同样的检查")
print("=" * 76)
ssd = (d.get("ssd") or {}).get("items") or []
by2 = defaultdict(list)
for x in ssd:
    g, p = x.get("capGB"), x.get("price")
    if g and p:
        by2[g].append((p / g, p, x.get("name"), x))

for g in sorted(by2):
    rs = sorted(by2[g], key=lambda y: y[0])
    if len(rs) < 3:
        continue
    unit = [r[0] for r in rs]
    med = unit[len(unit) // 2]
    out = [(u, p, nm, x) for u, p, nm, x in rs
           if u / med >= 2.0 or u / med <= 0.45]
    if out:
        print("\n  %dG（%d 条）中位 ¥%.2f/GB，离群 %d 条"
              % (g, len(rs), med, len(out)))
        for u, p, nm, x in out[:4]:
            x["priceSuspect"] = "单价¥%.2f/GB 偏离中位%.1f倍" % (u, u / med)
            marked += 1
            print("    ⚠️ ¥%-8.0f ¥%-5.2f/GB  %s" % (p, u, (nm or "")[:30]))

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print()
print("=" * 76)
print("标记 %d 条可能不合理的价格（只标记，不改值）" % marked)
print("=" * 76)
