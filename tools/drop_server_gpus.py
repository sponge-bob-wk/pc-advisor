# -*- coding: utf-8 -*-
"""剔除服务器级/专业显卡 —— 它们不该出现在装机推荐里。

## 为什么

库里混进了这些：
    NVIDIA RTX PRO 6000 Blackwell 服务器版   ¥88299   显存96G
    NVIDIA Tesla A100 80G                  ¥86999   显存80G
    NVIDIA RTX 6000 Ada                    ¥53000   显存48G
    NVIDIA RTX A6000                       ¥38499

这些是数据中心/工作站卡，不是消费级装机选择。问题：
  ① 价格 4-9 万，远超任何正常装机预算
  ② 普通主板/电源装不了（需要专用供电和机箱）
  ③ 混在推荐里会让"最贵的显卡"变成 A100 这种荒谬答案

## 判据

按型号名匹配服务器/专业卡关键词：
    Tesla / PRO 6000 / RTX 6000 Ada / RTX A6000 / Quadro /
    服务器 / 数据中心 / Blackwell 服务器版

⚠️ 只删这几类明确的专业卡。
   RTX 5090 / 4090 这些消费级旗舰要保留 —— 它们确实能装。
"""
import io
import json

P = r"E:\电脑涨价分析\data\parts.json"

# 服务器级/专业卡关键词
SERVER_GPU = (
    "tesla", "pro 6000", "rtx 6000", "rtx a6000", "rtx a5000",
    "rtx a4000", "quadro", "服务器", "数据中心", "blackwell 服务器",
    "h100", "a100", "l40", "v100",
)

d = json.load(io.open(P, encoding="utf-8"))
gpu = (d.get("gpu") or {}).get("items") or []

keep, dropped = [], []
for x in gpu:
    nm = str(x.get("name") or "").lower()
    if any(k in nm for k in SERVER_GPU):
        dropped.append((x.get("name"), x.get("price")))
    else:
        keep.append(x)

d["gpu"]["items"] = keep
io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(d, ensure_ascii=False, indent=1))

print("剔除服务器/专业卡 %d 条：" % len(dropped))
for nm, p in dropped:
    print("  ¥%-8s %s" % (p, (nm or "")[:48]))
print()
print("显卡剩 %d 条" % len(keep))
ps = sorted(x["price"] for x in keep if x.get("price"))
if ps:
    print("价格区间 ¥%.0f ~ ¥%.0f" % (ps[0], ps[-1]))
