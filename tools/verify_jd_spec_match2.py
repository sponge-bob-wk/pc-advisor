# -*- coding: utf-8 -*-
"""修正京东规格校验：区分「反爬拦截」和「真的规格不符」。

## 我犯的错

上一版把所有「京东标题里没有容量数字」的都判成规格不符，
但其中大量是**京东反爬拦截页**（标题就是「京东验证」）——

    致态TiPro9000 2TB  → 标题「京东验证」→ 判"2TB 不在标题中"🔴 误判
    朗科G901 1TB      → 标题「朗科...SATA接口...」没有 1TB 字样
                        但很可能就是对的（标题没写全）

一次误判把 309 条京东链接砍掉了一大半。

## 正确判据

分三种情况：
  ① 标题是「京东验证」/空/超时  → **无法验证，保留**（不是错）
  ② 标题正常且**明确写了别的规格**（如查 16GB 但标题只有 24G/48G）
     → 真的不符，降级
  ③ 标题正常但**没写规格** → 无法判断，保留
     （京东标题经常不写全，比如「朗科 G901 固态硬盘」不带容量）

核心原则：**只有能证明它错了才改，证明不了就保留。**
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

BLOCK = ("京东验证", "验证码", "安全验证", "请稍后", "访问异常")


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


def judge(kind, name, title):
    """返回 (判定, 说明)。判定：keep / drop / unknown"""
    if not title:
        return "unknown", "打不开"
    if any(b in title for b in BLOCK):
        return "unknown", "京东拦截"

    t = title.lower()

    # 提取标题里的所有规格数字
    def nums(pat):
        return [int(x) for x in re.findall(pat, t, re.I)]

    if kind == "ram":
        m = re.search(r"(\d+)\s*G(?:B)?", str(name), re.I)
        if not m:
            return "unknown", "名字无容量"
        want = int(m.group(1))
        got = nums(r"(\d+)\s*G(?:B)?")
        if not got:
            return "unknown", "标题无容量"
        if want in got:
            return "keep", "容量一致"
        # 标题只有别的容量 → 真的不符
        return "drop", "容量 %dG，标题只有 %s" % (want, got[:4])

    if kind == "ssd":
        m = re.search(r"(\d+)\s*TB", str(name), re.I)
        if m:
            want = int(m.group(1))
            tb = nums(r"(\d+)\s*TB")
            gb = nums(r"(\d+)\s*GB")
            if not tb and not gb:
                return "unknown", "标题无容量"
            if want in tb or (want * 1024) in gb:
                return "keep", "容量一致"
            return "drop", "容量 %dTB，标题只有 TB%s GB%s" % (want, tb[:3], gb[:3])
        m2 = re.search(r"(\d+)\s*GB", str(name), re.I)
        if m2:
            want = int(m2.group(1))
            gb = nums(r"(\d+)\s*G(?:B)?")
            if not gb:
                return "unknown", "标题无容量"
            if want in gb:
                return "keep", "容量一致"
            return "drop", "容量 %dGB，标题只有 %s" % (want, gb[:4])
        return "unknown", "名字无容量"

    if kind == "psu":
        m = re.search(r"(\d{3,4})\s*W", str(name), re.I)
        if not m:
            return "unknown", "名字无瓦数"
        want = int(m.group(1))
        got = nums(r"(\d{3,4})\s*[Ww]")
        if not got:
            return "unknown", "标题无瓦数"
        if want in got:
            return "keep", "瓦数一致"
        return "drop", "瓦数 %dW，标题只有 %s" % (want, got[:4])

    if kind == "gpu":
        m = re.search(r"(\d{1,2})\s*G(?:B)?\b", str(name), re.I)
        if not m:
            return "unknown", "名字无显存"
        want = int(m.group(1))
        if not (2 <= want <= 48):
            return "unknown", "显存值异常"
        got = nums(r"(\d{1,2})\s*G(?:B)?\b")
        if not got:
            return "unknown", "标题无显存"
        if want in got:
            return "keep", "显存一致"
        return "drop", "显存 %dG，标题只有 %s" % (want, got[:4])

    return "unknown", "该品类不校验"


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
    CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
          "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

    stat = {"keep": 0, "drop": 0, "unknown": 0}
    drops = []

    for k in KINDS:
        for x in (d.get(k) or {}).get("items") or []:
            if x.get("buyUrlKind") != "jd":
                continue
            title = jd_title(x.get("buyUrl"))
            verdict, why = judge(k, x.get("name"), title)
            stat[verdict] += 1
            if verdict == "drop":
                drops.append((k, x.get("name"), x.get("price"), why, title))
                x["buyUrlKind"] = "zol"
                x["buyUrl"] = x.get("url")
                x["buyMismatch"] = why
            elif verdict == "unknown":
                x["jdStatus"] = "unverified"
            time.sleep(0.3)

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("=" * 72)
    print("京东链接规格校验")
    print("=" * 72)
    print("  一致       %d 条" % stat["keep"])
    print("  无法验证   %d 条（反爬/标题无规格 → 保留）" % stat["unknown"])
    print("  规格不符   %d 条（已降级为 ZOL 参数页）" % stat["drop"])
    print()
    if drops:
        print("规格确实不符的：")
        for k, nm, p, why, t in drops:
            print("\n  [%s] %-36s ¥%s" % (CN[k], (nm or "")[:34], p))
            print("      %s" % why)
            print("      京东标题: %s" % t[:64])


if __name__ == "__main__":
    main()
