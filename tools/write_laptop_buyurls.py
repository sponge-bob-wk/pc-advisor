# -*- coding: utf-8 -*-
"""把提取到的电商链接写入机型库，按可靠性分档标记。

## 三档

① 京东链接（精确到具体商品）
   buyUrlKind = "jd"
   点开就是该型号的商品页

② 淘宝唯一链接（该机型专属）
   buyUrlKind = "taobao"
   点开能到商品页，但无法验证标题

③ 淘宝系列页链接（同系列多配置共用）
   buyUrlKind = "taobao-series"
   点开是系列页，用户需自选配置

## 为什么系列页也要用

用户说「有 zol 就行」，说明链接能用即可。
系列页至少是真实的淘宝入口，比纯 ZOL 参数页强。

## 保留原 url

url 仍是 ZOL 详情页（数据溯源用），
新增 buyUrl 字段存电商链接。
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

RAW = r"E:\电脑涨价分析\data\laptop_ecom_raw.json"
POOL = r"E:\电脑涨价分析\data\machine_pool.json"
PRICES = r"E:\电脑涨价分析\data\prices.json"

raw = json.load(open(RAW, encoding="utf-8"))

# id → (ecom, kind)
mapping = {}

for x in raw.get("jd_ok") or []:
    mapping[x["id"]] = (x["ecom"], "jd", x.get("title", ""))

for x in raw.get("taobao") or []:
    mapping[x["id"]] = (x["ecom"], "taobao", "")

for x in raw.get("dup") or []:
    mapping[x["id"]] = (x["ecom"], "taobao-series", "")

print("待写入 %d 台" % len(mapping))
from collections import Counter
c = Counter(v[1] for v in mapping.values())
for k, n in c.most_common():
    print("  %-16s %d 台" % (k, n))

# ── 写入 machine_pool ──
pool = json.load(open(POOL, encoding="utf-8"))
written = 0
for m in pool.get("machines") or []:
    mid = m.get("id")
    if mid not in mapping:
        continue
    ecom, kind, title = mapping[mid]
    m["buyUrl"] = ecom
    m["buyUrlKind"] = kind
    if title:
        m["jdTitle"] = title[:100]
    written += 1

json.dump(pool, open(POOL, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\nmachine_pool 写入 %d 台" % written)

# ── 写入 prices.json ──
pr = json.load(open(PRICES, encoding="utf-8"))
written2 = 0
for o in pr.get("offers") or []:
    oid = o.get("id")
    if oid not in mapping:
        continue
    ecom, kind, title = mapping[oid]
    o["buyUrl"] = ecom
    o["buyUrlKind"] = kind
    written2 += 1

json.dump(pr, open(PRICES, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("prices.json 写入 %d 台" % written2)

# ── 验证 ──
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core
offers = core.merged_offers()
has_ecom = sum(1 for o in offers
               if "jd.com" in str(o.get("buyUrl") or "")
               or "taobao" in str(o.get("buyUrl") or ""))
only_zol = sum(1 for o in offers
               if not o.get("buyUrl")
               and "zol.com.cn" in str(o.get("url") or ""))
print()
print("=" * 70)
print("机型 %d 台" % len(offers))
print("  有电商链接  %d 台" % has_ecom)
print("  只有 ZOL    %d 台" % only_zol)
print("  其他        %d 台" % (len(offers) - has_ecom - only_zol))
