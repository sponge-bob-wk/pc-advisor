# -*- coding: utf-8 -*-
"""生成「价格录入面板」：带序号，你填完一键复制，我按序号精确改。

## 解决什么问题

你手动报价格容易对不上号（35 条，说不清哪条是哪条）。
这个面板：
  ① 每条有固定序号（#001 ~ #035）
  ② 旁边就是可点开的链接
  ③ 你只填「实际价格」这一栏
  ④ 点「生成」，自动拼成 `#001=1859` 这种文本，你复制发我
  ⑤ 我按序号改，绝不会错位

## 输出

  docs/价格录入面板.html   —— 双击打开，纯本地，不联网
"""
import io
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
OUT = r"E:\电脑涨价分析\docs\价格录入面板.html"

d = json.load(io.open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

# 收集待核对条目，固定顺序 + 稳定序号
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

    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{CN[k]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{cur:.0f}</td>
  <td><span class="tag {cls}">{src}</span></td>
  <td class="num raw">{raw}</td>
  <td><a href="{bu}" target="_blank" rel="noopener">打开 ↗</a></td>
  <td><input type="number" class="inp" placeholder="填实价" step="1"></td>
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
.nm{{max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.raw{{color:#9ca3af}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500}}
a:hover{{text-decoration:underline}}
.inp{{width:92px;padding:6px 8px;border:1px solid #d1d5db;border-radius:6px;font:14px inherit;text-align:right}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6}}
.tag{{display:inline-block;padding:2px 7px;border-radius:4px;font-size:11px;font-weight:500}}
.tag.est{{background:#fef3c7;color:#92400e}}
.tag.sus{{background:#fee2e2;color:#991b1b}}
.note{{color:#b45309;font-size:11.5px;max-width:230px;line-height:1.4}}
#out{{width:100%;height:130px;margin-top:14px;padding:12px;border:1px solid #d1d5db;border-radius:8px;
     font:13px/1.6 ui-monospace,monospace;display:none;background:#fafafa}}
</style></head><body>

<h1>价格录入面板</h1>
<div class="sub">共 <b>{len(items)}</b> 条待核对。点「打开 ↗」看实价，把数字填进右边的框。<br>
填完点「生成文本」，复制后发我 —— 我用序号改，不会错位。</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0 / {len(items)}</span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>型号</th><th>当前标价</th><th>来源</th>
  <th>原始参考</th><th>链接</th><th>实际价格</th><th>备注</th>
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
  inputs.forEach(i => {{
    const tr = i.closest('tr');
    if (i.value.trim()) {{ n++; tr.classList.add('done'); }}
    else {{ tr.classList.remove('done'); }}
  }});
  cnt.textContent = '已填 ' + n + ' / ' + inputs.length;
}}
inputs.forEach(i => i.addEventListener('input', refresh));

document.getElementById('gen').onclick = () => {{
  const lines = [];
  inputs.forEach(i => {{
    const v = i.value.trim();
    if (v) lines.push(i.closest('tr').dataset.id + '=' + v);
  }});
  if (!lines.length) {{ alert('还没填任何价格'); return; }}
  out.style.display = 'block';
  out.value = lines.join('\\n');
  out.select();
  document.execCommand('copy');
  alert('已复制 ' + lines.length + ' 条到剪贴板，直接粘贴给我即可');
}};

document.getElementById('clr').onclick = () => {{
  if (!confirm('清空所有已填内容？')) return;
  inputs.forEach(i => i.value = '');
  out.style.display = 'none';
  out.value = '';
  refresh();
}};

refresh();
</script>
</body></html>'''

io.open(OUT, "w", encoding="utf-8", newline="\n").write(html)
print("已生成：%s" % OUT)
print("共 %d 条" % len(items))
