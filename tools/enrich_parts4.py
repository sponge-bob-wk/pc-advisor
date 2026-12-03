# -*- coding: utf-8 -*-
"""第四次补数据：电源瓦数（名字里的数字格式太杂）。

## 没瓦数的 21 个电源，名字里其实都有，只是格式不同

    航嘉WD750K全模组          → 750
    长城G7 GW-ATX750BL14cm    → 750（夹在中间）
    华硕ROG-LOKI-850P-SFX     → 850
    技嘉猎鹰白金 850PG5        → 850
    海盗船AX1600i钛金          → 1600
    利民TR-KG750-WATX3.1      → 750
    微星MAG A750GL PCIE5      → 750（A750GL）

## 判据

在名字里找 3-4 位数字，落在 300-1600 之间，且**不是**
  · PCIe 代数（3.1 / 4.0 / 5.0）
  · 型号后缀里的其他数字（如 ATX750BL 里的 750 是对的）

优先取「紧跟 W/瓦/电源」或「以它开头的型号段」。
"""
import io
import json
import re
import shutil

P = r"E:\电脑涨价分析\data\parts.json"


def parse_watt(name):
    nm = str(name or "")

    # ① 明确的「750W」「650 W」
    m = re.search(r"(\d{3,4})\s*W\b", nm, re.I)
    if m:
        v = int(m.group(1))
        if 300 <= v <= 1600:
            return v

    # ② 排除 PCIe 版本号（3.1 / 4.0 / 5.0 / ATX3.1）后再找
    cleaned = re.sub(r"(?:PCIe|ATX)\s*\d(?:\.\d)?", " ", nm, flags=re.I)
    cleaned = re.sub(r"\d\.\d", " ", cleaned)

    # ③ 型号里的瓦数：750K / 850P / A750GL / AX850P / 850PG5 / GN650
    patterns = [
        r"(\d{3,4})(?:K|P|G|GL|PG\d?|i)?\b",   # 750K / 850P / 750GL
        r"[A-Z](\d{3,4})",                      # A750GL / AX1600
        r"WD(\d{3,4})",                         # WD750 / WD650
        r"GN(\d{3,4})",                         # GN650
    ]
    for pat in patterns:
        for m2 in re.finditer(pat, cleaned, re.I):
            v = int(m2.group(1))
            if 300 <= v <= 1600:
                return v
    return None


def main():
    shutil.copy2(P, P + ".bak4")
    d = json.load(io.open(P, encoding="utf-8"))
    items = (d.get("psu") or {}).get("items") or []
    had = sum(1 for x in items if x.get("watt"))
    fixed = []
    for x in items:
        if x.get("watt") is not None:
            continue
        w = parse_watt(x.get("name"))
        if w:
            x["watt"] = w
            fixed.append((x.get("name"), w))
    now = sum(1 for x in items if x.get("watt"))
    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print("电源瓦数覆盖：%d → %d / %d" % (had, now, len(items)))
    print()
    print("本轮补上的：")
    for nm, w in fixed:
        print("  %-44s → %sW" % ((nm or "")[:42], w))
    print()
    print("仍缺的：")
    for x in items:
        if x.get("watt") is None:
            print("  %s" % (x.get("name") or "")[:52])


if __name__ == "__main__":
    main()
