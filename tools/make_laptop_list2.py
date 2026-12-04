# -*- coding: utf-8 -*-
"""生成机型核对表：全量 208 台，带链接，可改名称/价格/规格/备注。

## 用户要求

「机型列出来我去核对」

## 特点

· 全部 208 台都列（不只可疑的）
· 有疑问的排前面、标红
· 每台带京东链接（无法打开的话用移动版）
· 可按品类筛选：游戏本 / 轻薄本 / 只看有疑问
· 四列可填：正确名称 / 实价 / 规格 / 备注
"""
import json
import re
import sys
from collections import defaultdict

sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
sys.stdout.reconfigure(encoding="utf-8")

import core

offers = core.merged_offers()
CATCN = {"gaming": "游戏本", "game": "游戏本", "thin": "轻薄本",
         "upgrade": "升级件", "desktop": "台式整机"}

bycat = defaultdict(list)
for o in offers:
    bycat[o.get("cat") or "?"].append(o)

# ── 计算疑点 ──
susp = {}


def mark(o, r):
    susp.setdefault(id(o), []).append(r)


for cat, xs in bycat.items():
    ps = sorted(o.get("price") or 0 for o in xs if o.get("price"))
    med = ps[len(ps) // 2] if ps else 0

    for o in xs:
        nm = str(o.get("name") or "")
        spec = str(o.get("spec") or "")
        p = o.get("price") or 0

        if p and med:
            if p > med * 5:
                mark(o, "价格为同品类中位 %.0f 倍" % (p / med))
            elif 0 < p < med / 5:
                mark(o, "价格为同品类中位 %.0f%%" % (p / med * 100))

        m = re.search(r"(\d+)\s*G\s*\+", spec)
        if m:
            mem = int(m.group(1))
            m2 = re.search(r"\+\s*(\d+)\s*([GT])", spec)
            ssd = 0
            if m2:
                v = int(m2.group(1))
                ssd = v * 1024 if m2.group(2) == "T" else v
            if mem >= 32 and ssd >= 1024 and 0 < p < 2500:
                mark(o, "32G+1T 却只 ¥%d" % p)

        if len(nm) < 6:
            mark(o, "名称过短（%d 字），缺型号" % len(nm))
        if not o.get("chip"):
            mark(o, "缺芯片型号")
        # 缺链接不算数据错误（机型数据不一定带链接），只在没有 URL 时标注
        pass


def mkname(o):
    s = re.sub(r"[（(][^）)]*[）)]", "", str(o.get("name") or ""))
    s = re.sub(r"[/\d]+\s*[GT]/?", "", s)
    return re.sub(r"\s+", "", s)


grp = defaultdict(list)
for o in offers:
    if o.get("cat") == "upgrade":
        continue
    grp[(mkname(o), str(o.get("spec") or ""))].append(o)

for (k, sp), xs in grp.items():
    ps = [x.get("price") or 0 for x in xs if x.get("price")]
    if len(xs) >= 2 and ps:
        lo, hi = min(ps), max(ps)
        if lo > 0 and hi / lo >= 1.5:
            for o in xs:
                mark(o, "同型号同配置 ¥%.0f~%.0f 差 %.1f 倍" % (lo, hi, hi / lo))

rows_data = []
idx = 0
for cat in ("gaming", "thin", "desktop", "upgrade"):
    for o in sorted(bycat.get(cat, []),
                    key=lambda y: (0 if id(y) in susp else 1,
                                   -(y.get("price") or 0))):
        idx += 1
        rs = susp.get(id(o), [])
        url = o.get("url") or ""
        # 京东链接转移动版（否则桌面点开跳首页）
        m = re.search(r"item\.jd\.com/(\d+)\.html", url)
        murl = ("https://item.m.jd.com/product/%s.html" % m.group(1)
                if m else "")
        rows_data.append({
            "sid": "L%03d" % idx,
            "cat": CATCN.get(cat, cat),
            "name": o.get("name") or "",
            "price": o.get("price") or 0,
            "spec": str(o.get("spec") or ""),
            "chip": str(o.get("chip") or ""),
            "why": "；".join(dict.fromkeys(rs)),
            "hard": bool(rs),
            "murl": murl,
            "pcurl": url,
        })

n_sus = sum(1 for r in rows_data if r["hard"])

rows = []
for r in rows_data:
    nm = r["name"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    sp = r["spec"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    link = ""
    if r["murl"]:
        link += '<a href="%s" target="_blank" rel="noopener" class="jd">京东↗</a>' % r["murl"]
    elif r["pcurl"]:
        link += '<a href="%s" target="_blank" rel="noopener" class="pc">链接↗</a>' % r["pcurl"]
    else:
        link = '<span class="none">无</span>'

    rows.append(f'''<tr data-id="{r["sid"]}" class="{'hard' if r["hard"] else ''}">
  <td class="sid">{r["sid"]}</td>
  <td class="cat">{r["cat"]}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{r["price"]:.0f}</td>
  <td class="spec" title="{sp}">{sp}</td>
  <td class="chip">{r["chip"]}</td>
  <td class="why">{r["why"]}</td>
  <td class="lk">{link}</td>
  <td><input type="text" class="inp f-name" placeholder="正确名称"></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-spec" placeholder="规格"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>机型核对 · {len(rows_data)} 台</title>
<style>
*{{box-sizing:border-box}}
body{{font:13px/1.55 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:16px;background:#f4f6f9;color:#1f2937}}
h1{{font-size:19px;margin:0 0 4px}}
.sub{{color:#64748b;font-size:12.5px;line-height:1.8;margin-bottom:10px}}
.sub b{{color:#dc2626}}
.bar{{position:sticky;top:0;z-index:20;background:#fff;padding:9px 13px;border-radius:9px;
     box-shadow:0 2px 12px rgba(0,0,0,.1);margin-bottom:10px;display:flex;gap:9px;align-items:center;flex-wrap:wrap}}
button{{font:13px inherit;padding:7px 15px;border:0;border-radius:6px;cursor:pointer;font-weight:600}}
#gen{{background:#2563eb;color:#fff}} #gen:hover{{background:#1d4ed8}}
#clr{{background:#e8eaed;color:#374151}}
#cnt{{color:#059669;font-weight:700}}
#saved{{color:#9ca3af;font-size:11px}}
.filters{{display:flex;gap:6px;margin-left:auto}}
.filters button{{background:#eef2f7;color:#475569;font-size:12px;padding:5px 11px}}
.filters button.on{{background:#2563eb;color:#fff}}
table{{border-collapse:separate;border-spacing:0;width:100%;background:#fff;border-radius:8px;overflow:hidden;
      box-shadow:0 1px 4px rgba(0,0,0,.07)}}
th{{background:#eaeff6;text-align:left;padding:9px 6px;font-size:11px;font-weight:700;color:#3d4b60;
   border-bottom:2px solid #d6dde8;white-space:nowrap}}
td{{padding:6px;border-bottom:1px solid #f0f2f5;vertical-align:middle;font-size:12.5px}}
tr:hover td{{background:#fafcff}}
tr.done td{{background:#f0fdf4}}
tr.hard td{{background:#fff7f7}}
tr.hard .why{{color:#b91c1c;font-weight:600}}
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:11.5px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11px;white-space:nowrap}}
.nm{{max-width:195px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}}
.spec{{color:#64748b;font-size:11px;max-width:165px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.chip{{color:#7b8794;font-size:11px;white-space:nowrap;max-width:88px;overflow:hidden;text-overflow:ellipsis}}
.why{{color:#b45309;font-size:11px;max-width:190px;line-height:1.4}}
.lk a{{display:inline-block;padding:3px 8px;border-radius:4px;text-decoration:none;font-size:11px;font-weight:600}}
.lk .jd{{background:#e4393c;color:#fff}}
.lk .pc{{background:#e8f0fe;color:#1a56db}}
.lk .none{{color:#cbd5e1;font-size:11px}}
.inp{{padding:4px 6px;border:1px solid #d5dce6;border-radius:4px;font:12px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-name{{min-width:110px}}
.f-price{{min-width:56px;text-align:right}}
.f-spec{{min-width:105px}}
.f-note{{min-width:86px;color:#475569}}
#out{{width:100%;height:150px;margin-top:12px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12px/1.6 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>机型核对</h1>
<div class="sub">
共 <b>{len(rows_data)}</b> 台（游戏本 {len(bycat.get('gaming',[]))} · 轻薄本 {len(bycat.get('thin',[]))} · 其他 {len(rows_data)-len(bycat.get('gaming',[]))-len(bycat.get('thin',[]))}）。<br>
<span style="background:#fff7f7;padding:2px 7px;border-radius:4px;color:#b91c1c;font-weight:600">红底 {n_sus} 台有疑问，已排最前</span>　其余正常，也可顺手扫一眼。<br>
点 <span style="background:#e4393c;color:#fff;padding:1px 6px;border-radius:3px;font-size:11px;font-weight:600">京东↗</span> 打开商品页（已转移动版，桌面能开）。四列可填，留空保持原样。
</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0</span>
  <span id="saved"></span>
  <div class="filters">
    <button data-f="all" class="on">全部</button>
    <button data-f="sus">只看有疑问</button>
    <button data-f="game">游戏本</button>
    <button data-f="thin">轻薄本</button>
  </div>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>名称</th><th>价格</th><th>规格</th><th>芯片</th>
  <th>疑点</th><th>链接</th><th>正确名称</th><th>实价</th><th>规格</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'laptop_check_v2';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');
function rowData(tr) {{
  const o = {{}};
  const n = tr.querySelector('.f-name'), p = tr.querySelector('.f-price');
  const s = tr.querySelector('.f-spec'), m = tr.querySelector('.f-note');
  if (n && n.value.trim()) o.n = n.value.trim();
  if (p && p.value.trim()) o.p = p.value.trim();
  if (s && s.value.trim()) o.s = s.value.trim();
  if (m && m.value.trim()) o.m = m.value.trim();
  return Object.keys(o).length ? o : null;
}}
let t = null;
function save() {{
  const data = {{}}; let n = 0;
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = rowData(tr);
    if (o) {{ data[tr.dataset.id] = o; n++; tr.classList.add('done'); }}
    else if (!tr.classList.contains('hard')) tr.classList.remove('done');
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
    if (o.n) tr.querySelector('.f-name').value = o.n;
    if (o.p) tr.querySelector('.f-price').value = o.p;
    if (o.s) tr.querySelector('.f-spec').value = o.s;
    if (o.m) tr.querySelector('.f-note').value = o.m;
    tr.classList.add('done'); n++;
  }});
  if (n) {{ cntEl.textContent = '已填 ' + n; savedEl.textContent = '✓ 已恢复'; }}
}}
document.querySelectorAll('.inp').forEach(el => {{
  ['input','change','blur','keyup'].forEach(ev => el.addEventListener(ev, save));
  el.addEventListener('paste', () => setTimeout(save, 40));
}});
document.querySelectorAll('.filters button').forEach(b => {{
  b.onclick = () => {{
    document.querySelectorAll('.filters button').forEach(x => x.classList.remove('on'));
    b.classList.add('on');
    const f = b.dataset.f;
    document.querySelectorAll('tbody tr').forEach(tr => {{
      let show = true;
      if (f === 'sus') show = tr.classList.contains('hard');
      else if (f === 'game') show = tr.querySelector('.cat').textContent.includes('游戏');
      else if (f === 'thin') show = tr.querySelector('.cat').textContent.includes('轻薄');
      tr.style.display = show ? '' : 'none';
    }});
  }};
}});
document.getElementById('gen').onclick = () => {{
  const lines = [];
  document.querySelectorAll('tbody tr').forEach(tr => {{
    const o = rowData(tr); if (!o) return;
    const parts = [tr.dataset.id];
    if (o.n) parts.push('名称=' + o.n);
    if (o.p) parts.push('价=' + o.p);
    if (o.s) parts.push('规格=' + o.s);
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

open(r"E:\电脑涨价分析\docs\机型核对.html", "w",
     encoding="utf-8", newline="\n").write(html)
print("已生成：docs/机型核对.html（%d 台，%d 台有疑问）"
      % (len(rows_data), n_sus))
print()
print("有疑问的 %d 台：" % n_sus)
for r in rows_data:
    if r["hard"]:
        print("  %s [%-4s] %-34s ¥%-8.0f" % (r["sid"], r["cat"], r["name"][:32], r["price"]))
        print("       %s" % r["why"][:86])
