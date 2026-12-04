# -*- coding: utf-8 -*-
"""验证提取到的电商链接是否真的对应该机型。

## 疑点

刚才 15 台里，3 台「天选6 Pro」拿到了同一个淘宝客链接：
    s.click.taobao.com/t?e=...PKPZWjAnfMNw...

这说明可能是「系列通用链接」，不是具体 SKU。

## 验证方法

① 京东链接：用移动端打开，比对商品标题与该机型是否匹配
② 淘宝客链接：无法直接验证（加密），但可以看是否多台共用

## 判据

· 京东链接能验证标题 → 可信
· 淘宝客链接如果多台共用同一个 → 不可信（系列页通用链接）
· 淘宝客链接唯一 → 可能是该机型的，但仍无法验证
"""
import json
import re
import sys
import time
import urllib.request
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
        "Mobile/15E148 Safari/604.1")


def jd_title(pid, tries=2):
    for _ in range(tries):
        try:
            u = "https://item.m.jd.com/product/%s.html" % pid
            req = urllib.request.Request(
                u, headers={"User-Agent": UA_M,
                            "Referer": "https://m.jd.com/"})
            with urllib.request.urlopen(req, timeout=12) as r:
                body = r.read(100000).decode("utf-8", errors="ignore")
            m = re.search(r"<title>([^<]{2,150})</title>", body)
            t = m.group(1).strip() if m else ""
            if t and "京东验证" not in t:
                return t
        except Exception:
            pass
        time.sleep(3)
    return ""


# 刚才测试的 15 台的链接
SAMPLES = [
    ("华硕 无畏14 SE 2026", "jd", "100257967675"),
    ("荣耀 MagicBook Pro 14 2026", "tb",
     "s.click.taobao.com/t?e=m%3D2%26s%3DN3sjPGZpeadw4vFB6t2Z2ueEDrYVVa64D"),
    ("天选6 Pro 锐龙版", "tb",
     "s.click.taobao.com/t?e=m%3D2%26s%3DAUXSoGu%2F5Fxw4vFB6t2Z2ueEDrYVVa6"),
    ("宏碁 掠夺者 战斧9 Neo S", "tb",
     "s.click.taobao.com/t?e=m%3D2%26s%3DO2irbFsS4Hhw4vFB6t2Z2ueEDrYVVa64j"),
    ("惠普HyperX 暗影精灵 Pro", "jd", "100257598199"),
]

print("=" * 88)
print("验证京东链接是否对应该机型")
print("=" * 88)
for nm, kind, val in SAMPLES:
    if kind != "jd":
        continue
    t = jd_title(val)
    print("\n  %s" % nm)
    print("     京东 id=%s" % val)
    print("     标题: %s" % (t[:76] if t else "🔴 打不开"))

print()
print("=" * 88)
print("淘宝客链接重复检查")
print("=" * 88)
tbs = [v for nm, k, v in SAMPLES if k == "tb"]
c = Counter(tbs)
for u, n in c.items():
    print("  %d 台共用: %s" % (n, u[:70]))

print()
print("=" * 88)
print("结论")
print("=" * 88)
print("""
淘宝客链接（s.click.taobao.com）是加密的，无法验证指向哪个商品。
如果多台机型拿到同一个链接，很可能是「系列页通用链接」，
不是该机型的专属购买链接。

京东链接（item.jd.com/数字）可以用移动端验证标题，可信度高。
""")
