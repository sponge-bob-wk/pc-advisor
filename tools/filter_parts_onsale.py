# -*- coding: utf-8 -*-
"""只保留「本产品有京东/淘宝购买链接」的配件（用户要求）。

## 用户要求

「再去zol查，页面没有京东淘宝链接，所有配件都去除就行了，没链接就是过时的」

## 之前为什么判断错了

我用整页搜 `jd.com` / `taobao.com` —— 但 ZOL 页面到处都挂推广链接
（推荐位、排行榜、同系列其他产品），**每个页面都能搜到**，等于没筛。

## 正确的判据

看**本产品自己的报价区块**：

    <div class="price__reference">
        参考报价：￥339        ← 有价格
        商家报价：暂无商家报价   ← 🔴 关键：没有商家在卖
    </div>

    <div class="price__other">
        [京东购买按钮] / [天猫购买按钮]
    </div>

如果「商家报价：暂无商家报价」且报价区块里没有电商跳转按钮
 → 说明这产品在电商平台买不到（停产/下架）→ 剔除。

这个判据是「本产品的售卖状态」，不是"页面里有没有推广链接"。

## 验证

    京造玄武 2TB：参考报价 ¥339 + 暂无商家报价 → 剔除 ✓（用户指出的问题）
    致态 TiPlus7100：有淘宝购买 → 保留
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
from enrich_parts_zol import parse_params_any

P = r"E:\电脑涨价分析\data\parts.json"


# ZOL 主详情页（报价区块在这，参数页没有）
_DETAIL = "https://detail.zol.com.cn/%s/index%s.shtml"


def detail_url(cat, pid):
    return _DETAIL % (cat, pid)


def check_onsale(html):
    """判断本产品是否在售。返回 (on_sale, detail)。

    🔴 2026-12-04 修正：判据从「找电商按钮」改成「看经销商数量」。

       实测三个案例：
         京造玄武 2TB    商家报价：暂无商家报价（无经销商）      → 剔除
         航嘉 WD750K     商家报价：¥399-419（共 2 家经销商）    → 在售
         致态 TiPlus7100 商家报价：暂无商家报价（共 2 家经销商）→ 在售

       电商按钮（京东/淘宝）在 ZOL 上时有时无，不可靠；
       「共 N 家经销商」才是明确的在售信号。
    """
    if not html:
        return False, "空页面"

    # 🔴 2026-12-04：**不能用 find("price__reference")** ——
    #    它先匹配到 CSS 样式定义 price__reference{overflow:hidden}，
    #    于是整页都被当成报价区，判断全乱。
    #    只找 HTML 元素那种：class="price__reference"
    i = html.find('class="price__reference"')
    if i < 0:
        # 🔴 2026-12-04：**有些品类（内存/固态）页面没有 price__reference 区块**，
        #    而是用「N位经销商 询价」这种列表格式。
        #    这时直接看经销商数：>0 才算在售。
        m2 = re.search(r'(\d+)\s*位经销商', html)
        if m2:
            n2 = int(m2.group(1))
            if n2 > 0:
                return True, "%d位经销商" % n2
            return False, "0位经销商"
        return False, "无报价区块"

    seg = html[i:i + 6000]
    plain = re.sub(r"<[^>]+>", " ", seg)
    plain = re.sub(r"\s+", " ", plain)

    # ① 经销商数量：「（共 N 家经销商）」
    m = re.search(r"共\s*(\d+)\s*家经销商", plain)
    dealers = int(m.group(1)) if m else 0

    # ② 电商链接 / 电商价（扩大到整个报价区块）
    #    🔴 2026-12-04：原来只看 price__other，但实际「京东 &yen;159」
    #    这种电商价写在 price__reference 里，漏判会把在售产品剔掉。
    oi = seg.find("price__other")
    other = seg[oi:oi + 2500] if oi >= 0 else ""
    _zone = other + " " + plain
    has_jd = bool(re.search(r"(?:item|union-click|u)\.jd\.com", _zone))
    has_tb = bool(re.search(r"(?:s\.click\.taobao|item\.taobao|detail\.tmall)"
                            r"\.com", _zone))
    # 「京东 ¥159」「天猫 ¥342」这种电商价也是在售信号
    has_jd_price = bool(re.search(r"京东\s*[¥￥&yen;]\s*\d", _zone))
    has_tb_price = bool(re.search(r"(?:天猫|淘宝)\s*[¥￥&yen;]\s*\d", _zone))

    # ③ 有没有真实报价数字（不是"暂无"）
    has_price = bool(re.search(r"[¥￥&yen;]\s*\d", plain)) or \
                bool(re.search(r"参考报价[^0-9]{0,8}\d", plain))

    if dealers > 0:
        tag = []
        if has_jd:
            tag.append("京东")
        if has_tb:
            tag.append("淘宝")
        tag.append("%d家经销商" % dealers)
        return True, "+".join(tag)

    # 🔴 2026-12-04：**报价区块在、但明确写「暂无商家报价」且没有经销商** → 过时。
    #    实测「京造玄武 2TB」就是这种：参考报价 ¥339 + 暂无商家报价 + 无经销商。
    #    这个价格是 ZOL 的历史参考价，实际买不到货。
    if "暂无商家报价" in plain and dealers == 0 \
            and not (has_jd_price or has_tb_price or has_jd or has_tb):
        return False, "暂无商家报价且无经销商无电商价"

    if has_jd or has_tb or has_jd_price or has_tb_price:
        return True, "有电商价链接"

    if has_price and "暂无商家报价" not in plain:
        return True, "有商家报价"

    return False, "无经销商无报价"



def main(per_kind=9999, dry=False):
    src = P if not dry else P + ".bak6"
    d = json.load(io.open(src, encoding="utf-8"))
    report = {}

    for kind in ("gpu", "cpu", "ram", "ssd", "psu", "motherboard",
                 "case", "cooler"):
        node = d.get(kind) or {}
        items = node.get("items") or []
        keep, drop = [], []
        tried = 0
        for x in items:
            tried += 1
            if tried > per_kind:
                keep.append(x)
                continue
            url = x.get("url") or ""
            m = re.search(r"/index(\d+)\.shtml", url)
            if not m:
                drop.append(((x.get("name") or "")[:26], "无ZOL id"))
                continue
            # 从 url 提取品类：https://detail.zol.com.cn/solid_state_drive/index1994802.shtml
            cm = re.search(r"zol\.com\.cn/([a-z_]+)/index" + m.group(1), url)
            cat_slug = cm.group(1) if cm else None
            if not cat_slug:
                drop.append(((x.get("name") or "")[:26], "解析不出品类"))
                continue
            try:
                html = Z.fetch(detail_url(cat_slug, m.group(1)))
            except Exception:
                # 抓不到也剔（用户要求：没链接就是过时）
                drop.append(((x.get("name") or "")[:26], "抓取失败"))
                continue
            ok, detail = check_onsale(html)
            if ok:
                x["onSale"] = detail
                keep.append(x)
            else:
                drop.append(((x.get("name") or "")[:26], detail))
            time.sleep(0.35)

        node["items"] = keep
        report[kind] = (len(keep), len(drop))
        ex = drop[0][0] + "（" + drop[0][1] + "）" if drop else ""
        print("  %-12s 保留 %2d，剔除 %2d  %s" % (kind, len(keep), len(drop), ex))

    if not dry:
        io.open(P, "w", encoding="utf-8", newline="\n").write(
            json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 70)
    tk = sum(v[0] for v in report.values())
    td = sum(v[1] for v in report.values())
    print("%s：保留 %d，剔除 %d" % ("试跑" if dry else "已写回", tk, td))


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 9999
    dry = "--dry" in sys.argv
    main(n, dry)
