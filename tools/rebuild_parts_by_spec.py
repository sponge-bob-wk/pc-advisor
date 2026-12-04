# -*- coding: utf-8 -*-
"""按新标准重建配件库：有 ZOL 参数详情就保留，不强制京东链接。

## 用户最新要求（2026-12-04 早上）

「不用换京东链接也行，因为 zol 界面有参数详情挺好的」

## 判据变化

旧标准（严格）：报价区内有京东/淘宝购买链接 → 否则剔除
   结果：389 → 252 条，内存只剩 13 条、显卡 20 条，装机选择太少

新标准：**ZOL 页面有实质参数详情** → 保留
   理由：用户点开 ZOL 参数页能看到完整规格（显存/容量/瓦数/接口…），
         这本身就是有价值的信息，不一定要能直接下单。

## 「有实质参数详情」怎么判

从参数页解析出的参数项 ≥ 4 条，且至少含一个关键规格：
    显卡：显存容量 / 芯片型号
    CPU ：核心数量 / 插槽类型 / 主频
    内存：内存容量 / 内存类型 / 主频
    固态：存储容量 / 接口类型
    电源：额定功率
    主板：主芯片组 / 内存类型
    机箱/散热：机箱类型 / 散热方式

参数项太少（<4）说明页面是空壳，那种才剔。

## 链接

保留 buyUrl 字段（有京东/淘宝就写上），没有就填 ZOL 参数页，
用 buyUrlKind 区分：
    jd / taobao  → 能直接购买
    zol          → 看参数详情（前端文案要区分）
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
from enrich_parts_zol import parse_params_any
from filter_strict_buylink import find_buy_link

SRC = r"E:\电脑涨价分析\data\parts.json.bak_STRICT"   # 389 条的完整版
P = r"E:\电脑涨价分析\data\parts.json"

# 每类至少要有其中一个关键规格
KEY_FIELDS = {
    "gpu": ("显存容量", "芯片厂商", "显示芯片系列", "产品型号"),
    "cpu": ("核心数量", "插槽类型", "CPU主频", "CPU系列"),
    "ram": ("内存容量", "内存类型", "内存主频"),
    "ssd": ("存储容量", "接口类型"),
    "storage": ("存储容量", "接口类型"),
    "psu": ("额定功率", "80PLUS认证"),
    "motherboard": ("主芯片组", "内存类型", "CPU插槽"),
    "case": ("机箱类型", "3.5英寸仓位"),
    "cooler": ("散热方式", "散热器尺寸"),
}


def has_real_spec(kind, p):
    """参数页有没有实质内容。"""
    if not p or len(p) < 4:
        return False, "%d 项参数" % len(p or {})
    keys = KEY_FIELDS.get(kind, ())
    for k in keys:
        for pk, pv in p.items():
            if k in pk and pv and "暂无" not in str(pv):
                return True, "%d 项（含%s）" % (len(p), k)
    return False, "%d 项但无关键规格" % len(p)


def main():
    d = json.load(io.open(SRC, encoding="utf-8"))
    KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
    stat = {"keep": 0, "drop": 0}
    dropped = []

    for kind in KINDS:
        node = d.get(kind) or {}
        items = node.get("items") or []
        keep = []
        k_drop = 0
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                dropped.append((kind, x.get("name"), "无ZOL页"))
                k_drop += 1
                continue

            slug, pid = m.group(1), m.group(2)
            # 参数页（规格在这）
            try:
                phtml = Z.fetch(Z.param_url(pid))
                p = parse_params_any(phtml)
            except Exception:
                dropped.append((kind, x.get("name"), "参数页抓取失败"))
                k_drop += 1
                continue

            ok, why = has_real_spec(kind, p)
            if not ok:
                dropped.append((kind, x.get("name"), why))
                k_drop += 1
                continue

            # 有参数 → 保留，同时尝试找购买链接
            try:
                dhtml = Z.fetch(
                    "https://detail.zol.com.cn/%s/index%s.shtml" % (slug, pid))
                bu, bk = find_buy_link(dhtml)
            except Exception:
                bu, bk = None, None

            if bu:
                x["buyUrl"] = bu
                x["buyUrlKind"] = bk
            else:
                # 没有电商链接 → 用 ZOL 参数页（用户说这样也行）
                x["buyUrl"] = "https://detail.zol.com.cn/%s/index%s.shtml" \
                              % (slug, pid)
                x["buyUrlKind"] = "zol"
                x.pop("jdStatus", None)
            x["specNote"] = why
            keep.append(x)
            time.sleep(0.25)

        node["items"] = keep
        d[kind] = node
        stat["keep"] += len(keep)
        stat["drop"] += k_drop
        print("  %-12s 保留 %2d，剔除 %2d" % (kind, len(keep), k_drop))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print()
    print("=" * 72)
    print("保留 %d，剔除 %d" % (stat["keep"], stat["drop"]))
    from collections import Counter
    c = Counter()
    for k in KINDS:
        for x in (d.get(k) or {}).get("items") or []:
            c[x.get("buyUrlKind") or "无"] += 1
    print("链接类型:", dict(c))
    if dropped:
        print()
        print("剔除样例（前 10）：")
        for k, nm, why in dropped[:10]:
            print("  [%s] %-30s %s" % (k, (nm or "")[:28], why))


if __name__ == "__main__":
    main()
