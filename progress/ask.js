// 2026-12-14 고객 페이지 「공정별 요청」 — 공정마다 원하는 제품·사진/PDF·코디에게 메모·견적 변경 요청을 남긴다.
//   서버: 슈퍼베이스 함수 jj-portal (jipjini-console supabase/functions/jj-portal). 토큰 k 로 고객 하나만. 파일은 비공개 창고에 서명 주소로 올림.
//   견적 금액·수량은 고객이 못 바꾼다 — 「변경 요청」으로 남기면 코디가 승인한 뒤 수정 견적으로 반영.
//   진행표(index.html)는 5분마다 화면을 다시 그리지만, 이 칸은 따로 살아 있어 적던 글이 지워지지 않는다(jjAskMount 로 자리만 옮김).
(function () {
  var FN = 'https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/jj-portal';
  var qs = new URLSearchParams(location.search), k = (qs.get('k') || '').trim();
  var DEMO = qs.get('demo') === '1';
  var STAFF = (function () { try { return !!localStorage.getItem('jj_staff'); } catch (_e) { return false; } })();
  var RO = /[?&]pv=1/.test(location.search) || STAFF || DEMO;   // 미리보기·직원·예시 화면은 보기만
  var MAX = 20 * 1024 * 1024, EXT = /\.(jpe?g|png|heic|heif|webp|pdf)$/i;
  var MIME = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', heic: 'image/heic', heif: 'image/heif', webp: 'image/webp', pdf: 'application/pdf' };
  var ST = { '새것': '코디 확인 전', '읽음': '코디가 봤어요', '처리': '처리됨', '승인': '승인됨', '반려': '반영 안 함' };
  var KN = { model: '원하는 제품', file: '사진·파일', memo: '메모', change: '변경 요청' };
  var D = null, open = {}, form = {}, busy = false;
  if (/^[A-Za-z0-9_-]{12,64}$/.test(k)) { try { localStorage.setItem('jj_pk', k); } catch (_s) {} }

  var root = document.createElement('section');
  root.className = 'card'; root.id = 'ask';
  root.innerHTML = '<style>' +
    '#ask .ak-lead{font-size:15px;color:var(--mute,#5F645B);margin:0 0 14px;line-height:1.75}' +
    '#ask .ak-sum{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid var(--ink,#1C1F1B);border-bottom:1px solid var(--line,#DCDFD8);margin:0 0 18px}' +
    '#ask .ak-sum div{padding:10px 4px;text-align:center}#ask .ak-sum div+div{border-left:1px solid var(--line,#DCDFD8)}#ask .ak-sum b{display:block;font-size:22px;line-height:1.3}#ask .ak-sum small{font-size:12.5px;color:var(--mute,#5F645B)}' +
    '#ask details.ak-t{border-top:1px solid var(--line,#DCDFD8)}#ask details.ak-t:last-of-type{border-bottom:1px solid var(--line,#DCDFD8)}' +
    '#ask details.ak-t>summary{list-style:none;display:flex;align-items:baseline;gap:10px;padding:15px 2px;cursor:pointer}#ask details.ak-t>summary::-webkit-details-marker{display:none}' +
    '#ask .ak-tn{font-size:16.5px;font-weight:700;flex:1}#ask .ak-tc{font-size:13px;color:var(--mute,#5F645B)}#ask .ak-tc.on{color:var(--g,#1F5E2E);font-weight:700}#ask .ak-ar{font-size:13px;color:var(--mute,#5F645B)}' +
    '#ask .ak-b{padding:0 2px 18px}' +
    '#ask .ak-acts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:6px}#ask .ak-acts button{height:46px;border:1px solid var(--line,#DCDFD8);background:#fff;border-radius:4px;font:inherit;font-size:14.5px;font-weight:600;color:var(--ink,#1C1F1B);display:flex;align-items:center;justify-content:center;gap:7px;cursor:pointer}' +
    '#ask .ak-acts button svg{width:18px;height:18px;stroke:var(--g,#1F5E2E)}#ask .ak-acts button.on{border-color:var(--g,#1F5E2E);color:var(--g,#1F5E2E)}#ask .ak-acts button:disabled{opacity:.45}' +
    '#ask .ak-chg{display:block;margin:12px 0 0;background:none;border:0;padding:0;font:inherit;font-size:14px;color:var(--g,#1F5E2E);text-decoration:underline;text-underline-offset:3px;cursor:pointer}' +
    '#ask .ak-i{padding:12px 0;border-bottom:1px dashed var(--line,#DCDFD8);font-size:15px;line-height:1.7}#ask .ak-i:first-child{padding-top:2px}' +
    '#ask .ak-k{font-size:12.5px;color:var(--mute,#5F645B);display:flex;gap:8px;flex-wrap:wrap;margin-bottom:2px}#ask .ak-k .s{color:var(--g,#1F5E2E)}#ask .ak-sub{font-size:13.5px;color:var(--mute,#5F645B)}' +
    '#ask .ak-ed{background:none;border:0;padding:0;font:inherit;font-size:13px;color:var(--mute,#5F645B);text-decoration:underline;cursor:pointer;margin-right:12px}' +
    '#ask .ak-re{margin:8px 0 0 0;padding:8px 12px;border-left:3px solid var(--g,#1F5E2E);background:var(--gl,#F3F6F1);font-size:14.5px}' +
    '#ask .ak-img{display:block;max-width:180px;max-height:140px;border:1px solid var(--line,#DCDFD8);border-radius:4px;margin-top:4px}' +
    '#ask .ak-f{margin:14px 0 4px;padding:14px;border:1px solid var(--g,#1F5E2E);border-radius:4px}#ask .ak-f label{display:block;font-size:13px;color:var(--mute,#5F645B);margin:10px 0 4px}#ask .ak-f label:first-child{margin-top:0}' +
    '#ask .ak-f input,#ask .ak-f select,#ask .ak-f textarea{width:100%;min-width:0;height:46px;border:1px solid var(--line,#DCDFD8);border-radius:4px;padding:0 11px;font:inherit;font-size:16px;background:#fff;color:var(--ink,#1C1F1B)}' +
    '#ask .ak-f textarea{height:96px;padding:10px 11px;line-height:1.6;resize:vertical}#ask .ak-2{display:grid;grid-template-columns:1fr 1fr;gap:8px}' +
    '#ask .ak-fb{display:grid;grid-template-columns:1fr 2fr;gap:8px;margin-top:14px}#ask .ak-fb button{height:48px;border-radius:4px;font:inherit;font-size:15px;font-weight:700;cursor:pointer;border:1px solid var(--line,#DCDFD8);background:#fff;color:var(--ink,#1C1F1B)}#ask .ak-fb .pri{background:var(--g,#1F5E2E);border-color:var(--g,#1F5E2E);color:#fff}' +
    '#ask .ak-note{font-size:13px;color:var(--mute,#5F645B);margin-top:8px;line-height:1.65}#ask .ak-msg{font-size:14px;margin-top:8px;color:var(--g,#1F5E2E);min-height:1px}#ask .ak-msg.err{color:#B3261E}' +
    '#ask .ak-up{font-size:13.5px;margin-top:6px}#ask .ak-up div{padding:3px 0}' +
    '#ask details.ak-x{margin-top:22px}#ask details.ak-x>summary{font-size:14.5px;font-weight:700;cursor:pointer;padding:6px 0}#ask .ak-ct{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0}#ask .ak-ct button{height:38px;padding:0 12px;border:1px solid var(--line,#DCDFD8);border-radius:4px;background:#fff;font:inherit;font-size:14px;cursor:pointer}#ask .ak-ct button.on{border-color:var(--g,#1F5E2E);color:var(--g,#1F5E2E);font-weight:700}' +
    '#ask .ak-log{font-size:13px;color:var(--mute,#5F645B);line-height:1.8;margin-top:6px}#ask .ak-ro{font-size:13.5px;background:#F7F7F5;padding:8px 12px;border-radius:4px;margin-bottom:12px}' +
    '</style><h2>공정별 요청</h2><div id="akBody"><p class="ak-lead">불러오는 중입니다.</p></div>';

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function ico(p) { return '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + p + '</svg>'; }
  var I = { model: ico('<path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/>'), cam: ico('<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>'),
    file: ico('<path d="M21.4 11.1 12.2 20.3a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/>'), memo: ico('<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9 9 0 0 1-3.9-.9L3 20.5l1.4-4.2A8 8 0 0 1 3 11.5 8.4 8.4 0 0 1 12 3a8.4 8.4 0 0 1 9 8.5z"/>') };
  function when(t) { var d = new Date(t); if (isNaN(d)) return ''; return (d.getMonth() + 1) + '월 ' + d.getDate() + '일 ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }
  function post(body) {
    if (DEMO) return Promise.resolve({ ok: false, err: '예시 화면에서는 저장되지 않습니다.' });
    body.k = k; if (RO) body.pv = 1;
    return fetch(FN, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(function (r) { return r.json(); });
  }

  function itemBody(x) {
    var d = x.자료 || {};
    if (x.종류 === 'model') return '<b>' + esc(d.제품명 || d.모델번호 || '제품') + '</b>' + (d.브랜드 ? ' · ' + esc(d.브랜드) : '') + (d.모델번호 && d.제품명 ? '<div class="ak-sub">모델 ' + esc(d.모델번호) + '</div>' : '') + (d.링크 ? '<div class="ak-sub"><a href="' + esc(d.링크) + '" target="_blank" rel="noopener nofollow">제품 링크 열기</a></div>' : '') + (d.메모 ? '<div class="ak-sub">' + esc(d.메모) + '</div>' : '');
    if (x.종류 === 'file') { var pdf = /pdf/.test(d.형식 || ''); return (x.주소 ? (pdf ? '<a href="' + esc(x.주소) + '" target="_blank" rel="noopener">' + esc(d.원래이름 || 'PDF') + ' 열기</a>' : '<a href="' + esc(x.주소) + '" target="_blank" rel="noopener"><img class="ak-img" src="' + esc(x.주소) + '" alt="올린 사진"></a>') : esc(d.원래이름 || '파일')) + (d.메모 ? '<div class="ak-sub">' + esc(d.메모) + '</div>' : ''); }
    if (x.종류 === 'change') return '<b>' + esc(d.요청 || '') + '</b> · ' + esc(d.항목 || '') + (d.값 ? ' → ' + esc(d.값) : '') + (d.메모 ? '<div class="ak-sub">' + esc(d.메모) + '</div>' : '');
    return esc(d.글 || '');
  }
  function tradeHtml(t) {
    var all = (D.요청 || []).filter(function (x) { return x.공종 === t.이름; });
    var mine = all.filter(function (x) { return x.누가 === '고객'; }), re = all.filter(function (x) { return x.누가 === '코디'; });
    var tops = all.filter(function (x) { return !(x.누가 === '코디' && x.위 && all.some(function (y) { return y.id === x.위; })); });
    var cnt = mine.length ? mine.length + '건' + (re.length ? ' · 코디 답 ' + re.length : '') : '';
    var h = '<details class="ak-t" data-t="' + esc(t.이름) + '"' + (open[t.이름] ? ' open' : '') + '><summary><span class="ak-tn">' + esc(t.이름) + '</span><span class="ak-tc' + (re.length ? ' on' : '') + '">' + (cnt || '남긴 것 없음') + '</span><span class="ak-ar">' + (open[t.이름] ? '접기' : '열기') + '</span></summary><div class="ak-b">';
    tops.forEach(function (x) {
      var kids = all.filter(function (y) { return y.누가 === '코디' && y.위 === x.id; });
      if (x.누가 === '코디') { h += '<div class="ak-i"><div class="ak-re"><div class="ak-k">코디 안내 · ' + when(x.시각) + '</div>' + itemBody(x) + '</div></div>'; return; }
      h += '<div class="ak-i"><div class="ak-k"><span>' + KN[x.종류] + '</span><span>' + when(x.시각) + (x.고친시각 ? ' 고침' : '') + '</span><span class="s">' + (ST[x.상태] || x.상태) + '</span></div>' + itemBody(x) +
        (x.고칠수있음 && !RO ? '<div style="margin-top:4px">' + (x.종류 !== 'file' ? '<button type="button" class="ak-ed" data-edit="' + x.id + '">고치기</button>' : '') + '<button type="button" class="ak-ed" data-del="' + x.id + '">지우기</button></div>' : '') +
        kids.map(function (y) { return '<div class="ak-re"><div class="ak-k">코디 답 · ' + when(y.시각) + '</div>' + itemBody(y) + '</div>'; }).join('') + '</div>';
    });
    var f = form[t.이름];
    h += f ? formHtml(t, f) : '<div class="ak-acts"><button type="button" data-f="model"' + (RO ? ' disabled' : '') + '>' + I.model + '원하는 제품</button><button type="button" data-f="cam"' + (RO ? ' disabled' : '') + '>' + I.cam + '사진 찍기</button><button type="button" data-f="file"' + (RO ? ' disabled' : '') + '>' + I.file + '사진·PDF 올리기</button><button type="button" data-f="memo"' + (RO ? ' disabled' : '') + '>' + I.memo + '코디에게 메모</button></div>' +
      '<button type="button" class="ak-chg" data-f="change"' + (RO ? ' disabled' : '') + '>견적 금액·수량을 바꾸고 싶어요</button>';
    h += '<input type="file" class="ak-cam" accept="image/*" capture="environment" hidden><input type="file" class="ak-file" accept=".jpg,.jpeg,.png,.heic,.heif,.webp,.pdf,image/*,application/pdf" multiple hidden><div class="ak-up"></div><div class="ak-msg"></div></div></details>';
    return h;
  }
  function formHtml(t, f) {
    var v = f.v || {}, h = '<div class="ak-f" data-kind="' + f.kind + '">';
    if (f.kind === 'model') h += '<label>제품명</label><input data-n="제품명" maxlength="120" placeholder="예: 원피스 양변기" value="' + esc(v.제품명) + '"><div class="ak-2"><div><label>브랜드</label><input data-n="브랜드" maxlength="60" value="' + esc(v.브랜드) + '"></div><div><label>모델번호</label><input data-n="모델번호" maxlength="80" value="' + esc(v.모델번호) + '"></div></div><label>제품 링크</label><input data-n="링크" type="url" inputmode="url" maxlength="500" placeholder="https://" value="' + esc(v.링크) + '"><label>메모 (선택)</label><input data-n="메모" maxlength="500" placeholder="색상·크기 등" value="' + esc(v.메모) + '">';
    if (f.kind === 'memo') h += '<label>코디에게 남길 말</label><textarea data-n="글" maxlength="1500" placeholder="예: 욕실 수납장은 지금 것을 그대로 쓰고 싶어요">' + esc(v.글) + '</textarea>';
    if (f.kind === 'change') {
      var items = (t.항목 || []).map(function (x) { return x.이름 + (x.수량 ? ' (' + x.수량 + (x.단위 || '') + ')' : ''); });
      h += '<label>어느 항목인가요</label><select data-n="항목"><option value="">고르기</option>' + items.map(function (s) { return '<option' + (v.항목 === s ? ' selected' : '') + '>' + esc(s) + '</option>'; }).join('') + '<option' + (v.항목 === '견적에 없는 것' ? ' selected' : '') + '>견적에 없는 것</option></select>' +
        '<label>어떻게 바꿀까요</label><select data-n="요청">' + ((D.선택지 && D.선택지.변경) || []).map(function (s) { return '<option' + (v.요청 === s ? ' selected' : '') + '>' + esc(s) + '</option>'; }).join('') + '</select>' +
        '<label>바꿀 값 (선택)</label><input data-n="값" maxlength="60" placeholder="예: 2개로, 합지 벽지로" value="' + esc(v.값) + '"><label>이유·설명 (선택)</label><textarea data-n="메모" maxlength="800">' + esc(v.메모) + '</textarea>' +
        '<p class="ak-note">금액·수량은 바로 바뀌지 않습니다. 코디가 확인해 승인하면 수정 견적으로 다시 보내 드립니다.</p>';
    }
    return h + '<div class="ak-fb"><button type="button" data-cancel="1">취소</button><button type="button" class="pri" data-save="1">' + (f.id ? '고친 내용 저장' : '남기기') + '</button></div>' + (f.kind === 'model' && !f.id ? '<p class="ak-note">여러 개면 남긴 뒤 「원하는 제품」을 한 번 더 누르세요.</p>' : '') + '</div>';
  }
  function infoHtml() {
    var v = D.정보 || {}, ct = (D.선택지 && D.선택지.연락) || [];
    return '<details class="ak-x" id="akInfo"' + (open.__info ? ' open' : '') + '><summary>연락 가능 시간 · 요청사항' + (v.연락가능시간 ? ' — ' + esc(v.연락가능시간) : '') + '</summary>' +
      '<div class="ak-f" style="border-color:var(--line,#DCDFD8)"><label>연락 가능 시간</label><div class="ak-ct">' + ct.map(function (s) { return '<button type="button" data-ct="' + esc(s) + '"' + (v.연락가능시간 === s ? ' class="on"' : '') + (RO ? ' disabled' : '') + '>' + esc(s) + '</button>'; }).join('') + '</div>' +
      '<input id="akCm" maxlength="120" placeholder="예: 평일 7시 이후 전화" value="' + esc(v.연락메모) + '"' + (RO ? ' disabled' : '') + '>' +
      '<label>코디에게 바라는 점 · 집안 사정</label><textarea id="akRq" maxlength="1500" placeholder="예: 반려견이 있어요, 주차는 지하 2층"' + (RO ? ' disabled' : '') + '>' + esc(v.요청사항) + '</textarea>' +
      (RO ? '' : '<div class="ak-fb" style="grid-template-columns:1fr"><button type="button" class="pri" id="akInfoSave">저장</button></div>') + '<div class="ak-msg" id="akInfoMsg"></div>' +
      (v.고친시각 ? '<p class="ak-note">마지막 저장 ' + when(v.고친시각) + '</p>' : '') + '</div></details>';
  }
  function logHtml() {
    var L = D.이력 || []; if (!L.length) return '';
    return '<details class="ak-x"><summary>남기고 고친 기록 ' + L.length + '건</summary><div class="ak-log">' + L.map(function (l) { return when(l.시각) + ' · ' + esc(l.누가) + ' ' + esc(l.한일) + (l.무엇 ? ' · ' + esc(l.무엇) : ''); }).join('<br>') + '</div></details>';
  }
  function keep() {   // 다시 그리기 전에 열려 있는 입력칸 값을 붙잡아 둔다
    [].forEach.call(root.querySelectorAll('details.ak-t'), function (det) { var t = det.getAttribute('data-t'), fm = det.querySelector('.ak-f'); if (!fm || !form[t]) return; var v = {}; [].forEach.call(fm.querySelectorAll('[data-n]'), function (el) { v[el.getAttribute('data-n')] = el.value; }); form[t].v = v; });
  }
  function draw() {
    var body = root.querySelector('#akBody'); if (!D) return; keep();
    var mine = (D.요청 || []).filter(function (x) { return x.누가 === '고객'; }), re = (D.요청 || []).filter(function (x) { return x.누가 === '코디'; }), wait = mine.filter(function (x) { return x.상태 === '새것'; });
    body.innerHTML = (RO ? '<div class="ak-ro">' + (DEMO ? '예시 화면입니다. 저장되지 않습니다.' : '미리보기 화면입니다. 보기만 되고 저장되지 않습니다.') + '</div>' : '') +
      '<p class="ak-lead">원하는 제품, 현장 사진, 궁금한 점을 공정마다 남겨 주세요. 코디가 보고 이 자리에 답을 드립니다.</p>' +
      '<div class="ak-sum"><div><b>' + mine.length + '</b><small>남긴 것</small></div><div><b>' + re.length + '</b><small>코디 답</small></div><div><b>' + wait.length + '</b><small>확인 전</small></div></div>' +
      (D.공종 || []).map(tradeHtml).join('') + infoHtml() + logHtml();
  }
  function load() {
    if (DEMO) { D = demoData(); draw(); return; }
    if (!/^[A-Za-z0-9_-]{12,64}$/.test(k)) { root.style.display = 'none'; return; }
    post({ op: 'get' }).then(function (j) {
      if (!j || !j.ok) { if (!D) root.querySelector('#akBody').innerHTML = '<p class="ak-lead">' + esc((j && j.err) || '지금 불러올 수 없습니다.') + '</p>'; return; }
      D = j; if (!busy && !Object.keys(form).length && !(document.activeElement && root.contains(document.activeElement) && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))) draw();
    }).catch(function () { if (!D) root.querySelector('#akBody').innerHTML = '<p class="ak-lead">연결이 원활하지 않습니다. 잠시 뒤 다시 열어 주세요.</p>'; });
  }
  function msg(det, t, err) { var m = det && det.querySelector('.ak-msg'); if (m) { m.textContent = t; m.className = 'ak-msg' + (err ? ' err' : ''); } }
  function tradeOf(name) { return (D.공종 || []).filter(function (t) { return t.이름 === name; })[0] || { 이름: name, 항목: [] }; }

  function upload(det, files) {
    var t = det.getAttribute('data-t'), box = det.querySelector('.ak-up'); busy = true;
    var list = Array.prototype.slice.call(files || []);
    var chain = Promise.resolve(), ok = 0;
    list.forEach(function (f) {
      var row = document.createElement('div'); box.appendChild(row);
      var name = f.name || ('photo.' + ((f.type.split('/')[1]) || 'jpg'));
      if (!EXT.test(name)) { row.textContent = name + ' — 사진(jpg·png·heic·webp)이나 PDF만 올릴 수 있습니다.'; return; }
      if (f.size > MAX) { row.textContent = name + ' — 20MB가 넘어 올릴 수 없습니다.'; return; }
      var ext = name.split('.').pop().toLowerCase(), mime = MIME[ext];
      row.textContent = name + ' — 올리는 중';
      chain = chain.then(function () {
        return post({ op: 'upload', 공종: t, 이름: name, 크기: f.size }).then(function (j) {
          if (!j || !j.ok) throw new Error((j && j.err) || '올리지 못했습니다');
          return fetch(j.주소, { method: 'PUT', headers: { 'Content-Type': j.형식 || mime, 'x-upsert': 'false' }, body: f }).then(function (r) { if (!r.ok) throw new Error('올리지 못했습니다 (' + r.status + ')'); return post({ op: 'upload_done', id: j.id }); });
        }).then(function (j) { if (!j || !j.ok) throw new Error((j && j.err) || '올리지 못했습니다'); ok++; row.textContent = name + ' — 올렸습니다'; })
          .catch(function (e) { row.textContent = name + ' — ' + e.message; });
      });
    });
    chain.then(function () { busy = false; if (ok) { open[t] = true; setTimeout(function () { box.innerHTML = ''; load(); }, 900); } });
  }

  root.addEventListener('toggle', function (e) {
    var d = e.target; if (!d.classList) return;
    if (d.classList.contains('ak-t')) { open[d.getAttribute('data-t')] = d.open; var a = d.querySelector('.ak-ar'); if (a) a.textContent = d.open ? '접기' : '열기'; }
    if (d.id === 'akInfo') open.__info = d.open;
  }, true);
  root.addEventListener('change', function (e) {
    var el = e.target, det = el.closest && el.closest('details.ak-t');
    if (det && (el.classList.contains('ak-cam') || el.classList.contains('ak-file'))) { upload(det, el.files); el.value = ''; }
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('button') : null; if (!b || b.disabled) return;
    var det = b.closest('details.ak-t'), t = det && det.getAttribute('data-t');
    if (b.hasAttribute('data-ct')) { [].forEach.call(root.querySelectorAll('[data-ct]'), function (x) { x.classList.toggle('on', x === b); }); return; }
    if (b.id === 'akInfoSave') {
      var on = root.querySelector('[data-ct].on'), m = root.querySelector('#akInfoMsg');
      b.disabled = true; m.className = 'ak-msg'; m.textContent = '저장하는 중';
      post({ op: 'info', 자료: { 연락가능시간: on ? on.getAttribute('data-ct') : '', 연락메모: root.querySelector('#akCm').value, 요청사항: root.querySelector('#akRq').value } })
        .then(function (j) { b.disabled = false; m.textContent = j && j.ok ? j.안내 : (j && j.err) || '저장하지 못했습니다'; if (!(j && j.ok)) m.className = 'ak-msg err'; else load(); }, function () { b.disabled = false; m.className = 'ak-msg err'; m.textContent = '연결이 원활하지 않습니다.'; });
      return;
    }
    if (!det) return;
    var fk = b.getAttribute('data-f');
    if (fk === 'cam') { det.querySelector('.ak-cam').click(); return; }
    if (fk === 'file') { det.querySelector('.ak-file').click(); return; }
    if (fk) { form[t] = { kind: fk, v: {} }; draw(); var f0 = root.querySelector('details.ak-t[data-t="' + CSS.escape(t) + '"] .ak-f input, details.ak-t[data-t="' + CSS.escape(t) + '"] .ak-f textarea, details.ak-t[data-t="' + CSS.escape(t) + '"] .ak-f select'); if (f0) f0.focus(); return; }
    if (b.hasAttribute('data-cancel')) { delete form[t]; draw(); return; }
    if (b.hasAttribute('data-edit')) { var x = (D.요청 || []).filter(function (r) { return r.id === Number(b.getAttribute('data-edit')); })[0]; if (x) { form[t] = { kind: x.종류, id: x.id, v: x.자료 || {} }; draw(); } return; }
    if (b.hasAttribute('data-del')) {
      if (!confirm('지울까요? 지운 기록은 남습니다.')) return;
      post({ op: 'del', id: Number(b.getAttribute('data-del')) }).then(function (j) { if (j && j.ok) load(); else msg(det, (j && j.err) || '지우지 못했습니다', true); });
      return;
    }
    if (b.hasAttribute('data-save')) {
      var fm = det.querySelector('.ak-f'), st = form[t], v = {};
      [].forEach.call(fm.querySelectorAll('[data-n]'), function (el) { v[el.getAttribute('data-n')] = el.value.trim(); });
      st.v = v; b.disabled = true; busy = true; msg(det, '저장하는 중');
      post(st.id ? { op: 'edit', id: st.id, 자료: v } : { op: 'add', kind: st.kind, 공종: t, 자료: v }).then(function (j) {
        b.disabled = false; busy = false;
        if (!j || !j.ok) { msg(det, (j && j.err) || '저장하지 못했습니다', true); return; }
        delete form[t]; open[t] = true; load(); setTimeout(function () { var d2 = root.querySelector('details.ak-t[data-t="' + CSS.escape(t) + '"]'); msg(d2, j.안내 || '남겼습니다.'); }, 700);
      }, function () { b.disabled = false; busy = false; msg(det, '연결이 원활하지 않습니다.', true); });
    }
  });

  function demoData() {
    var now = Date.now(), t = function (h) { return new Date(now - h * 3600e3).toISOString(); };
    return { 고객: '홍*동', 공종: [{ 이름: '철거', 항목: [] }, { 이름: '욕실', 항목: [{ 이름: '양변기', 수량: 2, 단위: '개' }, { 이름: '세면대', 수량: 2, 단위: '개' }] }, { 이름: '도배', 항목: [{ 이름: '실크 벽지', 수량: 210, 단위: '㎡' }] }, { 이름: '바닥', 항목: [] }],
      요청: [{ id: 1, 공종: '욕실', 종류: 'model', 누가: '고객', 상태: '처리', 자료: { 제품명: '원피스 양변기', 브랜드: '아메리칸스탠다드', 모델번호: 'CL-23200', 링크: 'https://jipjini.com/' }, 시각: t(30) },
        { id: 2, 공종: '욕실', 종류: 'reply', 누가: '코디', 위: 1, 상태: '처리', 자료: { 글: '같은 급 제품으로 견적에 넣었습니다. 샘플실에서 실물도 보실 수 있어요.' }, 시각: t(20) },
        { id: 3, 공종: '도배', 종류: 'change', 누가: '고객', 상태: '새것', 자료: { 항목: '실크 벽지 (210㎡)', 요청: '사양 변경', 값: '작은방 2곳만 합지로', 메모: '예산을 조금 줄이고 싶어요' }, 시각: t(2) },
        { id: 4, 공종: '도배', 종류: 'memo', 누가: '고객', 상태: '읽음', 자료: { 글: '거실 한쪽 벽은 포인트 색으로 하고 싶어요.' }, 시각: t(5) }],
      정보: { 연락가능시간: '평일 저녁', 연락메모: '7시 이후 전화', 요청사항: '반려견이 있어요.' }, 이력: [{ 시각: t(2), 누가: '고객님', 한일: '추가', 무엇: '도배 · 변경 요청 실크 벽지' }], 선택지: { 변경: ['수량 변경', '빼 주세요', '추가해 주세요', '사양 변경', '기타'], 연락: ['아무 때나', '평일 오전', '평일 오후', '평일 저녁', '주말만', '문자로만'] } };
  }

  // 진행표가 화면을 다시 그릴 때마다 자리(askSlot)로 옮긴다 — 노드를 옮길 뿐이라 적던 글·펼친 상태가 그대로 남는다
  window.jjAskMount = function () {
    var slot = document.getElementById('askSlot');
    if (slot && root.parentNode !== slot) slot.appendChild(root);
    if (!D) load();
    if (location.hash === '#ask' && !window.__jjAskJumped) { window.__jjAskJumped = true; setTimeout(function () { root.scrollIntoView({ behavior: 'smooth' }); }, 300); }
  };
  if (document.getElementById('askSlot')) window.jjAskMount();
  setInterval(function () { if (!document.hidden && !busy && !Object.keys(form).length) load(); }, 4 * 60 * 1000);   // 파일 보기 주소는 10분짜리 — 그 전에 새로 받음
})();
