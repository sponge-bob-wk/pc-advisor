# -*- coding: utf-8 -*-
"""找出「京东链接指向不同规格」的条目并修正。

## 发现的问题

威刚 XPG 威龙 D300 DDR5 6000 **16GB**（¥415）
京东链接打开的却是 **24G/48G 套装** —— 规格对不上，价格也不匹配。

原因：ZOL 页面上的京东链接是**系列首页/多规格页**，
不是这个具体容量 SKU 的页面。

## 判据

抓京东商品页标题，比对关键规格：
  · 内存：容量（16GB vs 24G/48G）
  · 固态：容量（1TB vs 2TB）
  · 电源：瓦数（750W vs 1200W）
  · 显卡：显存 + 型号数字

规格对不上 → 说明链接指的不是这个 SKU。

## 处理

① 先统计有多少条规格不符
② 不符的处理：降级成 ZOL 参数页链接（buyUrlKind=zol-mismatch），
   不让用户点到错的商品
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

d = json.load(io.open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}


def jd_title(url):
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": UA, "Referer": "https://www.jd.com/"})
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read(120000).decode("utf-8", errors="ignore")
        m = re.search(r"<title>([^<]{2,150})</title>", body)
        return m.group(1).strip() if m else ""
    except Exception:
        return ""


def spec_match(kind, name, title):
    """商品规格是否对得上。返回 (匹配, 说明)。"""
    if not title:
        return None, "打不开"

    t = title.lower()

    if kind == "ram":
        # 容量必须一致
        gc = re.search(r"(\d+)\s*G(?:B)?\b", str(name), re.I)
        if gc:
            want = int(gc.group(1))
            # 标题里可能出现「24G/48G」「16GB」多个数字
            nums = [int(x) for x in re.findall(r"(\d+)\s*G(?:B)?\b", t)]
            if nums and want not in nums:
                return False, "容量 %dG 不在标题 %s 中" % (want, nums[:4])
        return True, ""

    if kind == "ssd":
        # 容量
        m = re.search(r"(\d+)\s*TB", str(name), re.I)
        want_tb = int(m.group(1)) if m else None
        m2 = re.search(r"(\d+)\s*GB", str(name), re.I)
        want_gb = int(m2.group(1)) if m2 else None
        if want_tb:
            tb_nums = [int(x) for x in re.findall(r"(\d+)\s*TB", t)]
            gb_nums = [int(x) for x in re.findall(r"(\d+)\s*GB", t)]
            if want_tb not in tb_nums and (want_tb * 1024) not in gb_nums:
                return False, "容量 %dTB 不在标题中" % want_tb
        elif want_gb:
            gb_nums = [int(x) for x in re.findall(r"(\d+)\s*G(?:B)?\b", t)]
            if want_gb not in gb_nums:
                return False, "容量 %dGB 不在标题中" % want_gb
        return True, ""

    if kind == "psu":
        m = re.search(r"(\d{3,4})\s*W", str(name), re.I)
        if m:
            want = int(m.group(1))
            nums = [int(x) for x in re.findall(r"(\d{3,4})\s*[Ww]", t)]
            if nums and want not in nums:
                return False, "瓦数 %dW 不在标题中" % want
        return True, ""

    if kind == "gpu":
        # 显存
        m = re.search(r"(\d{1,2})\s*G(?:B)?\b", str(name), re.I)
        if m:
            want = int(m.group(1))
            nums = [int(x) for x in re.findall(r"(\d{1,2})\s*G(?:B)?\b", t)]
            if 2 <= want <= 48 and nums and want not in nums:
                return False, "显存 %dG 不在标题中" % want
        return True, ""

    return True, ""


def main():
    checked = 0
    bad = []
    for k in KINDS:
        items = (d.get(k) or {}).get("items") or []
        for x in items:
            if x.get("buyUrlKind") != "jd":
                continue
            checked += 1
            title = jd_title(x.get("buyUrl"))
            ok, why = spec_match(k, x.get("name"), title)
            if ok is False:
                bad.append((k, x.get("name"), x.get("price"), why, title))
                x["buyUrlKind"] = "zol"
                x["buyUrl"] = x.get("url")
                x["buyMismatch"] = why
            time.sleep(0.3)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("检查京东链接 %d 条" % checked)
    print("规格不符 %d 条（已降级为 ZOL 参数页）：" % len(bad))
    for k, nm, p, why, t in bad:
        print("\n  [%s] %-38s ¥%s" % (CN[k], (nm or "")[:36], p))
        print("      %s" % why)
        print("      京东标题: %s" % t[:60])


if __name__ == "__main__":
    main()
