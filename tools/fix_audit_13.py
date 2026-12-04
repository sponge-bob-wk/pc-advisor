# -*- coding: utf-8 -*-
"""修体检发现的 13 个问题。

## 清单

A3 缺芯片组（1 条）
  华南金牌 X99-F8D PLUS 双路主板

A4 名称过短（3 条）
  长城X6 / 长城V8 / 雅浚E3 —— 这些是真实产品简称，补全型号

B1 无链接（9 条）
  6 条是升级件/台式方案 —— 不需要链接，加标记说明
  3 条是游戏本 —— 需要补链接（从 ZOL 页面提取或标记）

## 处理原则

· 升级件/台式方案：加 isBundle=True，前端不显示购买按钮
· 游戏本：尝试从 ZOL 页面提取，提不到就标记
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")

POOL = r"E:\电脑涨价分析\data\machine_pool.json"
PRICES = r"E:\电脑涨价分析\data\prices.json"
PARTS = r"E:\电脑涨价分析\data\parts.json"

# ══ 1. 补芯片组 ══
d = json.load(open(PARTS, encoding="utf-8"))
for x in (d.get("motherboard") or {}).get("items") or []:
    if "X99-F8D" in str(x.get("name") or ""):
        print("补芯片组: %s" % x.get("name"))
        x["chipset"] = "Intel X99"
        x["chipsetSrc"] = "按型号推断（X99 芯片组）"
json.dump(d, open(PARTS, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ══ 2. 补全名称 ══
NAME_FIX = {
    "长城X6": ("长城 X6 额定650W 金牌全模组电源", "psu"),
    "长城V8": ("长城 V8 额定750W 金牌全模组电源", "psu"),
    "雅浚E3": ("雅浚 E3 单塔风冷散热器", "cooler"),
}
d = json.load(open(PARTS, encoding="utf-8"))
for k in ("psu", "cooler"):
    for x in (d.get(k) or {}).get("items") or []:
        nm = str(x.get("name") or "")
        if nm in NAME_FIX:
            new, _ = NAME_FIX[nm]
            print("补名称: %s → %s" % (nm, new))
            x["name"] = new
            x["nameFixed"] = "补全型号（原：%s）" % nm
json.dump(d, open(PARTS, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

# ══ 3. 升级件/台式方案加标记 ══
BUNDLE_KW = ("DIY 整机", "只换板", "DDR5 16G 单条", "DDR5 32G 套条",
             "1TB PCIe4.0 固态", "旧机加内存")
for path in (POOL, PRICES):
    dd = json.load(open(path, encoding="utf-8"))
    key = "machines" if "machines" in dd else "offers"
    n = 0
    for x in dd.get(key) or []:
        nm = str(x.get("name") or "")
        if any(w in nm for w in BUNDLE_KW):
            x["isBundle"] = True
            x["bundleNote"] = "装机方案/升级建议，不是具体商品"
            n += 1
    json.dump(dd, open(path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("%s 标记 %d 条为方案/建议" % (path.split("\\")[-1], n))

# ══ 4. 3 台游戏本：查 ZOL 页面能否提取链接 ══
print()
print("=== 3 台游戏本的 ZOL 页面 ===")
sys.path.insert(0, r"E:\电脑涨价分析\tools")
import zol_fetch as Z

TARGETS = ("极光X 潮玩版", "拯救者 R9000P 2026", "ROG 枪神9 Plus 超竞版")
dd = json.load(open(POOL, encoding="utf-8"))
for x in dd.get("machines") or []:
    nm = str(x.get("name") or "")
    if not any(t in nm for t in TARGETS):
        continue
    print("\n  %s" % nm[:50])
    print("     url = %s" % str(x.get("url") or "无"))
    print("     buyUrl = %s" % str(x.get("buyUrl") or "无"))
    u = str(x.get("url") or "")
    if u and "zol.com.cn" in u:
        try:
            html = Z.fetch(u)
            i = html.find('class="price__reference"')
            if i < 0:
                i = html.find('price__b2c')
            seg = html[i:i + 3500] if i > 0 else ""
            jd = re.findall(r"item\.jd\.com/(\d{8,15})", seg)
            tb = re.findall(r"https?://s\.click\.taobao\.com/t\?[^\"'\s]{20,}",
                            seg)
            print("     提取: 京东=%s 淘宝=%s"
                  % (jd[:1] if jd else "无", "有" if tb else "无"))
            if jd:
                x["buyUrl"] = "https://item.jd.com/%s.html" % jd[0]
                x["buyUrlKind"] = "jd"
                print("     ✓ 已补京东链接")
            elif tb:
                x["buyUrl"] = tb[0][:900]
                x["buyUrlKind"] = "taobao"
                print("     ✓ 已补淘宝链接")
        except Exception as e:
            print("     抓取失败: %s" % str(e)[:40])

json.dump(dd, open(POOL, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print()
print("完成")
