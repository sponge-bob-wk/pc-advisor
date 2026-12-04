# -*- coding: utf-8 -*-
"""列出所有缺链接的配件，生成可填写的核对表。

用户说：「我注意到一些还是没链接，列举出来我去查」

## 分类

A. 完全没链接（buyUrl 为空 或 指向 ZOL）
B. 有京东链接但失效（buyUrlDead 标记）
C. 有链接但是多型号汇总页（价格对不上）
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

A, B, C = [], [], []

for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        bu = str(x.get("buyUrl") or "")
        kind = str(x.get("buyUrlKind") or "")
        dead = x.get("buyUrlDead")

        if not bu or kind == "zol" or "zol.com.cn" in bu:
            A.append((k, x))
        elif dead:
            B.append((k, x))
        # C 类由 jdTitle 判断，这里先不做（需重新抓取）

print("=" * 84)
print("缺链接统计")
print("=" * 84)
print("  A 类：完全没京东/淘宝链接  %d 条" % len(A))
print("  B 类：京东链接已失效      %d 条" % len(B))
print()

print("=" * 84)
print("A 类明细（按品类）")
print("=" * 84)
from collections import defaultdict
bykind = defaultdict(list)
for k, x in A:
    bykind[k].append(x)

for k in KINDS:
    if not bykind[k]:
        continue
    print("\n【%s】%d 条" % (CN[k], len(bykind[k])))
    for x in bykind[k]:
        p = x.get("price") or 0
        c = x.get("capGB")
        print("  ¥%-8.0f %-38s %s"
              % (p, (x.get("name") or "")[:36],
                 ("%dG" % c) if c else ""))
        print("       ZOL: %s" % (x.get("url") or "")[:72])

# 生成可填写表格
rows = []
idx = 0
for k, x in A:
    idx += 1
    sid = "N%02d" % idx
    nm = (x.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    p = x.get("price") or 0
    c = x.get("capGB")
    zol = x.get("url") or ""
    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{CN[k]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{p:.0f}</td>
  <td class="cap">{("%dG" % c) if c else "—"}</td>
  <td><a href="{zol}" target="_blank" rel="noopener" class="zl">ZOL↗</a></td>
  <td><input type="text" class="inp f-url" placeholder="粘贴京东/淘宝商品链接"></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>缺链接配件 · {len(A)} 条</title>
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
td{{padding:8px 7px;border-bottom:1px solid #f0f2f5;vertical-align:middle}}
tr:hover td{{background:#fafcff}}
tr.done td{{background:#f0fdf4}}
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11px;white-space:nowrap}}
.nm{{max-width:215px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}}
.cap{{color:#64748b;font-size:11px;white-space:nowrap}}
.lk a{{display:inline-block;padding:3px 9px;border-radius:4px;text-decoration:none;font-size:11px;font-weight:600}}
.lk .zl{{background:#e8f0fe;color:#1a56db}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12px}}
a:hover{{text-decoration:underline}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-url{{min-width:200px;color:#475569;font-size:11.5px}}
.f-price{{min-width:66px;text-align:right}}
.f-note{{min-width:95px;color:#475569}}
#out{{width:100%;height:150px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>缺链接配件</h1>
<div class="sub">
共 <b>{len(A)}</b> 条没有京东/淘宝链接（只有 ZOL 参数页）。<br>
点 <span style="background:#e8f0fe;color:#1a56db;padding:1px 6px;border-radius:3px;font-size:11px;font-weight:600">ZOL↗</span> 看参数确认型号，然后：
<b>把京东/淘宝商品链接粘到「链接」列</b>（有实价也填上）。<br>
找不到链接的就填「买不到」或「停产」。每次输入自动保存。
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0</span>
  <span id="saved"></span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>名称</th><th>现价</th><th>容量</th><th>ZOL</th>
  <th>京东/淘宝链接</th><th>实价</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'nolink_v1';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');
function rowData(tr) {{
  const o = {{}};
  const u = tr.querySelector('.f-url'), p = tr.querySelector('.f-price'), m = tr.querySelector('.f-note');
  if (u && u.value.trim()) o.u = u.value.trim();
  if (p && p.value.trim()) o.p = p.value.trim();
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
  cntEl.textContent = '已填 ' + n;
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
    if (o.u) tr.querySelector('.f-url').value = o.u;
    if (o.p) tr.querySelector('.f-price').value = o.p;
    if (o.m) tr.querySelector('.f-note').value = o.m;
    tr.classList.add('done'); n++;
  }});
  if (n) {{ cntEl.textContent = '已填 ' + n; savedEl.textContent = '✓ 已恢复'; }}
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
    if (o.u) parts.push('链接=' + o.u);
    if (o.p) parts.push('价=' + o.p);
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

open(r"E:\电脑涨价分析\docs\缺链接配件.html", "w",
     encoding="utf-8", newline="\n").write(html)
print()
print("已生成：docs/缺链接配件.html（%d 条）" % len(A))
