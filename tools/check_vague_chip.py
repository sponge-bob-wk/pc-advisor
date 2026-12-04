# -*- coding: utf-8 -*-
"""修淘宝机型「芯片型号不明确」导致排序失真的问题。

## 问题

14 条淘宝机型芯片写着「按 SKU」「未标代号」：

    极光X/旷世X 15 酷睿i7HX      ¥8299   Core i7 HX（未标代号）
    战神 S8B42 / S8B43           ¥5899   i5-12450H / i5-13420H（按 SKU）
    机械师F117-VD                ¥3600   i9-12900H / i7-13650HX（按 SKU）

这些机器：
  · 没有跑分（芯片不确定，无从查表）
  · 但价格低，会被排到推荐前面
  · 用户点了不知道买到的是什么配置

结果：预算 9000 的游戏本推荐，前 3 名全是这种模糊机型。

## 修法

不能删（用户可能真想要），但要降权：
  · 标记 noPerfData = True（已有机制）
  · 确保排序时它们排在有跑分机型之后

## 检查组件的排序逻辑

看 core.build_recommendation 是否有 noPerfData 降权。
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

merged = core.load_all(price_ok_only=True)

# 找出芯片模糊的
VAGUE = ("按 SKU", "SKU 标注", "未标代号", "（SKU）", "SKU）", "/（按 S")
vague = []
for o in merged:
    ch = str(o.get("chip") or "")
    nm = str(o.get("name") or "")
    if any(v in ch for v in VAGUE) or "/" in ch and "SKU" in ch:
        vague.append(o)

print("芯片模糊的机型：%d 条" % len(vague))
for o in vague:
    print("  %-40s ¥%-8s %s" % (str(o.get("name"))[:38], o.get("price"), str(o.get("chip"))[:40]))

print()
print("=" * 74)
print("检查排序是否降权 noPerfData")
print("=" * 74)

s = {"cat": "gaming", "budget": 9000, "purpose": ["gaming"],
     "years": 4, "carry": False}
r = core.build_recommendation(s, data={"meta": {}, "offers": merged})
tops = r.get("ranked", [])[:5]
for i, o in enumerate(tops, 1):
    print("  %d. %-36s ¥%-8s perf=%-6s noPerf=%s"
          % (i, str(o.get("name"))[:34], o.get("price"),
             o.get("perf"), o.get("noPerfData")))

print()
print("=" * 74)
print("结论")
print("=" * 74)
bad = [o for o in tops[:3] if o.get("noPerfData")]
if bad:
    print("  🔴 前 3 名里有 %d 台无跑分数据 —— 排序未降权" % len(bad))
    print("     需要在 core 的排序函数里让 noPerfData 的机型往后排")
else:
    print("  ✓ 排序正常")
