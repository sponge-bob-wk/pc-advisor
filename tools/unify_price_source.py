# -*- coding: utf-8 -*-
"""保证金口径一致：要么全用电商价，要么全用参考价。

## 发现的口径混乱

    金百达 32GB DDR4   参考¥519 → 用了京东¥1859
    金百达 16GB DDR4   参考¥399 → 用了参考¥269（还是更旧的）
    金百达 8GB DDR4    参考¥145 → 用了参考¥145

同一个牌子，32G 是电商价、16G 是参考价，**口径不统一**，
导致「8G 比 16G 贵」「16G 比 32G 贵」这种倒挂。

## 正确做法

优先统一到**电商价**。没有电商价的，用参考价但标记出来。

对于只有参考价的条目，参考价也不一定准（16G 库里 ¥269 但页面 ¥399），
必须重新从页面抓最新的参考价。

## 结果

每条都有明确 priceSource，口径可查。
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z

P = r"E:\电脑涨价分析\data\parts.json"
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

RANGE = {
    "ram": (0.3, 6.0), "ssd": (0.3, 4.0), "gpu": (0.5, 2.5),
    "cpu": (0.5, 2.5), "psu": (0.5, 3.0), "motherboard": (0.5, 3.0),
    "case": (0.3, 4.0), "cooler": (0.3, 4.0),
}


def parse_all(html):
    """返回 (电商价, 来源, 参考价)。"""
    i = html.find('class="price__reference"')
    if i < 0:
        return None, None, None
    seg = html[i:i + 2600]
    plain = re.sub(r"<[^>]+>", " ", seg)
    plain = plain.replace("&yen;", "¥").replace("￥", "¥")

    ecom, src = None, None
    for label in ("京东", "天猫", "淘宝"):
        m = re.search(label + r"[\s\u3000]*¥[\s\u3000]*(\d+(?:\.\d+)?)", plain)
        if m:
            v = float(m.group(1))
            if v >= 10:
                ecom, src = v, label
                break

    ref = None
    m = re.search(r'price-type">(\d+(?:\.\d+)?)<', seg)
    if m:
        ref = float(m.group(1))
    return ecom, src, ref


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    updated = 0
    refreshed_ref = 0

    for k in KINDS:
        lo, hi = RANGE.get(k, (0.5, 3.0))
        items = (d.get(k) or {}).get("items") or []
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                continue
            try:
                html = Z.fetch(
                    "https://detail.zol.com.cn/%s/index%s.shtml"
                    % (m.group(1), m.group(2)))
                ecom, src, ref = parse_all(html)
            except Exception:
                continue

            old = x.get("price") or 0
            anchor = ref or old

            if ecom and anchor > 0 and lo <= ecom / anchor <= hi:
                # 有可信电商价 → 用它
                if abs(ecom - old) > 1:
                    updated += 1
                x["price"] = ecom
                x["priceSource"] = src
            elif ref and abs(ref - old) > 1:
                # 没电商价 → 用最新参考价（刷新旧数据）
                x["price"] = ref
                x["priceSource"] = "参考价"
                refreshed_ref += 1
            else:
                x.setdefault("priceSource", "参考价")
            time.sleep(0.25)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("改价 %d 条，刷新参考价 %d 条" % (updated, refreshed_ref))
    print()
    ram = (d.get("ram") or {}).get("items") or []
    print("内存最终价格：")
    for x in sorted(ram, key=lambda y: y.get("price") or 0):
        print("  ¥%-8.0f %-38s [%s]"
              % (x.get("price") or 0, (x.get("name") or "")[:36],
                 x.get("priceSource") or "-"))


if __name__ == "__main__":
    main()
