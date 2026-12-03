# -*- coding: utf-8 -*-
"""第三次补 CPU 数据：修后缀问题。

## 前两次的问题

名字带后缀时提取不到数字：
    「Intel 酷睿 i5 14600KF」  → \b(\d{4,5})\b 匹配失败（14600 后面紧跟 KF）
    「AMD Ryzen 7 9800X3D」    → 同样失败

## 修法

正则改成 `(\d{4,5})`（不要 \b 结尾），再按长度和范围筛。
同时补齐型号表（Ultra 系列、X3D 系列、带 F/KF 后缀的）。
"""
import io
import json
import re
import shutil

P = r"E:\电脑涨价分析\data\parts.json"

CPU_CORES = {
    # Intel 10-14 代（按型号前 5 位）
    "10400": (6, 12), "10100": (4, 8), "10700": (8, 16), "10900": (10, 20),
    "11400": (6, 12), "11600": (6, 12), "11700": (8, 16), "11900": (8, 16),
    "12100": (4, 8), "12400": (6, 12), "12490": (6, 12), "12500": (6, 12),
    "12600": (10, 16), "12700": (12, 20), "12900": (16, 24),
    "13100": (4, 8), "13400": (10, 16), "13490": (10, 16), "13500": (14, 20),
    "13600": (14, 20), "13700": (16, 24), "13790": (16, 24), "13900": (24, 32),
    "14100": (4, 8), "14400": (10, 16), "14490": (10, 16), "14500": (14, 20),
    "14600": (14, 20), "14700": (20, 28), "14900": (24, 32),
    # Intel Ultra（Core Ultra 200 系）
    "225": (10, 10), "230": (10, 10), "235": (14, 14), "245": (20, 20),
    "265": (20, 20), "270": (20, 20), "285": (24, 24),
    # AMD AM4
    "3600": (6, 12), "3700": (8, 16), "3800": (8, 16),
    "5600": (6, 12), "5700": (8, 16), "5800": (8, 16),
    "5900": (12, 24), "5950": (16, 32),
    # AMD AM5
    "7500": (6, 12), "7600": (6, 12), "7700": (8, 16),
    "7800": (8, 16), "7900": (12, 24), "7950": (16, 32),
    "9600": (6, 12), "9700": (8, 16), "9800": (8, 16),
    "9850": (8, 16), "9900": (12, 24), "9950": (16, 32),
}


def parse_cpu3(name):
    out = {}
    # 🔴 关键：不要 \b 结尾 —— 「14600KF」里 14600 后面是字母
    nums = re.findall(r"(\d{4,5})", name)
    for n in nums:
        # 先精确，再前缀
        if n in CPU_CORES:
            out["cores"], out["threads"] = CPU_CORES[n]
            out["model"] = n
            break
        for k in sorted(CPU_CORES, key=len, reverse=True):
            if n.startswith(k):
                out["cores"], out["threads"] = CPU_CORES[k]
                out["model"] = k
                break
        if "cores" in out:
            break
    # Ultra 系列是 3 位数
    if "cores" not in out:
        m = re.search(r"Ultra\s*[579]\s*(\d{3})", name)
        if m and m.group(1) in CPU_CORES:
            out["cores"], out["threads"] = CPU_CORES[m.group(1)]
            out["model"] = m.group(1)

    if re.search(r"intel|酷睿|core\s*ultra", name, re.I):
        out["vendor"] = "Intel"
    elif re.search(r"ryzen|amd|锐龙", name, re.I):
        out["vendor"] = "AMD"
    # 后缀标记
    if re.search(r"X3D", name, re.I):
        out["cache3d"] = True
    if re.search(r"F$|F\b", name) and out.get("vendor") == "Intel":
        out["noIgpu"] = True
    return out


def main():
    shutil.copy2(P, P + ".bak3")
    d = json.load(io.open(P, encoding="utf-8"))
    items = (d.get("cpu") or {}).get("items") or []
    had = sum(1 for x in items if x.get("cores"))
    for x in items:
        nm = x.get("name") or ""
        extra = parse_cpu3(nm)
        for k, v in extra.items():
            if x.get(k) is None:
                x[k] = v
    now = sum(1 for x in items if x.get("cores"))
    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print("CPU 核心数覆盖：%d → %d / %d" % (had, now, len(items)))
    print()
    for x in items:
        print("  %-42s %s核%s线程 %s"
              % ((x.get("name") or "")[:40], x.get("cores") or "?",
                 x.get("threads") or "?", x.get("vendor") or ""))


if __name__ == "__main__":
    main()
