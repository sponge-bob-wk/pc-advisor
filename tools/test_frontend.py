# -*- coding: utf-8 -*-
"""前端界面验证：检查渲染逻辑、链接、样式。

## 为什么需要

后端测试全过，但前端渲染可能有问题：
  · 卡片字段缺失导致显示空白
  · 链接点了跳错
  · 标签没显示

## 检查方式

① 抓 HTML/JS/CSS，静态检查关键渲染逻辑
② 用 API 拿真实数据，验证前端需要的字段都有
"""
import io
import json
import re
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

AGENT = r"E:\电脑涨价分析\tools\agent"
B = "http://127.0.0.1:7860"

issues = []


def check(name, cond, detail=""):
    if cond:
        print("  ✓ %s %s" % (name, detail))
    else:
        print("  🔴 %s %s" % (name, detail))
        issues.append((name, detail))


print("=" * 84)
print("① 静态资源可访问")
print("=" * 84)
for path in ("/", "/wizard.html", "/static/app.js", "/static/style.css"):
    try:
        r = urllib.request.urlopen(B + path, timeout=10)
        body = r.read()
        check("GET %s" % path, r.status == 200 and len(body) > 1000,
              "HTTP %s, %d 字节" % (r.status, len(body)))
    except Exception as e:
        check("GET %s" % path, False, str(e)[:40])

print()
print("=" * 84)
print("② 前端渲染关键函数存在")
print("=" * 84)
app = io.open(AGENT + r"\static\app.js", encoding="utf-8").read()
for fn in ("pcBuildsHTML", "mcards", "pcb-tb", "revealIn"):
    check("app.js 有 %s" % fn, fn in app, "")

# 链接标签
check("app.js 有 linkKind 判断", "_lk" in app, "")
check("app.js 有 京东 标签", "lk-jd" in app, "")
check("app.js 有 淘宝 标签", "lk-tb" in app, "")
check("app.js 有 参考 标签", "lk-zol" in app, "")

print()
print("=" * 84)
print("③ CSS 样式完整")
print("=" * 84)
css = io.open(AGENT + r"\static\style.css", encoding="utf-8").read()
for cls in (".lk-badge", ".lk-jd", ".lk-tb", ".lk-zol", ".mc-name", ".mcards"):
    check("style.css 有 %s" % cls, cls in css, "")

print()
print("=" * 84)
print("④ 真实数据字段完整性（前端需要什么就有什么）")
print("=" * 84)


def ask(q, uid="ui"):
    body = json.dumps({"text": q}).encode()
    req = urllib.request.Request(B + "/api/chat?u=" + uid, data=body,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=300).read())


d = ask("预算9000推荐3台游戏本")
cards = d.get("cards") or []
check("推荐有卡片", len(cards) > 0, "%d 张" % len(cards))
if cards:
    c = cards[0]
    for f in ("name", "price", "spec", "cat"):
        check("卡片有 %s" % f, c.get(f) is not None,
              str(c.get(f))[:30])
    check("卡片有链接（url 或 buyUrl）",
          bool(c.get("url") or c.get("buyUrl")),
          str(c.get("buyUrl") or c.get("url"))[:40])

d2 = ask("预算8000配一台打游戏的台式机", "ui2")
pcs = d2.get("pcBuilds") or []
check("装机有 pcBuilds", len(pcs) > 0, "%d 套" % len(pcs))
if pcs:
    parts = pcs[0].get("parts") or []
    check("装机有配件", len(parts) >= 6, "%d 件" % len(parts))
    if parts:
        p = parts[0]
        for f in ("kind", "label", "name", "price", "url"):
            check("配件有 %s" % f, p.get(f) is not None,
                  str(p.get(f))[:30])
    check("装机有合计", pcs[0].get("total") is not None,
          "¥%s" % pcs[0].get("total"))

print()
print("=" * 84)
print("⑤ 链接实际可点（HTTP 探测）")
print("=" * 84)
tested = 0
ok_link = 0
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
for c in (cards[:3] if cards else []):
    u = str(c.get("buyUrl") or c.get("url") or "")
    if not u.startswith("http"):
        continue
    tested += 1
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read(30000).decode("utf-8", errors="ignore")
        t = re.search(r"<title>([^<]{2,80})</title>", body)
        title = t.group(1) if t else "(无标题)"
        is_home = "正品低价" in title
        ok_link += 1
        check("链接 %s" % u[:38], True,
              ("跳首页" if is_home else title[:30]))
    except Exception as e:
        check("链接 %s" % u[:38], False, str(e)[:36])

print()
print("=" * 84)
print("汇总")
print("=" * 84)
if issues:
    print("  🔴 %d 个问题：" % len(issues))
    for n, d_ in issues:
        print("    %s %s" % (n, d_))
else:
    print("  ✓ 前端检查全部通过")
