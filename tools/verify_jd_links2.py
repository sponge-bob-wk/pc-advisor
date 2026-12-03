# -*- coding: utf-8 -*-
"""修正验证逻辑：区分「反爬拦截」和「真的不对应」。

## 问题

上一版把 78 条改回 ZOL，但抽查发现标题是「京东验证」——
那是**京东的反爬拦截页**，不是商品不存在。

多次重试同样返回「京东验证」，说明是 IP/频率被限，不是 id 错。

## 三种情况要分开

    ▸ 标题正常且关键词命中 ≥30%  → verified    （确认对应）
    ▸ 标题是「京东验证」/空/超时  → unverified  （无法验证，保留链接）
    ▸ 标题正常但关键词命中 <30%  → mismatch    （真的不对应，改回 ZOL）

## 最终状态

每条 jd 链接都带 jdStatus 字段，前端/用户能看出验证程度：
    verified    已验证对应
    unverified  未验证（京东拦截，链接本身来自 ZOL 报价区的 jd_XXX）
    （mismatch 的已被改回 zol）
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

BLOCK_WORDS = ("京东验证", "验证码", "安全验证", "请稍后")


def fetch_title(pid):
    u = "https://item.m.jd.com/product/%s.html" % pid
    try:
        req = urllib.request.Request(u, headers={
            "User-Agent": UA, "Referer": "https://www.jd.com/",
            "Accept-Language": "zh-CN,zh;q=0.9"})
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read(100000).decode("utf-8", errors="ignore")
        m = re.search(r"<title>([^<]{2,150})</title>", body)
        return (m.group(1).strip() if m else ""), body
    except Exception:
        return "", ""


def keywords(name):
    STOP = {"显卡", "内存", "固态", "硬盘", "台式机", "笔记本", "电源",
            "机箱", "散热", "散热器", "主板", "套装", "系列", "版"}
    ws = re.split(r"[\s（）()\[\]/·,，]+", str(name or ""))
    return [w for w in ws if len(w) >= 2 and w not in STOP]


def match_ratio(name, title):
    ks = keywords(name)
    if not ks:
        return 0.0
    t = title.lower()
    return sum(1 for w in ks if w.lower() in t) / len(ks)


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
    stat = {"verified": 0, "unverified": 0, "mismatch": 0, "not_jd": 0}
    mismatches = []

    for k in KINDS:
        items = (d.get(k) or {}).get("items") or []
        for x in items:
            if x.get("buyUrlKind") != "jd":
                stat["not_jd"] += 1
                continue
            bu = x.get("buyUrl") or ""
            m = re.search(r"item\.jd\.com/(\d+)\.html", bu)
            if not m:
                stat["not_jd"] += 1
                continue

            # 之前已经验证通过的，跳过复查
            if x.get("buyUrlVerified"):
                stat["verified"] += 1
                x["jdStatus"] = "verified"
                continue

            title, body = fetch_title(m.group(1))
            blocked = (not title) or any(w in title for w in BLOCK_WORDS)

            if blocked:
                # 无法验证 → 保留链接，标记 unverified
                x["jdStatus"] = "unverified"
                x["buyUrlKind"] = "jd"
                x["buyUrl"] = "https://item.jd.com/%s.html" % m.group(1)
                stat["unverified"] += 1
            else:
                r = match_ratio(x.get("name"), title)
                if r >= 0.3:
                    x["jdStatus"] = "verified"
                    x["jdTitle"] = title[:80]
                    x["buyUrl"] = "https://item.jd.com/%s.html" % m.group(1)
                    x["buyUrlKind"] = "jd"
                    stat["verified"] += 1
                else:
                    # 真的不对应 → 改回 ZOL
                    x["buyUrl"] = x.get("url") or bu
                    x.pop("buyUrlKind", None)
                    x["buyUrlKind"] = "zol"
                    x.pop("jdStatus", None)
                    x.pop("buyUrlVerified", None)
                    stat["mismatch"] += 1
                    mismatches.append(((x.get("name") or "")[:26], title[:36], r))
            time.sleep(0.3)
        print("  %-12s 完成" % k)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print(stat)
    if mismatches:
        print()
        print("真不对应的（已改回 ZOL）：")
        for nm, t, r in mismatches[:6]:
            print("  %-26s 标题=%s (%.0f%%)" % (nm, t, r * 100))


if __name__ == "__main__":
    main()
