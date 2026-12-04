# -*- coding: utf-8 -*-
"""改用真实电商价，弃用 ZOL「参考报价」。

## 用户指出的问题（2026-12-04）

「金百达银爵 32GB（2×16GB）DDR4 3600，刚刚我测试的这个打开可是 1000 多
 可不是几百块啊，看看还有没有类似的有错误的」

核实页面：

    class="price__reference">
        参考报价： ￥ 519          ← 我一直在用的，严重滞后
        京东 ¥1859               ← 用户实际看到的

ZOL 的「参考报价」是历史录入价，不代表当前售价。
内存这种波动大的品类，参考价能差 3-4 倍。

## 改法

价格优先级彻底反转：

    ① 京东 ¥xxx / 淘宝 ¥xxx（报价区内的电商价）  ← 真实售价
    ② ZOL 参考报价                              ← 仅当没有电商价时用

同时标记 priceSource，让前端/模型知道这个价格是哪来的。

## 预计影响

大量内存/固态价格会大幅上调。这才是用户真正看到的价格。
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


def parse_price(html):
    """返回 (价格, 来源)。

    ① 报价区里的电商价（京东/淘宝/天猫）—— 真实售价
    ② ZOL 参考报价 —— 兜底
    """
    i = html.find('class="price__reference"')
    if i < 0:
        return None, None
    seg = html[i:i + 2600]

    # 把标签去掉，统一货币符号
    plain = re.sub(r"<[^>]+>", " ", seg)
    plain = plain.replace("&yen;", "¥").replace("￥", "¥")

    # ① 电商价优先
    for label in ("京东", "天猫", "淘宝"):
        m = re.search(label + r"[\s\u3000]*¥[\s\u3000]*(\d+(?:\.\d+)?)",
                      plain)
        if m:
            v = float(m.group(1))
            if v >= 10:                     # 过滤掉明显异常值
                return v, label

    # ② 参考报价兜底
    m = re.search(r'price-type">(\d+(?:\.\d+)?)<', seg)
    if m:
        return float(m.group(1)), "参考价"

    return None, None


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    stat = {"ecom": 0, "ref": 0, "same": 0, "none": 0}
    big_changes = []

    for k in KINDS:
        items = (d.get(k) or {}).get("items") or []
        changed = 0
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
                np, src = parse_price(html)
            except Exception:
                stat["none"] += 1
                continue

            old = x.get("price") or 0
            if not np:
                stat["none"] += 1
                continue

            if src in ("京东", "淘宝", "天猫"):
                stat["ecom"] += 1
            else:
                stat["ref"] += 1

            if abs(np - old) > 1:
                ratio = np / old if old else 0
                x["price"] = np
                x["priceSource"] = src
                x["priceOld"] = old
                changed += 1
                if ratio >= 1.5 or (0 < ratio <= 0.66):
                    big_changes.append((k, x.get("name"), old, np, src, ratio))
            else:
                stat["same"] += 1
                x["priceSource"] = src
            time.sleep(0.25)
        if changed:
            print("  %-6s 改价 %d 条" % (CN[k], changed))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 74)
    print("价格来源统计")
    print("=" * 74)
    print("  用电商价（真实售价） %d 条" % stat["ecom"])
    print("  只有参考价（兜底）   %d 条" % stat["ref"])
    print("  价格未变            %d 条" % stat["same"])
    print("  无价格              %d 条" % stat["none"])

    if big_changes:
        print()
        print("=" * 74)
        print("变动最大的 %d 条（这就是用户看到的价格差异）" % len(big_changes))
        print("=" * 74)
        for k, nm, old, np, src, ratio in sorted(
                big_changes, key=lambda y: -y[5])[:20]:
            print("  [%s] %-30s ¥%-8.0f → ¥%-8.0f (×%.1f, %s)"
                  % (CN[k], (nm or "")[:28], old, np, ratio, src))


if __name__ == "__main__":
    main()
