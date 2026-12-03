# -*- coding: utf-8 -*-
"""给配件补上真实的电商购买链接（用户要求「好好优化链接」）。

## 现状

parts.json 里 326 条配件的 url **全是 ZOL 参数页**
（`detail.zol.com.cn/vga/indexXXXX.shtml`）。

用户点开看到的是参数表，不是能下单的页面。

## 发现

ZOL 详情页里其实**有真实的电商链接**：

    显卡页：https://item.jd.com/10230010567888.html      ← 可直接购买
    CPU 页：https://union-click.jd.com/jdc?e=jd_100110580225&...  ← 京东联盟推广链
    机箱页：https://union-click.jd.com/jdc?e=jd_100070610772&...

## 做法

优先级：
  ① item.jd.com/数字.html     —— 最干净，直接是商品页
  ② union-click.jd.com/jdc?e=jd_数字  —— 推广链，能跳转但带参数
  ③ 淘宝客链接
  ④ 都没有 → 保留 ZOL 参数页（至少能看规格）

新增字段：
  buyUrl      真实购买链接
  buyUrlKind  链接类型（jd-item / jd-union / taobao / zol）
原有的 url 字段不动（它是数据溯源用的）。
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

# 京东商品页（最干净）：item.jd.com/数字.html
_JD_ITEM = re.compile(r"https?://item\.jd\.com/(\d{6,})\.html")
# 京东联盟推广链：union-click.jd.com/...e=jd_数字
_JD_UNION = re.compile(
    r"https?://union-click\.jd\.com/jdc\?[^\"'\s<>]*?e=jd_(\d{6,})[^\"'\s<>]*")
# 淘宝客
_TB = re.compile(r"https?://s\.click\.taobao\.com/t\?[^\"'\s<>]{10,}")
# 淘宝/天猫商品页
_TB_ITEM = re.compile(
    r"https?://(?:item\.taobao\.com|detail\.tmall\.com)[^\"'\s<>]{5,}")


def pick_buy_url(html):
    """从 ZOL 页面里挑一个最好的购买链接。"""
    if not html:
        return None, None

    m = _JD_ITEM.search(html)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd-item"

    m = _JD_UNION.search(html)
    if m:
        # 用干净的京东商品页形式（联盟链的 id 就是商品 id）
        return "https://item.jd.com/%s.html" % m.group(1), "jd-union"

    m = _TB_ITEM.search(html)
    if m:
        return m.group(0), "taobao-item"

    m = _TB.search(html)
    if m:
        return m.group(0), "taobao"

    return None, None


def main(per_kind=9999):
    d = json.load(io.open(P, encoding="utf-8"))
    stat = {}

    for kind in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard",
                 "case", "cooler"):
        items = (d.get(kind) or {}).get("items") or []
        got_jd = got_tb = got_none = 0
        tried = 0
        for x in items:
            tried += 1
            if tried > per_kind:
                break
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                got_none += 1
                continue
            slug, pid = m.group(1), m.group(2)
            try:
                html = Z.fetch(detail_url(slug, pid))
            except Exception:
                got_none += 1
                continue
            bu, bk = pick_buy_url(html)
            if bu:
                x["buyUrl"] = bu
                x["buyUrlKind"] = bk
                if bk.startswith("jd"):
                    got_jd += 1
                else:
                    got_tb += 1
            else:
                # 没有电商链接就用 ZOL 参数页兜底
                x["buyUrl"] = url
                x["buyUrlKind"] = "zol"
                got_none += 1
            time.sleep(0.35)

        stat[kind] = (got_jd, got_tb, got_none)
        print("  %-12s 京东 %2d / 淘宝 %2d / 无 %2d" % (kind, got_jd, got_tb, got_none))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 70)
    tj = sum(v[0] for v in stat.values())
    tt = sum(v[1] for v in stat.values())
    tn = sum(v[2] for v in stat.values())
    print("合计：京东 %d，淘宝 %d，兜底 ZOL %d" % (tj, tt, tn))


if __name__ == "__main__":
    main()
