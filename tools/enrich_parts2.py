# -*- coding: utf-8 -*-
"""第二次补数据：修解析漏洞。

## 第一次的问题

    CPU：i5-10400F / i5-12400F / i3-12100 都没解析出核心数
         —— 我的表用 "i5-12400" 作 key，但名字是「Intel 酷睿 i5 12400F」（空格，不是横线）
    内存：「金百达银爵 8G DDR4 3600」没解析出 capacity
         —— 正则要 "8GB"，名字写的是 "8G"
    固态：PCIe 代数全 None
         —— 名字里确实没写，这个补不了（留空是对的）
    电源：瓦数大多 None
         —— 「海韵SPX750」的 750 就是瓦数，但我要求「750W」才认
"""
import io
import json
import re
import shutil

P = r"E:\电脑涨价分析\data\parts.json"

# ── CPU 型号 → 核心/线程（覆盖 Intel 10-14 代 + AMD 主流）──
CPU_CORES = {
    # Intel 10 代
    "10400": (6, 12), "10100": (4, 8), "10700": (8, 16), "10900": (10, 20),
    # Intel 11 代
    "11400": (6, 12), "11600": (6, 12), "11700": (8, 16), "11900": (8, 16),
    # Intel 12 代
    "12100": (4, 8), "12400": (6, 12), "12500": (6, 12),
    "12600": (10, 16), "12700": (12, 20), "12900": (16, 24),
    # Intel 13 代
    "13100": (4, 8), "13400": (10, 16), "13500": (14, 20),
    "13600": (14, 20), "13700": (16, 24), "13900": (24, 32),
    # Intel 14 代
    "14100": (4, 8), "14400": (10, 16), "14500": (14, 20),
    "14600": (14, 20), "14700": (20, 28), "14900": (24, 32),
    # AMD AM4
    "3600": (6, 12), "3700": (8, 16), "3800": (8, 16),
    "5600": (6, 12), "5700": (8, 16), "5800": (8, 16),
    "5900": (12, 24), "5950": (16, 32),
    # AMD AM5
    "7500": (6, 12), "7600": (6, 12), "7700": (8, 16),
    "7800": (8, 16), "7900": (12, 24), "7950": (16, 32),
    "9600": (6, 12), "9700": (8, 16), "9800": (8, 16),
    "9900": (12, 24), "9950": (16, 32),
}


def parse_cpu2(name):
    out = {}
    # 提取 4-5 位数字型号（i5 10400F → 10400 / R7 7500F → 7500）
    nums = re.findall(r"\b(\d{4,5})\b", name)
    for n in nums:
        for k, v in CPU_CORES.items():
            if n.startswith(k) or k.startswith(n):
                out["cores"], out["threads"] = v
                out["model"] = k
                break
        if "cores" in out:
            break
    if re.search(r"intel|酷睿|core", name, re.I):
        out["vendor"] = "Intel"
    elif re.search(r"ryzen|amd|锐龙", name, re.I):
        out["vendor"] = "AMD"
    return out


def parse_ram2(name):
    out = {}
    # 「16GB（2×8GB）」优先
    m = re.search(r"(\d+)\s*GB?\s*[（(]\s*(\d+)\s*[×xX*]\s*(\d+)\s*G", name)
    if m:
        out["capGB"] = int(m.group(1))
        out["sticks"] = int(m.group(2))
    else:
        # 取第一个容量（8G / 16GB / 4GB）
        m = re.search(r"(\d+)\s*GB?\b", name, re.I)
        if m:
            v = int(m.group(1))
            if 2 <= v <= 256:
                out["capGB"] = v
        # ×2 写法
        m2 = re.search(r"[×xX*]\s*(\d+)\s*G", name)
        if m2:
            out["sticks"] = int(m2.group(1))
    if re.search(r"DDR5", name, re.I):
        out["gen"] = "DDR5"
    elif re.search(r"DDR4", name, re.I):
        out["gen"] = "DDR4"
    elif re.search(r"DDR3", name, re.I):
        out["gen"] = "DDR3"
    # 频率：4 位数字 2000-9000
    for m3 in re.finditer(r"\b(\d{4})\b", name):
        f = int(m3.group(1))
        if 2000 <= f <= 9000:
            out["mhz"] = f
            break
    return out


def parse_ssd2(name):
    out = {}
    m = re.search(r"(\d+)\s*TB", name, re.I)
    if m:
        out["capGB"] = int(m.group(1)) * 1024
    else:
        m = re.search(r"(\d+)\s*G", name, re.I)
        if m:
            v = int(m.group(1))
            if 60 <= v <= 8192:
                out["capGB"] = v
    if re.search(r"PCIe\s*5|Gen5|GEN5", name, re.I):
        out["pcie"] = 5
    elif re.search(r"PCIe\s*4|Gen4|GEN4", name, re.I):
        out["pcie"] = 4
    elif re.search(r"PCIe\s*3|Gen3|GEN3", name, re.I):
        out["pcie"] = 3
    if re.search(r"NVMe|M\.2", name, re.I):
        out["form"] = "M.2"
    elif re.search(r"SATA", name, re.I):
        out["form"] = "SATA"
    return out


def parse_psu2(name):
    out = {}
    # 「750W」优先
    m = re.search(r"(\d{3,4})\s*W\b", name, re.I)
    if m:
        out["watt"] = int(m.group(1))
    else:
        # 「海韵SPX750」「鑫谷全模750」「航嘉WD500K」—— 末尾 3 位数就是瓦数
        m2 = re.search(r"(?:SPX|WD|GP|GM|GN|NE|PRIME|FOCUS)?\s*(\d{3,4})(?:K|G|Evo|金牌|铜牌)?\s*$",
                       name)
        if m2:
            v = int(m2.group(1))
            if 300 <= v <= 1600:
                out["watt"] = v
    if re.search(r"金牌|Gold|80PLUS\s*Gold", name, re.I):
        out["cert"] = "金牌"
    elif re.search(r"银牌|Silver", name, re.I):
        out["cert"] = "银牌"
    elif re.search(r"铜牌|Bronze", name, re.I):
        out["cert"] = "铜牌"
    elif re.search(r"白牌|80PLUS", name, re.I):
        out["cert"] = "白牌"
    if re.search(r"全模|模组|模组化", name):
        out["modular"] = "全模组"
    return out


PARSERS = {
    "cpu": parse_cpu2,
    "ram": parse_ram2,
    "ssd": parse_ssd2,
    "storage": parse_ssd2,
    "psu": parse_psu2,
}


def main():
    shutil.copy2(P, P + ".bak2")
    d = json.load(io.open(P, encoding="utf-8"))
    total = 0
    for kind, fn in PARSERS.items():
        items = (d.get(kind) or {}).get("items") or []
        added = 0
        for x in items:
            nm = x.get("name") or ""
            try:
                extra = fn(nm)
            except Exception:
                extra = {}
            for k, v in extra.items():
                if x.get(k) is None:      # 只补空值
                    x[k] = v
                    added += 1
        total += added
        got = sum(1 for x in items
                  if any(x.get(k) is not None
                         for k in ("cores", "capGB", "watt", "pcie")))
        print("  %-12s %2d 条，其中 %2d 条有关键字段（+%d）"
              % (kind, len(items), got, added))
    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("第二轮共新增 %d 个字段值" % total)


if __name__ == "__main__":
    main()
