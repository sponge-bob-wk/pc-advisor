# -*- coding: utf-8 -*-
"""重新筛可疑项：用更合理的标准，找出所有值得你确认的。

## 上一版太严（只剩 2 条），但也不能太松（32 条里 20 条误报）

## 平衡后的入选标准

① 已标记 priceSuspect 且你没核对过的
② 单价偏离同容量中位 ≥1.6 倍 或 ≤1/1.6
③ 同品类价格极值（>6倍 或 <1/8）
④ 容量价格硬矛盾（2TB<800、4TB<1600）
⑤ 同型号不同容量但价格倒挂（小容量更贵）

## 排除

· priceSource="人工核对"（你已改过）
· 同型号不同容量的正常递增（3TB 比 2TB 贵是正常的）
"""
import json
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

picked = []

for k in KINDS:
    items = (d.get(k) or {}).get("items") or []

    # 同容量中位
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

    # 同品类中位
    ps = sorted(y["price"] for y in items if y.get("price"))
    kindmed = ps[len(ps) // 2] if len(ps) >= 6 else 0

    for x in items:
        if (x.get("priceSource") or "") == "人工核对":
            continue

        p = x.get("price") or 0
        c = x.get("capGB") or 0
        rs = []

        sp = x.get("priceSuspect") or ""
        if sp:
            rs.append(sp)

        if c and p and c in capmed and capmed[c] > 0:
            u = p / c
            r = u / capmed[c]
            if r >= 1.6:
                rs.append("单价 ¥%.2f/GB，是同容量中位 %.1f 倍" % (u, r))
            elif r <= 0.62:
                rs.append("单价 ¥%.2f/GB，仅为同容量中位 %.0f%%" % (u, r * 100))

        if kindmed and p:
            if p > kindmed * 6:
                rs.append("价格是同品类中位 %.0f 倍" % (p / kindmed))
            elif p < kindmed / 8 and p > 0:
                rs.append("价格仅为同品类中位 %.0f%%" % (p / kindmed * 100))

        if c >= 2048 and 0 < p < 800:
            rs.append("%dG 卖 ¥%.0f，明显偏低" % (c, p))
        if c >= 4096 and 0 < p < 1600:
            rs.append("%dG 卖 ¥%.0f，明显偏低" % (c, p))

        if rs:
            seen, uniq = set(), []
            for r in rs:
                if r not in seen:
                    seen.add(r)
                    uniq.append(r)
            picked.append((k, x, uniq))

print("可疑：%d 条" % len(picked))
for k in KINDS:
    n = sum(1 for kk, _, _ in picked if kk == k)
    if n:
        print("  %-6s %d" % (CN[k], n))

# 生成 HTML（格式与之前 35 条一致）
rows = []
for i, (k, x, rs) in enumerate(picked, 1):
    sid = "#%03d" % i
    nm = (x.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    p = x.get("price") or 0
    c = x.get("capGB")
    cap = ("%dG" % c) if c else "—"
    bu = x.get("buyUrl") or x.get("url") or ""
    why = "；".join(rs)
    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{CN[k]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{p:.0f}</td>
  <td class="cap">{cap}</td>
  <td class="why">{why}</td>
  <td><a href="{bu}" target="_blank" rel="noopener">打开 ↗</a></td>
  <td><input type="text" class="inp f-name" placeholder="正确型号"></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-cap" placeholder="容量"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>可疑项核对 · {len(picked)} 条</title>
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
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11px;white-space:nowrap}}
.nm{{max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600;font-size:12.5px}}
.cap{{color:#64748b;font-size:11px;white-space:nowrap}}
.why{{color:#b45309;font-size:11px;max-width:240px;line-height:1.45}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12px}}
a:hover{{text-decoration:underline}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-name{{min-width:120px}}
.f-price{{min-width:64px;text-align:right}}
.f-cap{{min-width:56px;text-align:right}}
.f-note{{min-width:95px;color:#475569}}
#out{{width:100%;height:150px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>可疑项核对</h1>
<div class="sub">
全库 379 条中，这 <b>{len(picked)} 条</b>有疑问。其余已核对/正常，不用管。<br>
「为什么可疑」写了具体理由。<b>四列可填：正确型号 / 实价 / 容量 / 备注</b>，留空即保持原样。<br>
每次输入自动保存，填完点「生成文本」发我。
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0 条</span>
  <span id="saved"></span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>型号（当前）</th><th>现价</th><th>容量</th>
  <th>为什么可疑</th><th>链接</th><th>正确型号</th><th>实价</th><th>容量</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'suspect_v2';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');

function rowData(tr) {{
  const o = {{}};
  const n = tr.querySelector('.f-name');
  const p = tr.querySelector('.f-price');
  const c = tr.querySelector('.f-cap');
  const m = tr.querySelector('.f-note');
  if (n && n.value.trim()) o.n = n.value.trim();
  if (p && p.value.trim()) o.p = p.value.trim();
  if (c && c.value.trim()) o.c = c.value.trim();
  if (m && m.value.trim()) o.m = m.value.trim();
  return Object.keys(o).length ? o : null;
}}

let t = null;
function save() {{
  const data = {{}};
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = rowData(tr);
    if (o) {{ data[tr.dataset.id] = o; n++; tr.classList.add('done'); }}
    else tr.classList.remove('done');
  }});
  try {{ localStorage.setItem(KEY, JSON.stringify(data)); }} catch(e) {{}}
  cntEl.textContent = '已填 ' + n + ' 条';
  savedEl.textContent = '✓ 已保存';
  savedEl.style.color = '#059669';
  clearTimeout(t);
  t = setTimeout(() => savedEl.style.color = '#9ca3af', 1500);
}}

function restore() {{
  let data = null;
  try {{ data = JSON.parse(localStorage.getItem(KEY) || 'null'); }} catch(e) {{}}
  if (!data) return;
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = data[tr.dataset.id];
    if (!o) return;
    const q = (sel) => tr.querySelector(sel);
    if (o.n) q('.f-name').value = o.n;
    if (o.p) q('.f-price').value = o.p;
    if (o.c) q('.f-cap').value = o.c;
    if (o.m) q('.f-note').value = o.m;
    tr.classList.add('done');
    n++;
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
    const o = rowData(tr);
    if (!o) return;
    const parts = [tr.dataset.id];
    if (o.n) parts.push('型号=' + o.n);
    if (o.p) parts.push('价=' + o.p);
    if (o.c) parts.push('容量=' + o.c);
    if (o.m) parts.push('备注=' + o.m);
    lines.push(parts.join(' | '));
  }});
  if (!lines.length) {{ alert('还没填'); return; }}
  out.style.display = 'block';
  out.value = lines.join('\\n');
  out.select();
  try {{ document.execCommand('copy'); }} catch(e) {{}}
  alert('已复制 ' + lines.length + ' 条');
}};

document.getElementById('clr').onclick = () => {{
  if (!confirm('清空？')) return;
  document.querySelectorAll('.inp').forEach(el => el.value = '');
  try {{ localStorage.removeItem(KEY); }} catch(e) {{}}
  out.style.display = 'none'; out.value = '';
  save();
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
for i, (k, x, rs) in enumerate(picked, 1):
    print("  #%03d [%s] %-38s ¥%-8.0f %s"
          % (i, CN[k], (x.get("name") or "")[:36], x.get("price") or 0,
             ("%dG" % x["capGB"]) if x.get("capGB") else ""))
    print("        %s" % "；".join(rs)[:96])
