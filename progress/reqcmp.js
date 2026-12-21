/* 의뢰서 대조 — 견적서 직원 보기(quote.html &pv=1)에만 붙는 넷째 탭.
   2026-12-22 대표 「의뢰서랑 견적서를 왔다갔다 비교하는 게 너무 불편」 「더러워 보이지 않도록 신중하게 디자인」
   왼쪽 = 고객이 의뢰서에서 고른 것, 오른쪽 = 그 공종의 견적 줄. 고객 화면·인쇄·견적서 파일에는 나오지 않는다.
   모양 원칙: 색 상자·알약·아이콘 없이 글과 가는 선만. 초록은 쓰지 않고, 「견적에 없음」 한 곳에만 적갈색. */
(function () {
  'use strict';
  var CSS = '' +
    '.rc{padding:6px 2px 0;font-variant-numeric:tabular-nums}' +
    '.rc-staff{font-size:12.5px;color:#6B7067;margin:14px 0 0}' +
    '.rc-sum{display:grid;grid-template-columns:repeat(4,1fr);margin-top:14px;border-top:1px solid #1C1F1B;border-bottom:1px solid #DCDFD8}' +
    '.rc-sum div{padding:16px 0 14px;border-left:1px solid #DCDFD8;padding-left:14px}.rc-sum div:first-child{border-left:none;padding-left:0}' +
    '.rc-sum b{display:block;font-size:26px;font-weight:600;line-height:1.1;letter-spacing:-.5px}.rc-sum span{display:block;margin-top:6px;font-size:12.5px;color:#6B7067}' +
    '.rc-sum .w b{color:#9A3B1E}' +
    '.rc h3{font-size:13px;font-weight:600;color:#6B7067;margin:34px 0 10px;letter-spacing:0}' +
    '.rc-memo{margin:0;padding:2px 0 2px 14px;border-left:2px solid #1C1F1B;font-size:15px;line-height:1.85;white-space:pre-line}' +
    '.rc-facts{display:flex;flex-wrap:wrap;gap:6px 22px;margin:0;font-size:13.5px;line-height:1.7;color:#1C1F1B}.rc-facts span{white-space:nowrap}' +
    '.rc-head{display:grid;grid-template-columns:44% 56%;margin-top:34px;padding-bottom:8px;border-bottom:1px solid #1C1F1B;font-size:13px;font-weight:600;color:#6B7067}' +
    '.rc-head span:last-child{padding-left:20px}' +
    '.rc-row{display:grid;grid-template-columns:44% 56%;border-bottom:1px solid #DCDFD8}' +
    '.rc-l{padding:16px 16px 16px 0}.rc-r{padding:16px 0 16px 20px;border-left:1px solid #DCDFD8;min-width:0}' +
    '.rc-l b{font-size:15px;font-weight:600}.rc-l small{font-size:12.5px;color:#6B7067;margin-left:8px;font-weight:400}' +
    '.rc-l ul{list-style:none;margin:8px 0 0;padding:0}.rc-l li{font-size:13.5px;line-height:1.75;color:#1C1F1B}' +
    '.rc-l li.nf{color:#9A3B1E}.rc-l li em{font-style:normal;font-size:12px;margin-left:6px}' +
    '.rc-l p{margin:8px 0 0;font-size:12.5px;line-height:1.7;color:#6B7067}' +
    '.rc-r details{border:none}.rc-r summary{padding:0;font-size:14.5px;font-weight:500;align-items:baseline}' +
    '.rc-r summary::after{content:"＋";font-size:12px;margin-left:10px}.rc-r details[open] summary::after{content:"－"}' +
    '.rc-r summary span:first-child small{font-size:12.5px;color:#6B7067;margin-left:8px;font-weight:400}' +
    '.rc-r summary span:last-child{font-weight:600}' +
    '.rc-ln{width:100%;border-collapse:collapse;margin-top:10px;font-size:12.5px;line-height:1.55}' +
    '.rc-ln td{padding:5px 0;border-top:1px solid #DCDFD8;vertical-align:top}.rc-ln td:last-child{text-align:right;white-space:nowrap;padding-left:12px;color:#6B7067}' +
    '.rc-soft{font-size:14.5px;color:#6B7067}.rc-soft small{display:block;margin-top:4px;font-size:12.5px}' +
    '.rc-none{font-size:14.5px;font-weight:600;color:#9A3B1E}.rc-none small{display:block;margin-top:4px;font-size:12.5px;font-weight:400;color:#6B7067}' +
    '.rc-leg{margin:22px 0 0;font-size:12.5px;line-height:1.8;color:#6B7067}' +
    '.rc-wait{padding:40px 0;font-size:14px;color:#6B7067}' +
    '@media(max-width:560px){.rc-sum{grid-template-columns:repeat(2,1fr)}.rc-sum div:nth-child(3){border-left:none;padding-left:0}.rc-sum div:nth-child(n+3){border-top:1px solid #DCDFD8}' +
    '.rc-head{display:none}.rc-row{display:block;padding:16px 0}.rc-l{padding:0}.rc-r{padding:12px 0 0 14px;margin-top:12px;border-left:2px solid #DCDFD8}.rc-rows{margin-top:28px;border-top:1px solid #1C1F1B}}' +
    '@media print{#p-c,.tab[data-p="c"]{display:none !important}}';

  /* 의뢰서 공종 → 견적 공종. tr = 견적 공종 이름, ln = 공종과 상관없이 품목 글로 찾을 때 */
  var MAP = {
    preparation: { tr: /사전/ }, demolition: { tr: /철거|폐기/ }, wallpaper: { tr: /도배/ }, flooring: { tr: /바닥/ },
    sink: { tr: /가구|싱크|주방/ }, bathroom: { tr: /욕실|도기|수전/ }, tile: { tr: /타일/ }, balcony: { ln: /확장|발코니|베란다/, name: '베란다 관련 줄' },
    entrance: { ln: /중문|신발장|현관문|현관\s*(바닥\s*)?타일|현관\s*(전신\s*)?거울|현관\s*센서/, name: '현관 관련 줄' }, carpentry: { tr: /목공/ }, lighting: { tr: /전기|조명/ }, plumbing: { tr: /설비/ },
    painting: { tr: /도장/ }, window: { tr: /창호|샷시/ }, film: { tr: /필름/ }, etc: { tr: /기타/ }
  };
  /* 세부 선택 → 견적 줄에서 찾을 말. null = 방식·등급이라 줄로 찾지 않는다 */
  function both(a, b) { return function (s) { return a.test(s) && b.test(s); }; }
  var PICK = {
    ventilator: /환풍기|환기/, accessoryWork: /액세서리|수건|휴지|욕실장/, porcelain: /양변기|세면/, tub: /욕조/, showerBooth: /샤워/, waterproof: /방수/, groutBath: /줄눈/,
    middleDoor: /중문/, entryMirror: both(/현관/, /거울/), gangmaru: /강마루/, janpan: /장판/, thresholdRemove: /문턱/, molding: /몰딩|걸레받이|문선/, wallInsulation: /단열/,
    shoeCabinet: /신발장/, doorLock: /도어락/, tileKitchen: both(/주방/, /타일/), tileEntrance: both(/현관/, /타일/), tileBalcony: both(/발코니|베란다/, /타일/), tileBathroom: both(/욕실/, /타일/),
    brandNone: null, methodOverlay: null, methodRemove: null
  };
  var STOP = /^(공사|교체|설치|시공|전체|기본|일반|추가|신규|및)$/;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function won(n) { return Math.round(n || 0).toLocaleString('ko-KR'); }
  function hay(sec, l) { return sec.trade + ' ' + (l.item || '') + ' ' + (l.spec || ''); }

  function pickRule(p) {
    if (Object.prototype.hasOwnProperty.call(PICK, p.id)) return PICK[p.id];
    if (/^silk/.test(p.id)) return /실크/;
    if (/^hapji/.test(p.id)) return /합지/;
    var w = String(p.label || '').replace(/\(.*?\)/g, ' ').split(/[\s·\/,]+/).filter(function (x) { return x.length >= 2 && !STOP.test(x); })[0];
    return w ? new RegExp(w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')) : null;
  }
  function has(rule, s) { return typeof rule === 'function' ? rule(s) : rule.test(s); }

  /* 공간 정보에서 그 공종에 붙여 보여 줄 한 줄 */
  function spaceNote(id, sp, facts) {
    var a = [];
    if (id === 'bathroom') (sp.bathrooms || []).forEach(function (b, i) {
      var x = []; if (b.tileMethod) x.push('타일 ' + b.tileMethod); x.push(b.tub ? '욕조' : '욕조 없음'); if (b.showerBooth) x.push('샤워부스'); if (b.ceiling) x.push('천장'); if (b.door) x.push('문');
      a.push(((sp.bathrooms || []).length > 1 ? '욕실 ' + (i + 1) + ': ' : '') + x.join(' · '));
    });
    if (id === 'sink') { var k = sp.kitchen || {}, y = []; if (k.upperCabinet) y.push('상부장'); if (k.lowerCabinet) y.push('하부장'); if (k.cooktop) y.push(k.cooktop); if (k.hood) y.push('후드'); if (k.wallTile) y.push('벽 타일'); if (y.length) a.push(y.join(' · ')); }
    if (id === 'window') { var w = sp.windows || {}; if (w.replace) a.push('공간 정보의 샷시 칸: 「' + w.replace + '」' + (w.type ? ' · ' + w.type : '')); }
    if (id === 'balcony' || id === 'tile') { var v = (sp.verandas || []).map(function (x) { return (x.expand ? '확장' : '확장 안 함') + (x.floor ? ', 바닥 ' + x.floor : ''); }); if (v.length && id === 'balcony') a.push('베란다 ' + v.join(' / ')); }
    if (id === 'entrance') { var e = sp.entryway || {}, z = []; if (e.middleDoor) z.push('중문'); if (e.shoeCabinet) z.push('신발장'); if (e.tile) z.push('바닥 타일'); if (e.doorFilm) z.push('현관문 필름'); if (z.length) a.push('공간 정보: ' + z.join(' · ')); }
    return a.join(' / ');
  }

  function build(d, req, rid) {
    var secs = d.sections || [], used = {}, all = [];
    secs.forEach(function (s, si) { (s.lines || []).forEach(function (l) { all.push({ si: si, s: s, l: l, h: hay(s, l) }); }); });
    var rows = (req.works || []).map(function (w) {
      var m = MAP[w.id] || {}, hit = [];
      if (m.tr) secs.forEach(function (s, si) { if (m.tr.test(s.trade)) { used[si] = 1; (s.lines || []).forEach(function (l) { hit.push({ s: s, l: l }); }); } });
      else if (m.ln) all.forEach(function (x) { if (m.ln.test((x.l.item || ''))) hit.push(x); });
      var picks = (w.picks || []).map(function (p) { var r = pickRule(p); return { label: p.label, st: r ? (all.some(function (x) { return has(r, x.h); }) ? 'ok' : 'nf') : 'na' }; });
      return { w: w, hit: hit, picks: picks, share: !m.tr, name: m.name || '', soft: !!w.later && !picks.length };
    });
    var extra = []; secs.forEach(function (s, si) { if (!used[si]) extra.push(s); });
    var memo = String(req.memo || '');
    var nIn = rows.filter(function (r) { return r.hit.length; }).length, nMiss = rows.filter(function (r) { return !r.hit.length && !r.soft; }).length;

    function right(hit, share, name, soft) {
      if (!hit.length && soft) return '<div class="rc-soft">견적에 넣지 않음<small>고른 세부가 없는 공종입니다.</small></div>';
      if (!hit.length) return '<div class="rc-none">견적에 없음<small>의뢰서에서는 골랐습니다. 뺀 이유가 있는지 확인하세요.</small></div>';
      var sum = hit.reduce(function (a, x) { return a + (x.l.amount || 0); }, 0), tr = [];
      hit.forEach(function (x) { if (tr.indexOf(x.s.trade) < 0) tr.push(x.s.trade); });
      return '<details><summary><span>' + esc(name || tr.join(' · ')) + '<small>' + hit.length + '줄' + (share ? ' · 다른 공종 금액과 겹침' : '') + '</small></span><span>' + won(sum) + '</span></summary>' +
        '<table class="rc-ln">' + hit.map(function (x) { return '<tr><td>' + esc(x.l.item) + '</td><td>' + (x.l.amount ? won(x.l.amount) : '-') + '</td></tr>'; }).join('') + '</table></details>';
    }
    var f = req.facts || {}, fa = [];
    if (f['건물유형']) fa.push(f['건물유형']);
    if (f['평수']) fa.push(f['평수'] + '평' + (f['전용면적'] ? ' (전용 ' + f['전용면적'] + '㎡)' : ''));
    if (f['준공년도']) fa.push(f['준공년도'] + '년 준공');
    if (f['층수']) fa.push(f['층수'] + '층' + (f['엘리베이터'] ? ', 승강기 ' + f['엘리베이터'] : ''));
    if (f['방개수'] || f['욕실개수']) fa.push('방 ' + (f['방개수'] || '-') + ' · 욕실 ' + (f['욕실개수'] || '-'));
    if (f['베란다']) fa.push('베란다 ' + f['베란다']);
    if (f['거주상태']) fa.push(f['거주상태']);
    if (f['자재등급']) fa.push('자재 ' + f['자재등급']);
    if (f['공사방식']) fa.push(f['공사방식']);
    fa.push('예산 ' + (f['예산'] || '적지 않음'));
    if (f['시공시작일']) fa.push('시공 시작 ' + f['시공시작일']);
    if (f['입주예정일']) fa.push('입주 ' + f['입주예정일']);

    var h = '<div class="rc"><p class="rc-staff">직원 화면에만 보입니다' + (rid ? ' · 의뢰서 ' + esc(rid) : '') + (f['접수일'] ? ' · ' + esc(String(f['접수일']).slice(0, 10)) + ' 접수' : '') + '</p>' +
      '<div class="rc-sum"><div><b>' + rows.length + '</b><span>의뢰서에서 고른 공종</span></div><div><b>' + nIn + '</b><span>견적에 들어감</span></div>' +
      '<div' + (nMiss ? ' class="w"' : '') + '><b>' + nMiss + '</b><span>견적에 없음</span></div><div><b>' + extra.length + '</b><span>의뢰서에 없던 공종</span></div></div>';
    if (memo) h += '<h3>고객이 적은 말</h3><p class="rc-memo">' + esc(memo) + '</p>';
    h += '<h3>집과 조건</h3><p class="rc-facts">' + fa.map(function (x) { return '<span>' + esc(x) + '</span>'; }).join('') + '</p>' +
      (req.allLater ? '<p class="rc-leg" style="margin-top:10px">「모두 상담 후 결정」을 켠 의뢰입니다. 고른 공종은 원하는 범위이고, 세부는 상담에서 정합니다.</p>' : '');
    h += '<div class="rc-head"><span>의뢰서</span><span>견적서</span></div><div class="rc-rows">';
    rows.forEach(function (r) {
      var sn = spaceNote(r.w.id, req.space || {}, f);
      h += '<div class="rc-row"><div class="rc-l"><b>' + esc(String(r.w.label).replace(/\s*\(.*?\)\s*$/, '')) + '</b>' + (r.w.later ? '<small>' + (r.picks.length ? '세부는 상담 후 결정' : '고른 세부 없음 · 상담 후 결정') + '</small>' : '') +
        (r.picks.length ? '<ul>' + r.picks.map(function (p) { return '<li' + (p.st === 'nf' ? ' class="nf"' : '') + '>' + esc(p.label) + (p.st === 'nf' ? '<em>견적 줄에서 못 찾음</em>' : '') + '</li>'; }).join('') + '</ul>' : '') +
        (sn ? '<p>' + esc(sn) + '</p>' : '') + '</div><div class="rc-r">' + right(r.hit, r.share, r.name, r.soft) + '</div></div>';
    });
    h += '</div>';
    if (extra.length) {
      h += '<div class="rc-head"><span>의뢰서에 없던 공종</span><span>견적서</span></div><div class="rc-rows">';
      extra.forEach(function (s) {
        var key = String(s.trade).split(/[·\s]/)[0], inMemo = key && memo.indexOf(key) >= 0;
        h += '<div class="rc-row"><div class="rc-l"><b>' + esc(s.trade) + '</b><p>' + (inMemo ? '고객 메모에 「' + esc(key) + '」가 있습니다.' : '의뢰서에서 고르지 않았습니다. 우리가 넣은 공종입니다.') + '</p></div>' +
          '<div class="rc-r">' + right((s.lines || []).map(function (l) { return { s: s, l: l }; }), false) + '</div></div>';
      });
      h += '</div>';
    }
    h += '<p class="rc-leg">세부 선택은 견적 줄의 글자와 맞춰 본 것입니다. 표현이 다르면 「못 찾음」으로 나올 수 있으니, 그 줄만 눈으로 확인하면 됩니다.</p></div>';
    return h;
  }

  var cache = {}, wantOpen = false;
  function mount(d, body) {
    var tabs = document.querySelector('.tabs'), last = document.getElementById('p-i');
    if (!tabs || !last || document.getElementById('p-c')) return;
    if (!document.getElementById('rc-css')) { var st = document.createElement('style'); st.id = 'rc-css'; st.textContent = CSS; document.head.appendChild(st); }
    var tab = document.createElement('div'); tab.className = 'tab'; tab.setAttribute('data-p', 'c'); tab.textContent = '의뢰 대조'; tabs.appendChild(tab);
    var pane = document.createElement('div'); pane.className = 'pane'; pane.id = 'p-c'; pane.innerHTML = body; last.parentNode.insertBefore(pane, last.nextSibling);
    function show() {
      [].forEach.call(document.querySelectorAll('.tab'), function (x) { x.classList.remove('on'); });
      [].forEach.call(document.querySelectorAll('.pane'), function (x) { x.classList.remove('on'); });
      tab.classList.add('on'); pane.classList.add('on');
    }
    tab.onclick = function () { wantOpen = true; show(); window.scrollTo(0, 0); };
    [].forEach.call(tabs.querySelectorAll('.tab'), function (x) { if (x !== tab) x.addEventListener('click', function () { wantOpen = false; }); });
    if (wantOpen) show();
  }
  function mark(d, token, api) {
    if (!d || !d.sections || !token || !api) return;
    var c = cache[token];
    if (c && c.req) { mount(d, build(d, c.req, c.rid)); return; }
    if (c && c.none) return;
    mount(d, '<div class="rc"><p class="rc-wait">의뢰서를 불러오고 있습니다.</p></div>');
    if (c && c.wait) { c.d = d; return; }
    cache[token] = { wait: true, d: d };
    fetch(api + '?q=' + encodeURIComponent(token) + '&rq=1', { redirect: 'follow' }).then(function (r) { return r.json(); }).then(function (j) {
      var cur = cache[token].d;
      if (!j || !j.ok || !j.req) throw 0;
      cache[token] = { req: j.req, rid: j.requestId || '' };
      var p = document.getElementById('p-c'); if (p) p.innerHTML = build(cur, j.req, j.requestId || ''); else mount(cur, build(cur, j.req, j.requestId || ''));
    }).catch(function () {
      cache[token] = { none: true };
      var p = document.getElementById('p-c'); if (p) p.innerHTML = '<div class="rc"><p class="rc-wait">이 견적에 이어진 의뢰서를 찾지 못했습니다.</p></div>';
    });
  }
  window.JJReqCmp = { mark: mark, build: build };
})();
