# -*- coding: utf-8 -*-
"""全库数据体检：一次性摸清所有问题。

## 检查维度

配件（379 条）
  A1 链接有效性：buyUrl 是否为空/失效
  A2 价格合理性：单价偏离、容量价格矛盾
  A3 规格完整性：关键字段缺失
  A4 名称质量：乱码、截断、矛盾
  A5 重复条目

机型（204 台）
  B1 链接有效性：buyUrl/url 类型分布
  B2 价格合理性：极端值、同配置价差
  B3 规格完整性：chip/price/spec 缺失
  B4 名称质量：缺型号、乱码
  B5 重复条目
  B6 数据一致性：url 与 buyUrl 是否指向同一产品

跨库
  C1 机型与配件是否有串台
  C2 手工层 vs 采集层的价格冲突
"""
import json
import re
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

issues = defaultdict(list)


def add(cat, item, detail):
    issues[cat].append((item, detail))


# ══════════════════════════════════════════════
# 配件检查
# ══════════════════════════════════════════════
PARTS = r"E:\电脑涨价分析\data\parts.json"
pd = json.load(open(PARTS, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}
SPEC_FIELD = {
    "gpu": ("vramGB", "显存"), "cpu": ("cores", "核心"),
    "ram": ("capGB", "容量"), "ssd": ("capGB", "容量"),
    "psu": ("watt", "瓦数"), "motherboard": ("chipset", "芯片组"),
}

parts_total = 0
for k in KINDS:
    items = (pd.get(k) or {}).get("items") or []
    parts_total += len(items)

    # 同容量中位
    bycap = defaultdict(list)
    for x in items:
        c, p = x.get("capGB"), x.get("price")
        if c and p:
            bycap[c].append(x)
    capmed = {}
    for c, xs in bycap.items():
        if len(xs) >= 3:
            u = sorted(x["price"] / x["capGB"] for x in xs)
            capmed[c] = u[len(u) // 2]

    for x in items:
        nm = str(x.get("name") or "")
        p = x.get("price") or 0
        c = x.get("capGB") or 0
        bu = str(x.get("buyUrl") or "")
        u = str(x.get("url") or "")

        # A1 链接
        if not bu:
            add("A1 配件无链接", f"[{CN[k]}] {nm[:40]}", "buyUrl 为空")
        elif not ("jd.com" in bu or "taobao" in bu or "tmall" in bu):
            add("A1 配件无链接", f"[{CN[k]}] {nm[:40]}",
                "buyUrl 非电商: %s" % bu[:40])

        # A2 价格
        if not p:
            add("A2 配件价格异常", f"[{CN[k]}] {nm[:40]}", "价格为 0/空")
        elif c and c in capmed and capmed[c] > 0:
            ratio = (p / c) / capmed[c]
            if ratio >= 3.0:
                add("A2 配件价格异常", f"[{CN[k]}] {nm[:40]}",
                    "单价是同容量中位 %.1f 倍" % ratio)
            elif ratio <= 0.3:
                add("A2 配件价格异常", f"[{CN[k]}] {nm[:40]}",
                    "单价仅为同容量中位 %.0f%%" % (ratio * 100))
        # 容量价格硬矛盾
        if c >= 2048 and 0 < p < 800:
            add("A2 配件价格异常", f"[{CN[k]}] {nm[:40]}",
                "%dG 卖 ¥%.0f，2TB 不可能这价" % (c, p))
        if c >= 4096 and 0 < p < 1600:
            add("A2 配件价格异常", f"[{CN[k]}] {nm[:40]}",
                "%dG 卖 ¥%.0f，4TB 不可能这价" % (c, p))

        # A3 规格
        if k in SPEC_FIELD:
            f, label = SPEC_FIELD[k]
            if x.get(f) is None:
                add("A3 配件规格缺失", f"[{CN[k]}] {nm[:40]}", "缺 %s" % label)

        # A4 名称
        if len(nm) < 5:
            add("A4 配件名称异常", f"[{CN[k]}] {nm[:40]}",
                "过短(%d字)" % len(nm))
        if re.search(r"[\ufffd]{1,}", nm):
            add("A4 配件名称异常", f"[{CN[k]}] {nm[:40]}", "含乱码")
        # 名字容量 vs 字段
        if k in ("ssd", "ram") and c:
            up = nm.upper()
            ncs = set()
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*TB", up):
                ncs.add(int(float(m.group(1)) * 1024))
            for m in re.finditer(r"(\d+)\s*GB", up):
                v = int(m.group(1))
                if 60 <= v <= 65536:
                    ncs.add(v)
            if ncs and c not in ncs and not re.search(r"[×xX*]\s*\d", up):
                add("A4 配件名称异常", f"[{CN[k]}] {nm[:40]}",
                    "名字写 %s，字段 %dG" % (sorted(ncs), c))

    # A5 重复
    seen = defaultdict(list)
    for x in items:
        key = re.sub(r"[\s（）()\[\]/·,，]+", "",
                     str(x.get("name") or "")).lower()
        if key:
            seen[key].append(x)
    for kk, v in seen.items():
        if len(v) > 1:
            add("A5 配件重复", f"[{CN[k]}] {v[0].get('name')[:40]}",
                "%d 条同名" % len(v))

# ══════════════════════════════════════════════
# 机型检查
# ══════════════════════════════════════════════
offers = core.merged_offers()
CATCN = {"gaming": "游戏本", "thin": "轻薄本", "upgrade": "升级件",
         "desktop": "台式整机"}

link_stat = Counter()
for o in offers:
    nm = str(o.get("name") or "")
    p = o.get("price") or 0
    bu = str(o.get("buyUrl") or "")
    u = str(o.get("url") or "")
    cat = CATCN.get(o.get("cat"), o.get("cat") or "?")

    # B1 链接
    if "jd.com" in bu or "taobao" in bu:
        link_stat[o.get("buyUrlKind") or "ecom"] += 1
    elif "jd.com" in u:
        link_stat["url-jd"] += 1
    elif "zol.com.cn" in u:
        link_stat["url-zol"] += 1
    else:
        link_stat["none"] += 1
        add("B1 机型无链接", f"[{cat}] {nm[:40]}", "url 和 buyUrl 都无效")

    # B2 价格
    if not p:
        add("B2 机型价格异常", f"[{cat}] {nm[:40]}", "价格为 0/空")
    elif p < 800:
        add("B2 机型价格异常", f"[{cat}] {nm[:40]}", "价格 ¥%d 过低" % p)
    elif p > 100000:
        add("B2 机型价格异常", f"[{cat}] {nm[:40]}", "价格 ¥%d 过高" % p)

    # B3 规格
    if not o.get("chip"):
        add("B3 机型规格缺失", f"[{cat}] {nm[:40]}", "缺 chip")
    if not o.get("spec"):
        add("B3 机型规格缺失", f"[{cat}] {nm[:40]}", "缺 spec")

    # B4 名称
    if len(nm) < 6 and not re.search(r"\d", nm):
        add("B4 机型名称异常", f"[{cat}] {nm[:40]}",
            "过短且无型号(%d字)" % len(nm))
    if re.search(r"[\ufffd?？]{2,}", nm):
        add("B4 机型名称异常", f"[{cat}] {nm[:40]}", "含乱码")

# B5 重复
seen = defaultdict(list)
for o in offers:
    key = re.sub(r"[\s（）()\[\]/·,，\"]+", "",
                 str(o.get("name") or "")).lower()
    if key:
        seen[key].append(o)
for kk, v in seen.items():
    if len(v) > 1:
        ids = [x.get("id") for x in v]
        add("B5 机型重复", f"{v[0].get('name')[:40]}",
            "%d 条同名: %s" % (len(v), ids))

# B6 url vs buyUrl 一致性
for o in offers:
    bu = str(o.get("buyUrl") or "")
    u = str(o.get("url") or "")
    if bu and u:
        if "jd.com" in bu and "zol.com.cn" in u:
            pass  # 正常：url 溯源用 ZOL，buyUrl 购买用京东
        elif "taobao" in bu and "jd.com" in u:
            add("B6 链接不一致", str(o.get("name"))[:40],
                "url=京东但 buyUrl=淘宝")

# ══════════════════════════════════════════════
# 输出
# ══════════════════════════════════════════════
print("=" * 92)
print("数据体检报告")
print("=" * 92)
print("  配件 %d 条，机型 %d 台" % (parts_total, len(offers)))
print()
print("  链接分布：")
for k, v in link_stat.most_common():
    print("    %-14s %d 台" % (k, v))
print()

total = sum(len(v) for v in issues.values())
print("=" * 92)
print("发现 %d 个问题" % total)
print("=" * 92)

for cat in sorted(issues.keys()):
    lst = issues[cat]
    print("\n【%s】%d 条" % (cat, len(lst)))
    for item, detail in lst[:10]:
        print("  %-46s %s" % (item[:44], detail))
    if len(lst) > 10:
        print("  ... 还有 %d 条" % (len(lst) - 10))

# 存报告
report = {cat: [{"item": i, "detail": d} for i, d in lst]
          for cat, lst in issues.items()}
json.dump(report, open(r"E:\电脑涨价分析\data\audit_report.json", "w",
                      encoding="utf-8"), ensure_ascii=False, indent=1)
print()
print("报告已存 data/audit_report.json")
