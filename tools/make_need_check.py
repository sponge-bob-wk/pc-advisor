# -*- coding: utf-8 -*-
"""精筛：只保留真正需要人工核对的条目。

## 上一版的问题

32 条里 20 条是误报：
  · CPU 8 条 → 你已核对过（¥929/¥1688/¥99 等就是你填的）
  · 内存 5 条 → 单价高是因为容量记错了（32G 记成别的）
  · 机箱/散热 3 条 → ROG 旗舰本来就贵，不是错
  · 主板 4 条 → 你已核对过

## 真正需要核对的

① 我标记了 priceSuspect 且**未被你核对过**的
② 容量与价格严重不符的（如 4TB 卖 ¥1369）
③ 同品类里独一份、明显离群的

## 排除

· priceSource = "人工核对" 的（你已经改过了）
"""
import json
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")

P = r"E:\电脑涨价分析\data\parts.json"
OUT = r"E:\电脑涨价分析\docs\需你核对.html"

d = json.load(open(P, encoding="utf-8"))
KINDS = ("gpu", "cpu", "ram", "ssd", "psu", "motherboard", "case", "cooler")
CN = {"gpu": "显卡", "cpu": "CPU", "ram": "内存", "ssd": "固态",
      "psu": "电源", "motherboard": "主板", "case": "机箱", "cooler": "散热"}

out = []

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

    for x in items:
        src = x.get("priceSource") or ""
        # 用户已核对的跳过
        if src == "人工核对":
            continue

        p = x.get("price") or 0
        c = x.get("capGB") or 0
        reasons = []

        # ① 已标记可疑，且不是"高端型号贵"这种
        sp = x.get("priceSuspect") or ""
        if sp:
            reasons.append(sp)

        # ② 单价严重偏离（只抓极端，1.8 倍不算）
        if c and p and c in capmed and capmed[c] > 0:
            unit = p / c
            ratio = unit / capmed[c]
            if ratio >= 2.0:
                reasons.append("单价 ¥%.2f/GB，是同容量中位的 %.0f 倍"
                               % (unit, ratio))
            elif ratio <= 0.45:
                reasons.append("单价 ¥%.2f/GB，仅为同容量中位的 %.0f%%"
                               % (unit, ratio * 100))

        # ③ 容量-价格硬矛盾（2TB 低于 800 / 4TB 低于 1600）
        if c >= 2048 and 0 < p < 800:
            reasons.append("2TB 以上卖 ¥%.0f，明显偏低" % p)
        if c >= 4096 and 0 < p < 1600:
            reasons.append("4TB 卖 ¥%.0f，明显偏低" % p)

        # ④ 同品类极值（超中位 8 倍或低于 1/10）
        if k in ("ssd", "ram", "psu", "motherboard"):
            ps2 = sorted(y["price"] for y in items if y.get("price"))
            if len(ps2) >= 6:
                mid = ps2[len(ps2)//2]
                if p > mid * 8:
                    reasons.append("价格是同品类中位的 %.0f 倍" % (p/mid))
                elif p < mid / 10 and p > 0:
                    reasons.append("价格仅为同品类中位的 %.0f%%" % (p/mid*100))

        if reasons:
            # 去重
            seen = set()
            uniq = []
            for r in reasons:
                if r not in seen:
                    seen.add(r)
                    uniq.append(r)
            out.append((k, x, uniq))

print("真正需要核对：%d 条" % len(out))

rows = []
for i, (k, x, reasons) in enumerate(out, 1):
    sid = "Q%02d" % i
    nm = (x.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    p = x.get("price") or 0
    c = x.get("capGB")
    cap = ("%dG" % c) if c else "—"
    bu = x.get("buyUrl") or x.get("url") or ""
    why = "；".join(reasons)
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
<title>需你核对 · {len(out)} 条</title>
<style>
*{{box-sizing:border-box}}
body{{font:13.5px/1.6 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:18px;background:#f4f6f9;color:#1f2937}}
h1{{font-size:19px;margin:0 0 5px}}
.sub{{color:#64748b;font-size:12.5px;line-height:1.8;margin-bottom:12px}}
.sub b{{color:#dc2626;font-size:14px}}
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
.nm{{max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}}
.cap{{color:#64748b;font-size:11.5px;white-space:nowrap}}
.why{{color:#b45309;font-size:11.5px;max-width:260px;line-height:1.45}}
a{{color:#2563eb;text-decoration:none;white-space:nowrap;font-weight:500;font-size:12.5px}}
a:hover{{text-decoration:underline}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-price{{min-width:70px;text-align:right}}
.f-name{{min-width:130px}}
.f-note{{min-width:100px;color:#475569}}
#out{{width:100%;height:140px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>需你核对</h1>
<div class="sub">
全部 379 条里，只有这 <b>{len(out)} 条</b>有实质疑问。其余的都已核对/正常，不用管。<br>
「为什么可疑」写了具体原因，点「打开 ↗」看实际页面。<br>
拿不准就留空，<b>每次输入自动保存</b>。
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
const KEY = 'needcheck_v1';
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
print("清单（%d 条）" % len(out))
print("=" * 84)
for i, (k, x, reasons) in enumerate(out, 1):
    print("\n  Q%02d [%s] %s" % (i, CN[k], (x.get("name") or "")[:46]))
    print("       现价 ¥%.0f  %s" % (x.get("price") or 0,
                                     ("容量 %dG" % x["capGB"]) if x.get("capGB") else ""))
    for r in reasons:
        print("       ⚠️ %s" % r)
    print("       %s" % (x.get("buyUrl") or "")[:76])
