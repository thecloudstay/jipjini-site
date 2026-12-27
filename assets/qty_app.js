/* 집지니 초간단 물량산출 화면 (2026-12-21)
   흐름: 단지 찾기 또는 그림 올리기 → 집지니 평면도 → 공정 단추를 누르면 그 공정 물량이 바로 나온다.
   계산은 assets/qty_calc.js, 평면도는 assets/plan_style.js, 그림 읽기는 cad.html 과 같은 plan_auto.js·plan_tools.js */
(function (root) {
  'use strict';
  var doc = document, $ = function (id) { return doc.getElementById(id); };
  var VER = '20261221a', S = { plan: null, srv: null, i: 0, name: '', apt: '', ceil: 2300, proc: '', row: -1, res: null }, IDX = null, IDXP = null, tT = 0;
  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function toast(t) { var el = $('toast'); el.textContent = t; el.classList.add('on'); clearTimeout(tT); tT = setTimeout(function () { el.classList.remove('on'); }, 2600); }
  function num(v) { var n = Math.round(v * 10) / 10; return n.toLocaleString('ko-KR', { maximumFractionDigits: 1 }); }
  function ev(n, p) { try { if (root.gtag) root.gtag('event', n, p || {}); } catch (e) {} }

  // ── 단지 찾기: 구역별 단지 목록(data/apt)을 처음 쓸 때 한꺼번에 받는다
  function loadIndex() {
    if (IDX) return Promise.resolve(IDX); if (IDXP) return IDXP;
    IDXP = root.fetch('data/apt/index.json').then(function (r) { return r.json(); }).then(function (j) {
      return Promise.all((j.구역 || []).map(function (z) { return root.fetch('data/apt/' + z.id + '.json?v=' + encodeURIComponent(j.판 || '')).then(function (r) { return r.json(); }).catch(function () { return []; }); }));
    }).then(function (L) { IDX = [].concat.apply([], L).filter(function (r) { return r && r.c && r.n; }); return IDX; });
    return IDXP;
  }
  function find() {
    var q = $('q').value.trim(), say = $('qSay');
    if (q.replace(/\s/g, '').length < 2) { $('hit').innerHTML = ''; say.textContent = '두 글자 이상 쓰면 찾아 드립니다.'; return; }
    say.textContent = '찾는 중입니다…';
    Promise.all([loadIndex(), root.JJSearch.needTypes(q, '')]).then(function (a) {
      if ($('q').value.trim() !== q) return;
      var hit = root.JJSearch.find(q, a[0], function (r) { return { n: r.n, g: r.g, d: r.d, h: r.h }; }, function (r) { return r.c; }, a[1], 8);
      say.textContent = hit.length ? '단지를 누르면 평형이 나옵니다.' : '찾지 못했습니다. 동 이름을 붙이거나 아래에 평면도 그림을 올려 주세요.';
      $('hit').innerHTML = hit.map(function (h, i) { var r = h.r; return '<li><button type="button" data-i="' + i + '">' + esc(r.n) + (h.t ? ' ' + esc(h.t.이름) + '<small>' + esc(root.JJUnit.sub(h.t)) + '</small>' : '') + '<small>' + esc((r.g || '') + ' ' + (r.d || '') + (r.y ? ' · ' + r.y + '년 준공' : '') + (r.h ? ' · ' + r.h + '세대' : '')) + '</small></button></li>'; }).join('');
      $('hit').onclick = function (e) { var b = e.target.closest('button[data-i]'); if (b) { var h = hit[+b.getAttribute('data-i')]; openApt(h.r, h.t && h.t.이름); } };
    }, function () { say.textContent = '단지 목록을 불러오지 못했습니다. 인터넷 연결을 확인해 주세요.'; });
  }
  function openApt(r, want) {
    $('sz').innerHTML = '<span class="small">평형을 불러오는 중입니다…</span>';
    root.JJPlans.list(r.c).then(function (j) {
      if (!j || !j.평형 || !j.평형.length) throw 0;
      $('sz').innerHTML = '<p class="small" style="width:100%;margin:0">' + esc(j.단지 || r.n) + ' — 우리 집 평형을 누르세요.</p>' + j.평형.map(function (t, i) { return '<button type="button" class="btn" data-i="' + i + '">' + '<b>' + esc(t.이름) + '</b>' + root.JJUnit.html(t) + '</button>'; }).join('');
      $('sz').onclick = function (e) { var b = e.target.closest('button[data-i]'); if (!b) return; var i = +b.getAttribute('data-i'), t = j.평형[i]; if (!t || b.disabled) return; ev('qty_apt_open'); b.disabled = true;
        root.JJPlans.qty(r.c, i, S.ceil).then(function (v) { b.disabled = false; S.srv = v; S.i = i; start(null, (j.단지 || r.n) + ' ' + root.JJUnit.label(t), r.c, t.등급); }, function (x) { b.disabled = false; toast(root.JJPlans.why(x)); }); };
    }).catch(function (e) { $('sz').innerHTML = '<span class="small">' + esc(root.JJPlans.why(e || { st: 404 })) + ' 오른쪽에 평면도 그림을 올려 주세요.</span>'; });
      if (want) j.평형.some(function (t, i) { if (String(t.이름) === want) { $('sz').querySelector('button[data-i="' + i + '"]').click(); return true; } });   // 「헬리오시티 84」 처럼 주택형까지 고른 경우
    }).catch(function () { $('sz').innerHTML = '<span class="small">이 단지는 아직 평면이 없습니다. 오른쪽에 평면도 그림을 올려 주세요.</span>'; });
  }

  // ── 그림 올리기: cad.html 과 같은 읽기 도구
  function needTools(ok, no) {
    if (root.JJPlanTools && root.JJPlanAuto) return ok();
    var one = function (src, next) { var sc = doc.createElement('script'); sc.src = 'assets/' + src + '?v=' + VER; sc.onload = next; sc.onerror = no; doc.head.appendChild(sc); };
    root.JJPlanAuto ? one('plan_tools.js', ok) : one('plan_auto.js', function () { root.JJPlanTools ? ok() : one('plan_tools.js', ok); });
  }
  function fail(t) { $('wait').hidden = true; $('err').hidden = false; $('err').textContent = t; }
  function pick(f) {
    if (!f) return; $('err').hidden = true;
    if (/\.(dwg|dxf)$/i.test(f.name || '')) return fail('캐드 파일은 집지니 CAD에서 열 수 있습니다. 여기서는 그림만 읽습니다.');
    if (/pdf$/i.test(f.type || '') || /\.pdf$/i.test(f.name || '')) return fail('문서 파일은 읽지 못합니다. 평면도 화면을 갈무리한 그림으로 올려 주세요.');
    if (f.type && !/^image\//.test(f.type)) return fail('그림 파일만 올릴 수 있습니다.');
    if (f.size > 20 * 1024 * 1024) return fail('그림이 너무 큽니다. 화면을 갈무리한 그림으로 올려 주세요.');
    ev('qty_upload'); $('wait').hidden = false; $('wait').textContent = '집지니가 도면을 읽을 준비를 하고 있습니다…';
    var slow = setTimeout(function () { $('wait').textContent = '평소보다 오래 걸립니다. 조금만 기다려 주세요…'; }, 60000);
    needTools(function () {
      root.JJPlanTools.analyze(f, { areaM2: Number($('m2').value) || 0, onStep: function (t) { $('wait').textContent = t + '…'; } }).then(function (r) {
        clearTimeout(slow);
        if (!r || !r.ok || !r.rooms || r.rooms.length < 2) return fail((r && r.why) || '방을 나누지 못했습니다. 다른 그림으로 해 보세요.');
        if (r.engine === '보통 구성') return fail('그림에서 벽을 찾지 못했습니다.');
        $('wait').hidden = true; start(r, '올린 평면도', '');
      }, function (e) { clearTimeout(slow); fail((e && e.message) || '그림을 읽지 못했습니다.'); });
    }, function () { clearTimeout(slow); fail('도면 읽는 도구를 불러오지 못했습니다. 인터넷 연결을 확인해 주세요.'); });
  }

  // ── 물량 화면
  function start(plan, name, apt, grade) {
    S.grade = grade || ''; S.plan = plan; S.name = name; S.apt = apt; S.proc = ''; S.row = -1;
    $('credit').hidden = !apt; $('pick').style.display = 'none'; $('work').classList.add('on'); $('nm').textContent = name;
    $('cadGo').href = apt ? 'cad.html?apt=' + encodeURIComponent(apt) + '&n=' + encodeURIComponent(name.replace(/\s+\S+(?: · 전용.*)?$/, '')) : 'cad.html';
    compute(); draw(); try { root.scrollTo(0, 0); } catch (e) {}
  }
  function compute() {
    S.res = S.apt ? S.srv.res : root.JJQty.calc(S.plan, S.ceil); var h = S.res.합계;
    $('sm').textContent = (S.grade ? '실측 뒤 정산 · 자동 변환본 · ' + S.grade + ' · ' : '') + '공간 ' + h.공간 + '곳 · 바닥 ' + num(h.바닥) + '㎡ · 창 ' + h.창 + '개 · 문 ' + h.문 + '개 · 욕실 ' + h.욕실 + '곳';
    $('chips').innerHTML = S.res.공정.map(function (g) { return '<button type="button" class="chip' + (S.proc === g.k ? ' on' : '') + '" data-k="' + g.k + '" aria-pressed="' + (S.proc === g.k) + '"><i style="background:' + g.색 + '"></i>' + g.이름 + '</button>'; }).join('') +
      '<button type="button" class="chip' + (S.proc === '전체' ? ' on' : '') + '" data-k="전체" aria-pressed="' + (S.proc === '전체') + '">전체</button>';
  }
  function curRooms() {
    var g = S.res.공정, rs = [], col = '#1F5E2E';
    if (S.proc && S.proc !== '전체') { var p = g.filter(function (x) { return x.k === S.proc; })[0]; if (!p) return { rs: rs, col: col }; col = p.색;
      if (S.row >= 0 && p.줄[S.row]) rs = p.줄[S.row].rs; else p.줄.forEach(function (l) { l.rs.forEach(function (i) { if (rs.indexOf(i) < 0) rs.push(i); }); }); }
    return { rs: rs, col: col };
  }
  function draw() {
    var p = S.plan, cr = curRooms(), svg = S.apt ? S.srv.svg : root.JJPlanStyle.svg(p, { bare: p.W && p.H ? { W: p.W, H: p.H } : null, cadStyle: false, noDims: true, noMark: true }), ov = '';
    if (!svg) { $('plan').innerHTML = '<p class="small" style="padding:16px">도면을 그리지 못했습니다.</p>'; }
    else {
      cr.rs.forEach(function (i) { var r = S.res.방[i]; if (!r) return; ov += '<polygon points="' + r.pts.map(function (q) { return q[0] + ',' + q[1]; }).join(' ') + '" fill="' + cr.col + '" fill-opacity=".34" stroke="' + cr.col + '" stroke-width="2" stroke-opacity=".9"/>'; });
      $('plan').innerHTML = ov ? svg.replace(/<\/svg>\s*$/, ov + '</svg>') : svg;
    }
    $('leg').textContent = !S.res.합계.척도 ? '크기 기준을 찾지 못해 넓이·길이는 0으로 나옵니다. 전용면적을 넣고 그림을 다시 올려 주세요.' : (S.proc && S.proc !== '전체' ? (cr.rs.length ? '색칠한 곳이 이 ' + (S.row >= 0 ? '줄' : '공정') + '의 물량이 잡힌 공간입니다.' : '이 공정은 공간에 칠할 곳이 없습니다.') : '공정을 누르면 물량이 잡힌 공간이 칠해집니다.');
    list();
  }
  function lineHtml(g, l, i, on) { return '<tr data-p="' + g.k + '" data-i="' + i + '" tabindex="0" class="' + (on ? 'on' : '') + '"><td>' + esc(l.n) + '<span class="f">' + esc(l.f) + '</span></td><td class="q">' + num(l.q) + '<span>' + esc(l.u) + '</span></td></tr>'; }
  function list() {
    var el = $('res'), g = S.res.공정, h = '';
    if (!S.proc) { el.innerHTML = '<div class="hint">위의 공정을 누르면<br>그 공정의 물량이 여기에 나옵니다.</div>'; $('act').hidden = true; return; }
    $('act').hidden = false;
    var show = S.proc === '전체' ? g : g.filter(function (x) { return x.k === S.proc; });
    h = '<table><thead><tr><th>품목</th><th style="text-align:right">물량</th></tr></thead><tbody>';
    show.forEach(function (p) { if (S.proc === '전체') h += '<tr class="sec"><td colspan="2" style="color:' + p.색 + '">' + p.이름 + '</td></tr>'; p.줄.forEach(function (l, i) { h += lineHtml(p, l, i, S.proc === p.k && S.row === i); }); });
    el.innerHTML = h + '</tbody></table>';
  }
  function text() {
    var g = S.res.공정, out = ['집지니 물량 — ' + S.name, '천장 높이 ' + S.ceil + 'mm · 도면에서 잰 어림 물량' + (S.grade ? ' · 실측 뒤 정산(자동 변환본 · ' + S.grade + ')' : ''), ''];
    (S.proc && S.proc !== '전체' ? g.filter(function (x) { return x.k === S.proc; }) : g).forEach(function (p) { out.push('[' + p.이름 + ']'); p.줄.forEach(function (l) { out.push('- ' + l.n + ' ' + num(l.q) + l.u + ' (' + l.f + ')'); }); out.push(''); });
    return out.join('\n');
  }
  function init() {
    $('q').addEventListener('input', function () { $('sz').innerHTML = ''; clearTimeout(init.t); init.t = setTimeout(find, 160); });
    $('q').addEventListener('focus', function () { loadIndex(); }, { once: true });
    var drop = $('drop'), file = $('file');
    $('pickBtn').addEventListener('click', function (e) { e.stopPropagation(); file.click(); });
    drop.addEventListener('click', function () { file.click(); });
    file.addEventListener('change', function () { var f = file.files && file.files[0]; file.value = ''; pick(f); });
    ['dragenter', 'dragover'].forEach(function (n) { drop.addEventListener(n, function (e) { e.preventDefault(); drop.classList.add('over'); }); });
    ['dragleave', 'drop'].forEach(function (n) { drop.addEventListener(n, function (e) { e.preventDefault(); drop.classList.remove('over'); }); });
    drop.addEventListener('drop', function (e) { pick(e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]); });
    doc.addEventListener('paste', function (e) { if ($('work').classList.contains('on')) return; var it = (e.clipboardData && e.clipboardData.items) || []; for (var i = 0; i < it.length; i++) if (/^image\//.test(it[i].type)) { pick(it[i].getAsFile()); break; } });
    $('chips').addEventListener('click', function (e) { var b = e.target.closest('.chip'); if (!b) return; var k = b.getAttribute('data-k'); S.proc = S.proc === k ? '' : k; S.row = -1; ev('qty_proc', { k: k }); compute(); draw(); });
    var rowGo = function (e) { var tr = e.target.closest('tr[data-i]'); if (!tr) return; var i = +tr.getAttribute('data-i'), k = tr.getAttribute('data-p'); S.proc = k; S.row = S.row === i && S.proc === k ? -1 : i; compute(); draw(); };
    $('res').addEventListener('click', rowGo);
    $('res').addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); rowGo(e); } });
    $('ch').addEventListener('change', function () { var v = Math.round(Number($('ch').value)); if (!(v >= 2000 && v <= 3500)) { $('ch').value = S.ceil; toast('천장 높이는 2000~3500mm 사이로 넣어 주세요.'); return; }
      if (!S.apt) { S.ceil = v; compute(); draw(); return; }
      var apt = S.apt, i = S.i; root.JJPlans.qty(apt, i, v).then(function (r) { if (S.apt !== apt || S.i !== i || Math.round(Number($('ch').value)) !== v) return; S.ceil = v; S.srv = r; compute(); draw(); }, function () { $('ch').value = S.ceil; toast('물량을 다시 계산하지 못했습니다. 잠시 뒤 다시 해 보세요.'); }); });
    $('copy').addEventListener('click', function () { var t = text(); (root.navigator.clipboard ? root.navigator.clipboard.writeText(t) : Promise.reject()).then(function () { toast('물량을 복사했습니다.'); }, function () { var ta = doc.createElement('textarea'); ta.value = t; doc.body.appendChild(ta); ta.select(); try { doc.execCommand('copy'); toast('물량을 복사했습니다.'); } catch (_e) { toast('복사하지 못했습니다.'); } doc.body.removeChild(ta); }); });
    $('again').addEventListener('click', function () { $('work').classList.remove('on'); $('pick').style.display = ''; S.plan = null; try { root.scrollTo(0, 0); } catch (e) {} });
    // 주소로 바로 열기: qty.html?apt=A10019837&n=이름
    var m = /[?&]apt=([A-Za-z0-9]+)/.exec(root.location.search); if (m) { var nm = ''; try { nm = decodeURIComponent((/[?&]n=([^&]+)/.exec(root.location.search) || [])[1] || ''); } catch (e) {} openApt({ c: m[1], n: nm || '고르신 단지' }); }
  }
  root.JJQtyApp = { start: start, version: VER };
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', init); else init();
})(window);
