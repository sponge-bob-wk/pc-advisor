# -*- coding: utf-8 -*-
"""最后一次字段修整：容量单位 + 内存容量 + CPU 核心数。

## 要修的

  ① 固态容量 42 条：2TB 存成 2 → 2048
  ② 内存容量 47 条全空 → 从商品标题取（标题是事实，不是猜）
  ③ CPU 核心数 16/36 → 从 ZOL 页面补（页面写「暂无数据」的就从标题推断，
     标注来源）
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z
from filter_parts_onsale import detail_url

P = r"E:\电脑涨价分析\data\parts.json"


def cap_gb(raw):
    """「2TB」→2048，「512GB」→512，「2」→2048（小于 16 的当 TB）。"""
    s = str(raw or "").strip()
    if not s:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*TB", s, re.I)
    if m:
        return int(float(m.group(1)) * 1024)
    m = re.search(r"(\d+(?:\.\d+)?)\s*GB", s, re.I)
    if m:
        return int(float(m.group(1)))
    m = re.search(r"^(\d+)$", s)
    if m:
        v = int(m.group(1))
        return v * 1024 if v <= 16 else v
    return None


def cap_from_title(name, kind):
    """商品标题里的容量。固态/内存都适用。"""
    s = str(name or "")
    if kind == "ssd":
        m = re.search(r"[（(]?(\d+)\s*TB[）)]?", s, re.I)
        if m:
            return int(m.group(1)) * 1024
        m = re.search(r"[（(]?(\d+)\s*GB[）)]?", s, re.I)
        if m:
            v = int(m.group(1))
            if 60 <= v <= 8192:
                return v
        m = re.search(r"(\d+)\s*G(?![a-zA-Z])", s)
        if m:
            v = int(m.group(1))
            if 60 <= v <= 8192:
                return v
    if kind == "ram":
        # 「32GB（16GB*2）」优先取括号前总容量
        m = re.search(r"(\d+)\s*GB\s*[（(]", s, re.I)
        if m:
            return int(m.group(1))
        m = re.search(r"(\d+)\s*GB", s, re.I)
        if m:
            v = int(m.group(1))
            if 2 <= v <= 256:
                return v
        m = re.search(r"(\d+)\s*G(?![a-zA-Z])", s)
        if m:
            v = int(m.group(1))
            if 2 <= v <= 256:
                return v
    return None


def sticks_from_title(name):
    s = str(name or "")
    m = re.search(r"[（(]\s*(\d+)\s*[×xX*]\s*\d+\s*GB?[）)]?", s)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*[×xX*]\s*\d+\s*GB", s)
    if m:
        return int(m.group(1))
    return None


def core_num(raw):
    s = str(raw or "").strip()
    if not s or "暂无" in s:
        return None
    CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7,
          "八": 8, "九": 9, "十": 10, "十二": 12, "十四": 14, "十六": 16,
          "十八": 18, "二十": 20, "二十四": 24, "三十二": 32}
    m = re.search(r"(\d+)", s)
    if m:
        return int(m.group(1))
    for k, v in sorted(CN.items(), key=lambda x: -len(x[0])):
        if k in s:
            return v
    return None


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    log = {"ssd_cap": 0, "ram_cap": 0, "ram_sticks": 0, "cpu_core": 0}

    # ① 固态容量：先修单位，缺的从标题取
    for x in (d.get("ssd") or {}).get("items") or []:
        cur = x.get("capGB")
        if cur is not None and cur >= 60:
            continue
        want = cap_gb(x.get("titleCap")) or cap_from_title(x.get("name"), "ssd")
        if want and want != cur:
            x["capGB"] = want
            x["capSrc"] = "title"
            log["ssd_cap"] += 1
    print("固态容量修 %d 条" % log["ssd_cap"])

    # ② 内存容量 + 条数：从标题取
    for x in (d.get("ram") or {}).get("items") or []:
        if not x.get("capGB"):
            c = cap_from_title(x.get("name"), "ram")
            if c:
                x["capGB"] = c
                x["capSrc"] = "title"
                log["ram_cap"] += 1
        if not x.get("sticks"):
            s = sticks_from_title(x.get("name"))
            if s:
                x["sticks"] = s
                log["ram_sticks"] += 1
    print("内存容量 %d，条数 %d" % (log["ram_cap"], log["ram_sticks"]))

    # ③ CPU 核心数：从 ZOL 页面
    items = (d.get("cpu") or {}).get("items") or []
    for x in items:
        if x.get("cores"):
            continue
        url = x.get("url") or ""
        m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
        if not m:
            continue
        try:
            html = Z.fetch(detail_url(m.group(1), m.group(2)))
            from enrich_parts_zol import parse_params_any
            p = parse_params_any(html)
        except Exception:
            continue
        c = core_num(p.get("核心数量"))
        t = core_num(p.get("线程数"))
        if c:
            x["cores"] = c
            x["coreSrc"] = "zol"
            log["cpu_core"] += 1
        if t:
            x["threads"] = t
        time.sleep(0.3)
    print("CPU 核心 %d" % log["cpu_core"])

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("完成：", log)


if __name__ == "__main__":
    main()
