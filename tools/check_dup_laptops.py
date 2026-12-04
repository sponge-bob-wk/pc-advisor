# -*- coding: utf-8 -*-
"""检查缺链接的 18 台是否与已有链接的机器重复。

## 问题

用户记得补过链接，但有些机器显示缺链接。
可能是「同一产品录了两次，一次带链接一次不带」。

## 判据

按「品牌 + 型号关键词」比对，找疑似重复。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

offers = core.merged_offers()
no_url = [o for o in offers if not o.get("url") and o.get("cat") in ("gaming", "thin")]
has_url = [o for o in offers if o.get("url")]


def fingerprint(name):
    """型号指纹：去掉配置、容量、括号"""
    s = str(name or "").upper()
    s = re.sub(r"[（(][^）)]*[）)]", "", s)
    s = re.sub(r"[/\d.]+\s*[GT]?B?/?", "", s)
    s = re.sub(r"(年|款|版|系列|英寸|寸)", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def brand(name):
    for b in ("联想", "华为", "华硕", "戴尔", "惠普", "荣耀", "小米", "红米",
              "REDMI", "Redmi", "机械革命", "宏碁", "雷神", "神舟", "七彩虹",
              "微星", "技嘉", "ThinkPad", "ThinkBook", "MateBook", "MacBook"):
        if b.lower() in str(name or "").lower():
            return b.upper()
    return ""


print("=" * 90)
print("缺链接的 18 台 → 是否与已有链接的机器重复")
print("=" * 90)

dup_found = []
for o in no_url:
    nm = str(o.get("name") or "")
    fp = fingerprint(nm)
    bd = brand(nm)

    # 找同品牌、指纹相近的
    cands = []
    for h in has_url:
        hn = str(h.get("name") or "")
        if brand(hn) != bd:
            continue
        hfp = fingerprint(hn)
        # 一方包含另一方，或前 6 字相同
        if fp and hfp and (fp in hfp or hfp in fp or
                            (len(fp) >= 4 and fp[:4] == hfp[:4])):
            cands.append(h)

    print("\n  %s" % nm[:50])
    print("     id=%s  指纹=%s" % (o.get("id"), fp[:20]))
    if not cands:
        print("     ⚪ 无重复，确实是新机器")
    else:
        for c in cands[:3]:
            print("     🔴 疑似重复: %s" % str(c.get("name"))[:48])
            print("        id=%s" % c.get("id"))
            print("        url=%s" % str(c.get("url"))[:60])
            print("        ¥%s vs ¥%s" % (c.get("price"), o.get("price")))
            dup_found.append((o, c))

print()
print("=" * 90)
print("疑似重复 %d 组" % len(dup_found))
print("=" * 90)
