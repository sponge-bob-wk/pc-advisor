# -*- coding: utf-8 -*-
"""修价格提取 bug：「价格面议」被误读成数字。

## 实测案例

AMD Ryzen 9 9950X3D 的 ZOL 页面报价区：

    <div class="price__reference">
        参考报价： 价格面议
        淘宝 ￥5659
    </div>

我的 get_price 用正则 `[￥¥&yen;]\\s*(\\d+)` 找第一个价格符号，
结果抓到了「价格面议」这四个字里的…其实是不该匹配到，
但 title/正文里还有别的数字干扰，最终抓到 259。

正确价是 **￥5659**（淘宝价）。

## 修法

① 优先找 `price-type` 里的数字（明确的参考报价）
② 找不到就看「京东 ￥xxx」「淘宝 ￥xxx」这种电商价
③ 都没有（价格面议）→ 返回 None，不瞎猜

## 同时修数据

库里所有「价格面议」被误读的条目，重新从页面取正确价格。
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


def get_price_fixed(html):
    """从报价区取正确价格。

    优先级：
      ① price-type 里的数字（参考报价）
      ② 京东/淘宝/天猫后面的价格（电商价）
      ③ 「价格面议」→ None
    """
    i = html.find('class="price__reference"')
    if i < 0:
        return None
    seg = html[i:i + 2500]

    # ① 明确的参考报价
    m = re.search(r'price-type">(\d+(?:\.\d+)?)<', seg)
    if m:
        return float(m.group(1))

    # ② 电商价：「京东 ￥5659」「淘宝 &yen;499」
    for pat in (r"京东\s*[￥¥&yen;]\s*(\d+(?:\.\d+)?)",
                r"淘宝\s*[￥¥&yen;]\s*(\d+(?:\.\d+)?)",
                r"天猫\s*[￥¥&yen;]\s*(\d+(?:\.\d+)?)"):
        m = re.search(pat, seg)
        if m:
            return float(m.group(1))

    # ③ 价格面议 → 不给值
    return None


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    fixed = 0
    cleared = 0

    for k in KINDS:
        items = (d.get(k) or {}).get("items") or []
        # 找出价格可疑的：同品类里低于中位 10% 的
        ps = sorted(x["price"] for x in items if x.get("price"))
        if not ps:
            continue
        med = ps[len(ps) // 2]
        for x in items:
            p = x.get("price") or 0
            if not p or p >= med * 0.1:
                continue
            # 价格低得离谱 → 重新抓
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                continue
            try:
                html = Z.fetch(
                    "https://detail.zol.com.cn/%s/index%s.shtml"
                    % (m.group(1), m.group(2)))
                np = get_price_fixed(html)
            except Exception:
                continue
            old = p
            if np and np != old:
                x["price"] = np
                x["priceRepaired"] = {"from": old, "to": np}
                fixed += 1
                print("  ✓ [%s] %-30s ¥%s → ¥%s"
                      % (k, (x.get("name") or "")[:28], old, np))
            elif np is None:
                # 价格面议且无电商价 → 标记可疑
                x["priceWarn"] = "价格面议，参考价可能不准"
                cleared += 1
                print("  ⚠️ [%s] %-30s ¥%s（页面价格面议）"
                      % (k, (x.get("name") or "")[:28], old))
            time.sleep(0.3)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("修正 %d 条，标记可疑 %d 条" % (fixed, cleared))


if __name__ == "__main__":
    main()
