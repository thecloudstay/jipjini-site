/* 단지를 고른 다음 걸음 (2026-12-30 대표 「아파트만 나오고 다음 스텝이 없다」)
   아파트 조회 → 우리 집 도면 바꿔 보기 → 예상 금액 → 견적 의뢰. 고른 단지·평형을 도구와 의뢰서 주소에 그대로 넘긴다.
   그림·금액 셈은 first.js(JJFirst)와 같은 것을 쓴다. */
(function () {
  var box = document.getElementById('gon'); if (!box) return;
  var N = 0, esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  function ev(n, o) { try { if (typeof gtag === 'function') gtag('event', n, o || {}); } catch (e) {} }
  function link(p, r, t) { return p + '?apt=' + encodeURIComponent(r[0]) + '&n=' + encodeURIComponent(r[1]) + (t ? '&t=' + encodeURIComponent(t) : ''); }
  function steps(at) { return '<ol class="gns">' + ['단지 고르기', '도면 바꿔 보기', '예상 금액', '견적 받기'].map(function (s, i) { return '<li class="' + (i < at ? 'done' : i === at ? 'now' : '') + '"' + (i === at ? ' aria-current="step"' : '') + '><i>' + (i + 1) + '</i>' + s + '</li>'; }).join('') + '</ol>'; }
  function none(r, why) {
    box.innerHTML = steps(3) + '<div class="gnb one"><div><h3>' + esc(r[1]) + '</h3><p class="gnp">' + why + '</p><div class="gna"><a class="pri" data-k="req" href="' + link('req/', r) + '">이 집으로 무료 견적 받기<small>24시간 안에 견적서</small></a><a data-k="cad" href="cad.html">평면도 올려서 해 보기<small>그림이 있으면 바로</small></a></div></div></div>';
  }
  function show(r, want) {
    var my = ++N; if (!r) { box.hidden = true; box.innerHTML = ''; return; }
    box.hidden = false;
    if (!r[6]) return none(r, '이 단지 도면은 준비하고 있습니다. 평형만 알려 주시면 견적서를 보내 드립니다.');
    box.innerHTML = steps(1) + '<p class="gnp" role="status">우리 집 도면을 불러오고 있습니다.</p>';
    JJPlans.view(r[0], want ? { name: want } : { near: 84 }).then(function (d) { if (my === N) draw(r, d, d.i, d.plan, my); })
      .catch(function (e) { if (my === N) none(r, esc(JJPlans.why(e)) + ' 견적은 바로 신청하실 수 있습니다.'); });
  }
  function draw(r, d, i, plan, my) {
    var L = d['평형'], t = L[i], nm = t['이름'];
    box.innerHTML = steps(1) + '<div class="gnb"><a class="gnv" data-k="cad" href="' + link('cad.html', r, nm) + '" aria-label="' + esc(r[1] + ' ' + nm) + ' 도면 열기">' + JJFirst.svg(plan) + '</a><div>'
      + '<h3>' + esc(r[1]) + '</h3>'
      + (L.length > 1 ? '<label class="gnt">평형<select>' + L.map(function (x, k) { var y = JJUnit.py(x); return '<option value="' + k + '"' + (k === i ? ' selected' : '') + '>' + esc(x['이름']) + ' · 전용 ' + JJUnit.area(x) + '㎡' + (y ? ' · 약 ' + y + '평' : '') + '</option>'; }).join('') + '</select></label>' : '<p class="gnp">평형 ' + esc(nm) + ' · 전용 ' + JJUnit.area(t) + '㎡</p>')
      + '<p class="gnm"><span>올수리 예상 공사비</span><b>&nbsp;</b><small>샷시·필름·베란다 제외, 부가세 별도. 실측 뒤 확정합니다.</small></p>'
      + '<div class="gna"><a class="pri" data-k="cad" href="' + link('cad.html', r, nm) + '">우리 집 도면에서 바꿔 보기<small>공사를 켜고 끄면 물량이 나옵니다</small></a><a data-k="req" href="' + link('req/', r, nm) + '">바로 무료 견적 받기<small>24시간 안에 견적서</small></a></div>'
      + '<p class="gnp s">도면에서 고른 공사는 「견적 의뢰」를 누르면 의뢰서에 함께 담깁니다.</p></div></div>';
    JJFirst.price(t, r[0]).then(function (v) { var b = box.querySelector('.gnm b'); if (my === N && b) { if (v) b.textContent = '약 ' + v; else box.querySelector('.gnm').hidden = true; } });
    var s = box.querySelector('select'); if (s) s.addEventListener('change', function () { var k = +s.value, m2 = ++N; ev('home_next_type', { apt: r[0] });
      JJPlans.view(r[0], { i: k }).then(function (e2) { if (m2 === N) { draw(r, d, k, e2.plan, m2); var q = box.querySelector('select'); if (q) q.focus(); } }).catch(function (e) { if (m2 === N) none(r, esc(JJPlans.why(e)) + ' 견적은 바로 신청하실 수 있습니다.'); }); });
  }
  box.addEventListener('click', function (e) { var a = e.target.closest('a[data-k]'); if (a) ev('home_next_' + a.getAttribute('data-k')); });
  // 지난번 고른 단지는 그 칸이 보일 때만 불러온다(도면 자료를 괜히 받지 않게)
  function later(r) { if (!('IntersectionObserver' in window)) return show(r); box.hidden = false; box.innerHTML = steps(1); var my = ++N; new IntersectionObserver(function (es, io) { if (es.some(function (x) { return x.isIntersecting; })) { io.disconnect(); if (my === N) show(r); } }).observe(box); }
  window.JJNext = { show: show, later: later };
})();
