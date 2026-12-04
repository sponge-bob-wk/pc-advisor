# -*- coding: utf-8 -*-
"""精确清理：只删真正该删的，不误伤。

## 上一版的错误

把「硬盘 ≤ 500G」当剔除条件，结果误删：
  · MacBook Air M4（16G/256G）—— 256G 是 MacBook 的标配，正常
  · 联想拯救者创世 Ultra（92G/192G）—— 192G 是笔误或特殊配置，但机器是顶配

## 精确判据（只删确定的古董机）

① 上市时间 < 2018 年（8 年前的老机器）
② 价格为空 且 配置极低（内存 ≤ 4G）

⚠️ 硬盘容量不作为判据（MacBook 256G 是正常配置）

## 结果

预计只删 15 台左右真正过时的。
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

    # ① 上市时间 < 2018
    ld = str(m.get("launchDate") or "")
    yr_m = re.search(r"(20\d{2})", ld)
    yr = int(yr_m.group(1)) if yr_m else None

    ram = m.get("ram") or {}
    ram_gb = ram.get("gb") if isinstance(ram, dict) else None
    price = m.get("price")
    has_price = (price is not None and
                 (not isinstance(price, dict) or
                  (price.get("final") or price.get("net") or price.get("list"))))

    if yr and yr < 2018:
        reasons.append("%d 年上市" % yr)
    elif not has_price and ram_gb and ram_gb <= 4:
        reasons.append("无价格且内存仅 %dG" % ram_gb)

    if reasons:
        drop.append((m.get("id"), nm, ld, ram_gb, reasons))

print()
print("=" * 88)
print("将剔除 %d 台（2018 年前上市，或无价格且内存≤4G）" % len(drop))
print("=" * 88)
for mid, nm, ld, ram, rs in drop:
    print("  %-36s %-12s %sG  %s"
          % ((nm or "")[:34], ld or "-", ram or "-", "；".join(rs)))

if not drop:
    print("  无")
    sys.exit()

ids = {x[0] for x in drop}
machines = [m for m in machines if m.get("id") not in ids]
d["machines"] = machines
d["meta"]["stats"] = d["meta"].get("stats") or {}
d["meta"]["stats"]["total"] = len(machines)
json.dump(d, open(POOL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("已剔除 %d 台，现 %d 台" % (len(drop), len(machines)))
