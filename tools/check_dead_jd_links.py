# -*- coding: utf-8 -*-
"""排查京东链接「点不开」的问题并修复。

## 现象

用户点龙王4 的链接 https://item.jd.com/10229491453474.html
→ 跳到京东首页，不是商品页

我的测试也证实：
  HTTP 200，但标题是「京东(JD.COM)-正品低价...」= 首页

## 原因

京东对商品页做了防盗链/反爬：
  · 未登录直接访问 → 重定向首页
  · 某些 id 确实失效 → 重定向首页
  · 移动端 UA + Referer 能拿到（但也经常被「京东验证」拦）

## 判断这条 id 是真失效还是被拦

① 用移动端 UA 试，能拿到标题 → id 有效，只是桌面端被拦
② 移动端也拿不到 / 标题是首页 → id 可能真的失效

## 修法

对「桌面端跳首页」的链接：
  · 如果移动端能拿到正确标题 → 标记 ok，保留
  · 如果移动端也是首页 → 这条链接失效，改用 ZOL 参数页
"""
import json
import re
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
        "Mobile/15E148 Safari/604.1")


def probe_mobile(pid, tries=3):
    """移动端探测商品是否真实存在。"""
    for _ in range(tries):
        try:
            u = "https://item.m.jd.com/product/%s.html" % pid
            req = urllib.request.Request(
                u, headers={"User-Agent": UA_M,
                            "Referer": "https://m.jd.com/"})
            with urllib.request.urlopen(req, timeout=12) as r:
                body = r.read(120000).decode("utf-8", errors="ignore")
            m = re.search(r"<title>([^<]{2,160})</title>", body)
            t = m.group(1).strip() if m else ""
            if t and "京东验证" not in t and "正品低价" not in t:
                return True, t
        except Exception:
            pass
        time.sleep(3)
    return False, ""


def main():
    d = json.load(open(P, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

    print("=" * 84)
    print("检查所有京东链接的有效性")
    print("=" * 84)

    checked = valid = invalid = 0
    bad = []

    for k in KINDS:
        for x in (d.get(k) or {}).get("items") or []:
            if x.get("buyUrlKind") != "jd":
                continue
            bu = x.get("buyUrl") or ""
            m = re.search(r"item\.jd\.com/(\d+)\.html", bu)
            if not m:
                continue
            pid = m.group(1)
            checked += 1

            ok, title = probe_mobile(pid)
            if ok:
                valid += 1
                x["jdTitle"] = title[:100]
                if x.get("jdStatus") != "verified":
                    x["jdStatus"] = "verified"
            else:
                invalid += 1
                bad.append((k, x.get("name"), x.get("price"), pid))
                # 失效 → 改用 ZOL 参数页
                x["buyUrl"] = x.get("url")
                x["buyUrlKind"] = "zol"
                x["buyUrlDead"] = "京东链接失效（重定向首页/被拦）"
            time.sleep(1.5)

        print("  %-12s 完成" % k, flush=True)

    json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print()
    print("=" * 84)
    print("检查 %d 条，有效 %d，失效 %d" % (checked, valid, invalid))
    print("=" * 84)
    for k, nm, p, pid in bad[:20]:
        print("  [%s] %-36s ¥%-8s id=%s" % (k, (nm or "")[:34], p, pid))


if __name__ == "__main__":
    main()
