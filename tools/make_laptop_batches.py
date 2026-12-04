# -*- coding: utf-8 -*-
"""机型分批核对：按问题严重程度排序，一次只看一批。

用户说：「这么多我怎么看得完，有个先后顺序先列举问题最大的，一批一批」

## 严重程度分级

P0 必改（影响推荐正确性）
  · 名称缺型号 → 用户不知道是什么机器
  · 缺芯片 → 无法判断性能
  · 缺价格 → 无法参与推荐

P1 建议改（可能误导用户）
  · 同型号同配置价差 1.5 倍以上 → 有一个价格是错的
  · 名字容量与 spec 矛盾
  · 价格明显离谱（<800 或 >100000）

P2 可选（大概率正常）
  · 价格高于品类中位 5 倍（旗舰/信创机型本来就贵）

## 本批输出

只输出 P0 + P1，P2 单独放最后一批。
"""
import json
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"E:\电脑涨价分析\tools\agent")
import core

offers = core.merged_offers()
CATCN = {"gaming": "游戏本", "game": "游戏本", "thin": "轻薄本",
         "upgrade": "升级件", "desktop": "台式整机"}

P0, P1, P2 = [], [], []


def add(lst, o, reason):
    lst.append((o, reason))


for o in offers:
    nm = str(o.get("name") or "").strip()
    spec = str(o.get("spec") or "")
    p = o.get("price") or 0
    chip = str(o.get("chip") or "").strip()
    cat = o.get("cat")

    # ══ P0：必改 ══
    # 名称缺型号
    if len(nm) < 7 and not re.search(r"\d", nm):
        add(P0, o, "名称只有「%s」，缺具体型号" % nm)
        continue
    # 缺芯片
    if not chip:
        add(P0, o, "缺芯片型号，无法判断性能")
        continue
    # 缺价格
    if not p:
        add(P0, o, "缺价格")
        continue

    # ══ P1：建议改 ══
    if p < 800:
        add(P1, o, "价格 ¥%d 异常低" % p)
        continue
    if p > 100000:
        add(P1, o, "价格 ¥%d 异常高" % p)
        continue

    # 名字容量 vs spec
    m = re.search(r"(\d+)\s*G\s*\+", spec)
    if m:
        spec_mem = int(m.group(1))
        # 🔴 名字里的 XXG 可能是固态容量（512G/1T），要排除
        #    只取「内存」语境下的数字，或排除 256/512/1024 这些常见固态容量
        SSD_CAPS = {128, 256, 512, 1024, 2048, 4096}
        nm_mems = [int(x) for x in re.findall(r"(\d+)\s*G(?![a-zA-Z])", nm)
                   if int(x) not in (13, 14, 15, 16, 17, 18)
                   and int(x) not in SSD_CAPS]
        if nm_mems and spec_mem not in nm_mems:
            add(P1, o, "名称内存 %sG 与规格 %dG 不符"
                % (nm_mems, spec_mem))
            continue

# 同型号同配置价差 → P1
def mkname(o):
    s = re.sub(r"[（(][^）)]*[）)]", "", str(o.get("name") or ""))
    s = re.sub(r"[/\d]+\s*[GT]/?", "", s)
    return re.sub(r"\s+", "", s)


grp = defaultdict(list)
for o in offers:
    if o.get("cat") == "upgrade":
        continue
    grp[(mkname(o), str(o.get("spec") or ""))].append(o)

already = {id(o) for o, _ in P0 + P1}
for (k, sp), xs in grp.items():
    ps = [x.get("price") or 0 for x in xs if x.get("price")]
    if len(xs) >= 2 and ps:
        lo, hi = min(ps), max(ps)
        if lo > 0 and hi / lo >= 1.5:
            for o in xs:
                if id(o) in already:
                    continue
                add(P1, o, "同型号同配置，价格差 %.1f 倍（¥%.0f~¥%.0f 有一个是错的）"
                    % (hi / lo, lo, hi))

