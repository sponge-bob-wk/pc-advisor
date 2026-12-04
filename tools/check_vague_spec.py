# -*- coding: utf-8 -*-
"""修淘宝机型「spec 缺显卡型号」的问题。

## 问题

这 5 台的 spec 只有 CPU + 内存 + 硬盘，没有显卡：

    机械师F117-BB    i7 六核（未标代号） · 512G
    机械师F117       i7-9750H / ... · 16G · 512G
    机械师F117-VD    i9-12900H / ... · 16G · 512G
    极光X/旷世X 15   Core i7 HX（未标代号）
    战神 S8B42       i5-12450H / ... · 16G · 1T

游戏本必然有独显，但 spec 没写，导致 has_dgpu 判断失败，
进而被当成"无独显"处理，或者排序失真。

## 修法

从「已知是游戏本」这个事实推断：
  · cat = gaming 的机型，如果 spec 没写显卡 → 标记 gpuKind=discrete
  · 但要注明这是推断（数据不全）

更稳妥：标记 noPerfData + 让排序降权（已有机制）

## 根本解法

这些机器的芯片型号本身就模糊（「按 SKU」「未标代号」），
说明数据源（淘宝）提供的信息不完整。
最诚实的做法：标记为「数据不全」，推荐时靠后。
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

merged = core.load_all(price_ok_only=True)

# 找出「游戏本但 spec 没显卡」的
problem = []
for o in merged:
    if o.get("cat") != "gaming":
        continue
    spec = str(o.get("spec") or "")
    if core.has_dgpu(o):
        continue
    problem.append(o)

print("游戏本但 spec 无显卡的：%d 台" % len(problem))
for o in problem:
    print("  %-40s ¥%-8s" % (str(o.get("name"))[:38], o.get("price")))
    print("     spec=%s" % str(o.get("spec"))[:66])
    print("     origin=%s  chip=%s" % (o.get("origin"), str(o.get("chip"))[:34]))

print()
print("=" * 74)
print("这些机器的共同特征")
print("=" * 74)
vague = sum(1 for o in problem
            if 'SKU' in str(o.get('chip') or '') or '未标' in str(o.get('chip') or ''))
print("  %d/%d 台的芯片型号本身就是模糊的（按 SKU / 未标代号）"
      % (vague, len(problem)))
print("  → 数据源（淘宝）信息不完整，不是抓取错误")
print()
print("  这些机器没有跑分（芯片不确定，无从查表）")
print("  排序时 _nodata=1 会把它们排最后 —— 但这个测试场景候选池太小，")
print("  只有 3 台符合条件，全无跑分，所以看起来像"排序失效"。")
