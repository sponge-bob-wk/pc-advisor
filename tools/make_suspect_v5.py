# -*- coding: utf-8 -*-
"""可疑项核对 v5：按「明确错误」筛选，不做统计猜测。

## 教训

统计规则（偏离中位X倍）误报太多：
  · 高端型号本来就贵 → 误报
  · 同型号不同容量 → 误报
  · 屏幕尺寸当成内存 → 误报

## 新判据：只用「客观上不可能」的

① 容量与价格硬矛盾
   2TB 卖 < 800、4TB 卖 < 1600、1TB 卖 < 150

② 同型号同配置价格差 1.5 倍以上
   （同型号同配置不可能差这么多）

③ 名字里的容量与字段矛盾
   如名字写 16G 但 capGB=32

④ 已标记 priceSuspect（人工确认过有问题）

⑤ 价格为零 / 异常（< 20 或 > 100000）

## 不用统计规则

「偏离中位 X 倍」直接不用了。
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

rows_data = []
idx = 0

# ══ 配件 ══
for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
    for x in items:
        p = x.get("price") or 0
        c = x.get("capGB") or 0
        rs = []

        # ④ 已标记
        if x.get("priceSuspect"):
            rs.append(x["priceSuspect"])

        # ① 容量价格硬矛盾
        if c >= 2048 and 0 < p < 800:
            rs.append("%dG 卖 ¥%.0f（2TB 市价 ≥¥800）" % (c, p))
        elif c >= 4096 and 0 < p < 1600:
            rs.append("%dG 卖 ¥%.0f（4TB 市价 ≥¥1600）" % (c, p))
        elif c >= 1024 and 0 < p < 150:
            rs.append("%dG 卖 ¥%.0f，过低" % (c, p))

        # ③ 名字容量 vs 字段
        if k in ("ssd", "ram") and c:
            nm = str(x.get("name") or "").upper()
            caps_in_name = set()
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*TB", nm):
                caps_in_name.add(int(float(m.group(1)) * 1024))
            for m in re.finditer(r"(\d+)\s*GB", nm):
                v = int(m.group(1))
                if 60 <= v <= 65536:
                    caps_in_name.add(v)
            if caps_in_name and c not in caps_in_name:
                # 排除套装写法（2×16GB）
                if not re.search(r"[×xX*]\s*\d", nm):
                    rs.append("名称写 %s，字段是 %dG"
                              % (sorted(caps_in_name), c))

        # ⑤ 价格异常
        if p and (p < 20 or p > 100000):
            rs.append("价格 ¥%.0f 异常" % p)

        if rs:
            idx += 1
            rows_data.append({
                "sid": "#%03d" % idx, "cat": CN[k],
                "name": x.get("name") or "", "price": p,
                "cap": ("%dG" % c) if c else "—",
                "why": "；".join(dict.fromkeys(rs)),
                "url": x.get("buyUrl") or x.get("url") or "",
            })
parts_n = idx

# ══ 机型 ══
offers = core.merged_offers()


def model_key(o):
    nm = str(o.get("name") or "")
    s = re.sub(r"[（(][^）)]*[）)]", "", nm)
    s = re.sub(r"[/\d]+\s*[GT]/?", "", s)
    return re.sub(r"\s+", "", s)


# ② 同型号同配置价差
groups = defaultdict(list)
for o in offers:
    if o.get("cat") == "upgrade":
        continue
    spec = str(o.get("spec") or "")
    groups[(model_key(o), spec)].append(o)

for (mk, spec), xs in groups.items():
    prices = [x.get("price") or 0 for x in xs if x.get("price")]
    if len(xs) >= 2 and prices:
        lo, hi = min(prices), max(prices)
        if lo > 0 and hi / lo >= 1.5:
            for o in xs:
                idx += 1
                rows_data.append({
                    "sid": "#%03d" % idx,
                    "cat": CATCN.get(o.get("cat"), o.get("cat")),
                    "name": o.get("name") or "",
                    "price": o.get("price") or 0,
                    "cap": spec[:52],
                    "why": "同型号同配置，价格 ¥%.0f~¥%.0f 差 %.1f 倍"
                           % (lo, hi, hi / lo),
                    "url": o.get("url") or "",
                })

# ⑤ 机型价格异常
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
        idx += 1
        rows_data.append({
            "sid": "#%03d" % idx,
            "cat": CATCN.get(o.get("cat"), o.get("cat")),
            "name": o.get("name") or "",
            "price": p, "cap": spec[:52],
            "why": "；".join(rs),
            "url": o.get("url") or "",
        })

print("配件 %d 条，机型 %d 条，合计 %d"
      % (parts_n, idx - parts_n, len(rows_data)))

rows = []
for r in rows_data:
    nm = r["name"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows.append(f'''<tr data-id="{r["sid"]}">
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
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11px;white-space:nowrap}}
.nm{{max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600;font-size:12.5px}}
.cap{{color:#64748b;font-size:11px;white-space:nowrap;max-width:120px;overflow:hidden;text-overflow:ellipsis}}
.why{{color:#b45309;font-size:11px;max-width:220px;line-height:1.45}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12px}}
a:hover{{text-decoration:underline}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-name{{min-width:118px}}
.f-price{{min-width:62px;text-align:right}}
.f-cap{{min-width:80px}}
.f-note{{min-width:92px;color:#475569}}
#out{{width:100%;height:150px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>可疑项核对</h1>
<div class="sub">
配件 379 + 机型 208，这 <b>{len(rows_data)} 条</b>有客观矛盾（配件 {parts_n} + 机型 {len(rows_data) - parts_n}）。<br>
只列「客观上不可能」的（容量价格矛盾、同配置价差、价格异常），不含「偏贵」这种主观判断。<br>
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
const KEY = 'suspect_v5';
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
for r in rows_data:
    print("  %s [%-5s] %-32s ¥%-8.0f" % (r["sid"], r["cat"], r["name"][:30], r["price"]))
    print("       %s" % r["why"][:88])
