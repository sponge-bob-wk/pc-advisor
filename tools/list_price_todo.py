# -*- coding: utf-8 -*-
"""生成「待人工核对价格」清单，带可点击链接。

用户说：「拿不准的我去搜索，或者我点开淘宝链接来看」

输出两种格式：
  ① 控制台表格（快速浏览）
  ② Markdown 文件（链接可点，方便对照）
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
OUT = r"E:\电脑涨价分析\docs\待核对价格清单.md"

d = json.load(io.open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

# 需要核对的：估价的 + 被标记可疑的
need = []
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        src = x.get("priceSource") or ""
        if src == "估算" or x.get("priceSuspect"):
            need.append((k, x))

print("=" * 78)
print("待核对价格清单：%d 条" % len(need))
print("=" * 78)

lines = [
    "# 待核对价格清单",
    "",
    "> 生成时间：2026-12-04",
    "> 共 **%d 条**需要人工确认价格" % len(need),
    "",
    "这些条目的价格不是从京东/淘宝直接抓到的，而是用参考价估算的，",
    "或者电商价与参考价偏离较大被标记了。",
    "",
    "**核对方法**：点开「购买链接」看实际标价，或搜型号查市场价。",
    "",
]

by_kind = {}
for k, x in need:
    by_kind.setdefault(k, []).append(x)

for k in KINDS:
    if k not in by_kind:
        continue
    lines.append("## %s（%d 条）" % (CN[k], len(by_kind[k])))
    lines.append("")
    lines.append("| 型号 | 当前标价 | 来源 | 原始参考价 | 购买链接 |")
    lines.append("|---|---|---|---|---|")
    for x in sorted(by_kind[k], key=lambda y: y.get("price") or 0):
        nm = (x.get("name") or "").replace("|", "/")[:40]
        price = x.get("price") or 0
        src = x.get("priceSource") or "-"
        raw = x.get("priceRaw") or x.get("priceOld") or "-"
        bu = x.get("buyUrl") or x.get("url") or ""
        lines.append("| %s | ¥%.0f | %s | %s | [打开](%s) |"
                     % (nm, price, src, raw, bu))
    lines.append("")

    print("\n【%s】%d 条" % (CN[k], len(by_kind[k])))
    for x in sorted(by_kind[k], key=lambda y: y.get("price") or 0):
        print("  ¥%-7.0f %-32s [%s] 参考:%s"
              % (x.get("price") or 0, (x.get("name") or "")[:30],
                 x.get("priceSource") or "-",
                 x.get("priceRaw") or x.get("priceOld") or "-"))
        print("          %s" % (x.get("buyUrl") or "")[:74])

io.open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print()
print("=" * 78)
print("清单已写入：%s" % OUT)
