# -*- coding: utf-8 -*-
"""修 122 台机型的链接：ZOL 参数页 → 京东商品页。

## 问题

用户点开机型链接，看到的是 ZOL 参数页（只有规格），
看不到商品和价格，无法下单。

## 思路

① 如果 ZOL 参数页里有京东商品页链接，直接提取
② 如果 machine_pool 里同一台机器有另一个 url 字段（京东的），用那个
③ 都没有 → 保留 ZOL（至少能看规格），标记出来让用户补

## 先摸底

看这些 ZOL 页面里有没有京东链接，以及 machine_pool 里有没有其他线索。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

offers = core.merged_offers()
zol_offers = [o for o in offers if "zol.com.cn" in str(o.get("url") or "")]

print("ZOL 链接的机型：%d 台" % len(zol_offers))
print()

# 看 machine_pool 里的原始数据有没有其他 URL 线索
pool = json.load(open(r"E:\电脑涨价分析\data\machine_pool.json", encoding="utf-8"))
pm = {m.get("id"): m for m in (pool.get("machines") or [])}

print("=" * 84)
print("检查 machine_pool 里这些机器有没有别的链接字段")
print("=" * 84)

has_other = 0
for o in zol_offers[:10]:
    mid = o.get("id")
    m = pm.get(mid) or {}
    url = str(m.get("url") or "")
    # 找 machine_pool 里所有可能带链接的字段
    extra_keys = [k for k in m.keys()
                  if "url" in k.lower() or "link" in k.lower()]
    print("  %-36s" % str(o.get("name"))[:34])
    print("     url      = %s" % url[:64])
    print("     其他链接字段 = %s" % extra_keys)
    # priceSnapshots 里可能有
    ps = m.get("priceSnapshots")
    if ps:
        print("     priceSnapshots = %s" % str(ps)[:100])
    print()

print("=" * 84)
print("抽样：ZOL 参数页有没有京东商品链接")
print("=" * 84)
import zol_fetch as Z
for o in zol_offers[:3]:
    u = str(o.get("url") or "")
    if "param.shtml" in u:
        # 参数页的详情页版本
        detail = u.replace("/param.shtml", ".shtml")
    else:
        detail = u
    try:
        html = Z.fetch(detail)
        jd = re.findall(r"item\.jd\.com/(\d{8,15})", html)
        union = re.findall(r"e=jd_(\d{8,15})", html)
        print("  %-34s 京东链接id=%s union=%s"
              % (str(o.get("name"))[:32], jd[:2], union[:2]))
    except Exception as e:
        print("  %-34s 抓取失败" % str(o.get("name"))[:32])
