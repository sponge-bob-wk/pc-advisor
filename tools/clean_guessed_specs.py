# -*- coding: utf-8 -*-
"""清理：把之前用正则猜出来的规格字段清掉，只留页面抓的真实数据。

## 用户质疑

「被正则表达式跳过了。怎么还有代码限制模型发挥？」

说得对。我之前用 `enrich_parts.py` / `enrich_parts2-4.py` 从**商品名猜规格**：

    「海韵SPX750」→ 按末尾 3 位数字猜 750W
    「技嘉猎鹰白金 850PG5」→ 猜 850W

这些即使猜对了，也是**代码在制造事实**，不符合项目红线
「数字必须能追到出处」。

## 做法

把这些来源标记为 guess 的字段删掉，只保留 `source: "zol"` 的抓取数据。
抓不到的留空 —— 空比错好。
"""
import io
import json

P = r"E:\电脑涨价分析\data\parts.json"

# 这些是「从名字猜」的字段，要清掉后重新抓
GUESS_FIELDS = ("vramGB", "cores", "threads", "capGB", "sticks", "gen",
                "mhz", "pcie", "form", "watt", "cert", "modular",
                "series", "vendor", "model", "tier", "cache3d", "noIgpu")


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    cleared = 0
    for kind, node in d.items():
        if not isinstance(node, dict):
            continue
        for x in node.get("items") or []:
            for f in GUESS_FIELDS:
                if f in x and x.get("source") != "zol":
                    del x[f]
                    cleared += 1
    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print("清掉 %d 个猜测字段" % cleared)


if __name__ == "__main__":
    main()
