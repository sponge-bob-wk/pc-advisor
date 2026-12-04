# -*- coding: utf-8 -*-
"""列出缺链接的机型（不含升级件/台式方案，那些本来就不需要链接）。"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

offers = core.merged_offers()
CATCN = {"gaming": "游戏本", "thin": "轻薄本", "desktop": "台式整机",
         "upgrade": "升级件"}

# 只保留真的需要商品链接的（笔记本）
todo = [o for o in offers
        if not o.get("url") and o.get("cat") in ("gaming", "thin")]

print("需要补链接的机型：%d 台" % len(todo))
print()

rows = []
for i, o in enumerate(todo, 1):
    sid = "K%02d" % i
    nm = (o.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    sp = str(o.get("spec") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{CATCN.get(o.get("cat"), "")}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{o.get("price") or 0:.0f}</td>
  <td class="spec" title="{sp}">{sp}</td>
  <td class="chip">{o.get("chip") or "—"}</td>
  <td><input type="text" class="inp f-url" placeholder="粘贴京东商品链接"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>缺链接机型 · {len(todo)} 台</title>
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
.spec{{color:#64748b;font-size:11px;max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.chip{{color:#7b8794;font-size:11px;white-space:nowrap;max-width:90px;overflow:hidden;text-overflow:ellipsis}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-url{{min-width:220px;color:#475569;font-size:11.5px}}
.f-note{{min-width:100px;color:#475569}}
#out{{width:100%;height:140px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>缺链接机型</h1>
<div class="sub">
这 <b>{len(todo)}</b> 台笔记本没有京东商品链接（其余 181 台有）。<br>
<b>把京东商品链接粘到「链接」列</b>就行。找不到的就填「停产」「买不到」或「不确定」。<br>
每次输入自动保存，填完点「生成文本」发我。
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0</span>
  <span id="saved"></span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>名称</th><th>价格</th><th>规格</th><th>芯片</th>
  <th>京东商品链接</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'nolink_laptop_v1';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');
function rowData(tr) {{
  const o = {{}};
  const u = tr.querySelector('.f-url'), m = tr.querySelector('.f-note');
  if (u && u.value.trim()) o.u = u.value.trim();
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

open(r"E:\电脑涨价分析\docs\缺链接机型.html", "w",
     encoding="utf-8", newline="\n").write(html)
print("已生成：docs/缺链接机型.html")
print()
for i, o in enumerate(todo, 1):
    print("  K%02d [%-4s] %-36s ¥%-8s %s"
          % (i, CATCN.get(o.get("cat"), ""), str(o.get("name"))[:34],
             o.get("price"), str(o.get("chip") or "")[:18]))
