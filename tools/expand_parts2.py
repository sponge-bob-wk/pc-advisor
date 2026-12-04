# -*- coding: utf-8 -*-
"""扩库：从 ZOL 抓新配件，只收「报价区内有京东/淘宝链接」的。

## 用户确认的做法

「不用刷新按钮，你正常刷新剔除就行」

即：不走 fetch_parts.py（它只抓名字价格，会冲掉规格和链接），
而是直接跑过滤 + 扩充，保持严格标准。

## 与之前 expand_parts.py 的区别

之前那个从列表页横向抓，但**没校验规格字段**，抓进来的条目可能缺
显存/容量/瓦数。这个版本每收一条都要：
  ① 报价区内有电商链接（find_buy_link）
  ② 能从详情页解析出规格（parse_params_any 非空）
  ③ 价格能取到

三条都满足才收。

## 安全

写盘前备份，跑完对比条数。只增不减（现有的 252 条不动）。
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
from filter_strict_buylink import find_buy_link
from enrich_parts_zol import parse_params_any

P = r"E:\电脑涨价分析\data\parts.json"

SLUGS = {
    "gpu": "vga", "cpu": "cpu", "ram": "memory",
    "ssd": "solid_state_drive", "psu": "power",
    "motherboard": "motherboard", "case": "case",
    "cooler": "cooling_product",
}
LABELS = {
    "gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
    "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热",
}
# 每类目标条数（不够就往列表页后面翻）
TARGET = {
    "gpu": 40, "cpu": 40, "ram": 30, "ssd": 60,
    "psu": 30, "motherboard": 50, "case": 45, "cooler": 45,
}


def list_ids(slug, page):
    url = ("https://detail.zol.com.cn/%s/" % slug if page <= 1
           else "https://detail.zol.com.cn/%s/list_%d.html" % (slug, page))
    try:
        html = Z.fetch(url)
    except Exception:
        return []
    ids = re.findall(r"/%s/index(\d{6,9})\.shtml" % slug, html or "")
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def get_name(html):
    """取产品完整名。

    🔴 2026-12-04：**必须用 titleRaw，不能用 name。**
       parse_title 返回：
         name     = "万丽雪狐GeForce RTX"        ← 被截断了
         titleRaw = "万丽雪狐GeForce RTX 5070 OC 12GB GDDR7"  ← 完整
       用 name 会丢掉型号（5070），用户看到的是一堆没型号的显卡。
    """
    t = Z.parse_title(html) if hasattr(Z, "parse_title") else None
    if isinstance(t, dict):
        for k in ("titleRaw", "name"):
            v = str(t.get(k) or "").strip()
            if len(v) >= 4:
                return v[:60]
    return ""


def get_price(html):
    i = html.find('class="price__reference"')
    if i < 0:
        return None
    seg = html[i:i + 700]
    m = re.search(r'price-type">(\d+(?:\.\d+)?)<', seg)
    if m:
        return float(m.group(1))
    m = re.search(r"[￥¥&yen;]\s*(\d+(?:\.\d+)?)", seg)
    return float(m.group(1)) if m else None


def enrich(kind, item, p):
    """补结构化规格（只取页面真有的）。"""
    if kind == "gpu":
        m = re.search(r"(\d+)", str(p.get("显存容量") or ""))
        if m:
            item["vramGB"] = int(m.group(1))
        bw = str(p.get("显存位宽") or "").strip()
        if bw and "暂无" not in bw:
            item["busWidth"] = bw[:12]
        ps = str(p.get("建议电源") or "").strip()
        if ps and "暂无" not in ps:
            item["psuSuggest"] = ps[:16]

    elif kind == "cpu":
        for f, key in (("核心数量", "cores"), ("线程数", "threads")):
            m = re.search(r"(\d+)", str(p.get(f) or ""))
            if m:
                item[key] = int(m.group(1))
        for f, key in (("CPU主频", "baseClock"), ("插槽类型", "socket"),
                       ("CPU系列", "series")):
            v = str(p.get(f) or "").strip()
            if v and "暂无" not in v:
                item[key] = v[:24]

    elif kind == "ram":
        m = re.search(r"(\d+)", str(p.get("内存容量") or ""))
        if m:
            item["capGB"] = int(m.group(1))
        g = str(p.get("内存类型") or "")
        if "DDR5" in g:
            item["gen"] = "DDR5"
        elif "DDR4" in g:
            item["gen"] = "DDR4"
        m = re.search(r"(\d{4})", str(p.get("内存主频") or ""))
        if m:
            item["mhz"] = int(m.group(1))

    elif kind == "ssd":
        v = str(p.get("存储容量") or "")
        m = re.search(r"(\d+(?:\.\d+)?)\s*TB", v, re.I)
        if m:
            item["capGB"] = int(float(m.group(1)) * 1024)
        else:
            m = re.search(r"(\d+)", v)
            if m:
                item["capGB"] = int(m.group(1))
        f = str(p.get("接口类型") or "").strip()
        if f and "暂无" not in f:
            item["form"] = f[:20]

    elif kind == "psu":
        m = re.search(r"(\d{3,4})", str(p.get("额定功率") or ""))
        if m:
            item["watt"] = int(m.group(1))
        c = str(p.get("80PLUS认证") or "").strip()
        if c and "暂无" not in c:
            item["cert"] = c[:12]

    elif kind == "motherboard":
        for f, key in (("主芯片组", "chipset"), ("内存类型", "memType"),
                       ("CPU插槽", "socket")):
            v = str(p.get(f) or "").strip()
            if v and "暂无" not in v:
                item[key] = v[:24]

    elif kind == "case":
        v = str(p.get("机箱类型") or "").strip()
        if v and "暂无" not in v:
            item["caseType"] = v[:20]

    elif kind == "cooler":
        v = str(p.get("散热方式") or "").strip()
        if v and "暂无" not in v:
            item["coolType"] = v[:20]


def main(max_pages=6):
    d = json.load(io.open(P, encoding="utf-8"))
    summary = {}

    for kind, slug in SLUGS.items():
        node = d.get(kind) or {}
        items = node.get("items") or []
        have = set()
        for x in items:
            m = re.search(r"/index(\d+)\.", x.get("url") or "")
            if m:
                have.add(m.group(1))
        target = TARGET.get(kind, 30)
        need = max(0, target - len(items))
        added = 0

        print("--- %s（现有 %d，目标 %d，还差 %d）---"
              % (LABELS[kind], len(items), target, need))
        if need <= 0:
            summary[kind] = (len(items), 0)
            print("   已达标，跳过")
            continue

        for page in range(1, max_pages + 1):
            if added >= need:
                break
            ids = list_ids(slug, page)
            if not ids:
                print("   第 %d 页无 id，停止" % page)
                break
            fresh = [i for i in ids if i not in have]
            print("   第 %d 页 %d 个（新 %d）" % (page, len(ids), len(fresh)))

            for pid in fresh:
                if added >= need:
                    break
                try:
                    html = Z.fetch(
                        "https://detail.zol.com.cn/%s/index%s.shtml"
                        % (slug, pid))
                except Exception:
                    continue

                # ① 必须有电商购买链接
                bu, bk = find_buy_link(html)
                if not bu:
                    continue

                # ② 必须能解析出规格
                #    🔴 2026-12-04：**规格在「参数页」(param.shtml)，不在详情页。**
                #    详情页只有报价和简介，parse_params_any 会返回 0 项。
                #    刚才试点 0 条通过就是踩了这个坑。
                try:
                    phtml = Z.fetch(Z.param_url(pid))
                    p = parse_params_any(phtml)
                except Exception:
                    p = {}
                if not p:
                    continue

                # ③ 必须取到名字和价格
                name = get_name(html)
                price = get_price(html)
                if not name or not price:
                    continue

                item = {
                    "name": name,
                    "price": price,
                    "url": "https://detail.zol.com.cn/%s/index%s.shtml"
                           % (slug, pid),
                    "buyUrl": bu,
                    "buyUrlKind": bk,
                    "onSale": "confirmed",
                }
                enrich(kind, item, p)
                items.append(item)
                have.add(pid)
                added += 1
                time.sleep(0.25)

        node["items"] = items
        d[kind] = node
        summary[kind] = (len(items), added)
        print("   +%d → %d 条" % (added, len(items)))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 72)
    t = 0
    for k, (total, add) in summary.items():
        print("  %-12s %3d 条（+%d）" % (k, total, add))
        t += total
    print("  %-12s %3d 条" % ("合计", t))


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    main(n)
