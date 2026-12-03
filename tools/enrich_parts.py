# -*- coding: utf-8 -*-
"""补齐配件数据的关键结构化字段。

## 现状

data/parts.json 里 9 类配件共 390 条，**每条只有 3 个字段**：

    {"name": "...", "price": 7299.0, "url": "..."}

没有任何规格数据。后果：

  · 显卡：分不清 8G / 16G 显存 → 用户说「显卡强一点」只能换来同规格的壳
  · CPU：看不出核心数/频率 → 无法判断「强多少」
  · 内存：看不出 DDR4/DDR5、单条还是套条
  · 固态：看不出容量、PCIe 代数
  · 电源：看不出瓦数（配高端显卡会带不动）

## 用户说得对

「显存大了确实强」—— 显存是显卡档位的核心指标之一，
所以必须把数据补齐，而不是靠代码从名字里猜。

## 做法

从商品名解析出结构化字段，写回 parts.json。
原则：
  · **只解析名字里明确写了的**，解析不出就留空（不猜）
  · 保留原字段不变，只新增
  · 写回前备份
"""
import io
import json
import os
import re
import shutil

P = r"E:\电脑涨价分析\data\parts.json"

# ── 解析规则 ──────────────────────────────────────────────────────

# 显卡显存：官方规格表（型号 → 标准显存）
GPU_VRAM = {
    "5090": 32, "5080": 16, "5070 Ti": 16, "5070": 12,
    "5060 Ti": 8, "5060": 8, "5050": 8,
    "4090": 24, "4080": 16, "4070 Ti": 12, "4070": 12,
    "4060 Ti": 8, "4060": 8,
    "3090": 24, "3080": 10, "3070": 8, "3060 Ti": 8, "3060": 12, "3050": 8,
    "9070 XT": 16, "9070": 12, "9060 XT": 8,
    "7900 XTX": 24, "7900 XT": 20, "7800 XT": 16, "7700 XT": 12, "7600": 8,
    "6900 XT": 16, "6800 XT": 16, "6800": 16, "6700 XT": 12,
    "6600 XT": 8, "6600": 8, "6500 XT": 4,
    "6000 Ada": 48,
}

# 显卡品牌/系列 → 厂商
GPU_VENDOR = [
    ("rtx", "NVIDIA"), ("gtx", "NVIDIA"), ("geforce", "NVIDIA"),
    ("nvidia", "NVIDIA"), ("quadro", "NVIDIA"),
    ("rx ", "AMD"), ("radeon", "AMD"), ("amd", "AMD"),
    ("arc ", "Intel"), ("intel", "Intel"),
]

# CPU：核心数 / 线程数 / 频率
CPU_TIER = {
    # Intel 12-14 代
    "i9-14900": (24, 32), "i7-14700": (20, 28), "i5-14600": (14, 20),
    "i5-14400": (10, 16), "i3-14100": (4, 8),
    "i9-13900": (24, 32), "i7-13700": (16, 24), "i5-13600": (14, 20),
    "i5-13400": (10, 16), "i3-13100": (4, 8),
    "i9-12900": (16, 24), "i7-12700": (12, 20), "i5-12600": (10, 16),
    "i5-12400": (6, 12), "i3-12100": (4, 8),
    "i5-10400": (6, 12), "i3-10100": (4, 8),
    # AMD
    "9950X": (16, 32), "9900X": (12, 24), "9700X": (8, 16), "9600X": (6, 12),
    "7950X": (16, 32), "7900X": (12, 24), "7700X": (8, 16), "7600X": (6, 12),
    "7500F": (6, 12), "5800X3D": (8, 16), "5700X": (8, 16),
    "5600GT": (6, 12), "5600": (6, 12), "5500": (6, 12),
}

# 固态：容量 / PCIe 代数
def parse_ssd(name):
    out = {}
    m = re.search(r"(\d+)\s*TB", name, re.I)
    if m:
        out["capGB"] = int(m.group(1)) * 1024
    else:
        m = re.search(r"(\d+)\s*GB", name, re.I)
        if m:
            out["capGB"] = int(m.group(1))
    if re.search(r"PCIe\s*5|Gen5|GEN5|PCI-E\s*5", name, re.I):
        out["pcie"] = 5
    elif re.search(r"PCIe\s*4|Gen4|GEN4|PCI-E\s*4", name, re.I):
        out["pcie"] = 4
    elif re.search(r"PCIe\s*3|Gen3|GEN3", name, re.I):
        out["pcie"] = 3
    if re.search(r"NVMe|M\.2", name, re.I):
        out["form"] = "M.2"
    elif re.search(r"SATA", name, re.I):
        out["form"] = "SATA"
    return out


