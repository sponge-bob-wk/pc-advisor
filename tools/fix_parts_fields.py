# -*- coding: utf-8 -*-
"""修 4 个数据问题：
  ① 固态容量：2TB 存成 2，应该是 2048
  ② 内存容量：全丢（0/31）
  ③ CPU 核心数：只有 16/36
  ④ 主板 socket：全丢（0/47）

## 全部从 ZOL 页面重新抓，不猜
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
from filter_parts_onsale import detail_url

P = r"E:\电脑涨价分析\data\parts.json"


def cap_to_gb(raw):
    """把「2TB」「512GB」「1T」统一成 GB 数字。"""
    s = str(raw or "").strip()
    if not s:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*TB", s, re.I)
    if m:
        return int(float(m.group(1)) * 1024)
    m = re.search(r"(\d+(?:\.\d+)?)\s*GB", s, re.I)
    if m:
        return int(float(m.group(1)))
    m = re.search(r"^(\d+(?:\.\d+)?)\s*T$", s, re.I)
    if m:
        return int(float(m.group(1)) * 1024)
    m = re.search(r"^(\d+)", s)
    if m:
        v = int(m.group(1))
        # 纯数字：<16 的按 TB 理解（2 → 2048），否则就是 GB
        return v * 1024 if v <= 16 else v
    return None


def core_num(raw):
    """「六核心」「6个」「八核」→ 6 / 8。"""
    s = str(raw or "").strip()
    if not s or "暂无" in s:
        return None
    CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
          "七": 7, "八": 8, "九": 9, "十": 10, "十二": 12,
          "十四": 14, "十六": 16, "十八": 18, "二十": 20,
          "二十四": 24, "三十二": 32}
    m = re.search(r"(\d+)", s)
    if m:
        return int(m.group(1))
    for k, v in sorted(CN.items(), key=lambda x: -len(x[0])):
        if k in s:
            return v
    return None


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    fixed = {"ssd_cap": 0, "ram_cap": 0, "cpu_core": 0, "mb_socket": 0}

    for kind in ("ssd", "ram", "cpu", "motherboard"):
        items = (d.get(kind) or {}).get("items") or []
        print("--- %s (%d) ---" % (kind, len(items)))
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"zol\.com\.cn/([a-z_]+)/index(\d+)\.shtml", url)
            if not m:
                continue
            slug, pid = m.group(1), m.group(2)
            try:
                html = Z.fetch(detail_url(slug, pid))
                p = parse_params_any(html)
            except Exception:
                continue

            if kind == "ssd":
                raw = p.get("存储容量")
                want = cap_to_gb(raw)
                if want and x.get("capGB") != want:
                    x["capGB"] = want
                    fixed["ssd_cap"] += 1

            elif kind == "ram":
                raw = p.get("内存容量")
                want = cap_to_gb(raw)
                if want:
                    x["capGB"] = want
                    fixed["ram_cap"] += 1
                # 内存类型/主频补全
                if not x.get("gen"):
                    g = p.get("内存类型")
                    if g:
                        x["gen"] = "DDR5" if "DDR5" in g else (
                            "DDR4" if "DDR4" in g else g[:12])
                if not x.get("mhz"):
                    f = p.get("内存主频")
                    mm = re.search(r"(\d{4})", str(f or ""))
                    if mm:
                        x["mhz"] = int(mm.group(1))

            elif kind == "cpu":
                raw = p.get("核心数量") or ""
                c = core_num(raw)
                if c and x.get("cores") != c:
                    x["cores"] = c
                    fixed["cpu_core"] += 1
                raw_t = p.get("线程数") or ""
                t = core_num(raw_t)
                if t:
                    x["threads"] = t
                if not x.get("baseClock"):
                    b = p.get("CPU主频")
                    if b and "暂无" not in str(b):
                        x["baseClock"] = str(b)[:16]

            elif kind == "motherboard":
                s2 = p.get("CPU插槽") or p.get("插槽类型")
                if s2 and "暂无" not in str(s2):
                    x["socket"] = str(s2)[:24]
                    fixed["mb_socket"] += 1

            time.sleep(0.35)
        print("   ok")

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("=" * 70)
    print("修复统计：", fixed)


if __name__ == "__main__":
    main()
