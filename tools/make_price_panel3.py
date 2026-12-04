# -*- coding: utf-8 -*-
"""生成新面板 v3：支持文字输入 + 备注 + 可靠自动保存。

## 用户要求

「不用了，目前这个不动，生成一个新的，顺序一样，
  我会去复制粘贴到新表格，表格内我还会写文字的」

## 与 v2 的区别

  · 价格框改成 text（可填「散片929/盒装1688」或任意文字）
  · 新增「备注」输入框（可写型号错、买不到、停产等）
  · 保存事件加全：input / paste / change / blur / keyup
  · 独立的 localStorage 键（不碰旧面板）
  · 独立文件名（不覆盖旧文件）

## 顺序

和之前完全一致：#001 ~ #035，按 显卡→CPU→内存→固态→电源→主板→机箱→散热
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
OUT = r"E:\电脑涨价分析\docs\价格核对表_新.html"

d = json.load(io.open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

items = []
for k in KINDS:
    for x in (d.get(k) or {}).get("items") or []:
        if (x.get("priceSource") or "") == "估算" or x.get("priceSuspect"):
            items.append((k, x))

rows = []
for i, (k, x) in enumerate(items, 1):
    sid = "#%03d" % i
    nm = (x.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    cur = x.get("price") or 0
    src = x.get("priceSource") or "-"
    raw = x.get("priceRaw") or x.get("priceOld") or "-"
    bu = x.get("buyUrl") or x.get("url") or ""
    note = (x.get("priceSuspect") or "").replace("&", "&amp;").replace('"', "&quot;")
    cls = "est" if src == "估算" else "sus"

    if k == "cpu":
        inp = ('<td class="dual">'
               '<input type="text" class="inp inp-s" data-t="散片" placeholder="散片">'
               '<input type="text" class="inp inp-b" data-t="盒装" placeholder="盒装">'
               '</td>')
    else:
        inp = '<td><input type="text" class="inp" placeholder="填价格/文字"></td>'

    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{CN[k]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{cur:.0f}</td>
  <td><span class="tag {cls}">{src}</span></td>
  <td class="num raw">{raw}</td>
  <td><a href="{bu}" target="_blank" rel="noopener">打开 ↗</a></td>
  {inp}
  <td><input type="text" class="memo" placeholder="备注（型号错/买不到/停产…）" value="{note}"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>价格核对表 · {len(items)} 条</title>
<style>
*{{box-sizing:border-box}}
body{{font:14px/1.6 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:18px;background:#f4f6f9;color:#1f2937}}
h1{{font-size:19px;margin:0 0 3px}}
.sub{{color:#6b7280;font-size:13px;margin-bottom:12px;line-height:1.7}}
.bar{{position:sticky;top:0;z-index:20;background:#fff;padding:10px 14px;border-radius:9px;
     box-shadow:0 2px 10px rgba(0,0,0,.09);margin-bottom:12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
button{{font:13px inherit;padding:8px 16px;border:0;border-radius:6px;cursor:pointer;font-weight:600}}
#gen{{background:#2563eb;color:#fff}} #gen:hover{{background:#1d4ed8}}
#clr{{background:#e8eaed;color:#374151}}
#cnt{{color:#059669;font-weight:700}}
#saved{{color:#9ca3af;font-size:11.5px}}
table{{border-collapse:separate;border-spacing:0;width:100%;background:#fff;border-radius:9px;overflow:hidden;
      box-shadow:0 1px 4px rgba(0,0,0,.07)}}
th{{background:#eaeff6;text-align:left;padding:10px 8px;font-size:11.5px;font-weight:700;color:#3d4b60;
   border-bottom:2px solid #d6dde8;white-space:nowrap}}
td{{padding:7px 8px;border-bottom:1px solid #f0f2f5;vertical-align:middle}}
tr:hover td{{background:#fafcff}}
tr.done td{{background:#f2fdf5}}
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12.5px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11.5px;white-space:nowrap}}
.nm{{max-width:250px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-size:13px}}
.raw{{color:#a0aab5}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12.5px}}
a:hover{{text-decoration:underline}}
.inp,.memo{{padding:6px 8px;border:1px solid #cfd6e0;border-radius:5px;font:13px inherit;width:100%}}
.inp:focus,.memo:focus{{outline:2px solid #93c5fd;border-color:#3b82f6}}
.inp{{text-align:right;min-width:80px}}
.memo{{color:#4b5563;min-width:150px}}
.dual{{white-space:nowrap}}
.inp-s{{width:82px;border-color:#f5c451;background:#fffdf3;text-align:right}}
.inp-s::placeholder{{color:#b8860b;text-align:center}}
.inp-b{{width:82px;border-color:#6ee7b7;background:#f2fef9;text-align:right;margin-left:5px}}
.inp-b::placeholder{{color:#0f9d68;text-align:center}}
.tag{{display:inline-block;padding:1px 6px;border-radius:3px;font-size:10.5px;font-weight:600}}
.tag.est{{background:#fef3c7;color:#92400e}}
.tag.sus{{background:#fee2e2;color:#991b1b}}
#out{{width:100%;height:150px;margin-top:12px;padding:11px;border:1px solid #cfd6e0;border-radius:7px;
     font:12.5px/1.6 ui-monospace,Consolas,monospace;display:none;background:#fbfbfc}}
</style></head><body>

<h1>价格核对表</h1>
<div class="sub">
共 <b>{len(items)}</b> 条。价格框可填数字也可填文字（如「散片929/盒装1688」「停产」「买不到」）。<br>
<b>CPU 两个框</b>：<span style="background:#fffdf3;border:1px solid #f5c451;padding:0 5px;border-radius:3px">散片</span>
<span style="background:#f2fef9;border:1px solid #6ee7b7;padding:0 5px;border-radius:3px">盒装</span>，填知道的即可。<br>
「备注」可写任何内容 —— 型号不对、价格离谱、已停产都行。<br>
<b>每次输入自动保存</b>，随时关掉都不丢。
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空全部</button>
  <span id="cnt">已填 0 / {len(items)}</span>
  <span id="saved"></span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>型号</th><th>当前标价</th><th>来源</th>
  <th>原始参考</th><th>链接</th><th>实际价格</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示，已自动复制"></textarea>

<script>
const KEY = 'price_check_v3';
const out = document.getElementById('out');
const cnt = document.getElementById('cnt');
const savedEl = document.getElementById('saved');

/* ---- 收集一行数据 ---- */
function rowData(tr) {{
  const ins = [...tr.querySelectorAll('.inp')];
  const memo = tr.querySelector('.memo');
  const o = {{}};
  if (ins.length === 1) {{
    const v = ins[0].value.trim();
    if (v) o.p = v;
  }} else {{
    const s = ins.find(i => i.dataset.t === '散片');
    const b = ins.find(i => i.dataset.t === '盒装');
    const sv = s ? s.value.trim() : '';
    const bv = b ? b.value.trim() : '';
    if (sv) o.s = sv;
    if (bv) o.b = bv;
  }}
  const mv = memo ? memo.value.trim() : '';
  if (mv) o.m = mv;
  return (o.p || o.s || o.b || o.m) ? o : null;
}}

/* ---- 保存 ---- */
let saveTimer = null;
function save() {{
  const data = {{}};
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = rowData(tr);
    if (o) data[tr.dataset.id] = o;
  }});
  try {{ localStorage.setItem(KEY, JSON.stringify(data)); }} catch(e) {{}}
  const now = new Date().toLocaleTimeString('zh-CN', {{hour12:false}});
  savedEl.textContent = '✓ 已保存 ' + now;
  savedEl.style.color = '#059669';
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {{ savedEl.style.color = '#9ca3af'; }}, 2000);
}}

/* ---- 恢复 ---- */
function restore() {{
  let data = null;
  try {{ data = JSON.parse(localStorage.getItem(KEY) || 'null'); }} catch(e) {{}}
  if (!data) return 0;
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = data[tr.dataset.id];
    if (!o) return;
    const ins = [...tr.querySelectorAll('.inp')];
    const memo = tr.querySelector('.memo');
    if (ins.length === 1) {{
      if (o.p) {{ ins[0].value = o.p; n++; }}
    }} else {{
      const s = ins.find(i => i.dataset.t === '散片');
      const b = ins.find(i => i.dataset.t === '盒装');
      if (s && o.s) {{ s.value = o.s; n++; }}
      if (b && o.b) {{ b.value = o.b; n++; }}
    }}
    if (memo && o.m) {{ memo.value = o.m; n++; }}
  }});
  if (n) savedEl.textContent = '✓ 已恢复 ' + n + ' 项上次填写';
  return n;
}}

/* ---- 刷新计数 ---- */
function refresh() {{
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    if (rowData(tr)) {{ n++; tr.classList.add('done'); }}
    else {{ tr.classList.remove('done'); }}
  }});
  cnt.textContent = '已填 ' + n + ' / {len(items)}';
}}

/* ---- 事件绑定：input / paste / change / blur / keyup 全覆盖 ---- */
document.querySelectorAll('.inp, .memo').forEach(el => {{
  ['input','change','blur','keyup'].forEach(ev =>
    el.addEventListener(ev, () => {{ refresh(); save(); }}));
  el.addEventListener('paste', () => setTimeout(() => {{ refresh(); save(); }}, 30));
}});

/* ---- 生成文本 ---- */
document.getElementById('gen').onclick = () => {{
  const lines = [];
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const sid = tr.dataset.id;
    const o = rowData(tr);
    if (!o) return;
    let seg = sid + '=';
    const parts = [];
    if (o.p) parts.push(o.p);
    if (o.s) parts.push('散片' + o.s);
    if (o.b) parts.push('盒装' + o.b);
    seg += parts.join('/');
    if (o.m) seg += '  [备注] ' + o.m;
    lines.push(seg);
  }});
  if (!lines.length) {{ alert('还没填任何内容'); return; }}
  out.style.display = 'block';
  out.value = lines.join('\\n');
  out.select();
  try {{ document.execCommand('copy'); }} catch(e) {{}}
  alert('已复制 ' + lines.length + ' 条到剪贴板，Ctrl+V 粘贴给助手');
}};

/* ---- 清空 ---- */
document.getElementById('clr').onclick = () => {{
  if (!confirm('确定清空所有已填内容和备注？（不可恢复）')) return;
  document.querySelectorAll('.inp, .memo').forEach(el => el.value = '');
  try {{ localStorage.removeItem(KEY); }} catch(e) {{}}
  out.style.display = 'none'; out.value = '';
  refresh();
  savedEl.textContent = '已清空';
}};

restore();
refresh();
window.addEventListener('beforeunload', save);
</script>
</body></html>'''

io.open(OUT, "w", encoding="utf-8", newline="\n").write(html)
print("已生成：%s" % OUT)
print("共 %d 条（CPU 双框 %d 条）"
      % (len(items), sum(1 for k, _ in items if k == "cpu")))
print("独立 localStorage 键：price_check_v3（不影响旧面板）")
