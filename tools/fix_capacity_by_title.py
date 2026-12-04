# -*- coding: utf-8 -*-
"""用你填写的完整标题，逐条核对并修正库里的型号/容量/规格。

## 序号问题

你的面板序号固定为原始 35 条的顺序（#001~#035）。
我后来按"已核对"重排，导致序号错位、可能改错条目。

所以这里用**原始产品名精确匹配**来定位，不靠序号。

## 你要修的问题（举例）

#013 库里「Colorful CF500 镭风（2TB）」¥629
     标题「CF500 960G ... ¥629」
     → 2TB 是错的，实际 960GB

同类问题都要查：库里容量 vs 标题容量
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

# 你填的原始数据（按面板序号）
RAW = json.loads(r"""{"#001":{"s":"929"},"#002":{"s":"1688"},"#003":{"s":"只有5600价格1018","b":"只有5600，价格1126.2"},"#004":{"s":"115"},"#005":{"s":"555"},"#006":{"s":"279"},"#007":{"s":"640"},"#008":{"s":"99"},"#009":{"p":"金百达32GB(16GX2)套装DDR5 6000台式内存条国产DDR5颗粒银爵 C36 可开发票 ￥"},"#010":{"p":"金百达32GB(16GX2)套装DDR5 6000台式内存条国产DDR5颗粒银爵 C36 可开发票 ￥1929"},"#011":{"p":"铭瑄（MAXSUN）DDR4内存 瑷雪 16G 游戏电竞台式内存条 白色马甲条 3600MHz 32G（16G*2）【英特尔专用】 收藏 ¥1329"},"#012":{"p":"金士顿NV3 M.2 NVMe协议PCIe4.0 固态硬盘ssdPS5主机升级扩容NV3 可开专票 ￥1299"},"#013":{"p":"七彩虹（Colorful）SSD固态硬盘 高速SATA3.0接口 PCIE3.0 NVMe协议 台式笔记本固态硬盘 CF500 960G【SATA3.0接口】 收藏 ¥629内存960G"},"#014":{"p":"Acer/宏碁二手M.2固态硬盘1TB掠夺者 GM7 GM7000拆机PCle4.0固态 已售 200+ 超1千人加购 ￥2870"},"#015":{"p":"【自营】铠侠VE10固态硬盘M.2 NVMe 5.0台式电脑笔记本SSD 已售 100+ 可开发票 超400人加购 ￥1369大小1TB内存"},"#016":{"p":"1TB 酷鱼520(5000MB/S)PCIe4.0 QLC颗粒   999元"},"#017":{"p":"佰维 NV7200 1TB+送固态散热片   1399"},"#018":{"p":"Lexar/雷克沙LNS100-256GB SATA3硬盘2.5寸固态硬盘512G 电脑硬盘 已售 66 ￥539"},"#019":{"p":"Great Wall/长城GW600S全新512G1T固态硬盘2.5寸SSD硬盘1G大缓存 已售 4 ￥468"},"#020":{"p":"致态TiPlus7100固态硬盘512G台式机笔记本游戏本PS5时创意SCYG ￥"},"#021":{"p":"致态TiPlus7100固态硬盘512G台式机笔记本游戏本PS5时创意SCYG ￥499"},"#022":{"p":"海韵（SEASONIC）【FOCUS SPX】750W 白金级 SFX 小电源｜紧凑型装机首选 收藏 ¥1099"},"#023":{"p":"华硕AsusB360M/Z390M-PLUS/Z370M/Z370G/B365M 支持DDR4 9代Z390M PRO GAMING 拆机主板 TUF B360M-PLUS GAMING S    280.48"},"#024":{"p":"118"},"#025":{"p":"拆机主板  224.03"},"#026":{"p":"ROG华硕STRIX猛禽Z790-A GAMING吹雪S银白WIFI6E超频主板DDR5内存 已售 0 ￥2499"},"#027":{"p":"1887"},"#028":{"p":"324.57"},"#029":{"p":"超频三红海mini静音版  29.9"},"#030":{"p":"AE240 WHITE ARGB   269.41"},"#031":{"p":"79"},"#032":{"p":"FW360 黑色带灯2.4吋IPS液晶屏  478"},"#033":{"p":"CQ125 ARGB BLACK   110.67"},"#034":{"p":"AQUA ELITE V1 V2 系列水冷    259"},"#035":{"p":"FROZEN WARFRAME 360 SE ARGB BLACK【2英寸】黑色寒冰装甲SE    419"}}""")


def caps(text):
    s = str(text or "").upper()
    out = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*TB", s):
        out.add(int(float(m.group(1)) * 1024))
    for m in re.finditer(r"(\d+)\s*GB", s):
        v = int(m.group(1))
        if 60 <= v <= 16384:
            out.add(v)
    for m in re.finditer(r"(\d{3,4})\s*G(?![A-Z])", s):
        v = int(m.group(1))
        if 60 <= v <= 16384:
            out.add(v)
    return out


# 序号 → 原始产品名（这是你面板里的固定顺序，改前不要动）
ORDER = {
    "#001": ("cpu", "AMD Ryzen 7 5700X"),
    "#002": ("cpu", "Intel 酷睿 i9 13900K"),
    "#003": ("cpu", "AMD Ryzen 5 5600G"),
    "#004": ("cpu", "Intel 酷睿i3 8100"),
    "#005": ("cpu", "Intel 酷睿i7 8700"),
    "#006": ("cpu", "Intel 酷睿i5 8400"),
    "#007": ("cpu", "Intel 酷睿i7 9700"),
    "#008": ("cpu", "Intel 酷睿i3 9100F"),
    "#009": ("ram", "金百达银爵 8G DDR4 3600"),
    "#010": ("ram", "金百达银爵 16GB DDR4 3600"),
    "#011": ("ram", "铭瑄 瑷雪 32GB 16GB*2  DDR4 3600"),
    "#012": ("ssd", "金士顿NV2 NVMe（250GB）"),
    "#013": ("ssd", "Colorful CF500 镭风（2TB）"),
    "#014": ("ssd", "Acer宏碁 掠夺者 GM7 4TB"),
    "#015": ("ssd", "铠侠VE10（4TB）"),
    "#016": ("ssd", "希捷酷玩520（1TB）"),
    "#017": ("ssd", "佰维NV7200（4TB）"),
    "#018": ("ssd", "Lexar（雷克沙）NM710 500GB"),
    "#019": ("ssd", "长城GW600S（1TB）"),
    "#020": ("ssd", "致态TiPlus7100 2TB"),
    "#021": ("ssd", "致态TiPlus7100 1TB"),
    "#022": ("psu", "海韵SPX750"),
    "#023": ("motherboard", "华硕TUF B360M-PLUS GAMING S强化型"),
    "#024": ("motherboard", "华硕P8B75-V全固态电容"),
    "#025": ("motherboard", "华硕PRIME Z370-P双原生M.2"),
    "#026": ("motherboard", "华硕ROG MAXIMUS Z790 EXTREME"),
    "#027": ("motherboard", "华硕ROG MAXIMUS Z890 HERO"),
    "#028": ("cooler", "酷冷至尊Hyper 612 APEX双莫比乌斯风"),
    "#029": ("cooler", "超频三红海至尊版多平台CPU散热器"),
    "#030": ("cooler", "利民AQUA ELITE 240 BLACK V3双平台兼容"),
    "#031": ("cooler", "酷冷至尊挑战者SE ARGB 3DHP两热管散热器金属顶盖"),
    "#032": ("cooler", "利民FROZEN WARFRAME 360 BLACK ARGB模块化可"),
    "#033": ("cooler", "瓦尔基里CQ125 ARGB BLACK6根6mm高性能热管"),
    "#034": ("cooler", "利民AQUA ELITE 240 WHITE V2 ARGB双平台兼容"),
    "#035": ("cooler", "利民FROZEN WARFRAME 360 BLACK"),
}

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))

print("=" * 88)
print("容量核对（按原始序号 → 精确名称定位）")
print("=" * 88)

fixes = []
for sid, (kind, name) in ORDER.items():
    v = RAW.get(sid) or {}
    txt = v.get("p") or v.get("s") or v.get("b") or ""
    if not txt:
        continue

    # 找库里这条
    found = None
    for x in (d.get(kind) or {}).get("items") or []:
        if str(x.get("name") or "") == name:
            found = x
            break
    if not found:
        continue

    lib_cap = found.get("capGB")
    if not lib_cap:
        continue
    t_caps = caps(txt)
    if not t_caps or lib_cap in t_caps:
        continue

    print("\n  🔴 %s %s" % (sid, name))
    print("       库里容量 %sG  ←  标题容量 %s" % (lib_cap, sorted(t_caps)))
    # 选标题里最接近的容量
    best = min(t_caps, key=lambda c: abs(c - lib_cap))
    print("       建议改为 %sG（¥%s）" % (best, found.get("price")))
    fixes.append((sid, kind, found, lib_cap, best, txt))

print()
print("=" * 88)
print("共 %d 条需要改容量" % len(fixes))
print("=" * 88)

if fixes:
    print("\n自动应用修正：")
    for sid, kind, x, oldc, newc, txt in fixes:
        x["capGB"] = newc
        x["capFixed"] = "按商品标题修正（原 %dG）" % oldc
        # 名字里的容量也改
        nm = x["name"]
        if oldc >= 1024:
            nm = nm.replace("（%dTB）" % (oldc // 1024), "（%dGB）" % newc)
            nm = nm.replace("%dTB" % (oldc // 1024), "%dGB" % newc)
        else:
            nm = nm.replace("（%dGB）" % oldc, "（%dGB）" % newc)
            nm = nm.replace("%dGB" % oldc, "%dGB" % newc)
        if nm != x["name"]:
            x["name"] = nm
        print("  ✓ %s → %s（%dG→%dG）" % (sid, x["name"][:40], oldc, newc))

    json.dump(d, open(P, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("\n已写回")
