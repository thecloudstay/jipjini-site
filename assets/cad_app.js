/* 집지니 CAD (2026-11-11) — 공개 쪽 cad.html 의 걸음 이어 주기(올리기 → 도면 확인 → 편집기 열기)
   흐름: ① 도면 그림 올리기 → ② JJPlanTools.analyze 로 방 나누기 + JJPlanStyle 로 다시 그려 보여 주기 → ③ 편집기(assets/cad_editor.js — 콘솔 도면 편집기와 같은 화면)에서 공종 기호·수량표·작업지시서
   편집기는 「분석 결과(방 다각형 목록)」만 있으면 시작한다: JJCad.open({ rooms:[{ name, kind, area, pts }], W, H, mmpp, sum, 창, 문, 외곽, 치수줄 })
     → 올리기 걸음과 떨어져 있어, 나중에 「우리 집 검색」으로 미리 다시 그려 둔 도면을 받아도 같은 편집기를 그대로 쓴다.
   지키는 선: 올린 원본 그림은 이 기기 밖으로 보내지 않고 보관하지도 않는다(다시 그린 도면 자료와 표시만 localStorage 에 둔다). 인쇄·저장물에는 다시 그린 도면만 들어간다. 바깥 꾸러미 없음. */
(function (root) {
  var KEY = 'jj_cad_v2', OLDKEY = 'jj_cad_v1', VER = '20261228c', REQ_URL = 'https://script.google.com/macros/s/AKfycbzxm4mmZs1yVJPa3T-wb0cdJbEUMPYl6dDKtQNSNmJy4nEsCholrEnPAN8e0JfAtOV99A/exec?type=request_form', doc = document, $ = function (id) { return doc.getElementById(id); };
  var S = { state: null, file: null, pending: null };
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
  function toast(t) { var el = $('cadToast'); el.textContent = t; el.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(function () { el.classList.remove('on'); }, 3200); }
  function today() { var d = new Date(); return d.getFullYear() + '. ' + (d.getMonth() + 1) + '. ' + d.getDate() + '.'; }

  // ───── 보관(이 기기에만) ─────
  function save() { try { if (S.state) localStorage.setItem(KEY, JSON.stringify(S.state)); } catch (e) {} }
  // 옛 판(jj_cad_v1: 번호 스티커·방 빗금)으로 남은 작업은 지금 도형으로 바꿔 연다. 못 바꾸면 조용히 지우고 새로 시작한다.
  function load(cb) {
    var o = null, old = null; try { o = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { o = null; }
    if (o && o.v === 2 && o.shapes && o.shapes.length && o.W) return cb(o);
    try { old = JSON.parse(localStorage.getItem(OLDKEY) || 'null'); } catch (e) { old = null; }
    if (!(old && old.plan && old.plan.rooms && old.plan.rooms.length)) { if (old) { try { localStorage.removeItem(OLDKEY); } catch (e) {} } return cb(null); }
    loadEditor(function () { var st = null; try { st = root.JJCadEditor.fromV1(old); if (st) st.at = old.at || Date.now(); } catch (e) { st = null; } if (!st) { try { localStorage.removeItem(OLDKEY); } catch (e) {} } cb(st); });
  }
  function drop() { try { localStorage.removeItem(KEY); localStorage.removeItem(OLDKEY); } catch (e) {} }

  // ───── 걸음 바꾸기 ─────
  function go(n) {
    if (n !== 3 && root.JJCadEditor && edReady) root.JJCadEditor.leave();
    [1, 2, 3].forEach(function (i) { $('pane' + i).classList.toggle('on', i === n); });
    Array.prototype.forEach.call($('cadSteps').children, function (li) { var s = Number(li.getAttribute('data-s')); li.classList.toggle('on', s === n); li.classList.toggle('done', s < n); });
    doc.body.classList.toggle('cad-sheet-on', n === 3);   // 편집 걸음에서는 상담 도우미 단추가 도구를 가리지 않게 숨긴다
    try { root.scrollTo(0, Math.max(0, $(n === 3 ? 'pane3' : 'cadSteps').getBoundingClientRect().top + root.pageYOffset - 76)); } catch (e) {}
  }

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
    S.file = file; ev('cad_upload'); run(file);
  }
  // 캐드 파일(.dwg·.dxf) 올리기 — 2026-11-12 대표 지시 「반대로 캐드 파일을 집지니 캐드에서 쉽게 수정」
  //   집지니가 낸 파일이면 방·벽·문·창을 그대로 되살려 바로 편집으로, 남의 도면이면 선을 그림으로 그려 그림 읽기로 넘기고 축척은 캐드 단위로 고친다.
  function openCadFile(file) {
    if (file.size > 30 * 1024 * 1024) { toast('캐드 파일이 너무 큽니다(30MB 넘음). 평면 한 장만 따로 저장해 올려 주세요.'); return; }
    var go2 = function () { root.JJCadIO.open(file, function (r) {
      if (!r || !r.ok) { toast((r && r.why) || '캐드 파일을 열지 못했습니다.'); return; }
      if (r.ours) { ev('cad_open_cadfile_ours'); if (!open(r.plan)) toast('도면을 열지 못했습니다.'); return; }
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
    go(2); $('cadWait').hidden = false; $('cadFail').hidden = true; $('cadRes').hidden = true; $('cadMsg').textContent = '집지니가 도면을 읽을 준비를 하고 있습니다…';
    var slow = setTimeout(function () { $('cadMsg').textContent = '평소보다 오래 걸리고 있습니다. 조금만 더 기다려 주세요…'; }, 90000);
    var fail = function (why) { clearTimeout(slow); $('cadWait').hidden = true; $('cadFail').hidden = false; $('cadWhy').textContent = why || '방을 나누지 못했습니다.'; $('cadFix').hidden = !(S.file && root.JJPlanTools); ev('cad_read_fail'); };
    loadTools(function () {
      var m2 = Number($('cadM2').value) || 0;
      root.JJPlanTools.analyze(src, { areaM2: m2, onStep: function (t) { $('cadMsg').textContent = t + '…'; } }).then(function (r) {
        clearTimeout(slow);
        if (!r || !r.ok || !r.rooms || r.rooms.length < 2) return fail(r && r.why);
        if (r.engine === '보통 구성') return fail('그림에서 벽을 찾지 못했습니다.');
        r = cadScale(r); S.pending = slim(r); showResult(r);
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
    var mountIt = function () { if (!edReady) { root.JJCadEditor.mount($('cadEd'), { priceUrl: REQ_URL.replace(/\?type=.*$/, '?type=cad_price'), toast: toast, onEvent: ev, onChange: function (st) { S.state = st; save(); }, onRestart: restart }); edReady = true; } ok(); };
    if (root.JJCadEditor) return mountIt();
    var sc = doc.createElement('script'); sc.src = 'assets/cad_editor.js?v=' + VER; sc.onload = mountIt; sc.onerror = function () { toast('편집 화면을 불러오지 못했습니다. 인터넷 연결을 확인하고 다시 해 보세요.'); }; doc.head.appendChild(sc);
  }
  // 편집기는 「방 다각형 목록」만 있으면 시작한다. plan = { rooms:[{ name, kind, area, pts }], W, H, mmpp, 창, 문, 외곽, 치수줄 } 또는 이미 저장된 편집 상태({ v:2, shapes })
  function open(plan) {
    if (!plan || !((plan.rooms && plan.rooms.length) || (plan.shapes && plan.shapes.length))) return false;
    loadEditor(function () {
      var st = plan.shapes ? plan : root.JJCadEditor.fromPlan(plan); if (!st) { toast('도면을 열지 못했습니다.'); return; } if (!plan.shapes && plan.작업 && plan.작업.length) st.shapes = st.shapes.concat(plan.작업);   /* 캐드 파일에 담겨 온 공사 표시 */
      go(3); if (!root.JJCadEditor.open(st)) { toast('도면을 열지 못했습니다.'); go(1); return; } S.state = st; save();
    });
    return true;
  }
  function restart() {
    if (!root.confirm('지금 도면과 작업 지시를 지우고 처음부터 다시 할까요?')) return;
    drop(); S.state = null; if (root.JJCadEditor) root.JJCadEditor.leave(); $('cadResume').classList.remove('on'); go(1);
  }

  // ───── 단지 평면으로 시작 (우리 아파트 찾기에서 넘어옴: cad.html?apt=단지코드&n=단지이름) ─────
  //   2026-12-26 assets/plan_api.js — 처음에는 평형 이름만 받고, 「이 평면 열기」를 누른 평형 하나만 편집용으로 받는다(집지니가 다시 그린 도면이고 원본 그림은 들어 있지 않다).
  function aptInit() {
    var m = /[?&]apt=([A-Za-z0-9]+)/.exec(root.location.search), box = $('cadApt'); if (!m || !box) return;
    var nm = ''; try { nm = decodeURIComponent((/[?&]n=([^&]+)/.exec(root.location.search) || [])[1] || ''); } catch (e) {}
    var none = function () { box.hidden = false; box.innerHTML = '<h3>' + esc(nm || '고르신 단지') + '</h3><p>이 단지 평면은 아직 준비 중입니다. 아래에 평면도 그림을 올리시면 바로 시작할 수 있습니다. 그림이 없으면 전용면적만 적고 예시 평면으로 시작하셔도 됩니다.</p>'; };
    root.JJPlans.list(m[1]).then(function (j) {
      if (!j || !j.평형 || !j.평형.length) return none();
      box.hidden = false;
      box.innerHTML = '<h3>' + esc(j.단지 || nm) + '</h3><p>집지니가 다시 그려 둔 평면입니다. 우리 집 평형을 고르면 바로 열립니다. 실제 집과 다른 곳은 열린 뒤에 고칠 수 있습니다.</p>' +
        '<table><thead><tr><th>평형</th><th>전용면적</th><th>방 · 욕실</th><th></th></tr></thead><tbody>' + j.평형.map(function (t, i) {
          return '<tr><td><b>' + esc(t.이름) + '</b>' + (root.JJUnit.py(t) ? '<br><small>공급 약 ' + root.JJUnit.py(t) + '평</small>' : '') + (t.등급 ? '<br><small>자동 변환본 · ' + esc(t.등급) + '</small>' : '') + '</td><td>' + (t.전용 ? esc(t.전용) + '㎡' : '–') + '</td><td>방 ' + t.방 + ' · 욕실 ' + t.욕실 + '</td><td><button type="button" class="cbtn dark" data-i="' + i + '">이 평면 열기</button>' + ' <a class="cbtn" href="data/cad/' + encodeURIComponent(m[1] + '_' + t.이름) + '.dwg" download="' + esc((j.단지 || m[1]) + '_' + t.이름) + '.dwg" title="오토캐드 고유 형식(2018 판) — 벽·문·창·방이 층과 기호로 나뉘어 있습니다">오토캐드 파일</a> <a class="cbtn" href="data/cad/' + encodeURIComponent(m[1] + '_' + t.이름) + '.dxf" download="' + esc((j.단지 || m[1]) + '_' + t.이름) + '.dxf" title="어느 캐드 프로그램에서나 열리는 교환용 파일">교환 파일</a>' + '</td></tr>';
        }).join('') + '</tbody></table>';
      box.addEventListener('click', function (e) { var dl = e.target.closest('a[href^="data/cad/"]'); if (dl) { e.preventDefault(); gateDl(dl); return; } var b = e.target.closest('button[data-i]'); if (!b) return; var i = +b.getAttribute('data-i'), t = j.평형[i]; if (!t || b.disabled) return;
        ev('cad_apt_open'); b.disabled = true;
        root.JJPlans.cad(m[1], i).then(function (plan) { b.disabled = false; if (t.전용) $('cadM2').value = t.전용; S.pending = plan; go(2); $('cadWait').hidden = true; $('cadFail').hidden = true; showResult({ 글자: { 방이름: 1 } }); if (t.등급) { $('cadResNote').hidden = false; $('cadResNote').textContent = '실측 뒤 정산 · 자동 변환본 · ' + t.등급 + '. 열린 뒤 우리 집과 다른 곳을 고쳐 주세요.'; } }, function (x) { b.disabled = false; toast(root.JJPlans.why(x)); }); });
    }).catch(function (e) { if (e && e.st === 404) return none(); box.hidden = false; box.innerHTML = '<h3>' + esc(nm || '고르신 단지') + '</h3><p>' + esc(root.JJPlans.why(e)) + ' 급하시면 아래에 평면도 그림을 올려 바로 시작하실 수 있습니다.</p>'; });
  }

  // ───── 이어 붙이기 ─────
  function init() {
    var file = $('cadFile'), dropEl = $('cadDrop');
    $('cadPick').addEventListener('click', function (e) { e.stopPropagation(); file.click(); });
    // 9단계: 평면도가 없는 집 — 자르고 붙여 직접 그리기(cad_draw.js) → cad_io.fromRects → 편집기
    $('cadSelfGo').addEventListener('click', function () { var el = $('cdw'); if (!el.hidden) return; var need = ['cad_io.js', 'cad_draw.js'].filter(function (f) { return f === 'cad_io.js' ? !root.JJCadIO : !root.JJCadDraw; }), k = 0;
      var go3 = function () { el.hidden = false; $('cadSelfGo').hidden = true; ev('cad_self_draw'); root.JJCadDraw.mount(el, { toast: toast, onDone: function (p) { ev('cad_self_draw_done'); if (!open(p)) toast('도면을 만들지 못했습니다.'); } }); el.querySelector('input').focus(); };
      var next = function () { if (k >= need.length) return go3(); var sc = doc.createElement('script'); sc.src = 'assets/' + need[k++] + '?v=' + VER; sc.onload = next; sc.onerror = function () { toast('도구를 불러오지 못했습니다.'); }; doc.head.appendChild(sc); }; next(); });
    dropEl.addEventListener('click', function () { file.click(); });
    file.addEventListener('change', function () { var f = file.files && file.files[0]; file.value = ''; pick(f); });
    ['dragenter', 'dragover'].forEach(function (n) { dropEl.addEventListener(n, function (e) { e.preventDefault(); dropEl.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (n) { dropEl.addEventListener(n, function (e) { e.preventDefault(); dropEl.classList.remove('over'); }); });
    dropEl.addEventListener('drop', function (e) { var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; pick(f); });
    doc.addEventListener('paste', function (e) { if (!$('pane1').classList.contains('on')) return; var it = (e.clipboardData && e.clipboardData.items) || []; for (var i = 0; i < it.length; i++) if (/^image\//.test(it[i].type)) { pick(it[i].getAsFile()); break; } });
    $('cadRetry').addEventListener('click', function () { go(1); });
    $('cadAgain').addEventListener('click', function () { S.pending = null; go(1); });
    $('cadFix').addEventListener('click', function () { if (!S.file || !root.JJPlanTools) return; root.JJPlanTools.fixPhoto(S.file).then(function (cv) { if (cv) run(cv); }); });
    $('cadStart').addEventListener('click', function () { if (S.pending) { ev('cad_edit_start'); open(S.pending); S.pending = null; } });
    $('cadQuote').addEventListener('click', function () { ev('cad_quote_click');
      // 누르는 순간에만: 공간·면적·고른 공사·작업 목록을 의뢰서 주소에 실어 보낸다(그림·도면 파일은 보내지 않는다)
      // 2026-11-17 대표 「고객이 그린 도면도 저장」: 도면 그림과 작업 상태를 열쇠(tk)로 임시 보관 → 의뢰서가 접수 직후 그 열쇠로 의뢰에 붙인다
      var tk = ''; try { var A = new Uint8Array(16); (root.crypto || root.msCrypto).getRandomValues(A); tk = Array.prototype.map.call(A, function (x) { return ('0' + x.toString(16)).slice(-2); }).join(''); } catch (_t) { tk = ''; }
      if (tk && root.JJCadEditor && root.JJCadEditor.sheet) { try { root.JJCadEditor.sheet(function (url) { if (!url) return; var st = null; try { st = root.JJCadEditor.getState(); } catch (_s) {}
        fetch(REQ_URL.replace(/\?type=.*$/, '?type=cad_draft'), { method: 'POST', redirect: 'follow', keepalive: url.length < 60000, headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify({ tk: tk, dataUrl: url, state: st, 이름: (st && st.name) || '' }) }).catch(function () {}); }); } catch (_d) {} }
      try { var pk = root.JJCadEditor && root.JJCadEditor.quote && root.JJCadEditor.quote(); if (pk && tk) pk.tk = tk; if (pk && (pk.r.length || pk.c)) { var enc = function (o) { return btoa(unescape(encodeURIComponent(JSON.stringify(o)))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); }, b = enc(pk); if (b.length > 5200) { pk.t = pk.t.slice(0, 250) + ' …(이하 줄임)'; b = enc(pk); } if (b.length > 5200) { pk.t = ''; b = enc(pk); } this.href = REQ_URL + '&cad=' + b; } } catch (e) { this.href = 'request.html'; } });
    $('cadNew').addEventListener('click', restart);
    aptInit();
    load(function (old) {
      if (!old) return; var d = new Date(old.at || Date.now()), nr = old.shapes.filter(function (q) { return q.t === 'room'; }).length, nw = old.shapes.filter(function (q) { return q.t === 'wk'; }).length;
      $('cadResumeInfo').textContent = '공간 ' + nr + '곳 도면 · 작업 기호 ' + nw + '개 · ' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일에 하던 작업';
      $('cadResume').classList.add('on'); $('cadResumeGo').addEventListener('click', function () { open(old); }); $('cadResumeDrop').addEventListener('click', function () { drop(); $('cadResume').classList.remove('on'); });
    });
  }
  root.JJCad = { open: open, version: VER };
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', init); else init();
})(window);
