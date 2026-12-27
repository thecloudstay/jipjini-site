/* 끼워 넣기 화면. 부모 창과 주고받는 신호 형식은 docs/끼워넣기_설명.md */
(function () {
  'use strict';
  var API = /^http:\/\/127\.0\.0\.1:/.test(location.origin) ? 'http://127.0.0.1:8802/' : 'https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/jj-embed';
  var $ = function (i) { return document.getElementById(i); }, FLOOR = '마루 까는 곳', BAL = '발코니';
  var ticket = '', PARENT = '', waiting = [], APT = null, C = '', TI = -1, T = null, Z = null, IMG = null, on = {}, open_ = false, focus = 0, goods = [], gi = 0, gnote = '', btn = '이 넓이로 견적 받기', seq = 0, busy = false;
  function el(t, txt, cls) { var e = document.createElement(t); if (txt != null) e.textContent = txt; if (cls) e.className = cls; return e; }
  function won(n) { return n.toLocaleString('ko-KR') + '원'; }
  function m2(n) { return n.toFixed(2) + '㎡'; }
  function cent(L) { return L.reduce(function (a, r) { return a + Math.round(r.넓이 * 100); }, 0) / 100; }
  function uid() { var a = crypto.getRandomValues(new Uint8Array(16)); return Array.prototype.map.call(a, function (b) { return (b + 256).toString(16).slice(1); }).join(''); }
  var mem = {}, box = { get: function (k) { try { return localStorage.getItem(k); } catch (_e) { return mem[k] || null; } }, set: function (k, v) { mem[k] = v; try { localStorage.setItem(k, v); } catch (_e) {} } };
  var visitor = box.get('jj_v'); if (!/^[0-9a-f]{32}$/.test(visitor || '')) { visitor = uid(); box.set('jj_v', visitor); }

  // ── 부모 창
  function tell(m) { m.집지니 = 1; if (PARENT) parent.postMessage(m, PARENT); }   // 등록된 홈페이지 주소로만 보낸다
  function off(t) { $('app').hidden = true; $('off').textContent = t; $('off').hidden = false; }
  addEventListener('message', function (e) {
    var d = e.data; if (e.source !== parent || parent === window || !d || d.집지니 !== 1) return;
    if (!PARENT) {   // 처음 한 번: 표를 서버에 물어 등록된 주소를 받고, 말을 건 창의 실제 주소와 같은지 본다
      if (d.신호 === '안됨') return off('이 홈페이지에서는 열 수 없습니다.');
      if (d.신호 !== '시작' || typeof d.표 !== 'string') return;
      ticket = d.표; return call('me').then(function (j) { if (j.출처 !== e.origin) { ticket = ''; return off('이 홈페이지에서는 열 수 없습니다.'); } PARENT = e.origin; start(d); }, function () { ticket = ''; off('지금은 열 수 없습니다. 잠시 뒤 다시 열어 주세요.'); });
    }
    if (e.origin !== PARENT) return;
    if (d.신호 === '새표' && typeof d.표 === 'string') { ticket = d.표; waiting.splice(0).forEach(function (f) { f(); }); }
    else if (d.신호 === '단가') { prices(d.단가); sum(); }
    else if (d.신호 === '찾기') preset(d.찾기);
  });
  function call(m, p, body) {
    var u = API + '?m=' + m; Object.keys(p || {}).forEach(function (k) { u += '&' + k + '=' + encodeURIComponent(p[k]); });
    var go = function () { return fetch(u, { method: body ? 'POST' : 'GET', headers: body ? { 'x-jj-ticket': ticket, 'Content-Type': 'application/json' } : { 'x-jj-ticket': ticket }, body: body ? JSON.stringify(body) : undefined, credentials: 'omit' }); };
    return go().then(function (r) {
      if (r.status !== 401 || !PARENT) return r;
      return new Promise(function (ok, no) { waiting.push(ok); tell({ 신호: '표지남' }); setTimeout(function () { no(new Error('표')); }, 8000); }).then(go);   // 표가 지났으면 새로 받아 한 번 더
    }).then(function (r) { if (!r.ok) { var e = new Error(r.status); e.st = r.status; throw e; } return r.json(); });
  }
  function why(e) { return e.st === 429 ? '너무 많이 열었습니다. 잠시 뒤 다시 열어 주세요.' : '불러오지 못했습니다. 다시 눌러 주세요.'; }

  // ── 고객사가 넘긴 값. 글자는 모두 글자로만 넣고 숫자는 범위를 본다
  function num(v, a, b) { v = Number(v); return isFinite(v) && v >= a && v <= b ? v : null; }
  function prices(p) {
    var keep = goods[gi] && goods[gi].번호; goods = ((p && Array.isArray(p.상품) && p.상품) || []).slice(0, 50).map(function (g) { return { 번호: String(g.번호 == null ? '' : g.번호).slice(0, 40), 이름: String(g.이름 || '').slice(0, 40), 단가: num(g.단가, 1, 1e7), 여유율: num(g.여유율 || 0, 0, 30), 상자넓이: g.상자넓이 == null ? null : num(g.상자넓이, 0.05, 100) }; })
      .filter(function (g) { return g.이름 && g.단가 && g.여유율 != null; });
    var want = p && p.고른상품 != null ? String(p.고른상품) : keep; gi = Math.max(0, goods.map(function (g) { return g.번호; }).indexOf(want)); gnote = String((p && p.안내) || '').slice(0, 60);
    $('goods').replaceChildren.apply($('goods'), goods.map(function (g, i) { var o = el('option', g.이름 + '  ' + won(g.단가) + '/㎡'); o.value = i; return o; })); $('goods').value = gi; $('goodsp').hidden = !goods.length;
  }
  function price(a) {
    var g = goods[gi]; if (!g || !(a > 0)) return null; var need = Math.round(a * (100 + g.여유율)) / 100;
    if (!g.상자넓이) return { 상품: g.번호, 이름: g.이름, 단가: g.단가, 여유율: g.여유율, 필요넓이: need, 상자: null, 금액: Math.round(need * g.단가) };
    var n = Math.ceil(need / g.상자넓이 - 1e-9); return { 상품: g.번호, 이름: g.이름, 단가: g.단가, 여유율: g.여유율, 필요넓이: need, 상자: n, 금액: Math.round(n * g.상자넓이 * g.단가) };
  }
  function look(s) {
    var c = s && /^#[0-9a-f]{6}$/i.test(s.색 || '') ? s.색 : null; if (!c) return;
    var L = [1, 3, 5].map(function (i) { var v = parseInt(c.substr(i, 2), 16) / 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }), y = .2126 * L[0] + .7152 * L[1] + .0722 * L[2];
    document.documentElement.style.setProperty('--c', c); document.documentElement.style.setProperty('--on', 1.05 / (y + .05) >= 4.5 ? '#fff' : '#111');
  }
  function start(d) { look(d.모양); prices(d.단가); if (typeof d.단추 === 'string' && d.단추.trim()) btn = d.단추.trim().slice(0, 20); $('done').textContent = btn; $('off').hidden = true; $('app').hidden = false; preset(d.찾기); flush(); }
  function preset(q) { if (typeof q !== 'string' || !q.trim()) return; $('q').value = q.slice(0, 60); step(1); find(); }

  // ── 1 단지 찾기
  function step(n) { $('s1').hidden = n !== 1; $('s2').hidden = n === 1; $('tb').hidden = n !== 2; $('tp').hidden = n !== 3; $('s3').hidden = n !== 3; $('re2').hidden = !APT || APT.주택형.length < 2; }
  function find() {
    var q = $('q').value.trim(), me = ++seq; if (q.replace(/\s/g, '').length < 2) { $('hits').replaceChildren(); $('fm').textContent = q ? '두 글자 넘게 적어 주세요.' : ''; return; }
    call('find', { q: q }).then(function (j) { if (me !== seq) return;
      $('fm').textContent = !j.목록.length ? '찾지 못했습니다. 아파트 이름이나 도로명 주소로 적어 주세요.' : j.비슷 ? '꼭 맞는 곳이 없어 비슷한 단지를 보여 드립니다.' : '';
      $('hits').replaceChildren.apply($('hits'), j.목록.map(function (r) { var li = el('li'), b = el('button'); b.type = 'button'; b.append(el('b', r.이름), el('span', r.주소)); b.onclick = function () { apt(r.c); }; li.append(b); return li; }));
    }).catch(function (e) { if (me === seq) $('fm').textContent = why(e); });
  }
  var tm; $('q').oninput = function () { clearTimeout(tm); tm = setTimeout(find, 350); };
  $('ff').onsubmit = function (e) { e.preventDefault(); clearTimeout(tm); find(); };

  // ── 2 주택형
  function sub(t) { return '전용 ' + Number(t.전용).toFixed(2) + '㎡ · 약 ' + t.평 + '평'; }
  function apt(c) {
    var me = ++seq; call('types', { c: c }).then(function (j) { if (me !== seq) return; APT = j; C = c; T = null; $('an').textContent = j.단지; $('aa').textContent = j.주소;
      var L = j.주택형.slice().sort(function (a, b) { return a.전용 - b.전용 || (a.이름 < b.이름 ? -1 : 1); });
      $('types').replaceChildren.apply($('types'), L.map(function (t) { var li = el('li'), b = el('button'); b.type = 'button'; b.dataset.i = t.i; b.append(el('b', t.이름)); if (t.등급 !== '정식') b.append(el('span', '검수 전', 'tag')); b.append(el('span', sub(t))); b.onclick = function () { type(t.i); }; li.append(b); return li; }));
      step(2); if (L.length === 1) type(L[0].i); else $('th').focus({ preventScroll: true });
    }).catch(function (e) { $('fm').textContent = why(e); });
  }
  $('re1').onclick = function () { seq++; step(1); $('q').focus(); $('q').select(); };
  $('re2').onclick = function () { seq++; step(2); $('th').textContent = '주택형을 고르세요'; $('th').focus({ preventScroll: true }); };
  function type(i) {
    var me = ++seq; $('th').textContent = '주택형을 고르세요';
    call('plan', { c: C, i: i }).then(function (j) { var im = new Image(); im.onload = function () { if (me !== seq) return; show(i, j, im); }; im.src = 'data:image/png;base64,' + j.그림값; })
      .catch(function (e) { if (me === seq) $('th').textContent = why(e); });
  }

  // ── 3 도면. 서버가 주는 것은 벽 그림 한 장과 거친 격자(칸마다 방 번호)뿐이고 방 좌표는 없다
  function show(i, j, im) {
    j.방.forEach(function (r) { var p = r.표; if (p && typeof p[0] === 'number') r.표 = [[p[0], p[1], p[2], p[3]], [p[0], p[1], p[2], p[3]], [p[0], p[1], p[2], p[4] || p[3]]]; });   // 이름표 자리를 하나만 적던 앞선 판 자료
    TI = i; T = j; IMG = im; on = {}; open_ = false; focus = 0; Z = grid(j.격자); $('tn').textContent = j.이름; $('ta').textContent = sub(j); $('pend').hidden = j.등급 === '정식'; $('dm').textContent = '';
    $('cv').width = im.width; $('cv').height = im.height; $('cv').setAttribute('aria-label', APT.단지 + ' ' + j.이름 + ' 도면. 방은 아래 목록에서도 고를 수 있습니다.'); $('all').hidden = !j.방.some(function (r) { return r.마루; });
    list(); step(3); sum(); $('ph').focus({ preventScroll: true });
  }
  function grid(g) { var b = atob(g.값), a = new Uint8Array(g.가 * g.세), n = 0; for (var k = 0; k < b.length; k += 2) { var v = b.charCodeAt(k), l = b.charCodeAt(k + 1); a.fill(v, n, n + l); n += l; } return { w: g.가, h: g.세, a: a }; }
  function room(id) { return T.방.filter(function (r) { return r.번호 === id; })[0]; }
  function isB(r) { return r.종류 === BAL; }
  var pad = document.createElement('canvas');
  function paint() {
    var cv = $('cv'), x = cv.getContext('2d'), s = pad; s.width = Z.w; s.height = Z.h; var p = s.getContext('2d'), d = p.createImageData(Z.w, Z.h), c = getComputedStyle(document.documentElement).getPropertyValue('--c').trim(), col = [1, 3, 5].map(function (i) { return parseInt(c.substr(i, 2), 16); }), K = {};
    T.방.forEach(function (r) { K[r.번호] = on[r.번호] ? col.map(function (v) { return Math.round(255 - (255 - v) * .34); }) : r.마루 ? [255, 255, 255] : isB(r) ? [238, 239, 240] : [247, 247, 248]; });
    for (var i = 0; i < Z.a.length; i++) { var k = K[Z.a[i]]; if (k) { d.data[i * 4] = k[0]; d.data[i * 4 + 1] = k[1]; d.data[i * 4 + 2] = k[2]; d.data[i * 4 + 3] = 255; } }
    p.putImageData(d, 0, 0); x.clearRect(0, 0, cv.width, cv.height); x.imageSmoothingEnabled = false; x.drawImage(s, 0, 0, cv.width, cv.height);
    var sx = cv.width / Z.w, sy = cv.height / Z.h, line = function (test) { x.beginPath(); for (var r = 0; r < Z.h; r++) for (var q = 0; q < Z.w; q++) { var v = Z.a[r * Z.w + q], a = q + 1 < Z.w ? Z.a[r * Z.w + q + 1] : 0, b = r + 1 < Z.h ? Z.a[(r + 1) * Z.w + q] : 0; if (v !== a && test(v, a)) { x.moveTo((q + 1) * sx, r * sy); x.lineTo((q + 1) * sx, (r + 1) * sy); } if (v !== b && test(v, b)) { x.moveTo(q * sx, (r + 1) * sy); x.lineTo((q + 1) * sx, (r + 1) * sy); } } x.stroke(); };
    x.strokeStyle = '#b9bdc1'; x.lineWidth = 2; line(function (a, b) { return a && b; });   // 벽이 없는 곳에서 방이 나뉘는 자리
    x.drawImage(IMG, 0, 0); if (focus) { x.strokeStyle = c; x.lineWidth = 9; line(function (a, b) { return a === focus || b === focus; }); }
    labels();
  }
  function labels() {
    var W = $('cv').clientWidth, H = $('cv').clientHeight; if (!W || !T) return;
    $('labs').replaceChildren.apply($('labs'), T.방.filter(function (r) { return r.표; }).map(function (r) {
      var n = r.이름, a = r.넓이.toFixed(1) + '㎡', wd = function (t, f) { return t.split('').reduce(function (s, c) { return s + (c > '\u1100' && c !== '㎡' ? .96 : .6); }, 0) * f; }, ck = on[r.번호] ? '✓ ' : '', px = r.표.map(function (b) { return [b[2] / Z.w * W, b[3] / Z.h * H]; }), k, fs, big = function (L, f) { return L.filter(f)[0]; };
      if ((fs = big([15, 14, 13, 12, 11], function (f) { return Math.max(wd(n, f), wd(a, f * .88)) <= px[0][0] && f * 2.2 <= px[0][1]; }))) k = 0; else if ((fs = big([14, 13, 12, 11, 10], function (f) { return wd(n, f) <= px[1][0] && f * .95 <= px[1][1]; }))) k = 1; else if ((fs = big([13, 12, 11, 10], function (f) { return f <= px[2][0] && n.length * f * 1.02 <= px[2][1]; }))) k = 2; else return null;
      var e = el('span', (k < 2 && wd(ck + n, fs) <= px[k][0] + 2 ? ck : '') + n, ck ? 'on' : ''); if (!k) e.append(el('i', a)); e.style.cssText = 'left:' + r.표[k][0] + '%;top:' + r.표[k][1] + '%;font-size:' + fs + 'px' + (k === 2 ? ';writing-mode:vertical-rl;text-orientation:upright' : ''); return e;
    }).filter(Boolean));
  }
  $('cv').onclick = function (e) {
    var b = $('cv').getBoundingClientRect(), q = Math.floor((e.clientX - b.left) / b.width * Z.w), r = Math.floor((e.clientY - b.top) / b.height * Z.h), id = 0;
    for (var d = 0; d < 3 && !id; d++) for (var y = -d; y <= d && !id; y++) for (var x = -d; x <= d && !id; x++) if (q + x >= 0 && q + x < Z.w && r + y >= 0 && r + y < Z.h) id = Z.a[(r + y) * Z.w + q + x];   // 벽을 누르면 가장 가까운 방
    if (id) toggle(id);
  };
  function toggle(id) { var r = room(id); if (!r) return; if (isB(r) && !open_) { open_ = true; on[id] = true; } else { on[id] = !on[id]; if (!isB(r) && open_ && on[id]) linked(id); if (!isB(r) && !on[id]) T.방.forEach(function (b) { if (isB(b) && b.붙은방 === id) on[b.번호] = false; }); } changed(); }
  function linked(id) { T.방.forEach(function (b) { if (isB(b) && b.붙은방 && (id ? b.붙은방 === id : on[b.붙은방])) on[b.번호] = true; }); }   // 붙은 방 자료가 있으면 그 방의 발코니를 같이 고른다
  function changed() { list(); sum(); tell({ 신호: '고름', 값: value() }); }
  $('all').onclick = function () { T.방.forEach(function (r) { if (!isB(r)) on[r.번호] = !!r.마루; }); if (open_) linked(); changed(); };
  $('none').onclick = function () { on = {}; changed(); };

  function list() {
    var act = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.k : null, L = $('list'), G = [[FLOOR, T.방.filter(function (r) { return r.마루; })], ['그 밖', T.방.filter(function (r) { return !r.마루 && !isB(r); })], [BAL, T.방.filter(isB)]];
    L.replaceChildren();
    G.forEach(function (g) { if (!g[1].length) return; var u = el('ul'); u.setAttribute('aria-label', g[0]); L.append(el('h3', g[0]));
      if (g[0] === BAL) { L.append(row('open', '발코니를 텄어요', null, open_, function () { open_ = !open_; if (open_) linked(); else g[1].forEach(function (r) { on[r.번호] = false; }); changed(); }, 'open')); }
      g[1].forEach(function (r) { var li = el('li'), b = isB(r); if (b && !open_) { var p = el('label', r.이름); p.append(el('em', m2(r.넓이))); p.style.cursor = 'default'; li.append(p); } else { li.append(row('r' + r.번호, r.이름, r, !!on[r.번호], function () { toggle(r.번호); }, '', b && r.붙은방 && room(r.붙은방) ? room(r.붙은방).이름 + '에 더함' : '')); } u.append(li); }); L.append(u); });
    if (act) { var f = L.querySelector('[data-k="' + act + '"]'); if (f) f.focus({ preventScroll: true }); }
  }
  function row(k, name, r, v, f, cls, more) { var l = el('label', null, cls), c = el('input'), s = el('span', name); c.type = 'checkbox'; c.checked = v; c.dataset.k = k; c.onchange = f; if (more) s.append(el('small', more)); l.append(c, s); if (r) { l.append(el('em', m2(r.넓이))); c.onfocus = function () { if (c.matches(':focus-visible')) { focus = r.번호; paint(); } }; c.onblur = function () { if (focus === r.번호) { focus = 0; paint(); } }; } return l; }

  // ── 합계와 바깥으로 보내는 값
  function value() {
    var R = T.방.filter(function (r) { return on[r.번호] && !isB(r); }), B = T.방.filter(function (r) { return on[r.번호] && isB(r); }), a = cent(R), b = cent(B), t = Math.round((a + b) * 100) / 100, pick = function (r) { var o = { 번호: r.번호, 이름: r.이름, 종류: r.종류, 넓이: r.넓이 }; if (isB(r)) o.붙은방 = r.붙은방 || null; return o; };
    return { 단지번호: C, 단지: APT.단지, 주소: APT.주소, 주택형: T.이름, 주택형순번: TI, 전용면적: T.전용, 등급: T.등급, 방: R.map(pick), 발코니: B.map(pick), 방넓이: a, 발코니넓이: b, 넓이합: t, 자재: price(t) };
  }
  function sum() {
    if (!T) return; var v = value(), p = v.자재, L = []; $('area').textContent = m2(v.넓이합); $('moneyp').hidden = !goods.length; $('money').textContent = p ? won(p.금액) : '0원';
    if (v.발코니넓이) L.push('방 ' + m2(v.방넓이) + ' + 튼 발코니 ' + m2(v.발코니넓이)); if (p && (p.여유율 || p.상자)) L.push((p.여유율 ? '여유분 ' + p.여유율 + '% 넣어 ' : '') + m2(p.필요넓이) + (p.상자 ? ', ' + p.상자 + '상자' : '')); $('how').textContent = L.join(' · '); $('gn').textContent = p ? gnote : ''; $('done').disabled = busy || !(v.넓이합 > 0); $('dm').textContent = ''; paint();
  }
  $('goods').onchange = function () { gi = Number($('goods').value) || 0; sum(); tell({ 신호: '고름', 값: value() }); };
  $('done').onclick = function () {
    if (busy) return; var v = value(), body = { 확정: uid(), 방문자: visitor, c: C, i: TI, 방: v.방.map(function (r) { return r.번호; }), 발코니: v.발코니.map(function (r) { return r.번호; }) }; busy = true; $('done').disabled = true;
    var end = function (no) { busy = false; $('done').disabled = false; v.확정번호 = no; tell({ 신호: '확정', 값: v }); $('dm').textContent = '고른 넓이 ' + m2(v.넓이합) + '를 넘겼습니다.'; };
    call('done', {}, body).then(function (j) { end(j.번호); }, function (e) { if (!e.st || e.st >= 429) keep(body); end(null); });   // 서버가 끊겨도 고객 흐름은 멈추지 않는다. 기록은 남겨 두었다 다시 보낸다
  };
  function keep(b) { var L = saved(); L.push(b); box.set('jj_wait', JSON.stringify(L.slice(-20))); setTimeout(flush, 30000); }
  function saved() { try { var L = JSON.parse(box.get('jj_wait') || '[]'); return Array.isArray(L) ? L : []; } catch (_e) { return []; } }
  function flush() { var L = saved(); if (!L.length || !PARENT) return; box.set('jj_wait', '[]'); L.forEach(function (b) { call('done', {}, b).catch(function (e) { if (!e.st || e.st >= 429) keep(b); }); }); }

  // ── 높이를 부모에 알린다(부모가 아직 확인되지 않았으면 값 없는 「준비」만)
  var last = 0; function height() { var h = Math.ceil(Math.max($('app').offsetHeight, $('off').offsetHeight)) + 8; if (h !== last && PARENT) { last = h; tell({ 신호: '높이', 값: h }); } }
  if (window.ResizeObserver) { new ResizeObserver(height).observe($('app')); new ResizeObserver(function () { if (T) labels(); }).observe($('cv')); }
  if (parent === window) off('등록된 홈페이지 안에서만 열립니다.'); else parent.postMessage({ 집지니: 1, 신호: '준비' }, '*');
})();