# 内存：容量 / 代数 / 套条
def parse_ram(name):
    out = {}
    m = re.search(r"(\d+)\s*GB\s*[（(]\s*(\d+)\s*[×xX*]\s*(\d+)\s*GB", name)
    if m:
        out["capGB"] = int(m.group(1))
        out["sticks"] = int(m.group(2))
    else:
        m = re.search(r"(\d+)\s*GB", name)
        if m:
            out["capGB"] = int(m.group(1))
        m2 = re.search(r"[×xX*]\s*(\d+)\s*[Gg]", name)
        if m2:
            out["sticks"] = int(m2.group(1))
    if re.search(r"DDR5", name, re.I):
        out["gen"] = "DDR5"
    elif re.search(r"DDR4", name, re.I):
        out["gen"] = "DDR4"
    m3 = re.search(r"(\d{4})\s*(?:MHz)?", name)
    if m3:
        f = int(m3.group(1))
        if 2000 <= f <= 9000:
            out["mhz"] = f
    return out


# 电源：瓦数 / 认证
def parse_psu(name):
    out = {}
    m = re.search(r"(\d{3,4})\s*W", name, re.I)
    if m:
        out["watt"] = int(m.group(1))
    if re.search(r"金牌|80PLUS\s*Gold|Gold", name, re.I):
        out["cert"] = "金牌"
    elif re.search(r"银牌|Silver", name, re.I):
        out["cert"] = "银牌"
    elif re.search(r"铜牌|Bronze", name, re.I):
        out["cert"] = "铜牌"
    elif re.search(r"白牌|80PLUS", name, re.I):
        out["cert"] = "白牌"
    if re.search(r"全模|模组", name):
        out["modular"] = "全模组"
    return out


def parse_gpu(name):
    out = {}
    # 显存：名字里明确的优先
    for pat in (r"(\d{1,2})\s*GB\b", r"O(\d{1,2})G\b", r"(\d{1,2})G\b"):
        m = re.search(pat, name, re.I)
        if m:
            v = int(m.group(1))
            if 2 <= v <= 48:
                out["vramGB"] = v
                break
    if "vramGB" not in out:
        for k in sorted(GPU_VRAM, key=len, reverse=True):
            if k in name:
                out["vramGB"] = GPU_VRAM[k]
                break
    # 厂商
    low = name.lower()
    for k, v in GPU_VENDOR:
        if k in low:
            out["vendor"] = v
            break
    # 系列型号
    m = re.search(r"(RTX|GTX|RX)\s*(\d{4})\s*(Ti|XT|X3D)?", name, re.I)
    if m:
        out["series"] = ("%s %s%s" % (m.group(1).upper(), m.group(2),
                                      (" " + m.group(3)) if m.group(3) else "")).strip()
    return out


def parse_cpu(name):
    out = {}
    for k in sorted(CPU_TIER, key=len, reverse=True):
        if k.lower() in name.lower():
            out["cores"], out["threads"] = CPU_TIER[k]
            out["tier"] = k
            break
    if re.search(r"intel|酷睿", name, re.I):
        out["vendor"] = "Intel"
    elif re.search(r"ryzen|amd|锐龙", name, re.I):
        out["vendor"] = "AMD"
    return out


PARSERS = {
    "gpu": parse_gpu,
    "cpu": parse_cpu,
    "ram": parse_ram,
    "ssd": parse_ssd,
    "storage": parse_ssd,
    "psu": parse_psu,
}


def main():
    shutil.copy2(P, P + ".bak")
    print("已备份到 parts.json.bak")

    d = json.load(io.open(P, encoding="utf-8"))
    total_added = 0

    for kind, fn in PARSERS.items():
        node = d.get(kind) or {}
        items = node.get("items") or []
        added = 0
        for x in items:
            nm = x.get("name") or ""
            try:
                extra = fn(nm)
            except Exception:
                extra = {}
            for k, v in extra.items():
                if k not in x:          # 不覆盖已有字段
                    x[k] = v
                    added += 1
        total_added += added
        got = sum(1 for x in items if any(k not in ("name", "price", "url")
                                          for k in x))
        print("  %-12s %2d 条，%2d 条补了字段（+%d 个字段值）"
              % (kind, len(items), got, added))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("共新增 %d 个字段值" % total_added)


if __name__ == "__main__":
    main()
