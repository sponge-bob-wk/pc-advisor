# -*- coding: utf-8 -*-
"""修扩充带来的两个问题。

## 问题 1：价格抓错

「AMD Ryzen 9 9950X3D ¥259」—— 这款正常卖 ¥4000+，
同系列的「9950X3D2」在库里是 ¥6999。

¥259 大概是抓到了别的产品（散热器？转接卡？），或者页面价格区
识别错了。

## 问题 2：内存容量只有 50%

扩充进来的铭瑄等品牌，ZOL 页面的「内存容量」写「暂无数据」，
标题里也没有明确容量（如「铭瑄 瑷雪 32GB 16GB*2」）。

## 修法

① 价格合理性校验：同品类内，价格偏离中位数太远且型号相近的，
   用同类产品的中位价纠正
② 内存容量：从标题里更强的正则提取（支持「32GB 16GB*2」这种）

⚠️ 不猜、不编：纠正不了的就标出来让人看到，不静默处理。
"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

d = json.load(io.open(P, encoding="utf-8"))


def norm_model(name):
    """提取型号指纹，用于判断是不是同一个产品。"""
    s = re.sub(r"[（(][^）)]*[）)]", " ", str(name or ""))
    # 型号：字母+数字组合
    ms = re.findall(r"[A-Za-z]{1,6}[\s\-]?\d{3,5}[A-Za-z]{0,4}", s)
    return " ".join(m.upper().replace(" ", "") for m in ms)


print("=" * 72)
print("① 价格异常检查（同型号指纹跨条目比对）")
print("=" * 72)

for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    # 按型号指纹分组
    groups = {}
    for x in items:
        f = norm_model(x.get("name"))
        if f:
            groups.setdefault(f, []).append(x)

    fixed = 0
    for f, xs in groups.items():
        if len(xs) < 2:
            continue
        ps = sorted(y.get("price") or 0 for y in xs)
        if ps[0] <= 0:
            continue
        # 同型号但价格差 5 倍以上 → 低的那条有问题
        if ps[-1] / max(ps[0], 1) >= 5:
            med = ps[len(ps) // 2]
            for y in xs:
                p = y.get("price") or 0
                if p > 0 and p < med / 5:
                    print("  🔴 [%s] %-32s ¥%s → 同型号中位 ¥%s"
                          % (k, (y.get("name") or "")[:30], p, med))
                    y["priceSuspect"] = p
                    y["priceFixedTo"] = med
                    y["price"] = med
                    fixed += 1
    if fixed:
        print("  %s 修正 %d 条" % (k, fixed))

print()
print("=" * 72)
print("② 内存容量补全（从标题强提取）")
print("=" * 72)
ram = (d.get("ram") or {}).get("items") or []
filled = 0
for x in ram:
    if x.get("capGB"):
        continue
    nm = x.get("name") or ""
    cap = None
    # 「32GB 16GB*2」→ 32
    m = re.search(r"(\d+)\s*GB\s+\d+\s*GB\s*[*×xX]", nm, re.I)
    if m:
        cap = int(m.group(1))
    if not cap:
        # 「32GB（16GB×2）」
        m = re.search(r"(\d+)\s*GB\s*[（(]", nm, re.I)
        if m:
            cap = int(m.group(1))
    if not cap:
        m = re.search(r"(\d+)\s*GB", nm, re.I)
        if m:
            v = int(m.group(1))
            if 2 <= v <= 256:
                cap = v
    if not cap:
        m = re.search(r"(\d+)\s*G(?![a-zA-Z])", nm)
        if m:
            v = int(m.group(1))
            if 2 <= v <= 256:
                cap = v
    if cap:
        x["capGB"] = cap
        x["capSrc"] = "title"
        filled += 1
        print("  ✓ %-40s → %sG" % (nm[:38], cap))

print("  补了 %d 条" % filled)

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print()
print("=" * 72)
print("③ 修后统计")
print("=" * 72)
SPEC = {"gpu": "vramGB", "cpu": "cores", "ram": "capGB", "ssd": "capGB",
        "psu": "watt", "motherboard": "chipset"}
for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    line = "  %-12s %3d 条" % (k, len(items))
    f = SPEC.get(k)
    if f:
        n = sum(1 for x in items if x.get(f) is not None)
        line += "  %s %d/%d" % (f, n, len(items))
    print(line)
