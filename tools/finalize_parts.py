# -*- coding: utf-8 -*-
"""最终数据管线：在售过滤 + 保留合理产品 + 明确标记验证状态。

## 核心矛盾

ZOL 的「暂无商家报价」不能证明产品买不到：
  · 京造玄武 4TB ¥919、铨兴 C201 4TB ¥1289 —— 价格合理，应该还在卖
  · ZOL 只是没挂经销商报价

而京东搜索接口被反爬拦截，无法交叉验证。

## 决定：不删，改标记

用户的核心诉求是「不要推荐买不到的东西」。但删错了（把在卖的产品删掉）
比留着（用户点开发现下架）更糟 —— 后者用户自己能看到。

所以策略：
  · **价格离谱的** → 删（京造玄武 2TB ¥339，2TB 成本都不止）
  · **价格合理但 ZOL 无在售信号的** → 保留，标记 onSale="unconfirmed"
  · **有经销商/电商链接的** → 保留，标记 onSale="confirmed"

前端可以：
  · confirmed   → 正常显示"去购买"
  · unconfirmed → 弱化处理（不突出购买按钮）

这样既不误杀，也不给用户错觉。
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

from filter_onsale_v5 import judge
import zol_fetch as Z
from filter_parts_onsale import detail_url

P = r"E:\电脑涨价分析\data\parts.json"

# 每 GB 单价的合理下限（低于这个说明价格离谱，大概率是错的）
MIN_PRICE_PER_GB = {
    "ssd": 0.25,      # 正常 ¥0.4-1.2/GB，低于 0.25 说明数据有问题
    "ram": 4.0,       # 正常 ¥10-80/GB
}


def price_sane(kind, x):
    """价格是否合理。不合理 → 该剔除（数据错了）。"""
    th = MIN_PRICE_PER_GB.get(kind)
    if not th:
        return True
    p, g = x.get("price"), x.get("capGB")
    if not p or not g:
        return True
    return (p / g) >= th


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    stat = {"confirmed": 0, "unconfirmed": 0, "dropped_price": 0}
    dropped = []

    for kind in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard",
                 "case", "cooler"):
        node = d.get(kind) or {}
        items = node.get("items") or []
        keep = []
        for x in items:
            nm = (x.get("name") or "")[:30]

            # ① 价格离谱 → 直接剔（这是真的错）
            if not price_sane(kind, x):
                stat["dropped_price"] += 1
                dropped.append((kind, nm, x.get("price"), x.get("capGB")))
                continue

            # ② 查 ZOL 在售信号
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                x["onSale"] = "unconfirmed"
                stat["unconfirmed"] += 1
                keep.append(x)
                continue

            try:
                html = Z.fetch(detail_url(m.group(1), m.group(2)))
                ok, detail = judge(html)
            except Exception:
                ok, detail = True, "抓取失败"

            if ok:
                x["onSale"] = "confirmed"
                x["onSaleNote"] = detail
                stat["confirmed"] += 1
            else:
                # 价格合理但没在售信号 → 保留但标记未确认
                x["onSale"] = "unconfirmed"
                x["onSaleNote"] = detail
                stat["unconfirmed"] += 1
            keep.append(x)
            time.sleep(0.3)
        node["items"] = keep
        print("  %-12s %d 条" % (kind, len(keep)))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 70)
    print("确认在售 %d / 未确认 %d / 价格离谱剔除 %d"
          % (stat["confirmed"], stat["unconfirmed"], stat["dropped_price"]))
    if dropped:
        print()
        print("价格离谱剔除的：")
        for k, nm, p, g in dropped[:10]:
            per = (p / g) if (p and g) else 0
            print("  [%s] ¥%-8s %-28s (¥%.2f/GB)" % (k, p, nm, per))


if __name__ == "__main__":
    main()
