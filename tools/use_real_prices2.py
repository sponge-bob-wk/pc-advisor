# -*- coding: utf-8 -*-
"""修正电商价抓取：区分「单品价」和「套装/系列价」。

## 发现的新问题

改用电商价后，出现更离谱的：

    金百达银爵 8G DDR4 3600    ¥145 → ¥1929（×13.3, 天猫）
    金百达银爵 16GB DDR4 3600  ¥269 → ¥1929（×7.2, 天猫）

8G 和 16G 都是 ¥1929 —— 明显抓错了：
ZOL 页面上的「天猫 ¥1929」是**该系列的套装价**（比如 32G×2 套装），
不是这条 8G 单条的价格。

## 判据

电商价必须和参考价在**同一数量级**（±3 倍以内）才可信：

  · 电商价 / 参考价 在 [0.4, 3.0] → 采用电商价
  · 超出这个范围 → 保留参考价，标 priceSuspect
    （宁可显示旧参考价，也不显示明显错的电商价）

## 为什么用参考价做锚

参考价虽然不是最新，但数量级是对的（8G 内存不会标成 ¥1929）。
电商价如果偏离参考价 3 倍以上，更可能是抓错了套餐/系列价。

## 处理

回滚这一次改价，用带锚点校验的逻辑重跑。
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

RATIO_LO, RATIO_HI = 0.4, 3.0


def parse_price(html):
    """返回 (电商价, 来源, 参考价)。"""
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
    # 从改价前的备份开始
    d = json.load(io.open(BAK, encoding="utf-8"))

    stat = {"ecom_ok": 0, "ecom_reject": 0, "ref_only": 0, "none": 0}
    rejected = []

    for k in KINDS:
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

            # 用参考价做锚，判断电商价是否可信
            anchor = ref or old
            if ecom and anchor and anchor > 0:
                ratio = ecom / anchor
                if RATIO_LO <= ratio <= RATIO_HI:
                    x["price"] = ecom
                    x["priceSource"] = src
                    if abs(ecom - old) > 1:
                        x["priceOld"] = old
                    stat["ecom_ok"] += 1
                else:
                    # 电商价偏离太多 → 不可信，保留参考价
                    x["price"] = anchor
                    x["priceSource"] = "参考价"
                    x["priceSuspect"] = "%s价¥%.0f 偏离参考价%.1f倍" % (
                        src, ecom, ratio)
                    stat["ecom_reject"] += 1
                    rejected.append((k, x.get("name"), ecom, anchor, ratio, src))
            elif ref:
                x["price"] = ref
                x["priceSource"] = "参考价"
                stat["ref_only"] += 1
            else:
                stat["none"] += 1
            time.sleep(0.25)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("=" * 74)
    print("价格抓取结果（带锚点校验）")
    print("=" * 74)
    print("  采用电商价       %d 条" % stat["ecom_ok"])
    print("  电商价偏离被拒   %d 条（保留参考价）" % stat["ecom_reject"])
    print("  只有参考价       %d 条" % stat["ref_only"])
    print("  无价格           %d 条" % stat["none"])

    if rejected:
        print()
        print("被拒的电商价（抓错了套装/系列价）：")
        for k, nm, ecom, ref, ratio, src in sorted(
                rejected, key=lambda y: -y[4])[:18]:
            print("  [%s] %-28s %s¥%-8.0f 参考¥%-8.0f ×%.1f"
                  % (CN[k], (nm or "")[:26], src, ecom, ref, ratio))


if __name__ == "__main__":
    main()
