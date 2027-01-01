/* 집지니 CAD (2026-11-11) — 공개 쪽 cad.html 의 걸음 이어 주기
   2026-12-30 대표 「고객이 사용하기 편하게, 단지검색 크게」: 첫 화면은 단지 찾기(assets/cad_find.js)다. 단지 → 평형을 누르면 확인 걸음 없이 곧장 편집기로 간다. 그림 올리기만 아래 흐름을 탄다.
   올리기 흐름: ① 도면 그림 올리기 → ② JJPlanTools.analyze 로 방 나누기 + JJPlanStyle 로 다시 그려 보여 주기 → ③ 편집기(assets/cad_editor.js — 콘솔 도면 편집기와 같은 화면)에서 공종 기호·수량표·작업지시서
   편집기는 「분석 결과(방 다각형 목록)」만 있으면 시작한다: JJCad.open({ rooms:[{ name, kind, area, pts }], W, H, mmpp, sum, 창, 문, 외곽, 치수줄 })
     → 올리기 걸음과 떨어져 있어, 나중에 「우리 집 검색」으로 미리 다시 그려 둔 도면을 받아도 같은 편집기를 그대로 쓴다.
   지키는 선: 올린 원본 그림은 이 기기 밖으로 보내지 않고 보관하지도 않는다(다시 그린 도면 자료와 표시만 localStorage 에 둔다). 인쇄·저장물에는 다시 그린 도면만 들어간다. 바깥 꾸러미 없음. */
