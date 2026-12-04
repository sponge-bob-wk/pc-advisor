# -*- coding: utf-8 -*-
"""全量提取机型电商链接，并检查重复。

## 上一轮结果

116/122 台找到链接，但抽样发现多台共用同一淘宝客链接：
    联想拯救者（i914900HX...）  → ...SaCWNv8aGRRw...
    上一条（未显示机型）          → ...SaCWNv8aGRRw...   ← 同一个

说明系列页上的淘宝客链接是**通用的**，不是每台专属。

## 本次要做

① 跑全量，记录每台的 (机型, 链接, 类型)
② 统计重复：同一链接被几台用
③ 重复的不用（不可信），唯一的才用
④ 京东链接额外验证标题
"""
import json
import re
import sys
import time
import urllib.request
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")

import zol_fetch as Z
import core

UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
        "Mobile/15E148 Safari/604.1")


def extract_ecom(html):
    i = html.find('class="price__reference"')
    if i < 0:
        i = html.find('price__b2c')
    if i < 0:
        return None, None
    seg = html[i:i + 3500]

    m = re.search(r"item\.jd\.com/(\d{8,15})", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"
    m = re.search(r"union-click\.jd\.com[^\"']*?e=jd_(\d{8,15})", seg)
    if m:
        return "https://item.jd.com/%s.html" % m.group(1), "jd"
    m = re.search(r"https?://s\.click\.taobao\.com/t\?[^\"'\s]{20,}", seg)
    if m:
        return m.group(0)[:900], "taobao"
    m = re.search(r"https?://(?:item\.taobao\.com|detail\.tmall\.com)"
                  r"/[^\"'\s]{6,}", seg)
    if m:
        return m.group(0)[:300], "taobao"
    return None, None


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
        time.sleep(2)
    return ""


def kw_match(name, title):
    STOP = {"笔记本", "游戏本", "轻薄本", "英寸", "版", "系列", "款", "代"}
    ks = [w for w in re.split(r"[\s（）()\[\]/·,，\"]+", str(name or ""))
          if len(w) >= 2 and w not in STOP]
    if not ks:
        return 0.0
    t = str(title or "").lower()
    return sum(1 for w in ks if w.lower() in t) / len(ks)


offers = core.merged_offers()
targets = [o for o in offers
           if "zol.com.cn" in str(o.get("url") or "")
           and "jd.com" not in str(o.get("url") or "")]

print("提取 %d 台的电商链接..." % len(targets), flush=True)

results = []
for idx, o in enumerate(targets, 1):
    url = str(o.get("url") or "")
    try:
        html = Z.fetch(url)
        eu, ek = extract_ecom(html)
    except Exception:
        eu, ek = None, None
    results.append({"o": o, "url": url, "ecom": eu, "kind": ek})
    if idx % 20 == 0:
        print("  %d/%d" % (idx, len(targets)), flush=True)
    time.sleep(1.0)

# 统计重复
by_ecom = defaultdict(list)
for r in results:
    if r["ecom"]:
        by_ecom[r["ecom"]].append(r)

print()
print("=" * 84)
print("重复分析")
print("=" * 84)
dups = {u: rs for u, rs in by_ecom.items() if len(rs) > 1}
print("  唯一链接 %d 个，被多台共用的 %d 个" % (len(by_ecom), len(dups)))
for u, rs in sorted(dups.items(), key=lambda kv: -len(kv[1]))[:6]:
    print("\n  %d 台共用: %s" % (len(rs), u[:66]))
    for r in rs[:4]:
        print("     %s" % str(r["o"].get("name"))[:48])

# 分类
unique_jd = []      # 唯一京东
unique_tb = []      # 唯一淘宝
dup_list = []       # 重复，丢弃
none_list = []      # 无链接

for r in results:
    if not r["ecom"]:
        none_list.append(r)
    elif len(by_ecom[r["ecom"]]) > 1:
        dup_list.append(r)
    elif r["kind"] == "jd":
        unique_jd.append(r)
    else:
        unique_tb.append(r)

print()
print("=" * 84)
print("分类结果")
print("=" * 84)
print("  唯一京东链接   %d 台（可验证）" % len(unique_jd))
print("  唯一淘宝链接   %d 台（能跳转，无法验证标题）" % len(unique_tb))
print("  重复链接丢弃   %d 台" % len(dup_list))
print("  无链接         %d 台" % len(none_list))

# 验证京东链接的标题匹配
print()
print("=" * 84)
print("验证唯一京东链接（%d 台）" % len(unique_jd))
print("=" * 84)
jd_ok, jd_bad = [], []
for r in unique_jd:
    pid = re.search(r"/(\d{8,15})\.html", r["ecom"]).group(1)
    t = jd_title(pid)
    m = kw_match(r["o"].get("name"), t)
    if t and m >= 0.3:
        jd_ok.append((r, t, m))
        print("  ✓ %-34s %.0f%%" % (str(r["o"].get("name"))[:32], m * 100))
    else:
        jd_bad.append((r, t, m))
        print("  ✗ %-34s %.0f%% %s"
              % (str(r["o"].get("name"))[:32], m * 100,
                 (t or "打不开")[:40]))
    time.sleep(1.5)

# 保存结果
out = {
    "jd_ok": [{"id": r["o"].get("id"), "name": r["o"].get("name"),
               "ecom": r["ecom"], "title": t}
              for r, t, _ in jd_ok],
    "taobao": [{"id": r["o"].get("id"), "name": r["o"].get("name"),
                "ecom": r["ecom"]} for r in unique_tb],
    "dup": [{"id": r["o"].get("id"), "name": r["o"].get("name"),
             "ecom": r["ecom"]} for r in dup_list],
    "none": [{"id": r["o"].get("id"), "name": r["o"].get("name")}
             for r in none_list],
}
json.dump(out, open(r"E:\电脑涨价分析\data\laptop_ecom_raw.json", "w",
                    encoding="utf-8"), ensure_ascii=False, indent=1)

print()
print("=" * 84)
print("汇总")
print("=" * 84)
print("  京东已验证  %d 台" % len(jd_ok))
print("  京东不匹配  %d 台" % len(jd_bad))
print("  淘宝唯一    %d 台" % len(unique_tb))
print("  重复丢弃    %d 台" % len(dup_list))
print("  无链接      %d 台" % len(none_list))
print()
print("  结果已存 data/laptop_ecom_raw.json")
