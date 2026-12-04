# -*- coding: utf-8 -*-
"""生成「一键导出」书签脚本 —— 不动你的页面，只读取。

## 用法（绝对不丢数据）

① 在 Firefox 里切到你的价格录入面板页面（别关！）
② 按 F12 打开开发者工具
③ 切到「控制台 Console」标签
④ 粘贴下面这段代码，回车
⑤ 它会把所有已填内容打印出来，并复制到剪贴板
⑥ 粘贴给我

## 为什么安全

这段代码只做两件事：
  · document.querySelectorAll('.inp') 读输入框的值
  · 打印 + 复制
它**不修改任何输入框**，不碰 localStorage，不刷新页面。

## 如果 F12 不习惯

还有更简单的办法：直接告诉我「打印出来的内容」是什么样子，
或者截图给我看，我按截图里的数字改。
"""
import io
import sys

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT = """(() => {
  const rows = document.querySelectorAll('tbody tr');
  const lines = [];
  let n = 0;
  rows.forEach(tr => {
    const sid = tr.dataset.id;
    const ins = [...tr.querySelectorAll('.inp')];
    if (ins.length === 1) {
      const v = ins[0].value.trim();
      if (v) { lines.push(sid + '=' + v); n++; }
    } else {
      const s = ins.find(i => i.dataset.t === '散片');
      const b = ins.find(i => i.dataset.t === '盒装');
      const sv = s ? s.value.trim() : '';
      const bv = b ? b.value.trim() : '';
      if (sv || bv) {
        const parts = [];
        if (sv) parts.push('散片' + sv);
        if (bv) parts.push('盒装' + bv);
        lines.push(sid + '=' + parts.join('/'));
        n++;
      }
    }
  });
  const text = lines.join('\\n');
  console.log('=== 共 ' + n + ' 条 ===');
  console.log(text);
  // 复制到剪贴板
  const ta = document.createElement('textarea');
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  document.execCommand('copy');
  ta.remove();
  alert('已复制 ' + n + ' 条到剪贴板！直接 Ctrl+V 粘贴给助手');
  return text;
})();"""

OUT = r"E:\电脑涨价分析\docs\导出脚本.txt"
io.open(OUT, "w", encoding="utf-8", newline="\n").write(
    "把下面整段代码复制到 Firefox 控制台（F12）里回车：\n\n" + SCRIPT)

print("已生成：%s" % OUT)
print()
print("=" * 70)
print("操作步骤")
print("=" * 70)
print("""
① 切到你的价格录入面板页面（别关、别刷新）
② 按 F12
③ 点「控制台 / Console」标签
④ 把 docs/导出脚本.txt 里的代码整段复制进去
⑤ 回车
⑥ 会弹窗说「已复制 N 条到剪贴板」
⑦ Ctrl+V 粘贴给我

这段代码只读取输入框的值，不修改任何东西，安全。
""")
