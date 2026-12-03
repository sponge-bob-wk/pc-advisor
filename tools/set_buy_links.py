# -*- coding: utf-8 -*-
"""按真实情况给配件设链接，分三层，绝不编造。

## 实测分布（326 条配件）

    jd          120 条  ← 有京东商品页，可直接下单
    taobao      120 条  ← 只有淘宝客推广链（s.click.taobao.com）
                         能跳转购买，但拿不到干净商品页 URL
    none         86 条  ← 完全没有电商链接

## 处理原则

① jd      → buyUrl = 京东商品页，buyUrlKind = "jd"
② taobao  → buyUrl = 淘宝推广链（原样保留，能跳转），buyUrlKind = "taobao"
③ none    → buyUrl = ZOL 参数页，buyUrlKind = "zol"

**不编、不猜、不共用同一个 id。**
用户点开才知道是什么类型 —— 前端按 buyUrlKind 显示不同文案：
    jd     → 「京东购买」
    taobao → 「淘宝购买」
    zol    → 「查看参数」（明确告知不是购买链接）

这是最诚实的做法。
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
from filter_parts_onsale import detail_url

P = r"E:\电脑涨价分析\data\parts.json"


def pick_link(html, zol_url):
    """返回 (buyUrl, kind)。三层判断，抓不到就用 ZOL。"""
    if not html:
        return zol_url, "zol"

    i = html.find('class="price__reference"')
    if i < 0:
        return zol_url, "zol"

    seg = html[i:i + 4500]

    # ① 京东商品 id（只在报价区内找）
    m = re.search(r"e=jd_(\d{8,13})(?!\d)", seg) or \
        re.search(r"item\.jd\.com/(\d{8,13})(?!\d)", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"

    # ② 淘宝/天猫商品页（非推广链）
    m = re.search(r"https?://(?:item\.taobao\.com|detail\.tmall\.com)"
                  r"/[^\"'\s]{6,}", seg)
    if m:
        return m.group(0)[:300], "taobao"

    # ③ 淘宝客推广链 —— 能跳转购买，原样保留
    m = re.search(r"https?://s\.click\.taobao\.com/t\?[^\"'\s]{20,}", seg)
    if m:
        return m.group(0)[:900], "taobao"

    return zol_url, "zol"


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    stat = {"jd": 0, "taobao": 0, "zol": 0}

    for kind in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard",
                 "case", "cooler"):
        items = (d.get(kind) or {}).get("items") or []
        c = {"jd": 0, "taobao": 0, "zol": 0}
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                x["buyUrl"] = url
                x["buyUrlKind"] = "zol"
                c["zol"] += 1
                continue
            try:
                html = Z.fetch(detail_url(m.group(1), m.group(2)))
            except Exception:
                html = None
            bu, bk = pick_link(html, url)
            x["buyUrl"] = bu
            x["buyUrlKind"] = bk
            c[bk] += 1
            time.sleep(0.3)
        for k in c:
            stat[k] += c[k]
        print("  %-12s 京东 %2d / 淘宝 %2d / ZOL %2d"
              % (kind, c["jd"], c["taobao"], c["zol"]))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print("合计：京东 %d / 淘宝 %d / ZOL兜底 %d"
          % (stat["jd"], stat["taobao"], stat["zol"]))


if __name__ == "__main__":
    main()
