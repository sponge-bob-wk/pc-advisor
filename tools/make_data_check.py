# -*- coding: utf-8 -*-
"""生成「数据核对表」v4：可改型号 + 规格，你去采集，我按你的填的改。

## 用户要求

「型号以我的为准，因为你记录的有误，我是专门核对了，
  别的有疑问的也可以以这个形式来进行核对，我去采集」

## 设计

每条一行，你可以改：
  · 型号（库里写错的，你填正确的）
  · 实际价格
  · 规格（容量/显存/瓦数等）
  · 备注（买不到/停产/重复等）

留空 = 保持原样，不用全填。

## 范围

全部 379 条。按品类分组，每条有序号。
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
OUT = r"E:\电脑涨价分析\docs\数据核对表.html"

d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

# 规格字段：按品类取
SPEC = {
    "gpu": [("vramGB", "显存G"), ("busWidth", "位宽")],
    "cpu": [("cores", "核心"), ("threads", "线程"), ("baseClock", "主频")],
    "ram": [("capGB", "容量G"), ("gen", "代数"), ("mhz", "频率")],
    "ssd": [("capGB", "容量G"), ("form", "接口")],
    "psu": [("watt", "瓦数"), ("cert", "认证")],
    "motherboard": [("chipset", "芯片组"), ("memType", "内存类型")],
    "case": [("caseType", "类型")],
    "cooler": [("coolType", "散热方式")],
}

secs = []
idx = 0
count = {}
for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    count[k] = len(items)
    rows = []
    for x in sorted(items, key=lambda y: -(y.get("price") or 0)):
        idx += 1
        sid = "#%03d" % idx
        nm = (x.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        price = x.get("price") or 0
        src = x.get("priceSource") or "-"
        specs = []
        for f, label in SPEC[k]:
            v = x.get(f)
            if v is not None:
                specs.append("%s=%s" % (label, v))
        spec_txt = " · ".join(specs) if specs else "—"
        warn = x.get("priceSuspect") or x.get("nameFixed") or ""
        warn_cls = "warn" if warn else ""

        rows.append(f'''<tr data-id="{sid}" data-kind="{k}">
  <td class="sid">{sid}</td>
  <td class="nm {warn_cls}" title="{nm}">{nm}</td>
  <td class="num">{price:.0f}</td>
  <td class="src">{src}</td>
  <td class="spec">{spec_txt}</td>
  <td><input type="text" class="inp fix-name" placeholder="正确型号"></td>
  <td><input type="text" class="inp fix-price" placeholder="实价" size="8"></td>
  <td><input type="text" class="inp fix-spec" placeholder="规格"></td>
  <td><input type="text" class="inp fix-note" placeholder="备注"></td>
</tr>''')

    secs.append(f'''<h2 id="{k}">{CN[k]} <span class="cnt">{len(items)} 条</span></h2>
<table><thead><tr>
  <th>序号</th><th>型号码（当前）</th><th>现价</th><th>来源</th><th>规格</th>
  <th>改成型号</th><th>改成价格</th><th>改成规格</th><th>备注</th>
</tr></thead><tbody>
{"".join(rows)}
</tbody></table>''')

total = sum(count.values())

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>数据核对表 · {total} 条</title>
<style>
*{{box-sizing:border-box}}
body{{font:13.5px/1.6 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:16px 20px 80px;background:#f3f5f8;color:#1f2937}}
h1{{font-size:19px;margin:0 0 4px}}
h2{{font-size:16px;margin:26px 0 8px;padding-left:9px;border-left:4px solid #2563eb;color:#1e3a5f}}
.cnt{{font-size:12px;color:#94a3b8;font-weight:400;margin-left:6px}}
.sub{{color:#64748b;font-size:12.5px;line-height:1.75;margin-bottom:10px}}
.sub b{{color:#334155}}
.bar{{position:sticky;top:0;z-index:50;background:#fff;padding:10px 14px;border-radius:9px;
     box-shadow:0 2px 12px rgba(0,0,0,.1);margin-bottom:12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
button{{font:13px inherit;padding:8px 16px;border:0;border-radius:6px;cursor:pointer;font-weight:600}}
#gen{{background:#2563eb;color:#fff}} #gen:hover{{background:#1d4ed8}}
#clr{{background:#e8eaed;color:#374151}}
#cnt{{color:#059669;font-weight:700}}
#saved{{color:#9ca3af;font-size:11px}}
.jump{{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px}}
.jump a{{font-size:12px;padding:4px 10px;background:#e8eef7;color:#2563eb;border-radius:5px;text-decoration:none;font-weight:500}}
.jump a:hover{{background:#d6e3f7}}
table{{border-collapse:separate;border-spacing:0;width:100%;background:#fff;border-radius:8px;overflow:hidden;
      box-shadow:0 1px 3px rgba(0,0,0,.06);margin-bottom:4px}}
th{{background:#e9eff7;text-align:left;padding:9px 7px;font-size:11px;font-weight:700;color:#3b4a60;
   border-bottom:2px solid #d3dce8;white-space:nowrap}}
td{{padding:6px 7px;border-bottom:1px solid #f1f4f8;vertical-align:middle}}
tr:hover td{{background:#f8fbff}}
tr.done td{{background:#f0fdf4}}
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12px;white-space:nowrap}}
.nm{{max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.nm.warn{{color:#b45309;font-weight:500}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-size:12.5px}}
.src{{color:#94a3b8;font-size:11px;white-space:nowrap}}
.spec{{color:#64748b;font-size:11px;max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.fix-name{{min-width:130px}}
.fix-price{{min-width:66px;text-align:right}}
.fix-spec{{min-width:80px}}
.fix-note{{min-width:110px;color:#475569}}
</style></head><body>

<h1>数据核对表</h1>
<div class="sub">
共 <b>{total}</b> 条。你只需要填<b>有问题的</b>那几格，留空就保持原样。<br>
「改成型号」填正确的型号全名；「改成价格」填实际售价；「改成规格」填如 <code>32G DDR5 6000</code>；「备注」写买不到/停产/重复。<br>
<b>每次输入自动保存</b>，可以分多次填，关掉再开也在。填完点「生成文本」发我。
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已改 0 条</span>
  <span id="saved"></span>
</div>

<div class="jump">
{"".join('<a href="#%s">%s %d</a>' % (k, CN[k], count[k]) for k in KINDS)}
</div>

{"".join(secs)}

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>
<style>#out{{width:100%;height:160px;margin-top:16px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}</style>

<script>
const KEY = 'data_check_v4';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');

function rowData(tr) {{
  const o = {{}};
  const n = tr.querySelector('.fix-name');
  const p = tr.querySelector('.fix-price');
  const s = tr.querySelector('.fix-spec');
  const m = tr.querySelector('.fix-note');
  if (n && n.value.trim()) o.n = n.value.trim();
  if (p && p.value.trim()) o.p = p.value.trim();
  if (s && s.value.trim()) o.s = s.value.trim();
  if (m && m.value.trim()) o.m = m.value.trim();
  return Object.keys(o).length ? o : null;
}}

let t = null;
function save() {{
  const data = {{}};
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = rowData(tr);
    if (o) {{ data[tr.dataset.id] = o; n++; }}
  }});
  try {{ localStorage.setItem(KEY, JSON.stringify(data)); }} catch(e) {{}}
  cntEl.textContent = '已改 ' + n + ' 条';
  savedEl.textContent = '✓ 已保存 ' + new Date().toLocaleTimeString('zh-CN',{{hour12:false}});
  savedEl.style.color = '#059669';
  clearTimeout(t);
  t = setTimeout(() => savedEl.style.color = '#9ca3af', 1800);
}}

function restore() {{
  let data = null;
  try {{ data = JSON.parse(localStorage.getItem(KEY) || 'null'); }} catch(e) {{}}
  if (!data) return;
  let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = data[tr.dataset.id];
    if (!o) return;
    const n1 = tr.querySelector('.fix-name');
    const p1 = tr.querySelector('.fix-price');
    const s1 = tr.querySelector('.fix-spec');
    const m1 = tr.querySelector('.fix-note');
    if (o.n && n1) n1.value = o.n;
    if (o.p && p1) p1.value = o.p;
    if (o.s && s1) s1.value = o.s;
    if (o.m && m1) m1.value = o.m;
    tr.classList.add('done');
    n++;
  }});
  if (n) {{
    cntEl.textContent = '已改 ' + n + ' 条';
    savedEl.textContent = '✓ 已恢复上次填写';
    savedEl.style.color = '#059669';
  }}
}}

document.querySelectorAll('.inp').forEach(el => {{
  ['input','change','blur','keyup'].forEach(ev =>
    el.addEventListener(ev, () => {{
      save();
      el.closest('tr').classList.toggle('done', !!rowData(el.closest('tr')));
    }}));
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
    if (o.s) parts.push('规格=' + o.s);
    if (o.m) parts.push('备注=' + o.m);
    lines.push(parts.join(' | '));
  }});
  if (!lines.length) {{ alert('还没改任何内容'); return; }}
  out.style.display = 'block';
  out.value = lines.join('\\n');
  out.select();
  try {{ document.execCommand('copy'); }} catch(e) {{}}
  alert('已复制 ' + lines.length + ' 条，Ctrl+V 粘贴给助手');
}};

document.getElementById('clr').onclick = () => {{
  if (!confirm('清空所有修改？（不可恢复）')) return;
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
print("共 %d 条" % total)
for k in KINDS:
    print("  %-6s %3d" % (CN[k], count[k]))
