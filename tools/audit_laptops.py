# -*- coding: utf-8 -*-
"""机型数据全面体检：找出所有可疑点。

## 机型字段（18 个）

id / name / cat / spec / price / perf / upgrade / portable / brand
tag / caution / sources / pros / cons / chip / cb23 / hasReview / origin

## 检查项

① 价格异常：同品类极端离群
② 名字与 spec 矛盾：名字写 16G 但 spec 写 32G
③ spec 内部矛盾：如「32G + 1T」但价格为 2000
④ 同型号同配置价差过大
⑤ 品牌名/型号名可疑（乱码、截断、异常字符）
⑥ perf 跑分与 chip 不匹配（同 chip 跑分差异大）
⑦ 缺关键字段
"""
import json
import re
import sys
from collections import defaultdict

sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
sys.stdout.reconfigure(encoding="utf-8")

import core

offers = core.merged_offers()
CATCN = {"game": "游戏本", "thin": "轻薄本", "upgrade": "升级件",
         "desktop": "台式整机"}

print("机型总数 %d" % len(offers))
print()

bycat = defaultdict(list)
for o in offers:
    bycat[o.get("cat") or "?"].append(o)

for cat, xs in bycat.items():
    print("  %-8s %d 台" % (CATCN.get(cat, cat), len(xs)))
print()

issues = defaultdict(list)

for cat, xs in bycat.items():
    prices = sorted(o.get("price") or 0 for o in xs if o.get("price"))
    if not prices:
        continue
    med = prices[len(prices) // 2]

    for o in xs:
        nm = str(o.get("name") or "")
        spec = str(o.get("spec") or "")
        p = o.get("price") or 0
        chip = str(o.get("chip") or "")

        # ① 价格极端
        if p and med:
            if p > med * 5:
                issues["价格极高"].append(
                    (cat, nm, p, "同品类中位 %.0f 倍" % (p / med)))
            elif p < med / 5 and p > 0:
                issues["价格极低"].append(
                    (cat, nm, p, "同品类中位 %.0f%%" % (p / med * 100)))

        # ② 名字 vs spec 内存
        m_spec = re.search(r"(\d+)\s*G\s*\+", spec)
        if m_spec:
            spec_mem = int(m_spec.group(1))
            # 名字里的「16G」「32G」
            nm_mems = [int(x) for x in re.findall(r"(\d+)\s*G(?!\w)", nm)]
            if nm_mems and spec_mem not in nm_mems:
                # 排除屏幕尺寸（14/15/16/17 寸）
                nm_mems2 = [v for v in nm_mems if v not in (13, 14, 15, 16, 17, 18)]
                if nm_mems2 and spec_mem not in nm_mems2:
                    issues["名字规格不符"].append(
                        (cat, nm, p, "名字 %s vs spec %dG"
                         % (nm_mems2, spec_mem)))

        # ③ spec 与价格矛盾
        m_ssd = re.search(r"\+\s*(\d+)\s*([GT])", spec)
        ssd = 0
        if m_ssd:
            v = int(m_ssd.group(1))
            ssd = v * 1024 if m_ssd.group(2) == "T" else v
        if m_spec:
            mem = int(m_spec.group(1))
            if mem >= 32 and ssd >= 1024 and 0 < p < 2500:
                issues["配置价格不符"].append(
                    (cat, nm, p, "32G+1T 却只 ¥%d" % p))

        # ⑤ 名字可疑
        if len(nm) < 5:
            issues["名字过短"].append((cat, nm, p, "长度 %d" % len(nm)))
        if re.search(r"[\ufffd]{1,}|[\?？]{2,}", nm):
            issues["名字乱码"].append((cat, nm, p, "含乱码"))
        if len(nm) > 60:
            issues["名字过长"].append((cat, nm, p, "长度 %d" % len(nm)))

        # ⑦ 缺字段
        missing = []
        for f in ("brand", "chip", "price", "spec"):
            if not o.get(f):
                missing.append(f)
        if missing:
            issues["缺字段"].append((cat, nm, p, "缺 " + "/".join(missing)))

# ④ 同型号同配置价差
def model_key(o):
    s = re.sub(r"[（(][^）)]*[）)]", "", str(o.get("name") or ""))
    s = re.sub(r"[/\d]+\s*[GT]/?", "", s)
    return re.sub(r"\s+", "", s)


groups = defaultdict(list)
for o in offers:
    if o.get("cat") == "upgrade":
        continue
    groups[(model_key(o), str(o.get("spec") or ""))].append(o)

for (mk, spec), xs in groups.items():
    ps = [x.get("price") or 0 for x in xs if x.get("price")]
    if len(xs) >= 2 and ps:
        lo, hi = min(ps), max(ps)
        if lo > 0 and hi / lo >= 1.5:
            for o in xs:
                issues["同配置价差"].append(
                    (o.get("cat"), o.get("name"), o.get("price") or 0,
                     "同配置 ¥%.0f~%.0f 差 %.1f 倍" % (lo, hi, hi / lo)))

# ⑥ 同 chip 跑分差异
chip_perf = defaultdict(list)
for o in offers:
    ch = str(o.get("chip") or "").strip()
    pf = o.get("perf")
    if ch and pf:
        chip_perf[ch].append((pf, o.get("name"), o.get("price")))

for ch, lst in chip_perf.items():
    if len(lst) < 2:
        continue
    pfs = sorted(x[0] for x in lst)
    if pfs[-1] / max(pfs[0], 1) >= 1.8:
        for pf, nm, p in lst:
            issues["跑分异常"].append(
                (ch, nm, p, "同芯片跑分 %.0f~%.0f" % (pfs[0], pfs[-1])))

print("=" * 88)
print("检查结果")
print("=" * 88)
total = 0
for cat, lst in sorted(issues.items(), key=lambda kv: -len(kv[1])):
    total += len(lst)
    print("\n【%s】%d 条" % (cat, len(lst)))
    for c, nm, p, why in lst[:8]:
        print("  [%s] %-42s ¥%-8.0f %s"
              % (CATCN.get(c, c), (nm or "")[:40], p or 0, why))
    if len(lst) > 8:
        print("  ... 还有 %d 条" % (len(lst) - 8))

print()
print("=" * 88)
print("合计 %d 个可疑点" % total)
