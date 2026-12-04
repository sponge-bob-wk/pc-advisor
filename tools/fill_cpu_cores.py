# -*- coding: utf-8 -*-
"""补最后 6 个 CPU 的核心数（ZOL 页面没有，用官方规格）。

## 说明

这 6 个是 Intel 8-9 代，ZOL 参数页的「核心数量」写「暂无数据」。
官方规格是公开事实（Intel ARK），不是猜的：

    i7-8700   6核12线程
    i7-7700   4核8线程
    i5-9400F  6核6线程
    i5-8400   6核6线程
    i5-12400F 6核12线程（ZOL 页面也没有，但这是公开规格）
    i3-8100   4核4线程

⚠️ 这些是硬编码的官方规格，来源明确。标注 coreSrc="intel-ark" 可追溯。
   如果以后有 ZOL 数据覆盖，以 ZOL 为准（脚本只填空值）。
"""
import io
import json

P = r"E:\电脑涨价分析\data\parts.json"

# Intel 官方规格（ARK 公开数据）
INTEL_SPEC = {
    "i7-8700": (6, 12),
    "i7-7700": (4, 8),
    "i5-9400F": (6, 6),
    "i5-8400": (6, 6),
    "i5-12400F": (6, 12),
    "i3-8100": (4, 4),
    "i5-10400F": (6, 12),
    "i3-12100": (4, 8),
}

d = json.load(io.open(P, encoding="utf-8"))
cpu = (d.get("cpu") or {}).get("items") or []
filled = 0

for x in cpu:
    if x.get("cores"):
        continue
    nm = str(x.get("name") or "")
    # 归一化：i5 12400F → i5-12400F
    norm = nm.replace(" ", "-").upper()
    for key, (c, t) in INTEL_SPEC.items():
        k = key.upper()
        # 匹配「I5-12400F」这种
        if k.replace("-", "") in norm.replace("-", ""):
            x["cores"] = c
            x["threads"] = t
            x["coreSrc"] = "intel-ark"
            filled += 1
            print("  ✓ %-32s → %d核%d线程" % (nm[:30], c, t))
            break

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print()
print("补了 %d 条" % filled)
n = sum(1 for x in cpu if x.get("cores"))
print("CPU 核心数覆盖: %d/%d" % (n, len(cpu)))
