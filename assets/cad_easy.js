/* 쉬운 도면 화면 (2027-01-01 대표 「초보자는 도배·바닥을 골라 물량이 얼마인지, 가격이 얼마인지, 브랜드를 바꾸면 얼마가 오르내리는지, 바로 이어 줄 수 있는지가 궁금하다 … 초등학생도 쓸 수 있게」)
   걸음: 공사 고르기 → 공사마다 물량·가격·자재 바꾸기 → 합계와 세 갈래(견적 의뢰 · 자재·작업자 구하기 · 도면 저장). 견적도 이 자리에서 성함과 휴대폰만 받는다 — 긴 의뢰서는 「더 자세히 적기」를 누른 분만
   물량은 JJPlans.qty(서버) 또는 JJQty.calc(올린 그림). 금액은 assets/std_quote.js(JJStd) 한 벌만 쓴다 — 콘솔이 같은 파일로 견적서 초안을 만들어, 화면 금액과 견적서 금액이 같다.
   초배·퍼티·각대·부자재와 보양·폐기물·운반, 코디비·현장관리비까지 모두 넣은 값이다(대표 2027-01-01 「작으면 안 된다, 똑같아야 된다」).
   JJEasy.mount(칸, { onBack, onPro(집), toast, ev, push }) → { open({ code, name, type, i }), openPlan(평면, 이름), at(걸음) } */
