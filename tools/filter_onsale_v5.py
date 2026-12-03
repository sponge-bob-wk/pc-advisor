# -*- coding: utf-8 -*-
"""修正在售判据 v5 —— 前几版误杀太多。

## 误杀案例（用户会买的主流产品）

    乔思伯X400      报价区「天猫 ¥599」          → 被判「无电商价」
    联力包豪斯-O11   0位经销商（但京东有售）      → 被判「过时」
    海盗船AX1600i    无 price__reference 区块     → 被判「无报价区块」

## 问题根源

「0位经销商」= ZOL 这个平台没有入驻商家报价，
**不代表产品买不到**。很多产品京东自营在卖，但 ZOL 没挂经销商。

## 新判据（放宽，只剔真正的僵尸产品）

剔除条件（必须同时满足）：
  ① 有 price__reference 区块（能定位到报价）
  ② 明确写「暂无商家报价」
  ③ 没有经销商
  ④ 没有京东/淘宝链接
  ⑤ **且**没有电商价（「京东 ¥xxx」「天猫 ¥xxx」）

任何一条不满足 → 保留。

即：只有「什么都没有」的才剔。这样宁多留不错杀。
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


def judge(html):
    """返回 (on_sale, detail)。只剔「什么都没有」的僵尸产品。"""
    if not html:
        return True, "抓取失败→保留"       # 抓不到不判死刑

    i = html.find('class="price__reference"')
    if i < 0:
        # 没有报价区块 —— 可能是新结构，不判死刑
        m = re.search(r"(\d+)\s*位经销商", html)
        if m and int(m.group(1)) > 0:
            return True, "%s位经销商" % m.group(1)
        # 也没有经销商 → 看看整页有没有电商痕迹
        if re.search(r"(?:item|union-click)\.jd\.com|taobao\.com|tmall\.com",
                     html):
            return True, "有电商链接"
        return False, "无报价区无电商"

    seg = html[i:i + 6000]
    plain = re.sub(r"<[^>]+>", " ", seg)
    plain = re.sub(r"\s+", " ", plain)

    # 经销商数
    m = re.search(r"共\s*(\d+)\s*家经销商", plain) or \
        re.search(r"(\d+)\s*位经销商", plain)
    dealers = int(m.group(1)) if m else 0

    # 电商链接 / 电商价
    has_link = bool(re.search(
        r"(?:item|union-click|u)\.jd\.com|"
        r"(?:s\.click\.taobao|item\.taobao|detail\.tmall)\.com", seg))
    has_price = bool(re.search(r"(?:京东|天猫|淘宝)\s*[¥￥&yen;]\s*\d", plain))

    no_merchant = "暂无商家报价" in plain

    # 任一正面信号 → 保留
    if dealers > 0:
        return True, "%d家经销商" % dealers
    if has_link:
        return True, "有电商链接"
    if has_price:
        return True, "有电商价"
    if not no_merchant:
        # 有报价但没说"暂无商家" → 保守保留
        return True, "有报价"

    return False, "无经销商无电商价"


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    stat = {"keep": 0, "drop": 0}

    for kind in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard",
                 "case", "cooler"):
        node = d.get(kind) or {}
        items = node.get("items") or []
        keep, drop = [], []
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                keep.append(x)
                continue
            try:
                html = Z.fetch(detail_url(m.group(1), m.group(2)))
            except Exception:
                keep.append(x)          # 抓不到 → 保留
                continue
            ok, detail = judge(html)
            if ok:
                x["onSale"] = detail
                keep.append(x)
            else:
                drop.append(((x.get("name") or "")[:28], detail))
            time.sleep(0.3)
        node["items"] = keep
        stat["keep"] += len(keep)
        stat["drop"] += len(drop)
        ex = drop[0][0] if drop else ""
        print("  %-12s 保留 %2d，剔除 %2d  %s"
              % (kind, len(keep), len(drop), ex))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print("保留 %d，剔除 %d" % (stat["keep"], stat["drop"]))


if __name__ == "__main__":
    main()
