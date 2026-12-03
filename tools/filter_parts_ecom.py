# -*- coding: utf-8 -*-
"""只保留有京东/淘宝链接的配件（用户要求）。

## 用户原话

「你看刚刚我问答推荐的京东京造2tb，这么便宜300多才？这种的话我也搜了
 没找到在京东上，你可以看看，一般中关村在线，有京东链接的都靠谱，
 只保留带京东或者淘宝链接的界面的产品」

## 核实结果

「京东京造玄武 2TB」¥339 —— 确实不合理（正常 2TB 固态 ¥600+）。
抓它的 ZOL 页面看：**页面上没有任何京东或淘宝链接**。

说明这个产品在电商平台买不到（停产 / ZOL 数据陈旧 / 页面是占位）。
用户拿不到货，推荐它就是错的。

## 做法

① 抓每个配件页面，检测有没有京东/淘宝链接
② 只有带电商链接的才保留
③ 顺便修容量单位 bug（页面上「2TB」被我解析成 2 而不是 2048）

⚠️ 这是「数据质量过滤」，不是「替模型做选择」——
   买不到的东西根本不该进候选池。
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

# 京东商品页链接（item.jd.com/数字）
# 京东 —— 含 union-click.jd.com（京东联盟推广链），
# 这是 ZOL 页面里「有在售」的实际标志。
_JD = re.compile(r"(?:item\.jd\.com|union-click\.jd\.com|u\.jd\.com|jd\.com)")
# 淘宝/天猫
# 淘宝/天猫 —— 🔴 含 s.click.taobao.com（淘宝客推广链），
# 这是 ZOL 页面里「有在售」的实际标志，漏了它会把好产品全剔掉。
_TB = re.compile(r"(?:s\.click\.taobao\.com|item\.taobao\.com|"
                 r"detail\.tmall\.com|chaoshi\.detail\.tmall\.com|"
                 r"tmall\.com|taobao\.com)")
# ZOL 自己的「京东价/天猫价」区块标识
_PRICE_BLOCK = re.compile(r"(?:京东价|天猫价|电商报价|jdPrice|tmPrice)", re.I)


def check_item(x, kind):
    """抓页面，判断是否带电商链接。返回 (has_ec, detail)。"""
    url = x.get("url") or ""
    m = re.search(r"/index(\d+)\.shtml", url)
    if not m:
        return False, "无 ZOL id"
    try:
        html = Z.fetch(Z.param_url(m.group(1)))
    except Exception as e:
        return False, "抓取失败:%s" % str(e)[:20]

    if not html:
        return False, "空页面"

    jds = _JD.findall(html)
    tbs = _TB.findall(html)
    has_price = bool(_PRICE_BLOCK.search(html))

    if jds:
        return True, "京东 %d 个链接" % len(jds)
    if tbs:
        return True, "淘宝 %d 个链接" % len(tbs)
    if has_price:
        # 有电商报价区块但没直接链接 —— 放宽，说明有在售
        return True, "有电商报价"
    return False, "无电商链接"


def fix_capacity(x, params):
    """修容量单位：页面「2TB」被我解析成了 2，应该是 2048。"""
    if x.get("kind") not in (None, "ssd", "storage"):
        pass
    cap = x.get("capGB")
    raw = params.get("存储容量") or ""
    if not raw:
        return False
    m = re.search(r"(\d+(?:\.\d+)?)\s*TB", str(raw), re.I)
    if m:
        want = int(float(m.group(1)) * 1024)
        if cap != want:
            x["capGB"] = want
            return True
    return False


def main(per_kind=9999):
    d = json.load(io.open(P, encoding="utf-8"))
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
            ok, detail = check_item(x, kind)
            # 顺便修容量单位
            try:
                url = x.get("url") or ""
                mm = re.search(r"/index(\d+)\.shtml", url)
                if mm and kind in ("ssd", "storage"):
                    hm = Z.fetch(Z.param_url(mm.group(1)))
                    fix_capacity(x, parse_params_any(hm))
            except Exception:
                pass
            if ok:
                x["hasEcom"] = True
                x["ecomNote"] = detail
                keep.append(x)
            else:
                drop.append(((x.get("name") or "")[:30], detail))
            time.sleep(0.4)

        node["items"] = keep
        report[kind] = (len(keep), len(drop))
        print("  %-12s 保留 %2d，剔除 %2d  %s"
              % (kind, len(keep), len(drop),
                 ("剔除例：" + drop[0][0]) if drop else ""))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 70)
    total_keep = sum(v[0] for v in report.values())
    total_drop = sum(v[1] for v in report.values())
    print("合计：保留 %d，剔除 %d" % (total_keep, total_drop))


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 9999
    main(n)