(function (root) {
  'use strict';
  var doc = document, BASE = (doc.currentScript && doc.currentScript.src || '').replace(/assets\/cad_easy\.js.*$/, ''), Q = ((doc.currentScript && doc.currentScript.src || '').match(/\?.*$/) || [''])[0];
  var EL = null, O = {}, H = null, S = root.JJStd, seq = 0, CEIL = 2300;
  var GAS = 'https://script.google.com/macros/s/AKfycbzxm4mmZs1yVJPa3T-wb0cdJbEUMPYl6dDKtQNSNmJy4nEsCholrEnPAN8e0JfAtOV99A/exec';
  var NAMES = { paper: '도배', floor: '바닥', bath: '욕실', kitchen: '주방', closet: '붙박이장·드레스룸', whole: '집 전체', etc: '그 밖의 공사' }, ORDER = ['paper', 'floor', 'bath', 'kitchen', 'whole', 'closet', 'etc'];
  var PAPER = ['hapji', 'silk', 'diamant'], FLOOR = ['jang18', 'jang22', 'jang28', 'gangmaru', 'tilemaru'];
  // 의뢰서의 공사 이름과 자재 이름(req/index.html works · tradeOptions)
  var REQ = { paper: ['wallpaper'], floor: ['flooring'], bath: ['bathroom', 'tile'], kitchen: ['sink'], closet: ['etc'], etc: ['etc'], whole: ['preparation', 'demolition', 'wallpaper', 'flooring', 'sink', 'bathroom', 'tile', 'entrance', 'carpentry', 'lighting', 'plumbing', 'painting'] };
  var MAT = { hapji: 'hapji.basic', silk: 'silk.brandKenari', diamant: 'silk.brandLX', jang18: 'janpan18', jang22: 'janpan22', jang28: 'janpan28', gangmaru: 'gangmaru', tilemaru: 'gangmaru' };
  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function num(v, d) { return Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d == null ? 1 : d }); }
  function ev(n, p) { if (O.ev) O.ev(n, p); }
  function man(v) { return Math.round(v / 10000); }                       // 만 원
  function won(v) { return num(man(v), 0) + '만 원'; }
  function wn(v) { return num(v, 0) + '원'; }

  // ── 셈
  function line(k, re) { var g = H.res.공정.filter(function (x) { return x.k === k; })[0], l = g && g.줄.filter(function (x) { return re.test(x.n); })[0]; return l || { q: 0, rs: [] }; }
  function amounts() {
    var t = H.type || {}, bal = line('타일', /^발코니/).q, 도장 = line('도장', /^발코니/).q;
    return { 전용: Number(t.전용) || 0, 바닥: line('바닥', /^바닥재/).q, 현관: line('타일', /^현관 바닥/).q, 도배바닥: Math.round((line('바닥', /^바닥재/).q + line('타일', /^현관 바닥/).q) * 10) / 10, 도배: line('도배', /넓이 합계/).q, 롤: line('도배', /롤/).q, 걸레받이: line('바닥', /^걸레받이/).q,
      욕실: H.res.합계.욕실, 욕실바닥: line('타일', /욕실 바닥/).q, 욕실벽: line('타일', /욕실 벽/).q, 방문: Math.min(H.res.합계.문 || 99, line('가구', /^붙박이장/).q + H.res.합계.욕실), 발코니: bal, 발코니벽: Math.max(0, Math.round((도장 - bal) * 10) / 10) };
  }
  function picks() { var o = H.o; return { paper: o.paper, floor: o.floor, strip: o.strip, fstrip: o.fstrip, base: o.base, bath: o.bath, tear: !!o.tear, induc: !!o.induc, closet: H.cz && H.cz.L && H.w.indexOf('closet') >= 0 ? root.JJCloset.pack(H.cz.L, root.JJClosetUI.room(H.cz)) : [], sinkLen: H.sk && H.sk.L ? root.JJSinkUI.len(H.sk) : 0 }; }
  function calc(over, works) { var o = picks(); Object.keys(over || {}).forEach(function (k) { o[k] = over[k]; }); return S.quote(H.A, works || H.w, o); }
  // 공사 하나의 값. 하나만 골랐으면 보양·폐기물·운반까지 더한 공사비 전부(큰 글씨가 합계보다 작아 보이지 않게, 2027-01-01), 여럿이면 그 공사 몫만
  function solo() { return H.w.length === 1 && H.w[0] !== 'etc'; }
  function cost(w, over) { if (w === 'etc' || !priced()) return 0; var q = calc(over, [w]); return solo() ? q.공사비 : q.나눔[w] || 0; }
  function lines(w) { return calc(null, [w]).줄.filter(function (x) { return x.w === w; }); }
  function mat(k, id) { return (k === 'paper' ? S.PAPER : S.FLOOR)[id]; }
  function priced() { return !!(S && H.res.합계.척도); }   // 금액과 자재 고르기를 보여 줄 수 있나
  function label(w) { var o = H.o, no = !priced(); return w === 'paper' ? '도배' + (no ? '' : ' · ' + (o.ask.paper ? '벽지는 상담 때' : S.PAPER[o.paper].n)) : w === 'floor' ? '바닥' + (no ? '' : ' · ' + (o.ask.floor ? '바닥재는 상담 때' : S.FLOOR[o.floor].n)) : w === 'bath' ? '욕실 ' + o.bath + '곳' + tail(w) : w === 'kitchen' ? '주방 싱크대' + (H.sk && H.sk.L ? ' ' + num(Math.max(S.sinkEst(H.A), Math.ceil(root.JJSinkUI.len(H.sk) * 10 - 1e-9) / 10), 1) + 'm' : '') + tail(w) : w === 'closet' ? czName() : NAMES[w] + tail(w); }
  function czName() { var u = H.cz; return u && u.L && u.L.ok ? u.kind + (root.JJClosetUI.room(u) ? ' · ' + root.JJClosetUI.room(u) : '') + ' ' + num(root.JJCloset.pack(u.L)[0].m, 2) + 'm' : '붙박이장·드레스룸 · 벽은 상담 때'; }
  function tail(w) { var L = []; if (priced()) { if (H.o.tear && (w === 'bath' || w === 'whole') && H.A.욕실) L.push('타일 뜯어내기'); if (H.o.induc && (w === 'kitchen' || w === 'whole')) L.push('인덕션'); } return L.length ? ' · ' + L.join(', ') : ''; }
  function qtyText(w) { var A = H.A; return w === 'paper' ? '벽지 약 ' + A.롤 + '롤(벽과 천장 ' + num(A.도배) + '㎡)' : w === 'floor' ? '바닥 ' + num(A.바닥) + '㎡' : w === 'bath' ? '욕실 ' + H.o.bath + '곳' : ''; }

  // ── 도면: 고른 공사가 들어가는 방을 칠한다
  function rooms(w) { var L = w === 'paper' || w === 'floor' ? line('바닥', /^바닥재/).rs : w === 'bath' ? line('타일', /욕실 바닥/).rs : w === 'kitchen' ? line('가구', /^싱크대/).rs : []; return L || []; }
  function plan(w) {
    if (!H.svg) return '';   // 표식을 넣지 못하면 그림도 없다
    var ov = rooms(w).map(function (i) { var r = H.res.방[i]; return r ? '<polygon points="' + r.pts.map(function (q) { return q[0] + ',' + q[1]; }).join(' ') + '" fill="#1F5E2E" fill-opacity=".2"/>' : ''; }).join('');
    return '<figure class="ez-plan"><button type="button" class="p" data-a="big" aria-label="도면 크게 보기">' + (ov ? H.svg.replace(/<\/svg>\s*$/, ov + '</svg>') : H.svg) + '</button><figcaption>' + (ov ? '색칠한 곳이 이번 공사를 하는 곳입니다.' : '그림을 누르면 커집니다.') + (H.type && H.type.등급 ? ' 자동으로 그린 도면이라 우리 집과 다른 곳이 있을 수 있습니다(' + esc(H.type.등급) + ').' : '') + '</figcaption></figure>';
  }
  function open_() { return H.A.발코니 >= 5 ? '<p class="ez-note">발코니를 터서 방이나 거실로 쓰시면 넓이가 늘어 값도 오릅니다.</p>' : ''; }
  function based(k) { return !!mat(k, H.o[k]).std; }   // 그 등급의 실제 견적 줄이 아직 없어 콘솔 기준표로 셈한 것
  var NOTE = '<p class="ez-note">도면에서 잰 어림입니다. 실측한 뒤 확정합니다.<br>금액은 공사비이고 부가세 별도입니다. 코디비와 현장관리비는 맡기는 방법을 고르면 더해집니다.</p>';

  // ── 걸음
  function steps() { return ['pick'].concat(H.w, ['sum']); }
  function show(s, quiet) {
    if (!H) return; H.s = s; var L = steps(), i = L.indexOf(s), body = s === 'pick' ? vPick() : s === 'sum' ? vSum() : s === 'link' || s === 'quote' ? vAsk(s) : s === 'saved' ? vSaved() : s === 'done' ? vDone() : vWork(s);
    EL.innerHTML = '<div class="ez"><div class="ez-top"><button type="button" class="ez-back" data-a="back">뒤로</button><b>' + esc(H.name) + (H.sub ? '<small>' + esc(H.sub) + '</small>' : '') + '</b>' + (i > 0 ? '<span class="ez-n" aria-label="' + (L.length - 1) + '걸음 가운데 ' + i + '번째">' + i + ' / ' + (L.length - 1) + '</span>' : '') + '</div>' + plan(NAMES[s] ? s : '') + '<div class="ez-r">' + body + '</div></div>';
    keepIt(); if (!quiet) { try { root.scrollTo({ top: Math.max(0, EL.getBoundingClientRect().top + root.pageYOffset - 76), behavior: 'instant' }); } catch (e) {} var h = EL.querySelector('h2'); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } }
  }
  function go(s) { if (O.push) O.push(s); show(s); }
  function next() { var L = steps(), i = L.indexOf(H.s); go(L[Math.min(L.length - 1, i + 1)]); }

  function vPick() {
    var A = H.A, hint = { paper: '벽과 천장 ' + num(A.도배) + '㎡', floor: num(A.바닥) + '㎡, 약 ' + num(A.바닥 / 3.3058, 0) + '평', bath: A.욕실 + '곳', kitchen: '싱크대', closet: '벽을 골라 설계', whole: '도배·바닥·욕실·주방 모두', etc: '직접 적기' }, all = H.w.indexOf('whole') >= 0;
    return '<h2>무슨 공사를 하시나요</h2><p class="s">여러 개 골라도 됩니다.</p>' + (H.res.합계.척도 ? '' : '<p role="alert">크기를 알 수 없는 도면이라 물량과 가격이 나오지 않습니다. 공사를 골라 견적을 받으시거나, 전용면적을 넣고 도면을 다시 올려 주세요.</p>') +
      '<ul class="ez-l">' + ORDER.filter(function (w) { return w !== 'bath' || A.욕실; }).map(function (w) { var on = H.w.indexOf(w) >= 0; return '<li class="' + (on ? 'on' : '') + '"><label><input type="checkbox" data-w="' + w + '"' + (on ? ' checked' : '') + '><span class="n">' + NAMES[w] + '</span><span class="v">' + (H.res.합계.척도 || w === 'etc' || w === 'whole' || w === 'kitchen' || w === 'closet' ? hint[w] : '') + '</span></label></li>'; }).join('') + '</ul>' + (all ? '<p class="ez-note">집 전체에는 도배·바닥·욕실·주방이 모두 들어 있습니다.</p>' : '') +
      '<div class="ez-bar"><button type="button" class="ez-go g" data-a="next"' + (H.w.length ? '' : ' disabled') + '>' + (H.w.length ? '가격 보기' : '공사를 골라 주세요') + '</button></div>' +
      '<div class="ez-pro"><button type="button" class="ez-lk" data-a="save">치수 도면만 저장하기</button><button type="button" class="ez-lk" data-a="pro">직접 그리기·작업지시서 (전문가용)</button></div>';
  }
  function big(v) { return v ? '<p class="ez-big">약 ' + num(man(v), 0) + '<small>만 원</small></p>' + (solo() ? '' : '<p class="s">보양·폐기물·운반 약 ' + won(calc().공통) + '은 합계에서 한 번만 더합니다</p>') : ''; }
  function opts(kind, L) {
    var cur = H.o[kind], now = cost(kind), one = function (id) { var k = {}; k[kind] = id; return cost(kind, k); };
    return '<ul class="ez-l" role="radiogroup" aria-label="' + (kind === 'paper' ? '벽지' : '바닥재') + ' 고르기">' + L.map(function (id) { var it = mat(kind, id), v = one(id), d = man(v) - man(now), on = id === cur && !H.o.ask[kind];
      return '<li class="' + (on ? 'on' : '') + '"><label><input type="radio" name="ez-' + kind + '" data-o="' + kind + '" value="' + id + '"' + (on ? ' checked' : '') + '><span class="n">' + esc(it.n) + (it.std ? '<small>실제 견적이 아직 없어 기준표로 셈함</small>' : it.few ? '<small>실제 견적 ' + it.few + '건의 값</small>' : '') + '</span><span class="v">' + won(v) + (id === cur ? '' : '<small>' + (d > 0 ? num(d, 0) + '만 원 더 듭니다' : d < 0 ? num(-d, 0) + '만 원 덜 듭니다' : '값이 같습니다') + '</small>') + '</span></label></li>'; }).join('') +
      '<li class="' + (H.o.ask[kind] ? 'on' : '') + '"><label><input type="radio" name="ez-' + kind + '" data-o="' + kind + '" value="ask"' + (H.o.ask[kind] ? ' checked' : '') + '><span class="n">아직 모르겠어요<small>' + esc(mat(kind, cur).n) + ' 값으로 셈해 둡니다</small></span><span class="v"></span></label></li></ul>';
  }
  function togg(k, w, n, sub) { var a = {}, b = {}; a[k] = true; b[k] = false; return '<li><label><input type="checkbox" data-t="' + k + '"' + (H.o[k] ? ' checked' : '') + '><span class="n">' + n + (sub ? '<small>' + sub + '</small>' : '') + '</span><span class="v">' + won(calc(a).공사비 - calc(b).공사비) + '</span></label></li>'; }
  function tears(w) { var gap = calc({ tear: true }).공사비 - calc({ tear: false }).공사비, now = !!H.o.tear; return '<h3>욕실 타일은 어떻게 할까요</h3><ul class="ez-l" role="radiogroup" aria-label="욕실 타일">' + [[false, '지금 타일 위에 붙이기', '빠르고 저렴합니다. 기본 방식입니다'], [true, '모두 뜯어내고 새로', '물이 새거나, 타일이 들떴거나, 이미 한 번 덧붙인 집. 방수까지 새로']].map(function (x) { return '<li class="' + (now === x[0] ? 'on' : '') + '"><label><input type="radio" name="ez-tear" data-tear="' + (x[0] ? 1 : 0) + '"' + (now === x[0] ? ' checked' : '') + '><span class="n">' + x[1] + '<small>' + x[2] + '</small></span><span class="v">' + (x[0] ? won(gap) + '<small>더 듭니다</small>' : '') + '</span></label></li>'; }).join('') + '</ul>'; }
  function induc(w) { return '<h3>더 고르기</h3><ul class="ez-l">' + togg('induc', w, '가스레인지를 인덕션으로 바꾸기', '가스 막음과 전용 전기선까지. 인덕션 본체 값은 들어 있지 않습니다') + '</ul>'; }
  // 이 금액에 든 것: 견적서에 그대로 들어가는 줄
  function inside(w) { return '<details><summary>이 금액에 들어 있는 것 보기</summary><dl class="ez-q ez-in">' + lines(w).concat(solo() && priced() ? calc().줄.filter(function (x) { return x.w === 'common'; }) : []).map(function (x) { return '<div><dt>' + esc(x.품목) + '<small>' + esc(x.규격.replace(/,? ?실측 뒤 정산$/, '')) + '</small></dt><dd>' + wn(x.금액) + '</dd></div>'; }).join('') + '</dl></details>'; }
  function vWork(w) {
    var A = H.A, c, last = H.w.indexOf(w) === H.w.length - 1, sofar = priced() ? calc().공사비 : 0, bar = '<div class="ez-bar"><button type="button" class="ez-go g" data-a="next"><span>' + (last ? '합계 보기' : '다음: ' + NAMES[H.w[H.w.indexOf(w) + 1]]) + (sofar ? '<small aria-live="polite">공사비 모두 약 ' + won(sofar) + '</small>' : '') + '</span></button></div>';   // 자재를 바꾸는 동안 큰 숫자가 화면 밖에 있어도 금액이 보이게
    if (w === 'etc') return '<h2>그 밖의 공사</h2><div class="ez-f"><label for="ezEtc">무엇을 하고 싶으신지 적어 주세요</label><textarea id="ezEtc" maxlength="300" placeholder="예: 방문 세 개 교체, 거실 조명 바꾸기">' + esc(H.o.etc) + '</textarea></div><p class="ez-note">적어 주신 공사는 견적서에서 값을 알려 드립니다.</p>' + bar;
    if (w === 'closet') return vCloset(bar);
    if (!priced()) return '<h2>' + NAMES[w] + '</h2><p>이 도면은 크기를 알 수 없어 가격이 나오지 않습니다. 견적서에서 알려 드립니다.</p>' + bar;
    c = cost(w);
    if (w === 'paper') return '<h2>도배</h2>' + big(c) + '<p class="s">벽지, 초배, 퍼티, 모서리 각대, 풀, 감지기, 인건비까지 모두</p><dl class="ez-q"><div><dt>벽지</dt><dd>약 ' + num(A.롤, 0) + '롤</dd></div><div><dt>벽과 천장</dt><dd>' + num(A.도배) + '㎡</dd></div></dl><h3>벽지 고르기</h3>' + opts('paper', PAPER) + '<h3>함께 하는 일</h3><ul class="ez-l">' + togg('strip', w, '지금 벽지 떼어 내기', '벽지가 깨끗한 합지면 안 떼기도 합니다') + '</ul>' + inside(w) + open_() + NOTE + bar;
    if (w === 'floor') return '<h2>바닥</h2>' + big(c) + '<p class="s">바닥재, 본드, 인건비까지 모두</p><dl class="ez-q"><div><dt>바닥 넓이</dt><dd>' + num(A.바닥) + '㎡</dd></div><div><dt>평으로</dt><dd>약 ' + num(A.바닥 / 3.3058, 0) + '평</dd></div></dl><p class="ez-note">장판이나 마루를 까는 넓이입니다. 욕실과 발코니, 현관은 뺐습니다.</p><h3>바닥재 고르기</h3>' + opts('floor', FLOOR) + '<h3>함께 하는 일</h3><ul class="ez-l">' + togg('fstrip', w, '지금 바닥 걷어 내고 면 고르기', '마루로 보고 셈했습니다. 장판이면 덜 듭니다') + togg('base', w, '걸레받이 새로 달기', '벽 아래 둘레 ' + num(A.걸레받이, 0) + 'm, 목공 인건비까지') + '</ul>' + inside(w) + open_() + NOTE + bar;
    if (w === 'bath') return '<h2>욕실</h2>' + big(c) + '<p class="s">타일, 변기·세면대·수전, 천장, 인건비까지 모두</p>' + (A.욕실 > 1 ? '<h3>몇 곳을 고치시나요</h3><ul class="ez-l" role="radiogroup" aria-label="욕실 수">' + Array.apply(null, { length: A.욕실 }).map(function (_x, i) { var n = i + 1; return '<li class="' + (H.o.bath === n ? 'on' : '') + '"><label><input type="radio" name="ez-bath" data-b="' + n + '"' + (H.o.bath === n ? ' checked' : '') + '><span class="n">' + n + '곳</span><span class="v">' + won(cost(w, { bath: n })) + '</span></label></li>'; }).join('') + '</ul>' : '') + tears(w) + inside(w) + '<p class="ez-note">어느 쪽인지 모르시면 그대로 두세요. 현장을 보고 정합니다.<br>300×600 타일 기준입니다. 더 큰 타일을 고르시면 값이 늘어납니다.</p>' + NOTE + bar;
    if (w === 'kitchen') return '<h2>주방</h2>' + big(c) + '<p class="s">싱크대, 상판, 후드, 벽 타일, 인건비까지 모두</p>' + vSink() + induc(w) + inside(w) + '<p class="ez-note">' + (H.sk && H.sk.L ? '싱크대 길이는 ' + (root.JJSinkUI.len(H.sk) > S.sinkEst(A) ? '고른 벽을' : '평형을') + ' 보고 셈했습니다. 실측한 뒤 늘거나 줄 수 있습니다.<br>냉장고와 식기세척기 본체는 들어 있지 않습니다.' : '싱크대 길이는 평형을 보고 잡았습니다. 실측한 뒤 늘거나 줄 수 있습니다.') + '</p>' + NOTE + bar;
    return '<h2>집 전체</h2>' + big(c) + '<p class="s">철거부터 전기·목공·욕실·도배·바닥·주방까지 모두</p>' + vSink() + (A.욕실 ? tears(w) : '') + induc(w) + inside(w) + '<p class="ez-note">벽지는 실크, 바닥은 강마루로 셈했습니다. 싱크대 길이는 ' + (H.sk && H.sk.L && root.JJSinkUI.len(H.sk) > S.sinkEst(A) ? '고른 벽을' : '평형을') + ' 보고 잡았습니다. 샷시, 붙박이장, 중문, 에어컨은 들어 있지 않습니다.<br>발코니에 탄성코트를 칠하거나 욕실에 큰 타일을 고르시면 값이 늘어납니다.' + (!A.욕실 ? '<br>이 도면에서는 욕실을 찾지 못해 욕실 공사도 빠져 있습니다.' : A.욕실 === 1 && A.전용 > 100 ? '<br>이 도면에서는 욕실을 1곳만 찾았습니다. 2곳이면 값이 늘어납니다.' : '') + '</p>' + NOTE + bar;
  }
  // 붙박이장·드레스룸 설계 (assets/closet_ui.js). 벽은 저장할 때와 같은 자료(JJPlans.cad)로 여기서 잰다
  function need(n, f) { return root[n] ? Promise.resolve() : new Promise(function (ok, no) { var s = doc.createElement('script'); s.src = BASE + 'assets/' + f + Q; s.onload = ok; s.onerror = no; doc.head.appendChild(s); }); }
  function czLoad() {
    if (H.cz) return Promise.resolve(); var h = H; if (!doc.getElementById('czCss')) { var c = doc.createElement('link'); c.id = 'czCss'; c.rel = 'stylesheet'; c.href = BASE + 'assets/closet.css' + Q; doc.head.appendChild(c); }
    return Promise.all([need('JJCloset', 'closet_plan.js').then(function () { return need('JJClosetUI', 'closet_ui.js'); }), need('JJQty', 'qty_calc.js'), (H.plan ? Promise.resolve(H.plan) : root.JJPlans.cad(H.code, H.i)).catch(function () { return null; })]).then(function (a) {
      var p = a[2], W = null; try { W = p ? root.JJCloset.walls(p, root.JJQty.calc(p, CEIL).mm) : null; } catch (e) {} var u = root.JJClosetUI.start({ rooms: W, ceil: CEIL }), k = h.o.cz; if (k) { Object.keys(k).forEach(function (x) { u[x] = k[x]; }); if (!u.rooms) { u.man = true; u.r = -1; u.w = []; } try { root.JJClosetUI.make(u); } catch (e) { u = root.JJClosetUI.start({ rooms: W, ceil: CEIL }); } } u.name = h.name; h.cz = u; });
  }
  // 싱크대 설계 (assets/sink_ui.js): 누르기 전에는 평형으로 어림한 길이, 벽을 고르면 그 길이로 다시 셈한다
  function skLoad() {
    if (H.sk) return Promise.resolve(); var h = H; if (!doc.getElementById('czCss')) { var c = doc.createElement('link'); c.id = 'czCss'; c.rel = 'stylesheet'; c.href = BASE + 'assets/closet.css' + Q; doc.head.appendChild(c); }
    return Promise.all([need('JJCloset', 'closet_plan.js').then(function () { return need('JJClosetUI', 'closet_ui.js'); }).then(function () { return need('JJKitchen', 'kitchen_plan.js'); }).then(function () { return need('JJSinkUI', 'sink_ui.js'); }), need('JJQty', 'qty_calc.js'), (H.plan ? Promise.resolve(H.plan) : root.JJPlans.cad(H.code, H.i)).catch(function () { return null; })]).then(function (a) {
      var p = a[2], m = 0; try { m = p ? root.JJQty.calc(p, CEIL).mm : 0; } catch (e) {} h.sk = root.JJSinkUI.start({ plan: p, mm: m, ceil: CEIL, keep: h.o.sk }); h.sk.name = h.name; h.sk.est = S.sinkEst(h.A); h.o.sk = root.JJSinkUI.keep(h.sk); });
  }
  function vSink() {
    if (H.sk) return '<div id="sk">' + root.JJSinkUI.html(H.sk) + '</div>';
    return '<h3>우리 집 주방에 맞춰 보기</h3><p>지금 금액은 평형을 보고 잡은 길이입니다. 싱크대를 놓을 벽을 골라 배치를 그려 보세요. 더 길게 놓으시면 금액도 다시 셈합니다.</p><button type="button" class="ez-go" data-a="sink"><span>싱크대 설계하기<small>벽을 누르면 배치 그림이 나옵니다</small></span></button><p id="skMsg" role="status"></p>';
  }
  function skShow(k) { var a = doc.activeElement, f = a && a.getAttribute && a.getAttribute('data-c') ? '#sk button[data-c="' + a.getAttribute('data-c') + '"][data-v="' + a.getAttribute('data-v') + '"]' : a && a.id ? '#' + a.id : '', y = root.pageYOffset; show(H.s, true); root.scrollTo({ top: y, behavior: 'instant' }); var n = f && EL.querySelector(f); if (n) n.focus({ preventScroll: true }); if (k) { var g = doc.getElementById('sk'); if (g) g.scrollIntoView({ block: 'start' }); } }
  function czKeep() { var u = H.cz, k = {}; ['kind', 'ceil', 'man', 'r', 'w', 'shape', 'cm', 'ends', 'fix', 'n', 'kinds', 'k3'].forEach(function (x) { k[x] = u[x]; }); H.o.cz = k; }
  function vCloset(bar) {
    if (!H.cz) { var h = H; czLoad().then(function () { if (h === H && H.s === 'closet') show('closet', true); }, function () { var m = doc.getElementById('czMsg'); if (m) m.textContent = '설계 화면을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요. 그대로 다음으로 가시면 견적서에서 값을 알려 드립니다.'; }); return '<h2>붙박이장·드레스룸</h2><p id="czMsg" role="status">우리 집 벽 길이를 재고 있습니다.</p>' + bar; }
    var u = H.cz, ok = u.L && u.L.ok, c = ok ? cost('closet') : 0, q = ok && priced() ? calc(null, ['closet']) : null; u.price = c ? '약 ' + won(c) + (solo() ? ' (보양·폐기물·운반·마감까지)' : '') : '견적서에서 알려 드립니다';
    return '<h2>붙박이장·드레스룸</h2>' + root.JJClosetUI.html(u) + (ok ? '<h3>금액</h3>' + (c ? big(c) : '<p>' + (u.L.dress ? '드레스룸은 안에 넣는 것에 따라 값이 크게 달라 견적서에서 알려 드립니다.' : '금액은 견적서에서 알려 드립니다.') + '</p>') + (c && q.나중.length ? '<p class="s">' + esc(q.나중.join(', ')) + ' 값은 빠져 있습니다. 견적서에서 알려 드립니다.</p>' : '') + (c ? '<p class="ez-note">집지니가 보낸 견적 3건 가운데 가장 높은 단가로 셈했습니다. 재고 나서 확정합니다. 지금 있는 장을 떼어 내는 값은 견적서에서 알려 드립니다.</p>' : '') : '') + bar;
  }
  // ── 합계: 공사마다 · 함께 드는 것 · 코디비 · 현장관리비. 원 단위까지 견적서와 같다
  var WHO = { all: ['전부 맡기기', '코디와 현장관리까지 집지니가'], codi: ['코디만', '공사가 시작된 뒤 현장은 직접'], pm: ['현장관리만', '공사하는 날마다 확인. 자재와 기술자는 직접 정하신 때'], self: ['직접 하기', '자재와 작업자만 구하실 때'] };
  function withCodi(k) { return k === 'all' || k === 'codi'; } function withPm(k) { return k === 'all' || k === 'pm'; }
  function total() { if (!priced()) return null; var q = calc(); if (!q.공사비) return null; q.맡김 = H.o.who; q.합 = q.공사비 + (withCodi(H.o.who) ? q.코디비 : 0) + (withPm(H.o.who) ? q.현장관리비 : 0); return q; }
  function row(n, v, sub) { return '<div><dt>' + n + (sub ? '<small>' + sub + '</small>' : '') + '</dt><dd>' + v + '</dd></div>'; }
  function vSum() {
    var q = total(), etc = H.w.indexOf('etc') >= 0, o = H.o;
    return '<h2>' + (q ? '모두 더하면' : '고른 공사') + '</h2>' + (q ? big(q.합) + '<p class="s" aria-live="polite">' + WHO[o.who][0] + ' 기준 · 부가세 별도</p>' : '') +
      (q ? '<h3>어디까지 맡기시겠어요</h3><ul class="ez-l" role="radiogroup" aria-label="맡길 범위">' + Object.keys(WHO).map(function (k) { var v = q.공사비 + (withCodi(k) ? q.코디비 : 0) + (withPm(k) ? q.현장관리비 : 0); return '<li class="' + (o.who === k ? 'on' : '') + '"><label><input type="radio" name="ez-who" data-who="' + k + '"' + (o.who === k ? ' checked' : '') + '><span class="n">' + WHO[k][0] + '<small>' + WHO[k][1] + '</small></span><span class="v">' + won(v) + '</span></label></li>'; }).join('') + '</ul>' : '') +
      '<h3>금액 나눠 보기</h3><dl class="ez-q ez-in">' + H.w.map(function (w) { return row(esc(label(w)), q && w !== 'etc' && (w !== 'closet' || q.나눔.closet) ? wn(q.나눔[w] || 0) : '견적서에서'); }).join('') + (q ? q.나중.filter(function (x) { return /서랍/.test(x); }).map(function (x) { return row(esc(x), '견적서에서'); }).join('') : '') +
      (q ? row('함께 드는 것', wn(q.공통), '보양, 실측, 폐기물, 자재 운반, 마감') + (withCodi(o.who) ? row('코디비', wn(q.코디비)) : '') + (withPm(o.who) ? row('현장관리비', wn(q.현장관리비)) : '') + row('<b>합계</b>', wn(q.합), '부가세 별도') : '') + '</dl>' +
      (q ? '<p class="ez-note">견적서에도 이 금액 그대로 들어갑니다. 실측에서 수량이나 공사 방식이 달라지면 그 줄만 바뀝니다.' + (etc || q.나중.length || (H.w.indexOf('closet') >= 0 && !q.나눔.closet) ? '<br>「견적서에서」라고 적힌 공사는 빠진 금액입니다.' : '') + ((H.w.indexOf('paper') >= 0 && based('paper')) || (H.w.indexOf('floor') >= 0 && based('floor')) ? '<br>고르신 자재 가운데 기준표로 셈한 것이 있습니다.' : '') + '</p>' : '') +
      '<div class="ez-3">' + (o.who === 'self' && q ? '<button type="button" class="ez-go g" data-a="link"><span>자재·작업자 구하기<small>따로따로도 됩니다. 집지니가 찾아보고 연락드립니다</small></span></button><button type="button" class="ez-go" data-a="quote"><span>견적서 받기<small>무료 · 성함과 휴대폰만 적으시면 됩니다</small></span></button>'
        : '<button type="button" class="ez-go g" data-a="quote"><span>이대로 견적서 받기<small>무료 · 성함과 휴대폰만 적으시면 됩니다</small></span></button><button type="button" class="ez-go" data-a="link"><span>자재·작업자만 구하기<small>따로따로도 됩니다. 집지니가 찾아보고 연락드립니다</small></span></button>') +
      '<button type="button" class="ez-go" data-a="save"><span>치수 도면 저장하기<small>방마다 가로·세로, 바닥·벽 넓이까지</small></span></button></div>' +
      '<div class="ez-pro"><button type="button" class="ez-lk" data-a="repick">공사 다시 고르기</button><button type="button" class="ez-lk" data-a="pro">직접 그리기·작업지시서 (전문가용)</button></div>';
  }
  // 견적(quote)과 구하기(link)가 같은 틀을 쓴다: 고른 내용 → 성함·휴대폰 → 보내기
  function vAsk(kind) {
    if (H.sent === kind) return vDone();   // 보낸 뒤 뒤로 와서 같은 신청을 또 보내지 않게
    var o = H.o, q = kind === 'quote', L = [['자재만', '자재는 사고, 작업자는 직접 구하실 때'], ['작업자만', '자재는 있고, 시공할 분이 필요하실 때'], ['자재와 작업자 모두', '둘 다 찾아보고 연락드립니다']];
    return '<h2>' + (q ? '견적서를 어디로 보내 드릴까요' : '무엇을 구해 드릴까요') + '</h2>' + (q ? '' : '<ul class="ez-l" role="radiogroup" aria-label="구할 것">' + L.map(function (x) { return '<li class="' + (o.link === x[0] ? 'on' : '') + '"><label><input type="radio" name="ez-link" data-k="' + x[0] + '"' + (o.link === x[0] ? ' checked' : '') + '><span class="n">' + x[0] + '<small>' + x[1] + '</small></span><span class="v"></span></label></li>'; }).join('') + '</ul>') +
      '<h3>함께 보낼 내용</h3><dl class="ez-q">' + H.w.map(function (w) { return '<div><dt>' + esc(label(w)) + '</dt><dd style="font-size:16px">' + esc(H.res.합계.척도 ? (w === 'paper' ? '약 ' + H.A.롤 + '롤' : w === 'floor' ? num(H.A.바닥) + '㎡' : '') : '') + '</dd></div>'; }).join('') + '</dl>' +
      '<div class="ez-f"><label for="ezN">성함</label><input type="text" id="ezN" maxlength="40" autocomplete="name"><label for="ezP">휴대폰</label><input type="tel" id="ezP" maxlength="20" autocomplete="tel" inputmode="tel" placeholder="010-0000-0000">' + (H.code ? '' : '<label for="ezA">동네와 건물 이름</label><input type="text" id="ezA" maxlength="100" placeholder="예: 부평동 한양아파트">') +
      '<label class="ok"><input type="checkbox" id="ezC"><span>개인정보를 받는 데 동의합니다</span></label></div><p class="ez-note">받는 것: 성함, 휴대폰, 집 위치, 고른 공사<br>쓰는 곳: ' + (q ? '견적서를 만들어 보내고 상담하기' : '자재상과 작업자를 찾아 연락드리기. 번호를 그분들께 전할 때는 먼저 여쭙니다') + '<br>보관: 1년. 지워 달라고 하시면 바로 지웁니다<br>동의하지 않으셔도 되지만, 그러면 신청을 받을 수 없습니다. <a class="ez-lk" href="privacy.html" target="_blank" rel="noopener">처리방침 보기</a></p><p class="ez-m" id="ezM" role="alert"></p>' +
      '<button type="button" class="ez-go g" data-a="send" data-kind="' + kind + '">' + (q ? '견적서 신청하기' : '신청하기') + '</button><p class="ez-note">' + (q ? '24시간 안에 연락드립니다. 견적서는 무료입니다.<br><a class="ez-lk" href="' + esc(reqUrl()) + '" target="_blank" rel="noopener" data-a="more">사진이나 희망 날짜까지 자세히 적기</a><br>공간마다 새로 적으시므로 금액도 새로 계산합니다.' : '집지니 담당자가 맞는 곳을 찾아보고 연락드립니다. 못 찾으면 그것도 알려 드립니다.<br>자재값은 자재상에게, 인건비는 작업자에게 직접 내십니다.<br>신청은 무료입니다. 소개하는 값이 드는 경우에는 진행하기 전에 먼저 말씀드립니다.') + '</p>';
  }
  function vSaved() { return '<h2>도면이 준비됐습니다</h2><p>내려받은 파일이 안 보이면 아래 그림을 길게 눌러 저장하세요.</p><img class="ez-shot" alt="저장한 도면" src="' + H.png + '">' + '<div class="ez-3"><button type="button" class="ez-go g" data-a="' + (H.w.length ? 'quote' : 'repick') + '"><span>' + (H.w.length ? '이 집 견적서 받기<small>무료입니다</small>' : '이 집 공사비 보기<small>도배·바닥부터 골라 보세요</small>') + '</span></button></div>'; }
  function vDone() { var q = H.sent === 'quote'; return '<h2>신청을 받았습니다</h2><p>' + (q ? '고르신 공사로 견적서를 만들어 24시간 안에 연락드리겠습니다.' : esc(H.o.link) + ' 구하는 일로 접수했습니다.<br>집지니 담당자가 적어 주신 번호로 연락드리겠습니다.') + (H.no ? '<br>접수번호 ' + esc(H.no) : '') + '</p><div class="ez-3">' + (q ? '' : '<button type="button" class="ez-go" data-a="quote"><span>견적서도 받기<small>무료입니다</small></span></button>') + '<button type="button" class="ez-go" data-a="save"><span>치수 도면 저장하기<small>방마다 가로·세로, 바닥·벽 넓이까지</small></span></button></div>'; }

  // ── 세 갈래
  function cut(t, n) { return Array.from(String(t)).slice(0, n).join('').replace(/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?:^|[^\uD800-\uDBFF])[\uDC00-\uDFFF]/g, ''); }   // 그림 글자가 반으로 잘리면 주소로 바꿀 때 오류가 난다
  function memo() {
    var mine = function (w) { return !priced() || !(w === 'paper' || w === 'floor') || H.o.set[w] ? '' : '(기본값, 고객이 고르지 않음)'; };
    var t = total(), L = H.w.map(function (w) { var q = H.res.합계.척도 ? qtyText(w) : ''; return '- ' + label(w) + mine(w) + (q && w !== 'bath' ? ', ' + q : '') + (w === 'closet' && H.cz && H.cz.L && H.cz.L.ok ? ': ' + root.JJCloset.memo(H.cz.L, '') : '') + ((w === 'kitchen' || w === 'whole') && H.sk && H.sk.L ? ' (싱크대 설계: ' + root.JJSinkUI.memo(H.sk) + ')' : '') + (t && w !== 'etc' && (w !== 'closet' || t.나눔.closet) ? ', ' + wn(t.나눔[w] || 0) : w === 'closet' ? ', 값은 견적서에서' : '') + ((w === 'paper' || w === 'floor') && t && based(w) ? ' [기준표]' : '') + (w === 'etc' && H.o.etc ? ': ' + H.o.etc : ''); });
    if (t && t.나중.length) L.push('- 값을 넣지 않은 것(견적서에서): ' + t.나중.join(', '));
    if (t) { L.push('- 함께 드는 것(보양·실측·폐기물·운반·마감) ' + wn(t.공통)); L.push('공사비 ' + wn(t.공사비) + (withCodi(H.o.who) ? ' / 코디비 ' + wn(t.코디비) : '') + (withPm(H.o.who) ? ' / 현장관리비 ' + wn(t.현장관리비) : '')); L.push('맡길 범위: ' + WHO[H.o.who][0] + ' → 화면 합계 ' + wn(t.합) + '(부가세 별도, 실측 전)'); }
    if (H.code) L.push('단지 번호 ' + H.code + ', 평형 ' + ((H.type || {}).이름 || '')); if (H.type && H.type.등급) L.push('도면: 자동 변환본 · ' + H.type.등급); return L.join('\n');
  }
  // 콘솔이 같은 파일(std_quote)로 다시 셈해 견적서 초안을 만드는 데 쓰는 값
  function pack() { var t = total(); return t ? { 판: S.ver, A: H.A, w: H.w.filter(function (w) { return w !== 'etc'; }), o: picks(), 맡김: H.o.who, 공사비: t.공사비 } : null; }
  function reqUrl() {
    var ww = []; H.w.forEach(function (w) { REQ[w].forEach(function (x) { if (ww.indexOf(x) < 0) ww.push(x); }); });
    var R = H.rooms.slice(0, 24).map(function (r) { return [cut(r.name, 12), r.kind, r.w || 0, r.d || 0, Math.round((r.area || 0) * 100) / 100]; });
    var m = {}; if (H.w.indexOf('paper') >= 0 && H.o.set.paper && !H.o.ask.paper) m.wallpaper = MAT[H.o.paper]; if (H.w.indexOf('floor') >= 0 && H.o.set.floor && !H.o.ask.floor) m.flooring = MAT[H.o.floor];
    var k = { v: 1, e: 1, n: cut(H.name, 30), a: Number((H.type || {}).전용) || 0, h: CEIL, r: R, w: ww, m: m, f: H.w.indexOf('floor') >= 0 ? (/^jang/.test(H.o.floor) ? '장판' : '강마루') : '', c: 0, t: memo() };
    k.q = [H.o.ask.paper && H.w.indexOf('paper') >= 0 ? 'wallpaper' : '', H.o.ask.floor && H.w.indexOf('floor') >= 0 ? 'flooring' : ''].filter(Boolean); if (H.o.ask.floor && k.f) k.f = '강마루';
    var enc = function (o) { return btoa(unescape(encodeURIComponent(JSON.stringify(o)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); }, b = enc(k); if (b.length > 5600) { k.r = k.r.slice(0, 12); b = enc(k); }
    return BASE + 'req/?' + (H.code ? 'apt=' + encodeURIComponent(H.code) + '&t=' + encodeURIComponent((H.type || {}).이름 || '') + '&' : '') + 'cad=' + b;
  }
  // 저장하는 도면: 치수선이 든 흰 바탕 도면 + 방마다 가로·세로, 바닥·벽 넓이, 둘레 표(대표 2027-01-01 「저장하는 사람은 치수를 원한다」)
  //   단지 도면은 저장을 누를 때만 전문가용과 같은 자료(JJPlans.cad)를 받아 여기서 그리고 셈한다. 물량은 화면 금액과 같은 JJQty.calc
  function dim(q, mm) { var f = function (c) { var L = q.pts.map(function (t) { return t[c]; }); return (Math.max.apply(null, L) - Math.min.apply(null, L)) * mm / 1000; }; return { n: q.name || q.kind, k: q.kind, w: f(0), d: f(1), a: q.A, v: q.wallN, p: q.P }; }
  function dims(plan) { var r = root.JJQty.calc(plan, CEIL); return r.mm ? r.방.map(function (q) { return dim(q, r.mm); }).filter(function (q) { return q.a > 0 && q.k !== '피트' && q.k !== '세대 밖'; }) : []; }
  function sheet() {
    var d = new Date(), need = function (n, f) { return root[n] ? Promise.resolve() : new Promise(function (ok, no) { var s = doc.createElement('script'); s.src = BASE + 'assets/' + f; s.onload = ok; s.onerror = no; doc.head.appendChild(s); }); };
    return Promise.all([H.plan || root.JJPlans.cad(H.code, H.i), need('JJPlanStyle', 'plan_style.js'), need('JJQty', 'qty_calc.js')]).then(function (a) { return { rows: dims(a[0]), svg: root.JJMark.addSvg(root.JJPlanStyle.svg(a[0], { title: H.name, date: d.getFullYear() + '. ' + (d.getMonth() + 1) + '. ' + d.getDate() + '.', cadBg: 'light' })) }; });
  }
  function save(btn) {
    var MK = root.JJMark, fail = function () { btn.disabled = false; O.toast('도면을 저장하지 못했습니다. 다시 눌러 주세요.'); }; if (!MK || btn.disabled) return; btn.disabled = true;
    Promise.all([sheet(), doc.fonts && doc.fonts.ready]).then(function (r) {
      var R = H.rows = r[0].rows, svg = r[0].svg, v = /viewBox="([^"]+)"/.exec(svg), b = v ? v[1].trim().split(/[\s,]+/).map(Number) : [0, 0, 1000, 800], W = 1800, h = Math.round(W * b[3] / b[2]);
      svg = svg.replace(/<svg([^>]*)>/, function (_m, a) { return '<svg' + a.replace(/\s(width|height)="[^"]*"/g, '') + (/xmlns=/.test(a) ? '' : ' xmlns="http://www.w3.org/2000/svg"') + ' width="' + W + '" height="' + h + '">'; });
      return new Promise(function (ok, no) { var im = new Image(); im.onload = function () { ok([im, W, h, R]); }; im.onerror = no; im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg); });
    }).then(function (r) {
      var W = r[1], h = r[2], R = r[3], A = H.A, M = 60, RH = 62, sum = R.length ? [['마루·장판 까는 바닥', num(A.바닥, 1) + '㎡'], ['도배하는 벽과 천장', num(A.도배, 1) + '㎡'], ['걸레받이 길이', num(A.걸레받이, 1) + 'm'], ['욕실 바닥 / 벽 타일', num(A.욕실바닥, 1) + '㎡ / ' + num(A.욕실벽, 1) + '㎡']] : [];
      var c = doc.createElement('canvas'), th = R.length ? 150 + RH * (R.length + 1) + 110 + RH * sum.length + 205 : 90; c.width = W; c.height = h + th; var g = c.getContext('2d'), F = "'IBM Plex Sans KR','Malgun Gothic',sans-serif", y = h + 70;
      var tx = function (s, x, al, sz, wt, col) { g.font = (wt || 400) + ' ' + (sz || 32) + 'px ' + F; g.fillStyle = col || '#1C1F1B'; g.textAlign = al || 'left'; g.fillText(s, x, y); }, line = function (col, w) { g.fillStyle = col || '#DCDFD8'; g.fillRect(M, y + RH / 2, W - 2 * M, w || 2); };
      g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(r[0], 0, 0, W, h); g.textBaseline = 'middle';
      if (R.length) {
        var X = [M, 860, 1160, 1460, W - M]; tx('방마다 치수와 넓이', M, 'left', 40, 600); y += 76;
        ['공간', '가로 × 세로 (m)', '바닥 (㎡)', '벽 (㎡)', '둘레 (m)'].forEach(function (s, k) { tx(s, X[k], k ? 'right' : 'left', 28, 400, '#6B7067'); }); line('#1C1F1B', 3);
        R.forEach(function (q) { y += RH; tx(q.n, X[0], 'left', 32, 600); tx(q.w.toFixed(2) + ' × ' + q.d.toFixed(2), X[1], 'right'); tx(q.a.toFixed(2), X[2], 'right'); tx(q.v.toFixed(1), X[3], 'right'); tx(q.p.toFixed(1), X[4], 'right'); line(); });
        y += 110; tx('공사할 때 쓰는 넓이', M, 'left', 40, 600); y += 12; sum.forEach(function (s) { y += RH; tx(s[0], M); tx(s[1], W - M, 'right', 32, 600); line(); });
        y += 84; tx('가로와 세로는 그 방에서 가장 긴 곳입니다. 벽은 천장 높이 ' + num(CEIL / 1000, 1) + 'm로 보고 문과 창을 뺐습니다.', M, 'left', 26, 400, '#6B7067'); y += 42;
        tx('거실과 주방 사이처럼 트인 곳도 벽으로 셈해, 벽 넓이와 걸레받이는 실제보다 넉넉합니다.', M, 'left', 26, 400, '#6B7067'); y += 42; tx('바닥과 도배는 거실, 방, 주방, 드레스룸, 복도를 더한 값입니다. 현관, 발코니, 창고는 뺐습니다.', M, 'left', 26, 400, '#6B7067'); y += 42;
      }
      tx('도면에서 잰 값이라 실제와 다를 수 있습니다. 자재를 주문하기 전에 꼭 실측하세요.', M, 'left', 26, 400, '#6B7067');
      MK.canvas(g, 0, h, W, th);
      H.png = c.toDataURL('image/png'); var a = doc.createElement('a'); a.href = H.png; a.download = (H.name + ' 치수 도면').replace(/[\\/:*?"<>|]/g, ' ') + '.png'; doc.body.appendChild(a); a.click(); a.remove(); ev('easy_save', { rooms: R.length }); go('saved');
    }).catch(fail);
  }
  // 의뢰서(req/index.html)와 같은 길: 원본을 먼저 남기고 접수한다 — 접수가 끊겨도 신청이 사라지지 않게
  function uuid() { if (root.crypto && crypto.randomUUID) return crypto.randomUUID(); return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) { var r = Math.random() * 16 | 0; return (c === 'x' ? r : (r & 3 | 8)).toString(16); }); }
  function post(p) {
    var id = uuid(), hold = function () { return fetch(GAS + '?type=sb_config').then(function (r) { return r.json(); }).then(function (c) { if (!c || !c.url || !c.anon) return ''; return fetch(c.url + '/rest/v1/rpc/intake_backup_put', { method: 'POST', headers: { apikey: c.anon, Authorization: 'Bearer ' + c.anon, 'Content-Type': 'application/json' }, body: JSON.stringify({ p_id: id, p_fn: 'submitFileRequest', p_payload: p }) }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { return j && j.ok ? id : ''; }); }).catch(function () { return ''; }); };
    var c = root.AbortController ? new AbortController() : null; if (c) setTimeout(function () { c.abort(); }, 45000);
    return hold().then(function (bk) { return fetch(GAS + '?type=req_rpc', { method: 'POST', redirect: 'follow', signal: c ? c.signal : undefined, headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify({ fn: 'submitFileRequest', args: [JSON.stringify(p)], bk: bk }) }).then(function (r) { return r.json(); }).then(function (j) { var v = j && j.ok ? j.v : null; if (typeof v === 'string') { try { v = JSON.parse(v); } catch (e) {} } if (v && v.ok) return v; if (v && v.error && /주세요\.?$/.test(v.error)) { var e1 = new Error(v.error); e1.say = 1; throw e1; } throw new Error('끊김'); }).catch(function (e) { if (bk && !e.say) return {}; throw e; }); });
  }
  function send(btn) {
    var $ = function (i) { return doc.getElementById(i); }, m = $('ezM'), n = $('ezN').value.trim(), p = $('ezP').value.trim(), ad = $('ezA') ? $('ezA').value.trim() : '', kind = btn.getAttribute('data-kind'), q = kind === 'quote';
    if (!q && !H.o.link) { m.textContent = '위에서 무엇을 구할지 골라 주세요.'; return; }
    if (!n) { m.textContent = '성함을 적어 주세요.'; $('ezN').focus(); return; } if (!/^0\d{8,10}$/.test(p.replace(/\D/g, ''))) { m.textContent = '휴대폰 번호를 확인해 주세요.'; $('ezP').focus(); return; }
    if ($('ezA') && ad.length < 2) { m.textContent = '동네와 건물 이름을 적어 주세요.'; $('ezA').focus(); return; } if (!$('ezC').checked) { m.textContent = '동의 칸을 눌러 주세요.'; $('ezC').focus(); return; }
    btn.disabled = true; m.textContent = '보내는 중입니다.'; var h = H;
    post({ 고객명: n, 연락처: p, 주소: ad || [H.at, H.name].filter(Boolean).join(' '), 메모: '[' + (q ? '도면 화면에서 견적 신청' : H.o.link + ' 구하기 신청') + ']\n' + memo(), 동의: true, 셈: pack(), 전용: (H.type || {}).전용 || 0, 종류: q ? '도면견적' : '이어받기', 구함: q ? '' : H.o.link, 유입: 'cad.html 쉬운 화면' }).then(function (v) { ev(q ? 'easy_quote_submit' : 'easy_link_submit', { kind: H.o.link }); if (h !== H) return; H.sent = kind; H.no = /^R-[0-9-]+$/.test(v.의뢰ID || '') ? v.의뢰ID : ''; go('done'); }, function (e) { btn.disabled = false; m.textContent = e && e.say ? e.message : '보내지 못했습니다. 잠시 뒤 다시 눌러 주세요.'; });
  }

  // ── 누름
  function keep(el) { var y = el.getBoundingClientRect().top, sel = el.getAttribute('data-o') ? '[data-o="' + el.getAttribute('data-o') + '"][value="' + el.value + '"]' : el.getAttribute('data-t') ? '[data-t="' + el.getAttribute('data-t') + '"]' : el.getAttribute('data-who') ? '[data-who="' + el.getAttribute('data-who') + '"]' : el.getAttribute('data-tear') ? '[data-tear="' + el.getAttribute('data-tear') + '"]' : el.getAttribute('data-b') ? '[data-b="' + el.getAttribute('data-b') + '"]' : '[data-w="' + el.getAttribute('data-w') + '"]'; show(H.s, true); var n = EL.querySelector(sel); if (n) { n.focus({ preventScroll: true }); root.scrollBy(0, n.getBoundingClientRect().top - y); } }   // 다시 그려도 누른 자리가 움직이지 않게
  function onChange(e) {
    var t = e.target, w = t.getAttribute('data-w'), o = t.getAttribute('data-o');
    if (t.getAttribute('data-ci') && t.closest('#sk')) { if (root.JJSinkUI.input(H.sk, t)) { H.o.sk = root.JJSinkUI.keep(H.sk); var h2 = H, s2 = H.s; root.JJClosetUI.later(function () { if (h2 === H && H.s === s2) skShow(); }); } return; }
    if (t.getAttribute('data-ci')) { if (root.JJClosetUI.input(H.cz, t)) { czKeep(); var h = H; root.JJClosetUI.later(function () { if (h === H && H.s === 'closet') czShow(t.id); }); } return; }
    if (w) { var on = t.checked; H.w = H.w.filter(function (x) { return x !== w && !(on && ((w === 'whole' && x !== 'etc' && x !== 'closet') || (x === 'whole' && w !== 'etc' && w !== 'closet'))); }); if (on) H.w.push(w); H.w.sort(function (a, b) { return ORDER.indexOf(a) - ORDER.indexOf(b); }); return keep(t); }   // 「집 전체」에는 낱개 공사가 다 들어 있다
    if (o === null) o = ''; if (o) { if (t.value === 'ask') H.o.ask[o] = true; else { H.o[o] = t.value; H.o.ask[o] = false; } H.o.set[o] = true; ev('easy_material', { k: t.value }); return keep(t); }
    if (t.getAttribute('data-t')) { H.o[t.getAttribute('data-t')] = t.checked; H.o.set[t.getAttribute('data-t')] = true; return keep(t); }
    if (t.getAttribute('data-tear')) { H.o.tear = t.getAttribute('data-tear') === '1'; return keep(t); }
    if (t.getAttribute('data-b')) { H.o.bath = Number(t.getAttribute('data-b')); return keep(t); }
    if (t.getAttribute('data-who')) { H.o.who = t.getAttribute('data-who'); ev('easy_who', { k: H.o.who }); return keep(t); }
    if (t.getAttribute('data-k')) { H.o.link = t.getAttribute('data-k'); [].forEach.call(EL.querySelectorAll('[data-k]'), function (x) { x.closest('li').classList.toggle('on', x.checked); }); }
  }
  // 다시 그려도 보던 자리가 움직이지 않게. 칸을 누르면 그 칸에 넣을 것이 보이는 곳까지만 내린다
  function czShow(id, k) { var a = doc.activeElement, f = a && a.getAttribute && a.getAttribute('data-c') ? '[data-c="' + a.getAttribute('data-c') + '"][data-v="' + a.getAttribute('data-v') + '"]' : id ? '#' + id : '', y = root.pageYOffset; show('closet', true); root.scrollTo({ top: y, behavior: 'instant' }); var n = f && EL.querySelector(f.charAt(0) === '[' ? 'button' + f : f); if (n) n.focus({ preventScroll: true }); if (k === 'bay' && H.cz.sel) { var g = doc.querySelector('.cz .kinds'); if (g) g.scrollIntoView({ block: 'nearest' }); } }
  function onClick(e) {
    var z = e.target.closest('[data-c]'); if (z && z.closest('#sk')) { if (root.JJSinkUI.press(H.sk, z)) { ev('sink_' + z.getAttribute('data-c'), { k: z.getAttribute('data-v') }); H.o.sk = root.JJSinkUI.keep(H.sk); skShow(); } return; } if (z && H.cz) { var zk = z.getAttribute('data-c'); if (root.JJClosetUI.press(H.cz, z)) { ev('closet_' + zk, { k: z.getAttribute('data-v') }); czKeep(); czShow('', zk); } return; }
    var b = e.target.closest('[data-a]'); if (!b) return; var a = b.getAttribute('data-a');
    // 두 번 빠르게 눌러 한 걸음을 건너뛰지 않게 두 번째 누름은 흘린다
    if (a === 'next') { if (e.detail > 1) return; ev('easy_step', { s: H.s }); return next(); } if (a === 'back') return O.onBack(); if (a === 'pro') { ev('easy_pro'); return O.onPro(H); }
    if (a === 'big') return b.parentNode.classList.toggle('big'); if (a === 'save') return save(b); if (a === 'link') { ev('easy_link'); return go('link'); } if (a === 'repick') return go('pick'); if (a === 'sink') { var hs = H, ss = H.s, sm = doc.getElementById('skMsg'); b.disabled = true; if (sm) sm.textContent = '우리 집 주방을 재고 있습니다.'; ev('easy_sink'); return skLoad().then(function () { if (hs === H && H.s === ss) skShow(1); else { hs.sk = null; hs.o.sk = null; } }, function () { b.disabled = false; if (sm) sm.textContent = '설계 화면을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.'; }); } if (a === 'send') return send(b); if (a === 'quote') { ev('easy_quote'); return go('quote'); } if (a === 'more') ev('easy_more');
  }
  function begin(h) { H = h; H.A = amounts(); H.w = []; H.o = { paper: 'silk', floor: 'gangmaru', strip: true, fstrip: true, base: true, who: 'all', tear: false, induc: false, bath: H.A.욕실 || 1, etc: '', link: '', ask: {}, set: {} }; ev('easy_open'); show('pick'); }
  // 새로 고치거나 다른 쪽을 보고 와도 고른 것이 남게 — 이 창에만 두고, 성함과 번호는 담지 않는다
  function keepIt() { if (!H || !H.code) return; try { sessionStorage.setItem('jj_easy', JSON.stringify({ x: { code: H.code, i: H.i, type: H.type, name: H.apt, at: H.at }, w: H.w, o: H.o, s: H.s })); } catch (e) {} }
  function kept() { try { var k = JSON.parse(sessionStorage.getItem('jj_easy') || 'null'); return k && k.x && /^[A-Za-z0-9]+$/.test(k.x.code || '') && k.x.type && Array.isArray(k.w) && k.o && k.o.ask && k.o.set ? k : null; } catch (e) { return null; } }

  root.JJEasy = {
    mount: function (el, o) { EL = el; O = o; el.addEventListener('change', onChange); el.addEventListener('click', onClick); el.addEventListener('input', function (e) { if (e.target.id === 'ezEtc') H.o.etc = e.target.value.trim(); }); return root.JJEasy; },
    // 단지에서 고른 집. 편집용 자료(cad)는 받지 않는다 — 전문가용을 누를 때만
    open: function (x) { var mine = ++seq; return Promise.all([root.JJPlans.qty(x.code, x.i, CEIL), root.JJPlans.rooms(x.code).then(function (j) { return j.평형[x.i].plan.rooms; }).catch(function () { return []; })]).then(function (a) { if (mine !== seq) return false; begin({ code: x.code, i: x.i, type: x.type, name: x.name + ' ' + x.type.이름, apt: x.name, at: x.at || '', sub: x.type.전용 ? '전용 ' + num(x.type.전용, 2) + '㎡' : '', res: a[0].res, svg: a[0].svg, rooms: a[1] }); return true; }); },
    // 올린 그림·직접 그린 집
    openPlan: function (p, m2) { var mine = ++seq; return Promise.resolve().then(function () { if (mine !== seq) return false; var s = root.JJMark && root.JJPlanStyle ? root.JJMark.addSvg(root.JJPlanStyle.svg(p, { title: '우리 집 평면 구성도' })) : ''; var res = root.JJQty.calc(p, CEIL), mm = res.mm, R = res.방.map(function (q) { var f = function (k) { var L = q.pts.map(function (c) { return c[k]; }); return mm ? Math.round((Math.max.apply(null, L) - Math.min.apply(null, L)) * mm / 100) / 10 : 0; }; return { name: q.name, kind: q.kind, area: q.A, w: f(0), d: f(1) }; });
      begin({ plan: p, type: m2 ? { 전용: m2 } : null, name: p.name || '올린 도면', sub: '', res: res, svg: s, rooms: R }); return true; }); },
    kept: kept,
    restore: function (k) { return root.JJEasy.open(k.x).then(function (ok) { if (ok) { H.w = k.w.filter(function (w) { return NAMES[w]; }); H.o = k.o; var h = H, at = function () { if (h === H) root.JJEasy.at(k.s); }; if (H.w.indexOf('closet') >= 0 || (H.o.sk && (H.w.indexOf('kitchen') >= 0 || H.w.indexOf('whole') >= 0))) return Promise.all([H.w.indexOf('closet') >= 0 ? czLoad() : 0, H.o.sk ? skLoad() : 0]).then(at, at).then(function () { return ok; }); at(); } return ok; }); },
    at: function (s) { if (!H) return false; if ((s === 'done' && !H.sent) || (s === 'saved' && !H.png) || (s !== 'pick' && s !== 'saved' && !H.w.length) || (NAMES[s] && H.w.indexOf(s) < 0)) s = 'pick'; show(s); return true; },
    home: function () { return H; }, _test: { memo: memo, cost: cost, req: reqUrl, total: total, pack: pack, rows: function () { return H.rows; } }
  };
})(window);
