/* 집지니 CAD 첫 화면 — 우리 집 도면 찾기 (2026-12-30 대표 「아파트 단지검색 등 크게 우리집 도면 빠르게 찾아서 그릴 수 있도록」)
   검색칸 하나 → 단지 목록 → 평형(도면 그림) → 누르면 곧장 편집기. 편집기를 여는 일은 assets/cad_app.js 가 맡는다.
   찾는 셈은 assets/aptsearch.js, 도면 받기는 assets/plan_api.js 한 벌만 쓴다.
   자료: data/plans/open.json(도면 있는 단지) · 잠깐 멈추면 data/apt/find.json(도면 없는 단지까지). 검색어는 이 기기 안에서만 쓰고 어디로도 보내지 않는다.
   JJCadFind.mount({ open(고른 것), way('file'|'draw', 단지이름), onTypes(단지) }) → { home(), types(단지코드, 이름), fail(까닭, 다시) } */
(function (root) {
  'use strict';
  var doc = document, $ = function (id) { return doc.getElementById(id); };
  var OPT = {}, OPEN = null, REST = null, TYPES = null, ROWS = [], HIT = [], SEL = -1, MORE = false, CUR = null, tick = 0, timer = 0, idle = 0, busy = false;
  var AUTO = 6;   // 그림을 저절로 받는 평형 수. 도면 여는 횟수 제한에 손님이 걸리지 않게 나머지는 눌러야 받는다
  var FAR = /(부산|대구|대전|울산|세종|광주광역시|강원|충북|충남|충청|전북|전남|전라|경북|경남|경상|제주|천안|청주|전주|창원|포항|김해|구미|원주|춘천|여수|순천|강릉|양산|거제|진주|아산|경산|군산|익산|목포|해운대|수성구|유성구)/, HOUSE = /(주택|빌라|상가|오피스텔|다세대|연립|원룸|사무실|점포)/;
  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function num(n) { return Number(n).toLocaleString('ko-KR'); }
  function json(u, o) { return fetch(u, o).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); }
  function pickOf(x) { return { n: x[1], g: x[2], d: x[3], h: x[5] }; }
  function rowOf(c) { return ROWS.filter(function (x) { return x[0] === c; })[0]; }
  function query() { return $('cfQ').value.replace(/[ㄱ-ㅎㅏ-ㅣ]+\s*$/, '').trim(); }   // 치는 중인 낱자(「헬리ㅇ」)는 빼고 찾는다

  // ── 자료 받기
  function loadOpen() {
    $('cfErr').hidden = true;
    return json('data/plans/open.json', { cache: 'no-cache' }).then(function (j) {
      OPEN = j.목록; ROWS = OPEN; $('cfCount').textContent = '서울·경기·인천 ' + num(j.단지) + '단지, ' + num(j.평형) + '평형의 도면이 있습니다.'; if (query()) search(true);
    }).catch(function () { $('cfErr').hidden = false; $('cfList').hidden = true; });
  }
  function loadRest() { if (REST) return; REST = json('data/apt/find.json').then(function (L) { var have = {}; OPEN.forEach(function (x) { have[x[0]] = 1; }); ROWS = OPEN.concat(L.filter(function (x) { return !have[x[0]]; }).map(function (x) { return [x[0], x[1], x[2], x[3], x[4], x[5], 0]; })); search(true); }); REST.catch(function () { REST = null; }); }
  // 주소를 통째로 붙여 넣어도 찾아지게: 「서울특별시 송파구 송파대로 345 (가락동, 헬리오시티) 101동 1203호」 → 「서울 송파구 가락동 헬리오시티」. 길 이름 주소 자료는 없어 길·번지·동호수는 빼고 시·구·동·단지 이름으로만 찾는다
  function clean(q) {
    var s = q.replace(/[(),]/g, ' ').replace(/서울특별시|서울시/g, '서울').replace(/인천광역시|인천시/g, '인천').replace(/경기도/g, '경기').replace(/(^|\s)\d{1,4}동(\s*\d{1,4}호)?(?=\s|$)/g, ' ').replace(/(^|\s)\d{1,4}호(?=\s|$)/g, ' ')
      .replace(/(^|\s)[가-힣A-Za-z0-9·]{2,}(?:로|길)(?:\s*\d+(?:번)?길)?\s*\d+(?:-\d+)?(?=\s|$)/g, ' ').replace(/([가-힣]\d?(?:동|읍|면|리))\s+\d+-?\d*(?:번지)?(?=\s|$)/g, '$1 ').replace(/\s+/g, ' ').trim();
    return s || q; }

  // 자주 틀리게 치는 이름. 자료(1만여 단지)에 한 번도 없는 표기만 왼쪽에 둔다
  var TYPO = [[/레미[안않]|래미않/g, '래미안'], [/푸르지[요호]|프르지오|푸르죠/g, '푸르지오'], [/힐스테이[드츠]|힐스테잇|힐스테이크/g, '힐스테이트'], [/[롯롣]데\s?(?:케슬|캐술|켓슬|케쓸|캐쓸)|롯대\s?캐슬/g, '롯데캐슬'], [/쟈이/g, '자이'], [/아이팍|아이파그|아이팤/g, '아이파크'], [/더[샾샆삽]/g, '더샵'], [/센트래빌|쎈트레빌/g, '센트레빌'], [/꿈의그린/g, '꿈에그린'], [/데시안/g, '데시앙'], [/헤링턴/g, '해링턴'], [/스윗첸/g, '스위첸'], [/핼리오|헬리어/g, '헬리오']];
  // 자료에 두 표기가 섞인 이름은 둘 다 찾는다
  var SAME = [['e편한', '이편한'], ['sk뷰', '에스케이뷰'], ['lh', '엘에이치'], ['lg', '엘지']];
  function spell(q) { var s = q; TYPO.forEach(function (t) { s = s.replace(t[0], t[1]); }); return s; }
  function both(q) { var L = [q], s = q.toLowerCase().replace(/e-\s?편한/g, 'e편한'); SAME.forEach(function (p) { [[0, 1], [1, 0]].forEach(function (d) { if (s.indexOf(p[d[0]]) >= 0) L.push(s.replace(p[d[0]], p[d[1]])); }); }); return L; }
  // 지방 이름을 낱말로 친 때. 「부산동」(오산) 「구미동」(분당) 같은 수도권 동 이름은 걸리지 않는다
  function far(q) { return q.split(/\s+/).some(function (t) { var m = FAR.exec(t); return m && m.index === 0 && /^(특별시|광역시|특별자치시|특별자치도|남도|북도|도|시|군|구)?$/.test(t.slice(m[0].length)); }); }

  // ── 찾기
  function find(q0, limit) {
    var S = root.JJSearch, q = spell(clean(q0)), k = S.norm(q), g = function (x) { return S.norm(x[2] + x[3]); }, seen = {}, H = [], N = [];
    both(q).forEach(function (v) { S.find(v, ROWS, pickOf, function (x) { return x[0]; }, TYPES, 60).forEach(function (h) { var id = h.r[0] + (h.t ? h.t.이름 : ''); if (seen[id]) return; seen[id] = 1; if (h.t) H.push(h); else { h.s = S.score(v, pickOf(h.r)); h.b = Math.round(h.s + Math.min(8, S.norm(h.r[1]).length / 4)); N.push(h); } }); });
    // 같은 정도로 맞으면 도면 있는 단지가 먼저, 그다음이 이름이 더 꼭 맞는 단지
    N.sort(function (a, b) { return b.b - a.b || (b.r[6] ? 1 : 0) - (a.r[6] ? 1 : 0) || b.s - a.s; });
    H = (H.length && N.length && N[0].b >= 65 && root.JJUnit.parse(q) && root.JJUnit.parse(q).bare && S.norm(N[0].r[1]).indexOf(k) >= 0 ? N.concat(H) : H.concat(N)).slice(0, limit);
    // 동·구 이름만 친 때는 도면 있는 단지, 세대수 많은 단지부터
    if (!H.length || (!H[0].t && S.norm(H[0].r[1]).indexOf(k) < 0) || (/[동읍면리가]$/.test(k) && ROWS.some(function (x) { return S.norm(x[3]) === k; }))) { var ks = q.split(' ').map(function (t) { t = S.norm(t); return t.length > 2 ? t.replace(/시$/, '') : t; }).filter(Boolean), A = ROWS.filter(function (x) { var w = g(x); return ks.every(function (t) { return w.indexOf(t) >= 0; }); });
      if (A.length) H = A.sort(function (a, b) { return (b[6] ? 1 : 0) - (a[6] ? 1 : 0) || (b[5] || 0) - (a[5] || 0); }).slice(0, limit).map(function (x) { return { r: x, t: null, n: 0 }; }); }
    return H;
  }
  function search(keep) {
    $('cfFar').hidden = true;
    var q = query(), list = $('cfList'); if (!keep) { SEL = -1; MORE = false; }
    $('cfClear').hidden = !$('cfQ').value;
    if (!OPEN || (keep && !$('cadApt').hidden)) return;   // 뒤늦게 온 자료가 고르던 평형을 닫지 않게
    if (root.JJSearch.norm(q).length < 1) { HIT = []; list.hidden = true; $('cfNone').hidden = true; expand(false); $('cfSay').textContent = ''; return; }
    if (!TYPES && root.JJSearch.unit.parse(q)) root.JJSearch.needTypes(q, '').then(function (t) { if (t && !TYPES) { TYPES = t; search(true); } });
    clearTimeout(idle); if (!REST && q.length > 1) idle = setTimeout(loadRest, 350);
    var lim = MORE ? 40 : 8, H = find(q, lim + 1), more = H.length > lim; H = H.slice(0, lim);
    if (!H.length && (doc.activeElement === $('cfQ') && $('cfQ')._ime) && HIT.length) return;   // 받침이 옮겨 가는 사이(「헬링」→「헬리오」)에는 앞 목록을 그대로 둔다
    HIT = H; SEL = Math.min(SEL, H.length - 1); close();
    if (!H.length) { list.hidden = true; expand(false); if (!REST || ROWS === OPEN) { $('cfNone').hidden = true; if (!REST) loadRest(); if (REST) REST.catch(function () { none(q); }); return; } none(q); return; }
    $('cfNone').hidden = true; list.hidden = false; expand(true); $('cfFar').hidden = !far(q);
    list.innerHTML = H.map(function (h, i) { var x = h.r, U = root.JJUnit;
      return '<li role="option" id="cf' + i + '" data-i="' + i + '" aria-selected="' + (i === SEL) + '"><span class="nm">' + esc(x[1]) + (h.t ? ' <b>' + esc(h.t.이름) + '</b>' : '') + '</span><span class="at">' + esc(x[2] + ' ' + x[3]) + (h.t ? ' · ' + esc(U.sub(h.t)) : (x[4] ? ' · ' + x[4] + '년' : '') + (x[5] ? ' · ' + num(x[5]) + '세대' : '')) + '</span><span class="ct">' + (h.t ? '바로 열기' : x[6] ? '평형 ' + x[6] + '개' : '도면 없음') + '</span></li>'; }).join('') + (more ? '<li role="option" id="cf' + H.length + '" data-more="1" aria-selected="' + (SEL === H.length) + '" class="more">단지 더 보기</li>' : '');
    HIT.more = more; mark(); $('cfSay').textContent = '단지 ' + H.length + '곳' + (more ? ' 넘게' : '') + ' 찾았습니다.';
  }
  function expand(on) { $('cfQ').setAttribute('aria-expanded', on ? 'true' : 'false'); if (!on) $('cfQ').removeAttribute('aria-activedescendant'); }
  function mark() { var L = $('cfList').children; [].forEach.call(L, function (li, i) { li.setAttribute('aria-selected', i === SEL ? 'true' : 'false'); }); if (SEL >= 0 && L[SEL]) { $('cfQ').setAttribute('aria-activedescendant', 'cf' + SEL); if (L[SEL].scrollIntoView) L[SEL].scrollIntoView({ block: 'nearest' }); } else $('cfQ').removeAttribute('aria-activedescendant'); }
  function choose(i) {
    if (busy) return; if (HIT.more && i === HIT.length) { MORE = true; SEL = -1; search(true); return; }
    var h = HIT[i]; if (!h) return; var x = h.r;
    if (h.t) return pick(x[0], x[1], h.t.이름, $('cf' + i));
    if (!x[6]) { OPT.onTypes(x[0], x[1]); return lack(x[1]); }
    if (x[6] === 1) return pick(x[0], x[1], null, $('cf' + i));   // 평형이 하나뿐이면 고를 것이 없다
    OPT.onTypes(x[0], x[1]); types(x[0], x[1]);
  }

  // ── 막힌 길마다 다음 길
  function ways(name) { return '<div class="cf-ways"><button type="button" class="cbtn dark" data-way="file" data-n="' + esc(name || '') + '">평면도 그림·캐드 파일 올리기</button><button type="button" class="cbtn" data-way="draw" data-n="' + esc(name || '') + '">크기만 넣고 직접 그리기</button></div>'; }
  function none(q) {
    var b = $('cfNone'), out = FAR.test(q), house = HOUSE.test(q); b.hidden = false;
    b.innerHTML = '<h2>' + (out ? '서울·경기·인천 아파트만 있습니다' : house ? '주택·빌라·상가 도면은 없습니다' : '「' + esc(q) + '」 단지를 찾지 못했습니다') + '</h2><p>' + (out || house ? '평면도를 올리거나 직접 그려 시작하세요.' : '단지 이름만, 또는 동 이름만 넣어 다시 찾아보세요. 바로 시작하려면 아래에서 고르세요.') + '</p>' + ways('');
    $('cfSay').textContent = b.querySelector('h2').textContent;
  }
  function panel(html) { var b = $('cadApt'); b.hidden = false; b.innerHTML = html; $('cfList').hidden = true; $('cfNone').hidden = true; $('cfFar').hidden = true; expand(false); var h = b.querySelector('h2'); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } top(); }
  function top() { var y = $('cadApt').getBoundingClientRect().top; if (y < 70 || y > root.innerHeight * 0.45) root.scrollTo(0, Math.max(0, y + root.pageYOffset - 84)); }
  function lack(name) { CUR = null; tick++; panel('<h2>' + esc(name || '고르신 단지') + '</h2><p>이 단지 도면은 아직 없습니다. 평면도를 올리거나 직접 그려 시작하세요.</p>' + ways(name)); }
  function fail(why, again, name) { panel('<h2>' + esc(name || '도면을 열지 못했습니다') + '</h2><p role="alert">' + esc(why) + '</p><button type="button" class="cbtn cf-again" id="cfAgain">다시 열기</button><p class="cf-or">기다리지 않고 시작하기</p>' + ways(name)); $('cfAgain').addEventListener('click', again); }
  function close() { CUR = null; tick++; var b = $('cadApt'); b.hidden = true; b.innerHTML = ''; }

  // ── 평형 고르기: 그림은 보이는 것부터 하나씩
  function drawing(p) {
    var g = p.그림 || {}, f = g.틀, x0 = f ? f[0] - 12 : 0, y0 = f ? f[1] - 12 : 0, w = f ? f[2] - f[0] + 24 : p.W, h = f ? f[3] - f[1] + 24 : p.H, s = '<svg viewBox="' + [x0, y0, w, h].join(' ') + '" aria-hidden="true">';
    (p.rooms || []).forEach(function (r) { s += '<polygon points="' + r.pts.map(function (q) { return q.join(','); }).join(' ') + '" fill="' + (r.kind === '욕실' || r.kind === '발코니' || r.kind === '현관' ? '#F1F3EF' : '#fff') + '" stroke="#DCDFD8"/>'; });
    if (g.벽) s += '<path d="' + esc(g.벽) + '" fill="#1C1F1B" fill-rule="' + (g.벽채움 === 'evenodd' ? 'evenodd' : 'nonzero') + '"/>';
    (g.샷시 || []).forEach(function (a) { s += '<rect x="' + Math.min(a[1], a[3]) + '" y="' + Math.min(a[2], a[4]) + '" width="' + Math.abs(a[3] - a[1]) + '" height="' + Math.abs(a[4] - a[2]) + '" fill="#fff" stroke="#6B7067" stroke-width="1.5"/>'; });
    (p.rooms || []).forEach(function (r) { if (!(r.area > 5)) return; var xs = r.pts.map(function (q) { return q[0]; }), ys = r.pts.map(function (q) { return q[1]; }); s += '<text class="rn" x="' + Math.round((Math.min.apply(0, xs) + Math.max.apply(0, xs)) / 2) + '" y="' + Math.round((Math.min.apply(0, ys) + Math.max.apply(0, ys)) / 2) + '" text-anchor="middle" dominant-baseline="middle" font-size="' + (w / 24).toFixed(1) + '" fill="#1C1F1B">' + esc(r.name) + '</text>'; });
    return s + '</svg>';
  }
  function types(code, name) {
    var mine = ++tick, row = rowOf(code) || []; name = name || row[1] || ''; CUR = null;
    panel('<h2>' + esc(name || '우리 집') + '</h2><p role="status">평형을 불러오고 있습니다.</p>');
    return root.JJPlans.list(code).then(function (j) {
      if (mine !== tick) return; var L = j && j.평형 || []; if (!L.length) return lack(name); name = j.단지 || name; CUR = { c: code, n: name, L: L };
      if (!$('cfQ').value) { $('cfQ').value = name; $('cfClear').hidden = false; }
      var f = function (t, k) { return 'data/cad/' + encodeURIComponent(code + '_' + t.이름) + '.' + k; }, m2 = L.map(function (t) { return Math.floor(t.전용 || 0); }).filter(function (v, i, A) { return v && A.indexOf(v) === i; }).sort(function (a, b) { return a - b; });
      panel('<h2>' + esc(name) + '</h2><p>우리 집 평형을 누르세요.</p>' +
        (L.length > AUTO && m2.length > 1 ? '<div class="cf-m2" role="group" aria-label="전용면적으로 좁히기"><span>전용</span>' + m2.map(function (v) { return '<button type="button" data-m2="' + v + '" aria-pressed="false">' + v + '㎡</button>'; }).join('') + '</div>' : '') + '<ul class="cf-types"></ul>' +
        '<details class="cf-more"><summary>오토캐드 파일로 받기 (전문가용)</summary><table><tbody>' + L.map(function (t) { var nm = esc(name + '_' + t.이름); return '<tr><th scope="row">' + esc(t.이름) + '</th><td><a href="' + f(t, 'dwg') + '" download="' + nm + '.dwg">오토캐드(.dwg)</a></td><td><a href="' + f(t, 'dxf') + '" download="' + nm + '.dxf">교환용(.dxf)</a></td></tr>'; }).join('') + '</tbody></table></details>' +
        '<p class="cf-or">우리 집 평형이 없으면</p>' + ways(name));
      units(0);
    }, function (e) { if (mine !== tick) return; if (e && e.st === 404) return lack(name); fail(root.JJPlans.why(e), function () { types(code, name); }, name); });
  }
  // 평형 줄. m2 = 전용면적으로 좁힌 값(0 이면 모두)
  function units(m2) {
    var n = 0; $('cadApt').querySelector('.cf-types').innerHTML = CUR.L.map(function (t, i) { if (m2 && Math.floor(t.전용 || 0) !== m2) return ''; n++;
      return '<li><button type="button" class="ty" data-i="' + i + '"><span class="pic" data-p="' + i + '"></span><span class="tx"><b>' + esc(t.이름) + '</b><span>' + esc(root.JJUnit.sub(t)) + '</span><span>방 ' + (t.방 || 0) + ' · 욕실 ' + (t.욕실 || 0) + '</span>' + (t.등급 ? '<span class="gr">자동 변환본 · ' + esc(t.등급) + '</span>' : '') + '</span></button>' + (n > AUTO ? '<button type="button" class="see" data-see="' + i + '" aria-label="' + esc(t.이름) + ' 도면 그림 보기">그림 보기</button>' : '') + '</li>'; }).join('');
    pics(tick);
  }
  var queue = [], drawingNow = false;
  function pic(mine, i) { if (mine !== tick || !CUR) return Promise.resolve(); var el = $('cadApt').querySelector('[data-p="' + i + '"]'); if (!el || el._on) return Promise.resolve(); el._on = 1; el.classList.add('wait');
    return root.JJPlans.view(CUR.c, { i: i }).then(function (d) { if (mine !== tick) return; el.classList.remove('wait'); el.innerHTML = root.JJMark ? root.JJGate(drawing(d.plan)) : ''; if (!root.JJMark) el.textContent = '그림 없음'; }, function (e) { if (mine !== tick) return; el.classList.remove('wait'); el.textContent = e && e.st === 429 ? '잠시 뒤에' : '그림 없음'; if (e && e.st === 429) queue = []; }); }   // 표식 도구가 없으면 그림을 보이지 않는다
  function run(mine) { if (drawingNow || !queue.length) return; drawingNow = true; pic(mine, queue.shift()).then(function () { drawingNow = false; run(tick); }); }
  function pics(mine) { queue = []; var add = function (i) { if (queue.indexOf(i) < 0) queue.push(i); run(mine); }, L = [].slice.call($('cadApt').querySelectorAll('[data-p]')).slice(0, AUTO);
    if (!root.IntersectionObserver) return L.forEach(function (el, i) { add(i); });
    var io = new IntersectionObserver(function (es) { if (mine !== tick) { io.disconnect(); return; } es.forEach(function (x) { if (x.isIntersecting) { io.unobserve(x.target); add(Number(x.target.getAttribute('data-p'))); } }); }, { rootMargin: '120px' }); L.forEach(function (el) { io.observe(el); }); }

  // ── 고른 평형 열기. want = 평형 이름(없으면 첫 평형) 또는 순번
  //   pick = 손님이 평형을 누른 때(쉬운 화면이 있으면 그리로) · go = 편집기로 바로
  function pick(code, name, want, el) { go(code, name, want, el, OPT.easy); }
  function go(code, name, want, el, easy) {
    if (busy) return; busy = true; if (el) { el.setAttribute('aria-busy', 'true'); el.classList.add('busy'); } $('cfSay').textContent = '도면을 여는 중입니다.';
    var end = function () { busy = false; if (el) { el.removeAttribute('aria-busy'); el.classList.remove('busy'); } }, hold = tick;
    return root.JJPlans.list(code).then(function (j) {
      var L = j.평형 || [], i = typeof want === 'number' ? want : 0; if (typeof want === 'string') { i = -1; L.forEach(function (t, k) { if (String(t.이름) === want) i = k; }); }
      if (!L.length) { var e0 = new Error('없음'); e0.st = 404; throw e0; } if (i < 0 || !L[i]) { end(); OPT.onTypes(code, name); return types(code, name); }
      var row = rowOf(code) || []; if (hold !== tick) { end(); return; } if (easy) return easy({ code: code, name: j.단지 || name, type: L[i], i: i, at: [row[2], row[3]].filter(Boolean).join(' '), still: function () { return hold === tick; } }).then(end);
      return root.JJPlans.cad(code, i).then(function (p) { end(); if (hold !== tick) return; OPT.open({ code: code, name: j.단지 || name, type: L[i], plan: p }); });
    }).catch(function (e) { end(); if (hold !== tick) return; if (e && e.st === 404) return lack(name); fail(root.JJPlans.why(e), function () { go(code, name, want, $('cfAgain'), easy); }, name); });
  }

  function mount(opt) {
    OPT = opt; var q = $('cfQ'), list = $('cfList');
    q.addEventListener('compositionstart', function () { q._ime = 1; }); q.addEventListener('compositionend', function () { q._ime = 0; search(); });
    q.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(search, 90); });
    q.addEventListener('keydown', function (e) {
      if (e.isComposing || e.keyCode === 229) return; var n = HIT.length + (HIT.more ? 1 : 0), on = !list.hidden && n;
      if (on && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { e.preventDefault(); SEL = e.key === 'ArrowDown' ? (SEL + 1) % n : SEL <= 0 ? n - 1 : SEL - 1; mark(); }
      else if (e.key === 'Enter') { e.preventDefault(); clearTimeout(timer); var s = SEL; if (s < 0) search(); if (HIT.length && !list.hidden) choose(s < 0 ? 0 : s); }
      else if (e.key === 'Escape') { if (q.value) { e.preventDefault(); q.value = ''; search(); close(); } } });
    list.addEventListener('mousedown', function (e) { e.preventDefault(); });
    list.addEventListener('click', function (e) { var li = e.target.closest('li'); if (li) choose([].indexOf.call(list.children, li)); });
    $('cfClear').addEventListener('click', function () { q.value = ''; search(); close(); q.focus(); });
    $('cfReload').addEventListener('click', loadOpen);
    $('cadApt').addEventListener('click', function (e) {
      var a = e.target.closest('a[href^="data/cad/"]'); if (a) { e.preventDefault(); OPT.file(a); return; }
      var v = e.target.closest('[data-m2]'); if (v && CUR) { var on = v.getAttribute('aria-pressed') !== 'true'; [].forEach.call(v.parentNode.querySelectorAll('button'), function (b) { b.setAttribute('aria-pressed', b === v && on ? 'true' : 'false'); }); units(on ? Number(v.getAttribute('data-m2')) : 0); return; }
      var s = e.target.closest('[data-see]'); if (s) { s.hidden = true; pic(tick, Number(s.getAttribute('data-see'))); return; }
      var b = e.target.closest('.ty'); if (b && CUR) pick(CUR.c, CUR.n, Number(b.getAttribute('data-i')), b); });
    $('pane1').addEventListener('click', function (e) { var w = e.target.closest('[data-way]'); if (w) OPT.way(w.getAttribute('data-way'), w.getAttribute('data-n') || ''); });
    loadOpen();
    return { home: function () { close(); search(true); }, types: types, open: go, pick: pick, fail: fail };
  }
  root.JJCadFind = { mount: mount };
})(window);
