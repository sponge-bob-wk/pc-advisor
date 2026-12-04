# -*- coding: utf-8 -*-
"""正确提取 ZOL 笔记本页的电商链接。

## 发现

之前只找 `class="price-b2c"`（配件页的写法），
但笔记本页用的是：
    class="price_commerce price__b2c"
    class="select-mol b2c-taobao"

而且有些页面（如 nb.zol.com.cn 的评测页）里有：
    item.jd.com      8 处
    union-click.jd   18 处
    s.click.taobao   39 处

## 关键区分

① 报价区附近的电商链接 = 本产品可购买
② 页面底部/侧栏的 = 推荐位，不能用

所以要限定：只在报价区（price__reference）往后 3000 字符内找。
"""
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
import core


def extract_ecom(html):
    """从报价区内提取电商链接。返回 (url, kind) 或 (None, None)。"""
    i = html.find('class="price__reference"')
    if i < 0:
        # 有些页面用 price__b2c
        i = html.find('price__b2c')
    if i < 0:
        return None, None

    seg = html[i:i + 3500]

    # ① 京东商品 id
    m = re.search(r"item\.jd\.com/(\d{8,15})", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"

    # ② 京东联盟
    m = re.search(r"union-click\.jd\.com[^\"']*?e=jd_(\d{8,15})", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"

    # ③ 淘宝客
    m = re.search(r"https?://s\.click\.taobao\.com/t\?[^\"'\s]{20,}", seg)
    if m:
        return m.group(0)[:900], "taobao"

    # ④ 淘宝/天猫商品页
    m = re.search(r"https?://(?:item\.taobao\.com|detail\.tmall\.com)"
                  r"/[^\"'\s]{6,}", seg)
    if m:
        return m.group(0)[:300], "taobao"

    return None, None


offers = core.merged_offers()
zol_only = [o for o in offers
            if "zol.com.cn" in str(o.get("url") or "")
            and "jd.com" not in str(o.get("url") or "")]

print("ZOL 机型 %d 台，逐个检查报价区内有无电商链接" % len(zol_only))
print("=" * 88)

found = []
for idx, o in enumerate(zol_only, 1):
    url = str(o.get("url") or "")
    try:
        html = Z.fetch(url)
        eu, ek = extract_ecom(html)
    except Exception:
        eu, ek = None, None

    if eu:
        found.append((o, eu, ek))
        print("  ✓ [%d/%d] %-38s %s"
              % (idx, len(zol_only), str(o.get("name"))[:36], ek))
        print("       ZOL: %s" % url[:70])
        print("       电商: %s" % eu[:76])
    else:
        if idx <= 12:
            print("  ✗ [%d/%d] %-38s 无"
                  % (idx, len(zol_only), str(o.get("name"))[:36]))
    time.sleep(1.2)

print()
print("=" * 88)
print("结果：%d 台有电商链接，%d 台没有" % (len(found), len(zol_only) - len(found)))
