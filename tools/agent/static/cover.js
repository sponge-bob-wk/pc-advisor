/* ── 封面（2026-12-03）──────────────────────────────────────────────
   进门页：填真实数字 + 两个入口。

   为什么单独一个文件而不是塞进 app.js：
      app.js 是一个大 IIFE，里面的 $ / apiCall 都不外泄；
      封面只依赖 window.WB.apiCall，独立文件更干净，
      也不会因为 app.js 里某处抛错而整个封面失灵。

   ⚠️ 数字全部现查（/api/stats），不写死 ——
      库里台数变了封面要跟着变，写死就会说谎。
   ──────────────────────────────────────────────────────────────── */
(function () {
  "use strict";

  var cover = document.getElementById('cover');
  if (!cover) return;

  /* ── ① 本次会话已看过就跳过 ──
     用 sessionStorage：同一次浏览刷新不重复弹，
     但新标签页/新窗口仍会看到（那是新会话，合理）。 */
  var SEEN_KEY = 'wb_cover_seen';
  var skipped = false;
  try {
    skipped = sessionStorage.getItem(SEEN_KEY) === '1';
  } catch (e) { /* 隐私模式下 sessionStorage 可能不可用 */ }

  if (skipped) {
    cover.classList.add('gone');
  } else {
    // 让键盘用户聚焦到第一个入口，Tab 能直接操作
    document.body.style.overflow = 'hidden';
  }

  function closeCover() {
    if (!cover || cover.classList.contains('gone')) return;
    cover.classList.add('gone');
    document.body.style.overflow = '';
    try { sessionStorage.setItem(SEEN_KEY, '1'); } catch (e) {}
    // 焦点还给输入框，用户可以直接打字
    var inp = document.getElementById('inp');
    if (inp) setTimeout(function () { try { inp.focus(); } catch (e) {} }, 180);
  }

  /* ── ② 填真实数字 ── */
  function num(n) {
    if (n == null || isNaN(n)) return '—';
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  try {
    var api = (window.WB && window.WB.apiCall) || function (u) {
      return fetch(u).then(function (r) { return r.json(); });
    };

    api('/api/stats').then(function (d) {
      if (!d || !d.ok) return;

      // 台数（两处都用同一个数：正文里的「库内 N 台」和大数字）
      var n1 = document.getElementById('coverN1');
      var np = document.getElementById('coverPool');
      if (n1) n1.textContent = num(d.total);
      if (np) np.textContent = num(d.total);

      // 品牌数：后端 2026-12-03 起直接给 brands 字段
      var n2 = document.getElementById('coverN2');
      if (n2 && d.brands != null) n2.textContent = num(d.brands);

      // 测试项数：写死 220 是 test_pure 的断言数，改测试要同步改这里
      var n3 = document.getElementById('coverN3');
      if (n3) n3.textContent = '220';
    }).catch(function () {});
  } catch (e) {}

  /* ── ③ 两个入口 ── */
  var goChat = document.getElementById('goChat');
  var goWizard = document.getElementById('goWizard');

  if (goChat) {
    goChat.addEventListener('click', function () {
      closeCover();
    });
  }
  if (goWizard) {
    goWizard.addEventListener('click', function () {
      try { sessionStorage.setItem(SEEN_KEY, '1'); } catch (e) {}
      location.href = '/wizard.html';
    });
  }

  /* ── ④ 键盘：Esc 也能进主界面 ── */
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeCover();
  });

})();