(function (root) {
  var KEY = 'jj_cad_v2', KEEP = 'jj_cad_keep', KEEPN = 5, OLDKEY = 'jj_cad_v1', VER = '20270101a', REQ_URL = 'https://script.google.com/macros/s/AKfycbzxm4mmZs1yVJPa3T-wb0cdJbEUMPYl6dDKtQNSNmJy4nEsCholrEnPAN8e0JfAtOV99A/exec?type=request_form', doc = document, $ = function (id) { return doc.getElementById(id); };
  var S = { state: null, file: null, pending: null, src: null, name: '' }, F = null;   // src = 지금 도면이 온 곳 { c 단지코드, g 등급 }, name = 도면 없는 단지에서 올리기·그리기로 넘어온 단지 이름
  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function ev(name, prm) { try { if (root.gtag) root.gtag('event', name, prm || {}); } catch (e) {} }
  // 캐드 파일 내려받기 기록(2026-11-12 10단계 1차): 어느 파일을 몇 번 받는지 방문 통계에 남긴다 — 같은 기기에서 하루 몇 개 받는지도 센다(이 기기 안에만)
  // 10단계 1차: 캐드 파일은 콘솔 문지기(cad_file.gs)를 거친다 — 기기별 하루 한도·기록, 2분짜리 주소. 문지기가 아직 파일을 못 받았거나(창고 채우는 중) 닿지 않으면 예전처럼 바로 받는다
  function devId() { try { var k = 'jj_dev', v = localStorage.getItem(k); if (!v) { v = Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem(k, v); } return v; } catch (e) { return 'nols'; } }
  // 주소에 도면·견적·의뢰 번호가 있으면(콘솔이 여는 링크) 내보내는 파일의 표식에 넣는다. 모양이 다른 값은 JJMark 가 버린다
  try { var MQ = new URLSearchParams(location.search), MID = ['plan', 'q', 'rid', 'id'].map(function (k) { return MQ.get(k) || ''; }).filter(function (v) { return root.JJMark && root.JJMark.clean(v); })[0]; if (MID) root.JJMark.set({ id: MID }); } catch (_m) {}
  function gateDl(a) { var href = a.getAttribute('href'), f = decodeURIComponent(href.split('/').pop()), name = a.getAttribute('download') || f, direct = function () { var x = doc.createElement('a'); x.href = href; x.download = name; doc.body.appendChild(x); x.click(); x.remove(); };
    dlLog(href); toast('파일을 준비하고 있습니다…');
    var done = false, t = setTimeout(function () { if (!done) { done = true; direct(); } }, 12000);
    fetch(REQ_URL.replace(/\?type=.*$/, '?type=cad_file&f=' + encodeURIComponent(f) + '&d=' + encodeURIComponent(devId()))).then(function (r) { return r.json(); }).then(function (j) { if (done) return; done = true; clearTimeout(t);
      if (j && j.ok && j.url) { var x = doc.createElement('a'); x.href = j.url; x.download = name; doc.body.appendChild(x); x.click(); x.remove(); return; }
      if (j && j.why === '한도') { ev('cad_file_limit'); toast('오늘 받을 수 있는 캐드 파일(' + (j.limit || 5) + '개)을 다 받으셨습니다. 업체 이용은 상담으로 문의해 주세요.'); return; }
      direct(); }, function () { if (!done) { done = true; clearTimeout(t); direct(); } }); }
  function dlLog(href) { try { var d = new Date().toISOString().slice(0, 10), k = 'jj_dl_' + d, n = (+localStorage.getItem(k) || 0) + 1; localStorage.setItem(k, n); ev('cad_file_download', { file: decodeURIComponent(String(href).split('/').pop()), today_count: n }); if (n >= 10) ev('cad_file_download_bulk', { today_count: n }); } catch (e) {} }
  function r1(v) { return Math.round(v * 10) / 10; }
  var toastT = 0;
  function toast(t, ms) { var el = $('cadToast'); el.textContent = t; el.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(function () { el.classList.remove('on'); }, ms || 3200); }
  function later(t, ms) { if (!doc.hidden) return toast(t, ms); var f = function () { if (doc.hidden) return; doc.removeEventListener('visibilitychange', f); toast(t, ms); }; doc.addEventListener('visibilitychange', f); }   // 의뢰서 창을 보고 돌아왔을 때 보이게
  function today() { var d = new Date(); return d.getFullYear() + '. ' + (d.getMonth() + 1) + '. ' + d.getDate() + '.'; }

  // ───── 보관(이 기기에만) ─────
  // 자리가 모자라면 보관해 둔 앞선 작업을 오래된 것부터 지우고 다시 담는다. 기기 저장이 막혀 있어도 화면은 그대로 돈다
  function put(k, v) { for (;;) { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { var L = kept(); if (k === KEEP) { if (!v.length) return false; v = v.slice(0, -1); continue; } if (!L.length) return false; try { localStorage.setItem(KEEP, JSON.stringify(L.slice(0, -1))); } catch (x) { try { localStorage.removeItem(KEEP); } catch (y) {} return false; } } } }
  function save() { if (!S.state) return; S.state.src = S.src || undefined; S.state.sig = S.sig || undefined; if (!put(KEY, S.state) && !S.full) { S.full = 1; toast('이 기기에 도면을 담아 둘 수 없습니다. 「저장」으로 파일을 받아 두세요.', 8000); } }
  // 옛 판(jj_cad_v1: 번호 스티커·방 빗금)으로 남은 작업은 지금 도형으로 바꿔 연다. 못 바꾸면 조용히 지우고 새로 시작한다.
  function load(cb) {
    var o = null, old = null; try { o = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { o = null; }
    if (o && o.v === 2 && o.shapes && o.shapes.length && o.W) return cb(o);
    try { old = JSON.parse(localStorage.getItem(OLDKEY) || 'null'); } catch (e) { old = null; }
    if (!(old && old.plan && old.plan.rooms && old.plan.rooms.length)) { if (old) { try { localStorage.removeItem(OLDKEY); } catch (e) {} } return cb(null); }
    loadEditor(function () { var st = null; try { st = root.JJCadEditor.fromV1(old); if (st) st.at = old.at || Date.now(); } catch (e) { st = null; } if (!st) { try { localStorage.removeItem(OLDKEY); } catch (e) {} } cb(st); });
  }
  // 새 도면을 열면 하던 작업을 덮어쓴다 — 손댄 것은 최근 다섯 벌까지 물러 두었다가 첫 화면에서 되살릴 수 있게 한다
  function read(k) { try { var o = JSON.parse(localStorage.getItem(k) || 'null'); return o && o.v === 2 && o.shapes && o.shapes.length && o.W ? o : null; } catch (e) { return null; } }
  function works(o) { return o.shapes.filter(function (q) { return q.t === 'wk'; }).length; }
  function kept() { try { var L = JSON.parse(localStorage.getItem(KEEP) || '[]'); return Array.isArray(L) ? L.filter(function (o) { return o && o.shapes && o.shapes.length && o.W; }) : []; } catch (e) { return []; } }
  // 처음 연 모양의 지문. 기호를 놓지 않고 이름·방·벽·치수만 고친 것도 손댄 작업이다
  function sigOf(o) { var t = JSON.stringify([o.shapes, o.name, o.ceil, o.pick, o.chk, o.meth]), h = 5381; for (var i = 0; i < t.length; i++) h = (h * 33 ^ t.charCodeAt(i)) >>> 0; return t.length + '.' + h; }
  function setBack() { var o = S.state || read(KEY); if (o && (!o.src || !o.sig || sigOf(o) !== o.sig)) put(KEEP, [o].concat(kept()).slice(0, KEEPN)); }
  function drop() { try { localStorage.removeItem(KEY); localStorage.removeItem(OLDKEY); } catch (e) {} }

  // ───── 걸음 바꾸기 ─────
  function go(n) {
    if (n !== 3 && root.JJCadEditor && edReady) root.JJCadEditor.leave();
    [1, 2, 3, 'E'].forEach(function (i) { $('pane' + i).classList.toggle('on', i === n); });
    doc.body.classList.toggle('ez-on', n === 'E'); doc.body.classList.toggle('cad-sheet-on', n === 3);   // 편집 걸음에서는 상담 도우미 단추가 도구를 가리지 않게 숨긴다
    if (n === 1) resume();
    try { root.scrollTo(0, n === 1 ? 0 : Math.max(0, $('pane' + n).getBoundingClientRect().top + root.pageYOffset - 76)); } catch (e) {}
  }
  // 뒤로 가기: 편집기 → 평형 고르기 → 찾기. 주소는 바꾸지 않는다(찾은 단지가 방문 통계 주소로 나가지 않게)
  function push(o) { try { var h = root.history.state; if (h && h.jj === o.jj && h.c === o.c && h.s === o.s) return; root.history.pushState(o, ''); } catch (e) {} }
  function flush() { if (S.state && edReady && $('pane3').classList.contains('on')) { try { S.state = root.JJCadEditor.flush(); } catch (e) {} save(); } }
  function onPop(e) { var o = e.state || { jj: 'find' }; flush(); S.seq = (S.seq || 0) + 1;
    if (o.jj === 'edit') { if (S.state) return show(S.state); }
    if (o.jj === 'easy' && E) { go('E'); if (E.at(o.s)) return; }
    if (o.jj === 'up' && S.pending) { go(2); $('cadWait').hidden = true; $('cadFail').hidden = true; $('cadRes').hidden = false; return; }
    go(1); askFile(null); if (o.jj === 'apt') F.types(o.c, o.n); else F.home(); }

  // ───── ① 올리기 ─────
  function loadTools(ok, no) {
    if (root.JJPlanTools && root.JJPlanAuto) return ok();
    var one = function (src, next) { var sc = doc.createElement('script'); sc.src = 'assets/' + src + '?v=' + VER; sc.onload = next; sc.onerror = no; doc.head.appendChild(sc); };
    var tools = function () { root.JJPlanTools ? ok() : one('plan_tools.js', ok); };
    root.JJPlanAuto ? tools() : one('plan_auto.js', tools);
  }
  function pick(file) {
    if (!file) return;
    if (/\.(dwg|dxf)$/i.test(file.name || '')) { S.file = null; ev('cad_upload_cadfile'); openCadFile(file); return; }
    if (/pdf$/i.test(file.type || '') || /\.pdf$/i.test(file.name || '')) { toast('문서 파일은 읽지 못합니다. 평면도 화면을 갈무리해 그림으로 올려 주세요.'); return; }
    if (file.type && !/^image\//.test(file.type)) { toast('그림 파일만 올릴 수 있습니다.'); return; }
    if (file.size > 20 * 1024 * 1024) { toast('그림이 너무 큽니다. 화면을 갈무리한 그림으로 올려 주세요.'); return; }
    S.file = file; ev('cad_upload'); askFile(file);
  }
  // 전용면적은 그림을 올린 때만 묻는다(그림 읽기가 이 값으로 방 크기를 맞춘다)
  function askFile(file) { if (file && !$('pane1').classList.contains('on')) { push({ jj: 'find' }); S.seq = (S.seq || 0) + 1; go(1); F.home(); }   // 읽은 도면을 보다가 다른 그림을 고른 때도 묻는 칸이 있는 첫 화면으로
    $('cadAsk').hidden = !file; if (!file) return; $('cadFileName').textContent = file.name || '붙여 넣은 그림'; $('cadAsk').scrollIntoView({ block: 'center' }); $('cadM2').focus({ preventScroll: true }); }
  // 캐드 파일(.dwg·.dxf) 올리기 — 2026-11-12 대표 지시 「반대로 캐드 파일을 집지니 캐드에서 쉽게 수정」
  //   집지니가 낸 파일이면 방·벽·문·창을 그대로 되살려 바로 편집으로, 남의 도면이면 선을 그림으로 그려 그림 읽기로 넘기고 축척은 캐드 단위로 고친다.
  function openCadFile(file) {
    if (file.size > 30 * 1024 * 1024) { toast('캐드 파일이 너무 큽니다(30MB 넘음). 평면 한 장만 따로 저장해 올려 주세요.'); return; }
    var go2 = function () { root.JJCadIO.open(file, function (r) {
      if (!r || !r.ok) { toast((r && r.why) || '캐드 파일을 열지 못했습니다.'); return; }
      if (r.ours) { ev('cad_open_cadfile_ours'); S.src = null; if (!open(r.plan)) toast('도면을 열지 못했습니다.'); return; }
      var cv = doc.createElement('canvas'); root.JJCadIO.rasterize(r.raster, cv); S.cadMmpp = r.mmpp;
      var R = r.raster; S.cadTexts = R.ents.filter(function (e) { return e.k === 'text' && e.s && /[가-힣A-Za-z]/.test(e.s) && !/^[\d.,\s]+(m|mm|㎡|m2)?$/i.test(e.s); }).map(function (e) { return { s: e.s, x: R.X(e.p[0]), y: R.Y(e.p[1]) }; });   // 방 이름은 도면 글자 그대로
      cv.toBlob(function (b) { if (!b) { toast('캐드 도면을 그림으로 바꾸지 못했습니다.'); return; } S.file = b; run(b); }, 'image/png'); }); };
    if (root.JJCadIO) return go2();
    var sc = doc.createElement('script'); sc.src = 'assets/cad_io.js?v=' + VER; sc.onload = go2; sc.onerror = function () { toast('캐드 파일 읽기 도구를 불러오지 못했습니다.'); }; doc.head.appendChild(sc);
  }
  // 캐드에서 온 그림은 축척을 정확히 안다 — 그림 읽기가 짐작한 축척 대신 그 값으로 넓이·치수를 다시 셈한다
  function cadScale(r) { var mm = S.cadMmpp; S.cadMmpp = 0; if (!mm || !r || !r.rooms) return r; r.mmpp = mm; r.척도 = { 방식: '캐드 파일' };
    var TX = S.cadTexts || []; S.cadTexts = null; var used = {}, inP = function (x, y, pts) { var c = false; for (var i = 0, n = pts.length; i < n; i++) { var a = pts[i], q = pts[(i + 1) % n]; if ((a[1] > y) !== (q[1] > y) && x < (q[0] - a[0]) * (y - a[1]) / ((q[1] - a[1]) || 1e-9) + a[0]) c = !c; } return c; };
    r.rooms.forEach(function (m) { if (!m.pts || m.pts.length < 3) return; var hit = TX.filter(function (t, i) { return !used[i] && inP(t.x, t.y, m.pts); })[0]; if (!hit) return; used[TX.indexOf(hit)] = 1; var nm = hit.s.replace(/\s+/g, ' ').slice(0, 14); if (nm && nm !== m.name) { m.name = nm; var k = root.JJCadIO && root.JJCadIO.kindOf ? root.JJCadIO.kindOf(nm) : ''; if (k && k !== '방' || /방|침실|룸/.test(nm)) m.kind = k || m.kind; } });
    r.rooms.forEach(function (m) { if (!m.pts || m.pts.length < 3) return; var a = 0, xs = [], ys = []; for (var i = 0; i < m.pts.length; i++) { var p = m.pts[i], q = m.pts[(i + 1) % m.pts.length]; a += p[0] * q[1] - q[0] * p[1]; xs.push(p[0]); ys.push(p[1]); }
      m.area = Math.round(Math.abs(a) / 2 * mm * mm / 1e4) / 100; m.w = Math.round((Math.max.apply(null, xs) - Math.min.apply(null, xs)) * mm); m.d = Math.round((Math.max.apply(null, ys) - Math.min.apply(null, ys)) * mm); });
    return r; }
  function run(src) {
    var mine = S.seq = (S.seq || 0) + 1; push({ jj: 'up' }); S.src = null; S.pending = null; go(2); $('cadWait').hidden = false; $('cadFail').hidden = true; $('cadRes').hidden = true; $('cadMsg').textContent = '집지니가 도면을 읽을 준비를 하고 있습니다…';
    var slow = setTimeout(function () { $('cadMsg').textContent = '평소보다 오래 걸리고 있습니다. 조금만 더 기다려 주세요…'; }, 90000);
    var fail = function (why) { clearTimeout(slow); if (mine !== S.seq) return; $('cadWait').hidden = true; $('cadFail').hidden = false; $('cadWhy').textContent = why || '방을 나누지 못했습니다.'; $('cadFix').hidden = !(S.file && root.JJPlanTools); ev('cad_read_fail'); };
    loadTools(function () {
      var m2 = Number($('cadM2').value) || 0;
      root.JJPlanTools.analyze(src, { areaM2: m2, onStep: function (t) { $('cadMsg').textContent = t + '…'; } }).then(function (r) {
        clearTimeout(slow); if (mine !== S.seq) return;   // 읽는 사이 뒤로 갔다
        if (!r || !r.ok || !r.rooms || r.rooms.length < 2) return fail(r && r.why);
        if (r.engine === '보통 구성') return fail('그림에서 벽을 찾지 못했습니다.');
        r = cadScale(r); S.pending = slim(r); if (S.name) S.pending.name = S.name; showResult(r);
      }, function (e) { fail(e && e.message); });
    }, function () { fail('도면 읽는 도구를 불러오지 못했습니다. 인터넷 연결을 확인하고 다시 해 보세요.'); });
  }
  // 분석 결과에서 편집기에 필요한 것만 남긴다 — 원본 그림(dataUrl)은 버린다
  function slim(r) {
    return JSON.parse(JSON.stringify({ W: r.W, H: r.H, mmpp: r.mmpp || 0, sum: r.sum || {}, 척도: r.척도 ? { 방식: r.척도.방식 } : null,
      rooms: r.rooms.map(function (m) { return { name: m.name, kind: m.kind, area: m.area, w: m.w, d: m.d, pts: m.pts }; }),
      창: (r.창 || []).map(function (w) { return { x1: w.x1, y1: w.y1, x2: w.x2, y2: w.y2, 종류: w.종류, w_m: w.w_m, h_mm: w.h_mm, 안: w.안 }; }),
      문: (r.문 || []).map(function (w) { return { x1: w.x1, y1: w.y1, x2: w.x2, y2: w.y2, cx: w.cx, cy: w.cy }; }), 기구: r.기구 || null, 그림: r.그림 || null,
      외곽: r.외곽 || null, 치수줄: r.치수줄 || null }));
  }
  function showResult(r) {
    var p = S.pending; $('cadWait').hidden = true; $('cadRes').hidden = false;
    $('cadPaper').innerHTML = root.JJPlanStyle.svg(p, { title: '우리 집 평면 구성도', date: today() });
    var su = p.sum || {}, cnt = function (k) { return p.rooms.filter(function (m) { return m.kind === k; }).length; }, rows = [['찾은 공간', p.rooms.length + '곳']];
    if (cnt('방')) rows.push(['방', cnt('방') + '칸']); if (cnt('욕실')) rows.push(['욕실', cnt('욕실') + '곳']); if (cnt('발코니')) rows.push(['발코니', cnt('발코니') + '곳']); if (su.전용합) rows.push(['실내 넓이(어림)', su.전용합 + '㎡']);
    $('cadSum').innerHTML = rows.map(function (x) { return '<li><span>' + esc(x[0]) + '</span><b>' + esc(x[1]) + '</b></li>'; }).join('');
    var note = '', g = r && r.글자;
    if (g && !g.방이름) note = '방 이름 글자를 읽지 못해 이름을 어림으로 붙였습니다. 다음 걸음에서 방을 눌러 바로 고칠 수 있습니다.';
    else if (!p.mmpp || (p.척도 && p.척도.방식 === '없음')) note = '크기 기준을 찾지 못해 넓이는 표시하지 않았습니다. 전용면적을 넣고 다시 올리면 넓이가 나옵니다.';
    $('cadResNote').hidden = !note; $('cadResNote').textContent = note; ev('cad_read_ok');
  }

  // ───── ③ 편집기 — 화면과 조작은 assets/cad_editor.js (콘솔 도면 편집기를 옮긴 것). 여기서는 이어 주기만 한다 ─────
  var edReady = false;
  function loadEditor(ok) {
    var mountIt = function () { if (!edReady) { root.JJCadEditor.mount($('cadEd'), { priceUrl: REQ_URL.replace(/\?type=.*$/, '?type=cad_price'), toast: toast, onEvent: ev, onChange: function (st) { S.state = st; save(); }, onRestart: restart,
      bar: [{ id: 'find', t: '도면 찾기', first: 1 }, { id: 'quote', t: '견적 의뢰', go: 1 }], onBar: function (id) { if (id === 'quote') $('cadQuote').click(); else back(); } }); edReady = true; } ok(); };
    if (root.JJCadEditor) return mountIt();
    var sc = doc.createElement('script'); sc.src = 'assets/cad_editor.js?v=' + VER; sc.onload = mountIt; sc.onerror = function () { toast('편집 화면을 불러오지 못했습니다. 인터넷 연결을 확인하고 다시 해 보세요.'); }; doc.head.appendChild(sc);
  }
  // 편집기는 「방 다각형 목록」만 있으면 시작한다. plan = { rooms:[{ name, kind, area, pts }], W, H, mmpp, 창, 문, 외곽, 치수줄 } 또는 이미 저장된 편집 상태({ v:2, shapes })
  function open(plan) {
    if (!plan || !((plan.rooms && plan.rooms.length) || (plan.shapes && plan.shapes.length))) return false;
    var mine = S.seq = (S.seq || 0) + 1;
    loadEditor(function () { if (mine !== S.seq) return;
      var st = plan.shapes ? plan : root.JJCadEditor.fromPlan(plan); if (!st) { toast('도면을 열지 못했습니다.'); return; } if (!plan.shapes && plan.작업 && plan.작업.length) st.shapes = st.shapes.concat(plan.작업);   /* 캐드 파일에 담겨 온 공사 표시 */
      if (!plan.shapes) setBack(); push({ jj: 'edit' }); show(st, !plan.shapes);
    });
    return true;
  }
  function show(st, fresh) {
    go(3); if (!root.JJCadEditor.open(st)) { toast('도면을 열지 못했습니다.'); go(1); return; } S.state = root.JJCadEditor.getState(); if (fresh) S.sig = sigOf(S.state); else { S.src = st.src || null; S.sig = st.sig || ''; } save();
    root.JJCadEditor.note(S.src && S.src.g ? '자동 변환본 · ' + S.src.g + '. 우리 집과 다른 곳은 고쳐서 쓰세요.' : '', S.src && S.src.g ? '자동 변환본 · ' + S.src.g : '');
    if (fresh) root.JJCadEditor.say(root.innerWidth <= 860 ? '아래 「공사 고르기」에서 할 공사를 켜면 도면에 놓입니다. 두 손가락으로 키워 봅니다.' : '오른쪽 「공사 고르기」에서 할 공사를 켜면 도면에 놓입니다. 마우스 바퀴로 키워 봅니다.', 9000);
  }
  function back() { try { if (root.history.state && root.history.state.jj === 'edit') return root.history.back(); } catch (e) {} flush(); go(1); F.home(); }
  function restart() {
    if (!root.confirm('지금 도면과 작업 지시를 지우고 처음부터 다시 할까요?')) return;
    drop(); S.state = null; S.src = null; push({ jj: 'find' }); go(1); F.home();
  }

  // ───── 쉬운 화면(assets/cad_easy.js) ─────
  //   2027-01-01 대표 「초보자가 쓰기 너무 어렵다 … 직접 그리거나 작업지시서를 만들 사람은 서브로」: 평형을 누르면 공사 고르기부터 보인다.
  //   편집기로 가는 길: 쉬운 화면 맨 아래 「전문가용」 · 주소 끝 &pro=1 · 「하던 작업 이어서 하기」
  var E = null, PRO = /[?&]pro=1/.test(root.location.search);
  function easyReady() { if (!E && root.JJEasy) E = root.JJEasy.mount($('paneE'), { toast: toast, ev: ev, push: function (s) { push({ jj: 'easy', s: s }); },
    onBack: function () { root.history.back(); }, onPro: function (h) { if (h.plan) return open(h.plan); F.open(h.code, h.apt, h.i); } }); return E; }
  function easyOpen(o) { var n = S.seq = (S.seq || 0) + 1; return E.open(o).then(function (ok) { if (ok && n === S.seq && o.still()) { ev('cad_apt_open'); push({ jj: 'easy', s: 'pick' }); go('E'); } }); }
  function easyPlan(p) { if (PRO || !easyReady()) return open(p); var n = S.seq; E.openPlan(p, Number($('cadM2').value) || 0).then(function (ok) { if (ok && n === S.seq) { push({ jj: 'easy', s: 'pick' }); go('E'); } }); }

  // ───── 단지에서 시작 ─────
  //   들어오는 주소: cad.html?apt=단지코드&n=단지이름 — 평형 고르기부터 보인다. &t=평형이름 까지 있으면 그 평형을 바로 연다.
  //   도면은 assets/plan_api.js 로 누른 평형 하나만 편집용으로 받는다(집지니가 다시 그린 도면이고 원본 그림은 들어 있지 않다).
  function aptOpen(o) { ev('cad_apt_open'); S.src = { c: o.code, g: o.type.등급 || '' }; S.name = ''; o.plan.name = (o.name + ' ' + o.type.이름).slice(0, 30); if (!open(o.plan)) toast('도면을 열지 못했습니다.'); }
  function way(kind, name) { S.name = String(name || '').slice(0, 30); if (kind === 'draw') return drawSelf(); $('cadFile').click(); }
  function findInit() {
    F = root.JJCadFind.mount({ open: aptOpen, way: way, file: gateDl, easy: !PRO && easyReady() ? easyOpen : null, onTypes: function (c, n) { ev('cad_apt_pick'); push({ jj: 'apt', c: c, n: n }); } });
    var P = new URLSearchParams(root.location.search), c = P.get('apt') || '', n = P.get('n') || '', t = P.get('t'); if (!/^[A-Za-z0-9]+$/.test(c)) c = '';
    // 쉬운 화면을 보다가 새로 고치거나 다녀온 때: 고른 집과 공사를 되살린다
    var hs = root.history.state, kp = hs && hs.jj === 'easy' && E && E.kept(); if (kp) { E.restore(kp).then(function (ok) { if (ok) { try { root.history.replaceState({ jj: 'easy', s: E.home().s }, ''); } catch (e) {} go('E'); } }, function () { F.types(kp.x.code, kp.x.name); }); return; }
    try { root.history.replaceState(c ? { jj: 'apt', c: c, n: n } : { jj: 'find' }, ''); } catch (e) {}
    if (c) { if (n) { $('cfQ').value = n; $('cfClear').hidden = false; } F.types(c, n).then(function () { if (t) F.pick(c, n, t); }); }
    else if (root.matchMedia && root.matchMedia('(hover:hover) and (min-width:861px)').matches) $('cfQ').focus({ preventScroll: true });
  }

  // 평면도가 없는 집 — 자르고 붙여 직접 그리기(cad_draw.js) → cad_io.fromRects → 편집기
  function drawSelf() {
    var el = $('cdw'), box = $('cadSelf'), need = ['cad_io.js', 'cad_draw.js'].filter(function (f) { return f === 'cad_io.js' ? !root.JJCadIO : !root.JJCadDraw; }), k = 0;
    var go3 = function () { if (box.hidden) { box.hidden = false; ev('cad_self_draw'); if (!el.firstChild) root.JJCadDraw.mount(el, { toast: toast, onDone: function (p) { ev('cad_self_draw_done'); S.src = null; if (S.name && p) p.name = S.name; if (!open(p)) toast('도면을 만들지 못했습니다.'); } }); } box.scrollIntoView({ block: 'start' }); root.scrollBy(0, -84); el.querySelector('input').focus({ preventScroll: true }); };
    var next = function () { if (k >= need.length) return go3(); var sc = doc.createElement('script'); sc.src = 'assets/' + need[k++] + '?v=' + VER; sc.onload = next; sc.onerror = function () { toast('도구를 불러오지 못했습니다. 인터넷 연결을 확인하고 다시 눌러 주세요.'); }; doc.head.appendChild(sc); }; next();
  }

  // ───── 하던 작업 이어 하기(이 기기에만) ─────
  function resume(first) {
    var box = $('cadResume'), now = first || read(KEY), K = kept(), row = function (o, k) { var d = new Date(o.at || Date.now()), n = works(o); return '<div class="cr"><p><b>' + (k === 'now' ? '하던 작업' : '앞서 하던 작업') + '</b> <span>' + esc(o.name || '우리 집') + '</span><small>' + (n ? '작업 표시 ' + n + '개 · ' : '') + (d.getMonth() + 1) + '월 ' + d.getDate() + '일</small></p><button type="button" class="cbtn' + (k === 'now' ? ' dark' : '') + '" data-go="' + k + '">이어서 하기</button><button type="button" class="cr-x" data-x="' + k + '" aria-label="' + esc(o.name || '우리 집') + ' 작업 지우기">지우기</button></div>'; };
    S.K = K; box.hidden = !now && !K.length;
    box.innerHTML = (now ? row(now, 'now') : '') + (K.length ? '<details' + (now ? '' : ' open') + '><summary>앞서 하던 작업 ' + K.length + '개</summary>' + K.map(function (o, i) { return row(o, i); }).join('') + '</details>' : '');
  }
  function resumeClick(e) {
    var b = e.target.closest('button'); if (!b) return; var k = b.getAttribute('data-x'), at = function (o) { return function (x) { return x.at !== o.at || x.name !== o.name; }; };
    if (k !== null) { if (!root.confirm('이 작업을 지울까요? 지우면 되살릴 수 없습니다.')) return; if (k === 'now') { drop(); S.state = null; } else put(KEEP, kept().filter(at(S.K[k]))); resume(); return; }
    k = b.getAttribute('data-go'); if (k === null) return; ev('cad_resume');
    if (k === 'now') { var o = read(KEY) || S.state || S.old; if (o) open(o); return; }
    var p = S.K[k]; if (!p) return; put(KEEP, kept().filter(at(p))); setBack(); open(p);
  }

  // ───── 이어 붙이기 ─────
  function init() {
    var file = $('cadFile'), dropEl = $('pane1');   // 첫 화면 어디에 놓아도 받는다
    $('cadAsk').addEventListener('submit', function (e) { e.preventDefault(); var f = S.file; if (f) { askFile(null); run(f); } });
    $('cadAskNo').addEventListener('click', function () { askFile(null); $('cadFile').click(); });
    file.addEventListener('change', function () { var f = file.files && file.files[0]; file.value = ''; pick(f); });
    ['dragenter', 'dragover'].forEach(function (n) { dropEl.addEventListener(n, function (e) { if (!e.dataTransfer || [].indexOf.call(e.dataTransfer.types || [], 'Files') < 0) return; e.preventDefault(); dropEl.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (n) { dropEl.addEventListener(n, function (e) { e.preventDefault(); dropEl.classList.remove('over'); }); });
    dropEl.addEventListener('drop', function (e) { var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; pick(f); });
    doc.addEventListener('paste', function (e) { if (!$('pane1').classList.contains('on')) return; var it = (e.clipboardData && e.clipboardData.items) || []; for (var i = 0; i < it.length; i++) if (/^image\//.test(it[i].type)) { pick(it[i].getAsFile()); break; } });
    $('cadRetry').addEventListener('click', function () { file.click(); });
    $('cadFind').addEventListener('click', function () { push({ jj: 'find' }); go(1); F.home(); });
    $('cadAgain').addEventListener('click', function () { file.click(); });
    $('cadFix').addEventListener('click', function () { if (!S.file || !root.JJPlanTools) return; root.JJPlanTools.fixPhoto(S.file).then(function (cv) { if (cv) run(cv); }); });
    $('cadStart').addEventListener('click', function () { if (S.pending) { ev('cad_edit_start'); easyPlan(S.pending); } });
    $('cadStartPro').addEventListener('click', function () { if (S.pending) { ev('cad_edit_start'); open(S.pending); } });
    $('cadQuote').addEventListener('click', function () { ev('cad_quote_click');
      // 누르는 순간에만: 공간·면적·고른 공사·작업 목록을 의뢰서 주소에 실어 보낸다(그림·도면 파일은 보내지 않는다)
      // 2026-11-17 대표 「고객이 그린 도면도 저장」: 도면 그림과 작업 상태를 열쇠(tk)로 임시 보관 → 의뢰서가 접수 직후 그 열쇠로 의뢰에 붙인다
      var tk = ''; try { var A = new Uint8Array(16); (root.crypto || root.msCrypto).getRandomValues(A); tk = Array.prototype.map.call(A, function (x) { return ('0' + x.toString(16)).slice(-2); }).join(''); } catch (_t) { tk = ''; }
      if (tk && root.JJCadEditor && root.JJCadEditor.sheet) { try { root.JJCadEditor.sheet(function (url) { if (!url) return; var st = null; try { st = root.JJCadEditor.getState(); if (S.src) st.src = S.src; } catch (_s) {}
        fetch(REQ_URL.replace(/\?type=.*$/, '?type=cad_draft'), { method: 'POST', redirect: 'follow', keepalive: url.length < 60000, headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify({ tk: tk, dataUrl: url, state: st, 이름: (st && st.name) || '' }) }).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (x) { if (/"ok"\s*:\s*false/.test(x)) throw 0; later('지금 그린 도면을 의뢰서에 담았습니다. 원본 그림은 보내지 않습니다.', 12000); }).catch(function () { later('도면을 의뢰서에 담지 못했습니다. 「저장」으로 받은 그림을 상담 때 보내 주세요.', 12000); }); }); } catch (_d) {} }
      try { var pk = root.JJCadEditor && root.JJCadEditor.quote && root.JJCadEditor.quote(); if (pk && tk) pk.tk = tk; if (pk && (pk.r.length || pk.c)) { var enc = function (o) { return btoa(unescape(encodeURIComponent(JSON.stringify(o)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); }, b = enc(pk); if (b.length > 5200) { pk.t = pk.t.slice(0, 250) + ' …(이하 줄임)'; b = enc(pk); } if (b.length > 5200) { pk.t = ''; b = enc(pk); } this.href = REQ_URL + '&cad=' + b; } } catch (e) { this.href = 'request.html'; } });
    $('cadNew').addEventListener('click', back);
    $('cadResume').addEventListener('click', resumeClick); root.addEventListener('popstate', onPop); root.addEventListener('pagehide', flush);
    $('cadHelp').addEventListener('click', function () { var h = $('jjc-btn'); if (h) h.click(); });
    findInit(); resume();
    load(function (old) { if (old && !read(KEY)) { S.old = old; resume(old); } });   // 옛 판으로 남은 작업
  }
  root.JJCad = { open: open, version: VER };
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', init); else init();
})(window);
