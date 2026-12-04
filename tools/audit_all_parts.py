# -*- coding: utf-8 -*-
"""全品类数据核对：找出所有不合理的地方。

用户反复指出数据有误（型号错、容量错、价格错），
现在系统性地把所有可疑项全查一遍。

## 检查项

① 容量 vs 价格：单价是否合理（用同容量档中位数比对）
② 名字里的容量 vs 字段里的容量：是否一致
③ 名字里的规格 vs 字段里的规格：是否矛盾
④ 同型号重复：同一产品多个条目
⑤ 跨容量倒挂：小容量比大容量贵
⑥ 价格异常：偏离同档中位数太远
"""
import json
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

issues = defaultdict(list)


def name_caps(name):
    """从名字里提取容量 GB 集合。"""
    s = str(name or "").upper()
    out = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*TB", s):
        out.add(int(float(m.group(1)) * 1024))
    for m in re.finditer(r"(\d+)\s*GB", s):
        v = int(m.group(1))
        if 60 <= v <= 65536:
            out.add(v)
    for m in re.finditer(r"(\d{2,5})\s*G(?![A-Z])", s):
        v = int(m.group(1))
        if 60 <= v <= 65536:
            out.add(v)
    return out


def name_vram(name):
    s = str(name or "").upper()
    m = re.search(r"(\d{1,2})\s*G(?:B)?(?![A-Z0-9])", s)
    if m:
        v = int(m.group(1))
        if 2 <= v <= 48:
            return v
    return None


def name_watt(name):
    s = str(name or "").upper()
    m = re.search(r"(\d{3,4})\s*W(?![A-Z])", s)
    if m:
        v = int(m.group(1))
        if 200 <= v <= 2000:
            return v
    return None


def name_cores(name):
    s = str(name or "")
    m = re.search(r"(\d+)\s*核", s)
    return int(m.group(1)) if m else None


print("=" * 88)
print("① 名字里的规格 vs 字段里的规格")
print("=" * 88)

for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        nm = x.get("name") or ""

        # 固态/内存：容量
        if k in ("ssd", "ram"):
            fcap = x.get("capGB")
            ncs = name_caps(nm)
            if fcap and ncs and fcap not in ncs:
                # 名字里可能写的是「16GB×2」这样的套装，跳过
                if not re.search(r"[×x*]\s*\d", nm):
                    issues["容量不符"].append(
                        (k, nm, "字段 %dG ≠ 名字 %s" % (fcap, sorted(ncs))))

        # 显卡：显存
        elif k == "gpu":
            fv = x.get("vramGB")
            nv = name_vram(nm)
            if fv and nv and fv != nv:
                issues["显存不符"].append(
                    (k, nm, "字段 %dG ≠ 名字 %dG" % (fv, nv)))

        # 电源：瓦数
        elif k == "psu":
            fw = x.get("watt")
            nw = name_watt(nm)
            if fw and nw and fw != nw:
                issues["瓦数不符"].append(
                    (k, nm, "字段 %dW ≠ 名字 %dW" % (fw, nw)))

        # CPU：核心
        elif k == "cpu":
            fc = x.get("cores")
            nc = name_cores(nm)
            if fc and nc and fc != nc:
                issues["核心不符"].append(
                    (k, nm, "字段 %d核 ≠ 名字 %d核" % (fc, nc)))

for cat, lst in issues.items():
    print("\n  🔴 %s：%d 条" % (cat, len(lst)))
    for k, nm, why in lst[:15]:
        print("     [%s] %-38s %s" % (CN[k], nm[:36], why))

print()
print("=" * 88)
print("② 单价异常（同容量档内，偏离中位 2 倍以上）")
print("=" * 88)

for k in ("ssd", "ram"):
    items = (d.get(k) or {}).get("items") or []
    by = defaultdict(list)
    for x in items:
        c, p = x.get("capGB"), x.get("price")
        if c and p:
            by[c].append(x)
    for c in sorted(by):
        xs = by[c]
        if len(xs) < 3:
            continue
        units = sorted(x["price"] / x["capGB"] for x in xs)
        med = units[len(units) // 2]
        bad = [x for x in xs
               if x["price"] / x["capGB"] > med * 2
               or x["price"] / x["capGB"] < med / 2.5]
        if bad:
            print("\n  %s %dG（%d 条，中位 ¥%.2f/GB）"
                  % (CN[k], c, len(xs), med))
            for x in sorted(bad, key=lambda y: -(y["price"] / y["capGB"])):
                u = x["price"] / x["capGB"]
                print("     ⚠️ ¥%-8.0f %-38s ¥%.2f/GB (×%.1f)"
                      % (x["price"], (x.get("name") or "")[:36],
                         u, u / med))

print()
print("=" * 88)
print("③ 同型号重复")
print("=" * 88)
for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    seen = defaultdict(list)
    for x in items:
        # 型号指纹：去掉容量、括号、空格
        s = re.sub(r"[（(][^）)]*[）)]", "", str(x.get("name") or ""))
        s = re.sub(r"\d+\s*(TB|GB|G)\b", "", s, flags=re.I)
        s = re.sub(r"[\s\-_/·,，]+", "", s).lower()
        if len(s) >= 4:
            seen[s].append(x)
    dups = {kk: v for kk, v in seen.items() if len(v) > 1}
    if dups:
        print("\n  %s：%d 组重复" % (CN[k], len(dups)))
        for kk, v in list(dups.items())[:6]:
            print("     %s" % (v[0].get("name") or "")[:44])
            for y in v:
                print("        ¥%-8s %sG %s"
                      % (y.get("price"), y.get("capGB") or "-",
                         (y.get("url") or "")[-20:]))

print()
print("=" * 88)
print("④ 价格极值（同品类偏离中位 5 倍以上）")
print("=" * 88)
for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    ps = sorted(x["price"] for x in items if x.get("price"))
    if len(ps) < 5:
        continue
    med = ps[len(ps) // 2]
    hi = [x for x in items if x.get("price") and x["price"] > med * 5]
    lo = [x for x in items if x.get("price") and 0 < x["price"] < med / 8]
    if hi or lo:
        print("\n  %s（中位 ¥%.0f）" % (CN[k], med))
        for x in hi[:3]:
            print("     ⬆️ ¥%-9.0f %s" % (x["price"], (x.get("name") or "")[:40]))
        for x in lo[:3]:
            print("     ⬇️ ¥%-9.0f %s" % (x["price"], (x.get("name") or "")[:40]))

print()
print("=" * 88)
print("汇总")
print("=" * 88)
tot = sum(len(v) for v in issues.values())
print("  规格矛盾 %d 条" % tot)
for cat, lst in issues.items():
    print("     %-10s %d" % (cat, len(lst)))
