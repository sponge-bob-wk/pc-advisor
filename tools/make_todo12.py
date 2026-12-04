# -*- coding: utf-8 -*-
"""生成剩余 12 条待核对清单（已排除用户填过的 2 条）。"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
d = json.load(open(P, encoding="utf-8"))

# 已核对的 2 条（从 14 条里去掉）
DONE_KEYWORDS = ("PM983a", "GR701")

ITEMS = [
    ("内存", "金士顿FURY Beast 32GB（2×16GB）DDR5 6000（KF560C40", "金士顿FURY Beast 32GB DDR5 6000", 3799, 32,
     "单价 ¥118.72/GB，同容量中位 1.8 倍"),
    ("内存", "威刚XPG 龙耀 D500G DDR5 6000 32GB(16GBx2)", "威刚XPG 龙耀 D500G DDR5 6000 32GB", 4189, 32,
     "单价 ¥130.91/GB，同容量中位 2.0 倍"),
    ("内存", "威刚XPG 威龙 D300 DDR5 6000 C30 16GB", "威刚XPG 威龙 D300 DDR5 6000 16GB", 1739, 16,
     "单价 ¥108.69/GB，同容量中位 1.7 倍"),
    ("内存", "金士顿16GB DDR5 5600笔记本内存条", "金士顿 16GB DDR5 5600 笔记本内存", 1759, 16,
     "单价 ¥109.94/GB，同容量中位 1.7 倍；且为笔记本内存，不该在台式机配件里"),
    ("内存", "芝奇幻锋戟 DDR5 32GB 2×16GB DDR5 6800", "芝奇幻锋戟 DDR5 6800 32GB(2×16GB)", 4099, 32,
     "单价 ¥128.09/GB，同容量中位 2.0 倍"),
    ("内存", "新乐士屠龙勇士 RGB DDR5 白色 6000 CL28 32GB", "新乐士屠龙勇士 RGB DDR5 6000 32GB", 4139, 32,
     "单价 ¥129.34/GB，同容量中位 2.0 倍"),
    ("内存", "铭瑄 瑷雪  16GB 8GB*2  DDR4 3200", "铭瑄 瑷雪 DDR4 3200 16GB(8GB×2)", 1799, 16,
     "单价 ¥112.44/GB，同容量中位 1.7 倍"),
    ("固态", "希捷酷鱼 SATA SSD（256MB）", "希捷酷鱼 SATA SSD 256GB", 699, 256,
     "单价 ¥2.73/GB，同容量中位 1.8 倍"),
    ("固态", "朗科G901 1TB", "朗科G901 1TB", 2100, 1024,
     "单价 ¥2.05/GB，同容量中位 1.8 倍"),
    ("主板", "华硕SABERTOOTH X99", None, None, None, None),   # 已核对，跳过
    ("机箱", "华硕ROG GR801幻世神", "华硕ROG GR801 幻世神 曲面豪华版", 2349, None,
     "价格为同品类中位 7 倍（顶级机箱，可能正常）"),
    ("机箱", "华硕ROG GR701", None, None, None, None),         # 已核对，跳过
    ("散热", "华硕ROG龙王4 360", "华硕ROG龙王4 360 AMD联名版", 2649, None,
     "价格为同品类中位 11 倍（顶级水冷，可能正常）"),
    ("固态", "三星PM983a", None, None, None, None),            # 已核对，跳过
]

# 过滤掉已核对的
todo = []
for item in ITEMS:
    cat, kw, nm, p, cap, why = item
    if nm is None:
        continue
    todo.append(item)

print("需要采集：%d 条" % len(todo))

rows = []
for i, (cat, kw, nm, p, cap, why) in enumerate(todo, 1):
    sid = "#%03d" % i
    # 从库里找 URL
    kind_map = {"内存": "ram", "固态": "ssd", "主板": "motherboard",
                "机箱": "case", "散热": "cooler", "显卡": "gpu",
                "CPU": "cpu", "电源": "psu"}
    kind = kind_map.get(cat)
    url = ""
    cur_price = p
    cur_name = nm
    real_warn = why
    if kind:
        for x in (d.get(kind) or {}).get("items") or []:
            if kw.upper() in str(x.get("name") or "").upper():
                url = x.get("buyUrl") or x.get("url") or ""
                cur_price = x.get("price") or p
                cur_name = x.get("name") or nm
                if x.get("priceNote"):
                    real_warn = x["priceNote"]
                elif x.get("nameFixed"):
                    real_warn = x["nameFixed"]
                break

    nm_safe = (cur_name or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{cat}</td>
  <td class="nm" title="{nm_safe}">{nm_safe}</td>
  <td class="num">{cur_price:.0f}</td>
  <td class="cap">{("%dG" % cap) if cap else "—"}</td>
  <td class="why">{real_warn}</td>
  <td><a href="{url}" target="_blank" rel="noopener">打开 ↗</a></td>
  <td><input type="text" class="inp f-name" placeholder="正确名称"></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-cap" placeholder="容量"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>待核对 · 剩余 {len(todo)} 条</title>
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
.nm{{max-width:230px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600;font-size:12.5px}}
.cap{{color:#64748b;font-size:11px;white-space:nowrap}}
.why{{color:#b45309;font-size:11px;max-width:230px;line-height:1.45}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12px}}
a:hover{{text-decoration:underline}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-name{{min-width:120px}}
.f-price{{min-width:64px;text-align:right}}
.f-cap{{min-width:64px}}
.f-note{{min-width:95px;color:#475569}}
#out{{width:100%;height:140px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>待核对 · 剩余 {len(todo)} 条</h1>
<div class="sub">
你已填的 10 条已全部应用。<b>这 {len(todo)} 条是还没核对的</b>（已排除重复的 2 条：三星PM983a、GR701创世神）。<br>
「为什么可疑」写了理由。点「打开 ↗」看实际页面。<b>四列可填，留空保持原样。</b><br>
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
  <th>序号</th><th>品类</th><th>名称（当前）</th><th>现价</th><th>容量</th>
  <th>为什么可疑</th><th>链接</th><th>正确名称</th><th>实价</th><th>容量</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'todo12_v1';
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
    if (o.c) parts.push('容量=' + o.c);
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

open(r"E:\电脑涨价分析\docs\待核对12条.html", "w",
     encoding="utf-8", newline="\n").write(html)
print()
print("已生成：docs/待核对12条.html")
for i, (cat, kw, nm, p, cap, why) in enumerate(todo, 1):
    print("  #%03d [%s] %-38s ¥%-8d" % (i, cat, nm[:36], p))
    print("        %s" % why[:84])
