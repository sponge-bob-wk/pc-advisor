# -*- coding: utf-8 -*-
"""从 ZOL 列表页扩充配件库：只收有京东/淘宝购买链接的。

## 背景

严格执行「页面无电商购买链接就剔除」后，配件从 389 条降到 252 条：

    gpu  20 · cpu 34 · ram  13 · ssd  46
    psu  17 · mb  46 · case 36 · cooler 40

内存只剩 13 条、显卡只剩 20 条，装机时选择太少。
用户要求：「不够用的话咱就继续去zol采集符合要求的，有京东或者淘宝链接的」

## 做法

① 从 ZOL **列表页**横向抓取（不是详情页）—— 一页 70+ 个产品 id
② 每个 id 进详情页，检查报价区有没有京东/淘宝链接
③ 有的就收进库，抓参数 + 抓链接
④ 去重（按 ZOL id）

## ZOL 列表页格式（项目里 zol_fetch 已验证）

    https://detail.zol.com.cn/{cat}/             第 1 页
    https://detail.zol.com.cn/{cat}/list_N.html  第 N 页

品类 slug：
    vga（显卡） cpu（CPU） memory（内存） solid_state_drive（固态）
    power（电源） motherboard（主板） case（机箱） cooling_product（散热）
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
    "gpu": "vga",
    "cpu": "cpu",
    "ram": "memory",
    "ssd": "solid_state_drive",
    "psu": "power",
    "motherboard": "motherboard",
    "case": "case",
    "cooler": "cooling_product",
}

LABELS = {
    "gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
    "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热",
}


def list_ids(slug, page):
    """从列表页取产品 id。"""
    if page <= 1:
        url = "https://detail.zol.com.cn/%s/" % slug
    else:
        url = "https://detail.zol.com.cn/%s/list_%d.html" % (slug, page)
    try:
        html = Z.fetch(url)
    except Exception:
        return []
    # 列表页里的产品链接：/vga/index2128729.shtml
    ids = re.findall(r"/%s/index(\d{6,9})\.shtml" % slug, html or "")
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def build_item(kind, pid, html):
    """从详情页构造一条配件记录。"""
    p = parse_params_any(html)
    if not p:
        return None

    # 产品名
    t = Z.parse_title(html) if hasattr(Z, "parse_title") else None
    name = (t or {}).get("name") if isinstance(t, dict) else None
    if not name:
        name = p.get("产品型号") or p.get("适用类型") or ""
    name = str(name).strip()[:60]
    if not name:
        return None

    # 价格（参考报价）
    price = None
    i = html.find('class="price__reference"')
    if i >= 0:
        seg = html[i:i + 600]
        m = re.search(r"price-type\">(\d+(?:\.\d+)?)<", seg)
        if m:
            price = float(m.group(1))
        else:
            m = re.search(r"[￥¥&yen;]\s*(\d+(?:\.\d+)?)", seg)
            if m:
                price = float(m.group(1))
    if not price:
        return None

    item = {
        "name": name,
        "price": price,
        "url": "https://detail.zol.com.cn/%s/index%s.shtml"
               % (SLUGS[kind], pid),
        "zolId": pid,
    }
    return item


def enrich(kind, item, html, p):
    """按品类补结构化字段（只取页面真有的）。"""
    if kind == "gpu":
        v = p.get("显存容量")
        m = re.search(r"(\d+)", str(v or ""))
        if m:
            item["vramGB"] = int(m.group(1))
        item["busWidth"] = p.get("显存位宽") or ""
    elif kind == "cpu":
        for f, key in (("核心数量", "cores"), ("线程数", "threads")):
            m = re.search(r"(\d+)", str(p.get(f) or ""))
            if m:
                item[key] = int(m.group(1))
        item["socket"] = (p.get("插槽类型") or "")[:24]
    elif kind == "ram":
        v = str(p.get("内存容量") or "")
        m = re.search(r"(\d+)", v)
        if m:
            item["capGB"] = int(m.group(1))
        item["gen"] = "DDR5" if "DDR5" in str(p.get("内存类型")) else (
            "DDR4" if "DDR4" in str(p.get("内存类型")) else "")
        m = re.search(r"(\d{4})", str(p.get("内存主频") or ""))
        if m:
            item["mhz"] = int(m.group(1))
    elif kind in ("ssd", "storage"):
        v = str(p.get("存储容量") or "")
        m = re.search(r"(\d+(?:\.\d+)?)\s*TB", v, re.I)
        if m:
            item["capGB"] = int(float(m.group(1)) * 1024)
        else:
            m = re.search(r"(\d+)", v)
            if m:
                item["capGB"] = int(m.group(1))
        item["form"] = (p.get("接口类型") or "")[:20]
    elif kind == "psu":
        m = re.search(r"(\d{3,4})", str(p.get("额定功率") or ""))
        if m:
            item["watt"] = int(m.group(1))
        item["cert"] = (p.get("80PLUS认证") or "")[:12]
    elif kind == "motherboard":
        item["chipset"] = (p.get("主芯片组") or "")[:24]
        item["memType"] = (p.get("内存类型") or "")[:24]
    elif kind == "case":
        item["caseType"] = (p.get("机箱类型") or "")[:20]
    elif kind == "cooler":
        item["coolType"] = (p.get("散热方式") or "")[:20]


def main(max_pages=5, per_kind_limit=None):
    d = json.load(io.open(P, encoding="utf-8"))
    summary = {}

    for kind, slug in SLUGS.items():
        node = d.get(kind) or {}
        items = node.get("items") or []
        have = {str(x.get("zolId")) for x in items if x.get("zolId")}
        have |= {re.search(r"/index(\d+)\.", x.get("url") or "").group(1)
                 for x in items
                 if re.search(r"/index(\d+)\.", x.get("url") or "")}

        added = 0
        tried = 0
        print("--- %s（现有 %d 条）---" % (LABELS[kind], len(items)))

        for page in range(1, max_pages + 1):
            ids = list_ids(slug, page)
            if not ids:
                print("   第 %d 页无结果，停止" % page)
                break
            new_ids = [i for i in ids if i not in have]
            print("   第 %d 页 %d 个，新 %d 个" % (page, len(ids), len(new_ids)))

            for pid in new_ids:
                if per_kind_limit and added >= per_kind_limit:
                    break
                tried += 1
                try:
                    html = Z.fetch(Z.param_url(pid))
                except Exception:
                    continue
                # 需要详情页（报价区在详情页）
                try:
                    html = Z.fetch(
                        "https://detail.zol.com.cn/%s/index%s.shtml"
                        % (slug, pid))
                except Exception:
                    continue

                # 🔴 只收有电商购买链接的
                bu, bk = find_buy_link(html)
                if not bu:
                    continue

                p = parse_params_any(html)
                item = build_item(kind, pid, html)
                if not item:
                    continue
                enrich(kind, item, html, p)
                item["buyUrl"] = bu
                item["buyUrlKind"] = bk
                item["onSale"] = "confirmed"
                items.append(item)
                have.add(pid)
                added += 1
                time.sleep(0.25)

            if per_kind_limit and added >= per_kind_limit:
                break

        node["items"] = items
        d[kind] = node
        summary[kind] = (len(items), added)
        print("   新增 %d，共 %d 条" % (added, len(items)))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 72)
    for k, (total, add) in summary.items():
        print("  %-12s %3d 条（+%d）" % (k, total, add))
    print("  合计 %d 条" % sum(v[0] for v in summary.values()))


if __name__ == "__main__":
    pages = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    main(max_pages=pages)
