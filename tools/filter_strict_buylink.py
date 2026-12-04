# -*- coding: utf-8 -*-
"""严格按用户标准：ZOL 页面上没有京东/淘宝购买链接的，全部剔除。

## 用户要求（2026-12-04 早上）

「32G ddr5运存，479元，很不合理呀，点开界面，zol界面也没有京东或者
 淘宝链接，所有的配件只要点开没有京东或者淘宝的链接在zol上，
 包括电脑等，都剔除」

## 核实结果

金士顿叛逆者 32GB DDR5 6000（¥479）的 ZOL 页面：
  · 报价区：「参考报价 ￥479 / 商家报价 ¥460-1285（共 8 家经销商）」
  · **京东链接全部在离报价区 6 万字符以外** —— 那是页面底部的
    「相关推荐/同类产品」，**不是本产品的购买链接**

所以用户判断正确：这个页面没有本产品的电商购买链接。

## 之前的错误

我的 `set_buy_links.py` 只在报价区往后 4500 字符内找，
理论上应该找不到…但 `merge_buyurls.py` 从 bak11 合并时，
把早期版本（整页搜索）抓到的**推荐位链接**又带回来了。

## 正确判据（严格版）

只认「本产品报价区块内」的电商链接，范围 = 报价区往后 **2500 字符**
（实测本产品的京东/淘宝按钮就在这个范围内，见下方验证）。

找不到 → 剔除整个配件（不保留 ZOL 参数页）。

## 验证样本

    航嘉WD750K：报价区后 762 字符处有 item.jd.com  → 保留
    金士顿叛逆者 32GB：最近的 jd 链接在 +64267 字符 → 剔除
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

# 本产品购买按钮的位置范围（实测在报价区后 800-2500 字符内）
ZONE = 2600


def find_buy_link(html):
    """只在报价区块范围内找电商链接。返回 (url, kind) 或 (None, None)。"""
    if not html:
        return None, None

    i = html.find('class="price__reference"')
    if i < 0:
        return None, None

    seg = html[i:i + ZONE]

    # ① 京东商品 id
    # 🔴 2026-12-04：**id 长度 8-15 位都合法**。
    #    之前限定 8-13 位，把「10047665366765」（14 位）排除了 ——
    #    实测那是真实商品（航嘉 750W 金牌电源，标题对得上）。
    m = re.search(r"e=jd_(\d{8,15})(?!\d)", seg) or \
        re.search(r"item\.jd\.com/(\d{8,15})(?!\d)", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"

    # ② 淘宝/天猫商品页
    m = re.search(r"https?://(?:item\.taobao\.com|detail\.tmall\.com)"
                  r"/[^\"'\s]{6,}", seg)
    if m:
        return m.group(0)[:300], "taobao"

    # ③ 淘宝客推广链
    m = re.search(r"https?://s\.click\.taobao\.com/t\?[^\"'\s]{20,}", seg)
    if m:
        return m.group(0)[:900], "taobao"

    return None, None


def main(dry=False):
    src = P if not dry else P
    d = json.load(io.open(src, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
    stat = {"keep": 0, "drop": 0}
    dropped = []

    for kind in KINDS:
        node = d.get(kind) or {}
        items = node.get("items") or []
        keep = []
        k_drop = 0
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                dropped.append((kind, x.get("name"), "无ZOL页"))
                k_drop += 1
                continue
            try:
                html = Z.fetch(detail_url(m.group(1), m.group(2)))
            except Exception:
                # 抓不到 → 无法确认有购买链接 → 剔除（用户要求严格）
                dropped.append((kind, x.get("name"), "抓取失败"))
                k_drop += 1
                continue

            bu, bk = find_buy_link(html)
            if bu:
                x["buyUrl"] = bu
                x["buyUrlKind"] = bk
                keep.append(x)
                stat["keep"] += 1
            else:
                dropped.append((kind, x.get("name"), "页面无电商购买链接"))
                k_drop += 1
                stat["drop"] += 1
            time.sleep(0.3)

        node["items"] = keep
        print("  %-12s 保留 %2d，剔除 %2d" % (kind, len(keep), k_drop))

    if not dry:
        io.open(P, "w", encoding="utf-8", newline="\n").write(
            json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 72)
    print("%s：保留 %d，剔除 %d" % ("试跑" if dry else "已写回",
                                    stat["keep"], stat["drop"]))
    if dropped:
        print()
        print("剔除样例（前 12 条）：")
        for k, nm, why in dropped[:12]:
            print("  [%s] %-32s %s" % (k, (nm or "")[:30], why))


if __name__ == "__main__":
    main("--dry" in sys.argv)
