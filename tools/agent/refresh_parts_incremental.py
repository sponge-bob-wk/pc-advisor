# -*- coding: utf-8 -*-
"""重写配件刷新：增量更新，不重建。

## 实测发现的问题

原管线跑 `fetch_parts.py` 会**覆盖整个 parts.json**，而它只写
name/price/url —— 结果：
    刷新前 329 条（有规格、有购买链接）
    刷新后 252 条（补充的 77 条全丢）

因为后续的 filter_strict_buylink 只能在这个残缺基础上过滤。

## 正确做法：增量

    ① 备份现有库
    ② 抓列表页拿「有哪些产品 id」（不写盘）
    ③ 对库里已有的：只更新价格（保留规格和链接）
    ④ 对库里没有的：检查有没有电商链接，有才收（带规格）
    ⑤ 校验 + 写回

这样刷新是「补新 + 更新价」，不会丢数据。

## 用户的核心诉求

「库里链接是 zol 的，但是必须带有京东或者淘宝的链接 zol 界面上，
  然后剔除不符合要求的，补充新的符合要求的」

增量模式完全符合：不合要求的仍然剔除，符合的保留，新的补充。
"""
import io
import json
import os
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
from filter_strict_buylink import find_buy_link
from enrich_parts_zol import parse_params_any

P = r"E:\电脑涨价分析\data\parts.json"
BAK = P + ".refresh_incremental_bak"

SLUGS = {
    "gpu": "vga", "cpu": "cpu", "ram": "memory",
    "ssd": "solid_state_drive", "psu": "power",
    "motherboard": "motherboard", "case": "case",
    "cooler": "cooling_product",
}
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

# 每类最多抓几页（控制耗时）
MAX_PAGES = 2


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
    """补规格（只取页面真有的）。"""
    if kind == "gpu":
        m = re.search(r"(\d+)", str(p.get("显存容量") or ""))
        if m:
            item["vramGB"] = int(m.group(1))
        bw = str(p.get("显存位宽") or "").strip()
        if bw and "暂无" not in bw:
            item["busWidth"] = bw[:12]
    elif kind == "cpu":
        for f, key in (("核心数量", "cores"), ("线程数", "threads")):
            m = re.search(r"(\d+)", str(p.get(f) or ""))
            if m:
                item[key] = int(m.group(1))
        for f, key in (("CPU主频", "baseClock"), ("插槽类型", "socket")):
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
        for f, key in (("主芯片组", "chipset"), ("内存类型", "memType")):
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


# 🔴 2026-12-04：**刷新时必须过滤这两类。**
#    实测：增量刷新把服务器卡和 ¥8 的电源又抓回来了 ——
#    它们在 ZOL 页面上确实有京东链接（第三方店铺），
#    但根本不能用于普通装机。
SERVER_HW = ("tesla", "pro 6000", "rtx 6000", "rtx a6000", "rtx a5000",
             "rtx a4000", "quadro", "服务器", "数据中心", "h100",
             "a100", "l40", "v100", "epyc", "xeon", "至强",
             "threadripper", "线程撕裂者", "速龙ii", "athlonii",
             "epyc", "opteron")


def reject(name, kind, price):
    """判断是否该拒收。返回 (是否拒收, 原因)。"""
    nm = str(name or "")
    low = nm.lower()

    # 服务器级硬件
    for s in SERVER_HW:
        if s in low:
            return True, "服务器级(%s)" % s

    # 异常低价：整机配件不可能这么便宜
    floor = 40 if kind == "cooler" else 30
    if price and 0 < price < floor:
        return True, "异常低价¥%s" % price

    # 天价配件（超过 2 万的 CPU/显卡，基本是工作站级）
    if kind in ("gpu", "cpu") and price and price > 20000:
        return True, "天价¥%s" % price

    return False, ""


def main():
    print("=" * 64, flush=True)
    print("[增量刷新] 开始", flush=True)
    print("=" * 64, flush=True)

    d = json.load(io.open(P, encoding="utf-8"))
    io.open(BAK, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False))
    K = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
    before = sum(len((d.get(k) or {}).get("items") or []) for k in K)
    print("  当前 %d 条，已备份" % before, flush=True)

    total_new = 0
    total_price = 0

    for kind, slug in SLUGS.items():
        node = d.get(kind) or {}
        items = node.get("items") or []
        by_id = {}
        for x in items:
            m = re.search(r"/index(\d+)\.", x.get("url") or "")
            if m:
                by_id[m.group(1)] = x

        new_cnt = price_cnt = 0
        for page in range(1, MAX_PAGES + 1):
            ids = list_ids(slug, page)
            if not ids:
                break
            for pid in ids:
                # 库里有 → 只更新价格
                if pid in by_id:
                    try:
                        html = Z.fetch(
                            "https://detail.zol.com.cn/%s/index%s.shtml"
                            % (slug, pid))
                        np = get_price(html)
                    except Exception:
                        continue
                    old = by_id[pid].get("price")
                    if np and old and abs(np - old) > 1:
                        by_id[pid]["price"] = np
                        by_id[pid]["priceUpdated"] = True
                        price_cnt += 1
                    time.sleep(0.15)
                    continue

                # 库里没有 → 检查有无电商链接，有才收
                try:
                    html = Z.fetch(
                        "https://detail.zol.com.cn/%s/index%s.shtml"
                        % (slug, pid))
                except Exception:
                    continue
                bu, bk = find_buy_link(html)
                if not bu:
                    continue
                try:
                    p = parse_params_any(Z.fetch(Z.param_url(pid)))
                except Exception:
                    p = {}
                if not p:
                    continue
                name = get_name(html)
                price = get_price(html)
                if not (name and price):
                    continue
                # 🔴 拒收服务器级 / 异常价
                bad, why = reject(name, kind, price)
                if bad:
                    continue

                it = {
                    "name": name, "price": price,
                    "url": "https://detail.zol.com.cn/%s/index%s.shtml"
                           % (slug, pid),
                    "buyUrl": bu, "buyUrlKind": bk,
                    "onSale": "confirmed",
                }
                enrich(kind, it, p)
                items.append(it)
                by_id[pid] = it
                new_cnt += 1
                time.sleep(0.25)

        node["items"] = items
        d[kind] = node
        total_new += new_cnt
        total_price += price_cnt
        print("  %-6s %3d 条  +%d 新  %d 条更新价"
              % (CN[kind], len(items), new_cnt, price_cnt), flush=True)

    after = sum(len((d.get(k) or {}).get("items") or []) for k in K)
    if after < before * 0.9:
        print("  🔴 条数异常减少（%d → %d），不写盘" % (before, after), flush=True)
        return {"ok": False, "before": before, "after": after}

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print("=" * 64, flush=True)
    print("[增量刷新] 完成：%d → %d 条（新增 %d，改价 %d）"
          % (before, after, total_new, total_price), flush=True)
    return {"ok": True, "before": before, "after": after,
            "new": total_new, "priceUpdated": total_price}


if __name__ == "__main__":
    r = main()
    print(json.dumps(r, ensure_ascii=False))
