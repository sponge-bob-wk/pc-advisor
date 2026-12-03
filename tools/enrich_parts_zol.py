# -*- coding: utf-8 -*-
"""适配 ZOL 新版页面结构，抓配件真实规格。

## 背景

用户质疑：「被正则表达式跳过了。怎么还有代码限制模型发挥？」

对。用正则从**商品名**猜规格是错的。正确做法是从**参数页**抓，
页面上写着「额定功率：750W」—— 那是厂商数据，不是猜的。

## 发现

ZOL 改版了。`zol_fetch.parse_params()` 用的旧正则是：

    <th><span id="newPmName_\\d+">(名字)</span></th><td>(值)</td>

新版实际结构是：

    <p><span>额定功率：</span>750W</p>

两种格式并存（笔记本参数页可能还是旧版），所以要**都支持**。

## 做法

新增一个能同时吃两种结构的解析函数，不覆盖原函数
（原函数还在被 zol_to_pool.py 用着，改它有风险）。
"""
import io
import json
import re
import sys
import time

sys.path.insert(0, r"E:\电脑涨价分析\tools")
sys.stdout.reconfigure(encoding="utf-8")

import zol_fetch as Z

P = r"E:\电脑涨价分析\data\parts.json"

# 新版结构：<p><span>名字：</span>值</p>
# 🔴 2026-12-03：**<p> 可能带属性**（如 title=16GB），不能写死 <p>\s*<span>。
#    实测：<p title=16GB><span>显存容量：</span>16GB</p>
_P_NEW = re.compile(
    r"<p[^>]*>\s*<span>([^<：]{2,20})[：:]</span>([^<]{1,120})</p>")


def parse_params_any(html):
    """解析 ZOL 参数页，兼容新旧两种结构。"""
    got = {}
    # ① 新版：<p><span>名字：</span>值</p>
    for name, val in _P_NEW.findall(html or ""):
        n = Z._clean(name).rstrip("：:")
        v = Z._clean(val)
        if n and v and n not in got:
            got[n] = v
    # ①b 新版藏在 data-text 属性里的（显卡显存就在这）
    #     <a class="param-detail" data-text="显存容量：16GB&#10;显存位宽：...">
    for attr in re.findall(r'data-text="([^"]{10,600})"', html or ""):
        # ⚠️ 不能先 _clean（它会把换行压成空格），要先还原分隔符
        txt = attr.replace("&#10;", "\n").replace("\\n", "\n")
        txt = re.sub(r"<[^>]+>", "", txt)
        for line in txt.split("\n"):
            line = line.strip()
            m2 = re.match(r"^([^：:]{2,20})[：:]\s*(.+)$", line)
            if m2:
                n2 = m2.group(1).strip()
                v2 = m2.group(2).strip()
                if n2 and v2 and n2 not in got:
                    got[n2] = v2

    # ② 旧版：<th><span id="newPmName_N">名字</span></th><td>值</td>
    try:
        for name, block in Z._PARAM.findall(html or ""):
            n = Z._clean(name)
            v = Z._clean(block)
            if n and v and n not in got:
                got[n] = v
    except Exception:
        pass
    return got


FIELD_MAP = {
    "gpu": {
        # 🔴 2026-12-03：显存容量是页面上真实写的（"显存容量：16GB"），
        #    不是我猜的。位宽、频率也一并取。
        "显存容量": ("vramGB", "num"),
        "显存位宽": ("busWidth", "str"),
        "显存频率": ("vramClock", "str"),
        "显存类型": ("vramType", "str"),
        "产品型号": ("model", "str"),
        "芯片厂商": ("vendor", "str"),
        "建议电源": ("psuSuggest", "str"),
    },
    "cpu": {
        # 🔴 2026-12-03：**只抓页面上真有的字段。**
        #    ZOL 很多 CPU 页的「核心数量/线程数」写的是「暂无数据」——
        #    那就留空，不猜。
        #    但「CPU系列」「插槽类型」「CPU主频」基本都有，这些是真数据。
        "核心数量": ("cores", "num"),
        "线程数": ("threads", "num"),
        "CPU主频": ("baseClock", "str"),
        "最高睿频": ("turboClock", "str"),
        "插槽类型": ("socket", "str"),
        "CPU系列": ("series", "str"),
        "三级缓存": ("l3Cache", "str"),
        "内存类型": ("memSupport", "str"),
        "最大加速功耗（MTP）": ("tdp", "str"),
    },
    "ram": {
        "内存容量": ("capGB", "num"),
        "内存类型": ("gen", "str"),
        "内存主频": ("mhz", "num"),
    },
    "ssd": {
        "存储容量": ("capGB", "num"),
        "接口类型": ("form", "str"),
    },
    "psu": {
        "额定功率": ("watt", "num"),
        "80PLUS认证": ("cert", "str"),
        "出线类型": ("modular", "str"),
        "电源类型": ("psuType", "str"),
    },
    "motherboard": {
        "主芯片组": ("chipset", "str"),
        "CPU插槽": ("socket", "str"),
        "内存类型": ("memType", "str"),
    },
    "case": {
        "机箱类型": ("caseType", "str"),
    },
    "cooler": {
        "散热方式": ("coolType", "str"),
    },
}


def to_num(v):
    m = re.search(r"([\d.]+)", str(v or ""))
    if not m:
        return None
    try:
        f = float(m.group(1))
        return int(f) if f == int(f) else f
    except (TypeError, ValueError):
        return None


def main(per_kind):
    d = json.load(io.open(P, encoding="utf-8"))
    print("=" * 70)
    for kind, fmap in FIELD_MAP.items():
        items = (d.get(kind) or {}).get("items") or []
        tried = got = 0
        for x in items:
            url = x.get("url") or ""
            m = re.search(r"/index(\d+)\.shtml", url)
            if not m:
                continue
            tried += 1
            if tried > per_kind:
                break
            try:
                html = Z.fetch(Z.param_url(m.group(1)))
                params = parse_params_any(html)
            except Exception as e:
                print("    抓取失败 %s: %s"
                      % ((x.get("name") or "")[:18], str(e)[:36]))
                continue
            if not params:
                continue
            changed = False
            for cn, (field, typ) in fmap.items():
                for pk, pv in params.items():
                    if cn in pk:
                        v = to_num(pv) if typ == "num" else str(pv).strip()[:40]
                        if v not in (None, "", 0, "暂无数据"):
                            x[field] = v
                            changed = True
                        break
            if changed:
                got += 1
            time.sleep(0.4)
        print("  %-12s 抓 %2d 条，补到 %2d 条" % (kind, tried, got))

    io.open(P, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=1))
    print("=" * 70)
    print("写回完成")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    print("每类抓 %d 条（试跑）" % n)
    main(n)
