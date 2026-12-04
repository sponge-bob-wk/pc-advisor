# -*- coding: utf-8 -*-
"""修复核对表里「京东链接点不开」的问题。

## 原因

京东防盗链：桌面浏览器未登录直接访问 item.jd.com → 跳首页。
换成移动端地址 item.m.jd.com 就能正常打开。

## 修法

每个链接改成两个：
  · 「京东 ↗」  → item.m.jd.com/product/ID.html （移动版，能打开）
  · 「ZOL ↗」   → ZOL 参数页（一定能打开，看规格）

## 同时保留原链接

万一移动版以后也拦，还有个 ZOL 兜底。
"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

# 10 条数据（从待核对12条.html 提取）
ROW_DATA = [
    ("#001", "内存", "金士顿FURY Beast 超级野兽 EXPO DDR5 6000 C30 16GB×2",
     4029, "32G", "单价 ¥126/GB，同容量中位 2.2 倍", "10051267618440",
     "detail.zol.com.cn/memory/index1416323.shtml"),
    ("#002", "内存", "威刚XPG 龙耀 D500G 套装灯条 DDR5 6000 C28 32GB(16GB×2)",
     4199, "32G", "单价 ¥131/GB，同容量中位 2.3 倍", "10095333698861",
     "detail.zol.com.cn/memory/index1984422.shtml"),
    ("#003", "内存", "威刚XPG 威龙 D300 DDR5 6000 C36 16GB 白色",
     2099, "16G", "单价 ¥131/GB，同容量中位 2.1 倍", "10096653994348",
     "detail.zol.com.cn/memory/index1982101.shtml"),
    ("#004", "内存", "金士顿 DDR5 5600 16GB 笔记本内存（SoDIMM 单条）",
     2579, "16G", "单价 ¥161/GB，同容量中位 2.6 倍；笔记本内存不该在台式机库",
     "100080925526", "detail.zol.com.cn/memory/index1945155.shtml"),
    ("#005", "内存", "芝奇幻锋戟 DDR5 6800 C34 32GB(16GB×2) 黯雾黑",
     4708.85, "32G", "单价 ¥147/GB，同容量中位 2.6 倍", "100044083049",
     "detail.zol.com.cn/memory/index2130169.shtml"),
    ("#006", "内存", "新乐士屠龙勇士 RGB DDR5 6000 C28 32GB(16GB×2)",
     4139, "32G", "单价 ¥129/GB，同容量中位 2.3 倍", "100431397224",
     "detail.zol.com.cn/memory/index2182549.shtml"),
    ("#007", "内存", "铭瑄瑷雪 DDR4 3200 32GB(16GB×2) 双平台兼容",
     1799, "32G", "单价 ¥56/GB，同容量中位 1.5 倍", "10171904963299",
     "detail.zol.com.cn/memory/index2181477.shtml"),
    ("#008", "固态", "希捷酷鱼 SATA3 SSD 256GB", 699, "256G",
     "单价 ¥2.73/GB，同容量中位 1.8 倍", "10128434353346",
     "detail.zol.com.cn/solid_state_drive/index2001815.shtml"),
    ("#009", "固态", "朗科G901 SATA 固态硬盘 1TB", 2100, "1024G",
     "单价 ¥2.05/GB，同容量中位 1.8 倍", "10229375975029",
     "detail.zol.com.cn/solid_state_drive/index2113592.shtml"),
    ("#010", "机箱", "华硕ROG GR801 幻世神 曲面豪华版 黑（含灯板）",
     2349, "—", "价格为同品类中位 7 倍（顶级机箱，可能正常）", "10214676873260",
     "detail.zol.com.cn/case/index2183973.shtml"),
    ("#011", "散热", "华硕 ROG 龙王四代 360 水冷 AMD联名版",
     2694, "—", "价格为同品类中位 11 倍（顶级水冷，可能正常）；链接为多型号汇总页",
     "10229491453474", "detail.zol.com.cn/cooling_product/index2179071.shtml"),
]

rows = []
for sid, cat, nm, price, cap, why, jdid, zolpath in ROW_DATA:
    nm_safe = nm.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    m_url = "https://item.m.jd.com/product/%s.html" % jdid
    d_url = "https://item.jd.com/%s.html" % jdid
    z_url = "https://" + zolpath
    rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{cat}</td>
  <td class="nm" title="{nm_safe}">{nm_safe}</td>
  <td class="num">{price:.2f}</td>
  <td class="cap">{cap}</td>
  <td class="why">{why}</td>
  <td class="lk">
    <a href="{m_url}" target="_blank" rel="noopener" class="jd">京东↗</a>
    <a href="{d_url}" target="_blank" rel="noopener" class="pc">PC版</a>
    <a href="{z_url}" target="_blank" rel="noopener" class="zl">ZOL↗</a>
  </td>
  <td><input type="text" class="inp f-name" placeholder="正确名称"></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>待核对 · 10 条</title>
<style>
*{{box-sizing:border-box}}
body{{font:13.5px/1.6 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:18px;background:#f4f6f9;color:#1f2937}}
h1{{font-size:19px;margin:0 0 5px}}
.sub{{color:#64748b;font-size:12.5px;line-height:1.9;margin-bottom:12px}}
.sub b{{color:#dc2626}}
.note{{background:#fffbeb;border-left:4px solid #f59e0b;padding:10px 14px;border-radius:6px;
      font-size:12.5px;line-height:1.8;margin-bottom:12px}}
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
.nm{{max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600;font-size:12.5px}}
.cap{{color:#64748b;font-size:11px;white-space:nowrap}}
.why{{color:#b45309;font-size:11px;max-width:210px;line-height:1.45}}
.lk{{white-space:nowrap}}
.lk a{{display:inline-block;padding:3px 8px;border-radius:4px;text-decoration:none;
      font-size:11px;font-weight:600;margin-right:3px}}
.lk .jd{{background:#e4393c;color:#fff}}
.lk .pc{{background:#f1f3f6;color:#8b98a9}}
.lk .zl{{background:#e8f0fe;color:#1a56db}}
.lk a:hover{{opacity:.82}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-name{{min-width:120px}}
.f-price{{min-width:66px;text-align:right}}
.f-note{{min-width:95px;color:#475569}}
#out{{width:100%;height:140px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>待核对 · 10 条</h1>

<div class="note">
<b>链接已修复。</b>之前的京东链接点开跳首页，是京东防盗链（桌面未登录访问会重定向）。<br>
现在每行三个链接：<span style="color:#e4393c;font-weight:700">京东</span> = 移动版地址（能正常打开）·
<span style="color:#1a56db;font-weight:700">ZOL</span> = 参数页（一定打开）· <span style="color:#8b98a9">PC版</span> = 原链接。
</div>

<div class="sub">
共 <b>10</b> 条。只填有问题的格，留空即保持原样。每次输入自动保存，填完点「生成文本」发我。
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
  <th>为什么可疑</th><th>链接</th><th>正确名称</th><th>实价</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = 'todo10_fixed_v2';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');
function rowData(tr) {{
  const o = {{}};
  const n = tr.querySelector('.f-name'), p = tr.querySelector('.f-price');
  const m = tr.querySelector('.f-note');
  if (n && n.value.trim()) o.n = n.value.trim();
  if (p && p.value.trim()) o.p = p.value.trim();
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
print("已重新生成：docs/待核对12条.html")
print()
print("每个链接提供三个入口：")
for sid, cat, nm, price, cap, why, jdid, zol in ROW_DATA:
    print("  %s %-30s" % (sid, nm[:28]))
    print("       京东: https://item.m.jd.com/product/%s.html" % jdid)
    print("       ZOL : https://%s" % zol)
