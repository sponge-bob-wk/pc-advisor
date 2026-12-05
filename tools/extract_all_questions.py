# -*- coding: utf-8 -*-
"""从训练集抽取更多真实问法（之前只用了 eval 集）。

## 语料

route-train.jsonl        1926 条
intent_train.jsonl       1748 条
tool-train.jsonl          172 条
sim-20261127.train.jsonl  299 条
real-20261127.train.jsonl 182 条
crawl/eval-before.jsonl   226 条

## 注意

训练集里的问题可能和 eval 集重复，要合并去重。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

BASE = r"E:\电脑涨价分析\tools\agent\lora_data"
OUT = r"E:\电脑涨价分析\data\all_questions.json"

# 先读已有的
existing = set()
p = r"E:\电脑涨价分析\data\real_questions.json"
if os.path.exists(p):
    for x in json.load(open(p, encoding="utf-8")):
        existing.add(x["q"].strip())
    print("已有 %d 条" % len(existing))

TRAIN_FILES = [
    "route-train.jsonl",
    "intent_train.jsonl",
    "tool-train.jsonl",
    "sim-20261127.train.jsonl",
    "real-20261127.train.jsonl",
    "crawl/eval-before.jsonl",
]

new_qs = []

for fn in TRAIN_FILES:
    fp = os.path.join(BASE, fn)
    if not os.path.exists(fp):
        continue
    n = 0
    for line in io.open(fp, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue

        # 从 messages 取 user
        for m in d.get("messages") or []:
            if m.get("role") == "user":
                q = str(m.get("content") or "").strip()
                if 4 <= len(q) <= 120 and q not in existing:
                    new_qs.append({"q": q, "src": fn})
                    existing.add(q)
                    n += 1
        # crawl 格式
        if d.get("text"):
            q = str(d["text"]).strip()
            if 4 <= len(q) <= 120 and q not in existing:
                new_qs.append({"q": q, "src": fn})
                existing.add(q)
                n += 1
    print("  %-32s 新增 %d 条" % (fn, n))

print()
print("总计 %d 条（去重后）" % len(new_qs))

# 合并保存
all_qs = []
if os.path.exists(p):
    all_qs = json.load(open(p, encoding="utf-8"))
all_qs.extend(new_qs)
json.dump(all_qs, open(OUT, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("已存 %s（共 %d 条）" % (OUT, len(all_qs)))

print()
print("=== 新抽取的样例（前 40 条）===")
for x in new_qs[:40]:
    print("  [%-26s] %s" % (x["src"][:24], x["q"][:64]))
