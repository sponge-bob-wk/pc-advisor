# -*- coding: utf-8 -*-
"""按用户要求统一链接结构。

## 用户明确要求（2026-12-04）

「库里链接是 zol 的，但是必须带有京东或者淘宝的链接 zol 界面上，
  然后剔除不符合要求的，补充新的符合要求的」

拆成三条规则：
  ① 库里的 `url` 字段 = ZOL 参数页（用户点开看规格）
  ② 筛选条件 = ZOL 页面上必须有京东或淘宝链接（证明能买到）
  ③ 不符合的剔除，不够的补新的

## 现在的状态

252 条都已通过「ZOL 页面有京东/淘宝链接」的筛选，
但 `url` 字段被换成了京东商品页 —— 这不符合要求。
而且京东链接的 id 是我从 union 链里提的，可能对应错产品。

## 改法

  · url      → ZOL 参数页（唯一、稳定、不会错）
  · buyUrl   → 京东/淘宝商品页（给用户直接下单用）
  · buyKind  → jd / taobao（前端据此显示文案）

这样两个需求都满足：看规格点 url，想买点 buyUrl。
"""
import io
import json
import re

P = r"E:\电脑涨价分析\data\parts.json"
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

d = json.load(io.open(P, encoding="utf-8"))
fixed = 0
no_zol = 0

for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        # buyUrl 当前可能存的是京东链接；url 可能被改成了京东链接
        bu = x.get("buyUrl") or ""
        u = x.get("url") or ""
        bk = x.get("buyUrlKind") or ""

        # 找出哪个是 ZOL 链接
        zol_url = None
        for cand in (u, bu, x.get("urlZol") or ""):
            if "zol.com.cn" in str(cand):
                zol_url = cand
                break

        # 找出哪个是电商链接
        ecom_url = None
        ecom_kind = None
        for cand in (bu, u):
            s = str(cand or "")
            if not s:
                continue
            if "item.jd.com" in s:
                ecom_url, ecom_kind = s, "jd"
                break
            if "jd.com" in s:
                ecom_url, ecom_kind = s, "jd"
                break
            if "taobao" in s or "tmall" in s:
                ecom_url, ecom_kind = s, "taobao"
                break

        # 按规则重排
        if zol_url:
            x["url"] = zol_url
        else:
            no_zol += 1

        if ecom_url:
            x["buyUrl"] = ecom_url
            x["buyUrlKind"] = ecom_kind
        elif bk == "zol" or not ecom_url:
            # 没有电商链接的（理论上这 252 条都有，防御性处理）
            x["buyUrl"] = zol_url or u
            x["buyUrlKind"] = "zol"
        fixed += 1

io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print("处理 %d 条，其中无 ZOL 链接 %d 条" % (fixed, no_zol))

from collections import Counter
c = Counter()
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        c[x.get("buyUrlKind") or "无"] += 1
print("电商链接类型:", dict(c))

# 校验
bad = 0
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        if "zol.com.cn" not in str(x.get("url") or ""):
            bad += 1
print("url 不是 ZOL 的:", bad, "条")
