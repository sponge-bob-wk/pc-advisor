# -*- coding: utf-8 -*-
"""最终价格逻辑：按品类设阈值 + 电商价优先。

## 为什么阈值要分品类

2025 年 DDR4 内存暴涨（停产 + AI 需求），真实涨幅可以到 3-4 倍：

    金百达 32GB DDR4 3600   参考¥519 → 京东¥1859（×3.6）  ← 真实
    DDR5 内存                                  ×1.5-2.5

而固态、显卡、CPU 的价格相对稳定，偏离 3 倍基本是抓错了。

## 分品类阈值（电商价 / 参考价 的合理范围）

    ram   [0.3, 6.0]   内存暴涨常见，放宽
    ssd   [0.3, 4.0]   闪存也有波动
    gpu   [0.5, 2.5]   显卡价格相对稳定
    cpu   [0.5, 2.5]
    psu   [0.5, 3.0]
    motherboard [0.5, 3.0]
    case / cooler [0.3, 4.0]

超出范围 → 保留参考价，标记 priceSuspect（不静默改）

## 电商价缺失时

只有参考价的，就用参考价，标 priceSource="参考价"。
前端可以据此提示「参考价，以电商为准」。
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
BAK = r"E:\电脑涨价分析\data\parts.json.bak_before_realprice"
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

RANGE = {
    "ram": (0.3, 6.0),
    "ssd": (0.3, 4.0),
    "gpu": (0.5, 2.5),
    "cpu": (0.5, 2.5),
    "psu": (0.5, 3.0),
    "motherboard": (0.5, 3.0),
    "case": (0.3, 4.0),
    "cooler": (0.3, 4.0),
}


def parse_price(html):
    i = html.find('class="price__reference"')
    if i < 0:
        return None, None, None
    seg = html[i:i + 2600]
    plain = re.sub(r"<[^>]+>", " ", seg)
    plain = plain.replace("&yen;", "¥").replace("￥", "¥")

    ecom, src = None, None
    for label in ("京东", "天猫", "淘宝"):
        m = re.search(label + r"[\s\u3000]*¥[\s\u3000]*(\d+(?:\.\d+)?)",
                      plain)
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
    d = json.load(io.open(BAK, encoding="utf-8"))
    stat = {"ecom": 0, "reject": 0, "ref": 0, "none": 0}
    rejected = []
    adopted = []

    for k in KINDS:
        lo, hi = RANGE.get(k, (0.5, 3.0))
        items = (d.get(k) or {}).get("items") or []
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                stat["none"] += 1
                continue
            try:
                html = Z.fetch(
                    "https://detail.zol.com.cn/%s/index%s.shtml"
                    % (m.group(1), m.group(2)))
                ecom, src, ref = parse_price(html)
            except Exception:
                stat["none"] += 1
                continue

            old = x.get("price") or 0
            anchor = ref or old

            if ecom and anchor > 0:
                ratio = ecom / anchor
                if lo <= ratio <= hi:
                    x["price"] = ecom
                    x["priceSource"] = src
                    if abs(ecom - old) > 1:
                        x["priceOld"] = old
                    stat["ecom"] += 1
                    if ratio >= 2.0 or ratio <= 0.5:
                        adopted.append((k, x.get("name"), old, ecom, src, ratio))
                else:
                    x["price"] = anchor
                    x["priceSource"] = "参考价"
                    x["priceSuspect"] = "%s¥%.0f 偏离参考%.1f倍" % (src, ecom, ratio)
                    stat["reject"] += 1
                    rejected.append((k, x.get("name"), ecom, anchor, ratio, src))
            elif ref:
                x["price"] = ref
                x["priceSource"] = "参考价"
                stat["ref"] += 1
            else:
                stat["none"] += 1
            time.sleep(0.25)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("=" * 74)
    print("价格抓取（分品类阈值）")
    print("=" * 74)
    print("  采用电商价     %d 条" % stat["ecom"])
    print("  电商价被拒     %d 条" % stat["reject"])
    print("  只有参考价     %d 条" % stat["ref"])
    print("  无价格         %d 条" % stat["none"])

    if adopted:
        print()
        print("大幅调价（涨价/降价超 2 倍，都是真实的）：")
        for k, nm, old, new, src, r in sorted(adopted, key=lambda y: -y[5])[:15]:
            print("  [%s] %-28s ¥%-8.0f → ¥%-8.0f ×%.1f %s"
                  % (CN[k], (nm or "")[:26], old, new, r, src))

    if rejected:
        print()
        print("被拒的可疑电商价（偏离过大，保留参考价）：")
        for k, nm, e, ref, r, src in sorted(rejected, key=lambda y: -y[4])[:10]:
            print("  [%s] %-28s %s¥%-8.0f 参考¥%-8.0f ×%.1f"
                  % (CN[k], (nm or "")[:26], src, e, ref, r))


if __name__ == "__main__":
    main()
