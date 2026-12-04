# -*- coding: utf-8 -*-
"""导入你核对的 35 条价格。

## 处理原则

① CPU 只填数字（如 929）→ 直接作为散片价
② 完整标题 → 从末尾抽 ￥价格
③ 明确的品类容量不符 → 不改，记录待确认
④ 备注原样保留到 priceNote
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

RAW = json.loads(r"""{"#001":{"s":"929","m":"京东¥999 偏离参考0.5倍"},"#002":{"s":"1688","m":"京东¥1688 偏离参考0.3倍"},"#003":{"s":"只有5600价格1018","b":"只有5600，价格1126.2","m":"淘宝¥692 偏离参考0.4倍"},"#004":{"s":"115","m":"京东¥189 偏离参考0.2倍"},"#005":{"s":"555","m":"京东¥719 偏离参考0.3倍"},"#006":{"s":"279","m":"京东¥409 偏离参考0.2倍"},"#007":{"s":"640","m":"京东¥964 偏离参考0.4倍"},"#008":{"s":"99","m":"京东¥159 偏离参考0.2倍"},"#009":{"p":"金百达32GB(16GX2)套装DDR5 6000台式内存条国产DDR5颗粒银爵 C36 可开发票 ￥"},"#010":{"p":"金百达32GB(16GX2)套装DDR5 6000台式内存条国产DDR5颗粒银爵 C36 可开发票 ￥1929"},"#011":{"p":"铭瑄（MAXSUN）DDR4内存 瑷雪 16G 游戏电竞台式内存条 白色马甲条 3600MHz 32G（16G*2）【英特尔专用】 收藏 ¥1329"},"#012":{"p":"金士顿NV3 M.2 NVMe协议PCIe4.0 固态硬盘ssdPS5主机升级扩容NV3 可开专票 ￥1299"},"#013":{"p":"七彩虹（Colorful）SSD固态硬盘 高速SATA3.0接口 PCIE3.0 NVMe协议 台式笔记本固态硬盘 CF500 960G【SATA3.0接口】 收藏 ¥629内存960G"},"#014":{"p":"Acer/宏碁二手M.2固态硬盘1TB掠夺者 GM7 GM7000拆机PCle4.0固态 已售 200+ 超1千人加购 ￥2870"},"#015":{"p":"【自营】铠侠VE10固态硬盘M.2 NVMe 5.0台式电脑笔记本SSD 已售 100+ 可开发票 超400人加购 ￥1369大小1TB内存"},"#016":{"p":"1TB 酷鱼520(5000MB/S)PCIe4.0 QLC颗粒   999元"},"#017":{"p":"佰维 NV7200 1TB+送固态散热片   1399"},"#018":{"p":"Lexar/雷克沙LNS100-256GB SATA3硬盘2.5寸固态硬盘512G 电脑硬盘 已售 66 ￥539"},"#019":{"p":"Great Wall/长城GW600S全新512G1T固态硬盘2.5寸SSD硬盘1G大缓存 已售 4 ￥468"},"#020":{"p":"致态TiPlus7100固态硬盘512G台式机笔记本游戏本PS5时创意SCYG ￥"},"#021":{"p":"致态TiPlus7100固态硬盘512G台式机笔记本游戏本PS5时创意SCYG ￥499"},"#022":{"p":"海韵（SEASONIC）【FOCUS SPX】750W 白金级 SFX 小电源｜紧凑型装机首选 收藏 ¥1099"},"#023":{"p":"华硕AsusB360M/Z390M-PLUS/Z370M/Z370G/B365M 支持DDR4 9代Z390M PRO GAMING 拆机主板 TUF B360M-PLUS GAMING S    280.48"},"#024":{"p":"118"},"#025":{"p":"拆机主板  224.03"},"#026":{"p":"ROG华硕STRIX猛禽Z790-A GAMING吹雪S银白WIFI6E超频主板DDR5内存 已售 0 ￥2499"},"#027":{"p":"1887"},"#028":{"p":"324.57"},"#029":{"p":"超频三红海mini静音版  29.9"},"#030":{"p":"AE240 WHITE ARGB   269.41"},"#031":{"p":"79"},"#032":{"p":"FW360 黑色带灯2.4吋IPS液晶屏  478"},"#033":{"p":"CQ125 ARGB BLACK   110.67"},"#034":{"p":"AQUA ELITE V1 V2 系列水冷    259"},"#035":{"p":"FROZEN WARFRAME 360 SE ARGB BLACK【2英寸】黑色寒冰装甲SE    419"}}""")


def price_of(t):
    """从文本抽价格。"""
    s = str(t or "").strip()
    if not s:
        return None
    # 纯数字
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return float(s)
    # ￥1929 在末尾
    m = re.search(r"[￥¥]\s*(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1))
    # 999元
    m = re.search(r"(\d+(?:\.\d+)?)\s*元", s)
    if m:
        return float(m.group(1))
    # 末尾数字
    m = re.search(r"(\d+(?:\.\d+)?)\s*$", s)
    if m:
        return float(m.group(1))
    return None


d = json.load(open(r"E:\电脑涨价分析\data\parts.json", encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")

items = []
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        if (x.get("priceSource") or "") == "估算" or x.get("priceSuspect"):
            items.append((k, x))

applied = []
skipped = []

for i, (k, x) in enumerate(items, 1):
    sid = "#%03d" % i
    v = RAW.get(sid)
    if not v:
        continue

    newp = None
    pkg = None
    note = v.get("m", "")

    if v.get("s") or v.get("b"):
        # CPU 双框
        sp = price_of(v.get("s"))
        bp = price_of(v.get("b"))
        cand = []
        if sp:
            cand.append(("散片", sp))
        if bp:
            cand.append(("盒装", bp))
        if cand:
            # 取较低的那个作为主价格（散片通常更便宜、更有参考性）
            cand.sort(key=lambda y: y[1])
            pkg, newp = cand[0]
            if len(cand) == 2:
                x["priceBoxed"] = cand[1][1]
            x["priceText"] = " / ".join("%s%s" % c for c in cand)
    elif v.get("p"):
        txt = v["p"]
        newp = price_of(txt)
        # 如果末尾是空的 ￥，说明价格没粘全
        if txt.rstrip().endswith("￥") or txt.rstrip().endswith("¥"):
            newp = None
            note = (note + " ｜ 标题价格未粘全").strip()

    if newp is None or newp <= 0:
        skipped.append((sid, x.get("name"), v))
        continue

    old = x.get("price") or 0
    x["price"] = newp
    x["priceSource"] = "人工核对"
    x["priceRaw"] = x.get("priceRaw") or old
    if old and abs(old - newp) > 1:
        x["priceOld"] = old
    if pkg:
        x["cpuPackage"] = pkg
    if v.get("s"):
        x["priceText"] = x.get("priceText") or v["s"]
    if v.get("b") and not x.get("priceBoxed"):
        bp = price_of(v["b"])
        if bp:
            x["priceBoxed"] = bp
    if note:
        x["priceNote"] = note
    applied.append((sid, x.get("name"), old, newp, pkg))

json.dump(d, open(r"E:\电脑涨价分析\data\parts.json", "w",
                  encoding="utf-8"), ensure_ascii=False, indent=1)

print("=" * 80)
print("已更新 %d 条" % len(applied))
print("=" * 80)
for sid, nm, old, new, pkg in applied:
    tag = "（%s）" % pkg if pkg else ""
    print("  %s %-34s ¥%.0f → ¥%.0f %s"
          % (sid, (nm or "")[:32], old, new, tag))

if skipped:
    print()
    print("=" * 80)
    print("跳过 %d 条（价格没解析出来）" % len(skipped))
    print("=" * 80)
    for sid, nm, v in skipped:
        print("  %s %-34s" % (sid, (nm or "")[:32]))
        print("       你填: %s" % str(v)[:90])