# ══ P2：可选 ══
already2 = {id(o) for o, _ in P0 + P1}
for cat, xs in defaultdict(list, {c: [x for x in offers if x.get("cat") == c]
                                  for c in ("gaming", "thin")}).items():
    ps = sorted(x.get("price") or 0 for x in xs if x.get("price"))
    if not ps:
        continue
    med = ps[len(ps) // 2]
    for o in xs:
        if id(o) in already2:
            continue
        p = o.get("price") or 0
        if p > med * 5:
            add(P2, o, "价格为同品类中位 %.0f 倍（旗舰机型，可能正常）" % (p / med))

print("P0 必改 %d 台" % len(P0))
print("P1 建议改 %d 台" % len(P1))
print("P2 可选 %d 台" % len(P2))
print()

# ── 生成第一批 HTML ──
def build(batch, title, fname):
    rows = []
    for i, (o, why) in enumerate(batch, 1):
        sid = "M%02d" % i
        nm = (o.get("name") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        sp = str(o.get("spec") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        url = str(o.get("url") or "")
        m = re.search(r"item\.jd\.com/(\d+)\.html", url)
        murl = "https://item.m.jd.com/product/%s.html" % m.group(1) if m else ""
        link = ('<a href="%s" target="_blank" rel="noopener" class="jd">京东↗</a>' % murl
                if murl else '<span class="none">无链接</span>')
        rows.append(f'''<tr data-id="{sid}">
  <td class="sid">{sid}</td>
  <td class="cat">{CATCN.get(o.get('cat'), o.get('cat'))}</td>
  <td class="nm" title="{nm}">{nm}</td>
  <td class="num">{o.get('price') or 0:.0f}</td>
  <td class="spec" title="{sp}">{sp}</td>
  <td class="chip">{o.get('chip') or '—'}</td>
  <td class="why">{why}</td>
  <td class="lk">{link}</td>
  <td><input type="text" class="inp f-name" placeholder="正确名称"></td>
  <td><input type="text" class="inp f-price" placeholder="实价"></td>
  <td><input type="text" class="inp f-spec" placeholder="规格"></td>
  <td><input type="text" class="inp f-note" placeholder="备注"></td>
</tr>''')

    html = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{title}</title>
<style>
*{{box-sizing:border-box}}
body{{font:13.5px/1.6 -apple-system,"Microsoft YaHei",sans-serif;margin:0;padding:18px;background:#f4f6f9;color:#1f2937}}
h1{{font-size:19px;margin:0 0 5px}}
.sub{{color:#64748b;font-size:12.5px;line-height:1.85;margin-bottom:12px}}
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
td{{padding:8px 7px;border-bottom:1px solid #f0f2f5;vertical-align:middle}}
tr:hover td{{background:#fafcff}}
tr.done td{{background:#f0fdf4}}
.sid{{font-family:ui-monospace,Consolas,monospace;color:#2563eb;font-weight:700;font-size:12px;white-space:nowrap}}
.cat{{color:#7b8794;font-size:11px;white-space:nowrap}}
.nm{{max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}}
.num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}}
.spec{{color:#64748b;font-size:11px;max-width:170px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.chip{{color:#7b8794;font-size:11px;white-space:nowrap;max-width:95px;overflow:hidden;text-overflow:ellipsis}}
.why{{color:#b91c1c;font-size:11.5px;max-width:220px;line-height:1.45;font-weight:500}}
.lk a{{display:inline-block;padding:3px 9px;border-radius:4px;text-decoration:none;font-size:11px;font-weight:600}}
.lk .jd{{background:#e4393c;color:#fff}}
.lk .none{{color:#cbd5e1}}
.inp{{padding:5px 7px;border:1px solid #d5dce6;border-radius:5px;font:12.5px inherit;width:100%}}
.inp:focus{{outline:2px solid #93c5fd;border-color:#3b82f6;background:#f0f9ff}}
.f-name{{min-width:118px}}
.f-price{{min-width:60px;text-align:right}}
.f-spec{{min-width:108px}}
.f-note{{min-width:90px;color:#475569}}
#out{{width:100%;height:150px;margin-top:14px;padding:11px;border:1px solid #d5dce6;border-radius:7px;
     font:12.5px/1.65 ui-monospace,Consolas,monospace;display:none;background:#fbfcfd}}
</style></head><body>

<h1>{title}</h1>
<div class="sub">{sub_desc}</div>

<div class="bar">
  <button id="gen">生成文本</button>
  <button id="clr">清空</button>
  <span id="cnt">已填 0</span>
  <span id="saved"></span>
</div>

<table>
<thead><tr>
  <th>序号</th><th>品类</th><th>名称（当前）</th><th>价格</th><th>规格</th><th>芯片</th>
  <th>问题</th><th>链接</th><th>正确名称</th><th>实价</th><th>规格</th><th>备注</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody></table>

<textarea id="out" readonly placeholder="点「生成文本」后显示并自动复制"></textarea>

<script>
const KEY = '{fname}_v1';
const out = document.getElementById('out');
const cntEl = document.getElementById('cnt');
const savedEl = document.getElementById('saved');
function rowData(tr) {{
  const o = {{}};
  ['f-name','f-price','f-spec','f-note'].forEach((c,i) => {{
    const el = tr.querySelector('.' + c);
    if (el && el.value.trim()) o[['n','p','s','m'][i]] = el.value.trim();
  }});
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
  cntEl.textContent = '已填 ' + n;
  savedEl.textContent = '✓ 已保存 ' + new Date().toLocaleTimeString('zh-CN',{{hour12:false}});
  savedEl.style.color = '#059669';
  clearTimeout(t); t = setTimeout(() => savedEl.style.color = '#9ca3af', 1600);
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
    open(r"E:\电脑涨价分析\docs\%s.html" % fname, "w",
         encoding="utf-8", newline="\n").write(html)
    return fname


sub_desc = f"""<b>第 1 批：必改项（P0）</b>　共 <b>{len(P0)}</b> 台<br>
这些都是「不补就没法用」的问题：名称缺型号、缺芯片、缺价格。<br>
点 <span style="background:#e4393c;color:#fff;padding:1px 6px;border-radius:3px;font-size:11px;font-weight:600">京东↗</span> 看商品页，填四列，留空即保持原样。"""
build(P0, "机型核对 · 第1批（必改 %d 台）" % len(P0), "机型_批次1_必改")

print("=" * 80)
print("第 1 批：必改（%d 台）" % len(P0))
print("=" * 80)
for i, (o, why) in enumerate(P0, 1):
    print("  M%02d [%-4s] %-32s ¥%-8.0f" % (i, CATCN.get(o.get("cat"), ""),
                                            (o.get("name") or "")[:30], o.get("price") or 0))
    print("       %s" % why)

print()
print("=" * 80)
print("第 2 批：建议改（%d 台）" % len(P1))
print("=" * 80)
for i, (o, why) in enumerate(P1, 1):
    print("  M%02d [%-4s] %-32s ¥%-8.0f" % (i, CATCN.get(o.get("cat"), ""),
                                            (o.get("name") or "")[:30], o.get("price") or 0))
    print("       %s" % why[:80])
