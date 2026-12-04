# -*- coding: utf-8 -*-
"""38 台无链接机型：逐个查能否补上。

## 分类

① ZOL 详情页 → 可再提取一次（之前提取失败的）
② 厂商官网/第三方站 → 无法提取，标记
③ 名称残缺（如「华为MateBook D」）→ 需要用户补全

## 目标

把能补的补上，补不了的明确标记，让前端知道怎么显示。
"""
import json
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")

import zol_fetch as Z
import core

POOL = r"E:\电脑涨价分析\data\machine_pool.json"
d = json.load(open(POOL, encoding="utf-8"))
machines = d.get("machines") or []


def extract_ecom(html):
    i = html.find('class="price__reference"')
    if i < 0:
        i = html.find('price__b2c')
    if i < 0:
        return None, None
    seg = html[i:i + 3500]
    m = re.search(r"item\.jd\.com/(\d{8,15})", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"
    m = re.search(r"union-click\.jd\.com[^\"']*?e=jd_(\d{8,15})", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"
    m = re.search(r"https?://s\.click\.taobao\.com/t\?[^\"'\s]{20,}", seg)
    if m:
        return m.group(0)[:900], "taobao"
    return None, None


# 找出无链接的
no_link = []
for m in machines:
    if m.get("isBundle"):
        continue
    bu = str(m.get("buyUrl") or "")
    u = str(m.get("url") or "")
    if "jd.com" in bu or "taobao" in bu:
        continue
    if "jd.com" in u:
        continue
    no_link.append(m)

print("无链接机型 %d 台" % len(no_link))
print()

zol_pages = [m for m in no_link if "zol.com.cn" in str(m.get("url") or "")]
others = [m for m in no_link if m not in zol_pages]

print("  ZOL 页面 %d 台（可重试提取）" % len(zol_pages))
print("  其他来源 %d 台（厂商官网/第三方）" % len(others))
print()

# ── 重试 ZOL 页面 ──
print("=" * 88)
print("重试 ZOL 页面提取")
print("=" * 88)
fixed = 0
for m in zol_pages:
    nm = str(m.get("name") or "")
    u = str(m.get("url") or "")
    try:
        html = Z.fetch(u)
        eu, ek = extract_ecom(html)
    except Exception:
        eu, ek = None, None

    if eu:
        m["buyUrl"] = eu
        m["buyUrlKind"] = ek
        fixed += 1
        print("  ✓ %-38s %s" % (nm[:36], ek))
        print("       %s" % eu[:70])
    else:
        print("  ✗ %-38s 提取不到" % nm[:36])
        m["linkNote"] = "ZOL 页面无电商链接"
    time.sleep(1.2)

# ── 其他来源标记 ──
print()
print("=" * 88)
print("非 ZOL 来源的机型")
print("=" * 88)
for m in others:
    nm = str(m.get("name") or "")
    u = str(m.get("url") or "")
    host = ""
    mm = re.match(r"https?://([^/]+)", u)
    if mm:
        host = mm.group(1)
    m["linkNote"] = "来源 %s，无购买链接" % host
    print("  %-36s %s" % (nm[:34], host or "无 url"))

json.dump(d, open(POOL, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

print()
print("=" * 88)
print("补上 %d 台，仍无链接 %d 台" % (fixed, len(no_link) - fixed))
