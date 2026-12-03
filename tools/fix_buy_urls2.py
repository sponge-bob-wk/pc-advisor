# -*- coding: utf-8 -*-
"""修正：京东链接抓错了 —— 抓到的是页面推荐位，不是本产品。

## 问题

13 个完全不同的固态硬盘（致态/西部数据/希捷/金士顿…）
指向同一个京东 id `100113020499`。

这说明我抓的不是「本产品的京东购买链接」，而是 ZOL 页面里
**推荐位/广告位**的链接 —— 那些跟当前产品无关。

## 根因

原逻辑：在整页里找 `e=jd_数字` 或 `item.jd.com/数字`，取第一个。
但页面上第一个往往不是本产品的。

## 正确做法

只认**本产品报价区块（price__reference / price__other）范围内**的链接。
范围外的一律不认。

## 如果找不到

就用 ZOL 参数页做 url（用户能看到完整规格），
并把 `buyUrlKind` 标成 `zol`，前端可以显示"去中关村在线看"。

⚠️ 绝不编造链接。抓不到就是抓不到。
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


def extract_in_price_block(html):
    """只在报价区块范围内找京东链接。"""
    if not html:
        return None

    i = html.find('class="price__reference"')
    if i < 0:
        return None

    # 报价区块 + 往后 4000 字符（覆盖 price__other 的按钮）
    seg = html[i:i + 4000]

    # ① union 链接的 e=jd_XXX（8-13 位）
    m = re.search(r"e=jd_(\d{8,13})(?!\d)", seg)
    if m:
        return m.group(1)
    # ② item.jd.com/XXX.html（8-13 位）
    m = re.search(r"item\.jd\.com/(\d{8,13})(?!\d)", seg)
    if m:
        return m.group(1)
    return None


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    ok = none = 0

    for kind in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard",
                 "case", "cooler"):
        items = (d.get(kind) or {}).get("items") or []
        k_ok = k_none = 0
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                x["buyUrl"] = url
                x["buyUrlKind"] = "zol"
                k_none += 1
                continue
            try:
                html = Z.fetch(detail_url(m.group(1), m.group(2)))
                pid = extract_in_price_block(html)
            except Exception:
                pid = None

            if pid:
                x["buyUrl"] = "https://item.jd.com/%s.html" % pid
                x["buyUrlKind"] = "jd"
                k_ok += 1
            else:
                # 抓不到真实购买链 → 用 ZOL 参数页，不编
                x["buyUrl"] = url
                x["buyUrlKind"] = "zol"
                k_none += 1
            time.sleep(0.3)
        ok += k_ok
        none += k_none
        print("  %-12s 京东 %2d / ZOL兜底 %2d" % (kind, k_ok, k_none))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print("京东 %d 条，ZOL 兜底 %d 条" % (ok, none))


if __name__ == "__main__":
    main()
