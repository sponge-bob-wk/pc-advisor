# -*- coding: utf-8 -*-
"""用移动端页面验证京东商品 id 是否真对应本产品。

## 关键发现

桌面端 `item.jd.com/XXX.html` 对未登录请求一律重定向首页，验证不了。
移动端 `item.m.jd.com/product/XXX.html` **能拿到真实标题**：

    金百达（KINGBANK）16GB(8GBX2)套装 DDR4 3200 台式机...【图片 价格 品牌 评论】-京东

## 做法

逐条验证：抓移动端标题 → 和产品名做关键词匹配 → 判定是否对应。
  · 命中 ≥30% → 通过，保留 jd 链接
  · 命中 <30% 或跳首页 → 改回 ZOL 兜底（不编造）
"""
import io
import json
import re
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
      "Mobile/15E148 Safari/604.1")


def fetch_title(pid):
    u = "https://item.m.jd.com/product/%s.html" % pid
    try:
        req = urllib.request.Request(u, headers={
            "User-Agent": UA, "Referer": "https://www.jd.com/"})
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read(100000).decode("utf-8", errors="ignore")
        m = re.search(r"<title>([^<]{2,150})</title>", body)
        return m.group(1).strip() if m else ""
    except Exception:
        return ""


def keywords(name):
    """通用词不算，去掉品牌外的一般词。"""
    STOP = {"显卡", "内存", "固态", "硬盘", "台式机", "笔记本", "电源",
            "机箱", "散热", "散热器", "主板", "套装", "系列", "版"}
    ws = re.split(r"[\s（）()\[\]/·,，]+", str(name or ""))
    return [w for w in ws if len(w) >= 2 and w not in STOP]


def match_ratio(name, title):
    ks = keywords(name)
    if not ks:
        return 0.0
    t = title.lower()
    hit = sum(1 for w in ks if w.lower() in t)
    return hit / len(ks)


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
    ok = bad = 0
    bad_list = []

    for k in KINDS:
        items = (d.get(k) or {}).get("items") or []
        for x in items:
            if x.get("buyUrlKind") != "jd":
                continue
            bu = x.get("buyUrl") or ""
            m = re.search(r"item\.jd\.com/(\d+)\.html", bu)
            if not m:
                continue
            pid = m.group(1)
            title = fetch_title(pid)
            r = match_ratio(x.get("name"), title)
            if title and r >= 0.3:
                x["buyUrlVerified"] = True
                x["jdTitle"] = title[:80]
                ok += 1
            else:
                # 验证不过 → 改回 ZOL 兜底
                x["buyUrl"] = x.get("url") or bu
                x["buyUrlKind"] = "zol"
                x.pop("buyUrlVerified", None)
                bad += 1
                bad_list.append(((x.get("name") or "")[:26],
                                 title[:40] or "(空)", round(r, 2)))
            time.sleep(0.25)
        print("  %-12s 完成" % k)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print("验证通过 %d 条，改回 ZOL %d 条" % (ok, bad))
    if bad_list:
        print()
        print("改回 ZOL 的样例（前 8 条）：")
        for nm, t, r in bad_list[:8]:
            print("  %-26s 标题=%s (匹配%.0f%%)" % (nm, t, r * 100))


if __name__ == "__main__":
    main()
