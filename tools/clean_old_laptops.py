# -*- coding: utf-8 -*-
"""清理机型池里的「古董机」和无效条目。

## 用户要求：「有疑问的都要查」

## 本次问题

华硕F554LP5200：
  · 2015 年 2 月上市
  · i5-5200U / 4G DDR3 / 500G HDD / 1366×768
  · price = None

这种机器 11 年前的产品，不该出现在 2026 年的选机推荐里。

## 判据

剔除条件（满足其一）：
  ① 上市时间早于 2020 年
  ② 价格为空
  ③ 内存 ≤ 4GB 且硬盘 ≤ 500GB（现代最低配都达不到）
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

POOL = r"E:\电脑涨价分析\data\machine_pool.json"
d = json.load(open(POOL, encoding="utf-8"))
machines = d.get("machines") or []

print("机型池 %d 台" % len(machines))

drop = []
for m in machines:
    nm = str(m.get("name") or "")
    reasons = []

    # ① 上市时间
    ld = str(m.get("launchDate") or "")
    m_year = re.search(r"(20\d{2})", ld)
    if m_year:
        yr = int(m_year.group(1))
        if yr < 2020:
            reasons.append("%d 年上市" % yr)

    # ② 价格为空
    p = m.get("price")
    if p is None:
        reasons.append("价格缺失")

    # ③ 配置过低
    ram = m.get("ram") or {}
    ram_gb = ram.get("gb") if isinstance(ram, dict) else None
    st = m.get("storageGB")
    if ram_gb and ram_gb <= 4:
        reasons.append("内存仅 %dG" % ram_gb)
    if st and st <= 500 and isinstance(st, int):
        reasons.append("硬盘仅 %dG" % st)

    if reasons:
        drop.append((m.get("id"), nm, ld, ram_gb, st, reasons))

print()
print("=" * 88)
print("符合剔除条件：%d 台" % len(drop))
print("=" * 88)
for mid, nm, ld, ram, st, rs in drop:
    print("  %-34s %-12s %sG/%sG  %s"
          % ((nm or "")[:32], ld or "-", ram or "-", st or "-",
             "；".join(rs)))

if drop:
    ids = {x[0] for x in drop}
    machines = [m for m in machines if m.get("id") not in ids]
    d["machines"] = machines
    d["meta"]["stats"] = d["meta"].get("stats") or {}
    d["meta"]["stats"]["total"] = len(machines)
    json.dump(d, open(POOL, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print()
    print("已剔除 %d 台，现 %d 台" % (len(drop), len(machines)))
else:
    print("  无可剔除")
