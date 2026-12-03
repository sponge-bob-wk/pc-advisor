# -*- coding: utf-8 -*-
"""补最后几个缺失字段：内存容量、主板插槽/内存类型。

## 原则

**页面有就用页面的；页面写「暂无数据」时，用商品标题里的信息。**

商品标题（如「金士顿FURY Beast 32GB（2×16GB）DDR5 6000」）本身就是事实，
不是猜测 —— 厂商就是这么命名的。这和「从名字猜瓦数」不同：
  · 猜瓦数：名字「海韵SPX750」里的 750 可能是系列名，不一定等于额定功率
  · 取容量：名字「32GB（2×16GB）」明确写了容量，就是 32GB

## 同时处理

主板 socket：ZOL 主板页没有「CPU插槽」字段，但有「主芯片组」（Intel B760）。
  插槽可以从芯片组推断，但那属于推断 —— 所以**留空**，不编。
  改成记录「芯片组 + 内存类型」这两个页面上真有的。
"""
import io
import json
import re
import sys

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
from enrich_parts_zol import parse_params_any

P = r"E:\电脑涨价分析\data\parts.json"


def cap_from_name(name):
    """从商品标题取容量（GB）。如「32GB（2×16GB）」→ 32。"""
    s = str(name or "")
    # 优先取括号前的总容量
    m = re.search(r"(\d+)\s*GB\s*[（(]", s, re.I)
    if m:
        return int(m.group(1))
    # 再取第一个 TB
    m = re.search(r"(\d+)\s*TB", s, re.I)
    if m:
        return int(m.group(1)) * 1024
    # 再取第一个 GB
    m = re.search(r"(\d+)\s*GB", s, re.I)
    if m:
        v = int(m.group(1))
        if 2 <= v <= 256:
            return v
    return None


def sticks_from_name(name):
    """从标题取条数：「（2×16GB）」→ 2。"""
    s = str(name or "")
    m = re.search(r"[（(]\s*(\d+)\s*[×xX*]\s*\d+\s*GB", s)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*[×xX*]\s*\d+\s*G", s)
    if m:
        return int(m.group(1))
    return None


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    stat = {"ram_cap": 0, "ram_sticks": 0, "mb_memtype": 0, "mb_chipset": 0}

    # ① 内存：页面优先，页面缺就用标题
    items = (d.get("ram") or {}).get("items") or []
    print("--- ram (%d) ---" % len(items))
    for x in items:
        name = x.get("name") or ""
        if not x.get("capGB"):
            c = cap_from_name(name)
            if c:
                x["capGB"] = c
                x["capSrc"] = "title"      # 标明来源：商品标题
                stat["ram_cap"] += 1
        if not x.get("sticks"):
            s = sticks_from_name(name)
            if s:
                x["sticks"] = s
                stat["ram_sticks"] += 1
    print("   容量 %d，条数 %d" % (stat["ram_cap"], stat["ram_sticks"]))

    # ② 主板：芯片组 / 内存类型（页面上真有）
    items = (d.get("motherboard") or {}).get("items") or []
    print("--- motherboard (%d) ---" % len(items))
    for x in items:
        url = x.get("url") or ""
        m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
        if not m:
            continue
        try:
            html = Z.fetch(
                "https://detail.zol.com.cn/%s/index%s.shtml"
                % (m.group(1), m.group(2)))
            p = parse_params_any(html)
        except Exception:
            continue
        ct = p.get("主芯片组")
        if ct and "暂无" not in str(ct):
            x["chipset"] = str(ct)[:24]
            stat["mb_chipset"] += 1
        mt = p.get("内存类型")
        if mt and "暂无" not in str(mt):
            x["memType"] = str(mt)[:28]
            stat["mb_memtype"] += 1
    print("   芯片组 %d，内存类型 %d" % (stat["mb_chipset"], stat["mb_memtype"]))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("完成：", stat)


if __name__ == "__main__":
    main()
