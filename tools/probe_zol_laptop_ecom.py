# -*- coding: utf-8 -*-
"""仔细查 ZOL 笔记本详情页有没有京东/淘宝链接。

## 之前查过配件页

配件页的报价区里有 `price-b2c` 区块：
    <ul class="price-b2c">
      <li class="b2c-tmall"><a href="s.click.taobao.com/...">淘宝 ¥499</a></li>
      <li class="b2c-jd">...</li>
    </ul>

## 笔记本页要用同样思路查

不能只找 `item.jd.com`，还要找：
  · price-b2c 区块
  · b2c-jd / b2c-tmall 类名
  · 「京东」「淘宝」「天猫」+ 价格
  · union-click.jd.com（京东联盟）
  · s.click.taobao.com（淘宝客）
"""
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z

# 抽 5 台没链接的机型
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core
offers = core.merged_offers()
zol_only = [o for o in offers
            if "zol.com.cn" in str(o.get("url") or "")
            and "jd.com" not in str(o.get("url") or "")]

print("抽查 %d 台 ZOL 机型" % min(5, len(zol_only)))
print("=" * 88)

for o in zol_only[:5]:
    url = str(o.get("url") or "")
    print("\n【%s】" % str(o.get("name"))[:44])
    print("  %s" % url)
    try:
        html = Z.fetch(url)
    except Exception as e:
        print("  🔴 抓取失败: %s" % str(e)[:40])
        continue

    print("  页面 %d 字节" % len(html))

    # ① price-b2c 区块
    has_b2c = "price-b2c" in html
    print("  price-b2c 区块: %s" % ("✓ 有" if has_b2c else "✗ 无"))

    # ② b2c 类名
    b2c_cls = re.findall(r'class="[^"]*b2c[^"]*"', html)
    print("  b2c 类名: %s" % (b2c_cls[:4] if b2c_cls else "无"))

    # ③ 各种电商链接
    patterns = {
        "item.jd.com": r"item\.jd\.com/(\d{8,15})",
        "union-click.jd": r"union-click\.jd\.com[^\"']*?e=jd_(\d{8,15})",
        "s.click.taobao": r"s\.click\.taobao\.com",
        "item.taobao": r"item\.taobao\.com",
        "detail.tmall": r"detail\.tmall\.com",
    }
    for label, pat in patterns.items():
        hits = re.findall(pat, html)
        print("  %-16s %d 处 %s" % (label, len(hits), hits[:2] if hits else ""))

    # ④ 文字「京东」「淘宝」
    for kw in ("京东", "淘宝", "天猫"):
        n = html.count(kw)
        print("  字样「%s」      %d 次" % (kw, n))

    # ⑤ 报价区附近有什么
    i = html.find('class="price__reference"')
    if i > 0:
        seg = re.sub(r"<[^>]+>", " ", html[i:i + 2000])
        seg = re.sub(r"\s+", " ", seg)
        print("  报价区: %s" % seg[:180])
    else:
        print("  🔴 无 price__reference 区块")
    time.sleep(1)
