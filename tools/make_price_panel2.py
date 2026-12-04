# -*- coding: utf-8 -*-
"""价格录入面板 v2：CPU 双框（散片/盒装），其他单框。

## 用户要求

「目前填写了7个，我有备注，加一个快速选择散片还是盒装，
  最好是有俩格子，散片一个，盒装一个，我可以快速选择填对应价格」

## 设计

  · CPU 行 → 两个输入框：散片 | 盒装
  · 其他品类 → 单输入框（实价）
  · 序号与上次一致（#001~#035），你已填的 7 条不会错位
  · 生成文本格式：
        #004=1859                单框（其他品类）
        #020=散片599/盒装720     双框（CPU）
    只填一边就只输出那一边。

## 为什么 CPU 要分两种

    散片 = 只有芯片，无包装无原装散热器，店保
    盒装 = 完整包装 + 原装散热器 + 官方三年保
同型号差 10-20%，报价必须分开。
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
OUT = r"E:\电脑涨价分析\docs\价格录入面板_v2.html"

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
    nm = (x.get("name") or "").replace("<", "&lt;").replace(">", "&gt;")
    cur = x.get("price") or 0
    src = x.get("priceSource") or "-"
    raw = x.get("priceRaw") or x.get("priceOld") or "-"
    bu = x.get("buyUrl") or x.get("url") or ""
    note = (x.get("priceSuspect") or "").replace('"', "&quot;")
    cls = "est" if src == "估算" else "sus"

    if k == "cpu":
        # CPU：散片 / 盒装 两个框
        inp = ('<td class="dual">'
               '<input type="number" class="inp inp-s" data-t="散片" '
               'placeholder="散片" step="1">'
               '<input type="number" class="inp inp-b" data-t="盒装" '
               'placeholder="盒装" step="1">'
               '</td>')
        pkg = '<td class="pkg">散/盒</td>'
    else:
        inp = '<td><input type="number" class="inp" placeholder="填实价" step="1"></td>'
        pkg = '<td class="pkg">—</td>'

    rows.append(f'''<tr data-id="{sid}" data-kind="{k}">
  <td class="sid">{sid}</td>
  <td class="cat">{CN[k]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{cur:.0f}</td>
  <td><span class="tag {cls}">{src}</span></td>
  <td class="num raw">{raw}</td>
  <td><a href="{bu}" target="_blank" rel="noopener">打开 ↗</a></td>
  {pkg}
  {inp}
  <td class="note">{note}</td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>价格录入面板 · {len(items)} 条</title>
<style>
*{{box-sizing:border-box}}
body{{font:14px/1.55 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:20px;background:#f5f6f8;color:#1f2937}}
h1{{font-size:20px;margin:0 0 4px}}
.sub{{color:#6b7280;font-size:13px;margin-bottom:14px}}
.bar{{position:sticky;top:0;z-index:10;background:#fff;padding:12px 16px;border-radius:10px;
     box-shadow:0 2px 8px rgba(0,0,0,.08);margin-bottom:14px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}}
button{{font:14px inherit;padding:9px 18px;border:0;border-radius:7px;cursor:pointer;font-weight:500}}
#gen{{background:#2563eb;color:#fff}}
#gen:hover{{background:#1d4ed8}}
#clr{{background:#e5e7eb;color:#374151}}
#cnt{{color:#059669;font-weight:600}}
table{{border-collapse:separate;border-spacing:0;width:100%;background:#fff;border-radius:10px;overflow:hidden;
      box-shadow:0 1px 4px rgba(0,0,0,.07)}}
th{{background:#eef2f7;text-align:left;padding:11px 10px;font-size:12px;font-weight:600;color:#475569;
   border-bottom:2px solid #dde3ec;white-space:nowrap}}
td{{padding:9px 10px;border-bottom:1px solid #f0f2f5;vertical-align:middle}}
tr:hover td{{background:#fafcff}}
tr.done td{{background:#f0fdf4}}
.sid{{font-family:ui-monospace,monospace;color:#2563eb;font-weight:700;font-size:13px;white-space:nowrap}}
.cat{{color:#6b7280;font-size:12px;white-space:nowrap}}
.nm{{max-width:270px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.raw{{color:#9ca3af}}
.pkg{{color:#9ca3af;font-size:12px;text-align:center;white-space:nowrap}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500}}
a:hover{{text-decoration:underline}}
.inp{{width:92px;padding:6px 8px;border:1px solid #d1d5db;border-radius:6px;font:14px inherit;text-align:right}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6}}
.dual{{white-space:nowrap}}
.inp-s{{width:78px;border-color:#fbbf24;background:#fffbeb}}
.inp-s::placeholder{{color:#b45309}}
.inp-b{{width:78px;border-color:#34d399;background:#f0fdf4;margin-left:6px}}
.inp-b::placeholder{{color:#047857}}
.tag{{display:inline-block;padding:2px 7px;border-radius:4px;font-size:11px;font-weight:500}}
.tag.est{{background:#fef3c7;color:#92400e}}
.tag.sus{{background:#fee2e2;color:#991b1b}}
.note{{color:#b45309;font-size:11.5px;max-width:220px;line-height:1.4}}
#out{{width:100%;height:130px;margin-top:14px;padding:12px;border:1px solid #d1d5db;border-radius:8px;
     font:13px/1.6 ui-monospace,monospace;display:none;background:#fafafa}}
</style></head><body>

<h1>价格录入面板</h1>
<div class="sub">共 <b>{len(items)}</b> 条。点「打开 ↗」看实价，填进右边的框。<br>
<b>CPU 有散片/盒装两个框</b>（黄=散片，绿=盒装），填你知道的那个就行，另一个可空。<br>
填完点「生成文本」，复制发我。</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0 / {len(items)}</span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>型号</th><th>当前标价</th><th>来源</th>
  <th>原始参考</th><th>链接</th><th>包装</th><th>实际价格</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="生成后这里显示，全选复制发我"></textarea>

<script>
const inputs = document.querySelectorAll('.inp');
const cnt = document.getElementById('cnt');
const out = document.getElementById('out');

function refresh() {{
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const filled = [...tr.querySelectorAll('.inp')].some(i => i.value.trim());
    if (filled) {{ n++; tr.classList.add('done'); }}
    else {{ tr.classList.remove('done'); }}
  }});
  cnt.textContent = '已填 ' + n + ' / {len(items)}';
}}
inputs.forEach(i => i.addEventListener('input', refresh));

document.getElementById('gen').onclick = () => {{
  const lines = [];
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const sid = tr.dataset.id;
    const ins = [...tr.querySelectorAll('.inp')];
    if (ins.length === 1) {{
      const v = ins[0].value.trim();
      if (v) lines.push(sid + '=' + v);
    }} else {{
      // CPU：散片 / 盒装
      const s = ins.find(i => i.dataset.t === '散片');
      const b = ins.find(i => i.dataset.t === '盒装');
      const sv = s ? s.value.trim() : '';
      const bv = b ? b.value.trim() : '';
      if (sv || bv) {{
        const parts = [];
        if (sv) parts.push('散片' + sv);
        if (bv) parts.push('盒装' + bv);
        lines.push(sid + '=' + parts.join('/'));
      }}
    }}
  }});
  if (!lines.length) {{ alert('还没填任何价格'); return; }}
  out.style.display = 'block';
  out.value = lines.join('\\n');
  out.select();
  document.execCommand('copy');
  alert('已复制 ' + lines.length + ' 条到剪贴板，直接粘贴给我');
}};

document.getElementById('clr').onclick = () => {{
  if (!confirm('清空所有已填内容？（你之前填的 7 条也会没）')) return;
  inputs.forEach(i => i.value = '');
  out.style.display = 'none';
  out.value = '';
  refresh();
}};

refresh();
</script>
</body></html>'''

io.open(OUT, "w", encoding="utf-8", newline="\n").write(html)
print("已生成 v2：%s" % OUT)
print("总 %d 条，其中 CPU %d 条（双框）"
      % (len(items), sum(1 for k, _ in items if k == "cpu")))
