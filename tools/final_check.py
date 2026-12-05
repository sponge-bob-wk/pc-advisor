# -*- coding: utf-8 -*-
"""答辩前最终检查清单。

## 检查项

① 服务健康
② 数据完整性
③ 关键功能可用
④ 链接可访问
⑤ 响应速度
⑥ 无异常残留

输出一份可直接看的检查报告。
"""
import json
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

B = "http://127.0.0.1:7860"
PASS, FAIL, WARN = [], [], []


def ck(name, cond, detail="", warn_only=False):
    if cond:
        PASS.append(name)
        print("  ✓ %-40s %s" % (name, detail[:44]))
    else:
        if warn_only:
            WARN.append((name, detail))
            print("  ⚠️ %-40s %s" % (name, detail[:44]))
        else:
            FAIL.append((name, detail))
            print("  🔴 %-40s %s" % (name, detail[:44]))


def ask(q, uid="final"):
    body = json.dumps({"text": q}).encode()
    req = urllib.request.Request(B + "/api/chat?u=" + uid, data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    d = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return d, time.time() - t0


print("=" * 88)
print("① 服务健康")
print("=" * 88)
try:
    h = json.loads(urllib.request.urlopen(B + "/api/health", timeout=10).read())
    ck("服务在线", True, "model=%s" % h.get("model"))
    ck("后端是阿里云", h.get("model") == "deepseek-v4.1-flash",
       str(h.get("model")))
    ck("代码最新", not h.get("code_newer_than_proc"),
       "code_newer=%s" % h.get("code_newer_than_proc"))
except Exception as e:
    ck("服务在线", False, str(e)[:40])

print()
print("=" * 88)
print("② 数据完整性")
print("=" * 88)
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

offers = core.merged_offers()
ck("机型数量", len(offers) >= 200, "%d 台" % len(offers))

parts = json.load(open(r"E:\电脑涨价分析\data\parts.json", encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
p_total = sum(len((parts.get(k) or {}).get("items") or []) for k in KINDS)
ck("配件数量", p_total >= 350, "%d 条" % p_total)

# 每类都要有货
empty = [k for k in KINDS
         if not ((parts.get(k) or {}).get("items"))]
ck("8 类配件都有货", not empty, "空类: %s" % empty if empty else "全部有")

# 链接覆盖
has_link = sum(1 for o in offers
               if "jd.com" in str(o.get("buyUrl") or o.get("url") or "")
               or "taobao" in str(o.get("buyUrl") or ""))
pct = 100 * has_link / len(offers)
ck("机型链接覆盖", pct >= 85, "%.0f%%" % pct, warn_only=True)

p_link = sum(1 for k in KINDS
             for x in ((parts.get(k) or {}).get("items") or [])
             if x.get("buyUrl"))
ck("配件链接覆盖", p_link == p_total, "%d/%d" % (p_link, p_total))

print()
print("=" * 88)
print("③ 关键功能")
print("=" * 88)
d, sec = ask("预算8000推荐游戏本", "f1")
cards = d.get("cards") or []
ck("推荐功能", len(cards) > 0, "%d 张，%.1fs" % (len(cards), sec))
ck("推荐速度", sec < 15, "%.1fs" % sec)

d, sec = ask("预算8000配一台打游戏的台式机", "f2")
pcs = d.get("pcBuilds") or []
ck("装机功能", len(pcs) > 0,
   "%d 件，%.1fs" % (len(pcs[0].get("parts") or []) if pcs else 0, sec))
if pcs:
    parts_list = pcs[0].get("parts") or []
    ck("装机配件齐全", len(parts_list) >= 7, "%d 件" % len(parts_list))
    ck("装机每件有链接",
       all(p.get("url") for p in parts_list), "")
    calc = sum(p.get("price") or 0 for p in parts_list)
    ck("装机合计准确",
       abs(calc - (pcs[0].get("total") or 0)) < 2,
       "算 ¥%.0f vs 显示 ¥%s" % (calc, pcs[0].get("total")))

d, sec = ask("库里有几台游戏本", "f3")
rep = str(d.get("reply") or "")
ck("统计功能", "106" in rep, rep[:36])
ck("统计速度", sec < 8, "%.1fs" % sec)

d, sec = ask("你的系统架构是怎样的", "f4")
rep = str(d.get("reply") or "")
ck("能答项目问题", any(w in rep for w in ("模型层", "工具层", "三层")),
   rep[:40])

print()
print("=" * 88)
print("④ 链接可访问性")
print("=" * 88)
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
      "Mobile/15E148 Safari/604.1")
tested = ok_n = 0
for c in cards[:3]:
    u = str(c.get("buyUrl") or c.get("url") or "")
    if not u.startswith("http"):
        continue
    tested += 1
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as r:
            r.read(20000)
        ok_n += 1
    except Exception:
        pass
ck("推荐卡片链接可访问", ok_n == tested, "%d/%d" % (ok_n, tested),
   warn_only=True)

print()
print("=" * 88)
print("⑤ 边界处理")
print("=" * 88)
for q, uid in [("预算100推荐电脑", "e1"), ("有卖卫星的吗", "e2"),
               ("", "e3")]:
    try:
        d, sec = ask(q, uid)
        rep = str(d.get("reply") or "")
        ck("边界: %s" % (q[:12] or "(空)"),
           bool(rep) and "Traceback" not in rep, rep[:32])
    except Exception as e:
        ck("边界: %s" % (q[:12] or "(空)"), False, str(e)[:30])

print()
print("=" * 88)
print("最终结论")
print("=" * 88)
print("  通过 %d 项" % len(PASS))
if WARN:
    print("  警告 %d 项（不影响演示）" % len(WARN))
    for n, d_ in WARN:
        print("    ⚠️ %s → %s" % (n, d_))
if FAIL:
    print("  失败 %d 项（必须修）" % len(FAIL))
    for n, d_ in FAIL:
        print("    🔴 %s → %s" % (n, d_))
else:
    print()
    print("  ✅ 答辩可以开始")
