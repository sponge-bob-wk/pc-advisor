# -*- coding: utf-8 -*-
"""修正京东 id 提取：只要 8-13 位的合法商品 id。

## 发现的问题

326 条里有 156 条是 14 位的 id（如 10072867800199），明显不对。

原因：
  · `item.jd.com/(\\d+)` 优先匹配，但页面里有些 14 位 id 是广告/推荐位的
  · 真正的商品 id 在 `union-click.jd.com/jdc?e=jd_100110580225` 里（12 位）

## 京东商品 id 规律

正常商品 id 是 **8-13 位**数字。
14 位以上的是广告位/活动页，不是商品。

## 修法

① 只保留 8-13 位的 id
② 优先用 union 链接的 `e=jd_XXX`（那是 ZOL 关联的真实商品）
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

# 京东商品 id：8-13 位
_JD_OK = re.compile(r"^\d{8,13}$")


def extract_jd_ids(html):
    """从页面提取所有合法的京东商品 id，按可信度排序。"""
    if not html:
        return []

    order = []

    # ① union 链接的 e=jd_XXX —— ZOL 关联的商品，最可信
    for m in re.finditer(r"e=jd_(\d{8,13})(?!\d)", html):
        order.append((0, m.group(1)))

    # ② item.jd.com/XXX.html（只认 8-13 位）
    for m in re.finditer(r"item\.jd\.com/(\d{8,13})(?!\d)", html):
        order.append((1, m.group(1)))

    # 去重保序
    seen, out = set(), []
    for pri, pid in order:
        if pid in seen:
            continue
        seen.add(pid)
        out.append((pri, pid))
    out.sort(key=lambda x: x[0])
    return [pid for _, pid in out]


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    fixed = 0
    cleared = 0

    for kind in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard",
                 "case", "cooler"):
        items = (d.get(kind) or {}).get("items") or []
        print("--- %s (%d) ---" % (kind, len(items)))
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                x.pop("buyUrl", None)
                x.pop("buyUrlKind", None)
                cleared += 1
                continue
            try:
                html = Z.fetch(detail_url(m.group(1), m.group(2)))
            except Exception:
                x.pop("buyUrl", None)
                x.pop("buyUrlKind", None)
                cleared += 1
                continue

            ids = extract_jd_ids(html)
            if ids:
                x["buyUrl"] = "https://item.jd.com/%s.html" % ids[0]
                x["buyUrlKind"] = "jd"
                fixed += 1
            else:
                # 没有合法京东 id → 不留假链接
                x.pop("buyUrl", None)
                x.pop("buyUrlKind", None)
                cleared += 1
            time.sleep(0.3)
        print("   完成")

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print("修正 %d 条，清掉无效 %d 条" % (fixed, cleared))


if __name__ == "__main__":
    main()
