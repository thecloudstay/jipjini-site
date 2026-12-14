// 2026-12-14 견적 항목 문의 — 대표 「메모기능은 공종별 요청으로 만들지 말고 견적서 세부항목마다 바로 체크해서」 · 화면 말은 부드럽게(「문의」)
//   고객: 견적 세부항목 한 줄을 누르면 그 줄 아래가 펼쳐지고 「문의 / 원하는 모델 / 변경 요청」 가운데 하나를 짧게 남긴다. 사진도 그 줄에 붙인다.
//         문의한 줄에는 「문의함」이 남고, 코디 답도 그 줄 아래에 보인다. 금액·수량은 고객이 못 바꾼다 — 「변경 요청」으로만 남고 코디가 승인한다.
//         줄에 없는 것은 맨 아래 「견적에 없는 것 문의하기」(사진 가능) · 연락 가능 시간 · 요청사항.
//   직원(콘솔 로그인한 기기에서 연 미리보기): 고객 글은 못 쓰고, 줄마다 「코디 답」을 바로 남기고 확인·처리 표시 — 옛 「상담 메모」(assets/consult_memo.js) 기능을 여기로 합침.
//   쓰는 곳: 고객 페이지 progress/index.html(JJAsk.mountProgress) · 견적서 quote.html(JJAsk.decorateQuote)
//   서버: 슈퍼베이스 함수 jj-portal(고객, 토큰 k) · jj-api(직원, 콘솔 로그인). 파일은 비공개 창고 portal-files(20MB, jpg·png·heic·webp·pdf).
(function () {
  if (window.JJAsk) return;
  var BASE = 'https://pnqyysuyrovgnmrchrrg.supabase.co', FN = BASE + '/functions/v1/jj-portal';
  var qs = new URLSearchParams(location.search);
  var k = (qs.get('k') || qs.get('pk') || '').trim();
  if (!/^[A-Za-z0-9_-]{12,64}$/.test(k)) { try { k = localStorage.getItem('jj_pk') || ''; } catch (_e) { k = ''; } }
  var DEMO = qs.get('demo') === '1';
  var STAFF = (function () { try { return !!localStorage.getItem('jj_staff'); } catch (_e) { return false; } })();
  var PV = /[?&]pv=1/.test(location.search) || STAFF;
  var RO = PV || DEMO;   // 고객 글 쓰기 막음
  var MAX = 20 * 1024 * 1024, EXT = /\.(jpe?g|png|heic|heif|webp|pdf)$/i;
  var ST = { '새것': '코디 확인 전', '읽음': '코디가 봤어요', '처리': '답변 완료', '승인': '반영하기로 함', '반려': '이번엔 반영 안 함' };
  var KN = { inquiry: '문의', model: '원하는 모델', change: '변경 요청', file: '사진', memo: '문의' };
  var D = null, Q = '', openLn = {}, kindOf = {}, draft = {}, busy = false, views = [], timer = 0;
  if (/^[A-Za-z0-9_-]{12,64}$/.test(k) && qs.get('k')) { try { localStorage.setItem('jj_pk', k); } catch (_s) {} }

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function won(n) { return (Number(n) || 0).toLocaleString('ko-KR') + '원'; }
  function num(n) { return (Math.round((Number(n) || 0) * 100) / 100).toLocaleString('ko-KR'); }
  function when(t) { var d = new Date(t); if (isNaN(d)) return ''; return (d.getMonth() + 1) + '/' + d.getDate() + ' ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }
  var CSS = '.ak{font-family:var(--jjf,"IBM Plex Sans KR",sans-serif);color:#1C1F1B}' +
    '.ak-lead{font-size:15px;color:#5F645B;line-height:1.75;margin:0 0 14px}' +
    '.ak-sum{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid #1C1F1B;border-bottom:1px solid #DCDFD8;margin:0 0 16px}.ak-sum div{padding:10px 4px;text-align:center}.ak-sum div+div{border-left:1px solid #DCDFD8}.ak-sum b{display:block;font-size:22px;line-height:1.3}.ak-sum small{font-size:12.5px;color:#5F645B}' +
    'details.ak-tr{border-top:1px solid #DCDFD8}details.ak-tr:last-of-type{border-bottom:1px solid #DCDFD8}details.ak-tr>summary{list-style:none;display:flex;gap:10px;align-items:baseline;padding:14px 2px;cursor:pointer}details.ak-tr>summary::-webkit-details-marker{display:none}.ak-tn{flex:1;font-size:16.5px;font-weight:700}.ak-tc{font-size:13px;color:#5F645B}.ak-tc.on{color:#1F5E2E;font-weight:700}' +
    '.ak-ln{display:grid;grid-template-columns:1fr auto;gap:2px 10px;width:100%;text-align:left;background:none;border:0;border-top:1px dashed #DCDFD8;padding:11px 2px;font:inherit;color:inherit;cursor:pointer}.ak-ln b{font-size:15px;font-weight:600;line-height:1.5}.ak-ln small{font-size:12.5px;color:#5F645B;line-height:1.5}.ak-ln .r{text-align:right;font-size:14px;white-space:nowrap}.ak-ln small.r{font-size:12.5px;color:#1F5E2E}' +
    '.ak-mk{display:inline-block;font-size:12px;font-weight:700;color:#1F5E2E;border:1px solid #1F5E2E;border-radius:4px;padding:0 6px;margin-left:6px;vertical-align:1px;line-height:1.6}.ak-mk.re{background:#1F5E2E;color:#fff}' +
    '.ak-tap{display:inline-block;font-size:12px;color:#5F645B;border:1px solid #DCDFD8;border-radius:4px;padding:0 6px;margin-left:6px;line-height:1.6;white-space:nowrap}.ak-tag{margin-top:3px}' +
    '.ak-p{padding:4px 2px 14px}.ak-i{padding:9px 0;border-top:1px solid #EDEFEA;font-size:14.5px;line-height:1.7}.ak-i:first-child{border-top:0}.ak-k{font-size:12.5px;color:#5F645B;display:flex;gap:8px;flex-wrap:wrap}.ak-k .s{color:#1F5E2E}.ak-sub{font-size:13.5px;color:#5F645B}' +
    '.ak-re{margin:6px 0 0;padding:8px 12px;border-left:3px solid #1F5E2E;background:#F3F6F1;font-size:14.5px;line-height:1.7}' +
    '.ak-img{display:block;max-width:160px;max-height:120px;border:1px solid #DCDFD8;border-radius:4px;margin-top:4px}' +
    '.ak-ed{background:none;border:0;padding:0;font:inherit;font-size:13px;color:#5F645B;text-decoration:underline;cursor:pointer;margin-right:12px}' +
    '.ak-f{margin-top:8px;padding:12px;border:1px solid #1F5E2E;border-radius:4px;background:#fff;text-align:left}.ak-ch{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:10px}.ak-ch button{height:40px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:13.5px;color:#1C1F1B;cursor:pointer;padding:0 4px}.ak-ch button.on{border-color:#1F5E2E;color:#1F5E2E;font-weight:700;background:#F3F6F1}' +
    '.ak-f input,.ak-f select,.ak-f textarea{display:block;width:100%;min-width:0;height:46px;border:1px solid #DCDFD8;border-radius:4px;padding:0 11px;font:inherit;font-size:16px;background:#fff;color:#1C1F1B;margin-bottom:8px;box-sizing:border-box}.ak-f textarea{height:84px;padding:10px 11px;line-height:1.6;resize:vertical}' +
    '.ak-fb{display:grid;grid-template-columns:1fr 1.4fr;gap:8px}.ak-fb button{height:46px;border-radius:4px;font:inherit;font-size:15px;font-weight:700;cursor:pointer;border:1px solid #DCDFD8;background:#fff;color:#1C1F1B}.ak-fb .pri{background:#1F5E2E;border-color:#1F5E2E;color:#fff}.ak-fb button:disabled{opacity:.5}' +
    '.ak-f input[hidden]{display:none!important}.ak-note{font-size:13px;color:#5F645B;line-height:1.65;margin:2px 0 8px}.ak-msg{font-size:14px;margin-top:6px;color:#1F5E2E}.ak-msg.err{color:#B3261E}.ak-up div{font-size:13px;padding:2px 0}' +
    '.ak-ro{font-size:13.5px;background:#F7F7F5;padding:8px 12px;border-radius:4px;margin-bottom:12px}' +
    'details.ak-x{margin-top:18px;border-top:1px solid #DCDFD8;padding-top:6px}details.ak-x>summary{font-size:15px;font-weight:700;cursor:pointer;padding:6px 0}.ak-ct{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}.ak-ct button{height:38px;padding:0 12px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:14px;cursor:pointer}.ak-ct button.on{border-color:#1F5E2E;color:#1F5E2E;font-weight:700}.ak-log{font-size:13px;color:#5F645B;line-height:1.8}' +
    'tr.ak-q td{cursor:pointer}tr.ak-q.on td{background:#F3F6F1}tr.ak-qp td{padding:0 8px 10px!important;background:#F3F6F1;text-align:left!important;white-space:normal!important}' +
    '@media print{.ak-tap,.ak-f,tr.ak-qp,.ak-x,.ak-ext{display:none!important}}';
  function css() { if (document.getElementById('akCss')) return; var st = document.createElement('style'); st.id = 'akCss'; st.textContent = CSS; document.head.appendChild(st); }

  // ── 서버 ──
  function post(body) {
    if (DEMO) return Promise.resolve({ ok: false, err: '예시 화면에서는 저장되지 않습니다.' });
    body.k = k; if (Q) body.q = Q; if (RO) body.pv = 1;
    return fetch(FN, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(function (r) { return r.json(); });
  }
  // 직원: 콘솔에 로그인한 기기면 jj-api 로 답글·확인 (콘솔 고객 요청함과 같은 함수)
  function staffAuth() { try { var c = JSON.parse(localStorage.getItem('jjf_conf') || 'null'); if (!c || !c.url || !c.anon) return null; var key = 'sb-' + c.url.replace(/^https:\/\//, '').split('.')[0] + '-auth-token', s = JSON.parse(localStorage.getItem(key) || 'null'); return s && s.refresh_token ? { c: c, key: key, s: s } : null; } catch (_e) { return null; } }
  var CAN_STAFF = STAFF && !!staffAuth();
  function staffTok() {
    var A = staffAuth(); if (!A) return Promise.reject(new Error('콘솔에 로그인한 기기에서 남길 수 있습니다'));
    if ((A.s.expires_at || 0) * 1000 > Date.now() + 90000) return Promise.resolve({ t: A.s.access_token, a: A.c.anon });
    return fetch(A.c.url + '/auth/v1/token?grant_type=refresh_token', { method: 'POST', headers: { apikey: A.c.anon, 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token: A.s.refresh_token }) }).then(function (r) { return r.json(); }).then(function (n) {
      if (!n || !n.access_token) throw new Error('콘솔 로그인이 끝났습니다 — 콘솔에서 다시 로그인해 주세요'); var keep = Object.assign({}, A.s, n); if (!keep.expires_at && n.expires_in) keep.expires_at = Math.floor(Date.now() / 1000) + n.expires_in; localStorage.setItem(A.key, JSON.stringify(keep)); return { t: n.access_token, a: A.c.anon }; });
  }
  function staffCall(fn, args) {
    return staffTok().then(function (x) { return fetch(BASE + '/functions/v1/jj-api', { method: 'POST', headers: { 'Content-Type': 'application/json', apikey: x.a, Authorization: 'Bearer ' + x.t }, body: JSON.stringify({ fn: fn, args: args }) }); })
      .then(function (r) { return r.json(); }).then(function (j) { if (!j || !j.ok) throw new Error((j && j.e) || '처리하지 못했습니다'); return j.v; });
  }

  // ── 자료 ──
  function lines() { var out = []; ((D && D.공종) || []).forEach(function (t) { (t.항목 || []).forEach(function (x) { out.push(Object.assign({ 공종: t.이름 }, x)); }); }); return out; }
  function itemsOf(ln) { return ((D && D.요청) || []).filter(function (x) { return ln === 'g' ? x.줄 == null : x.줄 === ln; }); }
  function markOf(ln) {
    var all = itemsOf(ln), mine = all.filter(function (x) { return x.누가 === '고객'; }), re = all.filter(function (x) { return x.누가 === '코디'; });
    return (mine.length ? '<span class="ak-mk">문의함' + (mine.length > 1 ? ' ' + mine.length : '') + '</span>' : '') + (re.length ? '<span class="ak-mk re">코디 답 ' + re.length + '</span>' : '');
  }
  function body(x) {
    var d = x.자료 || {};
    if (x.종류 === 'model') return '<b>' + esc(d.모델 || d.제품명 || '모델') + '</b>' + (d.링크 ? ' · <a href="' + esc(d.링크) + '" target="_blank" rel="noopener nofollow">제품 링크</a>' : '') + (d.메모 ? '<div class="ak-sub">' + esc(d.메모) + '</div>' : '');
    if (x.종류 === 'file') { var pdf = /pdf/.test(d.형식 || ''); return x.주소 ? (pdf ? '<a href="' + esc(x.주소) + '" target="_blank" rel="noopener">' + esc(d.원래이름 || 'PDF') + ' 열기</a>' : '<a href="' + esc(x.주소) + '" target="_blank" rel="noopener"><img class="ak-img" src="' + esc(x.주소) + '" alt="붙인 사진"></a>') : esc(d.원래이름 || '파일'); }
    if (x.종류 === 'change') return '<b>' + esc(d.요청 || '') + '</b>' + (d.값 ? ' → ' + esc(d.값) : '') + (d.메모 ? '<div class="ak-sub">' + esc(d.메모) + '</div>' : '') + (d.결정 ? '<div class="ak-sub">코디 · ' + esc(ST[d.결정] || d.결정) + (d.결정메모 ? ' · ' + esc(d.결정메모) : '') + '</div>' : '');
    return esc(d.글 || '');
  }
  // 한 줄 아래 펼침: 남긴 것 · 코디 답 · 입력칸
  function panel(ln) {
    var all = itemsOf(ln), h = '';
    var tops = all.filter(function (x) { return !(x.누가 === '코디' && x.위 && all.some(function (y) { return y.id === x.위; })); });
    tops.forEach(function (x) {
      var kids = all.filter(function (y) { return y.누가 === '코디' && y.위 === x.id; });
      if (x.누가 === '코디') { h += '<div class="ak-i"><div class="ak-re"><div class="ak-k">코디 · ' + when(x.시각) + '</div>' + body(x) + '</div></div>'; return; }
      h += '<div class="ak-i"><div class="ak-k"><span>' + KN[x.종류] + '</span><span>' + when(x.시각) + (x.고친시각 ? ' 고침' : '') + '</span><span class="s">' + (ST[x.상태] || x.상태) + '</span></div>' + body(x) +
        (x.고칠수있음 && !RO ? '<div><button type="button" class="ak-ed" data-del="' + x.id + '">지우기</button></div>' : '') +
        (CAN_STAFF && /새것|읽음/.test(x.상태) ? '<div>' + (x.상태 === '새것' ? '<button type="button" class="ak-ed" data-mark="읽음" data-id="' + x.id + '">확인</button>' : '') + (x.종류 !== 'change' ? '<button type="button" class="ak-ed" data-mark="처리" data-id="' + x.id + '">처리</button>' : '') + '</div>' : '') +
        kids.map(function (y) { return '<div class="ak-re"><div class="ak-k">코디 답 · ' + when(y.시각) + '</div>' + body(y) + '</div>'; }).join('') + '</div>';
    });
    if (CAN_STAFF) h += '<div class="ak-f" data-ln="' + ln + '" data-staff="1"><textarea data-n="글" maxlength="1500" placeholder="코디 답·안내 (고객 화면 이 항목 아래에 바로 보임)">' + esc((draft[ln] || {}).글 || '') + '</textarea><div class="ak-fb" style="grid-template-columns:1fr"><button type="button" class="pri" data-save="staff">코디로 남기기</button></div><div class="ak-msg"></div></div>';
    else h += form(ln);   // 미리보기·예시는 고객이 보는 입력칸을 그대로 보이되 남기기는 막는다
    return '<div class="ak-p" data-p="' + ln + '">' + h + '</div>';
  }
  function form(ln) {
    var kd = ln === 'g' ? 'memo' : (kindOf[ln] || 'inquiry'), v = draft[ln] || {};
    var h = '<div class="ak-f" data-ln="' + ln + '">';
    if (ln !== 'g') h += '<div class="ak-ch">' + [['inquiry', '문의'], ['model', '원하는 모델'], ['change', '변경 요청']].map(function (c) { return '<button type="button" data-kind="' + c[0] + '"' + (kd === c[0] ? ' class="on"' : '') + '>' + c[1] + '</button>'; }).join('') + '</div>';
    if (kd === 'inquiry') h += '<textarea data-n="글" maxlength="800" placeholder="궁금한 점이나 바라는 점을 적어 주세요">' + esc(v.글) + '</textarea>';
    if (kd === 'memo') h += '<textarea data-n="글" maxlength="1500" placeholder="궁금한 점이나 바라는 점을 적어 주세요">' + esc(v.글) + '</textarea>';
    if (kd === 'model') h += '<input data-n="모델" maxlength="120" placeholder="모델명 (예: 대림 CC-711)" value="' + esc(v.모델) + '"><input data-n="링크" type="url" inputmode="url" maxlength="500" placeholder="제품 링크 (선택)" value="' + esc(v.링크) + '">';
    if (kd === 'change') h += '<select data-n="요청">' + (((D && D.선택지 && D.선택지.변경) || ['수량 변경', '빼 주세요', '사양 변경', '기타'])).map(function (s) { return '<option' + (v.요청 === s ? ' selected' : '') + '>' + esc(s) + '</option>'; }).join('') + '</select><input data-n="값" maxlength="60" placeholder="예: 2개로, 작은방만" value="' + esc(v.값) + '"><input data-n="메모" maxlength="800" placeholder="이유 (선택)" value="' + esc(v.메모) + '"><p class="ak-note">금액·수량은 코디가 확인한 뒤 수정 견적으로 다시 보내 드립니다.</p>';
    return h + '<input type="file" class="ak-file" accept="image/*,application/pdf,.heic,.heif" multiple hidden><div class="ak-fb"><button type="button" data-photo="1"' + (RO ? ' disabled' : '') + '>사진 붙이기</button><button type="button" class="pri" data-save="1"' + (RO ? ' disabled' : '') + '>' + (RO ? '미리보기 — 저장 안 됨' : '남기기') + '</button></div><div class="ak-up"></div><div class="ak-msg"></div></div>';
  }

  // ── 고객 페이지 보기: 공종별로 접고, 줄을 누르면 그 아래 펼침 ──
  function progressHtml() {
    var L = lines(), mine = ((D && D.요청) || []).filter(function (x) { return x.누가 === '고객'; }), re = ((D && D.요청) || []).filter(function (x) { return x.누가 === '코디'; });
    var h = (RO && !CAN_STAFF ? '<div class="ak-ro">' + (DEMO ? '예시 화면입니다. 저장되지 않습니다.' : '미리보기 화면입니다. 저장되지 않습니다.') + '</div>' : '') + (CAN_STAFF ? '<div class="ak-ro">직원 화면입니다. 항목마다 코디 답을 바로 남길 수 있습니다.</div>' : '') +
      '<p class="ak-lead">견적 항목을 누르면 그 항목에 바로 문의하실 수 있습니다. 코디 답도 그 아래에 나옵니다.</p>' +
      '<div class="ak-sum"><div><b>' + mine.length + '</b><small>내 문의</small></div><div><b>' + re.length + '</b><small>코디 답</small></div><div><b>' + mine.filter(function (x) { return x.상태 === '새것'; }).length + '</b><small>답 기다림</small></div></div>';
    if (!L.length) h += '<p class="ak-note">견적서가 나가면 여기에 견적 항목이 보입니다.</p>';
    ((D && D.공종) || []).forEach(function (t) {
      var n = 0, r = 0; (t.항목 || []).forEach(function (x) { itemsOf(x.줄).forEach(function (y) { if (y.누가 === '고객') n++; else r++; }); });
      var op = openLn['t:' + t.이름] || (t.항목 || []).some(function (x) { return openLn[x.줄]; });
      h += '<details class="ak-tr" data-t="' + esc(t.이름) + '"' + (op ? ' open' : '') + '><summary><span class="ak-tn">' + esc(t.이름) + '</span><span class="ak-tc' + (r ? ' on' : '') + '">' + (n || r ? '문의 ' + n + (r ? ' · 답 ' + r : '') : won(t.금액)) + '</span></summary>' +
        (t.항목 || []).map(function (x) {
          return '<button type="button" class="ak-ln" data-ln="' + x.줄 + '"><b>' + esc(x.이름) + markOf(x.줄) + '</b><span class="r">' + won(x.금액) + '</span><small>' + num(x.수량) + ' ' + esc(x.단위) + (x.규격 ? ' · ' + esc(x.규격) : '') + '</small><small class="r">' + (openLn[x.줄] ? '접기' : '이 항목 문의하기') + '</small></button>' + (openLn[x.줄] ? panel(x.줄) : '');
        }).join('') + '</details>';
    });
    h += generalHtml() + infoHtml() + logHtml();
    return h;
  }
  function generalHtml() { var n = itemsOf('g').length; return '<details class="ak-x" data-g="1"' + (openLn.g ? ' open' : '') + '><summary>견적에 없는 것 문의하기' + (n ? ' (' + n + ')' : '') + '</summary>' + panel('g') + '</details>'; }
  function infoHtml() {
    var v = (D && D.정보) || {}, ct = (D && D.선택지 && D.선택지.연락) || [];
    return '<details class="ak-x" data-info="1"' + (openLn.info ? ' open' : '') + '><summary>연락 가능 시간 · 요청사항' + (v.연락가능시간 ? ' — ' + esc(v.연락가능시간) : '') + '</summary><div class="ak-f" style="border-color:#DCDFD8"><div class="ak-ct">' + ct.map(function (s) { return '<button type="button" data-ct="' + esc(s) + '"' + (v.연락가능시간 === s ? ' class="on"' : '') + (RO ? ' disabled' : '') + '>' + esc(s) + '</button>'; }).join('') + '</div>' +
      '<input class="akCm" maxlength="120" placeholder="예: 평일 7시 이후 전화" value="' + esc(v.연락메모) + '"' + (RO ? ' disabled' : '') + '><textarea class="akRq" maxlength="1500" placeholder="예: 반려견이 있어요, 주차는 지하 2층"' + (RO ? ' disabled' : '') + '>' + esc(v.요청사항) + '</textarea>' +
      (RO ? '' : '<div class="ak-fb" style="grid-template-columns:1fr"><button type="button" class="pri" data-info-save="1">저장</button></div>') + '<div class="ak-msg"></div></div></details>';
  }
  function logHtml() { var L = (D && D.이력) || []; return L.length ? '<details class="ak-x"><summary>남기고 고친 기록 ' + L.length + '건</summary><div class="ak-log">' + L.map(function (l) { return when(l.시각) + ' · ' + esc(l.누가) + ' ' + esc(l.한일) + (l.무엇 ? ' · ' + esc(l.무엇) : ''); }).join('<br>') + '</div></details>' : ''; }

  // ── 견적서 보기: 표의 줄(tr data-tr·data-it)마다 표시와 펼침 줄 ──
  function decorate(v) {
    var tbl = v.el, seen = {}, byKey = {};
    lines().forEach(function (x) { var key = x.공종 + '|' + String(x.이름).trim(); (byKey[key] = byKey[key] || []).push(x); });
    [].forEach.call(tbl.querySelectorAll('tr.ak-qp'), function (p) { p.remove(); });
    [].forEach.call(tbl.querySelectorAll('tr[data-tr]'), function (tr) {
      var key = tr.getAttribute('data-tr') + '|' + String(tr.getAttribute('data-it') || '').trim(), c = seen[key] = (seen[key] || 0) + 1, x = (byKey[key] || [])[c - 1];
      if (!x) return;
      tr.classList.add('ak-q'); tr.setAttribute('data-ln', x.줄);
      var td = tr.querySelector('td'), mk = td.querySelector('.ak-tag');
      if (!mk) { mk = document.createElement('div'); mk.className = 'ak-tag'; td.appendChild(mk); }
      mk.innerHTML = markOf(x.줄) + (openLn[x.줄] ? '' : '<span class="ak-tap">' + '이 항목 문의하기' + '</span>');
      tr.classList.toggle('on', !!openLn[x.줄]);
      if (openLn[x.줄]) { var p = document.createElement('tr'); p.className = 'ak-qp'; p.innerHTML = '<td colspan="' + tr.children.length + '">' + panel(x.줄) + '</td>'; tr.parentNode.insertBefore(p, tr.nextSibling); }
    });
    if (v.extra) v.extra.innerHTML = '<h2>그 밖의 문의 · 연락</h2>' + generalHtml() + infoHtml();
  }

  function keep() { [].forEach.call(document.querySelectorAll('.ak-f[data-ln]'), function (f) { var ln = f.getAttribute('data-ln'), v = {}; [].forEach.call(f.querySelectorAll('[data-n]'), function (el) { v[el.getAttribute('data-n')] = el.value; }); draft[ln] = v; }); }
  function draw() {
    keep();
    views.forEach(function (v) { if (v.kind === 'progress') v.body.innerHTML = progressHtml(); else if (v.el.isConnected) decorate(v); });
  }
  function typing() { var a = document.activeElement; return busy || !!(a && a.closest && a.closest('.ak-f') && /INPUT|TEXTAREA|SELECT/.test(a.tagName)); }
  function load(force) {
    if (DEMO) { D = demo(); draw(); return Promise.resolve(); }
    if (!/^[A-Za-z0-9_-]{12,64}$/.test(k)) return Promise.resolve();
    return post({ op: 'get' }).then(function (j) { if (j && j.ok) { D = j; if (force || !typing()) draw(); } else if (!D) views.forEach(function (v) { if (v.body) v.body.innerHTML = '<p class="ak-lead">' + esc((j && j.err) || '지금 불러올 수 없습니다.') + '</p>'; }); })
      .catch(function () {});
  }
  function msg(scope, t, err) { var m = scope && scope.querySelector('.ak-msg'); if (m) { m.textContent = t; m.className = 'ak-msg' + (err ? ' err' : ''); } }
  function lnVal(s) { return s === 'g' ? 'g' : Number(s); }

  function upload(f, ln, files) {
    var box = f.querySelector('.ak-up'), list = Array.prototype.slice.call(files || []), chain = Promise.resolve(), ok = 0; busy = true;
    list.forEach(function (file) {
      var row = document.createElement('div'); box.appendChild(row);
      var name = file.name || 'photo.jpg';
      if (!EXT.test(name)) { row.textContent = name + ' — 사진(jpg·png·heic·webp)이나 PDF만 됩니다.'; return; }
      if (file.size > MAX) { row.textContent = name + ' — 20MB가 넘습니다.'; return; }
      row.textContent = name + ' — 올리는 중';
      chain = chain.then(function () {
        return post({ op: 'upload', 줄: ln === 'g' ? null : ln, 이름: name, 크기: file.size }).then(function (j) {
          if (!j || !j.ok) throw new Error((j && j.err) || '올리지 못했습니다');
          return fetch(j.주소, { method: 'PUT', headers: { 'Content-Type': j.형식, 'x-upsert': 'false' }, body: file }).then(function (r) { if (!r.ok) throw new Error('올리지 못했습니다 (' + r.status + ')'); return post({ op: 'upload_done', id: j.id }); });
        }).then(function (j) { if (!j || !j.ok) throw new Error((j && j.err) || '올리지 못했습니다'); ok++; row.textContent = name + ' — 붙였습니다'; }).catch(function (e) { row.textContent = name + ' — ' + e.message; });
      });
    });
    chain.then(function () { busy = false; if (ok) setTimeout(function () { load(true); }, 700); });
  }

  function onClick(e) {
    var b = e.target.closest ? e.target.closest('button, tr.ak-q') : null; if (!b) return;
    if (b.matches('tr.ak-q')) { if (e.target.closest('a')) return; var l0 = Number(b.getAttribute('data-ln')); openLn[l0] = !openLn[l0]; draw(); return; }
    if (b.disabled) return;
    if (b.classList.contains('ak-ln')) { var l1 = Number(b.getAttribute('data-ln')); openLn[l1] = !openLn[l1]; draw(); return; }
    var f = b.closest('.ak-f'), ln = f ? lnVal(f.getAttribute('data-ln')) : null;
    if (b.hasAttribute('data-kind')) { keep(); kindOf[ln] = b.getAttribute('data-kind'); draw(); return; }
    if (b.hasAttribute('data-ct')) { [].forEach.call(b.parentNode.querySelectorAll('[data-ct]'), function (x) { x.classList.toggle('on', x === b); }); return; }
    if (b.hasAttribute('data-photo')) { f.querySelector('.ak-file').click(); return; }
    if (b.hasAttribute('data-del')) { if (!confirm('지울까요? 지운 기록은 남습니다.')) return; post({ op: 'del', id: Number(b.getAttribute('data-del')) }).then(function (j) { if (j && j.ok) load(true); else alert((j && j.err) || '지우지 못했습니다'); }); return; }
    if (b.hasAttribute('data-mark')) { b.disabled = true; staffCall('api_portalMark', [[Number(b.getAttribute('data-id'))], b.getAttribute('data-mark')]).then(function () { load(true); }, function (er) { b.disabled = false; alert(er.message); }); return; }
    if (b.hasAttribute('data-info-save')) {
      var box = b.closest('.ak-f'), on = box.querySelector('[data-ct].on');
      b.disabled = true; msg(box, '저장하는 중');
      post({ op: 'info', 자료: { 연락가능시간: on ? on.getAttribute('data-ct') : '', 연락메모: box.querySelector('.akCm').value, 요청사항: box.querySelector('.akRq').value } }).then(function (j) { b.disabled = false; msg(box, j && j.ok ? j.안내 : (j && j.err) || '저장하지 못했습니다', !(j && j.ok)); if (j && j.ok) { openLn.info = true; load(true); } }, function () { b.disabled = false; msg(box, '연결이 원활하지 않습니다.', true); });
      return;
    }
    if (b.hasAttribute('data-save')) {
      var v = {}; [].forEach.call(f.querySelectorAll('[data-n]'), function (el) { v[el.getAttribute('data-n')] = el.value.trim(); });
      draft[ln] = v; b.disabled = true; busy = true; msg(f, '남기는 중');
      var done = function (okText) { b.disabled = false; busy = false; delete draft[ln]; openLn[ln] = true; load(true).then(function () { var f2 = document.querySelector('.ak-f[data-ln="' + ln + '"]'); msg(f2, okText); }); };
      var fail = function (t) { b.disabled = false; busy = false; msg(f, t, true); };
      if (b.getAttribute('data-save') === 'staff') {
        if (!v.글) { fail('적어 주세요.'); return; }
        staffCall('api_portalReply', [D.의뢰ID, '', v.글, 0, ln === 'g' ? null : { 견적: (D.견적 || {}).번호, 줄: ln }]).then(function () { done('남겼습니다.'); }, function (er) { fail(er.message); });
        return;
      }
      var kd = ln === 'g' ? 'memo' : (kindOf[ln] || 'inquiry');
      post({ op: 'add', kind: kd, 줄: ln === 'g' ? null : ln, 자료: v }).then(function (j) { if (j && j.ok) done(j.안내 || '남겼습니다.'); else fail((j && j.err) || '남기지 못했습니다'); }, function () { fail('연결이 원활하지 않습니다.'); });
    }
  }
  function onChange(e) { var el = e.target; if (el.classList && el.classList.contains('ak-file')) { var f = el.closest('.ak-f'); upload(f, lnVal(f.getAttribute('data-ln')), el.files); el.value = ''; } }
  function onToggle(e) { var d = e.target; if (!d.matches) return; if (d.matches('details.ak-tr')) openLn['t:' + d.getAttribute('data-t')] = d.open; if (d.matches('details[data-g]')) openLn.g = d.open; if (d.matches('details[data-info]')) openLn.info = d.open; }
  function bind(el) { if (el.__akb) return; el.__akb = 1; el.addEventListener('click', onClick); el.addEventListener('change', onChange); el.addEventListener('toggle', onToggle, true); }
  function tick() { if (!timer && !DEMO) timer = setInterval(function () { if (!document.hidden && !typing()) load(); }, 20000); }   // 상담하면서 바로 보이게 20초마다

  function demo() {
    var now = Date.now(), t = function (h) { return new Date(now - h * 3600e3).toISOString(); };
    return { 고객: '홍*동', 의뢰ID: '', 견적: { 번호: 'DEMO' }, 공종: [{ 이름: '욕실', 금액: 960000, 항목: [{ 줄: 1, 이름: '양변기 교체', 수량: 2, 단위: '개', 금액: 620000 }, { 줄: 2, 이름: '수전 교체', 수량: 2, 단위: '개', 금액: 340000 }] }, { 이름: '도배', 금액: 2100000, 항목: [{ 줄: 3, 이름: '실크 벽지', 수량: 210, 단위: '㎡', 금액: 2100000 }] }],
      요청: [{ id: 1, 줄: 2, 종류: 'inquiry', 누가: '고객', 상태: '처리', 자료: { 글: '안방 욕실 수전은 지금 것 그대로 쓸게요.' }, 시각: t(20) }, { id: 2, 줄: 2, 위: 1, 종류: 'reply', 누가: '코디', 상태: '처리', 자료: { 글: '네, 1개로 줄여 수정 견적에 반영하겠습니다.' }, 시각: t(18) },
        { id: 3, 줄: 3, 종류: 'change', 누가: '고객', 상태: '새것', 자료: { 요청: '사양 변경', 값: '작은방 2곳만 합지로', 메모: '예산 줄이기' }, 시각: t(2) }],
      정보: { 연락가능시간: '평일 저녁' }, 이력: [], 선택지: { 변경: ['수량 변경', '빼 주세요', '사양 변경', '기타'], 연락: ['아무 때나', '평일 오전', '평일 오후', '평일 저녁', '주말만', '문자로만'] } };
  }

  window.JJAsk = {
    // 고객 페이지: 자리(slot)에 칸을 하나 두고, 다시 그릴 때마다 노드를 옮긴다(적던 글·펼친 상태 유지)
    mountProgress: function (slot) {
      css(); var v = views.filter(function (x) { return x.kind === 'progress'; })[0];
      if (!v) { var sec = document.createElement('section'); sec.className = 'card ak'; sec.id = 'ask'; sec.innerHTML = '<h2>견적 항목 문의</h2><div class="akb"><p class="ak-lead">불러오는 중입니다.</p></div>'; v = { kind: 'progress', el: sec, body: sec.querySelector('.akb') }; views.push(v); bind(sec); }
      if (slot && v.el.parentNode !== slot) slot.appendChild(v.el);
      if (!D) load(true); else if (!typing()) draw();
      tick();
      if (location.hash === '#ask' && !window.__akJump) { window.__akJump = 1; setTimeout(function () { v.el.scrollIntoView({ behavior: 'smooth' }); }, 400); }
    },
    // 견적서: 표의 줄(tr data-tr·data-it)에 표시를 붙인다. 화면을 다시 그리면 다시 부른다.
    decorateQuote: function (root, quoteId, extraHost) {
      if (!/^[A-Za-z0-9_-]{12,64}$/.test(k) && !DEMO) return false;
      css(); Q = quoteId || Q; views = views.filter(function (x) { return x.kind !== 'quote'; });
      var v = { kind: 'quote', el: root, extra: extraHost || null }; if (extraHost) extraHost.classList.add('ak'); views.push(v); bind(root); if (extraHost) bind(extraHost);
      if (D) decorate(v); load(true); tick(); return true;
    }
  };
  // 예전 이름(진행표가 부르는 자리) — 고객 페이지 칸 옮기기
  window.jjAskMount = function () { window.JJAsk.mountProgress(document.getElementById('askSlot')); };
  if (document.getElementById('askSlot')) window.jjAskMount();
})();
