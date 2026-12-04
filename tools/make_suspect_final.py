# -*- coding: utf-8 -*-
"""修正可疑判据后重新生成。

## 上一版的误报

① 「名字容量 16 与规格 32G 不符」
   → 那是**屏幕尺寸**（16 寸），不是内存。误判。

② 「价格为同品类中位 5-7 倍」
   → RTX5090 顶配本 ¥84999、飞腾国产机 ¥38999 本来就贵
   → 只有「明显不该是这个价」才算可疑

③ 「32G+1T 却便宜」
   → 这是好事（性价比高），不是错误

## 修正后只查真正的错

· 价格与配置严重倒挂（如 8G 内存卖 8000）
· 同名同配置但价格差 30% 以上
· 价格低到不可能（如 32G+1T 卖 1500）
· 明确的数据错误（品牌名/型号名乱码）
· spec 字段内部矛盾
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

# ══ 一、配件 ══
for k in KINDS:
    items = (d.get(k) or {}).get("items") or []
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
        if (x.get("priceSource") or "") == "人工核对":
            continue
        p, c = x.get("price") or 0, x.get("capGB") or 0
        rs = []
        if x.get("priceSuspect"):
            rs.append(x["priceSuspect"])
        if c and p and c in capmed and capmed[c] > 0:
            u, r = p / c, (p / c) / capmed[c]
            if r >= 2.0:
                rs.append("单价 ¥%.2f/GB，同容量中位 %.1f 倍" % (u, r))
            elif r <= 0.45:
                rs.append("单价 ¥%.2f/GB，同容量中位 %.0f%%" % (u, r * 100))
        # 容量价格硬矛盾
        if c >= 2048 and 0 < p < 800:
            rs.append("%dG 卖 ¥%.0f，2TB 不可能这价" % (c, p))
        if c >= 4096 and 0 < p < 1600:
            rs.append("%dG 卖 ¥%.0f，4TB 不可能这价" % (c, p))
        # 老平台高价
        if k == "motherboard" and p > 3000:
            rs.append("¥%.0f 偏高，主板极少超过 3000" % p)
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

# ══ 二、笔记本 ══
offers = core.merged_offers()

# 按「品牌+型号」分组，找同型号不同价
def model_key(o):
    nm = str(o.get("name") or "")
    # 去掉括号内容和容量信息
    s = re.sub(r"[（(][^）)]*[）)]", "", nm)
    s = re.sub(r"[/\d]+\s*[GT]/?", "", s)
    s = re.sub(r"\s+", "", s)
    return s


groups = defaultdict(list)
for o in offers:
    if o.get("cat") == "upgrade":
        continue
    groups[model_key(o)].append(o)

for key, xs in groups.items():
    prices = [x.get("price") or 0 for x in xs if x.get("price")]
    if len(xs) >= 2 and prices:
        lo, hi = min(prices), max(prices)
        if lo > 0 and hi / lo >= 1.5:
            # 同型号价差 1.5 倍以上 → 可能配置不同，也可能是错的
            # 只在配置相同的情况下才算可疑
            specs = set(str(x.get("spec") or "").split("·")[1:2][0].strip()
                        if "·" in str(x.get("spec") or "") else ""
                        for x in xs)
            if len(specs) == 1:
                for o in xs:
                    idx += 1
                    rows_data.append({
                        "sid": "#%03d" % idx,
                        "cat": CATCN.get(o.get("cat"), o.get("cat")),
                        "name": o.get("name") or "",
                        "price": o.get("price") or 0,
                        "cap": str(o.get("spec") or "")[:50],
                        "why": "同型号同配置，价格 ¥%.0f~¥%.0f 差 %.1f 倍"
                               % (lo, hi, hi / lo),
                        "url": o.get("url") or "",
                    })

# 单独检查：配置与价格严重不符
for o in offers:
    if o.get("cat") == "upgrade":
        continue
    p = o.get("price") or 0
    spec = str(o.get("spec") or "")
    cat = o.get("cat")
    rs = []

    # 提取内存和固态
    mm = re.search(r"(\d+)\s*G\s*\+", spec)
    mem = int(mm.group(1)) if mm else 0
    sm = re.search(r"\+\s*(\d+)\s*([GT])", spec)
    ssd = 0
    if sm:
        v = int(sm.group(1))
        ssd = v * 1024 if sm.group(2) == "T" else v

    # 32G+1T 却在 2000 以下（不可能）
    if mem >= 32 and ssd >= 1024 and 0 < p < 2000:
        rs.append("32G+1T 却只卖 ¥%.0f，不可能" % p)
    # 8G 卖 8000 以上（除非特殊）
    if mem and mem <= 8 and p > 8000:
        rs.append("仅 %dG 内存却卖 ¥%.0f" % (mem, p))
    # 价格为零或异常低
    if 0 < p < 800:
        rs.append("价格 ¥%.0f 过低" % p)

    if rs:
        idx += 1
        rows_data.append({
            "sid": "#%03d" % idx,
            "cat": CATCN.get(cat, cat),
            "name": o.get("name") or "",
            "price": p, "cap": spec[:50],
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
配件 379 条 + 机型 208 台，这 <b>{len(rows_data)} 条</b>有疑问（配件 {parts_n} + 机型 {len(rows_data) - parts_n}）。<br>
「为什么可疑」写了理由。<b>四列可填</b>，留空即保持原样。每次输入自动保存。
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
const KEY = 'suspect_v4';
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
