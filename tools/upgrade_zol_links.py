# -*- coding: utf-8 -*-
"""优化 ZOL 链接：参数页 → 详情页（能看到报价和评价）。

## 现状

112 台机型的链接是 `param.shtml`（纯参数表），
改成详情页 `indexXXX.shtml` 能看到：
  · 参考报价
  · 经销商报价
  · 产品图片
  · 用户评价

虽然还是没有京东购买链接，但比纯参数页有用。

## 同时标记

给这些机型加 `linkNote`，前端可以提示
「该机型无京东购买链接，点击查看规格与报价」。

## 哪些机型真的有京东链接

73 台（12/1 补的 24 台 + 其他）。
这 112 台需要用户后续补链接才能变成可购买。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

POOL = r"E:\电脑涨价分析\data\machine_pool.json"
d = json.load(open(POOL, encoding="utf-8"))
machines = d.get("machines") or []

upgraded = 0
for m in machines:
    u = str(m.get("url") or "")
    if "zol.com.cn" not in u:
        continue
    if not u.endswith("/param.shtml"):
        continue

    # param.shtml → indexXXX.shtml
    # 例：https://detail.zol.com.cn/2128/2128664/param.shtml
    #  →  https://detail.zol.com.cn/notebook/index2128664.shtml
    mm = re.search(r"zol\.com\.cn/(\d+)/(\d+)/param\.shtml", u)
    if not mm:
        continue
    pid = mm.group(2)
    new_url = "https://detail.zol.com.cn/notebook/index%s.shtml" % pid
    m["url"] = new_url
    m["urlSource"] = "zol-detail"
    m["linkNote"] = "ZOL 详情页（含报价/评价），无京东购买链接"
    upgraded += 1

json.dump(d, open(POOL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("升级 %d 台的链接：参数页 → 详情页" % upgraded)
print()

# 验证
import sys as _s
_s.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core
offers = core.merged_offers()
jd = sum(1 for o in offers if "jd.com" in str(o.get("url") or ""))
zo = sum(1 for o in offers if "zol.com.cn" in str(o.get("url") or ""))
no = sum(1 for o in offers if not o.get("url"))
print("机型 %d 台：" % len(offers))
print("  京东商品页 %d 台" % jd)
print("  ZOL 详情页 %d 台（有报价，无购买链接）" % zo)
print("  无链接     %d 台" % no)
