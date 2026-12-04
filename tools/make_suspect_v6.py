# -*- coding: utf-8 -*-
"""可疑项核对 v6：客观矛盾 + 值得关注的边界情况。

## 前几版的问题

v5 只剩 1 条 —— 因为客观矛盾真的没有了。
但用户可能还想看「值得留意」的，不只是「必定错误」的。

## 本版分两类

【A 类：客观矛盾】必须修
  ① 容量与价格硬矛盾
  ② 同型号同配置价差 1.5 倍以上
  ③ 名字容量 vs 字段容量不符
  ④ 价格异常（<20 或 >100000）

【B 类：值得留意】不一定错，但建议看一眼
  ⑤ 同容量档单价偏离中位 2.5 倍以上（极端离群）
  ⑥ 同品类价格极值（>8 倍 或 <1/10）
  ⑦ 停产老平台（X99/B75/Z370 等）

分开列出，A 类在前。
"""
import json
import re
import sys
from collections import defaultdict

sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
sys.stdout.reconfigure(encoding="utf-8")

import core

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}
CATCN = {"game": "游戏本", "thin": "轻薄本", "upgrade": "升级件",
         "desktop": "台式整机"}

OLD_PLATFORM = ("X99", "X79", "B75", "Z97", "Z87", "H81", "Z370", "B360",
                "H310", "Z270", "B250", "H110", "H170", "B150")

A, B = [], []

