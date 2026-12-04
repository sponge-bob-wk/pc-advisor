# -*- coding: utf-8 -*-
"""系统排查并修正所有价格异常条目。

## 已发现的问题

AMD Ryzen 9 9950X3D 标价 ¥259，实际页面：
    参考报价： 价格面议
    淘宝 ￥5659          ← 真实价

我的价格提取把「价格面议」误读成数字。

## 排查方法

不靠阈值猜，而是**对每一条重新抓页面，比对价格是否一致**：

  · 页面有明确参考报价 → 和库里对不上就修正
  · 页面写「价格面议」但有电商价 → 用电商价
  · 页面价格面议且无电商价 → 标记 priceWarn（不编造）

## 范围

只查价格可疑的（同品类低于中位 25% 的），避免全量重抓太慢。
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


def parse_price(html):
    """从报价区取价格。返回 (price, basis)。"""
    i = html.find('class="price__reference"')
    if i < 0:
        return None, "无报价区"
    seg = html[i:i + 2500]

    # ① 明确的参考报价数字
    m = re.search(r'price-type">(\d+(?:\.\d+)?)<', seg)
    if m:
        return float(m.group(1)), "参考报价"

    # ② 「价格面议」时找电商价（容忍全角空格、&yen;、￥、¥）
    plain = re.sub(r"<[^>]+>", " ", seg)
    plain = plain.replace("&yen;", "¥").replace("￥", "¥")
    for label in ("京东", "淘宝", "天猫"):
        m = re.search(label + r"[\s\u3000]*¥[\s\u3000]*(\d+(?:\.\d+)?)", plain)
        if m:
            return float(m.group(1)), "%s价" % label

    # ③ 都没有
    if "价格面议" in plain:
        return None, "价格面议"
    return None, "未找到价格"


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    fixed = 0
    warned = 0
    checked = 0

    for k in KINDS:
        items = (d.get(k) or {}).get("items") or []
        ps = sorted(x["price"] for x in items if x.get("price"))
        if not ps:
            continue
        med = ps[len(ps) // 2]
        # 低于中位 25% 的都查
        suspects = [x for x in items
                    if x.get("price") and x["price"] < med * 0.25]
        if not suspects:
            continue
        print("\n--- %s：中位 ¥%.0f，可疑 %d 条 ---" % (k, med, len(suspects)))
        for x in suspects:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                continue
            checked += 1
            try:
                html = Z.fetch(
                    "https://detail.zol.com.cn/%s/index%s.shtml"
                    % (m.group(1), m.group(2)))
                np, basis = parse_price(html)
            except Exception:
                continue
            old = x.get("price")
            if np and abs(np - old) > 1:
                x["price"] = np
                x["priceRepaired"] = {"from": old, "to": np, "basis": basis}
                fixed += 1
                print("  ✓ %-32s ¥%-8s → ¥%-8s（%s）"
                      % ((x.get("name") or "")[:30], old, np, basis))
            elif np is None:
                x["priceWarn"] = basis
                warned += 1
                print("  ⚠️ %-32s ¥%-8s  %s"
                      % ((x.get("name") or "")[:30], old, basis))
            time.sleep(0.3)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 68)
    print("检查 %d 条，修正 %d 条，标记 %d 条" % (checked, fixed, warned))


if __name__ == "__main__":
    main()
