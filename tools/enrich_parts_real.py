# -*- coding: utf-8 -*-
"""从 ZOL 参数页抓配件真实规格（替代正则猜）。

## 用户质疑

「被正则表达式跳过了。怎么还有代码限制模型发挥？」

说得对。用正则从商品名里解析规格，本质是**代码在制造事实**：
  · 「海韵SPX750」我按「末尾 3 位数字」猜 750W —— 没验证过
  · 「技嘉猎鹰白金 850PG5」我猜 850W —— 名字里确实有，但仍是猜

正确做法：**数据从页面抓，不猜。**

项目里已有 `tools/zol_fetch.py`，实测能从 ZOL 参数页解析 23-42 个真实参数项
（文档写明「无需登录、无验证码、一页 1.6 秒」）。

## 做法

对每个配件，抓它的参数页，取真实规格字段写回 parts.json。
抓不到的留空 —— **不猜**。

⚠️ 这是「代码执行」（抓取、解析），不是「代码判断」。
   判断（哪个配件适合用户）仍然是模型的事。
"""
import io
import json
import os
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z

P = r"E:\电脑涨价分析\data\parts.json"

# 配件类别 → ZOL 参数页里对应的关键字段名（中文）
# 只取我们真正需要的
FIELD_MAP = {
    "gpu": {
        "显存容量": ("vramGB", "num"),
        "显卡芯片": ("chip", "str"),
        "核心频率": ("coreClock", "str"),
        "显存类型": ("vramType", "str"),
    },
    "cpu": {
        "核心数量": ("cores", "num"),
        "线程数": ("threads", "num"),
        "CPU主频": ("baseClock", "str"),
        "接口类型": ("socket", "str"),
    },
    "ram": {
        "内存容量": ("capGB", "num"),
        "内存类型": ("gen", "str"),
        "内存主频": ("mhz", "num"),
    },
    "ssd": {
        "存储容量": ("capGB", "num"),
        "接口类型": ("form", "str"),
        "硬盘尺寸": ("size", "str"),
    },
    "psu": {
        "额定功率": ("watt", "num"),
        "80PLUS认证": ("cert", "str"),
        "电源模组": ("modular", "str"),
        "风扇描述": ("fan", "str"),
    },
    "motherboard": {
        "主芯片组": ("chipset", "str"),
        "CPU插槽": ("socket", "str"),
        "内存类型": ("memType", "str"),
    },
    "case": {
        "机箱类型": ("caseType", "str"),
        "3.5英寸仓位": ("bay35", "str"),
    },
    "cooler": {
        "散热方式": ("coolType", "str"),
        "散热器尺寸": ("coolSize", "str"),
    },
}


def to_num(v):
    """从「16GB」「750W」「6核心」里取数字。"""
    m = re.search(r"([\d.]+)", str(v or ""))
    if not m:
        return None
    try:
        f = float(m.group(1))
        return int(f) if f == int(f) else f
    except (TypeError, ValueError):
        return None


def main(limit_per_kind=9999):
    d = json.load(io.open(P, encoding="utf-8"))
    stats = {}

    for kind, fmap in FIELD_MAP.items():
        node = d.get(kind) or {}
        items = node.get("items") or []
        got = 0
        tried = 0
        for x in items:
            # 已经有关键字段就跳过（不重复抓）
            if any(x.get(f) is not None for f, _ in fmap.values()):
                continue
            url = x.get("url") or ""
            m = re.search(r"/index(\d+)\.shtml", url)
            if not m:
                continue
            tried += 1
            if tried > limit_per_kind:
                break
            try:
                html = Z.fetch(Z.param_url(m.group(1)))
                params = Z.parse_params(html)
            except Exception as e:
                print("  [%s] 抓取失败 %s: %s"
                      % (kind, (x.get("name") or "")[:20], str(e)[:40]))
                continue
            if not params:
                continue
            changed = False
            for cn, (field, typ) in fmap.items():
                if field in x and x[field] is not None:
                    continue
                for pk, pv in params.items():
                    if cn in pk:
                        if typ == "num":
                            v = to_num(pv)
                        else:
                            v = str(pv).strip()[:40]
                        if v not in (None, "", 0):
                            x[field] = v
                            changed = True
                        break
            if changed:
                got += 1
            time.sleep(0.5)          # 限速，别打人家服务器
        stats[kind] = (got, tried)
        print("  %-12s 抓了 %2d 条，%2d 条补到字段" % (kind, tried, got))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print()
    print("写回完成")


if __name__ == "__main__":
    # 先小批量试：每类最多 5 条，确认能抓到再跑全量
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    print("每类最多抓 %d 条（试跑）" % n)
    main(limit_per_kind=n)