for k in KINDS:
    items = (d.get(k) or {}).get("items") or []

    bycap = defaultdict(list)
    for x in items:
        c, p = x.get("capGB"), x.get("price")
        if c and p:
            bycap[c].append(x)
    capmed = {}
    for c, xs in bycap.items():
        if len(xs) >= 3:
            u = sorted(x["price"] / x["capGB"] for x in xs)
            capmed[c] = u[len(u) // 2]

    ps = sorted(y["price"] for y in items if y.get("price"))
    kindmed = ps[len(ps) // 2] if len(ps) >= 6 else 0

    for x in items:
        p, c = x.get("price") or 0, x.get("capGB") or 0
        nm = str(x.get("name") or "")
        ra, rb = [], []

        # ④ 价格异常
        if p and (p < 20 or p > 100000):
            ra.append("价格 ¥%.0f 超出合理范围" % p)

        # ① 容量价格硬矛盾
        if c >= 2048 and 0 < p < 800:
            ra.append("%dG 卖 ¥%.0f（2TB 市价 ≥¥800）" % (c, p))
        elif c >= 4096 and 0 < p < 1600:
            ra.append("%dG 卖 ¥%.0f（4TB 市价 ≥¥1600）" % (c, p))
        elif c >= 1024 and 0 < p < 150:
            ra.append("%dG 卖 ¥%.0f，过低" % (c, p))

        # ③ 名字容量 vs 字段
        if k in ("ssd", "ram") and c:
            up = nm.upper()
            cs = set()
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*TB", up):
                cs.add(int(float(m.group(1)) * 1024))
            for m in re.finditer(r"(\d+)\s*GB", up):
                v = int(m.group(1))
                if 60 <= v <= 65536:
                    cs.add(v)
            if cs and c not in cs and not re.search(r"[×xX*]\s*\d", up):
                ra.append("名称写 %s，字段 %dG" % (sorted(cs), c))

        # ⑤ 单价极端离群
        if c and p and c in capmed and capmed[c] > 0:
            u, r = p / c, (p / c) / capmed[c]
            if r >= 2.5:
                rb.append("单价 ¥%.2f/GB，同容量中位 %.1f 倍" % (u, r))
            elif r <= 0.35:
                rb.append("单价 ¥%.2f/GB，同容量中位 %.0f%%" % (u, r * 100))

        # ⑥ 品类极值
        if kindmed and p:
            if p > kindmed * 8:
                rb.append("价格为品类中位 %.0f 倍" % (p / kindmed))
            elif p < kindmed / 10 and p > 0:
                rb.append("价格为品类中位 %.0f%%" % (p / kindmed * 100))

        # ⑦ 停产老平台
        if k == "motherboard" and any(w in nm.upper() for w in OLD_PLATFORM):
            rb.append("停产老平台，二手价参考意义有限")

        if ra:
            A.append((k, x, ra))
        elif rb:
            B.append((k, x, rb))

# 机型
offers = core.merged_offers()


def model_key(o):
    s = re.sub(r"[（(][^）)]*[）)]", "", str(o.get("name") or ""))
    s = re.sub(r"[/\d]+\s*[GT]/?", "", s)
    return re.sub(r"\s+", "", s)


groups = defaultdict(list)
for o in offers:
    if o.get("cat") == "upgrade":
        continue
    groups[(model_key(o), str(o.get("spec") or ""))].append(o)

for (mk, spec), xs in groups.items():
    prices = [x.get("price") or 0 for x in xs if x.get("price")]
    if len(xs) >= 2 and prices:
        lo, hi = min(prices), max(prices)
        if lo > 0 and hi / lo >= 1.5:
            for o in xs:
                A.append((o.get("cat"), {
                    "name": o.get("name"), "price": o.get("price") or 0,
                    "spec": spec, "url": o.get("url") or "",
                }, ["同型号同配置，价格 ¥%.0f~¥%.0f 差 %.1f 倍"
                    % (lo, hi, hi / lo)]))

for o in offers:
    p = o.get("price") or 0
    spec = str(o.get("spec") or "")
    rs = []
    if p and (p < 800 or p > 100000):
        rs.append("价格 ¥%.0f 异常" % p)
    mm = re.search(r"(\d+)\s*G\s*\+", spec)
    mem = int(mm.group(1)) if mm else 0
    if mem >= 32 and 0 < p < 2000:
        rs.append("%dG 内存却只卖 ¥%.0f" % (mem, p))
    if rs:
        A.append((o.get("cat"), {
            "name": o.get("name"), "price": p, "spec": spec,
            "url": o.get("url") or "",
        }, rs))

print("A 类（客观矛盾）%d 条，B 类（值得留意）%d 条" % (len(A), len(B)))

rows_data = []
idx = 0
for kind, x, rs in A:
    idx += 1
    cat = CN.get(kind) or CATCN.get(kind) or str(kind)
    rows_data.append({
        "sid": "#%03d" % idx, "cat": cat,
        "name": x.get("name") or "", "price": x.get("price") or 0,
        "cap": ("%dG" % x["capGB"]) if x.get("capGB")
               else str(x.get("spec") or "")[:44],
        "why": "【必看】" + "；".join(dict.fromkeys(rs)),
        "url": x.get("buyUrl") or x.get("url") or "",
        "cls": "hard",
    })
a_n = idx

for kind, x, rs in B:
    idx += 1
    cat = CN.get(kind) or CATCN.get(kind) or str(kind)
    rows_data.append({
        "sid": "#%03d" % idx, "cat": cat,
        "name": x.get("name") or "", "price": x.get("price") or 0,
        "cap": ("%dG" % x["capGB"]) if x.get("capGB")
               else str(x.get("spec") or "")[:44],
        "why": "；".join(dict.fromkeys(rs)),
        "url": x.get("buyUrl") or x.get("url") or "",
        "cls": "",
    })

rows = []
for r in rows_data:
    nm = r["name"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows.append(f'''<tr data-id="{r["sid"]}" class="{r["cls"]}">
  <td class="sid">{r["sid"]}</td>
  <td class="cat">{r["cat"]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{r["price"]:.0f}</td>
  <td class="cap">{r["cap"]}</td>
  <td class="why">{r["why"]}</td>
  <td><a href="{r["url"]}" target="_blank" rel="noopener">打开 ↗</a></td>
  <td><input type="text" class="inp f-name" placeholder="正确名称"></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-cap" placeholder="规格"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>可疑项核对 · {len(rows_data)} 条</title>
<style>
*{{box-sizing:border-box}}
body{{font:13.5px/1.6 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:18px;background:#f4f6f9;color:#1f2937}}
h1{{font-size:19px;margin:0 0 5px}}
.sub{{color:#64748b;font-size:12.5px;line-height:1.85;margin-bottom:12px}}
.sub b{{color:#dc2626}}
.bar{{position:sticky;top:0;z-index:20;background:#fff;padding:10px 14px;border-radius:9px;
     box-shadow:0 2px 12px rgba(0,0,0,.1);margin-bottom:12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
button{{font:13px inherit;padding:8px 16px;border:0;border-radius:6px;cursor:pointer;font-weight:600}}
#gen{{background:#2563eb;color:#fff}} #gen:hover{{background:#1d4ed8}}
#clr{{background:#e8eaed;color:#374151}}
#cnt{{color:#059669;font-weight:700}}
#saved{{color:#9ca3af;font-size:11px}}
table{{border-collapse:separate;border-spacing:0;width:100%;background:#fff;border-radius:9px;overflow:hidden;
      box-shadow:0 1px 4px rgba(0,0,0,.07)}}
th{{background:#eaeff6;text-align:left;padding:10px 7px;font-size:11px;font-weight:700;color:#3d4b60;
   border-bottom:2px solid #d6dde8;white-space:nowrap}}
td{{padding:7px;border-bottom:1px solid #f0f2f5;vertical-align:middle}}
tr:hover td{{background:#fafcff}}
tr.done td{{background:#f0fdf4}}
tr.hard td{{background:#fff7f7}}
tr.hard .why{{color:#b91c1c;font-weight:500}}
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11px;white-space:nowrap}}
.nm{{max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600;font-size:12.5px}}
.cap{{color:#64748b;font-size:11px;white-space:nowrap;max-width:120px;overflow:hidden;text-overflow:ellipsis}}
.why{{color:#b45309;font-size:11px;max-width:225px;line-height:1.45}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12px}}
a:hover{{text-decoration:underline}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-name{{min-width:116px}}
.f-price{{min-width:60px;text-align:right}}
.f-cap{{min-width:78px}}
.f-note{{min-width:90px;color:#475569}}
#out{{width:100%;height:150px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>可疑项核对</h1>
<div class="sub">
配件 379 + 机型 208，共 <b>{len(rows_data)}</b> 条需要看：<br>
<span style="background:#fff7f7;padding:2px 8px;border-radius:4px;color:#b91c1c;font-weight:600">红底 {a_n} 条 = 客观矛盾，建议必看</span>
<span style="margin-left:10px">其余 {len(rows_data) - a_n} 条 = 值得留意（可能正常，如旗舰型号）</span><br>
四列可填，留空保持原样。每次输入自动保存。
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0 条</span>
  <span id="saved"></span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>名称（当前）</th><th>现价</th><th>规格</th>
  <th>为什么可疑</th><th>链接</th><th>正确名称</th><th>实价</th><th>规格</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'suspect_v6';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');
function rowData(tr) {{
  const o = {{}};
  const n = tr.querySelector('.f-name'), p = tr.querySelector('.f-price');
  const c = tr.querySelector('.f-cap'), m = tr.querySelector('.f-note');
  if (n && n.value.trim()) o.n = n.value.trim();
  if (p && p.value.trim()) o.p = p.value.trim();
  if (c && c.value.trim()) o.c = c.value.trim();
  if (m && m.value.trim()) o.m = m.value.trim();
  return Object.keys(o).length ? o : null;
}}
let t = null;
function save() {{
  const data = {{}}; let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = rowData(tr);
    if (o) {{ data[tr.dataset.id] = o; n++; tr.classList.add('done'); }}
    else tr.classList.remove('done');
  }});
  try {{ localStorage.setItem(KEY, JSON.stringify(data)); }} catch(e) {{}}
  cntEl.textContent = '已填 ' + n + ' 条';
  savedEl.textContent = '✓ 已保存'; savedEl.style.color = '#059669';
  clearTimeout(t); t = setTimeout(() => savedEl.style.color = '#9ca3af', 1500);
}}
function restore() {{
  let data = null;
  try {{ data = JSON.parse(localStorage.getItem(KEY) || 'null'); }} catch(e) {{}}
  if (!data) return;
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = data[tr.dataset.id]; if (!o) return;
    if (o.n) tr.querySelector('.f-name').value = o.n;
    if (o.p) tr.querySelector('.f-price').value = o.p;
    if (o.c) tr.querySelector('.f-cap').value = o.c;
    if (o.m) tr.querySelector('.f-note').value = o.m;
    tr.classList.add('done'); n++;
  }});
  if (n) {{ cntEl.textContent = '已填 ' + n + ' 条'; savedEl.textContent = '✓ 已恢复'; }}
}}
document.querySelectorAll('.inp').forEach(el => {{
  ['input','change','blur','keyup'].forEach(ev => el.addEventListener(ev, save));
  el.addEventListener('paste', () => setTimeout(save, 40));
}});
document.getElementById('gen').onclick = () => {{
  const lines = [];
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = rowData(tr); if (!o) return;
    const parts = [tr.dataset.id];
    if (o.n) parts.push('名称=' + o.n);
    if (o.p) parts.push('价=' + o.p);
    if (o.c) parts.push('规格=' + o.c);
    if (o.m) parts.push('备注=' + o.m);
    lines.push(parts.join(' | '));
  }});
  if (!lines.length) {{ alert('还没填'); return; }}
  out.style.display = 'block'; out.value = lines.join('\\n');
  out.select(); try {{ document.execCommand('copy'); }} catch(e) {{}}
  alert('已复制 ' + lines.length + ' 条');
}};
document.getElementById('clr').onclick = () => {{
  if (!confirm('清空？')) return;
  document.querySelectorAll('.inp').forEach(el => el.value = '');
  try {{ localStorage.removeItem(KEY); }} catch(e) {{}}
  out.style.display = 'none'; out.value = ''; save();
}};
restore();
window.addEventListener('beforeunload', save);
</script>
</body></html>'''

open(r"E:\电脑涨价分析\docs\可疑项核对.html", "w",
     encoding="utf-8", newline="\n").write(html)
print()
print("已生成：docs/可疑项核对.html")
print()
for r in rows_data:
    flag = "🔴" if r["cls"] == "hard" else "  "
    print("  %s %s [%-5s] %-30s ¥%-8.0f %s"
          % (flag, r["sid"], r["cat"], r["name"][:28], r["price"], r["cap"][:12]))
    print("        %s" % r["why"][:86])
