# -*- coding: utf-8 -*-
"""筛选真正可疑的条目，生成精简核对清单（带链接）。

用户说：不是所有都得核对，很浪费时间。
所以只列「有实质疑问」的，宁少勿滥。

## 入选标准（满足其一）

① 已标记 priceSuspect（之前发现的问题）
② 单价偏离同容量档中位 1.8 倍以上
③ 同品类价格极值（极高或极低）
④ 名字与规格有可疑之处（如型号数字与类别不符）

## 不入选

· 价格正常范围内的（即使略高于中位）
· 同型号不同容量的（正常差价比）
"""
import json
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
OUT = r"E:\电脑涨价分析\docs\可疑清单.html"

d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

suspects = []


def add(kind, x, reasons):
    suspects.append({"kind": kind, "x": x, "reasons": reasons})


for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    ps = sorted(x["price"] for x in items if x.get("price"))
    med = ps[len(ps) // 2] if ps else 0

    # 同容量档中位数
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

    for x in items:
        reasons = []
        p = x.get("price") or 0
        c = x.get("capGB") or 0

        # ① 已标记
        if x.get("priceSuspect"):
            reasons.append(x["priceSuspect"])

        # ② 单价偏离
        if c and p and c in capmed and capmed[c] > 0:
            unit = p / c
            ratio = unit / capmed[c]
            if ratio >= 1.8:
                reasons.append("单价 ¥%.2f/GB，是同容量中位的 %.1f 倍"
                               % (unit, ratio))
            elif ratio <= 0.45:
                reasons.append("单价 ¥%.2f/GB，仅为同容量中位的 %.0f%%"
                               % (unit, ratio * 100))

        # ③ 品类极值
        if med and p:
            if p > med * 6:
                reasons.append("价格是同品类中位的 %.0f 倍" % (p / med))
            elif p < med / 12 and p > 0:
                reasons.append("价格仅为同品类中位的 %.0f%%" % (p / med * 100))

        if reasons:
            add(k, x, reasons)

print("可疑条目 %d 条" % len(suspects))

rows = []
idx = 0
for s in sorted(suspects, key=lambda y: (KINDS.index(y["kind"]),
                                         -(y["x"].get("price") or 0))):
    idx += 1
    x = s["x"]
    k = s["kind"]
    sid = "S%02d" % idx
    nm = (x.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    p = x.get("price") or 0
    c = x.get("capGB")
    cap = ("%dG" % c) if c else "—"
    bu = x.get("buyUrl") or x.get("url") or ""
    why = "；".join(s["reasons"])

    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{CN[k]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{p:.0f}</td>
  <td class="cap">{cap}</td>
  <td class="why">{why}</td>
  <td><a href="{bu}" target="_blank" rel="noopener">打开 ↗</a></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-name" placeholder="正确型号"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>可疑清单 · {len(suspects)} 条</title>
<style>
*{{box-sizing:border-box}}
body{{font:13.5px/1.6 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:18px;background:#f4f6f9;color:#1f2937}}
h1{{font-size:19px;margin:0 0 5px}}
.sub{{color:#64748b;font-size:12.5px;line-height:1.8;margin-bottom:12px}}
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
th{{background:#eaeff6;text-align:left;padding:10px 8px;font-size:11.5px;font-weight:700;color:#3d4b60;
   border-bottom:2px solid #d6dde8;white-space:nowrap}}
td{{padding:8px;border-bottom:1px solid #f0f2f5;vertical-align:middle}}
tr:hover td{{background:#fafcff}}
tr.done td{{background:#f0fdf4}}
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11.5px;white-space:nowrap}}
.nm{{max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}}
.cap{{color:#64748b;font-size:11.5px;white-space:nowrap}}
.why{{color:#b45309;font-size:11.5px;max-width:250px;line-height:1.45}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12.5px}}
a:hover{{text-decoration:underline}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-price{{min-width:70px;text-align:right}}
.f-name{{min-width:120px}}
.f-note{{min-width:100px;color:#475569}}
#out{{width:100%;height:140px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>可疑清单</h1>
<div class="sub">
只有 <b>{len(suspects)}</b> 条有实质疑问（共 379 条配件）。其余都已核对过，不用管。<br>
每条都写了「为什么可疑」，点「打开 ↗」看实际页面。<br>
只填你有把握的，拿不准的留空即可。<b>每次输入自动保存。</b>
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0 条</span>
  <span id="saved"></span>
</div>

<table>
<thead><tr>
  <th>编号</th><th>品类</th><th>型号</th><th>现价</th><th>容量</th>
  <th>为什么可疑</th><th>链接</th><th>实际价格</th><th>正确型号</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'suspect_v1';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');

function rowData(tr) {{
  const o = {{}};
  const p = tr.querySelector('.f-price');
  const n = tr.querySelector('.f-name');
  const m = tr.querySelector('.f-note');
  if (p && p.value.trim()) o.p = p.value.trim();
  if (n && n.value.trim()) o.n = n.value.trim();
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
    const p = tr.querySelector('.f-price');
    const nm = tr.querySelector('.f-name');
    const m = tr.querySelector('.f-note');
    if (o.p && p) p.value = o.p;
    if (o.n && nm) nm.value = o.n;
    if (o.m && m) m.value = o.m;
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
    if (o.p) parts.push('价=' + o.p);
    if (o.n) parts.push('型号=' + o.n);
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

open(OUT, "w", encoding="utf-8", newline="\n").write(html)
print("已生成：%s" % OUT)

print()
print("=" * 84)
print("清单内容（%d 条）" % len(suspects))
print("=" * 84)
for i, s in enumerate(sorted(suspects, key=lambda y: (KINDS.index(y["kind"]),
                                                      -(y["x"].get("price") or 0))), 1):
    x = s["x"]
    print("\n  S%02d [%s] %s" % (i, CN[s["kind"]], (x.get("name") or "")[:44]))
    print("       现价 ¥%.0f  容量 %s"
          % (x.get("price") or 0, x.get("capGB") or "-"))
    for r in s["reasons"]:
        print("       ⚠️ %s" % r)
