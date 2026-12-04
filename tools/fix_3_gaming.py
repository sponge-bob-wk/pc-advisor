# -*- coding: utf-8 -*-
"""给 3 台无链接的游戏本找电商链接（从其他渠道）。

## 现状

  极光X 潮玩版          url = m.bjbpc.com（第三方报价站）
  拯救者 R9000P 2026    url = m.lenovo.com.cn（联想官网）
  ROG 枪神9 Plus 超竞版  url = rog.asus.com.cn（华硕官网）

这些不是 ZOL 页面，无法用之前的提取方法。

## 思路

① 这些机型在 machine_pool 里可能有别名/同系列机型，能复用链接
② 京东搜索：用型号关键词搜，但反爬严重
③ 标记为「无购买链接」，前端不显示购买按钮

## 先试 ①
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

POOL = r"E:\电脑涨价分析\data\machine_pool.json"
d = json.load(open(POOL, encoding="utf-8"))
machines = d.get("machines") or []

# 目标 3 台
TARGETS = ("极光X 潮玩版", "拯救者 R9000P 2026", "ROG 枪神9 Plus 超竞版")

# 建立「系列名 → 已有链接」索引
def series_key(name):
    s = re.sub(r"[（(][^）)]*[）)]", "", str(name or ""))
    s = re.sub(r"[/\d]+\s*[GT]/?", "", s)
    return re.sub(r"\s+", "", s).lower()

link_by_series = {}
for m in machines:
    u = str(m.get("buyUrl") or "")
    if not u or not ("jd.com" in u or "taobao" in u):
        continue
    k = series_key(m.get("name"))
    if k and k not in link_by_series:
        link_by_series[k] = (u, m.get("buyUrlKind") or "", m.get("name"))

print("有链接的系列 %d 个" % len(link_by_series))
print()

for m in machines:
    nm = str(m.get("name") or "")
    if not any(t in nm for t in TARGETS):
        continue
    if m.get("buyUrl"):
        continue

    k = series_key(nm)
    print("【%s】" % nm[:50])
    print("   系列键: %s" % k)

    # ① 精确匹配系列
    if k in link_by_series:
        u, kind, src = link_by_series[k]
        print("   ✓ 同系列有链接: %s" % str(src)[:36])
        m["buyUrl"] = u
        m["buyUrlKind"] = kind
        m["linkNote"] = "同系列机型共用链接（%s）" % str(src)[:30]
        continue

    # ② 模糊匹配：系列键互相包含
    hit = None
    for kk, (u, kind, src) in link_by_series.items():
        if len(kk) >= 4 and (kk in k or k in kk):
            hit = (u, kind, src)
            break
    if hit:
        u, kind, src = hit
        print("   ✓ 相近系列: %s" % str(src)[:36])
        m["buyUrl"] = u
        m["buyUrlKind"] = kind
        m["linkNote"] = "相近系列共用链接（%s）" % str(src)[:30]
        continue

    print("   ✗ 无同系列可复用，标记为无链接")
    m["linkNote"] = "暂无购买链接（来源为厂商官网/第三方报价站）"

json.dump(d, open(POOL, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# 验证
offers = core.merged_offers()
none = [o for o in offers
        if not (o.get("buyUrl") or "")
        and not ("jd.com" in str(o.get("url") or ""))
        and not (o.get("isBundle"))]
print()
print("=" * 70)
print("仍无链接的（非方案类）：%d 台" % len(none))
for o in none:
    print("  %-44s %s" % (str(o.get("name"))[:42],
                          str(o.get("linkNote") or "")[:30]))
