# -*- coding: utf-8 -*-
"""交叉校验：抓来的数据和商品名矛盾时标记出来，不盲信任何一边。

## 发现的问题

抓 ZOL 参数页后，有些数据和商品名对不上：

    海韵SPX750        → 页面写「额定功率 650W」，但型号名里是 750
    鑫谷全模750       → 页面写 650W，名字是 750
    航嘉WD500K        → 页面 500W，名字也是 500 ✓

这有两种可能：
  a) ZOL 页面填错了（海韵 SPX750 官方就是 750W SFX 电源）
  b) parts.json 的 url 配错了（指向了别的产品）

## 处理原则

**不猜、不覆盖，标记出来。**
  · 名字和页面一致 → 正常用
  · 不一致 → 保留页面值，但加 `specConflict: true` 和两个值
  · 让用户/后续人工核对，而不是代码擅自选一个

这符合项目红线：「每个数字都要能追到底，追不到就说追不到」。
"""
import io
import json
import re

P = r"E:\电脑涨价分析\data\parts.json"


def name_hint(name, kind):
    """从商品名里提取一个「应该是多少」的参考值。"""
    nm = str(name or "")
    if kind == "psu":
        m = re.search(r"(\d{3,4})\s*W?\b", nm)
        if m:
            v = int(m.group(1))
            if 300 <= v <= 2000:
                return v
    elif kind == "gpu":
        m = re.search(r"(\d{1,2})\s*G(?:B)?\b", nm)
        if m:
            v = int(m.group(1))
            if 2 <= v <= 48:
                return v
    return None


def main():
    d = json.load(io.open(P, encoding="utf-8"))
    conflicts = []

    # 只校验电源（名字里几乎都带瓦数，最容易比对）
    items = (d.get("psu") or {}).get("items") or []
    for x in items:
        hint = name_hint(x.get("name"), "psu")
        real = x.get("watt")
        if hint and real and abs(hint - real) > 50:
            x["specConflict"] = True
            x["nameHint"] = hint
            conflicts.append((x.get("name"), hint, real, x.get("url")))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))

    print("电源：%d 条名字与页面矛盾" % len(conflicts))
    print()
    for nm, hint, real, url in conflicts:
        print("  %-34s 名字暗示 %sW，页面写 %sW" % ((nm or "")[:32], hint, real))
        print("     %s" % url)
    print()
    print("已标记 specConflict=True（保留页面值，不擅自改）")


if __name__ == "__main__":
    main()
