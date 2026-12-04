# -*- coding: utf-8 -*-
"""全库检查：内存的 capGB 是否与「条数×单条容量」一致。

用户观察：「有些写着 2条装 32GB，大概率是 2 条 16GB，商品页印证了」

## 核对逻辑

从名字里解析「N×MG」：
  · 「16GB×2」 → 2 条 16G，总 32G
  · 「2×16GB」 → 同上
  · 「8GB*2」  → 2 条 8G，总 16G

然后检查 capGB 是否等于总数。

## 同时检查

名字里有容量但没写条数的，用 sticks 字段交叉验证。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))

ram = (d.get("ram") or {}).get("items") or []

print("=" * 96)
print("内存容量核对：名字的「N×MG」vs capGB")
print("=" * 96)

bad = []
ok = 0
unknown = 0

for x in ram:
    nm = str(x.get("name") or "")
    cap = x.get("capGB")
    if not cap:
        continue

    # 匹配 16GB×2 / 2×16GB / 8GB*2 / 16Gx2
    pats = [
        r"(\d+)\s*GB?\s*[×xX*]\s*(\d+)",       # 16GB×2
        r"(\d+)\s*[×xX*]\s*(\d+)\s*GB?",       # 2×16GB
    ]

    n_stick = per = None
    for pat in pats:
        m = re.search(pat, nm)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            # 判断哪个是条数：条数通常 ≤ 8
            if a <= 8 and b >= 4:
                n_stick, per = a, b
            elif b <= 8 and a >= 4:
                n_stick, per = b, a
            else:
                continue
            break

    if n_stick is None:
        unknown += 1
        continue

    total = n_stick * per
    if total == cap:
        ok += 1
    else:
        bad.append((nm, cap, n_stick, per, total, x.get("price"), x.get("sticks")))

print("\n  ✓ 正确 %d 条" % ok)
print("  🔴 不符 %d 条" % len(bad))
print("  ⚪ 名字无「N×MG」写法 %d 条" % unknown)

if bad:
    print()
    print("=" * 96)
    print("不符明细")
    print("=" * 96)
    for nm, cap, n, per, total, p, st in bad:
        print("\n  %s" % nm[:70])
        print("     名字: %d 条 × %dG = 总 %dG" % (n, per, total))
        print("     库里: capGB=%s  sticks=%s  ¥%s" % (cap, st, p))
        print("     → 应为 %dG" % total)

print()
print("=" * 96)
print("检查 sticks 字段与名字是否一致")
print("=" * 96)
for x in ram:
    nm = str(x.get("name") or "")
    st = x.get("sticks")
    if not st:
        continue
    # 名字里的条数
    m = re.search(r"[×xX*]\s*(\d+)|(\d+)\s*[×xX*]", nm)
    if m:
        v = int(m.group(1) or m.group(2))
        if v <= 8 and v != st:
            print("  ⚠️ %-46s sticks=%s，名字写 %d 条" % (nm[:44], st, v))
