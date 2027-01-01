/* 첫 화면 「우리 집 공사비 30초」 (2026-11-16) — 양식은 first.css. 스크립트 꼬리표 data-base 로 사이트 뿌리까지의 길을, data-page 로 쪽 이름을 준다.
   금액: data/std/NN.json 평형별 올수리 금액(견적서와 같은 셈, tools/std_apt.js). 아직 없는 평형만 data/repair-prices.json 공종별 평당 금액 × 공급 평수. 턴키 추정 = 집지니 ÷ 0.7 */
(function () {
  var $ = function (id) { return document.getElementById('f1-' + id); };
  var SC = document.currentScript, BASE = (SC && SC.getAttribute('data-base')) || '', PG = (SC && SC.getAttribute('data-page')) || 'home';
  // 단계별 계측(구글 애널리틱스 이벤트): 찾기 입력 → 단지 고름 → 공종 켜고 끔 → 직접/맡기기 누름. 같은 단계는 한 번 방문에 한 번만 센다(단지 고름·누름은 매번)
  var SENT = {};
  function ev(name, once, extra) { try { if (once && SENT[name]) return; SENT[name] = 1; var o = { page_kind: PG }; if (extra) for (var k in extra) o[k] = extra[k]; if (typeof gtag === 'function') gtag('event', name, o); } catch (e) {} }
  var LIST = [], PR = null, CUR = null, WANT = 0, TI = 0, OFF = { '샷시': 1, '베란다': 1, '필름': 1 }, SEL = -1, HIT = [];
  var ORDER = ['철거·준비', '샷시', '설비', '전기·조명', '목공', '욕실·타일', '도장', '필름', '도배', '바닥', '주방', '문·현관', '베란다'];
  var man = function (w) { var m = Math.round(w / 10000); return m >= 10000 ? Math.floor(m / 10000) + '억 ' + (m % 10000 ? (m % 10000).toLocaleString('ko-KR') + '만 원' : '원') : m.toLocaleString('ko-KR') + '만 원'; };
  var esc = function (t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var FILL = { '거실': '#F6F7F4', '방': '#FFFFFF', '주방': '#F6F7F4', '욕실': '#EAF2E6', '발코니': '#EEF0EB', '현관': '#EEF0EB' };

  // 공급 넓이: 평형 이름 앞 숫자(공급 ㎡)가 전용보다 조금 큰 값이면 그대로, 아니면 전용 × 1.32 로 어림
  function supply(t) { var n = parseFloat(String(t['이름']).replace(/[^0-9.].*$/, '')), e = Number(t['전용']) || 0; return (n && e && n > e && n < e * 1.7) ? n : (e ? e * 1.32 : n || 0); }

  function planSvg(p) {
    var g = p['그림'] || {}, f = g['틀'], x0 = f ? f[0] - 12 : 0, y0 = f ? f[1] - 12 : 0, w = f ? f[2] - f[0] + 24 : p.W, h = f ? f[3] - f[1] + 24 : p.H, s = [];
    s.push('<svg viewBox="' + [x0, y0, w, h].join(' ') + '" role="img" aria-label="평면도">');
    (p.rooms || []).forEach(function (r) { s.push('<polygon points="' + r.pts.map(function (q) { return q.join(','); }).join(' ') + '" fill="' + (FILL[r.kind] || '#FFFFFF') + '" stroke="#DCDFD8" stroke-width="1"/>'); });
    if (g['벽']) s.push('<path d="' + g['벽'] + '" fill="#1C1F1B" fill-rule="' + (g['벽채움'] || 'nonzero') + '"/>');
    (g['샷시'] || []).forEach(function (a) { s.push('<rect x="' + Math.min(a[1], a[3]) + '" y="' + Math.min(a[2], a[4]) + '" width="' + Math.abs(a[3] - a[1]) + '" height="' + Math.abs(a[4] - a[2]) + '" fill="#fff" stroke="#6B7067" stroke-width="1.5"/>'); });
    (p.rooms || []).forEach(function (r) {
      if (!(r.area > 3)) return; var sx = 0, sy = 0, n = r.pts.length; r.pts.forEach(function (q) { sx += q[0]; sy += q[1]; });
      var xs = r.pts.map(function (q) { return q[0]; }), ys = r.pts.map(function (q) { return q[1]; }), cx = (Math.min.apply(0, xs) + Math.max.apply(0, xs)) / 2, cy = (Math.min.apply(0, ys) + Math.max.apply(0, ys)) / 2;
      if (n > 4) { cx = sx / n; cy = sy / n; }
      s.push('<text x="' + cx.toFixed(0) + '" y="' + (cy - 3).toFixed(0) + '" text-anchor="middle" font-size="' + (w / 46).toFixed(1) + '" font-weight="600" fill="#1C1F1B">' + esc(r.name) + '</text><text x="' + cx.toFixed(0) + '" y="' + (cy + w / 52 + 2).toFixed(0) + '" text-anchor="middle" font-size="' + (w / 58).toFixed(1) + '" fill="#6B7067">' + r.area.toFixed(1) + '㎡</text>');
    });
    s.push('</svg>'); return JJGate(s.join(''));
  }
  // 견적서와 같은 셈으로 구해 둔 금액 [이름, 올수리, 낮게, 높게]. 없으면 null
  var STDF = {}; function stdOf(code, t) { if (!code) return Promise.resolve(null); var k = String(code).slice(-2); if (!STDF[k]) STDF[k] = fetch(BASE + 'data/std/' + k + '.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { STDF[k] = null; return {}; }); return STDF[k].then(function (j) { var n = String(t['이름']); return (j[code] || []).filter(function (x) { return x && x[0] === n; })[0] || null; }); }
  function drawPlan(p) { $('plan').innerHTML = planSvg(p); }
  // 단지 고르기 다음 걸음(next.js)이 같은 그림·같은 셈을 쓴다 (2026-12-30)
  var okPR, PRJ = new Promise(function (ok) { okPR = ok; });
  window.JJFirst = { svg: planSvg, price: function (t, code) { return Promise.all([PRJ, stdOf(code, t)]).then(function (a) { var P = a[0]; if (a[1]) return man(a[1][1]); var T = P && P.trades, m = 0; if (!T) return ''; ORDER.forEach(function (k) { if (T[k] && k !== '샷시' && k !== '베란다' && k !== '필름') m += T[k].p50 * supply(t) / 3.3058; }); return m ? man(m) : ''; }); } };

  function calc() { if (!CUR || !PR) return; var c = CUR, i = TI; stdOf(c.c, c['평형'][i]).then(function (s) { if (CUR === c && TI === i) paint(s); }); }
  function paint(std) {
    var t = CUR['평형'][TI], py = supply(t) / 3.3058, T = PR.trades, lo = 0, mid = 0, hi = 0, mx = 0;
    ORDER.forEach(function (k) { if (T[k]) mx = Math.max(mx, T[k].p50); });
    var rows = ORDER.filter(function (k) { return T[k]; }).map(function (k) {
      var on = !OFF[k], v = T[k].p50 * py; if (on) { lo += T[k].p25 * py; mid += v; hi += T[k].p75 * py; }
      return '<li class="' + (on ? '' : 'is-off') + '"><label><input type="checkbox" data-k="' + esc(k) + '"' + (on ? ' checked' : '') + '>' + esc(k) + '</label><div class="b"><i style="width:' + (T[k].p50 / mx * 100).toFixed(1) + '%"></i></div><div class="v">' + man(v) + '</div></li>';
    });
    if ($('tl')) $('tl').innerHTML = rows.join('');   // 2026-11-19 첫 화면에서는 공종 목록을 뺐다(대표) — 금액 계산은 그대로
    var all = ORDER.every(function (k) { return !T[k] || !OFF[k]; }), n = ORDER.filter(function (k) { return T[k] && !OFF[k]; }).length;
    var offs = Object.keys(OFF).sort().join(','), base = offs === '베란다,샷시,필름';
    $('clab').textContent = (all ? '올수리(샷시 포함)' : base ? '올수리 기본(샷시·필름·베란다 제외)' : '고른 공사 ' + n + '가지') + ' 예상 공사비 · 공급 ' + Math.round(py) + '평';
    if (std && base) { mid = std[1]; lo = std[2]; hi = std[3]; }
    var turn = mid / 0.7;
    $('cbig').innerHTML = mid ? man(mid).replace(/ ?(만 원|원)$/, '<small>$1</small>') : '공사를 골라 주세요';
    $('crng').textContent = mid ? (t['등급'] ? '실측 뒤 정산 · ' : '') + '낮게 ' + man(lo) + ' ~ 높게 ' + man(hi) : '';
    $('vj').textContent = man(mid); $('vt').textContent = man(turn); $('vs').textContent = man(turn - mid) + ' 적게 듭니다';
  }

  // 고른 집 기억: 고객이 직접 고른 단지만 적는다(예시는 적지 않는다). 공통 머리·꼬리(assets/site/chrome.js)와 같은 열쇠
  var PKEY = 'jj_pick', OKC = /^[A-Za-z0-9_-]{3,20}$/;
  function getPick() { try { var v = JSON.parse(localStorage.getItem(PKEY) || 'null'); return v && OKC.test(v.apt || '') && Date.now() - v.at < 30 * 864e5 ? v : null; } catch (e) { return null; } }
  function setPick(apt, n, t) { try { if (!OKC.test(apt)) return; localStorage.setItem(PKEY, JSON.stringify({ apt: apt, n: String(n || '').slice(0, 60), t: String(t || '').slice(0, 20), at: Date.now() })); } catch (e) {} tell(); }
  function clearPick() { try { localStorage.removeItem(PKEY); } catch (e) {} tell(); }
  function tell() { try { document.dispatchEvent(new CustomEvent('jj-pick')); } catch (e) {} }
  function qs(code, name, t) { return '?apt=' + encodeURIComponent(code) + '&n=' + encodeURIComponent(name) + (t ? '&t=' + encodeURIComponent(t) : ''); }
  function show(code, example, want, quiet) {
    var mine = ++WANT;
    JJPlans.view(code, want ? { name: want } : { near: 84 }).then(function (d) {   // 전용 84㎡에 가장 가까운 평형 그림과 평형 이름들
      if (mine !== WANT) return; CUR = { c: code, ex: !!example, '단지': d['단지'], '평형': d['평형'], '그림': {} }; TI = d.i; CUR['그림'][TI] = d.plan;
      var row = LIST.filter(function (x) { return x[0] === code; })[0] || [];
      $('rtag').hidden = false; $('rtag').textContent = example ? '예시' : '고르신 집'; if ($('clear')) $('clear').hidden = !!example; $('rname').textContent = d['단지']; $('rsub').textContent = [row[2], row[3], row[4] ? row[4] + '년' : ''].filter(Boolean).join(' · ');
      pick(); if (!example && !quiet) $('res').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }).catch(function (e) {
      if (mine !== WANT) return; $('rname').textContent = JJPlans.why(e);
      // 도면을 못 불러와도 고객이 고른 집이면 견적 길은 그 집으로 남긴다
      var row = LIST.filter(function (x) { return x[0] === code; })[0];
      if (!example && row) { CUR = null; $('rtag').hidden = false; $('rtag').textContent = '고르신 집'; if ($('clear')) $('clear').hidden = false; $('a1').href = BASE + 'cad.html'; $('a2').href = BASE + 'req/' + qs(code, row[1], want); setPick(code, row[1], want); }
    });
  }
  function pick() {
    var t = CUR['평형'][TI], p = CUR['그림'][TI], s = t.sum || {}, cur = CUR, ti = TI;
    $('types').innerHTML = CUR['평형'].length > 1 ? CUR['평형'].map(function (x, i) { return '<button type="button" data-i="' + i + '" class="' + (i === TI ? 'is-on' : '') + '">' + '<b>' + esc(x['이름']) + '</b>' + JJUnit.html(x) + '</button>'; }).join('') : '';
    if (p) drawPlan(p);
    else { $('plan').innerHTML = ''; JJPlans.view(cur.c, { i: ti }).then(function (d) { if (!d.plan) throw new Error('빈 도면'); cur['그림'][ti] = d.plan; if (CUR === cur && TI === ti) pick(); }).catch(function (e) { if (CUR === cur && TI === ti) $('plan').textContent = JJPlans.why(e); }); }
    $('pcap').innerHTML = '<span>평형 <b>' + esc(t['이름']) + '</b></span><span>전용 <b>' + JJUnit.area(t) + '㎡</b></span>' + (JJUnit.py(t) ? '<span>공급 약 <b>' + JJUnit.py(t) + '평</b></span>' : '') + '<span><span>방 <b>' + (s['방'] || 0) + '</b> · 욕실 <b>' + (s['욕실'] || 0) + '</b> · 발코니 <b>' + (s['발코니'] || 0) + '</b></span>' + (p && (p['어림'] || []).length ? '<span>' + esc(p['어림'].join('·')) + ' 나눈 선은 어림</span>' : '') + (t['등급'] ? '<span>자동 변환본 · ' + esc(t['등급']) + '</span>' : '');
    var q = qs(CUR.c, CUR['단지'], t['이름']);
    // 예시 단지는 의뢰서에 싣지 않고 기억하지도 않는다. 도면 구경만 예시로 열린다(ex=1 은 「기억하지 말라」는 표시)
    if (CUR.ex) { $('a1').href = BASE + 'cad.html' + q + '&ex=1'; $('a2').href = BASE + 'req/'; }
    else { $('a1').href = BASE + 'cad.html' + q; $('a2').href = BASE + 'req/' + q; setPick(CUR.c, CUR['단지'], t['이름']); }
    calc();
  }
  $('a1').addEventListener('click', function () { ev('f1_cta_self', false, { apt: CUR && CUR.c }); });
  $('a2').addEventListener('click', function () { ev('f1_cta_req', false, { apt: CUR && CUR.c }); });
  if ('IntersectionObserver' in window) new IntersectionObserver(function (es, io) { es.forEach(function (x) { if (x.isIntersecting) { ev('f1_view_result', true); io.disconnect(); } }); }, { threshold: 0.4 }).observe($('res'));
  $('types').addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; TI = +b.dataset.i; pick(); });
  if ($('tl')) $('tl').addEventListener('change', function (e) { var k = e.target.dataset.k; if (!k) return; if (e.target.checked) delete OFF[k]; else OFF[k] = 1; calc(); ev('f1_trade', true); });

  // 찾기
  var q = $('q'), sug = $('sug');
  function norm(t) { return String(t || '').replace(/\s+|아파트/g, '').toLowerCase(); }
  var TYPES = null, ALLP = null;
  function allRows() { return ALLP || (ALLP = fetch(BASE + 'data/apt/find.json').then(function (r) { return r.json(); }).catch(function () { return []; })); }
  function suggest() {
    var k = norm(q.value); SEL = -1;
    if (!TYPES && JJSearch.unit.parse(q.value)) JJSearch.needTypes(q.value, BASE).then(function (t) { if (t && !TYPES) { TYPES = t; if (document.activeElement === q) suggest(); } });
    if (!k) { sug.hidden = true; q.setAttribute('aria-expanded', 'false'); return; }
    HIT = JJSearch.find(q.value, LIST, function (x) { return { n: x[1], g: x[2], d: x[3], h: x[5] }; }, function (x) { return x[0]; }, TYPES, 8);
    if (!HIT.length) HIT = LIST.filter(function (x) { return norm(x[1]).indexOf(k) >= 0 || norm(x[3]).indexOf(k) >= 0 || norm(x[2]).indexOf(k) >= 0; }).slice(0, 8).map(function (x) { return { r: x, t: null }; });   // 동·구 이름만 친 경우
    sug.innerHTML = HIT.length ? HIT.map(function (h, i) { var x = h.r; return '<li role="option" id="f1-s' + i + '" data-i="' + i + '"><b>' + esc(x[1]) + (h.t ? ' ' + esc(h.t['이름']) + '<small>' + esc(JJUnit.sub(h.t)) + '</small>' : '') + '</b><span>' + esc(x[2] + ' ' + x[3]) + (h.t ? '' : ' · 평형 ' + x[6]) + '</span></li>'; }).join('') : '<li class="fnone">아직 도면이 열리지 않은 단지입니다. 평형만 알려 주시면 24시간 안에 견적서를 드립니다. <a href="' + BASE + 'req/">의뢰서 쓰기</a></li>';
    if (!HIT.length) { var kk = k; allRows().then(function (R) { if (norm(q.value) !== kk || HIT.length) return; var m = R.filter(function (x) { return norm(x[1]).indexOf(kk) >= 0; }).slice(0, 5); if (!m.length) return;
      sug.innerHTML = '<li class="fnone">도면을 준비하고 있는 단지입니다. 고르시면 그 집으로 견적을 받습니다.</li>' + m.map(function (x) { return '<li class="fnone"><a href="' + BASE + 'req/' + qs(x[0], x[1]) + '"><b>' + esc(x[1]) + '</b> ' + esc((x[2] || '') + ' ' + (x[3] || '')) + ' · 이 집으로 견적 받기</a></li>'; }).join(''); }); }
    sug.hidden = false; q.setAttribute('aria-expanded', 'true');
  }
  function choose(i) { var h = HIT[i], x = h && h.r; if (!x) return; ev('f1_pick', false, { apt: x[0], apt_name: x[1], via: 'search' }); q.value = x[1] + (h.t ? ' ' + h.t['이름'] : ''); sug.hidden = true; q.setAttribute('aria-expanded', 'false'); show(x[0], false, h.t && h.t['이름']); }
  q.addEventListener('input', function () { ev('f1_search', true); suggest(); }); q.addEventListener('focus', suggest);
  q.addEventListener('keydown', function (e) {
    if (sug.hidden || !HIT.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); SEL = (SEL + (e.key === 'ArrowDown' ? 1 : -1) + HIT.length) % HIT.length; [].forEach.call(sug.children, function (li, i) { li.setAttribute('aria-selected', i === SEL ? 'true' : 'false'); }); }
    else if (e.key === 'Enter') { e.preventDefault(); choose(SEL < 0 ? 0 : SEL); }
    else if (e.key === 'Escape') { sug.hidden = true; }
  });
  sug.addEventListener('mousedown', function (e) { var li = e.target.closest('li[data-i]'); if (li) { e.preventDefault(); choose(+li.dataset.i); } });
  document.addEventListener('click', function (e) { if (!e.target.closest('.ff')) sug.hidden = true; });
  $('meta').addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) { ev('f1_pick', false, { apt: b.dataset.c, apt_name: b.textContent, via: 'chip' }); q.value = b.textContent; show(b.dataset.c, false); } });

  Promise.all([fetch(BASE + 'data/plans/open.json', { cache: 'no-cache' }).then(function (r) { return r.json(); }), fetch(BASE + 'data/repair-prices.json').then(function (r) { return r.json(); })]).then(function (a) {
    LIST = a[0]['목록']; PR = a[1]; okPR(PR);
    if ($('p1')) $('p1').textContent = a[0]['단지'].toLocaleString('ko-KR') + '곳';
    var m = String(PR.source || '').match(/실견적\s*(\d+)건/), o = String(PR.source || '').match(/올수리\s*(\d+)건/);
    if (m && $('p2')) $('p2').textContent = m[1] + '건'; if (o) $('nq').textContent = o[1];
    var ex = LIST.filter(function (x) { return /송도파크자이|반포자이|그랑시티자이/.test(x[1]); }).slice(0, 3);
    $('meta').innerHTML = '지금 도면이 열린 단지 ' + a[0]['단지'].toLocaleString('ko-KR') + '곳 · 평형 ' + a[0]['평형'].toLocaleString('ko-KR') + '개' + (ex.length ? '<br>바로 보기 ' + ex.map(function (x) { return '<button type="button" data-c="' + x[0] + '">' + esc(x[1].replace(/아파트$/, '')) + '</button>'; }).join(' ') : '');
    var first = (LIST.filter(function (x) { return /송도파크자이/.test(x[1]); })[0] || LIST[0]);
    function example() { q.value = ''; show(first[0], true); }
    if ($('clear')) $('clear').addEventListener('click', function () { clearPick(); example(); });
    // 처음 뜰 집: ① 주소의 단지 번호(옛 단지 쪽의 /?apt=번호#f1 링크) ② 지난번 고른 집 ③ 예시. 목록에 없는 번호·이상한 값은 버린다
    var has = function (c) { return OKC.test(c || '') && LIST.some(function (x) { return x[0] === c; }); }, U = null, pk = getPick();
    try { U = new URLSearchParams(location.search); } catch (e) {}
    var uc = U && U.get('apt'), ut = U && (U.get('t') || '').slice(0, 20);
    if (PG === 'home' && has(uc)) show(uc, false, ut || undefined, location.hash !== '#f1');
    else if (PG === 'home' && pk && has(pk.apt)) show(pk.apt, false, pk.t || undefined, true);
    else example();
  }).catch(function () { okPR(PR); $('meta').textContent = '자료를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'; });
})();
