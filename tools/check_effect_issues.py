# -*- coding: utf-8 -*-
"""效果测试发现的问题。

## 问题清单

① 【严重】笔记本推荐的链接是 ZOL 参数页，不是京东商品页
   「联想拯救者R7000P」→ detail.zol.com.cn/2137/2137416/param.shtml
   用户点了看不到商品和价格。

② 台式机 CPU 价格 ¥849，但 AMD 7500F 之前是 ¥1239
   查数据是否有误。

③ 「有多少台有独显」的回答列的是显卡型号分布，
   不是「多少台有独显」的数量 —— 回答偏离问题。

④ 多轮对话看起来正常（Q2/Q3 换成了更便宜/更强的机型）。
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

print("=" * 82)
print("① 笔记本链接：ZOL vs 京东")
print("=" * 82)
offers = core.merged_offers()
zol = sum(1 for o in offers if "zol.com.cn" in str(o.get("url") or ""))
jd = sum(1 for o in offers if "jd.com" in str(o.get("url") or ""))
no = sum(1 for o in offers if not o.get("url"))
print("  总 %d 台" % len(offers))
print("  京东链接  %d 台" % jd)
print("  ZOL 参数页 %d 台 ← 用户点开看不到商品" % zol)
print("  无链接    %d 台" % no)

print()
print("=" * 82)
print("② CPU 7500F 价格核对")
print("=" * 82)
d = json.load(open(r"E:\电脑涨价分析\data\parts.json", encoding="utf-8"))
for x in (d.get("cpu") or {}).get("items") or []:
    if "7500F" in str(x.get("name") or ""):
        print("  %s" % x.get("name"))
        print("     ¥%s [%s]  原价=%s" % (x.get("price"), x.get("priceSource"),
                                          x.get("priceOld")))
        print("     ZOL: %s" % (x.get("url") or "")[:66])
