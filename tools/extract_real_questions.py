# -*- coding: utf-8 -*-
"""从历史语料里抽取真实用户问法，做端到端测试。

## 语料来源

· route-eval.jsonl        180 条（意图分类，含真实问法）
· real-20261127.eval.jsonl 163 条（真实用户对话）
· intent_eval.jsonl       253 条（预算意图）
· crawl/eval-before-holdout.jsonl  80 条（贴吧真实问法）
· attack_result.json       对抗样本

## 抽取方法

从 messages 里找 role=user 的内容，去重后作为测试问题。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

BASE = r"E:\电脑涨价分析\tools\agent\lora_data"
questions = []


def add(q, src):
    q = str(q or "").strip()
    if 4 <= len(q) <= 120:
        questions.append((q, src))


# ① route-eval / real-eval：从 messages 里取 user
for fn in ("route-eval.jsonl", "real-20261127.eval.jsonl",
           "intent_eval.jsonl", "tool-eval.jsonl"):
    p = os.path.join(BASE, fn)
    if not os.path.exists(p):
        continue
    for line in io.open(p, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        for m in d.get("messages") or []:
            if m.get("role") == "user":
                add(m.get("content"), fn)

# ② crawl holdout：text 字段就是用户问法
p = os.path.join(BASE, "crawl", "eval-before-holdout.jsonl")
if os.path.exists(p):
    for line in io.open(p, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
            add(d.get("text"), "crawl")
        except Exception:
            pass

# ③ 对抗样本
p = r"E:\电脑涨价分析\tools\agent\attack_result.json"
if os.path.exists(p):
    try:
        d = json.load(open(p, encoding="utf-8"))
        items = d if isinstance(d, list) else (d.get("cases") or d.get("items") or [])
        for x in items:
            if isinstance(x, dict):
                add(x.get("text") or x.get("q") or x.get("question"), "attack")
            elif isinstance(x, str):
                add(x, "attack")
    except Exception as e:
        print("attack_result 读取失败:", e)

# 去重
seen = set()
uniq = []
for q, src in questions:
    key = q.strip()
    if key in seen:
        continue
    seen.add(key)
    uniq.append((q, src))

print("抽取到 %d 条真实问法（去重后）" % len(uniq))

from collections import Counter
c = Counter(s for _, s in uniq)
for k, v in c.most_common():
    print("  %-28s %d 条" % (k, v))

print()
print("=== 样例（前 30 条）===")
for q, src in uniq[:30]:
    print("  [%-22s] %s" % (src[:20], q[:70]))

# 保存
out = r"E:\电脑涨价分析\data\real_questions.json"
json.dump([{"q": q, "src": s} for q, s in uniq],
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print()
print("已存 %s" % out)
