# -*- coding: utf-8 -*-
"""重新审视「不匹配」的 29 条，区分真错和误判。

## 误判案例

❌ 联想小新Pro14（锐龙200/24G/Radeon780M/14.0"）
   标题：联想笔记本电脑小新Pro14超能本 锐龙7 H255 24G 1T 2.8K
   → 实际是同一台！「锐龙200」是系列名，「锐龙7 H255」是具体型号

❌ 惠普HyperX 暗影精灵 Pro（R99955HX/16G）
   标题：惠普（HP）HyperX暗影精灵PRO 16国家补贴 电竞游戏本 锐龙版
   → 同一台！型号细节没写但系列对得上

## 真错案例

❌ 戴尔XPS（i71360P/16G/IrisXe）
   标题：戴尔 XPS13 9345 骁龙X
   → 真的不同！XPS 是 Intel i7-1360P，标题是骁龙X版

## 更好的判据

1. 提取「品牌 + 产品线关键词」，不看具体 CPU 写法
2. 相近即通过（如「小新Pro14」对上「小新Pro14超能本」）
3. 明显不同才拒（如 XPS 对上 XPS13 骁龙版，型号系列都不同）
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\laptop_ecom_raw.json"
d = json.load(open(P, encoding="utf-8"))

print("=" * 90)
print("重新评估「不匹配」的京东链接")
print("=" * 90)


def core_tokens(name):
    """提取产品核心标识：品牌 + 系列 + 数字型号。"""
    s = str(name or "")
    # 去括号内容（那是配置）
    s = re.sub(r"[（(][^）)]*[）)]", " ", s)
    # 提取中文品牌/系列 + 英文数字型号
    parts = re.findall(r"[\u4e00-\u9fa5]{2,}|[A-Za-z]+\d*|\d+", s)
    # 保留长度≥2 的
    return [p.lower() for p in parts if len(p) >= 2]


def judge(name, title):
    """判断是否同一产品。返回 (结论, 理由)。"""
    if not title:
        return "fail", "链接打不开"

    nt = core_tokens(name)
    tt = str(title).lower()

    # ① 系列关键词命中
    hits = [t for t in nt if t in tt]

    # ② 品牌必须命中（中文品牌名）
    brands = ["联想", "华硕", "惠普", "戴尔", "华为", "荣耀", "小米", "宏碁",
              "机械革命", "msi", "微星", "雷神", "神舟", "七彩虹", "thinkpad",
              "thinkbook", "surface", "matebook", "macbook", "拯救者",
              "天选", "暗影精灵", "星book", "小新", "无畏", "灵耀", "宗卫"]
    name_brand = [b for b in brands if b in str(name).lower()]
    title_has_brand = any(b in tt for b in name_brand) if name_brand else True

    if not title_has_brand:
        return "fail", "品牌不符（%s）" % (name_brand[0] if name_brand else "?")

    # ③ 关键型号数字比对
    name_nums = re.findall(r"\d{3,5}", re.sub(r"[（(][^）)]*[）)]", "", str(name)))
    title_nums = re.findall(r"\d{3,5}", title)
    num_hit = [n for n in name_nums if n in title_nums]

    # ④ 综合判断
    if len(hits) >= 2:
        return "ok", "系列关键词命中 %s" % hits[:3]
    if len(hits) == 1 and num_hit:
        return "ok", "关键词 %s + 型号 %s" % (hits, num_hit[:2])
    if num_hit:
        return "ok", "型号数字匹配 %s" % num_hit[:3]
    if len(hits) == 1:
        return "maybe", "仅命中 %s" % hits
    return "fail", "无匹配（名=%s）" % nt[:4]


# 需要重新评估的：之前判 fail 的
# 从原始数据里找京东链接但不匹配的
# （上一轮的 jd_bad 没存，这里从名字+标题重新跑）
BAD_SAMPLES = [
    ("联想小新Pro14（锐龙200/24G/Radeon780M/14.0\"）",
     "联想笔记本电脑小新Pro14超能本 锐龙7 H255 24G 1T 2.8K 120Hz"),
    ("联想小新Pro14（锐龙200/32G/Radeon780M/14.0\"）",
     "联想笔记本电脑小新Pro14超能本 锐龙7 H255 32G 1T 2.8K 120Hz"),
    ("联想拯救者 创世 Ultra（Ultra9290HX/92G/RTX5090/18.0\"）",
     "联想拯救者 创世 18英寸个人AI移动工作站电竞游戏本笔记本电脑 4K 240Hz"),
    ("戴尔XPS（i71360P/16G/IrisXeGraphics/13.4\"）",
     "戴尔（DELL）国家补贴 笔记本电脑 XPS13 9345 骁龙X 高性能轻薄本"),
    ("惠普HyperX 暗影精灵 Pro（R99955HX/16G/RTX5070/16.0\"）",
     "惠普（HP）HyperX暗影精灵PRO 16国家补贴 电竞游戏本笔记本电脑锐龙版"),
    ("联想宗卫CF4720J-63f 飞腾D3000M/32G/4T/集显/2.8K屏",
     "联想宗卫CF4720J-63f 国产信创笔记本电脑主机D3000M/32G内存/4T固态"),
]

for nm, t in BAD_SAMPLES:
    verdict, why = judge(nm, t)
    icon = {"ok": "✓", "maybe": "⚠️", "fail": "✗"}[verdict]
    print("\n%s %s" % (icon, nm[:52]))
    print("    标题: %s" % t[:66])
    print("    判定: %s" % why)
